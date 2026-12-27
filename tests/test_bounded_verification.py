"""Behavior of the effect-free verification planner and its shipped entry points."""
import json
from pathlib import Path

import pytest

from agent_os import investigation as inv
from agent_os.safeio import GateError
from agent_os.work_module import SKILL, verified


def item(name, outcome="PASS", **fields):
    row = dict(id=name, outcome=outcome, input_key="a" * 64,
               last_key=None if outcome == "NEW" else "a" * 64,
               fresh=True, failed_repairs=0)
    return {**row, **fields}


def request(*rows):
    return {"schema": "agentos.verification/v1", "criteria": list(rows)}


def test_scope_and_stop():
    rows = [item("changed", input_key="b" * 64), item("sibling"),
            item("target", fresh=False), item("new", "NEW")]
    plan = inv.criterion_plan(request(*rows))
    assert plan["status"] == "OPEN"
    assert [c["action"] for c in plan["criteria"]] == [
        "CHECK", "SATISFIED", "CHECK", "CHECK"]
    assert inv.criterion_plan(request(item("a"), item("b")))["status"] == "STOP"
    assert plan["execution_authorized"] is False


def test_hold_cannot_be_erased_by_a_new_key():
    plan = inv.criterion_plan(request(
        item("uncertain", "UNKNOWN", input_key="b" * 64),
        item("blocked", "BLOCKED", fresh=False), item("neighbor", "NEW")))
    assert [r["action"] for r in plan["criteria"]] == ["RECONCILE", "HOLD", "CHECK"]
    assert plan["status"] == "OPEN"


def test_scoped_repair_then_review():
    row = item("transfer", "FAIL")
    first = inv.criterion_plan(request(row))["criteria"][0]
    assert (first["action"], first["microscope_depth"]) == ("REPAIR", 5)
    row.update(input_key="b" * 64)
    assert inv.criterion_plan(request(row))["criteria"][0]["action"] == "CHECK"
    row.update(last_key=row["input_key"], failed_repairs=1)
    assert inv.criterion_plan(request(row))["criteria"][0]["action"] == "REVIEW"


@pytest.mark.parametrize("bad", [
    {}, request(), request(item("x"), item("x")), request(item("x", fresh=1)),
    request(item("x", failed_repairs=False)), request(item("x", failed_repairs=-1)),
    request(item("x", last_key=None)), request(item("x", input_key="bad")),
    request(item("x", "NEW", failed_repairs=1)), request(item("x", "SKIP")),
    request(item("x", extra=True)), request(item("x", "NEW", last_key="b"*64)),
])
def test_reject_invalid(bad):
    with pytest.raises(GateError):
        inv.criterion_plan(bad)


def test_cli_and_work(tmp_path, capsys):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(request(item("x"))))
    assert inv.main(["--verification-plan", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "STOP"
    path.write_text("{}")
    assert inv.main(["--verification-plan", str(path)]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "BLOCKED"
    verified()
    method = (Path(__file__).resolve().parents[1] / "docs/PROCESS.md").read_text()
    policy = method.split("### Bound verification to the outcome")[1].split("### Development level")[0]
    work = (SKILL / "SKILL.md").read_text()
    for term in ("Low", "depth 5", "--verification-plan", "repair", "criteria"):
        assert term in policy and term in work
