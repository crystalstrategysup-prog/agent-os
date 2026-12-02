import os
import signal
import socket
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
from . import resources
from .bindings import bind, planned_binding
from .protocol import (DIGEST, Invalid, file_in, identifier, now, read, seal, sha,
                       unavailable, valid_result, write)


def adapter_tree(root):
    # Pin the adapter, imported helpers and project fixtures together.
    entries = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part.startswith(".") or part == "__pycache__" for part in rel.parts) or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise Invalid("Symlink in project adapter tree")
        if path.is_file():
            entries[rel.as_posix()] = sha(path)
    from .protocol import encoded
    return hashlib.sha256(encoded(entries)).hexdigest()


def make_plan(projects, inputs, run_id, mode, retries, hosts=None, level=None, scope=None, bind_inputs=True):
    hosts = hosts or {}
    jobs, adapters = [], {}
    identities = set()
    development = {}
    binding_cache = {}
    for root in projects:
        config_path = root / "project.json"
        config = read(config_path)
        project = identifier(config["id"])
        saved = config.get("goal", {}).get("development", {})
        if not isinstance(saved, dict):
            raise Invalid("Invalid project development choice")
        settings = {"level": level if level is not None else saved.get("level", 3),
                    "scope": scope if scope is not None else saved.get("scope", "qa-stand")}
        if type(settings["level"]) is not int or settings["level"] not in range(1, 6):
            raise Invalid("Development level must be 1–5")
        if not isinstance(settings["scope"], str) or not settings["scope"].strip():
            raise Invalid("Development scope must be nonempty")
        development[project] = settings
        if project in adapters:
            raise Invalid(f"Duplicate project {project}")
        adapter = file_in(root, config["adapter"])
        adapters[project] = adapter
        options = inputs.get(project, {})
        if not isinstance(options, dict):
            raise Invalid(f"Invalid project inputs for {project}")
        if not config.get("pairs"):
            raise Invalid(f"Empty project matrix: {project}")
        tree = adapter_tree(root)
        for pair in config["pairs"]:
            target, case = identifier(pair["target_id"]), identifier(pair["case_id"])
            key = (project, target, case)
            if key in identities:
                raise Invalid(f"Duplicate planned pair: {key}")
            identities.add(key)
            domain = identifier(pair["domain"])
            required = pair.get("required", True)
            if type(required) is not bool:
                raise Invalid("required must be boolean")
            expected = options.get("expected_artifacts", {}).get(f"{target}/{case}", pair.get("expected_artifact_sha256"))
            if expected is not None and (not isinstance(expected, str) or not DIGEST.fullmatch(expected)):
                raise Invalid("Invalid expected artifact SHA-256")
            match = pair.get("match_environment", {})
            if not isinstance(match, dict):
                raise Invalid("match_environment must be an object")
            rid = pair.get("resource_id")
            if rid:
                identifier(rid)
            retry_safe = pair.get("retry_safe") is True and not rid
            jobs.append(dict(job_id=f"job-{len(jobs)+1:04d}", project_id=project,
                             target_id=target, case_id=case, domain=domain, required=required,
                             resource_id=rid, match_environment=match, artifact_kind=pair.get("artifact_kind"),
                             expected_artifact_sha256=expected, max_attempts=1+(retries if retry_safe else 0),
                             project_config_sha256=sha(config_path), adapter_sha256=sha(adapter), adapter_tree_sha256=tree,
                             adapter_relpath=adapter.relative_to(root).as_posix(),
                             input_binding_sha256=planned_binding(pair, options, binding_cache) if bind_inputs else None,
                             worker=identifier(pair.get("worker","local")), pair=pair))
    if not any(job["required"] for job in jobs):
        raise Invalid("A plan requires at least one required pair")
    extra_inputs = set(inputs) - set(adapters)
    if extra_inputs:
        raise Invalid("Inputs contain projects outside selected plan")
    plan = dict(schema_version=1, run_id=identifier(run_id), mode=mode, created_at=now(),
                goal={"development":{"level":3,"scope":"qa-stand"}}, hosts=hosts, jobs=jobs)
    choices = list(development.values())
    plan["goal"] = ({"development": choices[0]} if all(x == choices[0] for x in choices)
                    else {"project_development": development})
    return plan, adapters


