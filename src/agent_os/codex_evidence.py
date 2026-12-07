"""Local, derived observations of Codex work. Never dispatch or decide acceptance."""
from __future__ import annotations

import json
import os
import re
import socket
import sqlite3
import stat
import subprocess
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from . import __version__
from .safeio import GateError, digest, identifier, now, sha, within

UNKNOWN = "UNKNOWN"
REL = "state/codex-evidence"
DB = "attempts.sqlite3"
SCHEMA = "agentos.codex-evidence/v1"
MANUAL = "agentos.codex-evidence-declaration/v1"
KINDS = ("session_launch", "screen_continuation", "codex_team", "exec_resume", "screen_delivery", "unmanaged")
CODEX_VERSION = re.compile(r"[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}(?:[-.](?:alpha|beta|rc)(?:[.-][0-9]{1,5})?)?\Z")
STATUSES = ("incomplete", "completed", "failed", "interrupted", "unavailable", "blocked", "unknown", "delivered")
HEX = re.compile(r"[0-9a-f]{64}\Z")
MODEL = re.compile(r"(?:gpt-[0-9]+(?:\.[0-9]+)*(?:-(?:sol|astra|terra|luna|codex|mini|max|pro|nano|preview))*|o[134](?:-mini|-pro)?)\Z")
STAGES = ("reserved", "preflight", "startup", "probe", "dispatch", "turn", "process_return", "screen_delivery",
          "declared", "outcome")
ERRORS = ("codex_stdio_closed", "codex_binary_unavailable", "provider_rpc_error", "codex_evidence_begin_unavailable",
          "provider_turn_failed", "provider_turn_interrupted", "harmless_probe_failed", "independent_dispatch_gate_refused",
          "provider_io_unresolved", "TimeoutError", "CalledProcessError", "OSError")
EFFORT = ("none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra")
SPEED = ("standard", "fast", "ultrafast", "priority", "default", "flex")
FAMILY = ("sol", "astra", "terra", "luna")
HASH_FIELDS = ("goal_sha256", "criteria_sha256", "result_sha256", "artifact_sha256", "plan_basis_sha256")


def require(condition, code):
    if not condition:
        raise GateError(code)


def fingerprint(value):
    return value if isinstance(value, str) and HEX.fullmatch(value) else UNKNOWN


def settings(values=None):
    supplied = values or {}
    # Arbitrary provider identifiers may contain private names or credentials.
    # Common model identifiers remain comparable; all other models are opaque.
    known = {"effort": EFFORT, "speed": SPEED, "family": FAMILY}
    result = {key: supplied.get(key) if supplied.get(key) in choices else UNKNOWN for key, choices in known.items()}
    model = supplied.get("model")
    if isinstance(model, str) and model and model != UNKNOWN:
        public = MODEL.fullmatch(model)
        result["model"] = model if public else "sha256-" + digest(model)
    else:
        result["model"] = UNKNOWN
    return result


def instant(value):
    require(isinstance(value, str) and len(value) <= 40, "invalid_evidence_timestamp")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise GateError("invalid_evidence_timestamp") from exc
    require(parsed.tzinfo is not None, "evidence_timestamp_timezone_required")
    return parsed.astimezone(UTC)


def user_home(home=None):
    from .config import AgentOSPaths

    selected = home or os.environ.get("AGENTOS_USER_HOME") or os.environ.get("AGENT_OS_HOME") or "~/.agentos-user"
    candidate = Path(selected).expanduser().absolute()
    require(not any(p.is_symlink() for p in (candidate, *candidate.parents)), "evidence_home_symlink_refused")
    return AgentOSPaths.discover(home).home


def _database(home, write):
    require(not any(p.is_symlink() for p in (home, *home.parents)), "evidence_home_symlink_refused")
    directory = within(home, REL)
    target = within(home, REL + "/" + DB)
    for suffix in ("-journal", "-wal", "-shm"):
        within(home, REL + "/" + DB + suffix)
    if not write and not target.exists():
        return None
    if write:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.stat()
    if os.name == "posix":
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o077, "private_evidence_directory_required")
    if write and not target.exists():
        try:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    info = target.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "private_regular_evidence_database_required")
    if os.name == "posix":
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o077, "private_evidence_database_required")
    return target


