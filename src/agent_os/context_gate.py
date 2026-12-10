"""Explicit bounded context materialization; never a hook or authority grant.

Receipts compare current bytes with caller-supplied event references. They do
not authenticate provider events or prove that an agent followed instructions.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import planning, profile_adapter
from .safeio import (
    GateError,
    _parse_json,
    digest,
    identifier,
    read_json_input,
    sha,
    within,
)

PURPOSES = {
    "question", "search", "audit", "discovery", "project-change",
    "project-report", "project-snapshot", "continuation",
}
READS = {"question", "search", "audit", "discovery"}
LIMIT = 64 * 1024


def _text(value, name, limit=4000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise GateError("context_invalid_" + name)
    if profile_adapter.SECRET.search(value):
        raise GateError("context_secret_like_value_refused")
    return value


def _keys(values):
    if (not isinstance(values, list) or len(values) > 32
            or any(not isinstance(k, str) or not profile_adapter.KEY.fullmatch(k) for k in values)
            or len(set(values)) != len(values)):
        raise GateError("context_invalid_keys")
    return values


def _goal(value, required):
    if value is None and not required:
        return None
    fields = {"original", "scope", "acceptance", "known_answers", "authority_ref", "source_ref"}
    if (not isinstance(value, dict) or fields - set(value)
            or set(value) - fields - {"development", "diagnostic", "microscope", "next_action"}):
        raise GateError("context_goal_contract_required")
    for key in ["original", "scope", "authority_ref", "source_ref"]:
        _text(value[key], key)
    if "next_action" in value:
        _text(value["next_action"], "next_action")
    acceptance = value["acceptance"]
    if not isinstance(acceptance, list) or not 1 <= len(acceptance) <= 32:
        raise GateError("context_semantic_acceptance_required")
    for criterion in acceptance:
        _text(criterion, "criterion")
    answers = value["known_answers"]
    if not isinstance(answers, dict) or len(answers) > 64:
        raise GateError("context_invalid_known_answers")
    for key, answer in answers.items():
        _text(key, "answer_key", 200)
        _text(answer, "answer")
    return {**value, **checked_development_fields(value)}


def checked_development_fields(value: dict) -> dict:
    """Return portable selections suitable for the recipient's context goal."""
    fields = {}
    if "microscope" in value:
        from .microscope_module import normalize_investigation

        investigation = normalize_investigation(value["microscope"])
        _text(investigation["question"], "microscope_question")
        fields["microscope"] = investigation
    if "diagnostic" in value:
        from .project_diagnostics import normalize_selection

        diagnostic = normalize_selection(value["diagnostic"])
        for key in ("id", "scope", "reason"):
            _text(diagnostic[key], "diagnostic_" + key)
        _text(diagnostic["captured_development"]["scope"], "diagnostic_captured_scope", 200)
        fields["diagnostic"] = diagnostic
    if "development" in value:
        from .development_level import normalize

        choice = normalize(value["development"])
        _text(choice["scope"], "development_scope", 200)
        fields["development"] = choice
    return fields


def _bytes(home, relative):
    path = within(home, relative, allow_missing=False)
    if path.stat().st_nlink != 1:
        raise GateError("context_hardlink_refused")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise GateError("context_size_limit")
    text = data.decode("utf-8")
    if profile_adapter.SECRET.search(text):
        raise GateError("context_secret_like_value_refused")
    return data


