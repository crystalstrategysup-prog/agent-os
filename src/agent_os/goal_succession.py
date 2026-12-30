"""Review supplied role observations without launching or modifying sessions."""
import re

from .safeio import GateError

GOALS = {"none", "active", "blocked", "paused", "complete", "unknown"}
PARENTS = {"lead": "architect", "dispatcher": "lead", "worker": "dispatcher"}


def _require(condition):
    if not condition:
        raise GateError("invalid_succession_plan")


def _id(value):
    return type(value) is str and re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", value)


def _ids(value):
    return (type(value) is list and len(value) <= 500
            and all(_id(item) for item in value) and len(set(value)) == len(value))


def _handover(value):
    _require(type(value) is dict and set(value) == {
        "docs_current", "reconciled", "old_retired", "attempted_blockages", "successor"})
    _require(all(type(value[key]) is bool for key in
                 ("docs_current", "reconciled", "old_retired")))
    _require(_ids(value["attempted_blockages"]))
    successor = value["successor"]
    if successor is not None:
        _require(type(successor) is dict and set(successor) == {
            "session", "goal", "fresh_goal", "ack", "started"})
        _require(_id(successor["session"]) and type(successor["goal"]) is str
                 and successor["goal"] in GOALS
                 and all(type(successor[key]) is bool for key in ("fresh_goal", "ack", "started")))


def _decision(role):
    if role["goal"] == "paused":
        return "HOLD_OWNER_PAUSE", []
    if role["goal"] == "unknown" or role["activity"] == "unknown":
        return "VERIFY_STATE", []
    if role["effects"] != "clear":
        return "RECONCILE_EFFECTS", []
    if role["activity"] == "busy":
        return "WAIT_CURRENT_TURN", []
    if not role["ready"]:
        return ("WAIT_DEPENDENCY" if role["blocked"] else "REVIEW_BACKLOG"), []
    if role["goal"] == "none":
        return "SET_GOAL", ["SET_VERIFIABLE_GOAL", "DISPATCH_READY_WORK"]
    if role["goal"] == "complete":
        return "ASSIGN_NEXT_GOAL", ["SET_VERIFIABLE_GOAL", "DISPATCH_READY_WORK"]
    if role["goal"] == "active":
        return "CONTINUE_READY_WORK", ["DISPATCH_READY_WORK"]
    handover = role.get("handover")
    if handover is None or not handover["docs_current"]:
        return "REFRESH_HANDOVER", ["REVIEW_DOCUMENTATION", "RETAIN_ORIGINAL_GOAL_AND_REMAINDER"]
    if not handover["reconciled"]:
        return "RECONCILE_OLD_SESSION", ["RECONCILE_WRITERS_AND_UNCERTAIN_EFFECTS"]
    if not handover["old_retired"]:
        return "RETIRE_OLD_WRITER", ["CONFIRM_OLD_WRITER_RELEASED"]
    successor = handover["successor"]
    if successor is None:
        if role["blockage"] in handover["attempted_blockages"]:
            return "ESCALATE_REPEAT", ["REVIEW_UNCHANGED_BLOCKAGE"]
        return "LAUNCH_SUCCESSOR", ["RUN_SESSION_LAUNCH_PREFLIGHT", "CREATE_DISTINCT_SESSION",
                                    "SET_FRESH_ACTIVE_GOAL", "VERIFY_ACK_AND_OBSERVED_START"]
    if successor["goal"] != "active" or not successor["fresh_goal"]:
        return "REVIEW_SUCCESSOR_GOAL", ["REVIEW_UNCHANGED_BLOCKAGE"]
    if not successor["ack"] or not successor["started"]:
        return "VERIFY_SUCCESSOR_START", ["VERIFY_ACK_AND_OBSERVED_START"]
    return "ARCHIVE_OLD_SESSION", ["RETAIN_ARCHIVE_AND_PERMANENT_ROLE_ID", "VERIFY_TRANSFER_RECEIPT"]


