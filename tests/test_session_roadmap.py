"""Host-neutral execution-frontier and reducer boundaries, independent of any provider UI."""

import unittest
from copy import deepcopy

from agent_os.session_orchestration import model
from agent_os.session_orchestration.roadmap import (
    MAX_ITEMS,
    bind_roadmap_assignment,
    roadmap_accept,
    roadmap_event,
    roadmap_ready,
    roadmap_view,
)


class Roadmap(unittest.TestCase):
    at = '2031-05-01T12:00:00Z'

    def setUp(self):
        self.state = model.init('run', {'chief_id': 'chief', 'objective': 'Release the checked edition',
                                        'protocol_version': 2}, self.at)

    def item(self, key, **extra):
        return {'item_id': key, 'objective': 'Complete ' + key, 'criteria': ['Fixture matches'],
                'dependencies': [], 'write_scope': ['src/' + key], 'requirements': {}, **extra}

    def event(self, kind, **data):
        roadmap_event(self.state, kind, data, {'event_id': 'example', 'at': self.at})

    def plan(self, *items):
        self.event('roadmap', items=list(items))

    def lane(self, key, *, mode='work', role='worker', **capabilities):
        model.new_parent(self.state, {'parent_id': key, 'role': role, 'mode': mode}, self.at)
        observed = {'model': '6 Pro'} if mode == 'chat_pro' else {'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Ultrafast'}
        model.configure(self.state, {'parent_id': key, 'surface_ref': 'surface-' + key, 'mode': mode,
                                     'observed': observed, 'capabilities': capabilities, 'evidence': 'read-controls'}, self.at)

    def assign(self, item, lane='worker', task_id=None, **extra):
        key = task_id or 'task-' + item
        model.assign(self.state, {'roadmap_item': item, 'parent_id': lane, 'task_id': key, **extra},
                     {'at': self.at, 'token': 'nonce-' + key})
        return self.state['tasks'][key]

    def view(self):
        return roadmap_view(self.state, self.at)

    def actions(self, kind):
        return [(a['item_id'], a.get('parent_id')) for a in self.view()['actions'] if a['action'] == kind]

    def test_append_validates_whole_bounded_dag_without_altering_prior_plan(self):
        self.plan(self.item('source', source_ref='Atlas work 17'))
        old = deepcopy(self.state)
        for batch in ([self.item('a', dependencies=['b']), self.item('b', dependencies=['a'])],
                      [self.item('a', dependencies=['absent'])], [self.item('source')],
                      [self.item('empty', criteria=[])], [self.item('invalid', mode='shell')],
                      [self.item('invalid', base='not-a-commit')], [self.item('review', role='supervisor')],
                      [self.item(str(i)) for i in range(MAX_ITEMS)]):
            with self.subTest(batch=batch[0]['item_id']), self.assertRaises(ValueError):
                self.plan(*batch)
            self.assertEqual(self.state, old)
        self.plan(self.item('ship', dependencies=['review']), self.item('review', dependencies=['source']))
        view = self.view()
        self.assertEqual(view['items']['ship']['dependencies_pending'], ['review'])
        self.assertEqual(view['items']['source']['source_ref'], 'Atlas work 17')
        self.assertEqual(view['goal_status'], 'blocked')

    def test_ready_frontier_before_lookahead_uses_capabilities_and_critical_path(self):
        self.lane('generic')
        self.lane('linux', linux='supported')
        self.lane('reviewer', mode='chat_pro', role='supervisor')
        self.plan(self.item('first'), self.item('build', requirements={'capabilities': ['linux']}),
                  self.item('second', dependencies=['first']), self.item('last', dependencies=['second']),
                  self.item('read', mode='chat_pro', role='supervisor', write_scope=[]),
                  self.item('screen', requirements={'capabilities': ['cloud_browser']}), self.item('extra'))
        view = self.view()
        self.assertEqual(self.actions('assign_roadmap_item'), [('first', 'generic'), ('build', 'linux'), ('read', 'reviewer')])
        self.assertTrue(self.actions('prepare_next'))
        kinds = [a['action'] for a in view['actions']]
        self.assertLess(max(i for i, k in enumerate(kinds) if k == 'assign_roadmap_item'), kinds.index('prepare_next'))
        self.assertEqual(view['items']['screen']['status'], 'await_executor')
        self.assertEqual(view['items']['screen']['requirements']['capabilities'], ['cloud_browser'])
        self.assertEqual(self.state['tasks'], {})
        self.assertEqual(self.view(), view)

    def test_priority_keeps_three_capable_lanes_busy_without_moving_committed_packets(self):
        self.lane('lane-0', linux='supported', child_model='supported')
        self.lane('lane-1', linux='supported', cloud_browser='supported')
        self.lane('lane-2', cloud_browser='supported')
        self.plan(self.item('a', priority=30, requirements={'capabilities': ['linux']}),
                  self.item('b', priority=20, requirements={'capabilities': ['child_model']}),
                  self.item('c', priority=10, requirements={'capabilities': ['cloud_browser']}))
        self.assertEqual(self.actions('assign_roadmap_item'), [('a', 'lane-1'), ('b', 'lane-0'), ('c', 'lane-2')])
        fixed = self.assign('a', lane='lane-0')
        for phase in ('planned', 'dispatch_unknown', 'go_unknown', 'running'):
            fixed['phase'] = phase
            self.assertEqual(self.actions('assign_roadmap_item'), [('c', 'lane-1')])
            self.assertEqual(fixed['parent_id'], 'lane-0')
            self.assertNotIn('b', [item for item, lane in self.actions('assign_roadmap_item')])

    def test_two_busy_lanes_prepare_both_successors_without_moving_bound_packets(self):
        self.lane('a-special', cloud_browser='supported')
        self.lane('b-general')
        self.plan(self.item('current-a'), self.item('current-b'), self.item('generic', priority=30),
                  self.item('browser', priority=10, requirements={'capabilities': ['cloud_browser']}))
        active = self.assign('current-a', lane='a-special')
        active['phase'] = 'running'
        uncertain = self.assign('current-b', lane='b-general')
        uncertain.update(phase='go_unknown', go_attempt_id='original-go')
        original = deepcopy(self.state)
        self.assertEqual(dict(self.actions('prepare_next')), {'generic': 'b-general', 'browser': 'a-special'})
        self.assertFalse(self.actions('assign_roadmap_item'))
        self.assertEqual(self.state, original)
        bound = self.assign('generic', lane='a-special')
        packet = model.assignment(self.state, bound['task_id'])
        followups = [a for a in self.view()['actions'] if a['action'] == 'prepare_next']
        self.assertEqual([(a['item_id'], a['parent_id'], a['task_id']) for a in followups],
                         [('generic', 'a-special', bound['task_id'])])
        self.assertEqual(model.assignment(self.state, bound['task_id']), packet)
        self.assertEqual(uncertain['go_attempt_id'], 'original-go')

    def test_lookahead_follows_opening_branch_instead_of_transitively_blocked_priority(self):
        self.lane('worker')
        self.plan(self.item('inflight'), self.item('good', dependencies=['inflight']), self.item('input'),
                  self.item('middle', dependencies=['input']), self.item('stranded', priority=90, dependencies=['middle']))
        self.event('roadmap_block', item_id='input', owner='source-owner', reason='Source offline',
                   next_action='Reopen source when available', evidence='source-owner-offline')
        current = self.assign('inflight')
        current['phase'] = 'running'
        before = deepcopy(self.state)
        hints = [a for a in self.view()['actions'] if a['action'] == 'prepare_next']
        self.assertEqual([(a['item_id'], a['parent_id'], a['dependencies_pending']) for a in hints],
                         [('good', 'worker', ['inflight'])])
        self.assertEqual(self.state, before)
        current.update(phase='result', receipts={'result': {'writers_released': True}})
        self.assertFalse(self.actions('assign_roadmap_item'))
        current['phase'] = 'accepted'
        self.assertEqual(self.actions('assign_roadmap_item'), [('good', 'worker')])
        self.assertEqual(self.state['roadmap']['blockers'], before['roadmap']['blockers'])

    def test_running_release_review_accept_and_retry_have_distinct_frontiers(self):
        self.lane('worker')
        self.plan(self.item('origin'), self.item('independent'), self.item('consumer', dependencies=['origin']),
                  self.item('overlap', write_scope=['SRC/ORIGIN/labels']))
        a = self.assign('origin', task_id='origin-rejected')
        a['phase'] = 'returned'
        a = self.assign('origin', task_id='origin-final')
        for phase in ('dispatch_unknown', 'go_unknown', 'go_delivered', 'running'):
            a['phase'] = phase
            self.assertFalse(self.actions('assign_roadmap_item'))
            self.assertEqual(self.actions('prepare_next'), [('independent', 'worker')])
        b = self.assign('independent')
        self.assertEqual(self.view()['actions'][0]['task_id'], b['task_id'])
        a['phase'] = 'result'
        a['receipts']['result'] = {'writers_released': True}
        self.assertEqual(self.view()['items']['overlap']['scope_task_ids'], ['origin-final'])
        self.assertEqual(self.view()['items']['consumer']['dependencies_pending'], ['origin'])
        model.ready(self.state, b, self.at)
        with self.assertRaisesRegex(ValueError, 'roadmap_dependency_pending'):
            self.assign('consumer')
        self.state['children']['ch'] = {'task_id': a['task_id'], 'status': 'bound'}
        with self.assertRaisesRegex(ValueError, 'parent_busy'):
            model.ready(self.state, b, self.at)
        self.state['children']['ch']['status'] = 'released'
        a['phase'] = 'accepted'
        c = self.assign('consumer')
        self.assertEqual(c['dependencies'], ['origin-final'])
        self.assertEqual(self.view()['coverage'], {'total': 4, 'accepted': 1, 'remaining': 3})
        with self.assertRaisesRegex(ValueError, 'roadmap_dependency_mismatch'):
            roadmap_ready(self.state, {**c, 'dependencies': ['origin-rejected']})
        with self.assertRaisesRegex(ValueError, 'already_assigned'):
            self.assign('origin', task_id='repeat')

    def test_input_recovery_is_owned_independent_and_only_releases_its_own_hold(self):
        self.lane('worker', linux='supported')
        self.plan(self.item('target'), self.item('input'), self.item('other'), self.item('consumer', dependencies=['target']))
        data = {'item_id': 'target', 'reason': 'Input edition unavailable', 'owner': 'source-owner',
                'next_action': 'Return the authorized fixture', 'evidence': 'owner-receipt'}
        with self.assertRaisesRegex(ValueError, 'cycle'):
            self.event('roadmap_block', **data, recovery_item='consumer')
        self.event('roadmap_block', **data, recovery_item='input')
        with self.assertRaisesRegex(ValueError, 'cycle'):
            self.event('roadmap_block', **{**data, 'item_id': 'input'}, recovery_item='target')
        self.assertEqual(self.actions('assign_roadmap_item'), [('input', 'worker')])
        self.assertEqual(self.view()['items']['target']['blocker']['owner'], 'source-owner')
        self.assertEqual(self.actions('prepare_next'), [('other', 'worker')])
        recovery = self.assign('input')
        recovery.update(phase='result', receipts={'result': {'writers_released': True}})
        with self.assertRaisesRegex(ValueError, 'recovery_pending'):
            self.event('roadmap_unblock', item_id='target', evidence='received-input')
        self.assertEqual(self.actions('assign_roadmap_item'), [('other', 'worker')])
        recovery['phase'] = 'accepted'
        self.assertEqual(self.view()['items']['target']['status'], 'blocked')
        for stale in ('UNKNOWN', 'owner-receipt'):
            with self.assertRaises(ValueError):
                self.event('roadmap_unblock', item_id='target', evidence=stale)
        self.event('roadmap_unblock', item_id='target', evidence='verified-input-edition')
        self.assertEqual(self.actions('assign_roadmap_item'), [('target', 'worker')])

    def test_criterion_observations_retain_independent_start_and_explicit_hold(self):
        self.lane('worker')
        self.plan(self.item('target'), self.item('other'))
        task = self.assign('target')
        task.update(phase='result', receipts={'result': {'writers_released': True}})
        data = {'item_id': 'target', 'criterion': 'Fixture matches'}
        self.event('roadmap_unmet', **data, evidence='test-run-a')
        with self.assertRaisesRegex(ValueError, 'duplicate_criterion_evidence'):
            self.event('roadmap_unmet', **data, evidence='test-run-a')
        self.event('roadmap_unmet', **data, evidence='test-run-b')
        self.assertEqual(self.actions('review_approach'), [('target', None)])
        with self.assertRaisesRegex(ValueError, 'approach_probe_details_required'):
            self.event('roadmap_probe', **data, outcome='met', evidence='unexplained-repeat')
        with self.assertRaisesRegex(ValueError, 'criterion_unmet'):
            roadmap_accept(self.state, task)
        self.event('roadmap_block', item_id='target', owner='chief', reason='Origin read unknown',
                   next_action='Reconcile the original read', evidence='unknown-source-op-9')
        self.event('roadmap_probe', **data, mechanism='Independent fixture reader', prediction='Labels are ordered',
                   exit_condition='Rows exactly equal fixed reference', outcome='met', evidence='new-reader-fixture')
        with self.assertRaisesRegex(ValueError, 'item_blocked'):
            roadmap_accept(self.state, task)
        self.assertEqual(self.actions('assign_roadmap_item'), [('other', 'worker')])
        self.assertEqual(self.view()['coverage']['accepted'], 0)

    def test_single_observation_can_be_rechecked_on_its_original_criterion(self):
        self.plan(self.item('output'))
        self.lane('worker')
        task = self.assign('output', requirements={})
        data = {'item_id': 'output', 'criterion': 'Fixture matches'}
        self.event('roadmap_unmet', **data, evidence='off-by-one-on-last-row')
        self.event('roadmap_probe', **data, outcome='met', evidence='fixture-read-after-correction')
        roadmap_accept(self.state, task)
        self.assertFalse(self.actions('review_approach'))
        self.assertEqual(self.view()['coverage']['accepted'], 0)

    def test_missing_source_supplied_at_binding_cannot_replace_specification(self):
        self.lane('worker')
        self.lane('reader', mode='chat_pro', role='supervisor')
        self.plan(self.item('source', requirements={'source': ['base', 'worktree']}, base='1' * 40), self.item('other'))
        self.assertEqual(self.view()['items']['source']['missing_source'], ['worktree'])
        self.assertEqual(self.actions('bind_source_inputs'), [('source', None)])
        self.assertEqual(self.actions('assign_roadmap_item'), [('other', 'worker')])
        linked = {'parent_id': 'worker', 'roadmap_item': 'source', 'task_id': 'work'}
        for changes in ({}, {'worktree': 'tree', 'base': '2' * 40}, {'worktree': 'tree', 'criteria': []},
                        {'worktree': 'tree', 'parent_id': 'reader'}, {'worktree': 'tree', 'dependencies': ['other']}):
            with self.assertRaises(ValueError):
                bind_roadmap_assignment(self.state, {**linked, **changes})
        task = self.assign('source', worktree='tree')
        self.assertEqual(self.view()['items']['source']['missing_source'], [])
        task['phase'] = 'withdrawn'
        self.assertEqual(self.view()['items']['source']['missing_source'], ['worktree'])

    def test_chief_can_obtain_missing_source_while_predecessor_is_still_running(self):
        self.lane('worker', linux='supported')
        self.plan(self.item('a'), self.item('b', dependencies=['a'],
                                            requirements={'capabilities': ['linux'], 'source': ['base']}))
        a = self.assign('a')
        a['phase'] = 'running'
        view = self.view()
        self.assertEqual(view['items']['b']['status'], 'waiting_dependencies')
        self.assertEqual(view['actions'], [{'action': 'bind_source_inputs', 'item_id': 'b', 'owner': 'chief',
                                             'source': ['base'], 'dependencies_pending': ['a']}])
        with self.assertRaisesRegex(ValueError, 'roadmap_dependency_pending'):
            self.assign('b', base='d' * 40)
        a['phase'] = 'accepted'
        with self.assertRaisesRegex(ValueError, 'roadmap_source_input_required'):
            self.assign('b')
        b = self.assign('b', base='d' * 40)
        self.assertEqual(b['dependencies'], [a['task_id']])
        model.ready(self.state, b, self.at)

    def test_completed_session_does_not_invent_goal_coverage(self):
        self.assertEqual(self.view()['goal_status'], 'UNKNOWN')
        self.plan(self.item('release'))
        self.lane('worker')
        assigned = self.assign('release')
        assigned['phase'] = 'returned'
        self.state['rotation']['phase'] = 'completed'
        self.assertEqual(self.view()['goal_status'], 'in_progress')
        self.assertEqual(self.view()['actions'], [])
        assigned['phase'] = 'accepted'
        view = self.view()
        self.assertEqual(view['goal_status'], 'accepted')
        self.assertEqual(view['coverage'], {'total': 1, 'accepted': 1, 'remaining': 0})
