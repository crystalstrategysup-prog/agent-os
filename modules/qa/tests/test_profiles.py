"""Profile and bootstrap qualification. Fake Gradle is a protocol fixture only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from stand.bootstrap import bootstrap, doctor
from stand.fleet import worker, collect
from stand.gate import evaluate
from stand.profiles import jobs_digest, observations, seal_holds, select
from stand.protocol import Invalid, read, seal, write
from stand.report import publish
from stand.runner import execute, make_plan

ROOT = Path(__file__).resolve().parents[1]


class ProfileQualification(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.adapter = self.root / "qa"
        bootstrap("example", self.adapter, ["web", "android"])
        self.entry = self.root / "index.html"
        self.entry.write_text("<html><body>Hello</body></html>")
        self.inputs = {"example": {"web_entry": str(self.entry)}}

    def plan(self, profile, platforms=(), cases=()):
        plan, adapters = make_plan([self.adapter], self.inputs, "example", "provision", 0)
        return select(plan, profile, platforms, cases), adapters

    def run_plan(self, plan, adapters):
        site = self.root / "run"
        site.mkdir()
        execute(site, plan, adapters, self.inputs, None, 12)
        return site

    def test_light_preserves_full_obligations_and_report(self):
        plan, adapters = self.plan("light", ["web"])
        root = self.run_plan(plan, adapters)
        verdict = evaluate(root)
        self.assertEqual(verdict["counts"], {"PASS": 1, "DEFERRED": 5})
        self.assertEqual((verdict["stage_gate"], verdict["gate"]), ("PASS", "BLOCKED"))
        self.assertFalse(verdict["release_authorized"])
        self.assertEqual(len(list((root / "children").iterdir())), 1)
        self.assertEqual([o["criterion"] for o in observations(verdict)], ["example/web/document"])
        verdict["approach_review"] = {"decisions": [{"criterion": "<example>", "decision": "CONTINUE"}]}
        publish(root, verdict)
        self.assertIn("&lt;example&gt;", (root / "index.html").read_text())
        self.assertIn("DEFERRED", (root / "index.html").read_text())

    def test_explicit_selection_and_no_implicit_platforms(self):
        plan, _ = self.plan("full", ["example=web", "example=android"])
        self.assertEqual(plan["platforms"], {"example": ["android", "web"]})
        self.assertEqual(len(plan["jobs"]), 6)
        with self.assertRaises(Invalid):
            self.plan("full", ["windows"])
        with self.assertRaises(Invalid):
            self.plan("light", ["android"], ["example=web/document"])

    def test_light_override_on_legacy_manifest(self):
        cfg = read(self.adapter / "project.json")
        for pair in cfg["pairs"]:
            pair.pop("light")
        write(self.adapter / "project.json", cfg)
        plan, adapters = self.plan("light", ["web"], ["example=web/document"])
        self.assertEqual(evaluate(self.run_plan(plan, adapters))["stage_gate"], "PASS")

    def test_full_mixed_scope_cannot_convert_unbound_to_pass(self):
        plan, adapters = self.plan("full")
        verdict = evaluate(self.run_plan(plan, adapters))
        self.assertEqual(len(verdict["rows"]), 6)
        self.assertEqual(verdict["gate"], "BLOCKED")
        self.assertEqual(verdict["counts"]["PASS"], 1)

    def test_saved_levels_doctor_and_no_overwrite(self):
        cfg = read(self.adapter / "project.json")
        cfg["goal"] = {"development": {"level": 1, "scope": "mobile"}}
        write(self.adapter / "project.json", cfg)
        plan, _ = self.plan("light")
        self.assertEqual(plan["goal"], cfg["goal"])
        self.assertFalse(doctor([self.adapter])["adapters_executed"])
        with self.assertRaises(Invalid):
            bootstrap("different", self.adapter, ["ios"])
        other = self.root / "other"
        bootstrap("other", other, ["ios"])
        mixed, _ = make_plan([self.adapter, other], {}, "mix", "attach", 0)
        self.assertEqual(mixed["goal"]["project_development"]["example"], cfg["goal"]["development"])
        with self.assertRaises(Invalid):
            select(mixed, "full", ["other=ios"])

    def test_missing_required_light_cases_cannot_pass_stage(self):
        plan, adapters = self.plan("light", ["web"])
        plan["deferred_jobs"].extend(plan["jobs"])
        plan["jobs"] = []
        root = self.root / "invalid"
        root.mkdir()
        seal(root / "plan.json", plan)
        with self.assertRaises(Invalid):
            evaluate(root)

    def test_real_cli_and_plan_observe_exit_codes(self):
        run = subprocess.run([sys.executable, str(ROOT / "lab.py"), "plan",
                              "--project", str(self.adapter), "--out", str(self.root / "plans"),
                              "--platform", "web", "--profile", "light", "--run-id", "demo"],
                             text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        location = self.root / "plans" / "demo"
        before = {p.name for p in location.iterdir()}
        for command, expected in [("observe", 0), ("gate", 2)]:
            result = subprocess.run([sys.executable, str(ROOT / "lab.py"), command, str(location)],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual(json.loads(result.stdout)["gate"], "BLOCKED")
        self.assertEqual(before, {p.name for p in location.iterdir()})

    def test_full_platform_filter_keeps_sibling_obligations(self):
        plan, adapters = self.plan("full", ["web"])
        root = self.run_plan(plan, adapters)
        verdict = evaluate(root)
        android = [r for r in verdict["rows"] if r["target_id"] == "android"]
        self.assertEqual(len(android), 4)
        self.assertTrue(all(r["deferred_reason"] == "PLATFORM_NOT_SELECTED" for r in android))
        self.assertEqual(verdict["gate"], "BLOCKED")

    def test_source_substitution_and_wrong_host_prevent_execution(self):
        plan, adapters = self.plan("light", ["web"])
        self.entry.write_text("<html><body>Different release</body></html>")
        out = self.run_plan(plan, adapters)
        self.assertEqual(evaluate(out)["counts"], {"NOT_RUN": 1, "DEFERRED": 5})
        self.assertFalse(list(out.rglob("observation.json")))
        plan, adapters = self.plan("light", ["web"])
        plan["hosts"]["local"] = "some-other-host"
        out = self.root / "different-host"
        out.mkdir()
        execute(out, plan, adapters, self.inputs, None, 12)
        self.assertFalse(list(out.rglob("observation.json")))

    def test_plan_preview_and_pre_effect_digest_guard(self):
        inputs = self.root / "inputs"
        write(inputs, self.inputs)
        args = ["--project", str(self.adapter), "--inputs", str(inputs), "--profile", "light",
                "--platform", "web"]
        program = [sys.executable, "-B", str(ROOT / "lab.py")]
        preview = subprocess.run(program + ["plan", "--preview"] + args, capture_output=True, text=True)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        plan = json.loads(preview.stdout)
        self.assertEqual(jobs_digest(plan["jobs"]), plan["jobs_digest"])
        self.entry.write_text("<html><body>Changed after review</body></html>")
        output = self.root / "never-created"
        refused = subprocess.run(program + ["run", "--out", str(output), "--expect-jobs-digest",
                                             plan["jobs_digest"]] + args, capture_output=True, text=True)
        self.assertEqual(refused.returncode, 1)
        self.assertFalse(output.exists())

    def mixed_hold(self):
        src = self.root / "android"
        manifest = src / "app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("<manifest/>")
        self.inputs["example"]["android_project"] = str(src)
        plan, adapters = self.plan("light")
        job_id = plan["jobs"][0]["job_id"]
        hold = {"job_id": job_id, "boundaries": [{"kind":"unknown_effect", "scope":"native-device",
                                                  "reference":"original-stop-A"}]}
        return plan, adapters, hold

    def test_sealed_mixed_run_keeps_independent_effect_and_original_hold(self):
        plan, adapters, hold = self.mixed_hold()
        pin = jobs_digest(plan["jobs"])
        with self.assertRaises(Invalid):
            seal_holds(plan, [hold], None)
        seal_holds(plan, [hold], pin)
        self.assertNotIn(hold["job_id"], {j["job_id"] for j in plan["jobs"]})
        root = self.run_plan(plan, adapters)
        verdict = evaluate(root)
        self.assertEqual(verdict["counts"], {"PASS":1, "NOT_RUN":1, "DEFERRED":4})
        row = next(r for r in verdict["rows"] if r.get("effect_held"))
        self.assertEqual(row["hold_boundaries"][0]["reference"], "original-stop-A")
        self.assertEqual(row["attempts"], [])
        self.assertFalse((root/"evidence"/(hold["job_id"]+"-a1")).exists())
        self.assertEqual((verdict["gate"], verdict["stage_gate"]), ("BLOCKED", "BLOCKED"))
        self.assertEqual(len(observations(verdict)), 1)

    def test_combined_policy_and_history_boundaries_fit_one_held_job(self):
        plan, adapters, hold = self.mixed_hold()
        hold["boundaries"] = [dict(kind="protected", scope="device", reference="owner-" + str(i))
                              for i in range(64)] + [dict(kind="unknown_effect", scope="device",
                                                         reference="old-holder-" + str(i)) for i in range(8)]
        seal_holds(plan, [hold], jobs_digest(plan["jobs"]))
        verdict = evaluate(self.run_plan(plan, adapters))
        guarded = next(row for row in verdict["rows"] if row.get("effect_held"))
        self.assertEqual(guarded["hold_boundaries"], hold["boundaries"])
        self.assertEqual(verdict["counts"]["PASS"], 1)

    def test_extra_worker_hold_preserves_plan_and_survives_collection(self):
        import socket
        plan, adapters, hold = self.mixed_hold()
        plan["hosts"] = {"local":socket.gethostname()}
        local = self.root / "coordinator"
        local.mkdir()
        seal(local/"plan.json", plan)
        pin = jobs_digest(plan["jobs"])
        worker(local/"plan.json", self.root/"shards", "local", [self.adapter], self.inputs, None, 10,
               expected_jobs=pin, hold_records=[hold])
        collect(local, self.root/"shards/example", "local")
        verdict = evaluate(local)
        self.assertEqual(verdict["counts"], {"PASS":1,"NOT_RUN":1,"DEFERRED":4})
        row = next(r for r in verdict["rows"] if r.get("effect_held"))
        self.assertEqual(row["hold_boundaries"], hold["boundaries"])
        self.assertEqual(row["attempts"][0]["files"], [])
        self.assertEqual(row["planned_hostname"], row["attempts"][0]["worker_hostname"])

    def test_android_fresh_outputs_and_junit_qualification(self):
        # The synthetic Gradle executable does not start a JVM. Supply its
        # equally synthetic Java prerequisite without relying on the host JDK.
        tool_dir = self.root / "fixture-tools"
        tool_dir.mkdir()
        java = tool_dir / "java"
        java.write_text("#!/bin/sh\nexit 1\n")
        java.chmod(0o700)
        environment = patch.dict(os.environ, {"PATH": str(tool_dir) + os.pathsep + os.environ.get("PATH", "")})
        environment.start()
        self.addCleanup(environment.stop)
        src = self.root / "android-source"
        manifest = src / "app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("<manifest/>")
        source_digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
        wrapper = src / "gradlew"
        # The tool stand-in writes a structural APK fixture and JUnit XML.
        # This qualifies the adapter logic only; no real Android toolchain was used.
        wrapper.write_text("#!" + sys.executable + "\n" + '''import sys, zipfile, struct
from pathlib import Path
if sys.argv[-1].endswith('assembleDebug'):
    output = Path('app/build/outputs/apk/debug/fixture.apk')
    output.parent.mkdir(parents=True)
    with zipfile.ZipFile(output, 'w') as z:
        z.writestr('AndroidManifest.xml', struct.pack('<HHI', 3, 8, 12) + b'test')
else:
    output = Path('app/build/test-results/testDebugUnitTest/TEST-fixture.xml')
    output.parent.mkdir(parents=True)
    output.write_text('<testsuite><testcase name="smoke"/></testsuite>')
''')
        wrapper.chmod(0o700)
        self.inputs["example"].update(android_project=str(src), use_project_gradlew=True)
        plan, adapters = self.plan("full", ["android"])
        root = self.run_plan(plan, adapters)
        verdict = evaluate(root)
        self.assertEqual(verdict["counts"], {"PASS": 3, "NOT_RUN": 1, "DEFERRED": 2})
        self.assertEqual(verdict["rows"][0]["attempts"][0]["artifact"]["sha256"], source_digest)
        self.assertTrue(list((root / "evidence").rglob("debug.apk")))
        self.assertFalse((src / "app/build").exists())
        # A previous source-tree build must not be accepted in a new attempt.
        stale = src / "app/build/outputs/apk/debug/old.apk"
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"old")
        wrapper.write_text("#!/bin/sh\nexit 0\n")
        self.root = self.root / "next"
        self.root.mkdir()
        plan, adapters = self.plan("full", ["android"])
        verdict = evaluate(self.run_plan(plan, adapters))
        self.assertEqual(verdict["counts"], {"PASS": 1, "FAIL": 2, "NOT_RUN": 1, "DEFERRED": 2})
