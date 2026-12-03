"""One held operation alongside an independent authorized project fixture, via the QA facade."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from agent_os.qa_module import main

ADAPTER = """import hashlib,json,platform,sys
from pathlib import Path
job=json.loads(Path(sys.argv[1]).read_text())
case=job["case_id"]
Path(job["inputs"]["witness"],case).write_text(case)
evidence=Path(job["evidence_dir"])/"sample.txt"
evidence.write_text(case)
domain=job["pair"]["domain"]
result={"status":"PASS","domain":domain,"detail":"Observed the local temporary fixture", "environment":{"os":platform.system(),"arch":platform.machine()},"artifact":{"identity":case,"kind":"fixture","sha256":hashlib.sha256(case.encode()).hexdigest(),"evidence_scope":domain},"evidence":[evidence.name],"recovery":"NOT_REQUIRED"}
Path(sys.argv[2]).write_text(json.dumps(result))"""

class MixedScope(unittest.TestCase):
    def test_one_safe_case_actually_executes_in_requested_whole_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); project=base/'project';project.mkdir(); witness=base/'witness';witness.mkdir()
            (project/'adapter.py').write_text(ADAPTER)
            pairs=[{'target_id':'live','case_id':'held','domain':'fixture','required':True},
                   {'target_id':'offline','case_id':'independent','domain':'fixture','required':True}]
            (project/'project.json').write_text(json.dumps({'id':'product','adapter':'adapter.py','pairs':pairs}))
            inputs=base/'inputs.json';inputs.write_text(json.dumps({'product':{'witness':str(witness)}}))
            ctx=base/'context.json'
            ctx.write_text(json.dumps({'scenarios':{
                'product/live/held':{'current':{'mechanism':'native-controller','scope':'device/held'},
                  'boundaries':[{'kind':'unknown_effect','scope':'device/held','reference':'original-stop-A'}]},
                'product/offline/independent':{'current':{'mechanism':'file-model','scope':'fixture/offline'}}
            }}))
            folder=base/'runs';run=folder/'combined';stream=io.StringIO()
            with contextlib.redirect_stdout(stream):
                rc=main(['--approach-context',str(ctx),'run','--project',str(project),'--inputs',str(inputs),
                         '--profile','full','--run-id','combined','--out',str(folder)])
            print('facade rc',rc,'witnesses',sorted(p.name for p in witness.iterdir()),'run recorded',run.exists())
            self.assertEqual(rc,2)
            self.assertFalse((witness/'held').exists())
            self.assertTrue((witness/'independent').exists(),stream.getvalue()[-1200:])
            self.assertTrue((run/'plan.json').is_file())
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):
                main(['--approach-context',str(ctx),'observe',str(run)])
            v=json.loads(stream.getvalue())
            rows={x['case_id']:x for x in v['rows']}
            self.assertEqual(v['gate'],'BLOCKED')
            self.assertEqual({c:r['status'] for c,r in rows.items()},{'held':'NOT_RUN','independent':'PASS'})
            self.assertIn('original-stop-A',json.dumps(v))
            self.assertFalse(v['release_authorized'])
if __name__=='__main__':unittest.main(verbosity=2)

