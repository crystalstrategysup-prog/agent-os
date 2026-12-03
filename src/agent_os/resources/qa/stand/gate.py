from pathlib import Path
from .profiles import checked_holds, plan_jobs
from .protocol import Invalid, file_in, identifier, read, sha, unseal, valid_result


def evaluate(root):
    """Derive all statuses from the immutable plan, child receipts and primary bytes."""
    root = Path(root)
    plan, plan_sha = unseal(file_in(root, "plan.json"))
    if plan.get("mode") not in {"attach", "provision"}:
        raise Invalid("Unsupported plan")
    identifier(plan["run_id"])
    jobs, deferred = plan_jobs(plan)
    issues, rows = [], []
    planned_children, planned_receipts, planned_keys = set(), set(), set()
    for job in jobs:
        jid = identifier(job["job_id"])
        binding = {k:job[k] for k in ("job_id","project_id","target_id","case_id","worker")}
        key = tuple(binding[k] for k in ("project_id","target_id","case_id"))
        if key in planned_keys or jid in planned_children:
            raise Invalid("Duplicate job or target/case in plan")
        planned_keys.add(key)
        planned_children.add(jid)
        binding.update(run_id=plan["run_id"], plan_sha256=plan_sha)
        problem, attempts = [], []
        worker_hold = None
        try:
            child, _ = unseal(file_in(root, f"children/{jid}.json"))
            if child.get("complete") is not True or any(child.get(k)!=v for k,v in binding.items()):
                raise Invalid("Child completion or binding mismatch")
            refs = child["attempts"]
            if not isinstance(refs, list) or not 1 <= len(refs) <= job["max_attempts"]:
                raise Invalid("Missing or excessive attempt references")
            for index, ref in enumerate(refs, 1):
                rid = f"{jid}-a{index}"
                if ref["receipt_id"] != rid:
                    raise Invalid("Missing, duplicate or unordered receipt")
                planned_receipts.add(rid)
                payload, digest = unseal(file_in(root, f"receipts/{rid}.json"))
                if ref["sha256"] != digest or any(payload.get(k)!=v for k,v in binding.items()):
                    raise Invalid("Attempt digest or exact pair binding mismatch")
                if payload["attempt"] != index or payload["mode"] != plan["mode"]:
                    raise Invalid("Attempt index or run mode mismatch")
                result = payload["result"]
                expected_host = plan.get("hosts", {}).get(job["worker"])
                if result.get("status") in {"PASS","FAIL"} and expected_host and expected_host != payload.get("worker_hostname"):
                    raise Invalid("Evidence originated on a different assigned host")
                if (plan["schema_version"] == 2 and job["pair"].get("input_binding")
                        and result.get("status") in {"PASS", "FAIL"}
                        and (not job.get("input_binding_sha256")
                             or payload.get("input_binding_sha256") != job["input_binding_sha256"])):
                    raise Invalid("Executed attempt lacks the sealed source/scenario identity")
                if "effect_guard" in result:
                    guard = result["effect_guard"]
                    assigned = [j for j in jobs if j["worker"] == job["worker"]]
                    if result["status"] != "NOT_RUN" or index != 1 or guard["job_id"] != jid:
                        raise Invalid("Invalid held worker attempt")
                    record = {"job_id": jid, "boundaries": guard["boundaries"]}
                    worker_hold = checked_holds([record], assigned, guard["jobs_digest"])[jid]
                valid_result(result, job)
                if attempts and (attempts[-1]["status"] != "FAIL" or attempts[-1]["recovery"] == "UNKNOWN"):
                    raise Invalid("Unqualified repeat of an attempt")
                files = payload["files"]
                names = result["evidence"]
                if len(set(names)) != len(names) or [f["path"] for f in files] != names:
                    raise Invalid("Missing or conflicting evidence manifest")
                for f in files:
                    path = file_in(root, f"evidence/{rid}/{f['path']}")
                    if not path.stat().st_size or path.stat().st_size != f["bytes"] or sha(path) != f["sha256"]:
                        raise Invalid("Evidence byte length or SHA-256 mismatch")
                attempts.append(dict(attempt=index, receipt_id=rid, **{k:result[k] for k in (
                    "status","domain","detail","environment","artifact","recovery")}, files=files,
                    started_at=payload["started_at"], finished_at=payload["finished_at"],
                    worker_hostname=payload.get("worker_hostname")))
        except (Invalid, OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
            problem.append(str(exc))
        if problem:
            issues.extend(f"{jid}: {message}" for message in problem)
            outcome = "UNKNOWN" if (root/"children"/(jid+".json")).exists() else "NOT_RUN"
        elif any(a["recovery"] == "UNKNOWN" for a in attempts):
            outcome = "UNKNOWN"
        elif len(attempts)>1 and attempts[-1]["status"]=="PASS":
            outcome = "FLAKY"
        else:
            outcome = attempts[-1]["status"]
        rows.append(dict(**{k:job[k] for k in ("project_id","target_id","case_id","job_id","required","domain")},
                         status=outcome, attempts=attempts, issues=problem))
        if worker_hold is not None and not problem:
            rows[-1].update(effect_held=True, hold_boundaries=worker_hold)
    for job, row in zip(jobs, rows):
        row["resource_id"] = job.get("resource_id")
        if plan.get("hosts", {}).get(job["worker"]):
            row["planned_hostname"] = plan["hosts"][job["worker"]]
        scenario = "/".join(row[k] for k in ("project_id", "target_id", "case_id"))
        selected = job["pair"].get("mechanism")
        row["mechanism_declared"] = isinstance(selected, str) and bool(selected.strip())
        row["mechanism"] = selected if row["mechanism_declared"] else "adapter/" + scenario
        row["input_binding"] = ("source_and_scenario" if job.get("input_binding_sha256")
                                else "artifact_pin" if job.get("expected_artifact_sha256") else "undeclared")
        goal = job["pair"].get("goal")
        if isinstance(goal, str) and goal.strip():
            row["goal"] = goal
    active_rows = list(rows)
    held = {h["job_id"]:h["boundaries"] for h in plan.get("effect_guard", {}).get("holds", [])}
    seen_job_ids = set(planned_children)
    for job in deferred:
        jid = identifier(job["job_id"])
        key = tuple(job[k] for k in ("project_id", "target_id", "case_id"))
        if key in planned_keys or jid in seen_job_ids:
            raise Invalid("Duplicate deferred job or target/case in plan")
        planned_keys.add(key)
        seen_job_ids.add(jid)
        fields = {k: job[k] for k in ("project_id", "target_id", "case_id", "job_id", "required", "domain")}
        if jid in held:
            row = dict(fields, status="NOT_RUN", deferred_reason="PREFLIGHT_HOLD",
                       effect_held=True, hold_boundaries=held[jid], attempts=[], issues=[])
            active_rows.append(row)
        else:
            row = dict(fields, status="DEFERRED", deferred_reason=job["deferred_reason"], attempts=[], issues=[])
        rows.append(row)
    for directory, expected in (("children",planned_children), ("receipts",planned_receipts)):
        names = {x.name for x in (root/directory).iterdir()} if (root/directory).is_dir() else set()
        unexpected = names - {entry+".json" for entry in expected}
        if unexpected:
            issues.append(f"Unexpected or conflicting {directory}: {', '.join(sorted(unexpected))}")
    conflict_dir = root/"conflicts"
    if conflict_dir.is_symlink() or (conflict_dir.exists() and (not conflict_dir.is_dir() or any(conflict_dir.iterdir()))):
        issues.append("Unresolved conflict in worker receipt deliveries")
    if "source_event" in plan:
        try:
            guard, _ = unseal(file_in(root,"source-check.json"))
            if (guard["run_id"] != plan["run_id"] or guard["before"] != plan["source_event"]["fingerprint"]
                    or guard["after"] != guard["before"]):
                raise Invalid("Source inputs changed during the run")
        except (OSError,Invalid,ValueError,KeyError,TypeError) as exc:
            issues.append(f"Source continuity: {exc}")
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0)+1
    passed = not issues and all(row["status"]=="PASS" for row in rows if row["required"])
    verdict = dict(schema_version=1, run_id=plan["run_id"], mode=plan["mode"], plan_sha256=plan_sha, created_at=plan.get("created_at"),
                gate="PASS" if passed else "BLOCKED", release_authorized=False,
                counts=counts, issues=issues, rows=rows)
    if plan["schema_version"] == 2:
        stage = [row for row in active_rows if row["required"]]
        stage_passed = bool(stage) and not issues and all(row["status"] == "PASS" for row in stage)
        verdict.update(profile=plan["profile"], platforms=plan["platforms"], declared_platforms=plan["declared_platforms"],
                       stage_gate="PASS" if stage_passed else "BLOCKED")
    return verdict
