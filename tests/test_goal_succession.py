import copy
import json
from pathlib import Path

import pytest

from agent_os.goal_succession import succession_plan
from agent_os.investigation import main
from agent_os.safeio import GateError


@pytest.fixture
def snapshot():
    roles = []
    for kind, parent in [("architect", None), ("lead", "architect"),
                         ("dispatcher", "lead"), ("worker", "dispatcher")]:
        roles.append(dict(id=kind, kind=kind, parent=parent, session="session-" + kind,
                          goal="none" if parent is None else "active", activity="idle",
                          effects="clear", ready=[] if parent is None else ["task-" + kind],
                          blocked=[], blockage=None))
    return dict(schema="agentos.succession/v1", now=3600, architect_last_review=0, roles=roles)


def blocked_role(snapshot):
    role = snapshot["roles"][1]
    role.update(goal="blocked", blockage="W1", blocked=["task-live"])
    return role


def result(snapshot, index=1):
    return succession_plan(snapshot)["roles"][index]


def handover():
    return dict(docs_current=True, reconciled=True, old_retired=True,
                attempted_blockages=[], successor=None)


def successor(**overrides):
    return dict(session="new-lead", goal="active", fresh_goal=True, ack=True,
                started=True, **overrides)


def test_hourly_architect_and_independent_lane(snapshot):
    blocked_role(snapshot)["ready"] = []
    report = succession_plan(snapshot)
    assert report["roles"][0]["action"] == "REVIEW_DOCUMENTATION"
    assert report["roles"][1]["action"] == "WAIT_DEPENDENCY"
    assert report["roles"][3]["action"] == "CONTINUE_READY_WORK"
    assert report["architect_interval_seconds"] == 3600
    assert not report["execution_authorized"]
    snapshot["now"] = 3599
    assert result(snapshot, 0)["action"] == "MONITOR"


def test_successor_sequence_and_archive_only_after_observed_start(snapshot):
    role = blocked_role(snapshot)
    assert result(snapshot)["action"] == "REFRESH_HANDOVER"
    role["handover"] = handover()
    role["handover"]["reconciled"] = False
    assert result(snapshot)["action"] == "RECONCILE_OLD_SESSION"
    role["handover"].update(reconciled=True, old_retired=False)
    assert result(snapshot)["action"] == "RETIRE_OLD_WRITER"
    role["handover"]["old_retired"] = True
    assert result(snapshot)["action"] == "LAUNCH_SUCCESSOR"
    role["handover"]["successor"] = successor()
    role["handover"]["successor"]["started"] = False
    assert result(snapshot)["action"] == "VERIFY_SUCCESSOR_START"
    role["handover"]["successor"]["started"] = True
    assert result(snapshot)["action"] == "ARCHIVE_OLD_SESSION"
    assert result(snapshot)["owner"] == "architect"


@pytest.mark.parametrize("key,value,action", [
    ("goal", "paused", "HOLD_OWNER_PAUSE"),
    ("goal", "unknown", "VERIFY_STATE"),
    ("activity", "busy", "WAIT_CURRENT_TURN"),
    ("activity", "unknown", "VERIFY_STATE"),
    ("effects", "unknown", "RECONCILE_EFFECTS"),
    ("effects", "pending", "RECONCILE_EFFECTS"),
])
def test_do_not_replace_pause_busy_or_uncertain_effects(snapshot, key, value, action):
    role = blocked_role(snapshot)
    role["handover"] = handover()
    role[key] = value
    assert result(snapshot)["action"] == action


def test_same_blockage_does_not_create_replacement_loop(snapshot):
    role = blocked_role(snapshot)
    role["handover"] = handover()
    role["handover"]["attempted_blockages"] = ["W1"]
    assert result(snapshot)["action"] == "ESCALATE_REPEAT"
    role["handover"]["successor"] = successor()
    role["handover"]["successor"]["goal"] = "blocked"
    assert result(snapshot)["action"] == "REVIEW_SUCCESSOR_GOAL"


