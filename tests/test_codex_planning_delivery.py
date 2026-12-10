"""Check the actual outbound Codex carrier and durable start/continue semantics."""
import json
from copy import deepcopy
from types import SimpleNamespace

import pytest
from test_codex_launch import fixture, fixture_python_commands
from test_codex_team import batch, setup_run
from test_session_launch import Provider
from test_session_launch import request as launch_request

from agent_os import codex_launch, dispatch_gate, engineering_guidance, session_launch
from agent_os.config import default_config
from agent_os.safeio import GateError, digest, sha
from agent_os.session_hub import CodexRunner
from agent_os.session_orchestration import chief_profile, codex_team

NODE = {"work_id": "apply-discount", "basis_sha256": "12" * 32,
        "inputs": ["price-fixture#accepted-revision-3"], "outcome": "catalog-total.json for checkout",
        "receiver": "checkout reviewer"}


def contract(envelope):
    return json.loads(envelope.split("Retained task contract (no additional authority):\n", 1)[1])


def test_direct_new_codex_dispatch_sends_method_without_changing_request_or_claim(tmp_path, monkeypatch):
    req, binary, _trace = fixture(tmp_path)
    monkeypatch.setenv("AGENTOS_USER_HOME", str(tmp_path / "agentos-state"))
    monkeypatch.delenv("AGENT_OS_HOME", raising=False)
    claims = []
    monkeypatch.setattr(dispatch_gate, "claim", lambda prompt, **kw: claims.append(prompt))
    monkeypatch.setattr(codex_launch, "_commands", fixture_python_commands)
    config = default_config()
    config["codex"].update(executable=str(binary), default_workspace=str(tmp_path),
                           allowed_workspaces=[str(tmp_path)], launch_request=req, turn_timeout_seconds=3)
    result = CodexRunner(config).create_session(req["original_goal"])
    assert result.status == "turn_completed_unaccepted" and claims == [req["original_goal"]]
    receipts = list((tmp_path / "agentos-state/state/session-launch").glob("*.json"))
    assert len(receipts) == 1
    receipt = json.loads(receipts[0].read_text())
    assert receipt["request_sha256"] == digest(req)
    delivered = (tmp_path / "fixture-business-dispatched.txt").read_text()
    assert receipt["outbound_envelope_sha256"] == sha(delivered.encode())
    assert delivered.startswith(req["original_goal"])
    body = contract(delivered)
    assert body["scope"] == req["scope"] and body["acceptance"] == req["acceptance"]
    actual = body["context"]["project_planning_method"]
    assert actual == engineering_guidance.load("project-planning")["planning"]
    assert len(actual["content"].encode()) == actual["content_bytes"]
    assert "project_planning_method" not in req["context"]


def test_direct_retained_method_is_carried_verbatim_or_refused_before_start(tmp_path, monkeypatch):
    req = launch_request(tmp_path)
    retained = {"source": "docs/PROCESS.md#project-planning", "content": "Original retained planning method",
                "content_bytes": 33, "content_sha256": sha(b"Original retained planning method")}
    req["context"]["project_planning_method"] = retained
    monkeypatch.setattr(engineering_guidance, "load", lambda *_args: pytest.fail("repinned historical source"))
    provider = Provider()
    session_launch.launch(req, provider, dispatch_claim=lambda: None, fresh_codex_task=True, clock=lambda: 100)
    assert contract(provider.envelope)["context"]["project_planning_method"] == retained
    retained["content_sha256"] = "00" * 32
    untouched = Provider()
    with pytest.raises(session_launch.LaunchError, match="retained_codex_planning_source_invalid"):
        session_launch.launch(req, untouched, dispatch_claim=lambda: pytest.fail("claimed corrupt source"),
                              fresh_codex_task=True)
    assert untouched.trace == []


@pytest.mark.parametrize("context", [
    {"foundation_guidance": {"schema": "agentos.engineering-guidance/v1"}},
    {"work": {"identity": {}, "external_journal": {}}},
])
def test_empty_frozen_carriers_cannot_suppress_planning(tmp_path, context, monkeypatch):
    req = launch_request(tmp_path)
    req["context"] = context
    provider = Provider()
    with pytest.raises(session_launch.LaunchError, match="retained_codex_"):
        session_launch.launch(req, provider, dispatch_claim=lambda: pytest.fail("claimed malformed carrier"),
                              fresh_codex_task=True)
    assert provider.trace == []
    config = default_config()
    config["codex"].update(default_workspace=str(tmp_path), allowed_workspaces=[str(tmp_path)])
    monkeypatch.setattr(codex_launch, "StdioRpc", lambda *args: pytest.fail("opened transport for invalid carrier"))
    with pytest.raises(session_launch.LaunchError, match="retained_codex_"):
        CodexRunner(config).create_session(req["original_goal"], launch_request=req)


