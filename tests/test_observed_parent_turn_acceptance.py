"""Independent checks for actual streaming response references and scoped parent waits."""

import unittest
from datetime import timedelta
from unittest.mock import patch

import test_session_execution as scenarios

from agent_os.safeio import GateError


NAMESPACE = 'chatgpt.content-search-unit-key'
ASSIGNMENT_USER = '0c2f96bd-f907-46e6-a3ce-fdefa3389af1'
GO_USER = '81d231f0-d894-4767-8112-5432f83574d5'


class ObservedParentTurnAcceptance(unittest.TestCase):
    def setUp(self):
        self.lane = scenarios.SessionExecution()
        self.lane.setUp()
        self.addCleanup(self.lane.doCleanups)

    def dispatch(self):
        packet = self.lane.task('source', ['outputs/source'])
        self.lane.apply('dispatch', 'original-dispatch', task_id='source',
                        observation=self.lane.snapshot())
        return packet, {
            'task_id': 'source', 'attempt_id': 'original-dispatch', 'outcome': 'delivered',
            'surface_ref': 'tab-lane', 'url': self.lane.url, 'packet_sha256': packet['packet_sha256'],
            'user_ref': ASSIGNMENT_USER, 'assistant_ref': ASSIGNMENT_USER + ':2:assistant',
            'assistant_ref_namespace': NAMESPACE,
            'evidence': 'Original surface showed the whole assignment and this assistant role on the named user turn.',
        }

    def test_original_delivery_and_go_support_active_roles_without_reissuing_an_effect(self):
        packet, delivered = self.dispatch()
        self.lane.apply('readback', 'original-delivered', **delivered)
        self.lane.apply('ack', identity=packet['identity'], evidence='The manager checked the bound assignment inputs.')
        go = self.lane.apply('go', 'original-go', task_id='source', observation=self.lane.snapshot(True))
        go_receipt = {
            **self.lane.go_delivery('source', go), 'user_ref': GO_USER,
            'assistant_ref': GO_USER + ':2:assistant', 'assistant_ref_namespace': NAMESPACE,
        }
        for changed in ({'assistant_ref': delivered['assistant_ref']},
                        {'go_sha256': 'aa' * 32}, {'attempt_id': 'wrong-go'},
                        {'user_ref': ASSIGNMENT_USER, 'assistant_ref': delivered['assistant_ref']}):
            with self.subTest(changed=changed), self.assertRaises(GateError):
                self.lane.apply('go_readback', **{**go_receipt, **changed})

        self.lane.apply('go_readback', 'original-go-delivered', **go_receipt)
        before_activity = self.lane.reopen().status()['tasks']['source']
        self.assertEqual(before_activity['phase'], 'go_delivered')
        self.assertNotIn('started', before_activity['receipts'])
        activity = {
            **self.lane.activity('source', packet['identity'], 'original-go'),
            'assistant_ref': go_receipt['assistant_ref'], 'activity_ref': 'verify-assigned-archive-bytes',
            'evidence': 'Manager reopened the assigned archive after GO and verified the selected bytes.',
        }
        for changed in ({'assistant_ref': delivered['assistant_ref']}, {'activity_ref': 'original-go'},
                        {'identity': {**packet['identity'], 'nonce': '00' * 16}}):
            with self.subTest(changed=changed), self.assertRaises(GateError):
                self.lane.apply('started', **{**activity, **changed})
        self.lane.apply('started', **activity)
        cold_store = self.lane.reopen()
        for kind, event_id, data in [('readback', 'original-delivered', delivered),
                                     ('go_readback', 'original-go-delivered', go_receipt)]:
            retried = cold_store.apply({'kind': kind, 'event_id': event_id,
                                       'expected_revision': 0, 'data': data})
            self.assertFalse(retried['committed'])
            self.assertFalse(retried['external_attempt_once'])
        receipts = cold_store.status()['tasks']['source']['receipts']
        for key, original in [('readback', delivered), ('go_readback', go_receipt)]:
            self.assertEqual(receipts[key]['assistant_ref'], original['assistant_ref'])
            self.assertEqual(receipts[key]['assistant_ref_namespace'], NAMESPACE)
        self.assertEqual([e['event_id'] for e in cold_store.history() if e['kind'] in ('dispatch', 'go')],
                         ['original-dispatch', 'original-go'])

    def test_generic_wrong_role_and_cross_turn_evidence_cannot_admit_the_assignment(self):
        _, receipt = self.dispatch()
        untagged = {k: v for k, v in receipt.items() if k != 'assistant_ref_namespace'}
        bad_receipts = [
            untagged, {**untagged, 'assistant_ref': 'fallback-turn-0'},
            {**receipt, 'assistant_ref_namespace': 'made-up-namespace'},
            {**receipt, 'assistant_ref': 'fallback-turn-0'},
            {**receipt, 'assistant_ref': GO_USER + ':2:assistant'},
            {**receipt, 'assistant_ref': ASSIGNMENT_USER + ':0:user'},
            {**receipt, 'assistant_ref': ASSIGNMENT_USER + ':2:assistant:extra'},
            {**receipt, 'assistant_ref': ASSIGNMENT_USER + ':-1:assistant'},
            {**receipt, 'user_ref': 'not-a-provider-uuid', 'assistant_ref': 'not-a-provider-uuid:2:assistant'},
            {**receipt, 'surface_ref': 'tab-elsewhere'}, {**receipt, 'packet_sha256': '11' * 32},
            {**receipt, 'attempt_id': 'some-other-dispatch'}, {**receipt, 'outcome': 'unknown'},
            {**receipt, 'outcome': 'absent'},
        ]
        original = self.lane.store.file.read_bytes()
        for bad in bad_receipts:
            with self.subTest(bad=bad), self.assertRaises(GateError):
                self.lane.apply('readback', **bad)
            self.assertEqual(self.lane.store.file.read_bytes(), original)

    def test_wait_reveals_only_the_open_block_owned_by_this_tasks_manager(self):
        self.lane.second_lane('worker')
        names = ('assigned', 'other-lane', 'external-owner')
        self.lane.apply('roadmap', items=[
            {'item_id': name, 'objective': 'Check ' + name, 'criteria': ['Verify the source'],
             'dependencies': [], 'write_scope': [name], 'requirements': {}} for name in names
        ])
        for task, parent in zip(names, ('lane', 'second', 'lane')):
            self.lane.apply('assign', task_id=task, roadmap_item=task, parent_id=parent)
        self.lane.apply('dispatch', 'assigned-dispatch', task_id='assigned', observation=self.lane.snapshot())
        seen_before_blocks = self.lane.store.status()['revision']
        for name, owner in zip(names, ('lane', 'second', 'input-owner')):
            self.lane.apply('roadmap_block', item_id=name, owner=owner, reason='Source phase needs an observation',
                            next_action='Read original primary evidence for ' + name,
                            evidence='Observed active source response for ' + name)
        original_file = self.lane.store.file.read_bytes()
        due = self.lane.now + timedelta(seconds=20)
        with patch('agent_os.session_orchestration.store.time.sleep', side_effect=AssertionError('late wake')):
            own = self.lane.store.wait(due.isoformat(), seen_before_blocks, 'lane')
            other = self.lane.store.wait(due.isoformat(), seen_before_blocks, 'second')
        self.assertEqual(own['wait']['outcome'], 'journal_changed')
        self.assertEqual(set(own['parent_blockers']), {'assigned'})
        self.assertEqual(set(other['parent_blockers']), {'other-lane'})
        self.assertEqual(own['parent_blockers']['assigned']['next_action'], 'Read original primary evidence for assigned')
        self.assertEqual(self.lane.store.file.read_bytes(), original_file)
        self.lane.apply('roadmap_unblock', item_id='assigned', evidence='Observed genuine source proof on original task')
        after = self.lane.store.wait(self.lane.now.isoformat(), self.lane.store.status()['revision'], 'lane')
        self.assertFalse(after.get('parent_blockers'))

    def test_child_order_cannot_target_another_chat_or_release_a_known_running_child(self):
        self.lane.task('owned', ['outputs/owned'])
        identity = self.lane.start_task('owned')
        spawn = self.lane.apply('child_plan', 'spawn-owned', identity=identity, path='/root/owned',
                                objective='Inspect the assigned file', write_scope=['outputs/owned'])
        child = spawn['child_id']
        self.lane.apply('child_readback', child_id=child, operation_id='spawn-owned',
                        outcome='confirmed', provider_id='/root/owned', activity='running',
                        evidence='The original provider roster shows the bound child working.')
        self.lane.apply('supervisor_order', 'restart-owned', identity=identity, issuer='lane',
                        child_id=child, action='restart', operations=['spawn-owned'],
                        evidence='The parent requested a controlled restart of its named child.')
        bound = {'order_id': 'restart-owned', 'identity': identity, 'child_id': child}
        old_bytes = self.lane.store.file.read_bytes()
        with self.assertRaises(GateError):
            self.lane.apply('supervisor_order_effect', **bound, effect='checkpoint', target={
                'url': 'https://chatgpt.com/c/another-session', 'surface_ref': 'another-surface',
                'document_ref': 'other-document', 'turn_ref': 'other-turn',
            }, evidence='A different browser conversation displays its own controls.')
        with self.assertRaises(GateError):
            self.lane.apply('supervisor_order_readback', **bound, outcome='quiesced', writers_released=True,
                            operations=[{'operation_id': 'spawn-owned', 'status': 'completed',
                                         'evidence': 'The original launch call completed.'}],
                            checkpoint_ref='record-of-launch', evidence='Launch receipt and caller assertion only.')
        self.assertEqual(self.lane.store.file.read_bytes(), old_bytes)
        self.assertEqual(self.lane.reopen().status()['children'][child]['activity'], 'running')
