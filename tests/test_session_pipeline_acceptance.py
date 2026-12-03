"""Black-box checks of an active chief using a durable private run and synthetic UI receipts."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import ClassVar

from agent_os.session_orchestration.store import RunStore


class SessionJournalFixture(unittest.TestCase):
    # These existing scenarios exercise the persisted rc2074 execution protocol.
    init_options: ClassVar[dict] = {'protocol_version': 2}

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.now = datetime(2030, 5, 1, 10, 0, tzinfo=UTC)
        self.reopen()
        self.goal = 'Release the corrected catalog for the private customer fixture'
        self.store.create({'event_id': 'create', 'chief_id': 'chief', 'objective': self.goal, **self.init_options})
        self.source = {'base': '71' * 20, 'worktree': 'trees/catalog',
                       'canary': {'path': 'fixtures/prices', 'sha256': sha256(b'12\n').hexdigest()}}
        self.requirements = {'source': ['base', 'worktree', 'canary'], 'capabilities': ['linux']}

    def reopen(self):
        self.store = RunStore(self.root, 'catalog', clock=lambda: self.now)

    def command(self, kind, event_id, data):
        return {'kind': kind, 'event_id': event_id, 'expected_revision': self.store.status()['revision'],
                'data': data}

    def apply(self, kind, event_id, **data):
        return self.store.apply(self.command(kind, event_id, data))

    def refused(self, kind, **data):
        before = self.store.status()['revision']
        with self.assertRaises(ValueError):
            self.apply(kind, 'refused', **data)
        self.assertEqual(self.store.status()['revision'], before)

    def observation(self, lane):
        return {'mode': 'work', 'surface_ref': 'tab-' + lane,
                'url': 'https://chatgpt.com/c/fixture-' + lane,
                'observed': {'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Ultrafast'},
                'capabilities': {'linux': 'supported', 'cloud_browser': 'unavailable'},
                'evidence': 'read-current-composer-' + lane, 'checked_at': self.now.isoformat()}

    def lane(self, lane):
        self.apply('parent', 'add-' + lane, parent_id=lane, mode='work', role='worker', owner_instruction={'work': True, 'speed': 'ultrafast'})
        configuration = self.observation(lane)
        configuration.pop('checked_at')
        self.apply('configure', 'configure-' + lane, parent_id=lane, **configuration)

    def assign(self, task, lane, path):
        self.apply('assign', 'assign-' + task, task_id=task, parent_id=lane,
                   objective='Check ' + task, write_scope=[path], dependencies=[], criteria=['Read the fixture'],
                   requirements=self.requirements, **self.source)
        return self.store.packet(task)

    def dispatch_and_ack(self, task, lane):
        packet = self.store.packet(task)
        receipt = self.apply('dispatch', 'send-' + task, task_id=task, observation=self.observation(lane))
        self.assertTrue(receipt['external_attempt_once'])
        self.assertEqual(receipt['packet'], packet)
        browser = self.observation(lane)
        self.apply('readback', 'delivered-' + task, task_id=task, attempt_id=receipt['event_id'],
                   outcome='delivered', evidence='observed-assignment-and-worker-reply', url=browser['url'],
                   surface_ref=browser['surface_ref'], packet_sha256=packet['packet_sha256'],
                   user_ref='assignment-message-' + task, assistant_ref='ack-message-' + task)
        source_readback = {**self.source, 'checked_at': self.now.isoformat(), 'evidence': 'worker-read-fixture'}
        ack = {'identity': packet['identity'], 'evidence': 'worker-ack', 'source_readback': source_readback}
        self.refused('ack', **{**ack, 'source_readback': {**source_readback, 'base': '32' * 20}})
        self.apply('ack', 'ack-' + task, **ack)
        return packet

    def go_readback(self, task, lane, go):
        browser = self.observation(lane)
        return {'task_id': task, 'attempt_id': go['event_id'], 'outcome': 'delivered',
                'evidence': 'observed-go-and-worker-reply', 'surface_ref': browser['surface_ref'],
                'url': browser['url'], 'go_sha256': go['packet']['go_sha256'],
                'user_ref': 'go-message-' + task, 'assistant_ref': 'start-message-' + task}

    def start(self, task, lane):
        packet = self.dispatch_and_ack(task, lane)
        go = self.apply('go', 'go-' + task, task_id=task, observation=self.observation(lane))
        self.assertTrue(go['external_attempt_once'])
        self.apply('go_readback', 'read-go-' + task, **self.go_readback(task, lane, go))
        self.apply('started', 'started-' + task, identity=packet['identity'], attempt_id=go['event_id'],
                   assistant_ref='start-message-' + task, activity_ref='fixture-read-' + task,
                   activity_kind='tool_call', evidence='read-worker-tool-observation')
        self.assertEqual(self.store.status()['tasks'][task]['phase'], 'running')
        return packet

    def archive_checkpoint(self, subject, checkpoint=None):
        checkpoint = checkpoint or 'checkpoint-' + subject
        self.apply('checkpoint', checkpoint, subject=subject, remaining='Retain catalog work',
                   next_action='Read the journal', evidence='retained-journal')
        state = self.store.status()
        rotation = state['rotation'] if subject == 'chief' else state['parents'][subject]['rotation']
        archive_id = 'fixture/catalog/' + checkpoint
        digest = 'ce' * 32
        self.apply('archive', 'store-' + checkpoint, checkpoint=checkpoint, archive_id=archive_id,
                   checkpoint_sha256=rotation['checkpoint']['sha256'], sha256=digest,
                   archive_path=f'objects/{archive_id}--{digest}.zip', readback='fixture-receiver-receipt')


class PipelineAcceptance(SessionJournalFixture):
    def test_result_frees_lane_before_review_and_acceptance_unblocks_only_its_consumers(self):
        self.lane('editor')
        items = [
            ('labels', 'Correct catalog labels', 'Actual labels equal the fixture', 'src/labels', []),
            ('prices', 'Check independent prices', 'Reader returns 12', 'src/prices', []),
            ('guide', 'Generate the guide from corrected labels', 'Guide contains accepted labels',
             'docs/guide', ['labels']),
            ('browser-check', 'Review the rendered catalog', 'Browser shows the expected labels', 'screens', []),
        ]
        plan = [{'item_id': item, 'objective': objective, 'criteria': [criterion], 'write_scope': [path],
                 'mode': 'work', 'role': 'worker', 'dependencies': deps, 'requirements': self.requirements,
                 **self.source} for item, objective, criterion, path, deps in items]
        plan[-1]['requirements'] = {**self.requirements, 'capabilities': ['linux', 'cloud_browser']}
        self.apply('roadmap', 'backlog', items=plan)
        self.apply('roadmap_block', 'browser-unavailable', item_id='browser-check', reason='Browser unavailable',
                   owner='chief', next_action='Read the assigned browser capability', evidence='browser-observation')
        self.apply('assign', 'bind-labels', task_id='a', parent_id='editor', roadmap_item='labels')
        a = self.start('a', 'editor')
        suggested = self.store.next('editor')['actions']
        self.assertIn(('prepare_next', 'prices'), [(r['action'], r.get('item_id')) for r in suggested])
        self.apply('assign', 'prepare-prices', task_id='b', parent_id='editor', roadmap_item='prices')
        prepared = self.store.packet('b')
        self.assertEqual(prepared['objective'], 'Check independent prices')
        self.assertNotIn(self.goal, str(prepared))
        self.refused('dispatch', task_id='b', observation=self.observation('editor'))
        self.lane('docs')

        release = {'identity': a['identity'], 'evidence': 'worker-returned-labels'}
        returned = self.apply('result', 'result-a', **release, writers_released=True,
                              summary='Corrected labels. Review due.')
        immediate = [(r['action'], r.get('task_id')) for r in returned['continuation']['actions']]
        self.assertLess(immediate.index(('prepare_dispatch', 'b')),
                        immediate.index(('verify_before_accepting', 'a')))
        pending = self.store.poll()['roadmap']
        self.assertNotEqual(pending['goal_status'], 'accepted')
        self.assertEqual(pending['coverage']['total'], 4)
        self.assertEqual(pending['items']['guide']['dependencies_pending'], ['labels'])
        self.assertEqual(pending['items']['browser-check']['status'], 'blocked')
        self.assertEqual(pending['items']['browser-check']['blocker']['owner'], 'chief')
        self.refused('assign', task_id='c', parent_id='docs', roadmap_item='guide')
        self.reopen()
        self.assertEqual(self.store.poll()['roadmap'], pending)
        self.assertEqual(self.store.status()['objective'], self.goal)
        self.assertEqual(self.store.packet('b'), prepared)
        actions = {(r['action'], r.get('task_id')) for r in self.store.poll()['actions']}
        self.assertIn(('prepare_dispatch', 'b'), actions)
        self.assertIn(('verify_before_accepting', 'a'), actions)
        self.assertEqual(self.store.status()['tasks']['a']['phase'], 'result')
        self.assign('overlap', 'docs', 'SRC')
        self.refused('dispatch', task_id='overlap', observation=self.observation('docs'))
        self.apply('withdraw', 'drop-overlap', task_id='overlap', reason='Preserve the returned labels during review')

        before_next = self.store.history()
        self.store.next('editor')
        self.store.next('editor')
        self.assertEqual(self.store.history(), before_next)
        self.start('b', 'editor')
        self.assertEqual(self.store.status()['tasks']['a']['phase'], 'result')
        self.assertEqual(self.store.status()['tasks']['b']['phase'], 'running')
        self.apply('accept', 'accept-a', **release, verification='Compared catalog output to independent fixture')
        self.apply('assign', 'bind-guide', task_id='c', parent_id='docs', roadmap_item='guide')
        self.start('c', 'docs')
        order = [event['event_id'] for event in self.store.history()]
        self.assertLess(order.index('prepare-prices'), order.index('result-a'))
        self.assertLess(order.index('result-a'), order.index('go-b'))
        self.assertLess(order.index('started-b'), order.index('accept-a'))
        self.assertLess(order.index('accept-a'), order.index('started-c'))
        self.assertEqual(self.store.status()['tasks']['b']['phase'], 'running')

    def test_unknown_start_reopens_same_attempt_and_requires_distinct_work_evidence(self):
        self.lane('editor')
        self.lane('sibling')
        self.assign('labels', 'editor', 'src/labels')
        self.assign('conflict', 'sibling', 'SRC')
        packet = self.dispatch_and_ack('labels', 'editor')
        identity = packet['identity']
        self.refused('running', identity=identity, evidence='ack-alone')
        self.refused('result', identity=identity, evidence='ack-alone', summary='Claimed result', writers_released=True)
        self.assertEqual(self.store.status()['tasks']['labels']['phase'], 'ack')
        command = self.command('go', 'go-once', {'task_id': 'labels', 'observation': self.observation('editor')})
        go = self.store.apply(command)
        self.assertTrue(go['external_attempt_once'])
        readback = self.go_readback('labels', 'editor', go)
        self.apply('go_readback', 'uncertain-go', task_id='labels', attempt_id='go-once', outcome='unknown',
                   evidence='fixture-observer-disconnected', surface_ref=readback['surface_ref'], url=readback['url'])
        self.reopen()
        self.assertFalse(self.store.apply(command)['external_attempt_once'])
        self.refused('go', **command['data'])
        self.refused('dispatch', task_id='conflict', observation=self.observation('sibling'))
        self.assertEqual(self.store.status()['tasks']['labels']['phase'], 'go_unknown')
        actions = self.store.next('editor')['actions']
        self.assertIn(('reconcile_original_go', 'go-once'), [(a['action'], a.get('attempt_id')) for a in actions])
        self.assertNotIn('prepare_go', [a['action'] for a in actions])
        self.assertEqual(self.store.packet('labels', 'go'), go['packet'])

        for changed in ({'attempt_id': 'wrong'}, {'go_sha256': 'ff' * 32},
                        {'url': self.observation('sibling')['url']}, {'surface_ref': 'tab-sibling'}):
            self.refused('go_readback', **{**readback, **changed})
        self.apply('go_readback', 'observed-original-go', **readback)
        self.assertEqual(self.store.status()['tasks']['labels']['phase'], 'go_delivered')
        activity = {'identity': identity, 'attempt_id': 'go-once', 'assistant_ref': readback['assistant_ref'],
                    'activity_ref': 'observed-read-command', 'activity_kind': 'tool_call', 'evidence': 'worker-read-fixture'}
        for changed in ({'assistant_ref': 'ack-message-labels'}, {'activity_ref': readback['assistant_ref']},
                        {'attempt_id': 'replayed-go'}):
            self.refused('started', **{**activity, **changed})
        self.apply('started', 'observed-start', **activity)
        self.assertEqual(self.store.status()['tasks']['labels']['phase'], 'running')
        self.assertEqual([e['event_id'] for e in self.store.history() if e['kind'] == 'go'], ['go-once'])

    def test_fresh_surface_and_required_inputs_govern_each_send(self):
        self.lane('editor')
        task = {'task_id': 'labels', 'parent_id': 'editor', 'objective': 'Verify labels',
                'dependencies': [], 'write_scope': ['src/labels'], 'requirements': self.requirements}
        self.refused('assign', **{**task, 'base': self.source['base']})
        self.assign('labels', 'editor', 'src/labels')
        stale = self.observation('editor')
        self.now += timedelta(minutes=6)
        self.refused('dispatch', task_id='labels', observation=stale)
        fresh = self.observation('editor')
        for changed in ({'surface_ref': 'tab-other'}, {'url': 'https://chatgpt.com/c/other'},
                        {'observed': {'model': '6 Pro'}}, {'capabilities': {'linux': 'unavailable'}}):
            self.refused('dispatch', task_id='labels', observation={**fresh, **changed})
        self.dispatch_and_ack('labels', 'editor')
        self.now += timedelta(minutes=6)
        self.refused('go', task_id='labels', observation=fresh)
        self.refused('go', task_id='labels', observation={**self.observation('editor'), 'capabilities': {}})
        changed = self.observation('editor')
        changed.pop('checked_at')
        changed['capabilities'] = {'linux': 'unavailable'}
        self.apply('configure', 'capability-lost', parent_id='editor', **changed)
        held = next(row for row in self.store.next('editor')['actions'] if row.get('task_id') == 'labels')
        self.assertEqual(held['action'], 'qualify_parent_capabilities')
        self.assertEqual(held['reason'], 'sessions_required_capability_linux')
        self.assertTrue(self.apply('go', 'fresh-go', task_id='labels',
                                   observation=self.observation('editor'))['external_attempt_once'])

    def test_unrelated_roadmap_change_invalidates_chief_checkpoint_and_preserves_parent_handoff(self):
        self.lane('outgoing')
        for subject in ('chief', 'outgoing'):
            self.archive_checkpoint(subject)
        self.apply('roadmap', 'plan-unrelated-review', items=[{
            'item_id': 'independent-review', 'objective': 'Review prices', 'criteria': ['Expected price verified'],
            'mode': 'chat_pro', 'role': 'supervisor', 'write_scope': [], 'dependencies': [],
            'requirements': {'source': [], 'capabilities': []}}])
        self.reopen()
        for subject in ('outgoing', 'chief'):
            self.apply('drain', 'drain-' + subject, subject=subject, evidence='fixture-writers-drained')
        handoff = {'writers_released': True, 'evidence': 'fixture-writers-released'}
        self.apply('handoff_offer', 'offer-parent', subject='outgoing', successor_id='receiver', **handoff)
        self.refused('handoff_offer', subject='chief', successor_id='newchief', **handoff)
        self.assertIsNotNone(self.store.status()['parents']['outgoing']['rotation']['offer'])
        self.assertIsNone(self.store.status()['rotation']['offer'])

    def test_closed_run_retains_blocked_goal_and_exact_next_action_across_restart(self):
        self.apply('roadmap', 'plan', items=[{'item_id': 'labels', 'objective': 'Verify the labels',
                   'criteria': ['Expected labels visible in the browser'], 'write_scope': [], 'dependencies': [],
                   'requirements': {'capabilities': ['cloud_browser']}}])
        self.assertEqual(self.store.poll()['roadmap']['items']['labels']['status'], 'await_executor')
        self.assertEqual(self.store.poll()['goal_status'], 'blocked')
        self.archive_checkpoint('chief')
        finished = {'summary': 'Closed this run with label verification outstanding', 'evidence': 'read-journal'}
        self.refused('finish', **finished)
        next_action = 'Bind a browser-capable worker to the labels item'
        receipt = self.apply('finish', 'close', **finished, remaining='Verify the labels', next_action=next_action)
        self.assertEqual(receipt['completion']['goal_status'], 'blocked')
        self.reopen()
        status = self.store.status()
        observed = self.store.next()
        self.assertEqual(status['roadmap_progress']['goal_status'], 'blocked')
        self.assertEqual(observed['goal_status'], observed['completion']['goal_status'])
        self.assertEqual(observed['completion']['next_action'], next_action)
        self.assertEqual(observed['actions'], [])
        self.assertEqual(self.fresh_cli_next()['completion'], observed['completion'])

    def fresh_cli_next(self):
        src = Path(__file__).resolve().parents[1] / 'src'
        fresh = subprocess.run([sys.executable, '-m', 'agent_os', 'sessions', 'next', '--root', str(self.root),
                                '--run', 'catalog'], cwd=self.root, env={**os.environ, 'PYTHONPATH': str(src)},
                               capture_output=True, text=True, check=True, timeout=15)
        return json.loads(fresh.stdout)

    def returned_labels_for_review(self):
        self.lane('editor')
        self.apply('roadmap', 'plan-labels', items=[{
            'item_id': 'labels', 'objective': 'Correct catalog labels', 'criteria': ['Labels match the fixture'],
            'dependencies': [], 'write_scope': ['src/labels'], 'requirements': self.requirements, **self.source}])
        self.apply('assign', 'bind-a', task_id='a', parent_id='editor', roadmap_item='labels')
        identity = self.start('a', 'editor')['identity']
        self.apply('result', 'result-a', identity=identity, evidence='returned-labels-artifact',
                   writers_released=True, summary='Catalog labels ready for review')
        return identity

    def test_review_can_return_result_for_a_scoped_retry_while_next_worker_runs(self):
        identity = self.returned_labels_for_review()
        self.assign('b', 'editor', 'src/prices')
        self.start('b', 'editor')
        self.lane('repair')
        self.assign('overlap', 'repair', 'SRC')
        finding = {'item_id': 'labels', 'criterion': 'Labels match the fixture'}
        self.apply('roadmap_unmet', 'failed-label', **finding, evidence='fixture-label-mismatch')
        self.refused('accept', identity=identity, verification='Review recorded a mismatch', evidence='label-comparison')
        self.refused('dispatch', task_id='overlap', observation=self.observation('repair'))
        self.refused('assign', task_id='retry', parent_id='repair', roadmap_item='labels')
        disposition = {'identity': identity, 'summary': 'Correct the returned labels', 'evidence': 'independent-label-review',
                       'writers_released': True}
        self.refused('return', **disposition)
        self.apply('return', 'return-invalid-labels', **disposition, reason='Reviewed labels differ from the fixture')
        self.reopen()
        tasks = self.store.status()['tasks']
        self.assertEqual((tasks['a']['phase'], tasks['b']['phase']), ('returned', 'running'))
        self.assertEqual(tasks['a']['receipts']['return']['reason'], 'Reviewed labels differ from the fixture')
        self.apply('withdraw', 'discard-overlap', task_id='overlap', reason='Use the bounded repair task')
        self.apply('assign', 'bind-retry', task_id='retry', parent_id='repair', roadmap_item='labels')
        repaired = self.start('retry', 'repair')
        self.assertEqual(repaired['roadmap_item'], 'labels')
        self.assertNotEqual(identity['nonce'], repaired['identity']['nonce'])
        self.apply('result', 'result-retry', identity=repaired['identity'], evidence='corrected-labels-artifact',
                   writers_released=True, summary='Corrected the label spelling')
        self.refused('accept', identity=repaired['identity'], verification='Await fixture recheck', evidence='read-correction')
        self.apply('roadmap_probe', 'checked-correction', **finding, outcome='met', evidence='corrected-fixture-comparison')
        self.apply('accept', 'accepted-correction', identity=repaired['identity'], verification='Fixture labels now match',
                   evidence='verified-corrected-labels')
        tasks = self.store.status()['tasks']
        self.assertEqual((tasks['a']['phase'], tasks['b']['phase'], tasks['retry']['phase']),
                         ('returned', 'running', 'accepted'))

    def test_finish_preserves_explicit_remainder_after_every_registered_item_passes(self):
        identity = self.returned_labels_for_review()
        self.apply('accept', 'accepted-a', identity=identity, verification='Fixture labels match',
                   evidence='checked-labels')
        self.assertEqual(self.store.poll()['roadmap']['coverage'], {'total': 1, 'accepted': 1, 'remaining': 0})
        self.archive_checkpoint('chief')
        closure = {'summary': 'All registered labels verified', 'evidence': 'reviewed-run-journal'}
        remainder = {'remaining': 'The export still needs an independent read',
                     'next_action': 'Open the published fixture export and compare its labels'}
        for key, value in remainder.items():
            self.refused('finish', **closure, **{key: value})
        completion = self.apply('finish', 'close', **closure, **remainder)['completion']
        terminal = self.fresh_cli_next()
        self.assertEqual(terminal['completion'], completion)
        self.assertEqual((terminal['goal_status'], terminal['actions']), ('in_progress', []))
        self.assertEqual(terminal['roadmap']['coverage'], {'total': 1, 'accepted': 1, 'remaining': 0})
        for projection in (completion, terminal['roadmap']):
            self.assertEqual(projection['goal_status'], 'in_progress')
            self.assertEqual({key: projection[key] for key in remainder}, remainder)

    def test_temporary_tab_rebind_cannot_clear_the_original_unknown_dispatch(self):
        self.apply('parent', 'add-editor', parent_id='editor', mode='work', role='worker', owner_instruction={'work': True, 'speed': 'ultrafast'})
        snapshot = self.observation('editor')
        del snapshot['url']
        config = {key: value for key, value in snapshot.items() if key != 'checked_at'}
        self.apply('configure', 'temporary-tab', parent_id='editor', **config)
        packet = self.assign('a', 'editor', 'src/labels')
        self.apply('dispatch', 'original-send', task_id='a', observation=snapshot)
        self.apply('readback', 'uncertain', task_id='a', attempt_id='original-send', outcome='unknown',
                   evidence='original-surface-timeout')
        self.reopen()
        unrelated = 'https://chatgpt.com/c/unrelated-fixture'
        self.refused('configure', parent_id='editor', **config, url=unrelated)
        self.refused('readback', task_id='a', attempt_id='original-send', outcome='absent',
                     evidence='read-unrelated-empty-conversation', surface_ref=snapshot['surface_ref'], url=unrelated)
        self.refused('dispatch', task_id='a', observation={**snapshot, 'url': unrelated})
        self.refused('dispatch', task_id='a', observation=snapshot)
        self.assertEqual(self.store.status()['tasks']['a']['phase'], 'dispatch_unknown')
        actions = self.store.next('editor')['actions']
        self.assertIn(('reconcile_original_send', 'original-send'), [(r['action'], r.get('attempt_id')) for r in actions])
        actual = 'https://chatgpt.com/c/observed-original-fixture'
        self.apply('readback', 'recover-delivery', task_id='a', attempt_id='original-send', outcome='delivered',
                   evidence='matched-original-task-and-visible-turns', surface_ref=snapshot['surface_ref'], url=actual,
                   packet_sha256=packet['packet_sha256'], user_ref='original-user', assistant_ref='original-reply')
        self.assertEqual(self.store.status()['parents']['editor']['url'], actual)
        self.assertEqual([row['event_id'] for row in self.store.history() if row['kind'] == 'dispatch'], ['original-send'])
