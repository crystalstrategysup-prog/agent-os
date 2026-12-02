"""Selection of project-declared scenarios; worker requests retain the v1 contract."""
import hashlib
from .protocol import DIGEST, Invalid, encoded, identifier


def jobs_digest(jobs):
    return hashlib.sha256(encoded(jobs)).hexdigest()


def check_jobs(jobs, expected):
    if expected is not None and (not DIGEST.fullmatch(expected) or jobs_digest(jobs) != expected):
        raise Invalid("Active QA jobs differ from the reviewed plan")



def select(plan, profile, platforms, light_cases=()):
    if profile not in {"light", "full"}:
        raise Invalid("Unsupported QA profile")
    jobs = plan["jobs"]
    inventory = {}
    for job in jobs:
        project = job["project_id"]
        platform = identifier(job["pair"].get("platform", job["target_id"]))
        inventory.setdefault(project, set()).add(platform)
        if type(job["pair"].get("light", False)) is not bool:
            raise Invalid("pair.light must be boolean")

    if light_cases and profile != "light":
        raise Invalid("--light-case applies to the light profile only")
    requested_cases = set(light_cases)
    matched = set()
    chosen = {}
    for value in platforms:
        project, sep, platform = value.partition("=")
        if not sep and len(inventory) == 1:
            project, platform = next(iter(inventory)), value
        if project not in inventory or platform not in inventory[project]:
            raise Invalid("Unknown selection; use PROJECT=PLATFORM from a selected manifest")
        chosen.setdefault(project, set()).add(platform)

    # A partially specified portfolio must never silently select all other projects.
    if chosen and set(chosen) != set(inventory):
        raise Invalid("Specify at least one platform for each selected project")
    chosen = chosen or inventory
    active, deferred = [], []
    for job in jobs:
        if job["pair"].get("platform", job["target_id"]) not in chosen[job["project_id"]]:
            deferred.append(dict(job, deferred_reason="PLATFORM_NOT_SELECTED"))
            continue
        case_key = f"{job['project_id']}={job['target_id']}/{job['case_id']}"
        if case_key in requested_cases:
            matched.add(case_key)
        fast = case_key in requested_cases if requested_cases else job["pair"].get("light", False)
        if profile == "light" and not fast:
            deferred.append(dict(job, deferred_reason="FULL_PROFILE_ONLY"))
        else:
            active.append(job)
    if matched != requested_cases:
        raise Invalid("Light case is unknown or outside the selected platforms")
    if not any(job["required"] for job in active + deferred):
        raise Invalid("The selected scope contains no required cases")
    # Keep non-executable obligations outside jobs. A v1 worker receiving a v2
    # plan cannot inadvertently execute a deferred operation. A v1 gate rejects v2.
    plan.update(schema_version=2, profile=profile, light_cases=sorted(requested_cases), jobs=active, deferred_jobs=deferred,
                platforms={p: sorted(v) for p, v in chosen.items()},
                declared_platforms={p: sorted(v) for p, v in inventory.items()})
    return plan


def plan_jobs(plan):
    version = plan.get("schema_version")
    if type(version) is not int or version not in (1, 2):
        raise Invalid("Unsupported plan version")
    jobs = plan["jobs"]
    deferred = []
    if version == 2:
        check_jobs(jobs, plan.get("jobs_digest"))
        profile = plan.get("profile")
        deferred = plan["deferred_jobs"]
        platforms = plan.get("platforms")
        if profile not in {"full", "light"}:
            raise Invalid("Invalid profile")
        def platform_set(mapping):
            if not isinstance(mapping, dict) or not mapping:
                raise Invalid("Missing platform inventory")
            result = set()
            for project, names in mapping.items():
                if not isinstance(names, list) or not names:
                    raise Invalid("Invalid platform selection")
                result.update((identifier(project), identifier(name)) for name in names)
            return result
        selected = platform_set(platforms)
        declared = platform_set(plan.get("declared_platforms"))
        if not selected <= declared:
            raise Invalid("Requested platform outside the sealed manifest inventory")
        cases = plan.get("light_cases", [])
        if not isinstance(cases, list) or (cases and profile != "light"):
            raise Invalid("Invalid light-case selection")
        requested = set(cases)
        matched = set()
        guard = plan.get("effect_guard")
        holds = {}
        if guard is not None:
            joined = {j["job_id"]: j for j in jobs}
            for job in deferred:
                if job.get("deferred_reason") == "PREFLIGHT_HOLD":
                    joined[job["job_id"]] = {k:v for k,v in job.items() if k != "deferred_reason"}
            order = guard["reviewed_order"]
            if len(order) != len(joined) or set(order) != set(joined):
                raise Invalid("Invalid guarded job order")
            original = [joined[key] for key in order]
            holds = checked_holds(guard["holds"], original, guard["jobs_digest"])
        actual = set()
        for group, active in [(jobs, True), (deferred, False)]:
            for job in group:
                target = (job["project_id"], job["pair"].get("platform", job["target_id"]))
                actual.add(target)
                light = job["pair"].get("light", False)
                case_key = f"{job['project_id']}={job['target_id']}/{job['case_id']}"
                if case_key in requested:
                    matched.add(case_key)
                fast = case_key in requested if requested else light
                reason = (None if target in selected else "PLATFORM_NOT_SELECTED")
                if reason is None and profile == "light" and not fast:
                    reason = "FULL_PROFILE_ONLY"
                if reason is None and job["job_id"] in holds:
                    reason = "PREFLIGHT_HOLD"
                if (type(light) is not bool or active != (reason is None)
                        or job.get("deferred_reason") != reason):
                    raise Invalid("Job assignment disagrees with the sealed profile")
        if matched != requested:
            raise Invalid("Unknown sealed light case")
        if declared != actual:
            raise Invalid("Sealed platform scope does not match job inventory")
    if not any(j.get("required") is True for j in jobs + deferred):
        raise Invalid("Empty required matrix")
    return jobs, deferred


