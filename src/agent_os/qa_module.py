"""Packaged QA facade with bounded, evidence-derived approach review.

The POSIX worker remains an isolated Python 3.9+ program. Foundation owns the
decision aid; neither a QA verdict nor that aid grants execution authority.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .safeio import GateError, digest, read_json_input

_CORE = Path(__file__).resolve().parent / "resources" / "qa"
_BOOT = (
    "import runpy,sys;sys.path.insert(0,sys.argv[1]);"
    "sys.argv=[sys.argv[1]+'/lab.py',*sys.argv[2:]];"
    "runpy.run_path(sys.argv[0],run_name='__main__')"
)
_PUBLISH = (
    "import json,sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);"
    "from stand.report import publish;publish(Path(sys.argv[2]),json.load(sys.stdin))"
)
_MAX_HISTORY = 8
_MAX_DIRECTORIES = 256
_MAX_OUTPUT = 8 * 1024 * 1024


def _environment() -> dict[str, str]:
    # Keep normal toolchain locations, not arbitrary application credentials.
    names = (
        "PATH", "HOME", "USER", "LANG", "LC_ALL", "TZ", "SYSTEMROOT",
        "TMPDIR", "TMP", "TEMP", "DEVELOPER_DIR", "JAVA_HOME",
        "ANDROID_HOME", "ANDROID_SDK_ROOT", "GRADLE_USER_HOME",
    )
    result = {name: os.environ[name] for name in names if name in os.environ}
    result.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    return result


def _core_call(python: str, argv: list[str]) -> subprocess.CompletedProcess[str]:
    # No outer deadline: the owned worker bounds its adapters and reconciles
    # their processes. Killing this coordinator could orphan a running effect.
    return subprocess.run(
        [python, "-I", "-B", "-c", _BOOT, str(_CORE), *argv],
        env=_environment(), text=True, capture_output=True, check=False,
    )


def _observation(python: str, root: Path) -> dict:
    result = _core_call(python, ["observe", str(root)])
    if result.returncode not in (0, 2) or len(result.stdout.encode()) > _MAX_OUTPUT:
        raise ValueError("QA_OBSERVATION_UNAVAILABLE")
    value = json.loads(result.stdout)
    if not isinstance(value, dict) or not isinstance(value.get("rows"), list):
        raise GateError("QA_OBSERVATION_INVALID")
    return value


def _historical_roots(root: Path, explicit: list[Path]) -> tuple[list[Path], list[str]]:
    if len(explicit) > _MAX_HISTORY:
        raise ValueError("QA_HISTORY_BOUND")
    if explicit:
        roots = [path.absolute() for path in explicit]
        if len(set(roots)) != len(roots) or root in roots:
            raise ValueError("QA_HISTORY_DUPLICATE")
        return roots, []
    candidates = []
    bounded = False
    # Only the selected run's existing parent, never a global project search.
    if not root.parent.exists():
        return [], []
    with os.scandir(root.parent) as entries:
        for index, entry in enumerate(entries):
            if index >= _MAX_DIRECTORIES:
                bounded = True
                break
            path = Path(entry.path)
            if path == root or not entry.is_dir(follow_symlinks=False):
                continue
            plan = path / "plan.json"
            if plan.is_symlink() or not plan.is_file():
                continue
            candidates.append((plan.stat().st_mtime_ns, path))
    # The selection is bounded and disclosed; it is not complete history.
    roots = [p for _, p in sorted(candidates, reverse=True)[:_MAX_HISTORY]]
    return list(reversed(roots)), ["HISTORY_DIRECTORY_BOUND"] if bounded else []


def _scenario(row: dict) -> str:
    return "/".join(row[key] for key in ("project_id", "target_id", "case_id"))


def _stamp(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.utcoffset() is not None else None
    except (ValueError, TypeError):
        return None


def _completed_before(current, history):
    """Only use evidence already available when this run was planned."""
    cutoff = _stamp(current.get("created_at"))
    eligible, limits = [], []
    for run in history:
        if run["run_id"] == current["run_id"]:
            raise ValueError("QA_HISTORY_DUPLICATE_RUN_ID")
        attempts = [attempt for row in run["rows"] for attempt in row["attempts"]]
        if not attempts:
            continue
        stamps = [_stamp(run.get("created_at")), *[_stamp(a.get("finished_at")) for a in attempts]]
        if cutoff is None or any(stamp is None for stamp in stamps):
            limits.append("HISTORY_TIME_UNKNOWN:" + run["run_id"])
            continue
        if max(stamps) >= cutoff:
            limits.append("HISTORY_NOT_BEFORE_PLAN:" + run["run_id"])
            continue
        eligible.append((max(stamps), run["run_id"], run))
    indexes = [run_id for _, run_id, _ in eligible]
    if len(indexes) != len(set(indexes)):
        raise ValueError("QA_HISTORY_DUPLICATE_RUN_ID")
    return [run for _, _, run in sorted(eligible)], limits


def _approach_context(context):
    from .investigation import approach_decision

    if context is None:
        return {}
    if not isinstance(context, dict) or set(context) - {"scenarios"}:
        raise GateError("QA_APPROACH_CONTEXT_INVALID")
    scenarios = context.get("scenarios", {})
    if not isinstance(scenarios, dict):
        raise GateError("QA_APPROACH_SCENARIOS_INVALID")
    # Reject malformed nested probe/constraint data before an adapter can run.
    for criterion, item in scenarios.items():
        if not isinstance(item, dict) or set(item) - {"goal", "criterion", "current", "alternatives", "boundaries"}:
            raise ValueError("QA_APPROACH_SCENARIO_INVALID")
        boundaries = item.get("boundaries", [])
        if not isinstance(boundaries, list) or len(boundaries) > 64:
            raise ValueError("QA_APPROACH_SCENARIO_BOUNDARY_LIMIT")
        if item.get("criterion", criterion) != criterion:
            raise ValueError("QA_APPROACH_CRITERION_MISMATCH")
        approach_decision({
            "goal": item.get("goal", criterion), "criterion": criterion,
            "current": item.get("current", {"mechanism": "adapter/" + criterion, "scope": criterion}),
            "alternatives": item.get("alternatives", []), "boundaries": item.get("boundaries", []),
        })
    return scenarios


def review_observations(current: dict, history: list[dict], context: dict | None = None,
                        *, planned: bool = False) -> dict:
    """One scoped decision per case, using primary attempts and their final gate."""
    from .investigation import approach_decision
    from .resources.qa.stand.profiles import observations as worker_observations

    scenarios = _approach_context(context)
    known, limitations = _completed_before(current, history)
    trails = {}
    recoveries = _recoveries([*known, current])
    for run in [*known, current]:
        attempted = {_scenario(row) for row in run["rows"]
                     if row["attempts"] and not row.get("effect_held")}
        if planned and run is current:
            continue
        items = run.get("observations")
        if items is None:
            items = worker_observations(run)
        for item in items:
            if item["criterion"] not in attempted:
                continue  # An empty sealed plan never constitutes an attempted experiment.
            fields = ("criterion", "mechanism", "outcome", "frontier", "evidence", "new_finding", "probe")
            trails.setdefault(item["criterion"], []).append({k: item[k] for k in fields if k in item})

    decisions = []
    for row in current["rows"]:
        if row["status"] == "DEFERRED":
            continue
        criterion = _scenario(row)
        supplied = scenarios.get(criterion, {})
        actual = row.get("mechanism", "adapter/" + criterion)
        requested = supplied.get("current", {"mechanism": actual, "scope": criterion})
        notes = []
        if requested["mechanism"] != actual:
            notes.append("CONTEXT_MECHANISM_DIFFERS_FROM_SEALED_PLAN")
        if not row.get("mechanism_declared", False):
            notes.append("MECHANISM_UNDECLARED_SCENARIO_COMPARISON_ONLY")
        primary_holds = row.get("hold_boundaries", [])
        boundaries = list(supplied.get("boundaries", []))
        for bound in primary_holds:
            if bound not in boundaries:
                boundaries.append(bound)
        labels = {criterion, *(b["scope"] for b in primary_holds if b["scope"] != "*")}
        last = row["attempts"][-1] if row["attempts"] else {}
        resource = _resource_scope(row.get("resource_id"), last.get("worker_hostname") or row.get("planned_hostname"))
        if resource:
            labels.add(resource)
        related = []
        for origin in recoveries:
            same_resource = resource is not None and resource == origin["resource_scope"]
            same_job = criterion == origin["criterion"]
            if not same_job and not same_resource:
                continue
            related.append(origin)
            # An uncertain original operation stays visible. Only a bound resource
            # match or an actual recovery UNKNOWN in this very run ties the hold
            # to this result. New context labels cannot invent this relationship.
            if same_resource or (same_job and origin["run_id"] == current["run_id"]):
                scope = origin["resource_scope"] or criterion
                labels.add(scope)
                boundary = {"kind": "unknown_effect", "scope": scope, "reference": origin["reference"]}
                if boundary not in boundaries:
                    boundaries.append(boundary)
        evidence = trails.get(criterion, [])
        record = {
            "goal": supplied.get("goal", row.get("goal", criterion)), "criterion": criterion,
            "current": {"mechanism": actual, "scope": requested["scope"]}, "observations": evidence,
            "alternatives": [candidate for candidate in supplied.get("alternatives", [])
                             if candidate["mechanism"].casefold() != actual.casefold()],
            "boundaries": boundaries,
        }
        answer = approach_decision(record, bound_scopes=tuple(sorted(labels)))
        item = {**answer, "observations_considered": len(evidence), "limitations": notes,
                "open_recoveries": related}
        if requested["mechanism"] != actual:
            item["requested_mechanism"] = requested["mechanism"]
        decisions.append(item)
    return {"schema": "agentos.qa-approach-review/v1", "decisions": decisions,
            "history_runs": [run["run_id"] for run in known], "limitations": limitations,
            "history_complete": False, "execution_authorized": False,
            "user_acceptance_proven": False}


def _read_history(python, root, explicit):
    roots, limits = _historical_roots(root, explicit)
    runs = []
    for path in roots:
        try:
            runs.append(_observation(python, path))
        except (OSError, ValueError, KeyError):
            limits.append("HISTORICAL_RUN_UNREADABLE:" + path.name)
    return runs, limits


def _resource_scope(resource_id, hostname):
    if not resource_id or not hostname:
        return None
    return "qa-resource/" + digest([hostname, resource_id])


def _recoveries(history):
    records = []
    for run in history:
        for row in run["rows"]:
            for attempt in row["attempts"]:
                if attempt.get("recovery") == "UNKNOWN":
                    resource = row.get("resource_id")
                    host = attempt.get("worker_hostname")
                    records.append({
                        "criterion": _scenario(row), "run_id": run["run_id"],
                        "reference": f"{run['run_id']}/{attempt['receipt_id']}",
                        "resource_id": resource, "worker_hostname": host,
                        "resource_scope": _resource_scope(resource, host),
                    })
    return records


def _held_jobs(jobs, scenarios, history, hosts=None):
    from .investigation import approach_scope_overlaps

    unresolved = _recoveries(history)
    hosts = hosts or {}
    holds, independent = [], []
    for job in jobs:
        criterion = _scenario(job)
        effect = scenarios.get(criterion, {}).get("current", {}).get("scope", criterion)
        limits = []
        for owner, configured in scenarios.items():
            for limit in configured.get("boundaries", []):
                if limit["kind"] == "implementation":
                    continue
                scope = limit["scope"]
                if scope == "*":
                    applies = owner == criterion
                else:
                    applies = any(approach_scope_overlaps(scope, label) for label in (effect, criterion))
                if applies and limit not in limits:
                    limits.append(limit)
        worker = job.get("worker")
        host = hosts.get(worker) or (socket.gethostname() if worker == "local" else None)
        resource = _resource_scope(job.get("resource_id"), host)
        if resource is not None:
            for origin in unresolved:
                if resource == origin["resource_scope"]:
                    limits.append({"kind": "unknown_effect", "scope": resource,
                                   "reference": origin["reference"]})
        if limits:
            holds.append({"job_id": job.get("job_id"), "criterion": criterion,
                          "effect_scope": effect, "boundaries": limits})
        else:
            independent.append(criterion)
    return holds, independent


def _preflight(python, args, scenarios, explicit):
    """Bind the checked job selection to the worker before any adapter effects."""
    from .resources.qa.stand.profiles import checked_holds, jobs_digest, plan_jobs
    from .resources.qa.stand.protocol import unseal

    if not args or args[0] not in {"run", "worker"} or any(a in {"-h", "--help"} for a in args):
        return args, None
    wire = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    wire.add_argument("--hold-job", action="append", default=[])
    explicit_holds, rest = wire.parse_known_args(args[1:])
    clean_args = [args[0], *rest]
    select = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    select.add_argument("--out", "--runs", type=Path, required=True)
    select.add_argument("--expect-jobs-digest")
    target, _ = select.parse_known_args(args[1:])
    if args[0] == "worker":
        parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
        parser.add_argument("--plan", type=Path, required=True)
        parser.add_argument("--worker-id", required=True)
        worker, _ = parser.parse_known_args(args[1:])
        plan, _ = unseal(worker.plan)
        active, _ = plan_jobs(plan)
        jobs = [job for job in active if job["worker"] == worker.worker_id]
    else:
        run_only = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
        run_only.add_argument("--resource-store")
        run_only.add_argument("--timeout")
        run_only.add_argument("--expect-jobs-digest")
        _, planned_args = run_only.parse_known_args(rest)
        preview = _core_call(python, ["plan", "--preview", *planned_args])
        if preview.returncode or len(preview.stdout.encode()) > _MAX_OUTPUT:
            raise ValueError("QA_PLAN_PREVIEW_UNAVAILABLE: " + preview.stderr.strip()[:600])
        plan = json.loads(preview.stdout)
        jobs = plan["jobs"]
        if plan["jobs_digest"] != jobs_digest(jobs):
            raise ValueError("QA_PREVIEW_JOBS_DIGEST_MISMATCH")
    pin = jobs_digest(jobs)
    if target.expect_jobs_digest is not None and target.expect_jobs_digest != pin:
        raise ValueError("QA_EXPECTED_JOBS_DIGEST_MISMATCH")
    manual = checked_holds([json.loads(raw) for raw in explicit_holds.hold_job], jobs, target.expect_jobs_digest)
    root = target.out.resolve() / plan["run_id"]
    history, limits = _read_history(python, root, explicit)
    # For a live action, keep already present recovery holds even if clock order
    # is uncertain. Historical reports have a separate as-of-planning filter.
    held, independent = _held_jobs(jobs, scenarios, history, plan.get("hosts"))
    indexed = {entry["job_id"]: entry for entry in held}
    for job in jobs:
        job_id = job["job_id"]
        if job_id not in manual:
            continue
        if job_id not in indexed:
            entry = {"job_id": job_id, "criterion": _scenario(job),
                     "effect_scope": _scenario(job), "boundaries": []}
            indexed[job_id] = entry
            held.append(entry)
            independent.remove(_scenario(job))
        for boundary in manual[job_id]:
            if boundary not in indexed[job_id]["boundaries"]:
                indexed[job_id]["boundaries"].append(boundary)
    if held and not independent:
        return args, {
            "status": "BLOCKED", "reason": "QA_SCOPED_EFFECT_HELD", "held": held,
            "independent_scopes": independent, "history_limitations": limits,
            "adapters_executed": False, "release_authorized": False,
        }
    guarded = [*clean_args, "--expect-jobs-digest", pin]
    for item in held:
        value = {"job_id": item["job_id"], "boundaries": item["boundaries"]}
        guarded.extend(["--hold-job", json.dumps(value, ensure_ascii=False)])
    return guarded, None


def _run_root(argv: list[str], stdout: str) -> Path | None:
    for line in stdout.splitlines():
        if line.startswith("RUN_DIR="):
            return Path(line[len("RUN_DIR="):]).absolute()
    if (argv and argv[0] in {"gate", "report", "observe"} and len(argv) > 1
            and not argv[1].startswith("-")):
        # These commands have exactly one positional path before optional flags.
        return Path(argv[1]).absolute()
    return None


def main(argv: list[str] | None = None) -> int:
    from .module_registry import verify

    argv = list(sys.argv[1:] if argv is None else argv)
    if verify()["status"] != "PASS":
        print(json.dumps({"status": "BLOCKED", "reason": "PACKAGED_MODULE_PIN_MISMATCH"}))
        return 2
    options = argparse.ArgumentParser(prog="agentos qa", add_help=False, allow_abbrev=False,
        usage="agentos qa [options] COMMAND ...",
        description="Compare supplied evidence offline with 'agentos qa approach --input FILE'.")
    options.add_argument("--python", type=Path, metavar="INTERPRETER",
                         help="use this Python interpreter for the portable QA worker")
    options.add_argument("--approach-context", type=Path, metavar="FILE",
                         help="scenario goals, proposed probes and scoped effect restrictions")
    options.add_argument("--history", action="append", type=Path, default=[], metavar="RUN_DIR",
                         help="select a retained run for review; repeat for up to eight runs")
    selected, core_args = options.parse_known_args(argv)
    if core_args in (["--help"], ["-h"]):
        print(options.format_help())
    if core_args and core_args[0] == "approach":
        parser = argparse.ArgumentParser(prog="agentos qa approach")
        parser.add_argument("--input", required=True, type=Path)
        args = parser.parse_args(core_args[1:])
        try:
            from .investigation import approach_decision
            answer = approach_decision(read_json_input(args.input))
        except (GateError, OSError, ValueError, TypeError):
            print(json.dumps({"status": "BLOCKED", "reason": "INVALID_APPROACH_RECORD"}))
            return 2
        print(json.dumps(answer, ensure_ascii=False, indent=2))
        return 0
    python = str(selected.python.absolute()) if selected.python else sys.executable
    try:
        # Validate explicit history/context before a command can have effects.
        if len(selected.history) > _MAX_HISTORY:
            raise ValueError("QA_HISTORY_BOUND")
        context = read_json_input(selected.approach_context) if selected.approach_context else None
        scenarios = _approach_context(context)
        core_args, held = _preflight(python, core_args, scenarios, selected.history)
        if held is not None:
            print(json.dumps(held, ensure_ascii=False, indent=2))
            return 2
        result = _core_call(python, core_args)
    except (GateError, KeyError, OSError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "BLOCKED", "reason": type(exc).__name__,
                          "detail": str(exc)}))
        return 2
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")
    root = _run_root(core_args, result.stdout)
    command = core_args[0] if core_args else ""
    if (result.returncode not in (0, 2) or root is None
            or command not in {"plan", "run", "gate", "report", "observe"}):
        print(result.stdout, end="")
        return result.returncode
    try:
        verdict = _observation(python, root)
        history, limitations = _read_history(python, root, selected.history)
        review = review_observations(verdict, history, context, planned=command == "plan")
        review["limitations"].extend(limitations)
        verdict["approach_review"] = review
        if command in {"run", "report"}:
            published = subprocess.run(
                [python, "-I", "-B", "-c", _PUBLISH, str(_CORE), str(root)],
                input=json.dumps(verdict, ensure_ascii=False), text=True,
                capture_output=True, check=False, env=_environment(),
            )
            if published.returncode:
                raise ValueError("QA_ENRICHED_REPORT_NOT_PUBLISHED")
        if command in {"run", "plan"}:
            for line in result.stdout.splitlines():
                if line.startswith(("RUN_DIR=", "PLAN_SHA256=")):
                    print(line)
        output = verdict if command == "observe" else {
            key: verdict[key] for key in ("run_id", "gate", "counts", "issues", "approach_review")
        }
        if "stage_gate" in verdict:
            output["stage_gate"] = verdict["stage_gate"]
        output["release_authorized"] = False
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (GateError, OSError, ValueError, KeyError, TypeError) as exc:
        # Keep the worker outcome and exact run; this is not an instruction to
        # repeat any completed or uncertain action.
        print(result.stdout, end="")
        print(json.dumps({"status": "REVIEW_UNAVAILABLE", "reason": str(exc),
                          "run_dir": str(root), "worker_exit": result.returncode,
                          "repeat_execution": False}))
        return 1
    return result.returncode
