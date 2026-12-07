"""Exercise the installed Atlas facade with synthetic native and upstream inputs."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from agent_os import atlas_module

EXAMPLE = Path(__file__).resolve().parents[1] / "modules/atlas/examples/workflow"


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False))


def tree(root):
    return {
        p.relative_to(root): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
        for p in root.rglob("*")
        if p.is_file()
    }


@pytest.fixture
def native(tmp_path):
    root = tmp_path / "native"
    shutil.copytree(EXAMPLE, root)
    registry = tmp_path / "registry.json"
    save(
        registry,
        {
            "schema": "atlas.workspace/v1",
            "projects": [{"key": "sample", "root": str(root), "binding": ".atlas/project.json"}],
        },
    )
    return root, registry


def work(root, key):
    return json.loads((root / ".atlas/work" / (key + ".json")).read_text())


def planned(root, key, parent=None, deps=(), scope=()):
    row = work(root, "W-03")
    event = {**row["events"][0], "kind": "CREATED"}
    row.update(
        id=key,
        parent_id=parent,
        state="PLANNED",
        blocker=None,
        events=[event],
        write_scope=list(scope),
        depends_on=list(deps),
    )
    path = root / ".atlas/work" / (key + ".json")
    save(path, row)
    project = root / ".atlas/project.json"
    document = json.loads(project.read_text())
    document["work_files"].append(path.relative_to(root).as_posix())
    save(project, document)
    return row


def run(registry, capsys, *args, code=0):
    before = tree(registry.parent)
    observed = atlas_module.dispatch(
        ["atlas", "--registry", str(registry), "plan", "sample", *args]
    )
    output = capsys.readouterr().out
    assert observed == code, output
    assert len(output.encode()) < atlas_module.MAX_STDOUT_BYTES
    assert tree(registry.parent) == before
    return json.loads(output)


def test_native_leaf_contract_includes_input_evidence_and_respects_write_scope(native, capsys):
    root, registry = native
    planned(root, "BRANCH")
    planned(root, "NEXT", "BRANCH", ["W-01"])
    planned(root, "AFTER", "BRANCH", ["NEXT"])
    planned(root, "CONFLICT", "BRANCH", scope=["src/batch.py"])
    result = run(registry, capsys, "--work", "BRANCH")
    assert result["eligible_leaf_ids"] == ["NEXT"]
    assert result["first_action"]["work_id"] == "NEXT" and result["dispatch_performed"] is False
    rows = {r["id"]: r for r in result["works"]}
    assert rows["NEXT"]["work_record_pin"]["path"].endswith("NEXT.json")
    assert (
        rows["NEXT"]["artifact_pins"][0]["sha256"]
        and rows["NEXT"]["criteria"][0]["required_scope"] == "RUNTIME"
    )
    assert rows["AFTER"]["reasons"][0]["work_ids"] == ["NEXT"]
    assert rows["CONFLICT"]["reasons"][0]["work_ids"] == ["W-02"]
    inputs = {r["id"]: r for r in result["external_prerequisites"]}
    assert (
        inputs["W-01"]["state"] == "ACCEPTED" and inputs["W-01"]["evidence"][0]["receipt"]["sha256"]
    )
    assert (
        result["source_writer"] == "integrator-demo"
        and len(result["snapshot_basis"]["source_sha256"]) == 64
    )
    leaf = run(registry, capsys, "--work", "NEXT")
    assert [row["id"] for row in leaf["path_to_selected_work"]] == ["BRANCH", "NEXT"]


def test_cross_hierarchy_wait_and_ancestor_hold_leave_disjoint_work_eligible(native, capsys):
    root, registry = native
    planned(root, "TOP")
    planned(root, "A", "TOP")
    planned(root, "A1", "A", ["B"])
    planned(root, "B", "TOP", ["A"])
    planned(root, "UNRELATED", "TOP")
    planned(root, "INSIDE-HOLD", "W-03")
    result = run(registry, capsys)
    rows = {r["id"]: r for r in result["works"]}
    assert result["eligible_leaf_ids"] == ["UNRELATED"]
    assert rows["A1"]["completion_cycle_or_dependent_inputs"] == ["B"]
    assert rows["B"]["completion_cycle_or_dependent_inputs"] == ["A"]
    assert rows["INSIDE-HOLD"]["reasons"][0] == {
        "code": "ANCESTOR_HOLD",
        "work_id": "W-03",
        "state": "BLOCKED",
    }


def test_children_finished_do_not_accept_parents_and_cancelled_is_not_accepted_input(
    native, capsys
):
    root, registry = native
    planned(root, "PARENT")
    accepted = work(root, "W-01")
    accepted["parent_id"] = (
        "PARENT"  # Parenthood is deliberately not part of the Atlas semantic/artifact basis.
    )
    save(root / ".atlas/work/W-01.json", accepted)
    cancelled = planned(root, "CANCEL", "PARENT")
    cancelled.update(state="CANCELLED", next_action=None)
    cancelled["events"][0]["kind"] = "CANCELLED"
    save(root / ".atlas/work/CANCEL.json", cancelled)
    planned(root, "CONSUMER", deps=["CANCEL"])
    result = run(registry, capsys, "--work", "PARENT")
    parent = next(row for row in result["works"] if row["id"] == "PARENT")
    assert parent["id"] == "PARENT" and parent["assessment"] == "CHECK_PARENT_OUTCOME"
    assert parent["criteria"][0]["current_decision"] == "OPEN"
    assert parent["cancelled_children_requiring_coverage_review"] == ["CANCEL"]
    assert result["first_action"]["assessment"] == "CHECK_PARENT_OUTCOME"
    assert run(registry, capsys, "--work", "CONSUMER")["eligible_leaf_ids"] == []


def test_plan_only_never_refreshes_or_treats_an_upstream_claim_as_accepted(tmp_path, capsys):
    root = tmp_path / "upstream"
    (root / ".atlas").mkdir(parents=True)
    (root / "source").mkdir()
    binding = {
        "schema": "atlas.upstream-binding/v1",
        "project": {
            "id": "SAMPLE",
            "title": "Sample",
            "objective": "Check one scenario",
            "writer": "owner",
            "authority_ref": "test",
            "scope_note": "synthetic",
        },
        "matrix": {"path": "source/matrix.json", "allowed_schema": "example/v1"},
        "history": {"paths": [], "directories": [], "coverage_note": "test"},
        "documents": [],
        "output": ".atlas/output",
    }
    save(root / ".atlas/upstream.json", binding)
    when = "2025-01-01T00:00:00Z"
    matrix = {
        "schema": "example/v1",
        "revision": 1,
        "updated_at": when,
        "steps": [{"id": "A", "parent_id": None, "title": "Inspect invoice"}],
        "events": [
            {"id": "EV1", "step_id": "A", "at": when, "status": "done", "executor_ids": ["owner"]}
        ],
        "actors": [{"id": "owner"}],
        "actor_updates": [],
        "actor_events": [],
        "activity_events": [],
    }
    save(root / "source/matrix.json", matrix)
    registry = tmp_path / "registry.json"
    save(
        registry,
        {
            "schema": "atlas.workspace/v1",
            "projects": [{"key": "sample", "root": str(root), "binding": ".atlas/upstream.json"}],
        },
    )
    assert run(registry, capsys)["status"] == "NO_CURRENT_VIEW"
    assert atlas_module.dispatch(["atlas", "--registry", str(registry), "refresh", "sample"]) == 0
    capsys.readouterr()
    result = run(registry, capsys)
    assert result["snapshot_basis"]["matrix_check"]["status"] == "MATCHED"
    assert result["works"][0]["state"] == "REVIEW" and result["eligible_leaf_ids"] == []
    assert "SOURCE_CLAIM" in result["works"][0]["recorded_result"]
    assert "UPSTREAM_EXECUTION_CONTRACT_UNQUALIFIED" in {
        g["code"] for g in result["works"][0]["reasons"]
    }
    matrix["revision"] = 2
    save(root / "source/matrix.json", matrix)
    stale = run(registry, capsys)
    assert stale["snapshot_basis"]["matrix_check"]["status"] == "CHANGED"
    assert (
        stale["snapshot_basis"]["current_for_planning"] is False and stale["first_action"] is None
    )
    (root / "source/matrix.json").unlink()
    assert run(registry, capsys)["snapshot_basis"]["matrix_check"]["status"] == "UNKNOWN"


def test_oversize_refuses_an_incomplete_execution_packet(native, capsys):
    root, registry = native
    row = planned(root, "WIDE")
    row["outcome"] = "x" * 19_000
    row["objective"] = "y" * 19_000
    save(root / ".atlas/work/WIDE.json", row)
    observed = run(registry, capsys, "--work", "WIDE", code=2)
    assert observed["status"] == "NARROW_SELECTION_REQUIRED" and not observed["output_complete"]
    assert "eligible_leaf_ids" not in observed and observed["work_path"].endswith("WIDE.json")


def test_stage_input_blocks_its_leaf_until_actual_acceptance(native, capsys):
    root, registry = native
    accepted = work(root, "W-01")
    working = work(root, "W-02")
    working["depends_on"] = []
    save(root / ".atlas/work/W-02.json", working)
    pending = {
        **accepted,
        "state": "PLANNED",
        "acceptance": [],
        "result": None,
        "events": [{**accepted["events"][0], "kind": "CREATED", "evidence_ids": []}],
        "next_action": {
            "actor": "integrator-demo",
            "action": "Check the input against the contract.",
        },
    }
    save(root / ".atlas/work/W-01.json", pending)
    planned(root, "STAGE", deps=["W-01"])
    planned(root, "BRANCH", "STAGE")
    planned(root, "CHILD", "BRANCH")
    planned(root, "INDEPENDENT")
    selected = run(registry, capsys, "--work", "CHILD")
    assert selected["eligible_leaf_ids"] == []
    assert {
        "code": "ANCESTOR_PREREQUISITE_NOT_ACCEPTED",
        "work_id": "W-01",
        "declared_by": "STAGE",
        "state": "PLANNED",
    } in selected["works"][0]["reasons"]
    assert selected["external_prerequisites"][0]["id"] == "W-01"
    assert run(registry, capsys, "--work", "INDEPENDENT")["eligible_leaf_ids"] == ["INDEPENDENT"]
    save(root / ".atlas/work/W-01.json", accepted)
    released = run(registry, capsys, "--work", "CHILD")
    assert released["eligible_leaf_ids"] == ["CHILD"]
    reference = released["external_prerequisites"][0]
    assert reference["state"] == "ACCEPTED" and reference["evidence"]
    for actual, source in zip(reference["evidence"], accepted["evidence"], strict=True):
        assert all(actual[k] == source[k] for k in ("check_id", "actor", "at", "receipt"))


def test_container_completion_input_does_not_block_its_own_provider(native, capsys):
    root, registry = native
    planned(root, "P", deps=["INTERNAL"])
    planned(root, "INTERNAL", "P")
    view = run(registry, capsys, "--work", "P")
    assert view["eligible_leaf_ids"] == ["INTERNAL"]
    assert view["works"][0]["reasons"][0]["work_ids"] == ["INTERNAL"]