def test_goal_identity_must_be_fresh(snapshot):
    role = blocked_role(snapshot)
    role["handover"] = handover()
    role["handover"]["successor"] = successor()
    role["handover"]["successor"]["fresh_goal"] = False
    assert result(snapshot)["action"] == "REVIEW_SUCCESSOR_GOAL"


@pytest.mark.parametrize("goal,action", [("none", "SET_GOAL"), ("complete", "ASSIGN_NEXT_GOAL")])
def test_ready_work_requires_a_goal(snapshot, goal, action):
    snapshot["roles"][3]["goal"] = goal
    assert result(snapshot, 3)["action"] == action


@pytest.mark.parametrize("fault", ["extra", "clock", "boolean_clock", "duplicate_session", "hierarchy",
                                  "architect_goal", "same_successor", "missing_blockage", "overlap"])
def test_invalid_inputs_are_refused(snapshot, fault):
    role = blocked_role(snapshot)
    if fault == "extra":
        snapshot["execute"] = True
    elif fault == "clock":
        snapshot["architect_last_review"] = 3601
    elif fault == "boolean_clock":
        snapshot["now"] = True
    elif fault == "duplicate_session":
        role["session"] = snapshot["roles"][0]["session"]
    elif fault == "hierarchy":
        snapshot["roles"][3]["parent"] = "architect"
    elif fault == "architect_goal":
        snapshot["roles"][0]["goal"] = "active"
    elif fault == "same_successor":
        role["handover"] = handover()
        role["handover"]["successor"] = successor()
        role["handover"]["successor"]["session"] = role["session"]
    elif fault == "missing_blockage":
        role["blockage"] = None
    else:
        role["blocked"] = role["ready"][:]
    with pytest.raises(GateError, match="invalid_succession_plan"):
        succession_plan(snapshot)


def test_pure_function_does_not_modify_observations(snapshot):
    original = copy.deepcopy(snapshot)
    succession_plan(snapshot)
    assert snapshot == original


def test_public_cli(snapshot, tmp_path, capsys):
    path = tmp_path / "succession.json"
    path.write_text(json.dumps(snapshot))
    assert main(["--succession-plan", str(path)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["schema"] == "agentos.succession-plan/v1"
    assert output["roles"][0]["action"] == "REVIEW_DOCUMENTATION"
    snapshot["now"] = -1
    path.write_text(json.dumps(snapshot))
    assert main(["--succession-plan", str(path)]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "invalid_succession_plan"


def test_documented_example():
    path = Path(__file__).resolve().parents[1] / "docs" / "WORK_COORDINATION.md"
    snippet = path.read_text().split("### Hourly succession example")[1].split("```json")[1].split("```")[0]
    result = succession_plan(json.loads(snippet))
    assert not result["execution_authorized"]
    assert result["roles"][0]["action"] == "REVIEW_DOCUMENTATION"


def test_branch_pause_retirement_and_duplicate_assignment():
    doc = (Path(__file__).parents[1] / "docs/WORK_COORDINATION.md").read_text()
    data = json.loads(doc.split("### Hourly succession example")[1].split("```json")[1].split("```")[0])
    lead = data["roles"][1]
    child = dict(lead, id="dispatch", kind="dispatcher", parent=lead["id"],
                 session="dispatch-old", ready=["isolated"], goal="active")
    data["roles"].append(child)
    lead.update(goal="paused")
    assert succession_plan(data)["roles"][-1]["action"] == "HOLD_OWNER_PAUSE"
    lead.update(goal="blocked", handover=dict(docs_current=True, reconciled=True,
                old_retired=True, attempted_blockages=[], successor=None))
    assert succession_plan(data)["roles"][-1]["action"] == "VERIFY_SUPERVISOR_TRANSFER"
    child["ready"] = lead["ready"]
    with pytest.raises(GateError):
        succession_plan(data)