def succession_plan(request):
    """Return one-level-down advice on supplied facts. No scheduler is created.

    Times are integer seconds on one clock. ``old_retired`` means released
    writer ownership. ``fresh_goal`` requires a distinct verified Goal identity.
    Neither field grants authority or deletes the previous session.
    """
    _require(type(request) is dict and set(request) == {
        "schema", "now", "architect_last_review", "roles"})
    _require(request["schema"] == "agentos.succession/v1")
    current, last = request["now"], request["architect_last_review"]
    _require(type(current) is int and type(last) is int and 0 <= last <= current)
    roles = request["roles"]
    _require(type(roles) is list and 1 <= len(roles) <= 200)
    by_id, sessions = {}, set()
    required = {"id", "kind", "parent", "session", "goal", "activity", "effects",
                "ready", "blocked", "blockage"}
    for role in roles:
        _require(type(role) is dict and required <= set(role)
                 and set(role) <= required | {"handover"})
        _require(_id(role["id"]) and role["id"] not in by_id
                 and _id(role["session"]) and role["session"] not in sessions)
        _require(type(role["kind"]) is str and role["kind"] in {"architect", *PARENTS})
        _require(type(role["goal"]) is str and role["goal"] in GOALS)
        _require(type(role["activity"]) is str and role["activity"] in {"idle", "busy", "unknown"})
        _require(type(role["effects"]) is str and role["effects"] in {"clear", "pending", "unknown"})
        _require(_ids(role["ready"]) and _ids(role["blocked"])
                 and not set(role["ready"]) & set(role["blocked"]))
        _require(role["blockage"] is None or _id(role["blockage"]))
        _require(role["goal"] != "blocked" or role["blockage"] is not None)
        if "handover" in role:
            _handover(role["handover"])
        by_id[role["id"]] = role
        sessions.add(role["session"])
    _require(sum(role["kind"] == "architect" for role in roles) == 1)
    successors = set()
    for role in roles:
        if role["kind"] == "architect":
            _require(role["parent"] is None and role["goal"] == "none" and "handover" not in role)
        else:
            parent = role["parent"]
            _require(_id(parent) and parent in by_id
                     and by_id[parent]["kind"] == PARENTS[role["kind"]])
        successor = role.get("handover", {}).get("successor")
        if successor is not None:
            sid = successor["session"]
            _require(sid not in sessions and sid not in successors)
            successors.add(sid)
    # A ready work ID names one assignment, not the parent's whole backlog.
    claims = set()
    for role in roles:
        _require(not claims.intersection(role["ready"]))
        claims.update(role["ready"])
    decisions = []
    for role in roles:
        if role["kind"] == "architect":
            action = "REVIEW_DOCUMENTATION" if current - last >= 3600 else "MONITOR"
            if role["activity"] == "busy":
                action = "WAIT_CURRENT_TURN"
            elif role["activity"] == "unknown" or role["effects"] != "clear":
                action = "VERIFY_STATE"
            steps = (["REVIEW_BOARD_AND_RESULTS", "UPDATE_DOCUMENTATION", "INSTRUCT_LEAD"]
                     if action == "REVIEW_DOCUMENTATION" else [])
        else:
            action, steps = _decision(role)
            # A successor cannot delegate using a retired supervisor's identity.
            ancestor = by_id[role["parent"]]
            while ancestor["kind"] != "architect":
                if ancestor["goal"] == "paused":
                    action, steps = "HOLD_OWNER_PAUSE", []
                    break
                if ancestor.get("handover", {}).get("old_retired"):
                    action, steps = "VERIFY_SUPERVISOR_TRANSFER", []
                ancestor = by_id[ancestor["parent"]]
        decisions.append({"id": role["id"], "session": role["session"],
                          "owner": role["parent"], "action": action, "steps": steps,
                          "ready": role["ready"], "blocked": role["blocked"]})
    return {"schema": "agentos.succession-plan/v1", "execution_authorized": False,
            "architect_interval_seconds": 3600, "roles": decisions}