@contextmanager
def database(home, *, write=False):
    path = _database(home, write)
    if path is None:
        yield None
        return
    mode = "rw" if write else "ro"
    with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=10)) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 64 * 1024)
        db.execute("PRAGMA trusted_schema=OFF")
        if write:
            db.execute("CREATE TABLE IF NOT EXISTS attempts (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
                       "payload TEXT NOT NULL CHECK(length(payload)<=16384), locator TEXT NOT NULL CHECK(length(locator)<=8192))")
        yield db


@lru_cache(maxsize=1)
def _release():
    # Read only the shipped public manifest and checked writer implementation.
    # A running client can differ from the release currently installed on a host.
    from .safeio import read_json
    from .work_module import MANIFEST, checked_manifest

    manifest = checked_manifest(read_json(MANIFEST))
    require(manifest["version"] == __version__, "evidence_recorder_work_version_mismatch")
    base = Path(__file__).resolve().parent.parent
    record = base / ("crystal_agent_os-" + __version__ + ".dist-info") / "RECORD"
    record_sha = UNKNOWN
    if not record.parent.is_symlink() and not record.is_symlink() and record.is_file():
        with record.open("rb") as stream:
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) <= 1024 * 1024:
            record_sha = sha(raw)
    return {"package_version": __version__, "work_build_id": manifest["build_id"],
            "distribution_record_sha256": record_sha, "source_commit": UNKNOWN,
            "work_content_sha256": manifest["content_digest"],
            "writer_sha256": sha(Path(__file__).read_bytes())}


def _encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _obj(value):
    return value if isinstance(value, dict) else {}


def _new(kind, key, started, request, context):
    assigned = _obj(context.get("assignment"))
    node = _obj(assigned.get("plan_node"))
    work = _obj(context.get("work"))
    guidance = _obj(context.get("foundation_guidance"))
    method = (_obj(work.get("planning")) or _obj(context.get("project_planning_method"))
              or _obj(guidance.get("planning")) or _obj(_obj(guidance.get("work")).get("planning")))
    def opaque(value):
        return digest(value) if value is not None else UNKNOWN
    goal = request.get("original_goal")
    criteria = request.get("acceptance")
    return {
        "schema": SCHEMA, "id": digest([kind, key]), "record_kind": "MANAGED_OBSERVATION",
        "source": {"kind": kind, "ref_sha256": digest(key), "checkpoint_sha256": UNKNOWN, "current_state": "NOT_RECHECKED"},
        "recorder_host_sha256": digest(socket.gethostname()), "target_host_sha256": UNKNOWN,
        "release": dict(_release()), "codex_cli_version": UNKNOWN, "outbound_envelope_sha256": UNKNOWN, "planning_method_sha256": fingerprint(method.get("content_sha256")),
        "task": {"original_goal_sha256": opaque(assigned.get("original_objective", goal)), "goal_sha256": opaque(goal), "criteria_sha256": opaque(criteria),
                 "criteria_count": len(criteria) if isinstance(criteria, list) else UNKNOWN,
                 "plan_work_sha256": opaque(node.get("work_id")), "plan_basis_sha256": fingerprint(node.get("basis_sha256")),
                 "run_sha256": opaque(assigned.get("run_id")), "job_sha256": opaque(assigned.get("job_id")),
                 "scope_sha256": opaque(context.get("write_scope")),
                 "criteria_source": assigned.get("criteria_source") if assigned.get("criteria_source") in
                    ("explicit", "retained", "goal_fallback") else UNKNOWN},
        "status": "incomplete", "source_stage": "reserved", "started_at": instant(started).isoformat(), "ended_at": UNKNOWN,
        "settings": {name: settings() for name in ("requested", "configured", "observed")},
        "acceptance": {"independent": UNKNOWN, "business": UNKNOWN},
        "metrics": {"elapsed_ms": UNKNOWN, "elapsed_basis": UNKNOWN, "tokens": UNKNOWN, "cost": UNKNOWN,
                    "completed_tool_items": UNKNOWN},
        "result_sha256": UNKNOWN, "artifact_sha256": UNKNOWN, "prior_attempt_sha256": UNKNOWN,
        "rework": UNKNOWN, "check": {"declared_status": UNKNOWN, "source_sha256": UNKNOWN},
        "error_code": UNKNOWN, "error_sha256": UNKNOWN, "runtime_effect": UNKNOWN,
    }


