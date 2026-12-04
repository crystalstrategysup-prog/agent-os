"""Exercise the coordinator across restart, competing CAS and uncertain native actions."""

import json
import multiprocessing
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_os.handoff_store import encoded
from agent_os.safeio import digest
from agent_os.session_orchestration.store import RunStore


def contender(directory, suffix, start, output):
    store = RunStore(Path(directory), 'parallel')
    start.wait(5)
    try:
        store.apply({'event_id': suffix, 'expected_revision': 1, 'kind': 'parent',
                     'data': {'parent_id': suffix, 'mode': 'work', 'role': 'worker','owner_instruction': {'work': True}}})
        output.put('won')
    except ValueError:
        output.put('conflict')


class Coordination(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.start = datetime(2030, 2, 3, tzinfo=UTC)
        self.now = self.start
        self.store = RunStore(self.root, 'integrate', clock=lambda: self.now)
        # Preserve the original, unversioned journal on which these recovery cases operate.
        self.initial = {'chief_id': 'chief', 'objective': 'Integrate a checked catalog'}
        self.store._commit('init', self.initial, 'init', 0, 'chief')

    def test_repeat_of_original_unversioned_init_recovers_its_receipt(self):
        replay = self.store.create({'event_id': 'init', **self.initial})
        self.assertFalse(replay['committed'])
        self.assertFalse(replay['external_attempt_once'])
        self.assertEqual(self.store.history()[0]['data'], self.initial)

    def event(self, kind, data, key=None, **options):
        if kind == 'plan' and data.get('work') or kind == 'parent' and data.get('mode') == 'work':
            data = {'owner_instruction': {'work': True, 'speed': 'ultrafast'}, **data}
        rev = self.store.status()['revision']
        return self.store.apply({'event_id': key or 'e-' + str(rev), 'kind': kind, 'expected_revision': rev, 'data': data, **options})

    def lane(self, mode='work', parent='lane', role='worker', **extra):
        self.event('parent', {'parent_id': parent, 'mode': mode, 'role': role, **extra})
        observed = {'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Ultrafast'} if mode == 'work' else {'model': '6 Pro'}
        self.event('configure', {'parent_id': parent, 'surface_ref': 'tab-' + parent, 'mode': mode,
                                 'observed': observed, 'evidence': 'fresh-ui',
                                 'capabilities': {'native_children': 'supported', 'child_model': 'supported', 'child_effort': 'supported'}})

    def task(self, parent='lane', task='job', **extra):
        self.event('assign', {'task_id': task, 'parent_id': parent, 'write_scope': ['src/catalog'],
                              'dependencies': [], 'objective': 'Correct the source labels', **extra})
        return self.store.packet(task)

    def sent(self, packet):
        identity = packet['identity']
        task, parent = identity['task_id'], identity['parent_id']
        receipt = self.event('dispatch', {'task_id': task})
        self.event('readback', {'task_id': task, 'attempt_id': receipt['event_id'], 'outcome': 'delivered',
                                'url': 'https://chatgpt.com/c/example-' + parent, 'surface_ref': 'tab-' + parent,
                                'user_ref': 'u-' + task, 'assistant_ref': 'a-' + task, 'evidence': 'turn-readback',
                                'packet_sha256': packet['packet_sha256']})

    def running(self, packet):
        self.sent(packet)
        for kind in ('ack', 'running'):
            self.event(kind, {'identity': packet['identity'], 'evidence': kind + '-readback'})

    def test_bulk_counts_and_one_independent_supervisor(self):
        plan = {'chat_pro': 3, 'work': 6}
        self.event('plan', plan)
        self.event('plan', plan)
        state = self.store.status()
        self.assertEqual(len(state['parents']), 9)
        self.assertEqual([p['mode'] for p in state['parents'].values() if p['role'] == 'supervisor'], ['chat_pro'])
        with self.assertRaises(ValueError):
            self.task('chat-1')
        packet = self.task('chat-1', write_scope=[])
        self.assertEqual(packet['development_level'], 5)
        with self.assertRaises(ValueError):
            self.event('parent', {'parent_id': 'extra', 'mode': 'work', 'role': 'worker'})
        with self.assertRaises(ValueError):
            self.event('plan', {'chat_pro': 0, 'work': 2})
        self.assertEqual(len(self.store.status()['parents']), 9)

    def test_old_and_new_assignment_retries_preserve_the_frozen_parent_instruction(self):
        self.lane()
        self.event('assign', {'task_id': 'direct', 'parent_id': 'lane', 'write_scope': [], 'dependencies': [],
                              'objective': 'Review the library'}, key='direct-id')
        self.event('plan', {'chat_pro': 1, 'work': 1, 'lanes': [
            {'parent_id': 'chat-review', 'mode': 'chat_pro', 'task': {'task_id': 'bulk', 'write_scope': [],
             'dependencies': [], 'objective': 'Review the schema'}}]}, key='plan-id')
        current = self.store.file.read_bytes()
        for current_format in (False, True):
            with self.subTest(current_format=current_format), tempfile.TemporaryDirectory() as directory:
                reopened = RunStore(Path(directory), 'integrate', clock=lambda: self.now)
                journal = json.loads(current)
                originals = []
                for event in journal['events']:
                    if event['kind'] not in ('assign', 'plan'):
                        continue
                    original = {key: event[key] for key in ('event_id', 'kind', 'chief_id')}
                    original['expected_revision'] = event['revision'] - 1
                    original['data'] = {k: v for k, v in event['data'].items() if k != 'active_wait_version'}
                    originals.append(original)
                    self.assertEqual(event['data']['active_wait_version'], 3)
                    if not current_format:
                        event['data'] = original['data']
                journal['sha256'] = digest([journal['schema'], journal['run_id'], journal['events']])
                frozen = encoded(journal)
                reopened.file.write_bytes(frozen)
                packets = [reopened.packet(task) for task in ('direct', 'bulk')]
                self.assertEqual([('next_check_at' in p['receipt_protocol']) for p in packets], [current_format] * 2)
                for original in originals:
                    receipt = reopened.apply(original)
                    self.assertFalse(receipt['committed'])
                    self.assertFalse(receipt['external_attempt_once'])
                    with self.assertRaisesRegex(ValueError, 'event_id_conflict'):
                        reopened.apply({**original, 'data': {**original['data'], 'changed': True}})
                self.assertEqual(reopened.file.read_bytes(), frozen)
                self.assertEqual([reopened.packet(task) for task in ('direct', 'bulk')], packets)

    def test_unknown_send_survives_restart_no_second_writer(self):
        self.lane()
        self.lane(parent='sibling')
        packet = self.task()
        self.task('sibling', 'other', write_scope=['src'])
        command = {'event_id': 'send-once', 'expected_revision': self.store.status()['revision'],
                   'kind': 'dispatch', 'data': {'task_id': 'job'}}
        self.assertTrue(self.store.apply(command)['external_attempt_once'])
        self.store = RunStore(self.root, 'integrate', clock=lambda: self.now)
        self.assertFalse(self.store.apply(command)['external_attempt_once'])
        for task in ('job', 'other'):
            with self.assertRaises(ValueError):
                self.event('dispatch', {'task_id': task})
        self.event('readback', {'task_id': 'job', 'attempt_id': 'send-once', 'outcome': 'unknown', 'evidence': 'timeout'})
        self.assertEqual(self.store.packet('job'), packet)
        self.assertIn('reconcile_original_send', [a['action'] for a in self.store.poll()['actions']])
        with self.assertRaises(ValueError):
            self.event('readback', {'task_id': 'job', 'attempt_id': 'send-once', 'outcome': 'absent', 'surface_ref': 'tab-sibling', 'evidence': 'empty-window'})
        self.event('readback', {'task_id': 'job', 'attempt_id': 'send-once', 'outcome': 'absent', 'surface_ref': 'tab-lane', 'evidence': 'authoritative-same-tab-history'})
        self.assertTrue(self.event('dispatch', {'task_id': 'other'})['external_attempt_once'])

    def test_exact_source_and_nonce_precede_writer(self):
        self.lane()
        canary = {'path': 'fixtures/check', 'sha256': 'a1' * 32}
        assigned = {'base': 'c4' * 20, 'worktree': 'trees/catalog', 'canary': canary}
        packet = self.task(**assigned)
        self.sent(packet)
        data = {'identity': packet['identity'], 'evidence': 'worker-return'}
        with self.assertRaises(ValueError):
            self.event('ack', data)
        proof = {**assigned, 'checked_at': self.now.isoformat(), 'evidence': 'worker-read-files'}
        for override in ({'base': 'a2'*20}, {'worktree': 'other'}, {'canary': {**canary,'sha256':'df'*32}}):
            with self.assertRaises(ValueError):
                self.event('ack', {**data, 'source_readback': {**proof, **override}})
        with self.assertRaises(ValueError):
            self.event('ack', {**data, 'identity': {**packet['identity'], 'nonce': 'old'}, 'source_readback': proof})
        self.event('ack', {**data, 'source_readback': proof})
        self.event('running', data)
        self.event('result', {**data, 'writers_released': True, 'summary': 'Committed one scoped correction'})
        self.event('accept', {**data, 'verification': 'Read new catalog from an independent fixture'})
        self.assertEqual(self.store.status()['tasks']['job']['phase'], 'accepted')

    def test_native_children_keep_parent_path_episode_and_actual_unknown(self):
        self.lane()
        packet = self.task()
        self.running(packet)
        params = {'identity': packet['identity'], 'path': '/root/worker', 'write_scope': ['src/catalog/a'], 'objective': 'Fix one field'}
        for extra in ({'settings': {'model': 'gpt-6.2-astra'}}, {'settings': {'effort':'ultra','reason':'deep'}}, {'write_scope':['other']}):
            with self.assertRaises(ValueError):
                self.event('child_plan', {**params, **extra})
        op = self.event('child_plan', params)
        child = self.store.status()['children'][op['child_id']]
        self.assertEqual(child['requested']['speed'], 'standard')
        self.assertNotIn('speed', child['applicable_settings'])
        self.assertEqual(child['observed'], dict.fromkeys(('model','speed','effort'), 'UNKNOWN'))
        with self.assertRaises(ValueError):
            self.event('child_plan', {**params, 'path': '/root/other'})
        read = {'child_id': op['child_id'], 'operation_id': op['event_id'], 'provider_id':'native-worker',
                'outcome':'confirmed', 'evidence':'native-tool-return'}
        self.event('child_readback', read)
        with self.assertRaises(ValueError):
            self.event('result', {'identity': packet['identity'], 'evidence': 'work-return', 'writers_released':True, 'summary':'Partial'})
        resume = self.event('child_control', {'child_id':op['child_id'], 'action':'followup_task', 'instruction':'Read the pending correction'})
        with self.assertRaises(ValueError):
            self.event('child_control', {'child_id':op['child_id'], 'action':'followup_task', 'instruction':'Repeat'})
        self.event('child_readback', {**read,'operation_id':resume['event_id'],'release':True})
        later = self.event('child_plan', params)
        self.assertNotEqual(later['child_id'], op['child_id'])
        self.assertEqual(self.store.status()['children'][later['child_id']]['episode'],2)

    def test_unknown_native_controls_hold_new_attempt_until_bound_readback(self):
        self.lane()
        packet = self.task()
        self.running(packet)
        request = {'identity': packet['identity'], 'path': '/root/researcher',
                   'write_scope': [], 'objective': 'Read the catalog fixture'}
        settings = {'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Ultrafast'}

        def reconfigure(capabilities):
            self.event('configure', {'parent_id': 'lane', 'surface_ref': 'tab-lane', 'mode': 'work',
                                     'observed': settings, 'evidence': 'current-parent-controls',
                                     'capabilities': capabilities})

        for controls, reason in (({}, 'native_child_creation_unconfirmed'),
                                 ({'native_children': 'supported'}, 'child_model_control'),
                                 ({'native_children': 'supported', 'child_model': 'supported'}, 'child_effort_control')):
            reconfigure(controls)
            before = self.store.status()['revision']
            with self.assertRaisesRegex(ValueError, reason):
                self.event('child_plan', request, 'spawn-attempt')
            self.assertEqual(self.store.status()['revision'], before)
            self.assertFalse(self.store.status()['children'])

        inherited = {'session_id': 'example-lane', 'settings': {'effort': 'medium'},
                     'checked_at': self.now.isoformat(), 'evidence': 'read-native-parent-and-inheritance-contract'}
        for changed in ({'session_id': 'other-session'}, {'settings': {'effort': 'high'}}):
            with self.assertRaises(ValueError):
                self.event('child_plan', {**request, 'confirmed_inheritance': {**inherited, **changed}}, 'spawn-attempt')
        receipt = self.event('child_plan', {**request, 'confirmed_inheritance': inherited}, 'spawn-attempt')
        self.assertTrue(receipt['external_attempt_once'])
        self.assertEqual(receipt['applicable_settings'], {'model': 'gpt-6.2-sol'})
        self.assertEqual(receipt['confirmed_inheritance']['settings'], {'effort': 'medium'})
        self.assertEqual(self.store.status()['children'][receipt['child_id']]['observed']['speed'], 'UNKNOWN')

        reconfigure({'native_children': 'supported', 'child_model': 'supported',
                     'child_effort': 'supported', 'child_speed': 'supported'})
        accelerated = self.event('child_plan', {**request, 'path': '/root/second-reader', 'settings': {'speed': 'ultrafast', 'owner_instruction': {'speed': 'ultrafast'}}})
        self.assertEqual(accelerated['applicable_settings']['speed'], 'ultrafast')
        self.assertEqual(self.store.status()['children'][accelerated['child_id']]['observed']['speed'], 'UNKNOWN')

    def test_archive_cli_reports_safe_reason_without_user_path(self):
        import contextlib
        import io
        from agent_os.session_orchestration.cli import main

        artifact = self.root / 'private-owner-filename.zip'
        artifact.write_bytes(b'fixture bytes for digest qualification')
        for path, expected in ((artifact, 'archive SHA-256 mismatch'),
                               (self.root / 'private-missing.zip', 'FileNotFoundError')):
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(['archive', 'verify', '--archive', str(path), '--sha256', 'a3' * 32])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(stderr.getvalue())['error'], expected)
            self.assertNotIn(str(self.root), stderr.getvalue())

    def test_persistent_timer_and_receiver_ack(self):
        self.lane()
        self.now += timedelta(minutes=100)
        self.assertIn('checkpoint', [a['action'] for a in self.store.poll()['actions']])
        subject = {'subject':'lane','evidence':'old-writer-receipt'}
        self.event('checkpoint', {**subject,'remaining':'Resume catalog work','next_action':'Read assigned source'}, 'cut')
        checkpoint = self.store.status()['parents']['lane']['rotation']['checkpoint']
        self.now += timedelta(minutes=20)
        self.assertIn('drain', [a['action'] for a in self.store.poll()['actions']])
        self.event('drain', subject)
        outbound = {**subject, 'successor_id':'next-lane','writers_released':True}
        with self.assertRaises(ValueError):
            self.event('handoff_offer', outbound)
        self.event('archive', {'checkpoint':'cut','checkpoint_sha256':checkpoint['sha256'], 'archive_id':'catalog/integrate/cut',
                               'sha256':'bc'*32,'archive_path':'objects/catalog/integrate/cut--' + 'bc'*32 + '.zip','readback':'destination-digest-readback'})
        self.event('handoff_offer', outbound)
        offer = self.store.status()['parents']['lane']['rotation']['offer']
        ack = {**subject, **offer, 'evidence':'new-receiver-return', 'url':'https://chatgpt.com/c/example-successor','surface_ref':'tab-receiver', 'observed':{}}
        with self.assertRaises(ValueError):
            self.event('handoff_ack',{**ack,'nonce':'earlier-offer'})
        self.event('handoff_ack',ack)
        self.assertEqual(self.store.status()['parents']['lane']['rotation']['phase'],'handed_off')
        self.assertEqual(self.store.status()['parents']['next-lane']['rotation']['started_at'],'2030-02-03T02:00:00Z')
        self.assertEqual(self.store.status()['deadline'],'2030-02-03T02:00:00Z')

    def test_finish_after_current_archive_closes_all_work_and_retains_terminal_replay(self):
        finish = {'summary': 'Two independent readers returned the expected labels.', 'evidence': 'verified-catalog'}

        def capture(subject, checkpoint_id, **extra):
            self.event('checkpoint', {'subject': subject, 'evidence': 'state-readback', 'remaining': 'Recorded in the task journal',
                                      'next_action': 'Read the archived state', **extra}, checkpoint_id)
            state = self.store.status()
            timer = state['rotation'] if subject == state['chief_id'] else state['parents'][subject]['rotation']
            digest = 'c1' * 32
            archive_id = 'catalog/integrate/' + checkpoint_id
            return {'checkpoint': checkpoint_id, 'checkpoint_sha256': timer['checkpoint']['sha256'], 'archive_id': archive_id,
                    'archive_path': 'objects/' + archive_id + '--' + digest + '.zip', 'sha256': digest,
                    'readback': 'checked-destination-digest'}

        self.lane(parent='first')
        self.lane(parent='second')
        children = []
        for parent in ('first', 'second'):
            packet = self.task(parent=parent, task=parent + '-task', write_scope=[])
            self.running(packet)
            child = self.event('child_plan', {'identity': packet['identity'], 'path': '/root/canary',
                                              'objective': 'Read the label', 'write_scope': []})
            children.append(child['child_id'])
            readback = {'child_id': child['child_id'], 'operation_id': child['event_id'], 'outcome': 'confirmed',
                        'evidence': 'native-tool-return', 'release': True}
            with self.assertRaisesRegex(ValueError, 'child_provider_unconfirmed'):
                self.event('child_readback', {**readback, 'provider_id': 'UNKNOWN'})
            self.event('child_readback', {**readback, 'provider_id': '/root/canary'})
            with self.assertRaisesRegex(ValueError, 'unfinished_assignments'):
                self.event('finish', finish)
            report = {'identity': packet['identity'], 'evidence': 'returned-reader-report'}
            self.event('result', {**report, 'summary': 'Read the expected label', 'writers_released': True})
            if parent == 'second':
                self.event('archive', capture('chief', 'before-final-review'))
            self.event('accept', {**report, 'verification': 'Compared checked label with the fixture'})
        self.assertNotEqual(*children)
        self.assertEqual({c['provider_id'] for c in self.store.status()['children'].values()}, {'/root/canary'})
        with self.assertRaisesRegex(ValueError, 'checkpoint_work_changed'):
            self.event('finish', finish)

        self.event('archive', capture('first', 'reader-handoff'))
        self.event('drain', {'subject': 'first', 'evidence': 'reader-drained'})
        self.event('handoff_offer', {'subject': 'first', 'successor_id': 'new-reader',
                                     'writers_released': True, 'evidence': 'reader-released'}, 'offer-reader')
        with self.assertRaisesRegex(ValueError, 'handoff_offer_pending'):
            self.event('finish', finish)
        capture('first', 'retained-reader', supersedes='offer-reader')
        durable = capture('chief', 'final-state')
        with self.assertRaisesRegex(ValueError, 'durable_archive_receipt_required'):
            self.event('finish', finish)
        self.event('archive', durable)
        before = self.store.status()['revision']
        command = {'kind': 'finish', 'event_id': 'closed', 'expected_revision': before, 'data': finish}
        receipt = self.store.apply(command)
        self.assertEqual(receipt['completion']['archive_id'], durable['archive_id'])
        self.store = RunStore(self.root, 'integrate', clock=lambda: self.now + timedelta(days=1))
        self.assertEqual(self.store.status()['rotation']['phase'], 'completed')
        self.assertEqual(self.store.poll()['actions'], [])
        self.assertEqual(self.store.poll()['current_live_child_count'], 'UNKNOWN')
        self.assertFalse(self.store.apply(command)['committed'])
        for kind, data in [('parent', {'parent_id': 'later', 'mode': 'work', 'role': 'worker'}),
                           ('dispatch', {'task_id': 'first-task'}), ('finish', finish)]:
            with self.assertRaisesRegex(ValueError, 'run_completed'):
                self.event(kind, data)
        self.assertEqual(self.store.status()['revision'], before + 1)

    def test_one_cas_winner_and_corruption_refuses(self):
        store=RunStore(self.root,'parallel')
        store.create({'event_id':'init','chief_id':'chief','objective':'Test contention'})
        ctx = multiprocessing.get_context('fork')
        start, output=ctx.Event(),ctx.Queue()
        contenders = [ctx.Process(target=contender,args=(self.root,p,start,output)) for p in ('rival-a','rival-b')]
        for process in contenders:
            process.start()
        start.set()
        for process in contenders:
            process.join(10)
            self.assertEqual(process.exitcode, 0)
        self.assertEqual(sorted(output.get(timeout=2) for _ in contenders), ['conflict','won'])
        self.assertEqual(len(store.status()['parents']), 1)
        raw=json.loads(store.file.read_bytes());raw['events'][0]['data']['objective']='damaged'
        store.file.write_text(json.dumps(raw))
        with self.assertRaises(ValueError):
            store.status()
