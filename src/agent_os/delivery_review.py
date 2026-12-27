"""Read-only review of the next useful attempt on a supplied outcome graph."""
import re

from .safeio import GateError


def _require(ok):
    if not ok:
        raise GateError("invalid_delivery_plan")


def _name(value):
    return type(value) is str and re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", value)


def _worker(worker):
    if worker is None:
        return []
    _require(type(worker) is dict and set(worker) == {"requested", "observed", "goal"})
    requested, observed = worker["requested"], worker["observed"]
    _require(_name(requested) and (observed is None or _name(observed)))
    _require(type(worker["goal"]) is bool)
    issues = [] if worker["goal"] else ["SET_GOAL"]
    if observed is None:
        issues.append("VERIFY_WORKER_TURN")
    elif requested != observed:
        issues.append("REVIEW_EFFORT_MISMATCH")
    return issues


def _order(lanes):
    """Reject a missing or cyclic prerequisite before making suggestions."""
    remaining = dict(lanes)
    while remaining:
        ready = [name for name, row in remaining.items()
                 if not any(key in remaining for key in row["requires"])]
        _require(ready)
        for name in ready:
            yield name
            del remaining[name]


def delivery_plan(request):
    """Combine freshness and explicit dependencies without dispatch or acceptance."""
    from .investigation import criterion_plan

    _require(type(request) is dict and set(request) == {
        "schema", "leadership", "criteria", "lanes", "reuse"})
    mode = request["leadership"]
    _require(request["schema"] == "agentos.delivery/v1"
             and mode in ("standard", "handoff", "critical"))
    checks = criterion_plan({"schema": "agentos.verification/v1",
                             "criteria": request["criteria"]})
    facts = {c["id"]: c for c in request["criteria"]}
    decisions = {c["id"]: c for c in checks["criteria"]}
    lanes = request["lanes"]
    _require(type(lanes) is dict and set(lanes) == set(facts))
    for row in lanes.values():
        _require(type(row) is dict and set(row) == {"requires", "worker", "event"})
        deps = row["requires"]
        _require(type(deps) is list and len(deps) <= len(lanes)
                 and all(_name(k) and k in lanes for k in deps)
                 and len(set(deps)) == len(deps))
        _require(row["event"] in ("none", "rehearsable", "rehearsed", "live_only"))

    # Reuse is optional. Each demonstration needs its own input and check.
    pair = request["reuse"]
    if pair is not None:
        _require(type(pair) is dict and set(pair) == {"recipe", "first", "variant"})
        recipe, first, variant = (pair[k] for k in ("recipe", "first", "variant"))
        _require(all(_name(k) and k in lanes for k in (recipe, first, variant))
                 and len({recipe, first, variant}) == 3
                 and facts[first]["input_key"] != facts[variant]["input_key"]
                 and all(recipe in lanes[k]["requires"] for k in (first, variant)))

    current, review, next_up = set(), {}, set()
    for name in _order(lanes):
        lane, decision = lanes[name], decisions[name]
        pending = [k for k in lane["requires"] if k not in current]
        action, event = decision["action"], lane["event"]
        issues = _worker(lane["worker"])
        # Preserve uncertain effects even if a parent is stale or a worker changed.
        if action not in ("RECONCILE", "HOLD"):
            if pending:
                action = "WAIT_DEPENDENCY"
            elif action == "SATISFIED":
                current.add(name)
            elif action == "CHECK" and issues:
                action = "REVIEW_ASSIGNMENT"
            elif action == "CHECK" and event != "none":
                action = "SIMULATE_ISOLATED" if event == "rehearsable" else "AWAIT_LIVE_EVIDENCE"
        if action in ("CHECK", "SIMULATE_ISOLATED", "REPAIR", "REVIEW") and not issues:
            next_up.add(name)
        review[name] = {**decision, "action": action, "pending": pending,
                       "assignment_review": issues}

    complete = len(current) == len(lanes) and not any(r["assignment_review"] for r in review.values())
    leadership = {"standard": "EXECUTION_LEAD", "critical": "CRITICAL_LEAD",
                  "handoff": "ARCHITECT_FINAL_REVIEW" if complete else "EXECUTION_LEAD"}
    return {"schema": "agentos.delivery-plan/v1", "execution_authorized": False,
            "status": "REVIEW_RESULT" if complete else "OPEN",
            "lead": leadership[mode], "next_candidates": [k for k in facts if k in next_up],
            "lanes": [review[k] for k in facts],
            "reuse_evidence": None if pair is None else all(k in current for k in pair.values())}