def begin(home, kind, key, source, request, *, context=None, started=None, requested=None,
          target=None, prior_attempt=None, checkpoint=None):
    """Reserve the derived index before provider effects; key contains source-native IDs."""
    require(kind in KINDS, "invalid_evidence_source")
    row = _new(kind, key, started or now(), request, _obj(context))
    row["settings"]["requested"] = settings(requested)
    row["target_host_sha256"] = digest(target) if target else UNKNOWN
    row["prior_attempt_sha256"] = digest(prior_attempt) if prior_attempt else UNKNOWN
    row["source"]["checkpoint_sha256"] = fingerprint(checkpoint)
    locator = {"path": str(source.absolute()) if source is not None else None, "identifiers": key}
    persist(home, row, locator)
    return row


def persist(home, row, locator):
    """A logical attempt has one row. Beginning it again never erases a terminal result."""
    raw, private = _encoded(row), _encoded(locator)
    require(len(raw) <= 16384 and len(private) <= 8192, "evidence_row_bound")
    with database(home, write=True) as db, db:
        db.execute("INSERT OR IGNORE INTO attempts(id,payload,locator) VALUES(?,?,?)", (row["id"], raw, private))
        old, loc = db.execute("SELECT payload,locator FROM attempts WHERE id=?", (row["id"],)).fetchone()
        require(loc == private, "evidence_source_collision")
        if row["record_kind"] == "UNMANAGED_DECLARATION":
            require(json.loads(old)["source"]["checkpoint_sha256"] == row["source"]["checkpoint_sha256"],
                    "evidence_declaration_conflict")


def finish(home, row, *, status, checkpoint, ended=None, configured=None, observed=None, result=None,
           artifact=None, error=None, effect=UNKNOWN, tools_count=None, elapsed_basis="managed_attempt", envelope=None, stage="outcome", codex_version=None):
    """Call only after the canonical checkpoint. A failed mirror never authorizes a replay."""
    final = {**row, "codex_cli_version": codex_version if isinstance(codex_version, str) and CODEX_VERSION.fullmatch(codex_version) else UNKNOWN,
             "source_stage": stage if stage in STAGES else UNKNOWN, "status": status if status in STATUSES else "unknown",
             "source": {**row["source"], "checkpoint_sha256": fingerprint(checkpoint)},
             "ended_at": instant(ended or now()).isoformat(), "result_sha256": fingerprint(result),
             "artifact_sha256": fingerprint(artifact), "runtime_effect": effect if type(effect) is bool else UNKNOWN,
             "error_sha256": digest(error) if error else UNKNOWN, "error_code": error if error in ERRORS else UNKNOWN,
             "outbound_envelope_sha256": fingerprint(envelope),
             "settings": {**row["settings"], "configured": settings(configured), "observed": settings(observed)}}
    elapsed = (instant(final["ended_at"]) - instant(final["started_at"])).total_seconds() * 1000
    final["metrics"] = {**row["metrics"], "elapsed_ms": int(elapsed) if elapsed >= 0 else UNKNOWN,
                        "elapsed_basis": elapsed_basis,
                        "completed_tool_items": tools_count if type(tools_count) is int and 0 <= tools_count < 10**9 else UNKNOWN}
    with database(home, write=True) as db, db:
        current = db.execute("SELECT payload FROM attempts WHERE id=?", (row["id"],)).fetchone()
        previous = json.loads(current[0]) if current else {}
        require(previous.get("started_at") == row["started_at"], "evidence_attempt_changed")
        if previous["status"] != "incomplete":
            require(previous["source"]["checkpoint_sha256"] == checkpoint, "evidence_terminal_checkpoint_conflict")
            return row["id"]
        db.execute("UPDATE attempts SET payload=? WHERE id=?", (_encoded(final), row["id"]))
    return row["id"]


