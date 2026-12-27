import json
from pathlib import Path

import pytest

from agent_os.delivery_review import delivery_plan
from agent_os.investigation import main
from agent_os.safeio import GateError


@pytest.fixture
def plan(tmp_path, monkeypatch):
    # Run the shipped static example in a private directory, never user input.
    path = Path(__file__).resolve().parents[1] / "docs" / "WORK_COORDINATION.md"
    snippet = path.read_text().split("### Optional delivery planner")[1].split("```python")[1].split("```")[0]
    monkeypatch.chdir(tmp_path)
    exec(snippet, {})
    return json.loads(Path("PLAN.json").read_text())


def complete(plan):
    for row in plan["criteria"]:
        row.update(last_key=row["input_key"], outcome="PASS")


def test_cli_and_evidence(plan, capsys):
    assert main(["--delivery-plan", "PLAN.json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["next_candidates"] == ["walk", "sprint", "midnight"]
    assert result["lanes"][-1]["action"] == "SIMULATE_ISOLATED"
    assert not result["execution_authorized"] and not result["reuse_evidence"]


@pytest.mark.parametrize("mode,lead", [("handoff", "ARCHITECT_FINAL_REVIEW"),
                                       ("standard", "EXECUTION_LEAD"),
                                       ("critical", "CRITICAL_LEAD")])
def test_lead_and_stale_recipe(plan, mode, lead):
    plan["leadership"] = mode
    complete(plan)
    result = delivery_plan(plan)
    assert result["lead"] == lead and result["reuse_evidence"]
    assert result["status"] == "REVIEW_RESULT" and not result["next_candidates"]
    plan["criteria"][0]["input_key"] = "a" * 64
    result = delivery_plan(plan)
    assert result["next_candidates"] == ["recipe"]
    assert result["lanes"][1]["pending"] == ["recipe"]
    assert not result["reuse_evidence"]
    assert result["lead"] != "ARCHITECT_FINAL_REVIEW"


@pytest.mark.parametrize("state", ["rehearsed", "live_only"])
def test_keep_live_open(plan, state):
    plan["lanes"]["midnight"]["event"] = state
    plan["criteria"][0]["outcome"] = "BLOCKED"
    result = delivery_plan(plan)
    assert [r["action"] for r in result["lanes"]] == [
        "HOLD", "WAIT_DEPENDENCY", "WAIT_DEPENDENCY", "AWAIT_LIVE_EVIDENCE"]
    assert result["status"] == "OPEN"


def test_independent_work_and_unknown_effect(plan):
    complete(plan)
    plan["criteria"][0]["outcome"] = "BLOCKED"
    plan["criteria"][1].update(outcome="UNKNOWN", input_key="b" * 64)
    plan["criteria"][3]["fresh"] = False
    result = delivery_plan(plan)
    assert result["next_candidates"] == ["midnight"]
    assert next(r for r in result["lanes"] if r["id"] == "walk")["action"] == "RECONCILE"


@pytest.mark.parametrize("observed,issue", [(None, "VERIFY_WORKER_TURN"),
                                            ("medium", "REVIEW_EFFORT_MISMATCH")])
def test_worker_reuse(plan, observed, issue):
    plan["lanes"]["walk"]["worker"].update(observed=observed, goal=False)
    result = delivery_plan(plan)
    assert result["lanes"][1]["assignment_review"] == ["SET_GOAL", issue]
    assert result["next_candidates"] == ["sprint", "midnight"]


def test_failure_keeps_focused_review(plan):
    complete(plan)
    plan["criteria"][1].update(outcome="FAIL", failed_repairs=1)
    row = delivery_plan(plan)["lanes"][1]
    assert row["action"] == "REVIEW" and row["microscope_depth"] == 5


@pytest.mark.parametrize("fault", ["cycle", "missing", "same", "copy", "unlinked", "extra", "bad_goal"])
def test_invalid_plan(plan, fault, capsys):
    if fault == "cycle":
        plan["lanes"]["recipe"]["requires"] = ["walk"]
    if fault == "missing":
        del plan["lanes"]["sprint"]
    if fault == "same":
        plan["reuse"]["variant"] = "walk"
    if fault == "copy":
        plan["criteria"][2]["input_key"] = plan["criteria"][1]["input_key"]
    if fault == "unlinked":
        plan["lanes"]["sprint"]["requires"] = []
    if fault == "extra":
        plan["live"] = True
    if fault == "bad_goal":
        plan["lanes"]["walk"]["worker"]["goal"] = "true"
    Path("bad.json").write_text(json.dumps(plan))
    assert main(["--delivery-plan", "bad.json"]) == 2
    assert json.loads(capsys.readouterr().out)["error"] == "invalid_delivery_plan"
    with pytest.raises(GateError):
        delivery_plan(plan)


def test_default_guidance_includes_the_delivery_route():
    from agent_os.engineering_guidance import load

    result = load()
    assert "--delivery-plan" in result["content"]
    assert "WORK_COORDINATION.md#outcome-delivery" in result["content"]