def stop_leftovers(session):
    # A child can open another process group inside our private session.
    # Inspect only PID/PGID/SID, never command lines or process environments.
    probe = subprocess.run(["ps", "-A", "-o", "pid="], capture_output=True,
                           text=True, timeout=5, check=True)
    groups = set()
    for item in probe.stdout.split():
        pid = int(item)
        try:
            if os.getsid(pid) == session:
                groups.add((pid, os.getpgid(pid)))
        except ProcessLookupError:
            continue
    for pid, group in sorted(groups):
        try:
            if os.getsid(pid) == session and os.getpgid(pid) == group:
                os.killpg(group, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return bool(groups)


def invoke(adapter, request, job, timeout):
    # Private request inputs are ephemeral. Only explicitly listed evidence is published.
    with tempfile.TemporaryDirectory(prefix="qa-request-") as temp:
        req, res = Path(temp)/"request.json", Path(temp)/"response.json"
        write(req, request)
        process = subprocess.Popen([sys.executable, str(adapter), str(req), str(res)],
                                   cwd=adapter.parent, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   start_new_session=True)
        try:
            code = process.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            stop_leftovers(process.pid)
            raise
        if stop_leftovers(process.pid):
            raise Invalid("Adapter left processes in its owned session; remaining groups were stopped")
        if code != 0:
            raise Invalid(f"Adapter exited {code}")
        if not res.is_file() or res.is_symlink() or res.stat().st_size > 1024 * 1024:
            raise Invalid("No valid bounded adapter response")
        result = read(res)
        for name in ("run_id", "project_id", "target_id", "case_id", "attempt", "mode"):
            if name in result and result[name] != request[name]:
                raise Invalid(f"Adapter returned a mismatched {name}")
        valid_result(result, job)
        return result


def materialize_evidence(directory, names):
    rows = []
    if len(names) > 200 or len(set(names)) != len(names):
        raise Invalid("Too many or duplicate evidence records")
    for name in names:
        path = file_in(directory, name)
        if path.stat().st_size == 0:
            raise Invalid("Empty primary evidence")
        rows.append(dict(path=name, bytes=path.stat().st_size, sha256=sha(path)))
    return rows


def execute(root, plan, adapters, inputs, store, timeout, worker=None, worker_holds=None, reviewed_jobs=None):
    plan_sha = seal(root/"plan.json", plan)
    for job in plan["jobs"]:
        if worker is not None and job["worker"] != worker:
            continue
        refs = []
        for attempt in range(1, job["max_attempts"]+1):
            job_id, rid = job["job_id"], job["resource_id"]
            key = f"{job_id}-a{attempt}"
            folder = root/"evidence"/key
            folder.mkdir(parents=True)
            holder = f"{plan['run_id']}/{key}"
            leased = False
            started = now()
            files = []
            bound = None
            try:
                physical = job["domain"] in {"physical_lab", "original_signed_artifact"}
                qualified = not physical or (rid and job["expected_artifact_sha256"] and job["match_environment"])
                contract = job["pair"].get("input_binding")
                options = inputs.get(job["project_id"], {})
                if worker_holds and job_id in worker_holds:
                    result = unavailable(job, "NOT_RUN", "PREFLIGHT_HOLD")
                    result["effect_guard"] = {"job_id": job_id, "boundaries": worker_holds[job_id],
                                              "jobs_digest": reviewed_jobs}
                elif not qualified:
                    reason = (job["pair"].get("reason") or job["pair"].get("unavailable_reason")
                              or "No qualified exclusive physical resource, candidate pin or declared environment")
                    result = unavailable(job, "NOT_RUN", reason)
                elif ((job["worker"] != "local" or job["worker"] in plan.get("hosts", {}))
                      and plan.get("hosts", {}).get(job["worker"]) != socket.gethostname()):
                    result = unavailable(job, "NOT_RUN", f"Assigned worker {job['worker']} must execute this case")
                elif contract and not job.get("input_binding_sha256"):
                    result = unavailable(job, "NOT_RUN", "Source and scenario were not bound at planning time")
                elif contract and ((bound := bind(contract, options)) is None
                                   or bound["sha256"] != job["input_binding_sha256"]):
                    result = unavailable(job, "NOT_RUN", "Worker source or scenario differs from the sealed plan")
                elif rid and not (leased := resources.acquire(store, rid, holder)):
                    result = unavailable(job, "NOT_RUN", f"Exclusive resource {rid} unavailable on this runner")
                else:
                    request = {k:job[k] for k in ("project_id","target_id","case_id","pair")}
                    request.update(run_id=plan["run_id"], job_id=job_id, attempt=attempt,
                                   mode=plan["mode"], evidence_dir=str(folder.resolve()),
                                   inputs=inputs.get(job["project_id"], {}))
                    adapter = adapters[job["project_id"]]
                    root_dir = adapter
                    for _ in Path(job.get("adapter_relpath", adapter.name)).parts:
                        root_dir = root_dir.parent
                    if (sha(adapter) != job["adapter_sha256"]
                            or sha(root_dir / "project.json") != job["project_config_sha256"]
                            or adapter_tree(root_dir) != job["adapter_tree_sha256"]):
                        raise Invalid("Adapter source differs from plan")
                    if bound is not None:
                        request["bound_source_sha256"] = bound["source_sha256"]
                    result = invoke(adapter, request, job, timeout)
                    if bound is not None and bind(contract, options) != bound:
                        raise Invalid("Bound product source or scenario changed during execution")
                    files = materialize_evidence(folder, result["evidence"])
                    if leased:
                        proof = result.get("recovery_evidence", {})
                        baseline, restored = proof.get("baseline"), proof.get("restored")
                        verified = (result["recovery"] == "VERIFIED" and baseline != restored
                                    and {baseline, restored}.issubset(result["evidence"]))
                        if not verified:
                            result = dict(result, status="UNKNOWN", recovery="UNKNOWN",
                                          detail=result["detail"]+"; baseline/restoration proof missing")
            except (OSError, TypeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                result = unavailable(job, "UNKNOWN" if leased else "INFRA_ERROR",
                                     f"Runner: {type(exc).__name__}: {exc}",
                                     "UNKNOWN" if leased else "NOT_REQUIRED")
            # A lost process or publication leaves the lease ACTIVE, blocking reuse.
            binding = {k:job[k] for k in ("job_id","project_id","target_id","case_id","worker")}
            receipt = dict(**binding, worker_hostname=socket.gethostname(), run_id=plan["run_id"], plan_sha256=plan_sha,
                           attempt=attempt, mode=plan["mode"], started_at=started, finished_at=now(),
                           result=result, files=files, input_binding_sha256=bound["sha256"] if bound else None)
            path = root/"receipts"/(key+".json")
            digest = seal(path, receipt)
            refs.append(dict(receipt_id=key, sha256=digest))
            if leased:
                resources.finish(store, rid, holder, result["recovery"]=="VERIFIED" and bool(files))
            if result["status"] != "FAIL" or result["recovery"] == "UNKNOWN":
                break
        seal(root/"children"/(job_id+".json"),
             dict(**binding, run_id=plan["run_id"], plan_sha256=plan_sha, attempts=refs, complete=True))