def finish_launch(home, row, receipt):
    work = receipt.get("work", {})
    startup = receipt.get("startup") or {}
    current = receipt.get("current_preflight") or receipt.get("preflight") or {}
    preflight = current.get("model_preflight", {})
    if receipt.get("schema") == "agentos.screen-continuation/v1":
        startup = current.get("current_thread") or {}
    status = work.get("status") or str(receipt.get("status", UNKNOWN)).lower()
    trace = receipt.get("trace") or []
    stages = {"ADMITTED_FOR_STARTUP_ONLY": "startup", "CREATING": "startup",
              "STARTUP_READBACK_VERIFIED": "probe", "RUNNABLE": "dispatch", "DISPATCHING": "turn", "DISPATCH_OBSERVED": "turn"}
    stage = next((stages[item] for item in reversed(trace) if item in stages), "preflight")
    if not trace and receipt.get("schema") == "agentos.screen-continuation/v1":
        stage = "turn" if work else "dispatch" if receipt.get("probe") else "preflight"
    return finish(home, row, status=status, checkpoint=digest(receipt), stage=stage,
                  codex_version=current.get("provider_version") or startup.get("provider_version"),
                  configured={"model": startup.get("model") or preflight.get("configured_model"),
                              "effort": startup.get("reasoning_effort") or preflight.get("configured_reasoning_effort")},
                  envelope=receipt.get("outbound_envelope_sha256"),
                  result=work.get("result_sha256"), error=receipt.get("error") or work.get("failure"),
                  effect=receipt.get("provider_mutation_started", UNKNOWN), tools_count=work.get("completed_tool_items"))


def warning(row):
    return {"status": "EVIDENCE_UPDATE_UNAVAILABLE", "id": row["id"], "next_action": "inspect_original_attempt"}


STORE_ERRORS = (ValueError, OSError, sqlite3.Error, RecursionError, OverflowError)


def dispatch_result(home, kind, thread, source, prompt, callback):
    """Observe the exit/delivery of a legacy adapter; business outcomes stay unknown."""
    from dataclasses import replace

    from .session_launch import LaunchError

    try:
        row = begin(home, kind, [thread, str(uuid4())], source, {"original_goal": prompt})
    except STORE_ERRORS as exc:
        raise LaunchError("codex_evidence_begin_unavailable", status="BLOCKED") from exc
    stage = "process_return" if kind == "exec_resume" else "screen_delivery"
    try:
        outcome = callback()
    except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as exc:
        try:
            finish(home, row, status="unknown", checkpoint=digest([row["id"], type(exc).__name__]),
                   error=type(exc).__name__, stage=stage)
        except STORE_ERRORS:
            exc.add_note("codex_evidence_update_unavailable: " + row["id"] + "; inspect original attempt")
        raise
    status = outcome.status if kind == "exec_resume" else ("delivered" if outcome.status == "accepted" else "unknown")
    try:
        finish(home, row, status=status, checkpoint=digest([outcome.status, outcome.session_id, outcome.return_code]),
               stage=stage)
    except STORE_ERRORS:
        return replace(outcome, output=(outcome.output + "\n" + _encoded(warning(row))).lstrip())
    return outcome


def declaration(home, value):
    required = {"schema", "agent", "source_ref", "attempt_id", "started_at", "ended_at", "status"}
    require(isinstance(value, dict) and required <= value.keys() <= required | set(HASH_FIELDS) | {"prior_attempt_id", "check_status", "check_source_sha256", "rework"},
            "invalid_evidence_declaration_fields")
    require(value["schema"] == MANUAL and value["agent"] == "codex" and value["status"] in
            ("completed", "failed", "interrupted", "unknown"), "invalid_evidence_declaration")
    attempt = identifier(value["attempt_id"])
    started, ended = instant(value["started_at"]), instant(value["ended_at"])
    require(ended >= started, "evidence_declaration_time_order")
    for field in HASH_FIELDS:
        if field in value:
            require(fingerprint(value[field]) != UNKNOWN, "invalid_evidence_declaration_digest")
    require(isinstance(value["source_ref"], str) and len(value["source_ref"]) <= 4096, "invalid_evidence_source_ref")
    source = Path(value["source_ref"])
    require(source.is_absolute() and ".." not in source.parts and
            all(not p.is_symlink() for p in (source, *source.parents)) and source.is_file(), "regular_evidence_source_required")
    key = [attempt]
    row = _new("unmanaged", key, started.isoformat(), {}, {})
    row.update(record_kind="UNMANAGED_DECLARATION", source_stage="declared", status=value["status"], ended_at=ended.isoformat(),
               result_sha256=value.get("result_sha256", UNKNOWN), artifact_sha256=value.get("artifact_sha256", UNKNOWN))
    # The recorder version is known; the unmanaged executor build and its actions remain unobserved.
    for field in ("goal_sha256", "criteria_sha256", "plan_basis_sha256"):
        row["task"][field] = value.get(field, UNKNOWN)
    if "prior_attempt_id" in value:
        row["prior_attempt_sha256"] = digest(identifier(value["prior_attempt_id"]))
    if "check_status" in value or "check_source_sha256" in value:
        require(value.get("check_status") in ("passed", "failed", "inconclusive")
                and fingerprint(value.get("check_source_sha256")) != UNKNOWN, "declared_check_source_required")
        row["check"] = {"declared_status": value["check_status"], "source_sha256": value["check_source_sha256"]}
    if "rework" in value:
        require(value["rework"] == "declared" and "prior_attempt_id" in value, "declared_rework_prior_required")
        row["rework"] = "declared"
    row["source"]["checkpoint_sha256"] = digest(value)
    row["metrics"].update(elapsed_ms=int((ended-started).total_seconds()*1000), elapsed_basis="declared_interval")
    persist(home, row, {"path": str(source), "identifiers": key})
    return {"id": row["id"], "record_kind": row["record_kind"], "status": row["status"]}


