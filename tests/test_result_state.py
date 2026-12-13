"""Materialized local reports stay tied to the reviewed result."""
from __future__ import annotations

import pytest
from test_continuation_dispatch import closed
from test_foundation import documents, prepared, review, start
from test_foundation import setup as foundation_setup

from agent_os import continuation
from agent_os import project as p
from agent_os.safeio import GateError, atomic_json, filemap

setup = foundation_setup


def test_result_state_preserves_scope_and_owner(setup):
    root = setup[0]
    task = closed(setup)
    result = p.verify_closeout(root, task)
    state = result["result_state"]
    assert result["status"] == state["local_assessment"] == "PASS"
    assert state["result_document"] == state["required_documents"] == "CURRENT"
    assert state["handoff"] == "VERIFIED"
    assert state["next_owner"] == "independent-reviewer"
    assert state["external_runtime_proven"] is False
    assert "expected_markdown" not in state


@pytest.mark.parametrize("missing", [True, False])
def test_drift_blocks_new_continuation_and_preserves_changes(setup, missing):
    root, home, _ = setup
    task = closed(setup)
    path = root / f"docs/agentos/results/{task}.md"
    original = path.read_bytes()
    if missing:
        path.unlink()
    else:
        path.write_bytes(original + b"Additional notes")
    before = filemap(root)
    result = p.verify_closeout(root, task)
    state = result["result_state"]
    assert result["status"] == "BLOCKED"
    assert state["result_document"] == ("MISSING" if missing else "CHANGED")
    assert state["expected_markdown"].encode() == original
    assert state["local_assessment"] == "PASS"
    assert filemap(root) == before
    with pytest.raises(GateError, match="continuation_source_or_contract_stale"):
        continuation.reconcile(home, root, task)
    path.write_bytes(original)
    assert continuation.reconcile(home, root, task)["state"] == "PENDING"


def test_report_and_review_cannot_drift_together(setup):
    root = setup[0]
    task = closed(setup)
    record = p.load_task(root, task)
    record["closeout"]["review"]["next_step"] = "Changed"
    atomic_json(p.task_path(root, task), record)
    path = root / f"docs/agentos/results/{task}.md"
    path.write_bytes(path.read_bytes().replace(b"New task entry.", b"Changed"))
    result = p.verify_closeout(root, task)
    assert result["status"] == "BLOCKED"
    assert result["result_state"]["result_document"] == "CURRENT"
    assert result["result_state"]["handoff"] == "UNVERIFIABLE"
    assert "expected_markdown" not in result["result_state"]
    assert result["result_state"]["next_step"] is None


def test_close_preserves_author_text_and_pending_target(setup):
    root = setup[0]
    task = prepared(setup)
    assert p.run_check(root, task, "unit")["status"] == "PASS"
    path = root / f"docs/agentos/results/{task}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(b"Existing notes")
    packet = review(setup, task)
    packet.update(deployment_status="pending_target_verification",
                  limitations="Ограничение\nПроверить на устройстве")
    with pytest.raises(GateError, match="result_document_conflict"):
        p.close(root, task, packet)
    assert path.read_bytes() == b"Existing notes"
    assert p.load_task(root, task)["status"] != "CLOSED"
    path.rename(path.with_suffix(".notes"))
    assert p.close(root, task, packet)["status"] == "CLOSED"
    state = p.verify_closeout(root, task)["result_state"]
    assert state["deployment_status"] == "pending_target_verification"
    assert state["external_runtime_proven"] is False
    assert state["limitations"] == packet["limitations"]


@pytest.mark.parametrize("missing", [True, False])
def test_incomplete_review_or_different_owner_cannot_direct_work(setup, missing):
    root = setup[0]
    task = closed(setup)
    record = p.load_task(root, task)
    if missing:
        del record["closeout"]["review"]["next_step"]
    else:
        record["closeout"]["continuation"]["next_owner"] = "wrong-reader"
    atomic_json(p.task_path(root, task), record)
    result = p.verify_closeout(root, task)
    assert result["status"] == "BLOCKED"
    assert result["result_state"]["handoff"] == "UNVERIFIABLE"
    assert result["result_state"]["next_owner"] is None
    assert result["result_state"]["next_step"] is None


def test_resumed_task_writes_its_first_report_at_revision_two(setup):
    root, home, answers = setup
    task = start(setup)
    p.checkpoint(root, task, "Pause", "Resume for revision two")
    p.next_turn(root, home, session_id="s", previous_turn="t", turn_id="t2", task_id=task)
    p.enter(root, answers, session_id="s", turn_id="t2", user_home=home, resume_task=task)
    assert p.load_task(root, task)["revision"] == 2
    assert documents(setup, task)["status"] == "READY"
    assert p.run_check(root, task, "unit")["status"] == "PASS"
    assert p.close(root, task, review(setup, task))["status"] == "CLOSED"
    assert p.verify_closeout(root, task)["status"] == "PASS"
    (root / "code.py").write_bytes(b"changed")
    result = p.verify_closeout(root, task)
    assert "source_changed_after_close" in result["errors"]
    assert result["result_state"]["local_assessment"] == "BLOCKED"
