"""Exercise ordinary CLI entry points on an isolated project, overlay and QA adapter."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from agent_os import project

ROOT = Path(__file__).resolve().parents[1]


class ChatGPTEntryIntegration(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.base = Path(area.name)
        self.overlay = self.base / 'overlay'

    def cli(self, *argv, input_json=None):
        result = subprocess.run(
            [sys.executable, '-m', 'agent_os', '--user-home', str(self.overlay), *map(str, argv)],
            cwd=self.base, env={**os.environ, 'PYTHONPATH': str(ROOT / 'src')},
            input=json.dumps(input_json) if input_json is not None else None,
            text=True, capture_output=True, timeout=20, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_bare_sessions_discovers_codex_and_subcommands_use_selected_run(self):
        self.cli('init')
        legacy = self.base / 'legacy'
        legacy.mkdir()
        saved = self.overlay / 'config.json'
        config = json.loads(saved.read_bytes())
        config['codex']['session_roots'] = [str(legacy)]
        config['update_advisory']['enabled'] = False
        saved.write_text(json.dumps(config))
        session_id = '02222222-1111-4222-b333-444444444444'
        (legacy / 'synthetic.jsonl').write_text(json.dumps({'type': 'session_meta', 'payload': {'id': session_id}}) + '\n')
        before = self.cli('sessions')
        self.assertEqual([s['session_id'] for s in before['sessions']], [session_id])

        options = ('--root', self.base / 'coordinator', '--run', 'catalog')
        self.cli('sessions', 'init', *options, '--input', '-',
                 input_json={'event_id': 'opened', 'chief_id': 'lead', 'objective': 'Verify catalog labels'})
        self.cli('sessions', 'plan', *options, '--input', '-',
                 input_json={'event_id': 'allocated', 'expected_revision': 1,
                             'data': {'chat_pro': 1, 'work': 1, 'owner_instruction': {'work': True}}})
        state = self.cli('sessions', 'status', *options)
        self.assertEqual(state['development_level'], 1)
        self.assertEqual({p['mode']: p['role'] for p in state['parents'].values()},
                         {'chat_pro': 'supervisor', 'work': 'worker'})
        self.assertEqual(self.cli('sessions'), before)

    def test_qa_plan_defaults_unselected_project_to_one_and_retains_saved_three(self):
        adapter = self.base / 'qa-adapter'
        self.cli('qa', 'init', '--project-id', 'catalog', '--directory', adapter, '--platform', 'ios')
        manifest = adapter / 'project.json'
        original = manifest.read_bytes()
        self.assertNotIn('goal', json.loads(original))
        plan_args = ('qa', 'plan', '--project', adapter, '--preview')
        self.assertEqual(self.cli(*plan_args)['goal']['development'], {'level': 1, 'scope': 'qa-stand'})
        self.assertEqual(manifest.read_bytes(), original)

        saved = {'level': 3, 'scope': 'stage:import'}
        with_choice = {**json.loads(original), 'goal': {'development': saved}}
        manifest.write_text(json.dumps(with_choice))
        before = manifest.read_bytes()
        self.assertEqual(self.cli(*plan_args)['goal']['development'], saved)
        self.assertEqual(manifest.read_bytes(), before)

    def test_new_method_during_diagnostics_preserves_scoped_return_choice(self):
        method = ('workflow', 'guidance', '--method', 'chatgpt-orchestration')
        guidance = self.cli(*method)
        self.assertEqual(guidance['development'], {'level': 1, 'scope': 'task'})
        canonical = (ROOT / 'docs/PROCESS.md').read_text()
        for name in ('solution-integrity', 'chatgpt-orchestration'):
            body = canonical.split(f'<!-- agentos:{name}:start -->')[1].split(f'<!-- agentos:{name}:end -->')[0].strip()
            self.assertIn(body, guidance['content'])
        self.assertFalse(guidance['authority_granted'])
        self.assertEqual(guidance['writes'], [])

        root = self.base / 'project'
        root.mkdir()
        project.initialize(root, 'catalog', ['general'], [],
                           {k: 'Isolated catalog fixture with local source and checks.' for k in project.CONTEXT_KEYS})
        saved = {'level': 3, 'scope': 'stage:catalog'}
        answers = {**json.loads((ROOT / 'examples/task-answers.json').read_bytes()), 'development': saved}
        entered = project.enter(root, answers, session_id='worker', turn_id='turn', user_home=self.overlay)
        task = entered['task_id']
        binding = ('--root', root, '--task', task)
        def status():
            return self.cli('project', 'diagnose', 'status', *binding)

        def change(action, *args):
            before = status()
            return self.cli('project', 'diagnose', action, *binding, '--run', 'inspect', '--session', 'worker',
                            '--turn', 'turn', '--expected-task-sha256', before['task_sha256'],
                            '--expected-revision', before['task_revision'], *args)

        started = change('start', '--scope', 'catalog', '--reason', 'Check the stored development choice')
        self.assertEqual(started['diagnostic']['effective_level'], 0)
        self.assertEqual(started['diagnostic']['return_development'], saved)
        before = status()
        active_lookup = self.cli(*method, '--development-level', 3, '--development-scope', saved['scope'])
        self.assertEqual(active_lookup['development'], saved)
        self.assertEqual(status(), before)
        result = self.base / 'result.json'
        result.write_text(json.dumps({'summary': 'Compared the scoped task record with the plan.', 'remaining': [],
                                      'next_action': 'Continue the local catalog task.',
                                      'references': [str(project.project_file(root).relative_to(root))]}))
        finished = change('finish', '--result', result)
        self.assertEqual(finished['run']['resumed_development'], saved)
        self.assertEqual(finished['diagnostic']['effective_level'], 3)
        self.assertEqual(project.load_task(root, task)['answers']['development'], saved)
