"""Actual policy carriers and compatibility, without a physical cleanup engine."""
from copy import deepcopy
import json
from pathlib import Path
import zipfile

import pytest
from test_causal_guidance_loading import request as context_request
from test_session_launch import Provider, request as launch_request

from agent_os import context_gate, engineering_guidance, session_launch, work_module, workflow
from agent_os.safeio import GateError, filemap, sha
from agent_os.session_orchestration import chief_profile

ROOT = Path(__file__).resolve().parents[1]


def canonical_hygiene():
    # Read the owning source independently of the production section loader.
    text = (ROOT / "docs/PROCESS.md").read_text(encoding="utf-8")
    body = text.split("<!-- agentos:workspace-hygiene:start -->", 1)[1].split(
        "<!-- agentos:workspace-hygiene:end -->", 1)[0].strip()
    raw = body.encode("utf-8")
    return {"source": "docs/PROCESS.md#workspace-hygiene", "content": body,
            "content_bytes": len(raw), "content_sha256": sha(raw)}


def strings(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


def outbound(provider):
    return json.loads(provider.envelope.split("Retained task contract (no additional authority):\n", 1)[1])


def test_normal_entry_and_context_deliver_one_actual_body_without_owner_effects(tmp_path):
    expected = canonical_hygiene()
    before = filemap(tmp_path)
    direct = engineering_guidance.load()
    routed = workflow.route("project-change")["foundation_guidance"]
    for result in (direct, routed):
        assert result["workspace_hygiene"] == expected
        assert sum(expected["content"] in value for value in strings(result)) == 1
        assert result["writes"] == [] and result["authority_granted"] is False
        assert result["behavior_compliance"] == "NOT_PROVEN"
    for purpose in ("project-change", "continuation"):
        capsule = context_gate.build(tmp_path / "uncreated-owner", context_request(purpose))
        assert capsule["foundation_guidance"]["workspace_hygiene"] == expected
        assert len(json.dumps(capsule, ensure_ascii=False).encode()) <= context_gate.LIMIT
    assert filemap(tmp_path) == before


@pytest.mark.parametrize("with_goal", [False, True])
def test_report_gets_its_method_without_inventing_engineering_state(tmp_path, with_goal):
    request = context_request("project-report")
    if not with_goal:
        request.pop("goal")
    before = filemap(tmp_path)
    capsule = context_gate.build(tmp_path / "uncreated-owner", request)
    assert capsule["workspace_hygiene"] == canonical_hygiene()
    assert capsule["goal"] == request.get("goal")
    assert not {"foundation_guidance", "development", "microscope_binding"} & capsule.keys()
    assert capsule["authority_granted"] is False
    assert len(json.dumps(capsule, ensure_ascii=False).encode()) <= context_gate.LIMIT
    assert filemap(tmp_path) == before


def test_report_refuses_method_drift_during_the_read(tmp_path, monkeypatch):
    path = tmp_path / "PROCESS.md"
    path.write_bytes(engineering_guidance.PROCESS_PATH.read_bytes())
    monkeypatch.setattr(engineering_guidance, "PROCESS_PATH", path)
    original = engineering_guidance.workspace_hygiene
    reads = []

    def changing_source():
        if reads:
            text = path.read_text()
            path.write_text(text.replace("<!-- agentos:workspace-hygiene:end -->",
                                         "Changed instruction.\n<!-- agentos:workspace-hygiene:end -->"))
        reads.append(True)
        return original()

    monkeypatch.setattr(engineering_guidance, "workspace_hygiene", changing_source)
    with pytest.raises(GateError, match="context_workspace_hygiene_changed_during_read"):
        context_gate.build(tmp_path / "uncreated-owner", context_request("project-report"))
    assert len(reads) == 2


def test_report_receipt_is_invalid_after_actual_method_changes(tmp_path, monkeypatch):
    path = tmp_path / "PROCESS.md"
    path.write_bytes(engineering_guidance.PROCESS_PATH.read_bytes())
    monkeypatch.setattr(engineering_guidance, "PROCESS_PATH", path)
    request = context_request("project-report")
    original = context_gate.build(tmp_path / "uncreated-owner", request)
    receipt = {key: original[key] for key in ("session_id", "turn_id", "capsule_sha256")}
    receipt.update(event_kind="tool_result", event_ref="synthetic-report-readback")
    assert context_gate.verify(tmp_path, request, receipt)["status"] == "CURRENT_BINDING_MATCH"
    path.write_text(path.read_text().replace("<!-- agentos:workspace-hygiene:end -->",
                                            "Changed instruction.\n<!-- agentos:workspace-hygiene:end -->"))
    with pytest.raises(GateError, match="context_receipt_binding_mismatch"):
        context_gate.verify(tmp_path, request, receipt)


def test_explicit_hygiene_has_one_body_and_keeps_selected_content_contract():
    expected = canonical_hygiene()
    result = engineering_guidance.load("workspace-hygiene")
    assert result["source"] == expected["source"]
    assert result["content"].endswith(expected["content"])
    assert result["sections"][-1] == {k: v for k, v in expected.items() if k != "content"}
    assert sum(expected["content"] in value for value in strings(result)) == 1
    assert "workspace_hygiene" not in result


def test_fresh_codex_sends_exact_policy_without_mutating_the_authorized_request(tmp_path):
    request = launch_request(tmp_path)
    original = deepcopy(request)
    provider = Provider()
    session_launch.launch(request, provider, dispatch_claim=lambda: None,
                          fresh_codex_task=True, clock=lambda: 100)
    context = outbound(provider)["context"]
    assert context["workspace_hygiene"] == canonical_hygiene()
    assert context["project_planning_method"]["content"]
    assert request == original


@pytest.mark.parametrize("carrier", ["direct", "guidance", "work"])
@pytest.mark.parametrize("damage", ["content", "source", "bytes"])
def test_corrupt_retained_hygiene_refuses_before_provider_or_dispatch(tmp_path, carrier, damage):
    request = launch_request(tmp_path)
    if carrier == "direct":
        guide = engineering_guidance.load("project-planning")
        context = {"project_planning_method": guide["planning"],
                   "workspace_hygiene": guide["workspace_hygiene"]}
        method = context["workspace_hygiene"]
    elif carrier == "guidance":
        context = {"foundation_guidance": engineering_guidance.load()}
        method = context["foundation_guidance"]["workspace_hygiene"]
    else:
        context = {"work": chief_profile.default_source()["work"]}
        method = context["work"]["workspace_hygiene"]
    if damage == "content":
        method["content"] += "Unverified replacement"
    elif damage == "source":
        method["source"] = "docs/PROCESS.md#project-planning"
    else:
        method["content_bytes"] = True
    request["context"] = context
    provider = Provider()
    with pytest.raises(session_launch.LaunchError, match="retained_codex_"):
        session_launch.launch(request, provider, dispatch_claim=lambda: pytest.fail("claimed corrupt policy"),
                              fresh_codex_task=True)
    assert provider.trace == []


def test_hygiene_only_cannot_suppress_planning_or_silently_mix_a_new_source(tmp_path, monkeypatch):
    request = launch_request(tmp_path)
    request["context"] = {"workspace_hygiene": canonical_hygiene()}
    monkeypatch.setattr(engineering_guidance, "load", lambda *_args, **_kw: pytest.fail("mixed source"))
    provider = Provider()
    with pytest.raises(session_launch.LaunchError, match="retained_codex_hygiene_context_incomplete"):
        session_launch.launch(request, provider, dispatch_claim=lambda: pytest.fail("claimed incomplete policy"),
                              fresh_codex_task=True)
    assert provider.trace == []


@pytest.mark.parametrize("carrier", ["work", "foundation_guidance"])
def test_new_hygiene_carrier_cannot_drop_its_required_planning_body(tmp_path, monkeypatch, carrier):
    value = (chief_profile.default_source()["work"] if carrier == "work" else engineering_guidance.load())
    value.pop("planning")
    request = launch_request(tmp_path)
    request["context"] = {carrier: value}
    monkeypatch.setattr(engineering_guidance, "load", lambda *_args, **_kw: pytest.fail("repinned incomplete source"))
    provider = Provider()
    with pytest.raises(session_launch.LaunchError, match="retained_codex_"):
        session_launch.launch(request, provider, dispatch_claim=lambda: pytest.fail("claimed incomplete method"),
                              fresh_codex_task=True)
    assert provider.trace == []


@pytest.mark.parametrize("method", ["causal-debugging", "solution-integrity", "crystal-microscope"])
def test_selected_only_methods_keep_their_own_contract_without_a_new_planning_requirement(method):
    retained = engineering_guidance.load(method)
    assert session_launch.check_retained_codex_context({"foundation_guidance": retained}) is True


@pytest.mark.parametrize("legacy", [False, True])
def test_chief_continuation_forwards_exact_retained_body_without_installation_reload(monkeypatch, legacy):
    source = chief_profile.default_source()
    assert source["work"]["workspace_hygiene"] == canonical_hygiene()
    if legacy:
        source["work"].pop("workspace_hygiene")
    original = deepcopy(source)
    monkeypatch.setattr(work_module, "verified", lambda: pytest.fail("reloaded Work installation"))
    monkeypatch.setattr(engineering_guidance, "load", lambda *_args, **_kw: pytest.fail("repinned source"))
    carrier = chief_profile.work_delivery({"chief": {"source": source}})
    assert carrier["work"] == original["work"]
    assert source == original
    assert ("workspace_hygiene.content" in carrier["work_instruction"]) is not legacy


def test_portable_work_has_the_exact_owning_contract_and_no_cleanup_claim(tmp_path):
    result = work_module.bundle(tmp_path / "work.zip")
    relative = "references/WORKSPACE_HYGIENE.md"
    raw = (ROOT / "docs/WORKSPACE_HYGIENE.md").read_bytes()
    with zipfile.ZipFile(tmp_path / "work.zip") as archive:
        assert archive.read("agentos-work/" + relative) == raw
        manifest = json.loads(archive.read("agentos-work/BUILD.json"))
        assert manifest["files"][relative] == {"bytes": len(raw), "sha256": sha(raw)}
        assert relative in archive.read("agentos-work/SKILL.md").decode()
    assert result["installation"] == "NOT_PERFORMED"
    assert result["agent_read_observed"] is False


def test_frozen_optional_snapshot_rejects_changed_method_without_current_package(monkeypatch):
    value = chief_profile.default_source()["work"]
    monkeypatch.setattr(work_module, "verified", lambda: pytest.fail("looked up new package"))
    assert work_module.checked_snapshot(value) == value
    value["workspace_hygiene"]["content_sha256"] = "00" * 32
    with pytest.raises(GateError, match="work_hygiene_digest"):
        work_module.checked_snapshot(value)
