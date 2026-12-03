"""Review the same per-case evidence received by the normal QA façade."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from agent_os import qa_module as qa

CASE = "App/Web/Open"
FIXED = {"project_id": "App", "target_id": "Web", "case_id": "Open"}


def run(name, time, statuses, recovery="NOT_REQUIRED", mechanism="RemoteStore"):
    attempts = [
        {"receipt_id": f"job-0001-a{i}", "status": status, "domain": "web",
         "detail": "observed", "artifact": {}, "recovery": recovery, "finished_at": time}
        for i, status in enumerate(statuses, 1)
    ]
    status = "UNKNOWN" if recovery == "UNKNOWN" else (
        "FLAKY" if list(statuses) == ["FAIL", "PASS"] else statuses[-1] if statuses else "NOT_RUN"
    )
    row = {
        **FIXED, "mechanism": mechanism, "mechanism_declared": True, "goal": "Reopen the edit.",
        "domain": "web", "issues": [], "attempts": attempts, "status": status, "job_id": "job-0001",
    }
    return {"run_id": name, "created_at": time, "plan_sha256": name, "rows": [row]}


def candidate(name="Transaction", scope="isolated/Data"):
    return {"mechanism": name, "scope": scope, "probe": "reopen a new edit",
            "prediction": "the saved bytes are present", "exit_when": "compare reopened bytes"}


class QaApproachReview(unittest.TestCase):
    def test_flaky_returns_one_final_decision_including_primary_attempts(self):
        current = run("r2", "2026-01-02T01:00:00Z", ["FAIL", "PASS"])
        review = qa.review_observations(current, [], {"scenarios": {CASE: {"alternatives": [candidate()]}}})
        self.assertEqual(len(review["decisions"]), 1)
        decision = review["decisions"][0]
        self.assertEqual(decision["decision"], "COMPARE")
        self.assertEqual(decision["reason"], "current_prediction_contradicted")
        self.assertEqual(decision["observations_considered"], 3)
        self.assertEqual(decision["goal"], "Reopen the edit.")

    def test_unexecuted_plans_and_receipts_published_after_plan_are_excluded(self):
        first = run("first", "2026-01-01T01:00:00Z", [])
        delayed = run("overlap", "2026-01-01T01:00:00Z", ["FAIL"])
        delayed["rows"][0]["attempts"][0]["finished_at"] = "2026-01-03T03:00:00Z"
        current = run("second", "2026-01-03T01:00:00Z", ["FAIL"])
        future = run("future", "2026-01-04T01:00:00Z", ["FAIL"])
        timeless = run("undated", None, ["FAIL"])
        result = qa.review_observations(current, [delayed, first, future, timeless])
        self.assertEqual(result["decisions"][0]["decision"], "CONTINUE")
        self.assertEqual(result["history_runs"], [])
        self.assertCountEqual(result["limitations"], ["HISTORY_NOT_BEFORE_PLAN:overlap",
                              "HISTORY_NOT_BEFORE_PLAN:future", "HISTORY_TIME_UNKNOWN:undated"])
        missing_tool = run("tool", "2026-01-02T01:00:00Z", ["NOT_RUN"])
        prior = qa.review_observations(current, [missing_tool])
        self.assertEqual(prior["history_runs"], ["tool"])
        self.assertEqual(prior["decisions"][0]["observations_considered"], 2)

    def test_earlier_unknown_survives_latest_success_and_scope_alias(self):
        first = run("prior", "2026-01-01T01:00:00Z", ["UNKNOWN"], recovery="UNKNOWN")
        current = run("new", "2026-01-02T01:00:00Z", ["PASS"])
        for verdict in (first, current):
            verdict["rows"][0]["resource_id"] = "fixture-resource"
            verdict["rows"][0]["attempts"][0]["worker_hostname"] = "fixture-host"
        context = {"scenarios": {CASE: {"current": {"mechanism": "Renamed", "scope": "Device/A"}}}}
        decision = qa.review_observations(current, [first], context)["decisions"][0]
        self.assertEqual(decision["decision"], "RECONCILE")
        self.assertEqual(decision["current"]["mechanism"], "RemoteStore")
        self.assertEqual(decision["requested_mechanism"], "Renamed")
        owner = decision["open_recoveries"][0]
        self.assertEqual({r["scope"] for r in decision["held_boundaries"]}, {owner["resource_scope"]})
        self.assertEqual((owner["resource_id"], owner["worker_hostname"]), ("fixture-resource", "fixture-host"))
        self.assertEqual({r["reference"] for r in decision["held_boundaries"]}, {"prior/job-0001-a1"})

    def test_distinct_bound_resource_or_unbound_history_keeps_origin_without_vetoing_a_new_result(self):
        first = run("old", "2026-01-01T01:00:00Z", ["UNKNOWN"], recovery="UNKNOWN")
        current = run("new", "2026-01-02T01:00:00Z", ["PASS"])
        current["rows"][0].update(resource_id="new-device")
        current["rows"][0]["attempts"][0]["worker_hostname"] = "host"
        for resource in (None, "old-device"):
            first["rows"][0].update(resource_id=resource)
            first["rows"][0]["attempts"][0]["worker_hostname"] = "host"
            decision = qa.review_observations(current, [first])["decisions"][0]
            self.assertEqual(decision["decision"], "CRITERION_OBSERVED")
            self.assertEqual(decision["held_boundaries"], [])
            self.assertEqual(decision["open_recoveries"][0]["reference"], "old/job-0001-a1")
            jobs = [{**FIXED, "resource_id": "new-device", "worker": "w"}]
            self.assertEqual(qa._held_jobs(jobs, {}, [first], {"w": "host"})[0], [])
        jobs[0].update(resource_id="old-device", case_id="different-case")
        self.assertEqual(qa._held_jobs(jobs, {}, [first], {"w": "host"})[0][0]
                         ["boundaries"][0]["reference"], "old/job-0001-a1")

    def test_context_capacity_leaves_room_for_primary_recoveries(self):
        current = run("now", "2026-01-02T01:00:00Z", ["UNKNOWN"], recovery="UNKNOWN")
        limits = [{"kind": "protected", "scope": "other/asset", "reference": f"owner/{i}"} for i in range(64)]
        ctx = {"scenarios": {CASE: {"boundaries": limits}}}
        review = qa.review_observations(current, [], ctx)
        self.assertEqual(review["decisions"][0]["decision"], "RECONCILE")
        self.assertEqual(len(review["decisions"][0]["held_boundaries"]), 65)
        limits.append({"kind": "protected", "scope": "other/asset", "reference": "overflow"})
        with self.assertRaisesRegex(ValueError, "SCENARIO_BOUNDARY_LIMIT"):
            qa._approach_context(ctx)

    def test_prior_results_do_not_get_reassigned_to_a_new_mechanism(self):
        previous = run("a", "2026-01-01T01:00:00Z", ["FAIL"])
        new = run("b", "2026-01-02T01:00:00Z", ["PASS"], mechanism="Transaction")
        ctx = {"scenarios": {CASE: {"current": {"mechanism": "RemoteStore", "scope": "Device/A"},
                                     "alternatives": [candidate()]}}}
        answer = qa.review_observations(new, [previous], ctx)["decisions"][0]
        self.assertEqual(answer["decision"], "CRITERION_OBSERVED")
        self.assertEqual(answer["basis"], ["b/receipts/job-0001-a1.json"])

    def test_preflight_holds_actual_scope_even_if_other_probe_is_available(self):
        spec = {CASE: {"current": {"mechanism": "RemoteStore", "scope": "Device/A"},
                       "boundaries": [{"kind": "protected", "scope": "Device", "reference": "owner/pause"}],
                       "alternatives": [candidate()]},
                "App/Web/Other": {"current": {"mechanism": "reader", "scope": "Device/A/read"}}}
        jobs = [FIXED, {**FIXED, "case_id": "Other"}, {**FIXED, "case_id": "Separate"}]
        rows, available = qa._held_jobs(jobs, spec, [])
        self.assertEqual([r["criterion"] for r in rows], [CASE, "App/Web/Other"])
        self.assertEqual(available, ["App/Web/Separate"])
        spec[CASE]["boundaries"][0]["scope"] = "*"
        rows, available = qa._held_jobs(jobs, spec, [])
        self.assertEqual([r["criterion"] for r in rows], [CASE])
        self.assertIn("App/Web/Other", available)

    def test_real_preview_and_worker_preflight_do_not_create_run_or_execute_adapter(self):
        from agent_os.resources.qa.stand.profiles import jobs_digest
        from agent_os.resources.qa.stand.protocol import seal

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "project"
            project.mkdir()
            witness = root / "would-have-run"
            (project / "adapter.py").write_text(f"from pathlib import Path\nPath({str(witness)!r}).touch()\n")
            (project / "project.json").write_text(json.dumps({
                "id": "App", "adapter": "adapter.py",
                "pairs": [{"target_id": "Web", "case_id": "Open", "domain": "web", "required": True}],
            }))
            output = root / "runs"
            args = ["run", "--project", str(project), "--out", str(output), "--timeout=1"]
            context = {CASE: {"boundaries": [{"kind": "unknown_effect", "scope": "*", "reference": "original"}]}}
            _, hold = qa._preflight(sys.executable, args, context, [])
            self.assertFalse(hold["adapters_executed"])
            self.assertEqual(hold["held"][0]["boundaries"][0]["reference"], "original")
            self.assertFalse(output.exists())
            self.assertFalse(witness.exists())

            acceptable, stop = qa._preflight(sys.executable, args, {}, [])
            self.assertIsNone(stop)
            self.assertIn("--expect-jobs-digest", acceptable)
            preview = qa._core_call(sys.executable, ["plan", "--preview", "--project", str(project), "--out", str(output)])
            plan = json.loads(preview.stdout)
            self.assertEqual(acceptable[-1], jobs_digest(plan["jobs"]))
            manual = {"job_id": plan["jobs"][0]["job_id"], "boundaries": context[CASE]["boundaries"]}
            direct = [*args, "--hold-job", json.dumps(manual), "--expect-jobs-digest", acceptable[-1]]
            _, merged = qa._preflight(sys.executable, direct, context, [])
            self.assertEqual(merged["held"][0]["boundaries"], manual["boundaries"])
            with self.assertRaises(ValueError):
                qa._preflight(sys.executable, [*args, "--hold-job", json.dumps(manual)], context, [])
            sealed = root / "worker-plan.json"
            seal(sealed, plan)
            worker = ["worker", "--project", str(project), "--out", str(output),
                      "--plan", str(sealed), "--worker-id", "local"]
            _, hold = qa._preflight(sys.executable, worker, context, [])
            self.assertEqual(hold["status"], "BLOCKED")
            self.assertFalse(witness.exists())
            self.assertFalse(output.exists())
