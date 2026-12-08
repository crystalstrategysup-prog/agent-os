"""Controlled CTQ acceptance through the public CLI; provider observations are synthetic."""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from itertools import chain
from pathlib import Path
from unittest.mock import patch

import test_session_chief_pipeline_acceptance as worker_fixture
import test_session_chief_profile as chief_fixture

import agent_os
from agent_os.cli import main
from agent_os.session_orchestration.store import RunStore


class SessionCLI:
    def __init__(self, root, run='ctq-fixture'):
        self.root = Path(root)
        self.run = run

    def call(self, cmd, *args, payload=None, reject=False, cold=False, raw=False):
        arguments = ['sessions', cmd, '--root', str(self.root), '--run', self.run, *args]
        stdin = '' if payload is None else json.dumps(payload)
        if payload is not None:
            arguments.extend(['--input', '-'])
        if cold:
            env = {**os.environ, 'PYTHONPATH': str(Path(agent_os.__file__).resolve().parents[1])}
            output = subprocess.run([sys.executable, '-m', 'agent_os', *arguments],
                                    cwd=self.root, input=stdin, env=env, text=True,
                                    capture_output=True, timeout=30, check=False)
            code, out, err = output.returncode, output.stdout, output.stderr
        else:
            stdout, stderr = io.StringIO(), io.StringIO()
            with (patch.object(sys, 'stdin', io.StringIO(stdin)), contextlib.redirect_stdout(stdout),
                  contextlib.redirect_stderr(stderr)):
                code = main(arguments)
            out, err = stdout.getvalue(), stderr.getvalue()
        if reject:
            assert code == 2, (cmd, code, out, err)
            return json.loads(err)['error']
        assert code == 0, (cmd, code, err)
        return out if raw else json.loads(out)

    def command(self, kind, event_id, data):
        return {'event_id': event_id, 'expected_revision': self.call('status')['revision'],
                'kind': kind, 'data': data}

    def event(self, kind, command_id, *, reject=False, **data):
        return self.call('apply', payload=self.command(kind, command_id, data), reject=reject)

    def claim(self, queue, task, *, item=None, reject=False):
        data = {'queue_id': queue, 'task_id': task}
        if item:
            data['item_id'] = item
        command = self.command('ctq_claim', 'claim-' + task, data)
        command.pop('kind')
        return self.call('ctq-claim', payload=command, reject=reject)


def configured_v4(root):
    # Reuse real adoption, native result, per-message ACK/GO and source-readback
    # fixtures from the preceding release. New CTQ assertions use the public CLI.
    class WallClock:
        @property
        def now(self):
            return datetime.now(UTC)

    class Chief(WallClock, chief_fixture.MainChief):
        pass

    class Worker(WallClock, worker_fixture.ChiefPipelineAcceptance):
        pass

    chief = Chief()
    chief.root = Path(root)
    chief.store = RunStore(chief.root, 'ctq-fixture')
    chief.url = 'https://chatgpt.com/c/main-chief-fixture'
    chief.store.create({'event_id': 'init', 'chief_id': 'main', 'objective': 'Verify the catalog fixtures',
                        'chief_instructions': 'Use only the synthetic catalog inputs and provide evidence.'})
    chief.start()
    worker = Worker()
    worker.root, worker.store = chief.root, chief.store
    worker.source = {'base': 'b3' * 20, 'worktree': 'fixture',
                     'canary': {'path': 'input', 'sha256': hashlib.sha256(b'12\n').hexdigest()}}
    worker.requirements = {'source': ['base', 'worktree', 'canary'], 'capabilities': ['linux']}
    return chief, worker


