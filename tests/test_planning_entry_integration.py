"""Exercise normal entry and continued work with an isolated owner and actual CLI."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PlanningJourney(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.home = self.cwd / 'owner'
        self.env = {**os.environ, 'PYTHONPATH': str(ROOT / 'src'), 'PYTHONDONTWRITEBYTECODE': '1'}
        self.goal = {'original': 'A reader sees the edited title on the same page.',
                     'acceptance': ['The second reader sees the updated title after reopening.'],
                     'scope': 'Isolated local sample', 'source_ref': 'selected fixture',
                     'known_answers': {}, 'authority_ref': 'read this fixture'}

    def cli(self, *args, data=None, ok=True):
        proc = subprocess.run([sys.executable, '-B', '-m', 'agent_os', '--home', str(self.home), *map(str, args)],
                              cwd=self.cwd, env=self.env, text=True, capture_output=True, check=False,
                              input=json.dumps(data) if data is not None else None, timeout=20)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr + proc.stdout[:300])
        return json.loads(proc.stdout)

    def context(self, purpose, goal=None, **other):
        req = {'schema': 'agentos.context-request/v1', 'session_id': 'local', 'turn_id': 'one',
               'purpose': purpose, 'profile_keys': [], 'index_keys': [], 'goal': goal, **other}
        return self.cli('context', 'build', '--request', '-', data=req)

    def test_direct_question_requires_one_check_and_no_registration(self):
        for kind in ('question', 'search', 'audit', 'discovery'):
            route = self.cli('workflow', 'route', '--kind', kind)
            ctx = self.context(kind)
            self.assertEqual(route['planning'], ctx['planning'])
            self.assertEqual((route['mode'], ctx['status']), ('FAST_PATH', 'FAST_PATH'))
            self.assertEqual(ctx['planning']['status'], 'REQUIRED')
            self.assertNotIn('outcome', ctx['planning'])
        plan = self.context('question', self.goal)['planning']
        self.assertEqual(plan['status'], 'ACTION_REQUIRED')
        self.assertEqual(plan['criteria'], self.goal['acceptance'])
        actual = self.context('question', {**self.goal, 'next_action': 'Read the title in the second view.'})['planning']
        self.assertEqual(actual['status'], 'PROPOSED')
        self.assertEqual(actual['outcome'], self.goal['original'])
        self.assertTrue(actual['next_action'].startswith('Read the title'))
        self.assertFalse(actual['authority_granted'])
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_ordinary_engineering_route_delivers_exact_method_and_bound_goal_on_resume(self):
        raw = (ROOT / 'docs/PROCESS.md').read_text()
        expected = raw.split('<!-- agentos:project-planning:start -->')[1].split('<!-- agentos:project-planning:end -->')[0].strip()
        route = self.cli('workflow', 'route', '--kind', 'project-change')
        direct = self.cli('workflow', 'guidance', '--method', 'project-planning')
        for planning in (route['foundation_guidance']['planning'], direct['planning']):
            self.assertEqual(planning['content'], expected)
            self.assertEqual(planning['content_sha256'], hashlib.sha256(expected.encode()).hexdigest())
        for dev, depth in ((1, 5), (5, 1)):
            goal = {**self.goal, 'next_action': 'Read the original fixture.',
                    'development': {'level': dev, 'scope': 'one module'},
                    'microscope': {'question': 'Which reader emits the title?', 'depth': depth}}
            for purpose in ('project-change', 'continuation'):
                ctx = self.context(purpose, goal)
                self.assertEqual(ctx['goal'], goal)
                self.assertEqual(ctx['planning']['next_action'], '/goal/next_action')
                guide = ctx['foundation_guidance']
                self.assertEqual(guide['planning']['content'], expected)
                self.assertEqual(guide['microscope']['investigation'], goal['microscope'])
                self.assertFalse(guide['microscope']['collection_started'])
                self.assertEqual(guide['development']['level'], dev)
                self.assertFalse(ctx['authority_granted'])
        self.assertEqual(route['foundation_guidance']['work']['planning']['content'], expected)
        self.assertFalse(self.home.exists())

    def test_capsule_limits_include_its_own_receipt(self):
        from agent_os import context_gate
        from agent_os.safeio import GateError
        from unittest.mock import patch

        request = {'schema': 'agentos.context-request/v1', 'session_id': 's', 'turn_id': 't',
                   'purpose': 'project-report', 'goal': self.goal}
        capsule = context_gate.build(self.home, request)
        size = len(json.dumps(capsule, ensure_ascii=False).encode())
        with patch.object(context_gate, 'LIMIT', size):
            self.assertEqual(context_gate.build(self.home, request), capsule)
        with patch.object(context_gate, 'LIMIT', size - 1), self.assertRaisesRegex(GateError, 'context_size_limit'):
            context_gate.build(self.home, request)

    def test_registered_choice_survives_resume_and_one_pass_diagnostics(self):
        pr = self.cwd / 'project'
        pr.mkdir()
        base = ['--root', pr]
        self.cli('project', 'init', *base, '--name', 'Synthetic', '--type', 'general', '--context', '-',
                 data=dict.fromkeys(('purpose', 'current_state', 'boundaries', 'constraints'), 'Isolated fixture only.'))
        answers = json.loads((ROOT / 'examples/task-answers.json').read_bytes())
        # These answers belong to the registered task. Its public intake receipt
        # binds retained fields without exposing their contents or growing with them.
        private_marker = 'synthetic-private-fixture-only'
        answers['operation'] = 'Read the local token=' + private_marker
        answers['outcome'] += private_marker
        answers['acceptance'] = [
            {'id': 'check-' + str(i), 'criterion': private_marker + 'x' * 4000, 'checks': ['unit']}
            for i in range(24)
        ]
        answers.update(development={'level': 1, 'scope': 'one function'},
                       microscope={'question': 'Which boundary returns the result?', 'depth': 5})
        entered = self.cli('project', 'enter', *base, '--session', 's', '--turn', 't', '--answers', '-', data=answers)
        self.assertEqual(entered['planning']['next_action'], '/answers/operation')
        self.assertNotIn(private_marker, json.dumps(entered))
        self.assertLess(len(json.dumps(entered)), 8 * 1024)
        self.assertEqual(entered['status'], 'INTAKE')
        task_id = entered['task_id']
        ctx = self.context('continuation', self.goal, development_source={'root':str(pr),'task_id':task_id,'revision':1})
        self.assertEqual(ctx['goal']['microscope'], answers['microscope'])
        resume = self.cli('project', 'enter', *base, '--session', 's', '--turn', 't', '--resume-task', task_id,
                          '--reuse-answers','--answers','-',data={'authority':'Resume this local example.'})
        self.assertEqual(resume['task_id'], task_id)
        self.assertEqual(resume['microscope'], answers['microscope'])
        self.assertEqual(resume['planning']['revision'], entered['planning']['revision'] + 1)
        for name in ('task_id', 'outcome', 'next_action', 'criteria'):
            self.assertEqual(resume['planning'][name], entered['planning'][name])
        diagnosis = self.cli('workflow', 'guidance', '--method', 'project-diagnostics',
                             '--development-level', '1','--development-scope','one function',
                             '--microscope-question',answers['microscope']['question'],'--microscope-depth','5')
        self.assertEqual(diagnosis['execution']['level'], 0)
        self.assertEqual(diagnosis['execution']['return_development'], answers['development'])
        self.assertEqual(diagnosis['microscope']['investigation'], answers['microscope'])
        conflict = self.cli('project', 'enter', *base, '--session', 's', '--turn', 't',
                            '--resume-task', task_id, '--reuse-answers', '--clear-microscope', '--answers', '-',
                            data={'authority': 'Current sample permission.', 'microscope': answers['microscope']}, ok=False)
        self.assertIn('microscope_selection_conflicts_with_clear', json.dumps(conflict))
        finished = self.cli('project', 'enter', *base, '--session', 's', '--turn', 't', '--resume-task', task_id,
                            '--reuse-answers', '--clear-microscope', '--answers', '-', data={'authority': 'Current local read.'})
        self.assertEqual(finished['development'], answers['development'])
        self.assertNotIn('microscope', finished)
        source = {'root': str(pr), 'task_id': task_id, 'revision': finished['planning']['revision']}
        clean = self.context('continuation', self.goal, development_source=source)
        self.assertNotIn('microscope', clean['goal'])
        self.assertIsNone(clean['foundation_guidance']['microscope']['investigation'])
        stale = {**self.goal, 'microscope': answers['microscope']}
        req = {'schema':'agentos.context-request/v1', 'session_id':'s', 'turn_id':'t',
               'purpose':'continuation', 'goal':stale, 'development_source':source}
        refused = self.cli('context', 'build', '--request', '-', data=req, ok=False)
        self.assertIn('context_microscope_selection_mismatch', json.dumps(refused))
        changed = {k: v for k, v in answers.items() if k != 'microscope'}
        changed['objective'] = 'Investigate a different question in the same file.'
        entered = self.cli('project', 'enter', *base, '--session', 's', '--turn', 't',
                           '--resume-task', task_id, '--answers', '-', data=changed)
        self.assertNotIn('microscope', entered)