def observations(verdict):
    """Stable scenario keys and evidence references; no automatic next action."""
    outcomes = {"NOT_RUN": "BLOCKED", "DEFERRED": "BLOCKED", "INFRA_ERROR": "UNKNOWN",
                "FLAKY": "CONTRADICTED"}
    result = []
    for row in verdict["rows"]:
        if row["status"] == "DEFERRED" or row.get("effect_held"):
            continue
        scenario = "/".join(row[key] for key in ("project_id", "target_id", "case_id"))
        context = dict(criterion=scenario, mechanism=row["mechanism"], mechanism_declared=row["mechanism_declared"],
                       goal=row.get("goal", scenario))
        for attempt in row["attempts"]:
            status = attempt["status"]
            outcome = outcomes.get(status, status)
            if attempt["recovery"] == "UNKNOWN":
                outcome = "UNKNOWN"
            result.append(dict(context, outcome=outcome,
                               frontier=f"{scenario}/{row['domain']}/{status}",
                               evidence=f"{verdict['run_id']}/receipts/{attempt['receipt_id']}.json",
                               reason=attempt["detail"][:480],
                               artifact_sha256=attempt["artifact"].get("sha256"), plan_sha256=verdict["plan_sha256"]))
        if row["issues"] or not row["attempts"] or row["status"] == "FLAKY":
            result.append(dict(context, outcome=outcomes.get(row["status"], row["status"]),
                               frontier=f"{scenario}/gate/{row['status']}",
                               evidence=f"{verdict['run_id']}/plan.json#{row['job_id']}",
                               reason="; ".join(row["issues"]) or row["status"]))
    return result


def checked_holds(records, jobs, expected):
    """Only a reviewed active job can receive an additional negative effect restriction."""
    if records and expected is None:
        raise Invalid("A preflight hold requires the reviewed jobs digest")
    check_jobs(jobs, expected)
    by_id = {job["job_id"] for job in jobs}
    holds = {}
    for record in records:
        if not isinstance(record, dict) or set(record) != {"job_id", "boundaries"}:
            raise Invalid("Invalid preflight hold record")
        key = identifier(record["job_id"])
        boundaries = record["boundaries"]
        if key not in by_id or key in holds or not isinstance(boundaries, list) or not 1 <= len(boundaries) <= 128:
            raise Invalid("Unknown, duplicate, or empty preflight hold")
        for boundary in boundaries:
            if not isinstance(boundary, dict) or set(boundary) != {"kind", "scope", "reference"}:
                raise Invalid("Use the original kind, scope, and reference of the effect boundary")
            if boundary["kind"] not in {"protected", "unknown_authority", "unknown_effect", "implementation"}:
                raise Invalid("Invalid preflight boundary kind")
            for field, maximum in (("scope", 1024), ("reference", 4000)):
                value = boundary[field]
                if not isinstance(value, str) or not value.strip() or len(value) > maximum:
                    raise Invalid("Invalid preflight boundary scope or evidence reference")
        holds[key] = boundaries
    return holds


def seal_holds(plan, records, expected):
    jobs = plan["jobs"]
    holds = checked_holds(records, jobs, expected)
    if not holds:
        return
    plan["effect_guard"] = {"jobs_digest": expected, "reviewed_order": [j["job_id"] for j in jobs],
                            "holds": records}
    plan["deferred_jobs"].extend(dict(j, deferred_reason="PREFLIGHT_HOLD") for j in jobs if j["job_id"] in holds)
    plan["jobs"] = [j for j in jobs if j["job_id"] not in holds]
    plan["jobs_digest"] = jobs_digest(plan["jobs"])
