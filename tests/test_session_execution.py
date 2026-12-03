"""Execution admission, GO reconciliation, writer release and v1 replay."""

import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_os.safeio import GateError, digest
from agent_os.session_orchestration.lifecycle import reduce_event
from agent_os.session_orchestration.model import assignment
from agent_os.session_orchestration.store import RunStore


class SessionExecution(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.directory = Path(area.name)
        self.now = datetime(2030, 1, 1, tzinfo=UTC)
        self.store = self.reopen()
        self.owner_objective = 'Synthetic chief-only text'
        self.store.create({'event_id': 'init', 'chief_id': 'chief', 'objective': self.owner_objective,
                           'protocol_version': 2})
        self.url = 'https://chatgpt.com/c/execution-fixture'
        self.capabilities = {'linux': 'supported', 'native_children': 'supported',
                             'child_model': 'supported', 'child_effort': 'supported'}
        self.apply('parent', parent_id='lane', mode='work', role='worker', owner_instruction={'work': True, 'speed': 'ultrafast'})
        observed = self.snapshot()
        del observed['checked_at']
        self.apply('configure', parent_id='lane', **observed)

    def reopen(self):
        return RunStore(self.directory, 'execution', clock=lambda: self.now)

    def apply(self, kind, key=None, **data):
        revision = self.store.status()['revision']
        return self.store.apply({'event_id': key or f'event-{revision}', 'kind': kind,
                                 'expected_revision': revision, 'data': data})

    def snapshot(self, bound=False, **kwargs):
        values = {'mode': 'work', 'surface_ref': 'tab-lane', 'observed':
                  {'model': 'GPT-6.2 Sol', 'effort': 'medium', 'speed': 'ultrafast'},
                  'capabilities': self.capabilities, 'checked_at': self.now.isoformat(), 'evidence': 'selected composer controls'}
        if bound:
            values['url'] = self.url
        return {**values, **kwargs}

    def task(self, key, scope, **kwargs):
        data = {'task_id': key, 'parent_id': 'lane', 'objective': 'Verify ' + key, 'write_scope': scope, 'dependencies': []}
        self.apply('assign', **{**data, **kwargs})
        return self.store.packet(key)

    def delivered(self, key):
        parent_id = self.store.packet(key)['identity']['parent_id']
        parent = self.store.status()['parents'][parent_id]
        snapshot = self.snapshot(surface_ref=parent['surface_ref'])
        if parent['url']:
            snapshot['url'] = parent['url']
        sent = self.apply('dispatch', 'dispatch-' + key, task_id=key, observation=snapshot)
        self.apply('readback', task_id=key, attempt_id=sent['event_id'], surface_ref=parent['surface_ref'], url=parent['url'] or self.url,
                   outcome='delivered', packet_sha256=sent['packet']['packet_sha256'], user_ref='user-' + key,
                   assistant_ref='reply-' + key, evidence='two assignment turns')

    def go_delivery(self, key, event):
        return {'task_id': key, 'attempt_id': event['event_id'], 'surface_ref': 'tab-lane', 'url': self.url,
                'outcome': 'delivered', 'go_sha256': event['packet']['go_sha256'], 'user_ref': 'go-user-' + key,
                'assistant_ref': 'go-reply-' + key, 'evidence': 'exact GO and worker reply'}

    def activity(self, key, identity, attempt_id):
        return {'identity': identity, 'attempt_id': attempt_id, 'assistant_ref': 'go-reply-' + key,
                'activity_ref': 'tool-result-' + key, 'activity_kind': 'tool_call', 'evidence': 'worker read the scoped artifact'}

    def second_lane(self, role):
        self.apply('parent', parent_id='second', mode='work', role=role, owner_instruction={'work': True, 'speed': 'ultrafast'})
        snapshot = self.snapshot(surface_ref='tab-second', url='https://chatgpt.com/c/second-execution')
        del snapshot['checked_at']
        self.apply('configure', parent_id='second', **snapshot)

    def start_task(self, key):
        identity = self.store.packet(key)['identity']
        self.delivered(key)
        self.apply('ack', identity=identity, evidence='bound worker with fixture checkout')
        parent = self.store.status()['parents'][identity['parent_id']]
        binding = {'surface_ref': parent['surface_ref'], 'url': parent['url']}
        go = self.apply('go', 'go-' + key, task_id=key, observation=self.snapshot(**binding))
        self.apply('go_readback', **{**self.go_delivery(key, go), **binding})
        self.apply('started', **self.activity(key, identity, go['event_id']))
        return identity

    def test_quiescent_v2_upgrade_keeps_original_unknown_send_and_historical_packet(self):
        before = self.task('legacy', ['labels'])
        sent = self.apply('dispatch', 'send-legacy', task_id='legacy', observation=self.snapshot())
        self.assertEqual(sent['packet'], before)
        with self.assertRaisesRegex(GateError, 'upgrade_requires_quiescence'):
            self.apply('upgrade')
        old = self.reopen()
        self.assertEqual(old.status()['tasks']['legacy']['attempt_id'], 'send-legacy')
        self.assertEqual(old.packet('legacy'), before)
        self.apply('readback', task_id='legacy', attempt_id='send-legacy', outcome='absent',
                   surface_ref='tab-lane', evidence='Authoritative original transient surface had no send')
        self.apply('withdraw', task_id='legacy', reason='Original send reconciled before upgrading')
        self.apply('upgrade')
        new = self.reopen()
        self.assertEqual(new.status()['protocol_version'], 3)
        self.assertEqual(new.packet('legacy'), before)
        self.assertEqual(new.status()['chief_generations']['chief']['phase'], 'planned')
        self.assertEqual([e['event_id'] for e in new.history() if e['kind'] == 'dispatch'], ['send-legacy'])

    def test_private_packet_opt_in_and_required_inputs(self):
        packet = self.task('private', [], requirements={'capabilities': ['linux']})
        self.assertNotIn(self.owner_objective, json.dumps(packet))
        self.assertEqual(packet['requirements']['capabilities'], ['linux'])
        with self.assertRaisesRegex(GateError, 'observation_evidence_required'):
            self.task('no-sharing-reason', [], share_chief_objective={'reason': 'UNKNOWN'})
        scoped = self.task('scoped', [], share_chief_objective={'reason': 'Owner supplied the entire synthetic context'})
        self.assertEqual(scoped['chief_objective'], self.owner_objective)
        self.assertNotIn('share_chief_objective', scoped)
        for requirements in ({'capabilities': ['invented']}, {'source': ['base']}, {'source': ['fake-source']}):
            with self.subTest(requirements=requirements), self.assertRaises(GateError):
                self.task('unqualified', [], requirements=requirements)
        stale = self.snapshot()
        self.now += timedelta(minutes=30)
        for observation in (stale, self.snapshot(surface_ref='other'), self.snapshot(capabilities={}),
                            self.snapshot(capabilities={'linux': 'unavailable'})):
            with self.subTest(observation=observation), self.assertRaises(GateError):
                self.apply('dispatch', task_id='private', observation=observation)
        self.assertEqual(self.store.status()['tasks']['private']['phase'], 'planned')

    def test_absent_transient_dispatch_cannot_name_another_conversation(self):
        self.task('job', [])
        self.apply('dispatch', 'send', task_id='job', observation=self.snapshot())
        absence = {'task_id': 'job', 'attempt_id': 'send', 'outcome': 'absent', 'surface_ref': 'tab-lane',
                   'evidence': 'original transient surface and complete history'}
        with self.assertRaisesRegex(GateError, 'absence_wrong_conversation'):
            self.apply('readback', **absence, url='https://chatgpt.com/c/elsewhere')
        self.assertEqual(self.store.status()['tasks']['job']['phase'], 'dispatch_unknown')
        self.apply('readback', **absence)
        self.assertEqual(self.store.status()['tasks']['job']['phase'], 'planned')

    def test_source_canary_is_bound_at_ack_and_capabilities_rechecked_for_go(self):
        pins = {'base': 'ce'*20, 'worktree': 'checkout/lane', 'canary': {'path': 'fixtures/input', 'sha256': 'ab'*32}}
        identity = self.task('source', ['src'], requirements={'source': list(pins), 'capabilities': ['linux']}, **pins)['identity']
        self.delivered('source')
        proof = {**pins, 'checked_at': self.now.isoformat(), 'evidence': 'worker read local canary bytes and HEAD'}
        ack = {'identity': identity, 'evidence': 'bound worker response'}
        for extra in ({}, {'source_readback': {**proof, 'base': 'f3'*20}},
                      {'source_readback': {**proof, 'checked_at': (self.now-timedelta(seconds=1)).isoformat()}}):
            with self.assertRaises(GateError):
                self.apply('ack', **ack, **extra)
        self.apply('ack', **ack, source_readback=proof)
        with self.assertRaisesRegex(GateError, 'required_capability_linux'):
            self.apply('go', task_id='source', observation=self.snapshot(True, capabilities={'linux': 'unavailable'}))
        self.assertEqual(self.store.status()['tasks']['source']['phase'], 'ack')
        self.assertTrue(self.apply('go', task_id='source', observation=self.snapshot(True))['external_attempt_once'])

    def test_unknown_go_requires_exact_reconciliation_and_observed_worker_activity(self):
        identity = self.task('job', ['src/job'])['identity']
        self.delivered('job')
        self.now += timedelta(seconds=20)
        self.apply('ack', identity=identity, evidence='bound worker response')
        with self.assertRaises(GateError):
            self.apply('running', identity=identity, evidence='chief wishes to start')
        for snapshot in (self.snapshot(), self.snapshot(True, checked_at=(self.now-timedelta(seconds=5)).isoformat())):
            with self.assertRaises(GateError):
                self.apply('go', task_id='job', observation=snapshot)
        params = {'task_id': 'job', 'observation': self.snapshot(True)}
        go = self.apply('go', 'original-go', **params)
        self.assertTrue(go['external_attempt_once'])
        self.store = self.reopen()
        self.assertEqual(go['packet'], self.store.packet('job', kind='go'))
        self.assertFalse(self.apply('go', 'original-go', **params)['external_attempt_once'])
        delivery = self.go_delivery('job', go)
        started = self.activity('job', identity, 'original-go')
        self.apply('go_readback', task_id='job', attempt_id='original-go', outcome='unknown', evidence='observer timed out',
                   surface_ref='tab-lane', url=self.url)
        for kind, payload in (
            ('go', params), ('started', started), ('return', {'identity': identity, 'writers_released': True,
                                                              'summary': 'return', 'evidence': 'no confirmed start'}),
            ('go_readback', {**delivery, 'surface_ref': 'other'}), ('go_readback', {**delivery, 'go_sha256': '0'*64}),
            ('go_readback', {**delivery, 'assistant_ref': 'reply-job'}),
            ('child_plan', {'identity': identity, 'path': '/root/check', 'objective': 'check', 'write_scope': []})):
            with self.subTest(kind=kind, payload=payload), self.assertRaises(GateError):
                self.apply(kind, **payload)
        self.assertEqual(self.store.status()['tasks']['job']['phase'], 'go_unknown')
        self.apply('go_readback', **delivery)
        for wrong in ({'assistant_ref': 'reply-job'}, {'activity_ref': 'go-reply-job'}, {'evidence': 'running'},
                      {'attempt_id': 'different'}, {'identity': {**identity, 'nonce': 'other'}}):
            with self.subTest(wrong=wrong), self.assertRaises(GateError):
                self.apply('started', **{**started, **wrong})
        self.apply('started', **started)
        self.assertEqual(self.reopen().status()['tasks']['job']['receipts']['started']['activity_ref'], 'tool-result-job')

    def test_absent_go_needs_original_binding_and_fresh_new_attempt(self):
        identity = self.task('job', [])['identity']
        self.delivered('job')
        self.apply('ack', identity=identity, evidence='bound worker response')
        go = self.apply('go', 'unseen', task_id='job', observation=self.snapshot(True))
        proof = {'task_id': 'job', 'attempt_id': 'unseen', 'outcome': 'absent', 'surface_ref': 'tab-lane',
                 'url': self.url, 'evidence': 'bounded complete conversation history'}
        for fail in ({'url': 'https://chatgpt.com/c/another'}, {'attempt_id': 'fake'}):
            with self.assertRaises(GateError):
                self.apply('go_readback', **{**proof, **fail})
        self.apply('go_readback', **proof)
        self.assertEqual(self.store.status()['tasks']['job']['phase'], 'ack')
        next_go = self.apply('go', 'observed', task_id='job', observation=self.snapshot(True))
        self.assertNotEqual(go['packet']['go_sha256'], next_go['packet']['go_sha256'])
        with self.assertRaises(GateError):
            self.apply('go_readback', **self.go_delivery('job', go))
        self.apply('go_readback', **self.go_delivery('job', next_go))

    def test_started_activity_cannot_be_reused_by_a_later_episode_in_the_same_conversation(self):
        first = self.task('first', ['src/first'])['identity']
        self.task('second-task', ['src/second'])
        self.start_task('first')
        self.apply('result', identity=first, summary='first output', writers_released=True, evidence='first release')
        second = self.store.packet('second-task')['identity']
        self.delivered('second-task')
        self.apply('ack', identity=second, evidence='bound second task')
        go = self.apply('go', 'second-go', task_id='second-task', observation=self.snapshot(True))
        self.apply('go_readback', **self.go_delivery('second-task', go))
        current = self.activity('second-task', second, go['event_id'])
        old = self.store.status()['tasks']['first']['receipts']['started']
        with self.assertRaisesRegex(GateError, 'conversation_activity_reused'):
            self.apply('started', **{**current, 'activity_ref': old['activity_ref'], 'evidence': old['evidence']})
        first_receipts = self.store.status()['tasks']['first']['receipts']
        for operation in ('readback', 'go_readback'):
            for key in ('user_ref', 'assistant_ref'):
                with self.subTest(operation=operation, key=key), self.assertRaisesRegex(GateError, 'worker_activity_reference_required'):
                    self.apply('started', **{**current, 'activity_ref': first_receipts[operation][key]})
        self.assertEqual(self.reopen().status()['tasks']['second-task']['phase'], 'go_delivered')
        self.apply('started', **current)
        self.assertEqual(self.reopen().status()['tasks']['second-task']['receipts']['started']['attempt_id'], 'second-go')

    def test_child_reported_running_cannot_release_writer(self):
        identity = self.task('work', ['src/shared'])['identity']
        self.start_task('work')
        child = self.apply('child_plan', 'spawn', identity=identity, path='/root/child', objective='Inspect shared file',
                           write_scope=['src/shared'])
        proof = {'child_id': child['child_id'], 'operation_id': 'spawn', 'provider_id': '/root/child',
                 'outcome': 'confirmed', 'activity': 'running', 'evidence': 'child is writing shared file'}
        with self.assertRaisesRegex(GateError, 'observation_evidence_required'):
            self.apply('child_readback', child_id=child['child_id'], operation_id='spawn', outcome='absent', evidence='UNKNOWN')
        with self.assertRaisesRegex(GateError, 'running_child_cannot_release'):
            self.apply('child_readback', child_id=child['child_id'], operation_id='spawn', outcome='absent',
                       activity='running', evidence='conflicting native observations')
        self.assertEqual(self.reopen().status()['children'][child['child_id']]['status'], 'spawn_unknown')
        self.apply('child_readback', **proof)
        with self.assertRaisesRegex(GateError, 'observation_evidence_required'):
            self.apply('child_readback', **{**proof, 'activity': 'completed', 'evidence': 'unknown'}, release=True)
        with self.assertRaisesRegex(GateError, 'running_child_cannot_release'):
            self.apply('child_readback', **proof, release=True)
        check = self.reopen().status()['children'][child['child_id']]
        self.assertEqual((check['status'], check['activity']), ('bound', 'running'))
        result = {'identity': identity, 'summary': 'shared file', 'evidence': 'parent check', 'writers_released': True}
        with self.assertRaisesRegex(GateError, 'child_release_required'):
            self.apply('result', **result)
        self.apply('child_readback', **{**proof, 'activity': 'completed', 'evidence': 'child ended and released'}, release=True)
        self.apply('result', **result)

    def test_blocked_item_only_stops_new_child_work_on_its_own_branch(self):
        self.second_lane('worker')
        self.apply('roadmap', items=[
            {'item_id': key, 'objective': 'Inspect ' + key, 'criteria': ['Read fixture'], 'dependencies': [],
             'write_scope': [key], 'requirements': {}} for key in ('alpha', 'bravo')])
        for task, parent in (('alpha', 'lane'), ('bravo', 'second')):
            self.apply('assign', task_id=task, roadmap_item=task, parent_id=parent)
        alpha = self.start_task('alpha')
        bravo = self.start_task('bravo')
        request = {'identity': alpha, 'path': '/root/check', 'objective': 'Read alpha', 'write_scope': []}
        spawn = self.apply('child_plan', 'alpha-spawn', **request)
        self.apply('roadmap_block', item_id='alpha', owner='chief', reason='Fixture unavailable',
                   next_action='Restore the alpha fixture', evidence='alpha read failed')
        self.assertFalse(self.apply('child_plan', 'alpha-spawn', **request)['external_attempt_once'])
        with self.assertRaisesRegex(GateError, 'roadmap_item_blocked'):
            self.apply('child_plan', **{**request, 'path': '/root/another'})
        # Resolve the already committed spawn on its original operation ID while the item is held.
        binding = {'child_id': spawn['child_id'], 'provider_id': '/root/check', 'outcome': 'confirmed'}
        self.apply('child_readback', **binding, operation_id='alpha-spawn', evidence='native card readback')
        for action in ('send_message', 'followup_task'):
            with self.assertRaisesRegex(GateError, 'roadmap_item_blocked'):
                self.apply('child_control', child_id=spawn['child_id'], action=action, instruction='Begin fresh work')
        other = self.apply('child_plan', **{**request, 'identity': bravo, 'objective': 'Read bravo'})
        self.assertTrue(other['external_attempt_once'])
        stop = self.apply('child_control', child_id=spawn['child_id'], action='interrupt_agent', instruction='Stop this child')
        self.apply('child_readback', **binding, operation_id=stop['event_id'], activity='interrupted',
                   release=True, evidence='card confirms interruption and release')
        self.apply('result', identity=alpha, summary='Preserved the available scan', writers_released=True,
                   evidence='partial output and released writer')
        with self.assertRaisesRegex(GateError, 'roadmap_item_blocked'):
            self.apply('accept', identity=alpha, verification='read files', evidence='fixture comparison')
        self.assertEqual(self.reopen().status()['tasks']['alpha']['phase'], 'result')
        self.apply('roadmap_block', item_id='bravo', owner='chief', reason='Input withdrawn',
                   next_action='Obtain replacement input', evidence='input owner receipt')
        self.apply('child_readback', child_id=other['child_id'], operation_id=other['event_id'],
                   outcome='absent', evidence='native list confirms no spawn')
        self.apply('return', identity=bravo, summary='Returned with input pending', writers_released=True,
                   evidence='native and parent release readbacks')
        self.assertEqual(self.reopen().status()['tasks']['bravo']['phase'], 'returned')

    def test_passing_review_cannot_clear_findings_with_placeholder_verification(self):
        self.second_lane('supervisor')
        self.task('target', ['src/target'])
        self.task('reviewer', [], parent_id='second')
        identity = self.start_task('target')
        self.start_task('reviewer')
        refs = {'task_id': 'target', 'reviewer_task': 'reviewer'}
        self.apply('review', 'unknown-output', **refs, verdict='unknown', verification='UNKNOWN',
                   evidence='fixture output missing')
        proof = {**refs, 'verdict': 'pass', 'resolves': ['unknown-output'],
                 'verification': 'compared target bytes against independent fixture', 'evidence': 'review artifact reference'}
        for key in ('verification', 'evidence'):
            with self.assertRaisesRegex(GateError, 'observation_evidence_required'):
                self.apply('review', **{**proof, key: 'UNKNOWN'})
        self.assertEqual(self.reopen().status()['tasks']['target']['open_reviews'], ['unknown-output'])
        self.apply('result', identity=identity, summary='output written', writers_released=True, evidence='target bytes')
        with self.assertRaisesRegex(GateError, 'unresolved_independent_review'):
            self.apply('accept', identity=identity, verification='read output', evidence='target comparison')
        self.apply('review', **proof)
        self.apply('accept', identity=identity, verification='read compared output', evidence='target comparison')
        self.assertEqual(self.store.status()['tasks']['target']['phase'], 'accepted')

    def test_worker_release_opens_disjoint_work_but_preserves_result_for_review(self):
        first = self.task('a', ['src/alpha'])['identity']
        self.task('b', ['src/bravo'])
        self.task('overlap', ['src/alpha/detail'])
        self.task('dependent', [], dependencies=['a'])
        self.delivered('a')
        self.apply('ack', identity=first, evidence='bound worker response')
        go = self.apply('go', 'go-a', task_id='a', observation=self.snapshot(True))
        self.apply('go_readback', **self.go_delivery('a', go))
        self.apply('started', **self.activity('a', first, 'go-a'))
        child = self.apply('child_plan', 'spawn', identity=first, path='/root/check', objective='Check alpha', write_scope=[])
        result = {'identity': first, 'writers_released': True, 'summary': 'completed alpha', 'evidence': 'release and artifact'}
        with self.assertRaisesRegex(GateError, 'child_release_required'):
            self.apply('result', **result)
        self.apply('child_readback', child_id=child['child_id'], operation_id='spawn', outcome='confirmed',
                   provider_id='/root/check', release=True, evidence='verified native release')
        with self.assertRaisesRegex(GateError, 'parent_busy'):
            self.apply('dispatch', task_id='b', observation=self.snapshot(True))
        self.apply('result', **result)
        for key, reason in (('overlap', 'write_scope_reserved'), ('dependent', 'dependency_pending')):
            with self.assertRaisesRegex(GateError, reason):
                self.apply('dispatch', task_id=key, observation=self.snapshot(True))
        sent = self.apply('dispatch', task_id='b', observation=self.snapshot(True))
        with self.assertRaisesRegex(GateError, 'conversation_turn_reused'):
            self.apply('readback', task_id='b', attempt_id=sent['event_id'], surface_ref='tab-lane', url=self.url,
                       outcome='delivered', packet_sha256=sent['packet']['packet_sha256'], user_ref='go-user-a',
                       assistant_ref='reply-b', evidence='conflicting prior conversation turn')
        state = self.reopen().status()['tasks']
        self.assertEqual((state['a']['phase'], state['b']['phase']), ('result', 'dispatch_unknown'))
        with self.assertRaisesRegex(GateError, 'observation_evidence_required'):
            self.apply('accept', identity=first, verification='UNKNOWN', evidence='archive pointer')
        self.apply('accept', identity=first, verification='read exact alpha fixture', evidence='matched fixture bytes')


class HistoricalPacket(unittest.TestCase):
    def test_original_reducer_projection_and_packet_bytes(self):
        # Golden digests computed with the unmodified rc2073 reducer and fixed synthetic events.
        at = '2030-01-01T00:00:00Z'
        state = None
        commands = [
            ('init', {'chief_id': 'chief', 'objective': 'Synthetic global objective'}),
            ('parent', {'parent_id': 'lane', 'mode': 'chat_pro', 'role': 'worker'}),
            ('assign', {'task_id': 'one', 'objective': 'Legacy task', 'parent_id': 'lane', 'write_scope': [], 'dependencies': []}),
        ]
        for index, (kind, data) in enumerate(commands, 1):
            state = reduce_event(state, 'history', {'revision': index, 'kind': kind, 'data': data,
                                                   'at': at, 'token': '1'*32, 'event_id': f'h-{index}'})
        self.assertEqual(digest(state), 'dad1ac23c0c2343096e26055185e44cf09e7d415d9bc08f74d6bdc7c4f93277a')
        self.assertEqual(assignment(state, 'one')['packet_sha256'], 'b7633915aed360ffe76ee82dc890a89374b475233c42ada5cf0d4cb9768cec50')
        packet = assignment(state, 'one')
        receipt = {'identity': packet['identity'], 'evidence': 'legacy receipt'}
        commands = [
            ('configure', {'parent_id': 'lane', 'surface_ref': 'tab', 'mode': 'chat_pro',
                           'observed': {'model': '6 Pro'}, 'evidence': 'legacy surface'}),
            ('dispatch', {'task_id': 'one'}),
            ('readback', {'task_id': 'one', 'attempt_id': 'h-5', 'outcome': 'delivered', 'surface_ref': 'tab',
                          'url': 'https://chatgpt.com/c/historical', 'packet_sha256': packet['packet_sha256'],
                          'user_ref': 'u', 'assistant_ref': 'a', 'evidence': 'legacy delivery'}),
            ('ack', receipt), ('running', receipt),
            ('result', {**receipt, 'summary': 'legacy result', 'writers_released': True}),
            ('accept', {**receipt, 'verification': 'legacy fixture'}),
            ('checkpoint', {'subject': 'chief', 'evidence': 'legacy archive inputs',
                            'remaining': 'publish', 'next_action': 'archive'}),
        ]
        for index, (kind, data) in enumerate(commands, 4):
            state = reduce_event(state, 'history', {'revision': index, 'kind': kind, 'data': data,
                                                   'at': at, 'token': '1'*32, 'event_id': f'h-{index}'})
        self.assertEqual(digest(state), 'd88c409a178628c4f8a94ea076afd780870daea6182cd3bde87b2db83ce7eaa1')
