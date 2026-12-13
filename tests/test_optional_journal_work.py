"""Shipped method delivery and identities, without journal or provider effects."""
from copy import deepcopy
from datetime import UTC, datetime
import json
from pathlib import Path
import re
import shutil
from types import SimpleNamespace
import urllib.request
import zipfile

import pytest

from agent_os import cli, work_module, workflow
from agent_os import engineering_guidance as guidance
from agent_os.config import AgentOSPaths
from agent_os.safeio import GateError, digest, filemap, sha
from agent_os.session_orchestration import chief_profile
from agent_os.session_orchestration import codex_team
from agent_os.session_orchestration.store import RunStore


def no_effects(*_args, **_kwargs):
    raise AssertionError("NONE, identity and method delivery may not initialize a home or contact a service")


def test_normal_entry_and_explicit_method_materialize_policy_without_side_effects(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(AgentOSPaths, "discover", no_effects)
    monkeypatch.setattr(cli, "update_advisory_check", no_effects)
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", no_effects)
    before = filemap(tmp_path)
    assert cli.main(["--home", str(tmp_path / "absent"), "work", "identity"]) == 0
    identity = json.loads(capsys.readouterr().out)
    assert identity["status"] == "VERIFIED" and identity["writes"] == []
    assert identity["agent_read_observed"] is False
    assert cli.main(["workflow", "guidance", "--method", "external-journal",
                     "--development-level", "3", "--development-scope", "stage:fixture"]) == 0
    explicit = json.loads(capsys.readouterr().out)
    actual, _bounds = guidance._section(guidance.PROCESS_PATH.read_text(), "external-journal")
    assert actual in explicit["content"]
    assert explicit["work"]["external_journal"]["content"] == actual
    assert explicit["development"] == {"level": 3, "scope": "stage:fixture"}
    normal = workflow.route("project-change")["foundation_guidance"]
    assert normal["work"]["external_journal"]["content"] == actual
    assert normal["work"]["external_journal"]["default_selection"] == "NONE"
    assert normal["work"]["identity"]["content_digest"] == identity["content_digest"]
    assert normal["work"]["agent_read_observed"] is False
    assert normal["work"]["behavior_compliance"] == "NOT_PROVEN"
    assert not normal["authority_granted"] and filemap(tmp_path) == before


def test_portable_work_bundle_is_exact_repeatable_and_create_only(tmp_path):
    one = work_module.bundle(tmp_path / "one.zip")
    two = work_module.bundle(tmp_path / "two.zip")
    assert one["sha256"] == two["sha256"]
    assert one["sha256"] == sha((tmp_path / "one.zip").read_bytes())
    with zipfile.ZipFile(tmp_path / "one.zip") as archive:
        manifest = json.loads(archive.read("agentos-work/BUILD.json"))
        assert manifest == work_module.verified()[0]
        assert set(archive.namelist()) == {"agentos-work/BUILD.json"} | {
            "agentos-work/" + name for name in manifest["files"]}
        for name, pin in manifest["files"].items():
            data = archive.read("agentos-work/" + name)
            assert len(data) == pin["bytes"] and sha(data) == pin["sha256"]
    before = (tmp_path / "one.zip").read_bytes()
    with pytest.raises(GateError, match="work_bundle_target_exists"):
        work_module.bundle(tmp_path / "one.zip")
    assert (tmp_path / "one.zip").read_bytes() == before


def test_single_chat_route_reaches_the_verified_guide_in_the_public_bundle(tmp_path, capsys):
    project = tmp_path / "existing-project"
    project.mkdir()
    (project / "queue.json").write_text('{"owner":"existing","next":"B"}\n')
    before = filemap(project)
    target = tmp_path / "work.zip"
    assert cli.main(["work", "bundle", "--output", str(target)]) == 0
    delivery = json.loads(capsys.readouterr().out)
    with zipfile.ZipFile(target) as archive:
        top = archive.read("agentos-work/SKILL.md").decode()
        route = re.search(r"\[single-chat development\s+workflow\]\(([^)]+)\)", top)
        assert route is not None
        path = route[1]
        body = archive.read("agentos-work/" + path)
        pin = delivery["identity"]["files"][path]
        assert (len(body), sha(body)) == (pin["bytes"], pin["sha256"])
        assert body == (work_module.SKILL / path).read_bytes()
        guide = body.decode()
        assert "agents/<role>/tasks/<id>/" in guide
        assert "RESULT.md" in guide and "REVIEW.md" in guide
        assert "external journal defaults to NONE" in guide
        link = re.search(r"\[reconcile the result\]\(([^)#]+)#([^)]*)\)", top)
        assert link and link[1] == path
        heading = "Reconcile the result"
        assert link[2] == heading.lower().replace(" ", "-")
        assert guide.splitlines().count("## " + heading) == 1
        procedure = guide.split("## " + heading, 1)[1].split("\n## ", 1)[0]
        assert "latest relevant journal event" in procedure
        assert "local checks, test stand results, target installation and user acceptance" in procedure
        assert "hold only the affected claim" in procedure
        assert "next owner and next action" in procedure
        assert "agentos project verify-closeout --root ROOT --task TASK" in procedure
        assert "single-chat-development.md" in archive.read(
            "agentos-work/references/session-orchestration.md").decode()
    assert filemap(project) == before


def test_both_branch_routes_resolve_to_the_same_pinned_return_procedure(tmp_path, capsys):
    target = tmp_path / "work.zip"
    assert cli.main(["work", "bundle", "--output", str(target)]) == 0
    identity = json.loads(capsys.readouterr().out)["identity"]
    guide_path = Path("references/session-orchestration.md")
    with zipfile.ZipFile(target) as archive:
        source = archive.read("agentos-work/" + guide_path.as_posix())
        assert sha(source) == identity["files"][guide_path.as_posix()]["sha256"]
        guide = source.decode()
        for entry in (Path("SKILL.md"), Path("references/single-chat-development.md")):
            carrier = archive.read("agentos-work/" + entry.as_posix()).decode()
            match = re.search(r"\[branch return procedure\]\(([^)#]+)#([^)]*)\)", carrier)
            assert match is not None
            assert entry.parent / match[1] == guide_path
            headings = re.findall(r"^## (.+)$", guide, re.MULTILINE)
            assert [h for h in headings if h.lower().replace(" ", "-") == match[2]] == [
                "Read and decide on branch returns"
            ]


@pytest.mark.parametrize("change", ["changed", "missing", "extra", "symlink"])
def test_work_identity_refuses_unreviewed_tree_bytes(tmp_path, monkeypatch, change):
    tree = tmp_path / "work"
    shutil.copytree(work_module.SKILL, tree)
    monkeypatch.setattr(work_module, "SKILL", tree)
    target = tree / "SKILL.md"
    if change == "changed":
        target.write_bytes(target.read_bytes() + b"\nUnreviewed bytes.\n")
    elif change == "missing":
        target.unlink()
    elif change == "extra":
        (tree / "extra.md").write_text("Unreviewed bytes.")
    else:
        data = target.read_bytes()
        target.unlink()
        other = tmp_path / "elsewhere.md"
        other.write_bytes(data)
        target.symlink_to(other)
    with pytest.raises(GateError):
        work_module.identity()


def store_at(root, run="fixture"):
    return RunStore(root, run, clock=lambda: datetime(2030, 1, 1, tzinfo=UTC))


def test_new_packet_pins_materialized_method_and_does_not_repin_on_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", no_effects)
    store = store_at(tmp_path)
    request = {"event_id": "init", "chief_id": "lead", "objective": "Review the synthetic catalog"}
    store.create(request)
    packet = store.packet(kind="chief-bootstrap")
    source = packet["source"]
    assert len(source["policy_text"]) <= 16000
    assert source["work"]["external_journal"]["content_materialized"] is True
    assert source["work"]["identity"] == work_module.verified()[0]
    assert store.status()["chief_adoption"]["work_method"]["agent_read_observation"] == "NOT_RECORDED"
    before = store.file.read_bytes()
    monkeypatch.setattr(chief_profile, "default_source", no_effects)
    monkeypatch.setattr(work_module, "verified", no_effects)
    reopened = store_at(tmp_path)
    assert reopened.create(request)["committed"] is False
    assert reopened.packet(kind="chief-bootstrap") == packet
    assert store.file.read_bytes() == before


def test_old_snapshot_remains_exact_without_current_work_installation(tmp_path, monkeypatch):
    files = {"session_orchestration/chief_profile.py": "ab" * 32}
    text = "Retained synthetic prior Chief method."
    legacy = {"package_version": "0.8.0rc2081", "implementation": files,
              "implementation_sha256": digest(files), "policy_path": "docs/CHATGPT_CHIEF.md",
              "policy_text": text, "policy_sha256": sha(text.encode())}
    store = store_at(tmp_path)
    request = {"event_id": "init", "chief_id": "lead", "objective": "Continue the prior scope",
               "chief_source": legacy}
    store.create(request)
    packet = store.packet(kind="chief-bootstrap")
    before = store.file.read_bytes()
    monkeypatch.setattr(work_module, "verified", no_effects)
    monkeypatch.setattr(chief_profile, "default_source", no_effects)
    reopened = store_at(tmp_path)
    assert reopened.create(request)["committed"] is False
    assert reopened.packet(kind="chief-bootstrap") == packet
    assert packet["source"] == legacy and "work" not in packet["source"]
    assert "work_method" not in reopened.status()["chief_adoption"]
    assert reopened.file.read_bytes() == before


def deliver(store):
    at = "2030-01-01T00:00:00+00:00"
    url = "https://chatgpt.com/c/synthetic-work-method"
    def emit(name, **data):
        current = store.status()
        return store.apply({"event_id": name, "kind": name, "chief_id": "lead",
                            "expected_revision": current["revision"], "data": data})
    sent = emit("chief_bootstrap_send", generation=1, surface_ref="synthetic-tab",
                sender_ref="synthetic-starter", mode="chat_pro", model="6 Pro",
                user_message_count=0, checked_at=at, evidence="Observed synthetic empty composer", url=url)
    p = store.packet(kind="chief-bootstrap")
    emit("chief_bootstrap_readback", generation=1, attempt_id=sent["event_id"],
         surface_ref="synthetic-tab", outcome="delivered", checked_at=at,
         evidence="Observed synthetic first message and reply", url=url,
         packet_sha256=p["packet_sha256"], user_ref="synthetic-first-user",
         assistant_ref="synthetic-first-assistant", user_message_index=0, accepted_at=at)
    adopted = {"generation": 1, "identity": p["identity"], "url": url,
               **{name: p[name] for name in ("packet_sha256", "profile_sha256", "source_sha256")},
               "source_readback": {**{name: p["source"][name] for name in ("implementation_sha256", "policy_sha256")},
                                   "checked_at": at, "evidence": "Operator observed the synthetic method read"},
               "assistant_ref": "synthetic-first-assistant", "capabilities": {
                   key: "supported" for key in ("native_children", "model", "reasoning_effort", "fork_turns")},
               "checked_at": at, "evidence": "Operator observed the synthetic controls"}
    return emit, adopted, p


@pytest.mark.parametrize("reported", [False, True])
def test_method_read_observation_is_distinct_from_available_packet(tmp_path, reported):
    store = store_at(tmp_path)
    store.create({"event_id": "init", "chief_id": "lead", "objective": "Review synthetic method delivery"})
    emit, adopted, packet = deliver(store)
    if reported:
        adopted["source_readback"].update(
            external_journal_sha256=packet["source"]["work"]["external_journal"]["content_sha256"],
            work_content_digest=packet["source"]["work"]["identity"]["content_digest"])
        bad = deepcopy(adopted)
        bad["source_readback"]["external_journal_sha256"] = "ff" * 32
        with pytest.raises(GateError, match="chief_work_readback_mismatch"):
            emit("chief_adopt", **bad)
    emit("chief_adopt", **adopted)
    actual = store.status()["chief_adoption"]["work_method"]
    assert actual["agent_read_observation"] == ("REPORTED" if reported else "NOT_RECORDED")
    assert actual["behavior_compliance"] == "NOT_PROVEN"


def test_hired_parent_and_direct_native_helper_receive_same_retained_method(tmp_path, monkeypatch):
    store = store_at(tmp_path)
    store.create({"event_id": "init", "chief_id": "lead", "objective": "Review synthetic delivery"})
    emit, adopted, bootstrap = deliver(store)
    emit("chief_adopt", **adopted)
    emit("parent", parent_id="review-parent", mode="chat_pro", role="worker")
    emit("roadmap", items=[{"item_id": "review", "objective": "Review only the synthetic contract",
                           "criteria": ["All scoped findings returned"], "requirements": {},
                           "dependencies": [], "write_scope": []}])
    emit("assign", task_id="review-task", parent_id="review-parent", roadmap_item="review",
         objective="Review only the synthetic contract", write_scope=[], dependencies=[])
    parent = store.packet("review-task")
    helper = emit("chief_helper_intent", generation=1, role="contract_control", action="spawn_agent",
                  instruction="Review the synthetic contract and report concrete findings")
    helper_payload = json.loads(helper["arguments"]["message"])
    expected = bootstrap["source"]["work"]
    assert parent["work"] == helper_payload["work"] == expected
    assert "same retained method" in parent["work_instruction"]
    assert parent["work"]["external_journal"]["default_selection"] == "NONE"
    # This native-helper fixture now includes the full retained hygiene method.
    # Its 32 KiB source budget is separate from the unchanged 16 KiB Chief
    # first-message transport guard and the unchanged 64 KiB context limit.
    assert len(helper["arguments"]["message"].encode()) < 32 * 1024
    monkeypatch.setattr(work_module, "verified", no_effects)
    monkeypatch.setattr(chief_profile, "default_source", no_effects)
    assert store_at(tmp_path).packet("review-task") == parent


@pytest.mark.parametrize("legacy", [False, True])
def test_codex_actual_prompt_uses_frozen_method_without_current_package_or_provider(tmp_path, monkeypatch, legacy):
    from agent_os.session_launch import launch as real_launch
    from test_session_launch import Provider

    source = chief_profile.default_source()
    if legacy:
        source.pop("work")
    op = {"attempt_id": "synthetic-attempt", "prompt": "Inspect the isolated fixture",
          "role": "leaf", "write_scope": [], "development_level": 1,
          "required_capabilities": ["filesystem_read"], "acceptance": ["Concrete finding returned"],
          "requested": {}, "stop": None}
    lane = {"id": "synthetic-leaf", "workspace": str(tmp_path), "thread_id": None, "attempts": [op]}
    state = {"chief": {"source": source}, "codex_sessions": {lane["id"]: lane}}
    monkeypatch.setenv("AGENTOS_USER_HOME", str(tmp_path / "overlay"))
    op.update(at="2026-01-01T00:00:00Z", status="completed", observed_at="2026-01-01T00:00:05Z")
    store = SimpleNamespace(run_id="synthetic", root=tmp_path, file=tmp_path / "synthetic.json", _read=lambda: (deepcopy(state), [{"event_id": "fixture-init"}]))
    provider = Provider()
    receipts = []
    monkeypatch.setattr(codex_team, "StdioRpc", lambda *_args, **_kw: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(codex_team, "TeamProvider", lambda *_args, **_kw: provider)
    monkeypatch.setattr(codex_team, "CodexRunner", lambda *_args: SimpleNamespace(_environment=lambda: {}))
    monkeypatch.setattr(codex_team, "write_event", lambda *args: receipts.append(args[2:]))
    monkeypatch.setattr(codex_team, "launch", lambda request, transport, **kw:
                        real_launch(request, transport, clock=lambda: 100, **kw))
    monkeypatch.setattr(work_module, "verified", no_effects)
    monkeypatch.setattr(chief_profile, "default_source", no_effects)
    result = codex_team.execute_lane(store, "lead", lane, {"executor": {"approved_version": "1.0.0"}},
                                     {"codex": {"allowed_workspaces": [str(tmp_path)]}}, "/fixture/codex")
    assert result["status"] == "completed" and provider.trace[-1] == "dispatch"
    assert len(provider.envelope.encode()) < 64000
    contract = json.loads(provider.envelope.split("Retained task contract (no additional authority):\n")[1])
    if legacy:
        assert "work" not in contract["context"] and "work_instruction" not in contract["context"]
    else:
        assert contract["context"]["work"] == source["work"]
        assert contract["context"]["work"]["external_journal"]["default_selection"] == "NONE"
    assert receipts[-1][0] == "codex_outcome"