def _task_development(source: dict) -> dict:
    """Read one explicitly selected task; never discover a task or grant entry."""
    from . import project
    from .development_level import effective
    from .project_diagnostics import context_selection

    if (not isinstance(source, dict) or set(source) != {"root", "task_id", "revision"}
            or type(source.get("revision")) is not int
            or not 1 <= source["revision"] <= 2147483647):
        raise GateError("context_development_source_invalid")
    root_value = _text(source.get("root"), "development_root")
    if not Path(root_value).is_absolute():
        raise GateError("context_development_source_absolute_root_required")
    task_id = identifier(source.get("task_id"))
    root = project.root_path(Path(root_value))
    current_project = project.load_project(root)
    task = project.load_task(root, task_id)
    project_id = identifier(current_project.get("id"))
    if task.get("project_id") != project_id:
        raise GateError("context_development_task_mismatch")
    if type(task.get("revision")) is not int or task["revision"] != source["revision"]:
        raise GateError("context_development_revision_mismatch")
    answers = task.get("answers")
    if not isinstance(answers, dict) or ("development" not in answers and "diagnostics" not in task and "microscope" not in answers):
        raise GateError("context_development_task_choice_missing")
    # A native diagnostic explicitly captures even the previously implicit
    # default. Other legacy tasks retain the existing choice-required contract.
    fields = {"development": effective(answers)}
    if "microscope" in answers:
        fields["microscope"] = answers["microscope"]
    diagnostic = context_selection(task)
    if diagnostic is not None:
        fields["diagnostic"] = diagnostic
    return {
        "root": str(root), "task_id": task_id, "revision": task["revision"],
        "project_id": project_id, "task_digest": digest(task),
        "project_digest": digest(current_project), **checked_development_fields(fields),
    }


