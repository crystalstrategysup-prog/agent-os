"""A quarantined resource stays held while the same product accepts an isolated second resource."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from agent_os.qa_module import main
from agent_os.resources.qa.stand import resources

ADAPTER="""import hashlib,json,platform,sys
from pathlib import Path
r=json.loads(Path(sys.argv[1]).read_text())
rid=r['pair']['resource_id']
with Path(r['inputs']['witness']).open('a') as log: log.write(r['run_id']+' '+rid+'\\n')
response=dict(domain=r['pair']['domain'],status='UNKNOWN',detail='Original synthetic recovery outcome unknown',
              environment={},artifact={},recovery='UNKNOWN',evidence=[])
if rid=='other':
    proof=Path(r['evidence_dir'])
    for n in ['baseline','restored']:(proof/n).write_text('temporarily owned test directory clean')
    response.update(status='PASS',detail='Independent fixture returned to its baseline',
         environment={'os':platform.system(),'arch':platform.machine()},
         artifact={'identity':'other','kind':'fixture','evidence_scope':response['domain'],'sha256':hashlib.sha256(b'other').hexdigest()},
         evidence=['baseline','restored'],recovery='VERIFIED',recovery_evidence={'baseline':'baseline','restored':'restored'})
Path(sys.argv[2]).write_text(json.dumps(response))"""

class IndependentResources(unittest.TestCase):
    def test_same_criterion_other_resource_does_not_consume_or_erase_original_unknown(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);proj=base/'project';proj.mkdir();w=base/'witness'
            (proj/'adapter.py').write_text(ADAPTER)
            inputs=base/'inputs.json';inputs.write_text(json.dumps({'demo':{'witness':str(w)}}))
            store=base/'resources.sqlite'
            for name in ['first','other']:resources.register(store,name)
            runs=base/'runs'
            def new_run(ident,rid):
                spec={'id':'demo','adapter':'adapter.py','pairs':[{'target_id':'host','case_id':'open',
                      'resource_id':rid,'domain':'fixture','required':True}]}
                (proj/'project.json').write_text(json.dumps(spec))
                out=io.StringIO()
                with contextlib.redirect_stdout(out):
                    code=main(['run','--run-id',ident,'--project',str(proj),'--inputs',str(inputs),
                               '--out',str(runs),'--resource-store',str(store)])
                return code,out.getvalue()
            orig,details=new_run('original','first')
            self.assertEqual(orig,2,details)
            first_row=resources.status(store)[0];self.assertEqual(first_row['holder'],'original/job-0001-a1')
            duplicate,details=new_run('other-run-id','first')
            self.assertEqual(duplicate,2,details)
            independent,details=new_run('separate','other')
            print('actual effects recorded',w.read_text().splitlines(),'second-resource exit',independent)
            self.assertEqual(independent,0,details)
            self.assertEqual(w.read_text().splitlines(),['original first','separate other'])
            holds={r['id']:(r['state'],r['holder']) for r in resources.status(store)}
            self.assertEqual(holds,{'first':('QUARANTINED','original/job-0001-a1'),'other':('AVAILABLE',None)})
            old=json.loads((runs/'original/result.json').read_text())
            self.assertEqual(old['rows'][0]['status'],'UNKNOWN')
            new=json.loads((runs/'separate/result.json').read_text())
            self.assertEqual(new['rows'][0]['status'],'PASS')
            self.assertFalse(new['release_authorized'])
            self.assertEqual(new['approach_review']['decisions'][0]['open_recoveries'][0]['reference'],
                             'original/job-0001-a1')
            import socket

            from agent_os.qa_module import _held_jobs
            j={'job_id':'sample','project_id':'demo','target_id':'host','case_id':'open',
               'resource_id':'first','worker':'bound'}
            same,_=_held_jobs([j],{},[old],{'bound':socket.gethostname()})
            different,independent_scopes=_held_jobs([j],{},[old],{'bound':'other-synthetic-host'})
            self.assertEqual(len(same),1)
            self.assertEqual(different,[])
            self.assertEqual(independent_scopes,['demo/host/open'])

if __name__=='__main__':unittest.main(verbosity=2)

