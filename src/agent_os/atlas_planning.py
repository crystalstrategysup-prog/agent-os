"""Read-only planning projection of existing, evidence-bound Atlas work records."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

SCHEMA = "agentos.atlas-planning/v1"
HELD = {"BLOCKED", "PAUSED", "UNKNOWN", "CANCELLED"}


def _closure(seeds, edges):
    found = set()
    pending = list(seeds)
    while pending:
        key = pending.pop()
        if key not in found:
            found.add(key)
            pending.extend(edges[key])
    return found


def _inherited_inputs(works, children, roots):
    """External stage prerequisites gate descendants; an internal child is a join condition."""
    # Preorder intervals let us distinguish a stage's own descendants from
    # external inputs without scanning the entire subtree for every edge.
    starts, ends = {}, {}
    stack = [(key, False) for key in reversed(roots)]
    while stack:
        key, exiting = stack.pop()
        if exiting:
            ends[key] = len(starts)
        else:
            starts[key] = len(starts)
            stack.append((key, True))
            stack.extend((child, False) for child in reversed(children[key]))
    inherited = {}
    for key in starts:
        parent = works[key]["parent_id"]
        gates = {} if parent is None else inherited[parent].copy()
        if parent is not None:
            for dep in works[parent]["depends_on"]:
                if not starts[parent] <= starts[dep] < ends[parent]:
                    gates[dep] = parent
        inherited[key] = gates
    return inherited


def _completion_graph(works, children, inherited):
    # To accept a container, its children must be accepted or cancelled. A
    # cancelled explicit prerequisite, on the other hand, never satisfies it.
    edges = {
        key: [
            dep
            for dep in (*work["depends_on"], *inherited[key])
            if works[dep]["state"] != "ACCEPTED"
        ]
        + [
            child
            for child in children[key]
            if works[child]["state"] not in {"ACCEPTED", "CANCELLED"}
        ]
        for key, work in works.items()
    }
    sorter = TopologicalSorter(edges)
    try:
        sorter.prepare()
    except CycleError:
        pass  # graphlib still yields all work independent of the cycles.
    unresolved = set(works)
    while sorter.is_active():
        ready = sorter.get_ready()
        unresolved.difference_update(ready)
        sorter.done(*ready)
    return edges, unresolved


def _criterion_checks(work):
    accepted = set(work["derived"]["accepted_criterion_ids"])
    decisions = {decision["criterion_id"]: decision for decision in work["acceptance"]}
    checks = []
    for criterion in work["criteria"]:
        key = criterion["id"]
        decision = decisions.get(key)
        checks.append(
            {
                **criterion,
                "current_decision": "ACCEPTED" if key in accepted else "OPEN",
                "last_recorded_decision": decision,
            }
        )
    return checks


def _proofs(work):
    return [
        {
            name: proof[name]
            for name in (
                "id",
                "check_id",
                "actor",
                "at",
                "scope",
                "environment",
                "subjects",
                "receipt",
                "result",
            )
        }
        for proof in work["evidence"]
    ]


def _unknown(text):
    normalized = text.strip().upper()
    return not normalized or normalized == "UNKNOWN" or normalized.startswith("UNKNOWN:")


def _assessment(work, works, children, inherited, cycles, active, basis, overlaps):
    key, state = work["id"], work["state"]
    problems = []
    if state in {"ACCEPTED", "CANCELLED"}:
        return "RECORDED_" + state, problems
    if not basis["current_for_planning"]:
        problems.append({"code": "CURRENT_SOURCE_REQUIRED"})
    if key in cycles:
        problems.append({"code": "COMPLETION_CYCLE_OR_DEPENDENT"})
    parent = work["parent_id"]
    while parent is not None:
        ancestor = works[parent]
        if ancestor["state"] in HELD:
            problems.append(
                {"code": "ANCESTOR_HOLD", "work_id": parent, "state": ancestor["state"]}
            )
        parent = ancestor["parent_id"]
    if state in HELD or work["blocker"] is not None:
        problems.append({"code": "RECORDED_HOLD", "state": state, "blocker": work["blocker"]})
    waiting = [dep for dep in work["depends_on"] if works[dep]["state"] != "ACCEPTED"]
    if waiting:
        problems.append({"code": "PREREQUISITES_NOT_ACCEPTED", "work_ids": waiting})
    for dep, declared_by in inherited[key].items():
        if works[dep]["state"] != "ACCEPTED":
            problems.append(
                {
                    "code": "ANCESTOR_PREREQUISITE_NOT_ACCEPTED",
                    "work_id": dep,
                    "declared_by": declared_by,
                    "state": works[dep]["state"],
                }
            )
    if not work["criteria"] or any(_unknown(c["text"]) for c in work["criteria"]):
        problems.append({"code": "OWNER_CRITERIA_REQUIRED"})
    if basis["mode"] == "projection" and not work["criteria"] and not work["depends_on"]:
        problems.append({"code": "UPSTREAM_EXECUTION_CONTRACT_UNQUALIFIED"})
    if _unknown(work["objective"]) or _unknown(work["outcome"]):
        problems.append({"code": "OBSERVABLE_OUTCOME_REQUIRED"})
    if _unknown(work["next_action"]["actor"]) or _unknown(work["next_action"]["action"]):
        problems.append({"code": "OWNED_NEXT_ACTION_REQUIRED"})
    if problems:
        return "HELD", problems
    if children[key]:
        if all(works[i]["state"] in {"ACCEPTED", "CANCELLED"} for i in children[key]):
            return "CHECK_PARENT_OUTCOME", problems
        return "OPEN_CONTAINER", problems
    if state == "REVIEW":
        return "AWAITING_REVIEW", problems
    if state == "DOING":
        return "RECORDED_DOING", problems
    if _unknown(work["assigned_to"]) or _unknown(work["writer"]):
        problems.append({"code": "OWNER_REQUIRED"})
    conflicts = [
        other["id"]
        for other in active
        if other["id"] != key
        and any(overlaps(a, b) for a in work["write_scope"] for b in other["write_scope"])
    ]
    if conflicts:
        problems.append({"code": "ACTIVE_WRITE_SCOPE_CONFLICT", "work_ids": conflicts})
    return ("HELD" if problems else "ELIGIBLE_LEAF"), problems


def planning_view(snapshot, basis, selected_work, atlas):
    """Interpret canonical validated data without changing state or accepting work."""
    model = snapshot["atlas"]
    works = {w["id"]: w for w in model["works"]}
    children = defaultdict(list)
    roots = []
    for work in works.values():
        if work["parent_id"] is None:
            roots.append(work["id"])
        else:
            children[work["parent_id"]].append(work["id"])
    atlas.require(selected_work is None or selected_work in works, "UNKNOWN_WORK")
    selected = _closure([selected_work], children) if selected_work else set(works)
    inherited = _inherited_inputs(works, children, roots)
    edges, unresolved = _completion_graph(works, children, inherited)
    # Accepted inputs remain evidence-bearing handoffs even after their edges
    # cease to block scheduling. Include prerequisite chains outside the branch.
    required_inputs = {
        key: set(edges[key]).union(work["depends_on"], inherited[key])
        for key, work in works.items()
    }
    prerequisites = _closure(selected, required_inputs) - selected
    pins = {pin["path"]: pin for pin in model["source_pins"]}
    path_to_goal = []
    ancestor = selected_work
    while ancestor is not None:
        work = works[ancestor]
        path_to_goal.append(
            {
                "id": ancestor,
                "depends_on": work["depends_on"],
                "objective": work["objective"],
                "outcome": work["outcome"],
                "criteria": _criterion_checks(work),
            }
        )
        ancestor = work["parent_id"]
    path_to_goal.reverse()
    active = [w for w in works.values() if w["state"] in atlas.ACTIVE and w["write_scope"]]
    rows, eligible = [], []
    project = model["project"]
    for key, work in works.items():
        if key not in selected:
            continue
        assessment, gaps = _assessment(
            work, works, children, inherited, unresolved, active, basis, atlas.overlaps
        )
        if assessment == "ELIGIBLE_LEAF":
            eligible.append(key)
        cancelled = [c for c in children[key] if works[c]["state"] == "CANCELLED"]
        rows.append(
            {
                "id": key,
                "parent_id": work["parent_id"],
                "children": children[key],
                "objective": work["objective"],
                "outcome": work["outcome"],
                "criteria": _criterion_checks(work),
                "basis_sha256": work["derived"]["basis_sha256"],
                "evidence": _proofs(work),
                "artifact_pins": [
                    {name: art[name] for name in ("id", "path", "sha256", "bytes", "role")}
                    for art in work["artifacts"]
                ],
                "work_record_pin": pins[model["work_paths"][key]],
                "state": work["state"],
                "recorded_result": work["result"],
                "remaining": work["remaining"],
                "writer": work["writer"],
                "assigned_to": work["assigned_to"],
                "write_scope": work["write_scope"],
                "depends_on": [
                    {"id": dep, "state": works[dep]["state"]} for dep in work["depends_on"]
                ],
                "next_action": work["next_action"],
                "ancestor_prerequisites": [
                    {"id": dep, "declared_by": owner, "state": works[dep]["state"]}
                    for dep, owner in inherited[key].items()
                ],
                "assessment": assessment,
                "reasons": gaps,
                "completion_cycle_or_dependent_inputs": [
                    dep for dep in edges[key] if dep in unresolved
                ],
                "cancelled_children_requiring_coverage_review": cancelled,
                "work_path": model["work_paths"][key],
            }
        )
    next_row = next((r for r in rows if r["assessment"] == "ELIGIBLE_LEAF"), None)
    if next_row is None and basis["current_for_planning"]:
        next_row = next(
            (r for r in rows if r["assessment"] in {"CHECK_PARENT_OUTCOME", "AWAITING_REVIEW"}),
            None,
        )
    first = (
        None
        if next_row is None
        else {
            "work_id": next_row["id"],
            "assessment": next_row["assessment"],
            "next_action": next_row["next_action"],
            "outcome": next_row["outcome"],
        }
    )
    return {
        "schema": SCHEMA,
        "status": "PLANNING_VIEW",
        "output_complete": True,
        "project_id": project["id"],
        "objective": project["objective"],
        "source_writer": basis.get("current_binding_writer", project["writer"]),
        "authority_ref": project["authority_ref"],
        "read_scope": "NOT_DECLARED_BY_ATLAS_WORK_RECORD",
        "assignment_gate": "RECHECK_CURRENT_INPUTS_SCOPE_ACCESS_AND_WRITER_BEFORE_DISPATCH",
        "path_to_selected_work": path_to_goal,
        "snapshot_basis": basis,
        "root_ids": roots,
        "selected_work": selected_work,
        "works": rows,
        "external_prerequisites": [
            {
                "id": k,
                "state": works[k]["state"],
                "parent_id": works[k]["parent_id"],
                "work_record_pin": pins[model["work_paths"][k]],
                "basis_sha256": works[k]["derived"]["basis_sha256"],
                "result": works[k]["result"],
                "criteria": _criterion_checks(works[k]),
                "evidence": _proofs(works[k]),
                "next_action": works[k]["next_action"],
            }
            for k in works
            if k in prerequisites
        ],
        "eligible_leaf_ids": eligible,
        "first_action": first,
        "next_owner": basis.get("current_binding_writer", project["writer"])
        if first is None
        else first["next_action"]["actor"],
        "coverage": {
            "inventory_status": model["coverage"]["status"],
            "scope": "DECLARED_INVENTORY_ONLY",
            "original_goal_acceptance": "NOT_DETERMINED_BY_PLANNING",
        },
        "next_step": (
            "Use the existing assignment or review path for the selected result."
            if first
            else "Inspect the named gaps, recorded work and source basis with the current writer."
        ),
        "writes": [],
        "dispatch_performed": False,
        "authority_granted": False,
    }


def read_plan(workspace, registry_path, project_key, selected_work=None):
    registry = workspace.load_registry(registry_path)
    workspace.require(project_key in registry, "WORKSPACE_UNKNOWN_PROJECT")
    entry = registry[project_key]
    root = workspace.local_path(entry["root"], directory=True)
    raw = workspace.nav.read_selected(root, entry["binding"], 512 * 1024)
    record = workspace.nav.parse(raw)
    workspace.require(isinstance(record, dict), "ATLAS_BINDING_REQUIRED")
    if record.get("schema") == "atlas.project/v1":
        workspace.require(record.get("mode") == "native", "PROJECTED_PLAN_REQUIRES_OWNING_BINDING")
        snapshot = workspace.atlas.load_project(root, entry["binding"])
        workspace.require(snapshot["atlas"]["project"] == record, "PLANNING_BINDING_CHANGED")
        basis = {
            "mode": "native",
            "current_for_planning": True,
            "source_check": "VALIDATED_NATIVE_INPUTS",
        }
    else:
        binding = workspace.import_matrix.binding_model(raw)
        output = root / binding["output"]
        pointer, snapshot = workspace.atlas.current_output(output)
        if pointer is None:
            return {
                "schema": SCHEMA,
                "status": "NO_CURRENT_VIEW",
                "output_complete": False,
                "source_writer": binding["project"]["writer"],
                "eligible_leaf_ids": [],
                "first_action": None,
                "next_step": "The existing writer can publish the selected matrix through its usual route.",
                "writes": [],
                "dispatch_performed": False,
                "authority_granted": False,
            }
        model = snapshot["atlas"]
        workspace.require(
            model["project"]["id"] == binding["project"]["id"], "WORKSPACE_VIEW_PROJECT_MISMATCH"
        )
        freshness = workspace.matrix_freshness(root, binding, snapshot)
        observed = workspace.nav.parse(workspace.nav.read_selected(output, "CURRENT.json", 16384))
        expected_ref = (
            binding["matrix"]["path"] + " pointer=" + binding["matrix"].get("pointer", "")
        )
        binding_matches = (
            model["project"].get("mode") == "projection"
            and model["project"]["source_ref"] == expected_ref
            and all(model["project"].get(key) == value for key, value in binding["project"].items())
        )
        current = freshness["status"] == "MATCHED" and observed == pointer and binding_matches
        basis = {
            "mode": "projection",
            "current_for_planning": current,
            "retained_release": pointer,
            "current_pointer_matched": observed == pointer,
            "owning_binding_matched": binding_matches,
            "matrix_check": freshness,
            "source_check": "SELECTED_MATRIX_ONLY",
            "current_binding_writer": binding["project"]["writer"],
        }
    workspace.require(
        workspace.nav.read_selected(root, entry["binding"], 512 * 1024) == raw,
        "PLANNING_BINDING_CHANGED",
    )
    basis.update(source_sha256=snapshot["atlas"]["source_sha256"], as_of=snapshot["atlas"]["as_of"])
    return planning_view(snapshot, basis, selected_work, workspace.atlas)


def command(argv, default_registry, workspace_context, output_limit):
    parser = argparse.ArgumentParser(prog="agentos atlas plan", allow_abbrev=False)
    parser.add_argument("project")
    parser.add_argument("--registry", type=Path, default=default_registry)
    parser.add_argument("--work", help="Select an exact work ID and its descendants")
    args = parser.parse_args(argv)
    with workspace_context() as workspace:
        try:
            result = read_plan(workspace, args.registry, args.project, args.work)
            encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) + 1 >= output_limit:
                rows = result["works"]
                candidate = next((row["id"] for row in rows if not row["children"]), rows[0]["id"])
                result = {
                    "schema": SCHEMA,
                    "status": "NARROW_SELECTION_REQUIRED",
                    "output_complete": False,
                    "project_id": result["project_id"],
                    "selected_work": args.work,
                    "total_selected": len(rows),
                    "source_sha256": result["snapshot_basis"]["source_sha256"],
                    "suggested_work_id": candidate,
                    "work_path": next(r["work_path"] for r in rows if r["id"] == candidate),
                    "next_step": "Select a narrower --work. For an oversized single row read its pinned native work record.",
                    "writes": [],
                    "dispatch_performed": False,
                    "authority_granted": False,
                }
                print(json.dumps(result, ensure_ascii=False))
                return 2
            print(encoded)
            return 0
        except (KeyError, TypeError, IndexError):
            # Retained output can come from an older/different schema. Missing
            # semantic fields are not evidence of an empty, executable plan.
            print(json.dumps({"status": "REFUSED", "code": "ATLAS_PLANNING_RECORD_SHAPE"}))
            return 1
        except (workspace.nav.Invalid, OSError, UnicodeError, RecursionError) as exc:
            print(
                json.dumps(
                    {
                        "status": "REFUSED",
                        "code": str(exc)
                        if isinstance(exc, workspace.nav.Invalid)
                        else type(exc).__name__,
                    }
                )
            )
            return 1