def build(home: Path, request: dict) -> dict:
    """Return actual relevant text and its source binding, without writing files."""
    fields = {"schema", "session_id", "turn_id", "purpose", "profile_keys", "index_keys", "goal",
              "development_source"}
    if (not isinstance(request, dict) or set(request) - fields
            or request.get("schema") != "agentos.context-request/v1"):
        raise GateError("context_invalid_request")
    session = identifier(request.get("session_id"))
    turn = identifier(request.get("turn_id"))
    purpose = request.get("purpose")
    if not isinstance(purpose, str) or purpose not in PURPOSES:
        raise GateError("context_invalid_purpose")
    keys = _keys(request.get("profile_keys", []))
    index_keys = _keys(request.get("index_keys", []))
    if len(index_keys) > 8:
        raise GateError("context_index_limit")
    goal = _goal(request.get("goal"), purpose in {"project-change", "continuation"})
    task_source = None
    if "development_source" in request:
        if purpose in READS or goal is None:
            raise GateError("context_development_source_requires_project_goal")
        task_source = _task_development(request["development_source"])
        selected = task_source["development"]
        if "development" in goal and goal["development"] != selected:
            raise GateError("context_development_selection_mismatch")
        goal = {**goal, "development": selected}
        if "microscope" in goal and goal["microscope"] != task_source.get("microscope"):
            raise GateError("context_microscope_selection_mismatch")
        if "microscope" in task_source:
            goal = {**goal, "microscope": task_source["microscope"]}
        diagnostic = task_source.get("diagnostic")
        if "diagnostic" in goal and goal["diagnostic"] != diagnostic:
            raise GateError("context_diagnostic_selection_mismatch")
        if diagnostic is not None:
            goal = {**goal, "diagnostic": diagnostic}
    diagnostic = goal.get("diagnostic") if goal else None
    if diagnostic is not None:
        if purpose not in {"audit", "project-change", "continuation"}:
            raise GateError("context_diagnostic_requires_audit_or_project_goal")
        if "development" not in goal:
            raise GateError("context_diagnostic_saved_development_required")
    if (purpose in {"project-change", "continuation"} and "development" not in goal
            and {"level", "development_level"} & goal["known_answers"].keys()):
        # These legacy answer fields are hints, not a typed scoped choice.
        # Refuse the observed silent reset without guessing level or scope.
        raise GateError("context_development_source_or_selection_required")
    investigation = goal.get("microscope") if goal else None
    actual_plan = planning.describe(outcome=goal["original"], action=goal.get("next_action"),
                                    criteria=goal["acceptance"]) if goal else planning.describe()
    if purpose in READS and not keys and not index_keys and diagnostic is None and investigation is None:
        fast = {"schema": "agentos.context-capsule/v1", "status": "FAST_PATH",
                "purpose": purpose, "home_read": False, "intake_required": False,
                "planning": actual_plan, "authority_granted": False, "behavior_compliance": "NOT_PROVEN"}
        if len(json.dumps(fast, ensure_ascii=False).encode()) > LIMIT:
            raise GateError("context_size_limit")
        return fast

    foundation_guidance = None
    if purpose in {"project-change", "continuation"} or diagnostic is not None or investigation is not None:
        from .engineering_guidance import DIAGNOSTIC_METHOD, MICROSCOPE_METHOD, load

        def current_guidance():
            options = {"development": goal["development"]} if "development" in goal else {}
            if investigation is not None:
                options["investigation"] = investigation
            if diagnostic is not None:
                return load(DIAGNOSTIC_METHOD, **options)
            if purpose in READS and investigation is not None:
                return load(MICROSCOPE_METHOD, **options)
            return load(**options)

        foundation_guidance = current_guidance()

    report_hygiene = None
    if purpose == "project-report" and foundation_guidance is None:
        from .engineering_guidance import workspace_hygiene as read_workspace_hygiene

        # Reporting may have no goal and is not a project-change admission.
        # Supply only its applicable method, with no invented level/instrument.
        report_hygiene = read_workspace_hygiene()

    depends_on_profiles = bool(keys or index_keys)
    selected = (profile_adapter.context(home) if depends_on_profiles
                else {"status": "NOT_REQUESTED", "entries": []})
    if (keys or index_keys) and selected["status"] != "ACTIVE":
        raise GateError("selected_profile_context_unavailable:" + selected["status"])
    if selected["status"] not in {"ACTIVE", "NONE", "NOT_REQUESTED"}:
        raise GateError("selected_profile_context_unavailable:" + selected["status"])
    entries = {entry["key"]: entry for entry in selected["entries"]}
    needed = set(keys) | set(index_keys) | {key + "_sha256" for key in index_keys}
    if needed - entries.keys():
        raise GateError("context_selected_key_missing")
    documents, sources = [], {}
    budget = 0

    def read(relative, expected):
        nonlocal budget
        if not isinstance(expected, str) or len(expected) != 64:
            raise GateError("context_invalid_expected_hash")
        raw = _bytes(home, relative)
        if sha(raw) != expected:
            raise GateError("context_dependency_hash_mismatch:" + relative)
        if relative not in sources:
            budget += len(raw)
        if budget > LIMIT:
            raise GateError("context_size_limit")
        sources[relative] = expected
        return raw

    for key in index_keys:
        relative = entries[key]["value"]
        raw = read(relative, entries[key + "_sha256"]["value"])
        index = _parse_json(raw)
        if not isinstance(index, dict) or index.get("grants_authority") is not False:
            raise GateError("context_non_authoritative_index_required")
        applicable = index.get("applies_to")
        if applicable is not None:
            if (not isinstance(applicable, list)
                    or any(not isinstance(v, str) for v in applicable)
                    or purpose not in applicable):
                raise GateError("context_rule_not_applicable")
        rows = index.get("documents")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 16:
            raise GateError("context_invalid_index_documents")
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("path"), str)
                    or type(row.get("required")) is not bool):
                raise GateError("context_invalid_index_document")
            if not row["required"]:
                continue
            # Validate relative member before joining so absolute or traversal
            # paths cannot discard/escape the index directory.
            parent = within(home, relative).parent
            doc = within(parent, row["path"], allow_missing=False)
            doc_relative = doc.relative_to(home.resolve()).as_posix()
            content = read(doc_relative, row.get("sha256"))
            documents.append({"index_key": key, "path": doc_relative,
                              "sha256": sha(content), "content": content.decode("utf-8")})
    # Detect cooperative concurrent updates while collecting several files.
    if depends_on_profiles and profile_adapter.context(home) != selected:
        raise GateError("context_selection_changed_during_read")
    if any(sha(_bytes(home, path)) != expected for path, expected in sources.items()):
        raise GateError("context_dependency_changed_during_read")
    if foundation_guidance is not None and current_guidance() != foundation_guidance:
        raise GateError("context_foundation_guidance_changed_during_read")
    if report_hygiene is not None and read_workspace_hygiene() != report_hygiene:
        raise GateError("context_workspace_hygiene_changed_during_read")
    if task_source is not None:
        try:
            current_source = _task_development(request["development_source"])
        except (GateError, OSError, ValueError, KeyError) as exc:
            raise GateError("context_development_source_changed_during_read") from exc
        if current_source != task_source:
            raise GateError("context_development_source_changed_during_read")
    if goal:
        # The capsule already contains the actual goal. Point to it so a long
        # acceptance list is counted once against the existing output bound.
        actual_plan.update(outcome="/goal/original", criteria="/goal/acceptance",
                           next_action="/goal/next_action" if "next_action" in goal else None)
    body = {
        "schema": "agentos.context-capsule/v1", "status": "MATERIALIZED",
        "session_id": session, "turn_id": turn, "purpose": purpose,
        "request_sha256": digest(request), "planning": actual_plan,
        "profile_selection": {"status": selected["status"],
                              "selection_checked": depends_on_profiles,
                              "selection_digest": selected.get("selection_digest"),
                              "profile_hashes": selected.get("profile_hashes", {})},
        "entries": [entries[key] for key in sorted(needed)],
        "documents": documents, "dependency_hashes": sources, "goal": goal,
        "authority_granted": False, "native_hooks": "DISABLED",
        "behavior_compliance": "NOT_PROVEN",
    }
    if foundation_guidance is not None:
        body["foundation_guidance"] = foundation_guidance
        body["development"] = foundation_guidance["development"]
    if report_hygiene is not None:
        body["workspace_hygiene"] = report_hygiene
    if task_source is not None:
        body["development_source"] = task_source
        body["development"] = task_source["development"]
    if diagnostic is not None:
        body["diagnostic"] = diagnostic
        body["effective_level"] = 0
    if foundation_guidance is not None:
        # JSON pointers bind the instrument to the existing goal and source.
        # Do not copy a second task, generate a profile, or invent observations.
        body["microscope_binding"] = {
            "schema": "agentos.microscope-binding/v1",
            "instrument": "/foundation_guidance/microscope",
            "question": "/goal/microscope/question" if investigation is not None else "/goal/original",
            "depth": "/goal/microscope/depth" if investigation is not None else None,
            "scope": "/goal/scope",
            "acceptance": "/goal/acceptance",
            "source_ref": "/goal/source_ref",
            "development": "/development",
            "task_source": "/development_source" if task_source is not None else None,
            "diagnostic": "/diagnostic" if diagnostic is not None else None,
            "profile": None,
            "profile_unknown_reason": "No profile is supplied by context materialization.",
            "execution_evidence": None,
            "execution_unknown_reason": "Context binding is not observed execution evidence.",
            "collection_started": False,
            "claims_verified": False,
            "authority_granted": False,
        }
    capsule = {**body, "capsule_sha256": digest(body)}
    if len(json.dumps(capsule, ensure_ascii=False).encode()) > LIMIT:
        raise GateError("context_size_limit")
    return capsule