def _keys(value, names):
    require(type(value) is dict and set(value) == set(names.split()), "invalid_stored_evidence")


def _checked(raw, record_id):
    """A public export never returns arbitrary text from an incompatible/corrupt store."""
    require(isinstance(raw, str) and len(raw) <= 16384, "invalid_stored_evidence")
    row = json.loads(raw)
    _keys(row, "schema id record_kind source recorder_host_sha256 target_host_sha256 release codex_cli_version outbound_envelope_sha256 "
          "planning_method_sha256 task status source_stage started_at ended_at settings acceptance metrics result_sha256 "
          "artifact_sha256 prior_attempt_sha256 rework check error_code error_sha256 runtime_effect")
    require(row["schema"] == SCHEMA and row["id"] == record_id and fingerprint(record_id) != UNKNOWN,
            "invalid_stored_evidence")
    source = row["source"]
    _keys(source, "kind ref_sha256 checkpoint_sha256 current_state")
    require(source["current_state"] == "NOT_RECHECKED", "invalid_stored_evidence")
    require(source["kind"] in KINDS and row["record_kind"] == (
        "UNMANAGED_DECLARATION" if source["kind"] == "unmanaged" else "MANAGED_OBSERVATION"), "invalid_stored_evidence")
    task = row["task"]
    _keys(task, "original_goal_sha256 goal_sha256 criteria_sha256 criteria_count plan_work_sha256 plan_basis_sha256 "
          "run_sha256 job_sha256 scope_sha256 criteria_source")
    release = row["release"]
    _keys(release, "package_version work_build_id work_content_sha256 writer_sha256 distribution_record_sha256 source_commit")
    require(release["source_commit"] == UNKNOWN, "invalid_stored_evidence")
    version = release["package_version"]
    require(isinstance(version, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:rc[0-9]+)?", version)
            and isinstance(release["work_content_sha256"], str) and release["work_build_id"] ==
            "agentos-work-" + version + "-" + release["work_content_sha256"][:16], "invalid_stored_evidence")
    _keys(row["check"], "declared_status source_sha256")
    for group in (row, source, release, task, row["check"]):
        for key, value in group.items():
            if key.endswith("_sha256"):
                require(value == UNKNOWN or fingerprint(value) != UNKNOWN, "invalid_stored_evidence")
    _keys(row["acceptance"], "independent business")
    require(all(v == UNKNOWN for v in row["acceptance"].values()), "invalid_stored_evidence")
    require(row["source_stage"] in (*STAGES, UNKNOWN) and row["status"] in STATUSES and row["rework"] in (UNKNOWN, "declared") and row["error_code"] in (*ERRORS, UNKNOWN)
            and (row["runtime_effect"] == UNKNOWN or type(row["runtime_effect"]) is bool)
            and row["check"]["declared_status"] in (UNKNOWN, "passed", "failed", "inconclusive")
            and task["criteria_source"] in (UNKNOWN, "goal_fallback", "explicit", "retained"), "invalid_stored_evidence")
    require(isinstance(row["codex_cli_version"], str) and (row["codex_cli_version"] == UNKNOWN or CODEX_VERSION.fullmatch(row["codex_cli_version"])), "invalid_stored_evidence")
    instant(row["started_at"])
    if row["ended_at"] != UNKNOWN:
        instant(row["ended_at"])
    _keys(row["settings"], "requested configured observed")
    for group in row["settings"].values():
        _keys(group, "family model effort speed")
        model = group["model"]
        require(group["family"] in (*FAMILY, UNKNOWN) and group["effort"] in (*EFFORT, UNKNOWN)
                and group["speed"] in (*SPEED, UNKNOWN) and isinstance(model, str) and (model == UNKNOWN
                or MODEL.fullmatch(model) or re.fullmatch(r"sha256-[0-9a-f]{64}", model)), "invalid_stored_evidence")
    metrics = row["metrics"]
    _keys(metrics, "elapsed_ms elapsed_basis tokens cost completed_tool_items")
    require(metrics["tokens"] == metrics["cost"] == UNKNOWN and metrics["elapsed_basis"] in
            (UNKNOWN, "managed_attempt", "run_reservation_to_outcome", "declared_interval"), "invalid_stored_evidence")
    for value in (task["criteria_count"], metrics["elapsed_ms"], metrics["completed_tool_items"]):
        require(value == UNKNOWN or type(value) is int and 0 <= value < 10**16, "invalid_stored_evidence")
    return row


