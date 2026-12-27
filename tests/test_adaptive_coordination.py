"""Synthetic provider observations against the shipping event journal."""
from datetime import timedelta

import pytest
import test_session_pipeline_acceptance as pipeline

from agent_os.work_module import verified


@pytest.fixture
def team():
    fixture = pipeline.SessionJournalFixture()
    fixture.setUp()
    try:
        fixture.lane('one')
        yield fixture
    finally:
        fixture.doCleanups()


def item(team, key, path=None, after=()):
    return dict(item_id=key, objective='Deliver ' + key, criteria=['Matches fixture'],
                dependencies=list(after), write_scope=[path or 'src/' + key],
                requirements=team.requirements, **team.source)


def plan(team, *items):
    return team.apply('roadmap', 'backlog', items=list(items))['continuation']['capacity']


def read(team):
    return team.store.next()['capacity']


def bind(team, key, lane='one'):
    team.apply('assign', 'bind-' + key, task_id=key, parent_id=lane, roadmap_item=key)


def personal(team, lane):
    team.apply('ctq_configure', 'queue-' + lane, queue_id='q-' + lane, parent_id=lane)


def test_rebalance_is_advice_until_confirmed_move(team):
    team.lane('two')
    for lane in ('one', 'two'):
        personal(team, lane)
    plan(team, item(team, 'a'), item(team, 'b'), item(team, 'c', after=['a']))
    team.apply('ctq_enqueue', 'fill', queue_id='q-one', items=['a', 'b', 'c'])
    journal = team.store.history()
    advice = read(team)
    assert advice['decision'] == 'REDISTRIBUTE'
    assert advice['move_candidate'] == dict(item_id='b', from_queue='q-one', to_queue='q-two')
    assert advice['blocked']['c'] == 'roadmap_dependency_pending'
    assert advice == team.store.poll()['capacity']
    assert 'capacity' not in team.store.next('two')
    assert team.store.history() == journal
    team.apply('ctq_move', 'shift', item_id='b', queue_id='q-two')
    assert read(team)['reuse'] == {'one': 'a', 'two': 'b'}
    team.apply('ctq_pause', 'pause', reason='Pause the current project')
    assert read(team)['decision'] == 'HOLD' and not read(team)['reuse']


def test_demand_excludes_shared_scope_and_pending_consumer(team):
    plan(team, item(team, 'a'), item(team, 'b', 'SRC/A/lib'), item(team, 'c', after=['a']))
    bind(team, 'a')
    team.start('a', 'one')
    view = read(team)
    assert not view['independent_waiting']
    assert set(view['blocked']) == {'b', 'c'}
    assert view['trial_delta'] == 0


def test_growth_only_for_disjoint_work_after_reuse(team):
    advice = plan(team, item(team, 'a'), item(team, 'b'))
    assert advice['decision'] == 'REUSE'
    bind(team, 'a')
    team.start('a', 'one')
    advice = read(team)
    assert advice['trial_delta'] == 1 and advice['independent_waiting'] == ['b']
    team.lane('two')
    assert read(team)['reuse'] == {'two': 'b'}


def test_unknown_attempt_blocks_resize_but_preserves_independent_branch(team):
    plan(team, item(team, 'a'), item(team, 'b'))
    bind(team, 'a')
    team.apply('dispatch', 'send-a', task_id='a', observation=team.observation('one'))
    assert read(team)['uncertain_tasks'] == ['a']
    assert read(team)['trial_delta'] == 0
    team.lane('two')
    assert read(team)['reuse'] == {'two': 'b'}


def test_review_arrivals_and_release_recompute_in_same_receipt(team):
    team.lane('two')
    plan(team, item(team, 'a'), item(team, 'b'), item(team, 'c', after=['a']))
    packets = {}
    for key, lane in [('a', 'one'), ('b', 'two')]:
        bind(team, key, lane)
        packets[key] = team.start(key, lane)
    for key in ('a', 'b'):
        receipt = team.apply('result', 'result-' + key, identity=packets[key]['identity'],
                             evidence='worker-returned-' + key, writers_released=True, summary='Ready for review')
        team.now += timedelta(seconds=7)
    cap = receipt['continuation']['capacity']
    assert cap['decision'] == 'RELIEVE_REVIEW' and cap['trial_delta'] == 0
    assert cap['recent_results'] == 2 and cap['oldest_review_seconds'] == 7
    assert cap['review_tasks'] == ['a', 'b'] and 'c' in cap['blocked']
    team.apply('accept', 'accept-a', identity=packets['a']['identity'], evidence='worker-returned-a',
               verification='Compared the result with the independent fixture')
    assert read(team)['recent_acceptances'] == 1
    assert list(read(team)['reuse'].values()) == ['c']


def test_reduction_requires_idle_evidence_and_no_outstanding_work_for_slot(team):
    team.lane('two')
    personal(team, 'two')
    plan(team, item(team, 'a'))
    bind(team, 'a')
    team.start('a', 'one')
    assert read(team)['trial_delta'] == 0
    for status in ('UNKNOWN', 'IDLE'):
        team.apply('ctq_availability', 'observe-' + status, parent_id='two', queue_id='q-two',
                   status=status, evidence='Latest observation of second worker')
        assert read(team)['trial_delta'] == (-1 if status == 'IDLE' else 0)
    assert read(team)['idle_observations'] == ['two']
    assert read(team)['reserved_workers'] == ['one']


def test_work_carries_transition_rule():
    _, files = verified()
    assert b'## Adaptive staffing' in files['SKILL.md']
    assert b'A reread is not a transition' in files['SKILL.md']


def test_personal_observation_applies_to_shared_board_and_expires_on_use(team):
    personal(team, 'one')
    plan(team, item(team, 'a'))
    team.apply('ctq_availability', 'lost', parent_id='one', queue_id='q-one',
               status='UNKNOWN', evidence='Lost session observation')
    assert not read(team)['reuse'] and read(team)['decision'] == 'RECONCILE'
    team.apply('ctq_availability', 'idle', parent_id='one', queue_id='q-one',
               status='IDLE', evidence='Worker returned on original surface')
    assert read(team)['reuse'] == {'one': 'a'}
    bind(team, 'a')
    packet = team.start('a', 'one')
    proof = dict(identity=packet['identity'], evidence='worker-returned-a')
    team.apply('result', 'result-a', **proof, writers_released=True, summary='Ready for review')
    team.apply('accept', 'accept-a', **proof, verification='Compared against the independent fixture')
    assert not read(team)['idle_observations']
    assert read(team)['trial_delta'] == 0