def verify(home: Path, request: dict, receipt: dict) -> dict:
    """Check a byte binding; a supplied reference is not authenticated evidence."""
    current = build(home, request)
    if current["status"] == "FAST_PATH":
        return current
    fields = {"session_id", "turn_id", "capsule_sha256", "event_kind", "event_ref"}
    if (not isinstance(receipt, dict) or set(receipt) != fields
            or receipt.get("event_kind") != "tool_result"):
        raise GateError("context_observed_tool_result_reference_required")
    _text(receipt["event_ref"], "event_ref", 1000)
    for key in ["session_id", "turn_id", "capsule_sha256"]:
        if receipt.get(key) != current[key]:
            raise GateError("context_receipt_binding_mismatch:" + key)
    return {"schema": "agentos.context-binding-check/v1", "status": "CURRENT_BINDING_MATCH",
            "capsule_sha256": current["capsule_sha256"],
            "event_ref": receipt["event_ref"], "event_authenticity": "NOT_VERIFIED",
            "behavior_compliance": "NOT_PROVEN", "authority_granted": False}


def command(argv: list[str], home: Path | None = None) -> tuple[dict, int]:
    parser = argparse.ArgumentParser(prog="agentos context")
    parser.add_argument("action", choices=["build", "verify"])
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args(argv)
    request = read_json_input(args.request)
    if request.get("profile_keys") or request.get("index_keys"):
        from .config import AgentOSPaths

        home = AgentOSPaths.discover(home).home
    else:
        # A goal-only or direct-read request has no home dependency, including
        # optional CLI use with an otherwise unsuitable overlay directory.
        home = home or Path(".")
    if args.action == "verify":
        if args.receipt is None:
            raise GateError("context_receipt_required")
        return verify(home, request, read_json_input(args.receipt)), 0
    if args.receipt is not None:
        raise GateError("context_build_does_not_accept_receipt")
    return build(home, request), 0