def publish_result(cli, worker, task, *, eligible=True, operations=()):
    content = b'Verified catalog result\n'
    worker.delegated_output(task, content, 'medium')
    packet = cli.call('packet', '--task', task)
    path = Path(packet['write_scope'][0])
    assert (cli.root / path).read_bytes() == content
    digest = hashlib.sha256(content).hexdigest()
    report = {'parent_url': worker.observation(packet['identity']['parent_id'])['url'],
              'source_version': packet['base'], 'result_version': digest,
              'artifacts': [{'ref': str(path), 'sha256': digest}], 'criteria_done': packet['criteria'],
              'criteria_open': [], 'next_eligible': eligible, 'operations': list(operations)}
    return cli.call('submit-result', payload={'event_id': 'published-' + task,
                    'data': {**worker.result_data(task), 'report': report}})


class CTQDefaultProtocol(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.h, self.worker = configured_v4(area.name)
        self.cli = SessionCLI(area.name)
        p = self.worker
        self.cli.event('roadmap', 'catalog-plan', items=[p.spec('a', 'data/source'),
                       p.spec('c', 'data/consumer', ['a']), p.spec('overlap', 'data/source/derived'),
                       p.spec('b', 'data/independent')])
        p.hire('chat-editor')
        self.cli.event('ctq_configure', 'add-queue', queue_id='catalog', parent_id='chat-editor')
        self.cli.event('ctq_enqueue', 'put-a', queue_id='catalog', items=['a'])

    def test_unread_result_releases_only_independent_work(self):
        cli, p = self.cli, self.worker
        a = cli.claim('catalog', 'attempt-a')
        self.assertFalse(a['external_attempt_once'])
        self.assertEqual(cli.call('status')['tasks']['attempt-a']['phase'], 'planned')
        p.start('attempt-a', 'chat-editor')
        cli.event('ctq_enqueue', 'more-while-writing', queue_id='catalog', items=['c', 'overlap', 'b'])
        self.assertEqual(cli.call('status')['tasks']['attempt-a']['phase'], 'running')
        cli.claim('catalog', 'early', reject=True)
        publish_result(cli, p, 'attempt-a')
        inbox = cli.call('inbox')
        self.assertEqual([r['result_event_id'] for r in inbox['unread']], ['published-attempt-a'])
        cli.claim('catalog', 'depends', item='c', reject=True)
        cli.claim('catalog', 'conflicts', item='overlap', reject=True)
        cli.claim('catalog', 'attempt-b')
        packet = cli.call('packet', '--task', 'attempt-b')
        self.assertEqual(packet['roadmap_item'], 'b')
        cli.event('go', 'no-go-before-ack', reject=True, task_id='attempt-b', observation=p.observation('chat-editor'))
        p.start('attempt-b', 'chat-editor')
        state = cli.call('status', cold=True)
        self.assertEqual(state['tasks']['attempt-a']['phase'], 'result')
        self.assertEqual(state['tasks']['attempt-b']['phase'], 'running')
        self.assertNotIn('result_handling', state['tasks']['attempt-a'])
        self.assertEqual(cli.call('inbox', cold=True)['unread'], inbox['unread'])
        self.assertEqual({t['roadmap_item'] for t in state['tasks'].values()}, {'a', 'b'})
        report = cli.call('summary')
        self.assertEqual(report['stage'], 'continuous_task_queue')
        self.assertEqual((report['in_progress'], report['awaiting_review'], report['blocked']), (1, 1, 2))
        held = next(r for r in report['rows'] if r['item_id'] == 'overlap')
        self.assertEqual(held['status'], 'blocked')
        self.assertIn(held['blocker'], ('sessions_handle_parent_result_before_dispatch', 'write_scope_reserved'))
        cli.event('result_handled', 'review-a', task_id='attempt-a', result_sha256=inbox['unread'][0]['result_sha256'],
                  reviewer='evidence_acceptance', next_owner='main', next_action='Inspect the submitted exact artifact',
                  checks=['Verified the original released result and its digest'], blocked_items=[])
        checked = next(r for r in cli.call('summary')['rows'] if r['item_id'] == 'overlap')
        self.assertEqual((checked['status'], checked['blocker']), ('blocked', 'write_scope_reserved'))
        html = cli.call('summary', '--format', 'html', raw=True)
        self.assertIn('write_scope_reserved', html)
        self.assertNotIn('sessions_invalid_time', html)
        history = [r['event_id'] for r in cli.call('history')]
        required = ['claim-attempt-b', 'send-attempt-b', 'delivered-attempt-b', 'ack-attempt-b',
                    'go-attempt-b', 'read-go-attempt-b', 'started-attempt-b']
        self.assertEqual([event for event in history if event in required], required)

    def test_worker_with_unresolved_result_cannot_start_a_new_conflicting_attempt(self):
        cli, p = self.cli, self.worker
        cli.claim('catalog', 'attempt-a')
        p.start('attempt-a', 'chat-editor')
        cli.event('ctq_enqueue', 'more', queue_id='catalog', items=['overlap', 'b'])
        unknown = {'operation_id': 'original-write', 'status': 'unknown', 'owner': 'chat-editor',
                   'url': p.observation('chat-editor')['url']}
        publish_result(cli, p, 'attempt-a', eligible=False, operations=[unknown])
        cli.claim('catalog', 'no-new-writer', reject=True)
        self.assertEqual(cli.call('inbox')['unread'][0]['report']['operations'], [unknown])
        self.assertEqual(list(cli.call('status')['tasks']), ['attempt-a'])


class CTQPersonalQueues(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.cli = SessionCLI(area.name)
        cli = self.cli
        cli.call('init', payload={'event_id': 'start', 'chief_id': 'chief', 'protocol_version': 2,
                                  'objective': 'Validate the ordered release test catalog'})
        self.roles = ('frontend', 'backend', 'data', 'infra', 'integration', 'qa')
        self.expected = {role: [f'{role}-{i:02}' for i in range(10)] for role in self.roles}
        cli.event('plan', 'six-roles', chat_pro=0, work=6, owner_instruction={'work': True},
                  lanes=[{'parent_id': role, 'mode': 'work', 'role': 'worker'} for role in self.roles])
        cli.event('roadmap', 'initial-sixty', items=[self.item(key) for keys in self.expected.values() for key in keys])
        for role in self.roles:
            cli.event('configure', 'observe-' + role, mode='work', parent_id=role, surface_ref='tab-' + role,
                      url='https://chatgpt.com/c/fixture-' + role, observed={'model': 'GPT-6.2 Sol',
                      'speed': 'Standard', 'effort': 'Medium'}, capabilities={}, evidence='Observed test surface ' + role)
            cli.event('ctq_configure', 'queue-' + role, queue_id=role, parent_id=role, minimum=3, target=10, maximum=20)
            cli.event('ctq_enqueue', 'put-' + role, queue_id=role, items=self.expected[role])

    @staticmethod
    def item(key, dependencies=()):
        return {'item_id': key, 'objective': 'Verify ' + key, 'criteria': ['Output matches the reference'],
                'dependencies': list(dependencies), 'requirements': {}, 'write_scope': ['work/' + key]}

    def test_sixty_unique_tasks_redistribution_reserve_pause_and_durable_cursor(self):
        cli = self.cli
        initial = cli.call('ctq', cold=True)
        self.assertEqual(set(initial['queues']), set(self.roles))
        for role in self.roles:
            queue = initial['queues'][role]
            self.assertEqual([item['item_id'] for item in queue['items']], self.expected[role])
            self.assertEqual(queue['ready'], 10)
        # Move and reprioritize waiting tasks. Add a blocked item alongside a ready one.
        cli.event('ctq_move', 'move-backend', item_id='backend-09', queue_id='frontend')
        cli.event('ctq_priority', 'raise-backend', item_id='backend-09', priority=90)
        cli.event('roadmap', 'two-more', items=[self.item('followup', ['backend-09']), self.item('fresh')])
        cli.event('ctq_enqueue', 'put-more', queue_id='frontend', items=['followup', 'fresh'])
        expanded = cli.call('ctq')['queues']
        self.assertEqual((expanded['backend']['ready'], expanded['frontend']['ready']), (9, 12))
        self.assertIn('followup', expanded['frontend']['worker_cursor']['blocked_items'])
        selected = cli.claim('frontend', 'first-attempt')
        self.assertTrue(selected['committed'])
        self.assertEqual(cli.call('packet', '--task', 'first-attempt')['roadmap_item'], 'backend-09')
        cli.event('ctq_move', 'refuse-moving-started', item_id='backend-09', queue_id='data', reject=True)
        cli.event('ctq_pause', 'pause', reason='Controlled pause for journal recovery')
        cli.claim('data', 'during-pause', reject=True)
        paused = cli.call('ctq', cold=True)
        self.assertTrue(paused['paused'])
        self.assertEqual(cli.call('status')['tasks']['first-attempt']['phase'], 'planned')
        cli.event('ctq_resume', 'resume', reason='Control scope restored on the same journal')
        cli.claim('data', 'data-attempt')
        self.assertEqual(cli.call('packet', '--task', 'data-attempt')['roadmap_item'], 'data-00')
        history = cli.call('history')
        marker = next(event for event in history if event['event_id'] == 'pause')
        cli.event('ctq_cursor', 'cursor', revision=marker['revision'], event_id=marker['event_id'])
        cli.event('ctq_cursor', 'wrong-marker', revision=marker['revision'], event_id='resume', reject=True)
        frozen = cli.call('ctq', cold=True)
        self.assertEqual(frozen['courier_cursor'], {'revision': marker['revision'], 'event_id': 'pause'})
        self.assertEqual(cli.call('inbox')['cursor'], {'revision': 0, 'event_id': None})
        after_ids = [item['item_id'] for queue in frozen['queues'].values() for item in queue['items']]
        self.assertCountEqual(after_ids, [*chain.from_iterable(self.expected.values()), 'followup', 'fresh'])
        self.assertEqual(len(set(after_ids)), 62)
        self.assertEqual(set(cli.call('status')['tasks']), {'first-attempt', 'data-attempt'})
        self.assertNotIn('during-pause', (r['event_id'] for r in cli.call('history')))

    def test_competing_processes_get_one_claim_and_original_id_is_idempotent(self):
        cli = self.cli
        commands = [cli.command('ctq_claim', f'racer-{i}', {'queue_id': 'qa', 'task_id': f'runner-{i}'})
                    for i in range(2)]
        def competing_claim(command):
            try:
                return cli.call('apply', payload=command, cold=True)
            except AssertionError as error:
                self.assertTrue(any(code in str(error) for code in ('revision_conflict', 'GENERATION_CONFLICT')), str(error))
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(competing_claim, commands))
        wins = [i for i, result in enumerate(results) if result and result['committed']]
        self.assertEqual(len(wins), 1)
        winner = commands[wins[0]]
        replay = cli.call('apply', payload=winner, cold=True)
        self.assertFalse(replay['committed'])
        self.assertFalse(replay['external_attempt_once'])
        invalid = {**winner, 'data': {**winner['data'], 'queue_id': 'infra'}}
        self.assertIn('event_id_conflict', cli.call('apply', payload=invalid, reject=True))
        tasks = cli.call('status')['tasks']
        self.assertEqual(list(tasks), [winner['data']['task_id']])
        self.assertEqual(next(iter(tasks.values()))['roadmap_item'], 'qa-00')
        self.assertEqual(next(iter(tasks.values()))['phase'], 'planned')

    def test_offline_role_preserves_its_queue_and_both_cursors_on_handoffs(self):
        cli = self.cli
        initial = cli.call('ctq')
        original_tasks = [r['item_id'] for r in initial['queues']['frontend']['items']]
        cli.event('ctq_cursor', 'cursor-pin', event_id='initial-sixty', revision=3)
        cli.event('ctq_availability', 'offline', queue_id='frontend', parent_id='frontend', status='UNREACHABLE',
                  evidence='Controlled transport reported a disconnected test session')
        cli.claim('frontend', 'offline-claim', reject=True)
        self.assertEqual(cli.call('ctq')['queues']['frontend']['session_observation']['status'], 'UNREACHABLE')
        self.assertTrue(cli.call('ctq')['queues']['qa']['claim_available'])
        cli.event('ctq_availability', 'recovered', queue_id='frontend', parent_id='frontend', status='ACTIVE',
                  evidence='Read the same fixture session after its controlled reconnect')
        for subject, successor in [('frontend', 'next-frontend'), ('chief', 'next-chief')]:
            with self.subTest(subject=subject):
                subject_data = {'subject': subject, 'evidence': 'Controlled owner handoff observation'}
                checkpoint_id = 'cut-' + subject
                cli.event('checkpoint', checkpoint_id, **subject_data, remaining='Retain open catalog roles',
                          next_action='Read the saved queue')
                state = cli.call('status')
                timer = state['rotation'] if subject == 'chief' else state['parents'][subject]['rotation']
                archive_id = 'catalog/ctq-fixture/' + checkpoint_id
                cli.event('archive', 'archived-' + subject, checkpoint=checkpoint_id, sha256='ae' * 32,
                          archive_id=archive_id, archive_path='objects/' + archive_id + '--' + 'ae' * 32 + '.zip',
                          checkpoint_sha256=timer['checkpoint']['sha256'], readback='Controlled receiver archive receipt')
                cli.event('drain', 'drained-' + subject, **subject_data)
                cli.event('handoff_offer', 'offered-' + subject, **subject_data, successor_id=successor, writers_released=True)
                state = cli.call('status')
                offer = (state['rotation'] if subject == 'chief' else state['parents'][subject]['rotation'])['offer']
                arrival = {} if subject == 'chief' else {'url': 'https://chatgpt.com/c/fixture-next-frontend',
                            'surface_ref': 'tab-next-frontend', 'observed': {'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Standard'}}
                acknowledgment = {**subject_data, **offer, **arrival}
                cli.event('handoff_ack', 'received-' + subject, **acknowledgment)
        after = cli.call('ctq', cold=True)
        self.assertEqual(after['queues']['frontend']['parent_id'], 'next-frontend')
        self.assertEqual([r['item_id'] for r in after['queues']['frontend']['items']], original_tasks)
        self.assertEqual(after['courier_cursor'], {'revision': 3, 'event_id': 'initial-sixty'})
        self.assertEqual(after['result_cursor'], initial['result_cursor'])
        self.assertEqual(cli.call('status')['chief_id'], 'next-chief')
        denied = cli.command('ctq_pause', 'retired-chief', {'reason': 'Former owner cannot control project'})
        self.assertIn('owner', cli.call('apply', payload={**denied, 'chief_id': 'chief'}, reject=True))
        pending = cli.call('ctq', '--events', '--limit', '2')
        self.assertEqual([r['event_id'] for r in pending['events']], ['observe-frontend', 'queue-frontend'])
        cli.call('ctq', '--after-revision', '3', '--after-event', 'start', reject=True)

    def test_unknown_delivery_and_rework_keep_the_original_task_and_attempts(self):
        cli = self.cli
        cli.claim('qa', 'original-attempt')
        snapshot = {'mode': 'work', 'surface_ref': 'tab-qa', 'url': 'https://chatgpt.com/c/fixture-qa',
                    'observed': {'model': 'GPT-6.2 Sol', 'speed': 'Standard', 'effort': 'Medium'},
                    'capabilities': {}, 'evidence': 'Read the controlled QA surface', 'checked_at': datetime.now(UTC).isoformat()}
        send = cli.event('dispatch', 'uncertain-original', task_id='original-attempt', observation=snapshot)
        packet = send['packet']
        cli.event('readback', 'network-lost', task_id='original-attempt', attempt_id='uncertain-original',
                  outcome='unknown', evidence='Connection ended before a receipt')
        self.assertEqual(cli.call('status', cold=True)['tasks']['original-attempt']['phase'], 'dispatch_unknown')
        cli.event('dispatch', 'do-not-repeat', task_id='original-attempt', observation=snapshot, reject=True)
        cli.claim('qa', 'no-duplicate', reject=True)
        receipt = {'task_id': 'original-attempt', 'attempt_id': 'uncertain-original', 'outcome': 'delivered',
                   'url': snapshot['url'], 'surface_ref': 'tab-qa', 'packet_sha256': packet['packet_sha256'],
                   'user_ref': 'original-user', 'assistant_ref': 'original-worker', 'evidence': 'Read original matching user turn and reply'}
        cli.event('readback', 'wrong-operation', **{**receipt, 'attempt_id': 'unrelated'}, reject=True)
        cli.event('readback', 'found-original', **receipt)
        cli.event('return', 'needs-correction', identity=packet['identity'], writers_released=True,
                  summary='Correct the fixture row before proceeding', reason='Fixture input changed',
                  evidence='Checked the recorded fixture version')
        self.assertEqual(cli.call('ctq')['queues']['qa']['items'][0]['status'], 'REWORK')
        cli.claim('qa', 'corrected-attempt')
        second = cli.call('packet', '--task', 'corrected-attempt')
        self.assertEqual(second['roadmap_item'], packet['roadmap_item'])
        self.assertNotEqual(second['identity'], packet['identity'])
        state = cli.call('status', cold=True)
        self.assertEqual(state['tasks']['original-attempt']['receipts']['return']['reason'], 'Fixture input changed')
        self.assertEqual(state['tasks']['original-attempt']['attempt_id'], 'uncertain-original')
        self.assertEqual([e['event_id'] for e in cli.call('history') if e['kind'] == 'dispatch'], ['uncertain-original'])


class CTQPriorRelease(unittest.TestCase):
    def test_summary_stage_follows_recorded_queue_configuration(self):
        historical = Path(__file__).parent / 'fixtures' / 'ctq' / 'previous-rc2083.json'
        with tempfile.TemporaryDirectory() as area:
            path = Path(area) / historical.name
            shutil.copyfile(historical, path)
            cli = SessionCLI(area, 'previous-rc2083')

            def check_stage(value, label):
                before = path.read_bytes()
                self.assertEqual(cli.call('summary')['stage'], value)
                for fmt in ('text', 'html'):
                    self.assertIn('Stage · ' + label, cli.call('summary', '--format', fmt, raw=True))
                self.assertEqual(path.read_bytes(), before)

            check_stage('session_orchestration', 'Session orchestration')
            cli.event('ctq_configure', 'configure', queue_id='catalog-queue', parent_id='catalog')
            check_stage('continuous_task_queue', 'CTQ')

    def test_previous_release_journal_and_assignment_packet_survive_read_and_extension(self):
        # Generated by protocol v2 of upstream rc2083 a2dde0b7a60f, including its actual nonce.
        historical = Path(__file__).parent / 'fixtures' / 'ctq' / 'previous-rc2083.json'
        old_bytes = historical.read_bytes()
        self.assertEqual(hashlib.sha256(old_bytes).hexdigest(),
                         '919ea4cde42c1cc3080d59ff4a9710b459dae50a7da5abac8e569cadf75e3970')
        with tempfile.TemporaryDirectory() as area:
            cli = SessionCLI(area, 'previous-rc2083')
            path = Path(area) / historical.name
            shutil.copyfile(historical, path)
            before = cli.call('history', cold=True)
            self.assertEqual([e['event_id'] for e in before], ['old-init', 'old-lane', 'old-plan', 'old-assign'])
            old_packet = cli.call('packet', '--task', 'original-attempt')
            self.assertEqual(old_packet['packet_sha256'], 'f4d63d67616b2b8ceaeb94147b1ce2214ddaa72c1a3305e159a2077957152b4f')
            self.assertEqual(path.read_bytes(), old_bytes)
            cli.event('ctq_configure', 'adopt-queue', queue_id='preserved', parent_id='catalog')
            after = cli.call('history', cold=True)
            self.assertEqual(after[:-1], before)
            self.assertEqual(cli.call('packet', '--task', 'original-attempt', cold=True), old_packet)
            self.assertEqual(cli.call('status')['tasks']['original-attempt']['phase'], 'planned')
