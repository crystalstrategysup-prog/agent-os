"""Selection success and installation coverage are distinct contracts."""

from pathlib import Path
from shutil import copytree

from agent_os import integration
from agent_os.safeio import atomic_json, read_json, sha


def test_partial_upgrade_inventory_and_repair(tmp_path, monkeypatch):
    homes = tmp_path / "codex", tmp_path / "skills", tmp_path / "owner"
    codex, skills, _ = homes
    initial = integration.install(*homes, skills=["atlas", "agentos-safe-update"], apply=True)
    package = tmp_path / "new" / "agent_os"
    for name in ("atlas", "agentos-safe-update", "agentos-work", "crystal-microscope"):
        rel = Path("resources/skills") / name
        copytree(Path(integration.__file__).parent / rel, package / rel)
    monkeypatch.setattr(integration, "__file__", str(package / "integration.py"))
    root = package / "resources/skills"
    changed = ["atlas/SKILL.md", "atlas/references/workflow.md", "agentos-safe-update/SKILL.md"]
    for name in changed:
        (root / name).write_text("new release")
    (root / "atlas/new.md").write_text("new dependency")
    args = ["agentos-work", "crystal-microscope"]
    result = integration.install(*homes, skills=args, apply=True)
    assert result["status"] == "INSTALLED_MANUAL_WORKFLOW"
    assert len(result["files"]) == 16
    assert read_json(codex / "agentos-integration.json") == result
    coverage = result["installation_coverage"]
    assert coverage["status"] == "NOT_READY"
    assert coverage["phase"] == "AFTER_APPLY"
    assert set(coverage["issues"]["STALE"]) == {str(skills / p) for p in changed}
    assert coverage["issues"]["MISSING"] == [str(skills / "atlas/new.md")]
    for name in changed:
        assert sha((skills / name).read_bytes()) == initial["managed_files"][str(skills / name)]
    plan = integration.install(*homes, skills=["atlas", "agentos-safe-update"])
    assert plan["installation_coverage"]["phase"] == "BEFORE_APPLY"
    assert plan["installation_coverage"]["issues"] == coverage["issues"]
    (skills / "atlas/new.md").write_text("new dependency")
    same = integration.install(*homes, agents_only=True, apply=True)["installation_coverage"]
    assert same["issues"]["UNTRACKED_CHANGE"] == [str(skills / "atlas/new.md")]
    repaired = integration.install(*homes, skills=["atlas", "agentos-safe-update"], apply=True)
    assert repaired["installation_coverage"]["issues"] == {}
    assert repaired["installation_coverage"]["matched"] == len(repaired["managed_files"])


def test_independent_links_unknown_and_duplicate_alias(tmp_path, monkeypatch):
    codex, skills, owner = tmp_path / "codex", tmp_path / "skills", tmp_path / "owner"
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".codex").symlink_to(codex)
    first = integration.install(codex, skills, owner, skills=["atlas"], apply=True)
    receipt = codex / "agentos-integration.json"
    alias = str(tmp_path / ".codex/AGENTS.md")
    foreign = tmp_path / "independent"
    foreign.mkdir()
    (foreign / "SKILL.md").write_text("owner")
    (skills / "function-extractor").symlink_to(foreign)
    extra = str(tmp_path / "outside" / "AGENTS.md")
    first["managed_files"].update({alias: sha(b"old"), extra: sha(b"other")})
    atomic_json(receipt, first)
    (skills / "atlas/SKILL.md").write_text("owner edits")
    result = integration.install(codex, skills, owner, agents_only=True, apply=True)
    inventory = result["installation_coverage"]
    assert inventory["aliases"] == {alias: str(codex / "AGENTS.md")}
    assert inventory["issues"] == {
        "CONFLICT": [str(skills / "atlas/SKILL.md")], "UNKNOWN": [extra],
    }
    assert result["managed_files"][alias] == sha(b"old")
    assert (foreign / "SKILL.md").read_text() == "owner"
    assert not (skills / "agentos-work").exists()
    assert not (skills / "agentos-safe-update").exists()