def test_current_work_and_historical_guidance_survive_without_installation_reload(tmp_path, monkeypatch):
    work = engineering_guidance.load()["work"]
    assert work["planning"]["content"]
    guidance = engineering_guidance.load("project-planning")
    legacy = {k: v for k, v in guidance.items()
              if k not in ("sections", "planning", "work", "microscope", "workspace_hygiene")}
    legacy["content"] = "Retained earlier planning guidance"
    raw = legacy["content"].encode()
    legacy.update(content_sha256=sha(raw), content_bytes=len(raw))
    monkeypatch.setattr(engineering_guidance, "load", lambda *args: pytest.fail("repinned retained source"))
    req = launch_request(tmp_path)
    for context in ({"work": work}, {"foundation_guidance": guidance}, {"foundation_guidance": legacy}):
        req["context"] = context
        provider = Provider()
        session_launch.launch(req, provider, dispatch_claim=lambda: None, fresh_codex_task=True, clock=lambda: 100)
        assert contract(provider.envelope)["context"] == context
    for damaged in ("content", "section", "planning"):
        broken = deepcopy(guidance)
        if damaged == "section":
            broken["sections"][-1]["content_sha256"] = "11" * 32
        elif damaged == "planning":
            broken["planning"]["content"] = "ref only"
        else:
            broken["content"] = "ref only"
        req["context"] = {"foundation_guidance": broken}
        provider = Provider()
        with pytest.raises(session_launch.LaunchError, match="retained_codex_"):
            session_launch.launch(req, provider, dispatch_claim=lambda: pytest.fail("claimed corrupt carrier"),
                                  fresh_codex_task=True)
        assert provider.trace == []


def observe_completion(store, actor, lane, _data, _config, _binary):
    attempt = lane["attempts"][-1]["attempt_id"]
    common = {"id": lane["id"], "attempt_id": attempt}
    controls = dict.fromkeys(("model", "effort", "speed"), "UNKNOWN")
    for kind, data in [
        ("codex_thread", {"thread_id": "original-thread", "configured": controls, "observed": controls}),
        ("codex_dispatch", {}),
        ("codex_turn", {"thread_id": "original-thread", "turn_id": "turn-" + attempt}),
        ("codex_outcome", {"status": "completed", "reason": "fixture_return", "result_sha256": digest(attempt)}),
    ]:
        codex_team.write_event(store, actor, kind, {**common, **data})


def test_new_continuation_reuses_scoped_choice_and_distinguishes_changed_node(tmp_path, monkeypatch):
    store = setup_run(tmp_path, monkeypatch)
    first = batch(store, 1)
    job = first["data"]["jobs"][0]
    job.update(plan_node=NODE, development_level=5, acceptance=[job["prompt"]])
    codex_team.submit(store, "codex-start", first, executor=observe_completion)
    followup = batch(store, 1, "followup")
    followup["data"]["jobs"][0]["prompt"] = "Check the consumer on that same revision"
    codex_team.submit(store, "codex-continue", followup, executor=observe_completion)
    prior = store._read()[0]["codex_sessions"]["worker-0"]["attempts"][-1]
    assert prior["development_level"] == 5 and prior["plan_node"] == NODE
    assert prior["criteria_source"] == "retained" and prior["acceptance"] == [job["prompt"]]
    recorded = store.file.read_bytes()
    assert not codex_team.submit(store, "codex-continue", followup)["dispatched"]
    assert store.file.read_bytes() == recorded
    changed = batch(store, 1, "next")
    changed["data"]["jobs"][0].update(plan_node={**NODE, "work_id": "invoice"})
    codex_team.submit(store, "codex-continue", changed, executor=observe_completion)
    state = store._read()[0]
    next_op = state["codex_sessions"]["worker-0"]["attempts"][-1]
    assert next_op["development_level"] == state["development_level"] and next_op["criteria_source"] == "goal_fallback"


def test_new_writer_needs_a_criterion_on_its_current_basis_before_dispatch(tmp_path, monkeypatch):
    store = setup_run(tmp_path, monkeypatch)
    command = batch(store, 1)
    job = command["data"]["jobs"][0]
    job.update(write_scope=["total.txt"], plan_node=NODE)
    forbidden = lambda *_args: pytest.fail("provider called without a usable criterion")
    with pytest.raises(GateError, match="codex_write_acceptance_required"):
        codex_team.submit(store, "codex-start", command, executor=forbidden)
    job["acceptance"] = [job["prompt"]]  # An explicit criterion may match the objective verbatim.
    codex_team.submit(store, "codex-start", command, executor=observe_completion)
    follow = batch(store, 1, "followup")
    follow["data"]["jobs"][0].update(write_scope=["total.txt"], plan_node={**NODE, "basis_sha256": "34" * 32})
    with pytest.raises(GateError, match="codex_write_acceptance_required"):
        codex_team.submit(store, "codex-continue", follow, executor=forbidden)


