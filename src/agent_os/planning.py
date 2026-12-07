"""Proportional planning on direct reads and canonical project work.

A requirement needs no project or user home. A proposed action comes only from
an explicit input; neither form is an execution, readiness or acceptance gate.
"""

METHOD = "project-planning"
RULE = (
    "Name the requested outcome, the next feasible action and how to check its result. "
    "For a simple task this is one step. For complex work, use the existing plan, "
    "accepted inputs and a separate check of the joined result."
)


def describe(*, outcome=None, action=None, criteria=None):
    result = {
        "required": True,
        "method": METHOD,
        "rule": RULE,
        "status": "REQUIRED",
        "authority_granted": False,
    }
    if outcome is not None:
        result.update(outcome=outcome, criteria=list(criteria or ()), next_action=action)
        result["status"] = "PROPOSED" if action is not None and criteria else "ACTION_REQUIRED"
    return result
