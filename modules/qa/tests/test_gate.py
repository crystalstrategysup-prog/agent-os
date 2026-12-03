"""Platform qualification: all adapters and artifacts in this suite are fixtures."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from stand import resources
from stand.fleet import collect, worker
from stand.gate import evaluate
from stand.protocol import Invalid, read, seal, sha, unseal, write
from stand.report import publish
from stand.runner import execute, make_plan

ADAPTER = """import hashlib,json,platform,sys
from pathlib import Path
request=json.loads(Path(sys.argv[1]).read_text())
root=Path(request['evidence_dir'])
(root/'capture.txt').write_text('observed fixture')
domain=request['pair']['domain']
trace={'status':request['inputs'].get('sequence',['PASS'])[request['attempt']-1],
       'domain':domain,'environment':{'os':'FixtureOS','arch':'fixture'},
       'artifact':{'identity':'sample','kind':'fixture','evidence_scope':domain,'sha256':hashlib.sha256(b'fixture').hexdigest()},
       'detail':'fixture observation','evidence':['capture.txt'],'recovery':request['inputs'].get('recovery','NOT_REQUIRED')}
Path(sys.argv[2]).write_text(json.dumps(trace))
"""


class GateQualification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.project = self.base/"project"
        self.project.mkdir()
        (self.project/"adapter.py").write_text(ADAPTER)
        self.pair = {"target_id":"fixture-linux","case_id":"smoke","domain":"fixture","required":True,
                     "retry_safe":True,"artifact_kind":"fixture","match_environment":{"os":"FixtureOS"}}

    def run_fixture(self, inputs=None, pairs=None, retries=0, store=None):
        config = {"id":"qualification","adapter":"adapter.py","pairs":pairs if pairs is not None else [self.pair]}
        write(self.project/"project.json",config)
        options = {"qualification":inputs or {}}
        root = self.base/"run"
        plan, adapters = make_plan([self.project],options,"qualification","attach",retries)
        root.mkdir()
        execute(root,plan,adapters,options,store,8)
        return root

    def test_happy_fixture_and_report(self):
        root = self.run_fixture()
        verdict = evaluate(root)
        self.assertEqual(verdict["gate"],"PASS")
        self.assertFalse(verdict["release_authorized"])
        publish(root,verdict)
        self.assertIn("fixture-linux",(root/"index.html").read_text())
        self.assertEqual(len(list((root/"allure-results").glob("*-result.json"))),1)

    def test_failure_and_recovered_retry(self):
        root = self.run_fixture({"sequence":["FAIL","PASS"]},retries=1)
        verdict = evaluate(root)
        self.assertEqual(verdict["gate"],"BLOCKED")
        self.assertEqual(verdict["rows"][0]["status"],"FLAKY")
        self.assertEqual([a["status"] for a in verdict["rows"][0]["attempts"]],["FAIL","PASS"])

    def test_missing_target_survives(self):
        second = dict(self.pair,target_id="unavailable",resource_id="unavailable")
        root = self.run_fixture(pairs=[self.pair,second])
        self.assertEqual(evaluate(root)["counts"],{"PASS":1,"NOT_RUN":1})
        (root/"children/job-0001.json").unlink()
        self.assertEqual(evaluate(root)["gate"],"BLOCKED")

    def test_artifact_substitution(self):
        root = self.run_fixture({"expected_artifacts":{"fixture-linux/smoke":"0"*64}})
        self.assertEqual(evaluate(root)["counts"],{"INFRA_ERROR":1})

    def test_foreign_target_binding(self):
        root = self.run_fixture()
        path = root/"receipts/job-0001-a1.json"
        receipt, _ = unseal(path)
        receipt["target_id"] = "some-other-target"
        digest = seal(path,receipt)
        child, _ = unseal(root/"children/job-0001.json")
        child["attempts"][0]["sha256"] = digest
        seal(root/"children/job-0001.json",child)
        self.assertEqual(evaluate(root)["counts"],{"UNKNOWN":1})

    def test_evidence_tamper_and_extra_receipt(self):
        root = self.run_fixture()
        (root/"evidence/job-0001-a1/capture.txt").write_text("other bytes")
        (root/"receipts/unexpected.json").write_text("{}")
        verdict = evaluate(root)
        self.assertEqual(verdict["gate"],"BLOCKED")
        self.assertTrue(any("Unexpected" in x for x in verdict["issues"]))

    def test_domain_cannot_qualify_physical(self):
        root = self.run_fixture(pairs=[dict(self.pair,domain="physical_lab")])
        self.assertNotEqual(evaluate(root)["gate"],"PASS")

    def test_exclusive_and_unknown(self):
        store = self.base/"state"/"resources.sqlite"
        resources.register(store,"device1")
        self.assertTrue(resources.acquire(store,"device1","one"))
        self.assertFalse(resources.acquire(store,"device1","second"))
        resources.finish(store,"device1","one",False)
        self.assertFalse(resources.acquire(store,"device1","third"))
        self.assertEqual(resources.status(store)[0]["state"],"QUARANTINED")

    def test_crash_is_infrastructure_failure(self):
        (self.project/"adapter.py").write_text("raise SystemExit(17)")
        verdict = evaluate(self.run_fixture())
        self.assertEqual(verdict["counts"],{"INFRA_ERROR":1})

    def test_distributed_collection_and_conflict(self):
        import socket
        cfg = {"id":"qualification","adapter":"adapter.py","pairs":[dict(self.pair, worker="fixture-host")]}
        write(self.project/"project.json",cfg)
        hosts = {"fixture-host":socket.gethostname()}
        plan, _ = make_plan([self.project],{},"portfolio","provision",0,hosts)
        root = self.base/"parent"
        root.mkdir()
        seal(root/"plan.json",plan)
        worker(root/"plan.json",self.base/"workers","fixture-host",[self.project],{},None,8)
        src = self.base/"workers/portfolio"
        collect(root,src,"fixture-host")
        collect(root,src,"fixture-host")
        self.assertEqual(evaluate(root)["gate"],"PASS")
        (root/"evidence/job-0001-a1/capture.txt").write_text("foreign")
        with self.assertRaises(Invalid):
            collect(root,src,"fixture-host")
        with self.assertRaises(Invalid):
            collect(root,src,"other")
        altered = dict(plan,run_id="unrelated")
        seal(src/"plan.json",altered)
        with self.assertRaises(Invalid):
            collect(root,src,"fixture-host")

    def test_lingering_child_blocks_resource_reuse(self):
        # The helper opens its own process group inside the runner-created session.
        (self.project/"adapter.py").write_text(
            "import os,subprocess,sys\n"
            "subprocess.Popen([sys.executable,'-c','import time; time.sleep(45)'],preexec_fn=os.setpgrp)\n"+ADAPTER)
        store = self.base/"resources.sqlite"
        resources.register(store,"fixture-device")
        root = self.run_fixture({"recovery":"VERIFIED"}, pairs=[dict(self.pair,resource_id="fixture-device")],store=store)
        verdict = evaluate(root)
        self.assertEqual(verdict["counts"],{"UNKNOWN":1})
        self.assertIn("left processes",verdict["rows"][0]["attempts"][0]["detail"])
        self.assertFalse(resources.acquire(store,"fixture-device","unrelated"))

    def test_empty_plan_is_invalid(self):
        with self.assertRaises(Invalid):
            self.run_fixture(pairs=[])


if __name__ == "__main__":
    unittest.main()