def show(home, record_id):
    require(fingerprint(record_id) != UNKNOWN, "invalid_evidence_id")
    with database(home) as db:
        found = db.execute("SELECT CASE WHEN length(payload)<=16384 THEN payload END, CASE WHEN length(locator)<=8192 THEN locator END FROM attempts WHERE id=?", (record_id,)).fetchone() if db else None
        require(found is not None, "evidence_record_missing")
        row = _checked(found[0], record_id)
        require(isinstance(found[1], str), "invalid_stored_evidence")
        locator = json.loads(found[1])
        _keys(locator, "path identifiers")
        require((locator["path"] is None or isinstance(locator["path"], str) and Path(locator["path"]).is_absolute())
                and isinstance(locator["identifiers"], list) and 1 <= len(locator["identifiers"]) <= 4
                and all(isinstance(key, str) and len(key) <= 200 for key in locator["identifiers"])
                and digest(locator["identifiers"]) == row["source"]["ref_sha256"]
                and digest([row["source"]["kind"], locator["identifiers"]]) == record_id,
                "invalid_stored_evidence")
        return {"record": row, "private_source_locator": locator}


def report(home, *, limit=20, before=None, portable=False):
    require(type(limit) is int and 1 <= limit <= 50, "evidence_page_bound")
    with database(home) as db:
        ceiling = 2**63 - 1
        if before is not None:
            require(fingerprint(before) != UNKNOWN, "invalid_evidence_cursor")
            hit = db.execute("SELECT seq FROM attempts WHERE id=?", (before,)).fetchone() if db else None
            require(hit is not None, "evidence_cursor_missing")
            ceiling = hit[0]
        rows = list(db.execute("SELECT id, CASE WHEN length(payload)<=16384 THEN payload END FROM attempts WHERE seq<? ORDER BY seq DESC LIMIT ?",
                               (ceiling, limit+1))) if db else []
    records = [_checked(payload, record_id) for record_id, payload in rows[:limit]]
    result = {"schema": "agentos.codex-evidence-report/v1", "reporter": dict(_release()),
              "recorder_host_sha256": digest(socket.gethostname()),
              "coverage": {"scope": "selected_local_user_home", "legacy": UNKNOWN, "unmanaged_population": UNKNOWN,
                           "evaluation": "page_only", "quality": UNKNOWN},
              "records": records, "next_before": records[-1]["id"] if len(rows) > limit else None,
              "page_counts": {"attempts": len(records),
                              "managed": sum(r["record_kind"] == "MANAGED_OBSERVATION" for r in records),
                              "declared": sum(r["record_kind"] == "UNMANAGED_DECLARATION" for r in records),
                              "incomplete": sum(r["status"] == "incomplete" for r in records)}}
    result["page_counts"]["by_status"] = {kind: sum(r["status"] == kind for r in records) for kind in STATUSES}
    result["page_counts"]["with_elapsed_ms"] = sum(type(r["metrics"]["elapsed_ms"]) is int for r in records)
    if not portable:
        result["store_root"] = str(within(home, REL))
    return result