def test_legacy_event_replay_keeps_unversioned_defaults_and_bytes(tmp_path, monkeypatch):
    store = setup_run(tmp_path, monkeypatch)
    first = batch(store, 1)
    first["data"]["jobs"][0]["development_level"] = 5
    for index, command in enumerate([first, batch(store, 1, "followup")]):
        command["expected_revision"] = store.status()["revision"]
        command["data"]["execution_target"] = store._read()[0]["project_work"]["execution_target"]
        kind = "codex_continue" if index else "codex_start"
        store.apply({**command, "kind": kind})
        lane = store._read()[0]["codex_sessions"]["worker-0"]
        observe_completion(store, "chief", lane, None, None, None)
    before = store.file.read_bytes()
    reopened = type(store)(store.root, store.run_id)
    state = reopened._read()[0]
    attempt = state["codex_sessions"]["worker-0"]["attempts"][-1]
    assert "planning_version" not in attempt and "criteria_source" not in attempt
    assert attempt["development_level"] == state["development_level"]
    assert reopened.file.read_bytes() == before


@pytest.mark.parametrize("source_kind", ["current", "journal_only", "no_chief"])
def test_team_actual_carrier_keeps_frozen_source_and_leaf_contract(tmp_path, monkeypatch, source_kind):
    source = chief_profile.default_source()
    if source_kind == "journal_only":
        source["work"].pop("planning")
        source["work"].pop("workspace_hygiene")
    op = {"attempt_id": "test-attempt", "prompt": "Check the checkout total", "role": "leaf",
          "development_level": 2, "required_capabilities": ["filesystem_read"], "requested": {},
          "write_scope": [], "acceptance": ["Checkout reads the expected total"], "stop": None,
          "planning_version": 1, "criteria_source": "explicit", "plan_node": NODE}
    lane = {"id": "job", "workspace": str(tmp_path), "thread_id": None, "attempts": [op]}
    state = {"objective": "Customers see a consistent price", "chief": {"source": source},
             "codex_sessions": {"job": lane}}
    if source_kind == "no_chief":
        del state["chief"]
    monkeypatch.setenv("AGENTOS_USER_HOME", str(tmp_path / "overlay"))
    op.update(at="2026-01-01T00:00:00Z", status="completed", observed_at="2026-01-01T00:00:05Z")
    store = SimpleNamespace(run_id="run", root=tmp_path, file=tmp_path / "run.json", _read=lambda: (deepcopy(state), [{"event_id": "fixture-init"}]))
    provider = Provider()
    real_launch = session_launch.launch
    monkeypatch.setattr(codex_team, "launch", lambda req, adapter, **kw: real_launch(req, adapter, clock=lambda: 100, **kw))
    monkeypatch.setattr(codex_team, "StdioRpc", lambda *args, **kw: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(codex_team, "TeamProvider", lambda *args, **kw: provider)
    monkeypatch.setattr(codex_team, "write_event", lambda *args: None)
    monkeypatch.setattr(chief_profile, "default_source", lambda: pytest.fail("reloaded current installation"))
    monkeypatch.setattr(engineering_guidance, "load", lambda *_args, **_kw: pytest.fail("repinned method"))
    result = codex_team.execute_lane(store, "lead", lane, {"executor": {"approved_version": "1.0.0"}},
                                     {"codex": {"allowed_workspaces": [str(tmp_path)]}}, "/fixture/codex")
    assert result["status"] == "completed"
    body = contract(provider.envelope)
    assignment = body["context"]["assignment"]
    assert body["acceptance"] == op["acceptance"] and assignment["criteria_source"] == "explicit"
    assert assignment["original_objective"] == state["objective"] and assignment["plan_node"] == NODE
    assert assignment["inputs_verified"] is False and "remaining work" in assignment["return_instruction"]
    if source_kind != "no_chief":
        assert body["context"]["work"] == source["work"]
    assert assignment["method_source"] == ("work.planning" if source_kind == "current" else "NOT_RETAINED")
    if source_kind == "current":
        assert body["context"]["work"]["planning"]["content"]
    else:
        assert "planning" not in body["context"].get("work", {})
