"""Exercise the real facade, packaged core and source-backed approach review."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = '''import hashlib,json,platform,sys
from pathlib import Path
r=json.loads(Path(sys.argv[1]).read_text());p=Path(r['evidence_dir']);p.mkdir(exist_ok=True)
e=p/'observed.txt';e.write_text('synthetic connected contract observation\\n')
v={'status':'PASS','detail':'Synthetic contract only','domain':r['pair']['domain'],
'environment':{'os':platform.system(),'arch':platform.machine()},
'artifact':{'identity':'fixture','kind':'synthetic','sha256':hashlib.sha256(e.read_bytes()).hexdigest(),'evidence_scope':r['pair']['domain']},
'evidence':['observed.txt'],'recovery':'NOT_REQUIRED'}
Path(sys.argv[2]).write_text(json.dumps(v))
'''


class QACommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        (self.project / "adapter.py").write_text(ADAPTER)
        pairs = [
            {"target_id": "web", "case_id": "connected", "domain": "synthetic", "platform": "web", "light": True},
            {"target_id": "android", "case_id": "connected", "domain": "synthetic", "platform": "android", "light": False},
        ]
        (self.project / "project.json").write_text(json.dumps({"id": "fixture", "adapter": "adapter.py", "pairs": pairs}))

    def call(self, *args):
        return subprocess.run([sys.executable, "-B", "-m", "agent_os.cli", "qa", *map(str, args)],
                              env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                              capture_output=True, text=True, timeout=30, check=False)

    def summary(self, result):
        self.assertNotIn("REVIEW_UNAVAILABLE", result.stdout, result.stdout + result.stderr)
        start = result.stdout.find("{")
        self.assertGreaterEqual(start, 0, result.stdout + result.stderr)
        return json.loads(result.stdout[start:])

    def test_light_retains_full_obligations_and_scope(self):
        result = self.call("run", "--project", self.project, "--out", self.root / "runs",
                           "--run-id", "light", "--profile", "light",
                           "--development-level", "5", "--development-scope", "selected-module")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        value = self.summary(result)
        self.assertEqual(value["gate"], "BLOCKED")
        self.assertFalse(value["release_authorized"])
        self.assertEqual(value["counts"], {"PASS": 1, "DEFERRED": 1})
        self.assertEqual(len(value["approach_review"]["decisions"]), 1)
        plan = json.loads((self.root / "runs/light/plan.json").read_text())["payload"]
        self.assertEqual(plan["goal"]["development"], {"level": 5, "scope": "selected-module"})

    def test_selected_platform_cannot_produce_full_product_pass(self):
        result = self.call("run", "--project", self.project, "--out", self.root / "runs",
                           "--run-id", "subset", "--profile", "full", "--platform", "web")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        value = self.summary(result)
        self.assertEqual(value["gate"], "BLOCKED")
        self.assertEqual(value["counts"], {"PASS": 1, "DEFERRED": 1})

    def test_full_synthetic_stage_and_read_only_gate(self):
        result = self.call("run", "--project", self.project, "--out", self.root / "runs",
                           "--run-id", "full", "--profile", "full")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        value = self.summary(result)
        self.assertEqual(value["counts"], {"PASS": 2})
        self.assertTrue(all(x["decision"] == "CRITERION_OBSERVED" for x in value["approach_review"]["decisions"]))
        run = self.root / "runs/full"
        before = {p.relative_to(run): p.read_bytes() for p in run.rglob("*") if p.is_file()}
        gate = self.call("gate", run)
        self.assertEqual(gate.returncode, 0, gate.stdout + gate.stderr)
        self.assertEqual(before, {p.relative_to(run): p.read_bytes() for p in run.rglob("*") if p.is_file()})


if __name__ == "__main__":
    unittest.main()
