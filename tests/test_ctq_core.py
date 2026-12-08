"""Regression tests for the queue reducer and restartable native journal reads."""

import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from agent_os.safeio import GateError
from agent_os.session_orchestration.store import RunStore


class PersonalQueue(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.store = RunStore(Path(area.name), 'team', clock=lambda: datetime(2030, 1, 1, tzinfo=UTC))
        self.rev = self.store.create({'event_id': 'start', 'chief_id': 'chief', 'objective': 'Queue tests',
                                      'protocol_version': 2})['revision']
        for parent in ('one', 'two'):
            self.emit('parent', parent_id=parent, mode='chat_pro', role='worker')
            self.emit('configure', parent_id=parent, mode='chat_pro', surface_ref='tab-' + parent,
                      observed={'model': '6 Pro'}, evidence='selected-model')
            self.emit('ctq_configure', queue_id='queue-' + parent, parent_id=parent)
        self.emit('roadmap', items=[self.item('first'), self.item('other'), self.item('depends', ['first'])])
        self.emit('ctq_enqueue', queue_id='queue-one', items=['first', 'other', 'depends'])

    @staticmethod
    def item(key, dependencies=None):
        return {'item_id': key, 'objective': key + ' outcome', 'criteria': ['passed'],
                'dependencies': dependencies or [], 'write_scope': ['src/' + key], 'requirements': {}}

    def emit(self, kind, **data):
        reply = self.store.apply({'event_id': 'event-' + str(self.rev), 'expected_revision': self.rev,
                                  'kind': kind, 'data': data})
        self.rev = reply['revision']
        return reply

    def lane(self, key='one'):
        return self.store.ctq()['queues']['queue-' + key]

    def test_pin_preserves_order_and_history_through_priority_move_cancel(self):
        self.assertEqual(self.lane()['ready'], 2)
        self.assertEqual(self.lane()['worker_cursor']['blocked_items'], ['depends'])
        self.emit('ctq_priority', item_id='other', priority=90)
        self.assertEqual(self.lane()['worker_cursor']['next_item'], 'other')
        self.emit('ctq_move', item_id='other', queue_id='queue-two')
        self.emit('ctq_cancel', item_id='depends', reason='Owner cancelled this dependency')
        self.assertEqual(self.lane()['worker_cursor']['next_item'], 'first')
        self.assertEqual(self.lane('two')['ready'], 1)
        self.assertEqual(self.lane()['items'][-1]['status'], 'CANCELLED')
        outcome = self.emit('ctq_claim', queue_id='queue-one', task_id='attempt', item_id='first')
        self.assertFalse(outcome['external_attempt_once'])
        self.assertEqual(self.store.packet('attempt')['identity']['task_id'], 'attempt')
        self.assertEqual(self.lane()['worker_cursor']['current_task'], 'attempt')
        self.assertEqual(self.lane()['worker_cursor']['last_event']['event_id'], outcome['event_id'])
        revision = self.rev
        for kind, data in [('ctq_claim', {'queue_id': 'queue-one', 'task_id': 'duplicate'}),
                           ('ctq_move', {'item_id': 'first', 'queue_id': 'queue-two'}),
                           ('assign', {'task_id': 'outside', 'roadmap_item': 'first', 'parent_id': 'two'})]:
            with self.subTest(kind=kind), self.assertRaises(GateError):
                self.emit(kind, **data)
        self.assertEqual(revision, self.store.status()['revision'])

    def test_unreachable_resume_and_source_cursor_are_independent_of_claim(self):
        self.emit('ctq_availability', queue_id='queue-one', parent_id='one',
                  status='UNREACHABLE', evidence='Transport connection lost')
        self.assertEqual(self.lane()['ready'], 0)
        self.emit('ctq_availability', queue_id='queue-one', parent_id='one',
                  status='WAITING', evidence='Worker reported ready on the original connection')
        self.emit('ctq_pause', reason='Pause new work for current project')
        self.assertFalse(self.lane()['claim_available'])
        with self.assertRaises(GateError):
            self.emit('ctq_claim', queue_id='queue-one', task_id='too-early')
        self.emit('ctq_resume', reason='Owner resumed the existing project')
        before = self.lane()['worker_cursor']
        page = self.store.ctq_events(0, None, 3)
        self.assertEqual(len(page['events']), 3)
        self.assertTrue(page['has_more'])
        with self.assertRaises(GateError):
            self.emit('ctq_cursor', revision=3, event_id='start')
        self.emit('ctq_cursor', **page['next_cursor'])
        self.assertEqual(before, self.lane()['worker_cursor'])
        self.assertEqual(self.store.ctq_events()['events'][0]['revision'], 4)
        with self.assertRaises(GateError):
            self.emit('ctq_cursor', revision=1, event_id='start')
        with self.assertRaises(GateError):
            self.store.ctq_events(3, 'wrong', 20)

    def test_read_result_cursor_remains_independent_and_checkpoint_hash_includes_queue(self):
        from agent_os.session_orchestration.lifecycle import recovery_digest
        previous = self.store.ctq()
        checkpoint = recovery_digest(self.store.status(), 'one')
        self.emit('ctq_priority', item_id='first', priority=20)
        self.assertNotEqual(checkpoint, recovery_digest(self.store.status(), 'one'))
        self.assertEqual(self.store.ctq()['result_cursor'], previous['result_cursor'])
        self.assertEqual(self.store.ctq()['courier_cursor'], previous['courier_cursor'])