def test_path_cannot_certify_another_installation(tmp_path, monkeypatch):
    homes = tmp_path / "codex", tmp_path / "skills", tmp_path / "owner"
    monkeypatch.setenv("PATH", str(tmp_path))
    def check():
        return integration.install(*homes, agents_only=True, apply=True)["installation_coverage"]
    assert check()["entrypoint"]["status"] == "MISSING"
    fake = tmp_path / "agentos"
    fake.write_text("#!/bin/sh\ntouch " + str(tmp_path / "ran"))
    fake.chmod(0o700)
    result = check()
    assert result["entrypoint"]["status"] == "DIFFERENT"
    assert result["status"] == "NOT_READY"
    assert not (tmp_path / "ran").exists()


def test_registration_identity_is_not_content_equality(tmp_path):
    codex, skills, owner = tmp_path / "codex", tmp_path / "skills", tmp_path / "owner"
    integration.install(codex, skills, owner, skills=["atlas"], apply=True)
    other = codex / "skills/atlas"
    other.parent.mkdir()
    other.mkdir()
    empty = integration.install(codex, skills, owner, agents_only=True)["installation_coverage"]
    assert not empty["issues"] and not empty["aliases"]
    other.rmdir()
    other.symlink_to(skills / "atlas")
    audit = integration.install(codex, skills, owner, agents_only=True)["installation_coverage"]
    assert audit["aliases"] == {str(other): str(skills / "atlas")}
    assert not audit["issues"]
    other.unlink()
    copytree(skills / "atlas", tmp_path / "independent")
    other.symlink_to(tmp_path / "independent")
    audit = integration.install(codex, skills, owner, agents_only=True, apply=True)["installation_coverage"]
    assert audit["issues"] == {"DUPLICATE_REGISTRATION": [str(other)]}
    assert other.is_symlink()


def test_receipt_journal_failure_rolls_back_files(tmp_path, monkeypatch):
    import pytest

    codex, skills, owner = tmp_path / "codex", tmp_path / "skills", tmp_path / "owner"
    integration.install(codex, skills, owner, agents_only=True, apply=True)
    receipt = codex / "agentos-integration.json"
    before = receipt.read_bytes()
    original = integration.atomic_json

    def fail_second(path, data):
        if any(row["path"] == str(receipt) for row in data["files"]):
            raise OSError("receipt journal write")
        original(path, data)

    monkeypatch.setattr(integration, "atomic_json", fail_second)
    import_target = skills / "agentos-safe-update/SKILL.md"
    with pytest.raises(OSError, match="receipt journal write"):
        integration.install(codex, skills, owner, skills=["agentos-safe-update"], apply=True)
    assert not import_target.exists()
    assert receipt.read_bytes() == before
    assert not (owner / "state/integration-transaction.json").exists()


def test_owner_edit_during_partial_apply_is_not_rolled_back(tmp_path, monkeypatch):
    codex, skills, owner = tmp_path / "codex", tmp_path / "skills", tmp_path / "owner"
    integration.install(codex, skills, owner, skills=["atlas"], apply=True)
    target = skills / "atlas/SKILL.md"
    write = integration.atomic_bytes

    def edit(path, data):
        write(path, data)
        if path == skills / "agentos-safe-update/SKILL.md":
            target.write_text("owner edit")

    monkeypatch.setattr(integration, "atomic_bytes", edit)
    result = integration.install(codex, skills, owner, skills=["agentos-safe-update"], apply=True)
    assert result["status"] == "INSTALLED_MANUAL_WORKFLOW"
    assert result["installation_coverage"]["issues"] == {"CONFLICT": [str(target)]}
    assert target.read_text() == "owner edit"


def test_read_only_acceptance_never_expands_scope(tmp_path, monkeypatch):
    import pytest

    from agent_os.safeio import GateError

    codex, skills, owner = tmp_path / "codex", tmp_path / "skills", tmp_path / "owner"
    args = ["codex", "--codex-home", str(codex), "--skills-home", str(skills), "--require-coverage"]
    monkeypatch.setenv("PATH", str(tmp_path))
    result, code = integration.command(args, owner)
    assert code == 2 and result["status"] == "NOT_READY"
    for invalid in (["--apply"], ["--skill", "atlas"]):
        with pytest.raises(GateError, match="integration_coverage_read_only"):
            integration.command(args + invalid, owner)
    assert not list(tmp_path.iterdir())
    integration.install(codex, skills, owner, agents_only=True, apply=True)
    receipt = codex / "agentos-integration.json"
    saved = receipt.read_bytes()
    result, code = integration.command(args, owner)
    assert code == 2 and result["installation_coverage"]["entrypoint"]["status"] == "MISSING"
    assert not skills.exists() and receipt.read_bytes() == saved
