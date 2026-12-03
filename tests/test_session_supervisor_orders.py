from datetime import timedelta

import pytest

from agent_os.session_orchestration.store import RunStore
import test_session_orchestration as legacy
import test_session_execution as execution


@pytest.fixture
def case():
    run = legacy.Coordination()
    run.setUp()
    run.lane(parent='first')
    run.lane(parent='other')
    run.event('configure', {'parent_id':'first','mode':'work','url':'https://chatgpt.com/c/catalog','surface_ref':'tab-first','observed':{'model':'GPT-6.2 Sol','effort':'Medium','speed':'Ultrafast'},'capabilities':{'native_children':'supported','child_model':'supported','child_effort':'supported'},'evidence':'Read the parent at this original URL.'})
    run.task(parent='first', task='job')
    run.task(parent='other', task='other-job', write_scope=['src/zones'])
    try:
        yield run
    finally:
        run.doCleanups()


def issue(case, action='stop', **kw):
    data = dict(identity=case.store.packet('job')['identity'], issuer='chief', action=action,
                target=dict(url='https://chatgpt.com/c/catalog', surface_ref='tab-first', document_ref='same-document', turn_ref='same-response'),
                operations=['import-7'], evidence='Owner authorized the Chief to stop this specific import.')
    return case.event('supervisor_order', {**data, **kw}, 'control-1')


def effect(case, key='click1', **kw):
    data = dict(order_id='control-1', identity=case.store.packet('job')['identity'], effect='stop',
                target=dict(url='https://chatgpt.com/c/catalog', surface_ref='tab-first',
                            document_ref='same-document', turn_ref='same-response'),
                evidence='Original bound response exposes the Stop control before this action.')
    return case.event('supervisor_order_effect', {**data, **kw}, key)


def report(case, outcome, released, status, **kw):
    return case.event('supervisor_order_readback', dict(order_id='control-1', identity=case.store.packet('job')['identity'],
                      outcome=outcome, writers_released=released, operations=[
                          dict(operation_id='import-7', status=status, evidence='Read the original import operation.')],
                      evidence='Scoped owner readback for the original import and writer.', **kw))


def action(case):
    return next(r['action'] for r in case.store.next()['actions'] if r.get('order_id') == 'control-1')


def test_time_budget_reopen_unknown_and_independent_scope(case):
    first = issue(case)
    assert first['external_attempt_once']
    assert not issue(case)['external_attempt_once']
    case.now += timedelta(seconds=120)
    assert action(case) == 'report_supervisor_order'
    case.now += timedelta(seconds=60)
    assert action(case) == 'report_supervisor_order_status'
    report(case, 'unknown', False, 'unknown', checkpoint_ref='Private control checkpoint at deadline')
    case.store = RunStore(case.root, 'integrate', clock=lambda: case.now)
    assert action(case) == 'reconcile_supervisor_order'
    with pytest.raises(ValueError, match='scope_held'):
        case.event('dispatch', {'task_id': 'job'})
    other = case.store.packet('other-job')
    case.sent(other)
    assert case.store.status()['tasks']['other-job']['phase'] == 'dispatched'
    report(case, 'stopped', True, 'completed', checkpoint_ref='Verified original writer release after deadline')
    assert case.store.status()['supervisor_orders']['control-1']['resolved']


def test_pending_report_does_not_truncate_async_stop_and_confirmation(case):
    issue(case)
    case.now += timedelta(seconds=90)
    assert effect(case)['external_attempt_once']
    click_at = case.now
    case.now += timedelta(seconds=91)
    report(case, 'pending', False, 'running')
    case.now += timedelta(seconds=26, milliseconds=820)
    prior = dict(attempt_id='click1', performed_at=click_at.isoformat(), observed_at=case.now.isoformat(),
                 generation='generating', stop_available=True, evidence='Same actual response continued generating.')
    assert effect(case, 'click2', previous_stop=prior)['external_attempt_once']
    second_at = case.now
    case.now += timedelta(milliseconds=825)
    pending = next(r for r in case.store.next()['actions'] if r.get('order_id') == 'control-1')
    assert pending['action'] == 'reconcile_supervisor_order'
    assert pending['stop_confirmation_check_at'] == (second_at + timedelta(seconds=60)).isoformat()
    assert not case.store.status()['supervisor_orders']['control-1']['resolved']
    with pytest.raises(ValueError, match='already_issued'):
        effect(case, 'click3', previous_stop=prior)
    case.now += timedelta(seconds=65)
    report(case, 'stopped', True, 'completed', checkpoint_ref='Original response confirmed stopped in same document')


def test_permitted_second_stop_is_once_and_requires_same_original(case):
    issue(case)
    effect(case)
    clicked = case.now
    case.now += timedelta(seconds=61)
    prior = dict(attempt_id='unrelated', performed_at=clicked.isoformat(), observed_at=case.now.isoformat(),
                 generation='generating', stop_available=True, evidence='Second view of same generating response.')
    with pytest.raises(ValueError, match='second_stop_evidence'):
        effect(case, 'click2', previous_stop=prior)
    prior['attempt_id'] = 'click1'
    assert effect(case, 'click2', previous_stop=prior)['external_attempt_once']
    assert not effect(case, 'click2', previous_stop=prior)['external_attempt_once']
    with pytest.raises(ValueError, match='already_issued'):
        effect(case, 'click3', previous_stop=prior)


def test_restart_requires_original_quiescence_and_bound_receipt(case):
    with pytest.raises(ValueError, match='authority'):
        issue(case, issuer='other')
    issue(case, action='restart')
    with pytest.raises(ValueError, match='before_quiescence'):
        effect(case, 'restart-1', effect='restart')
    with pytest.raises(ValueError, match='quiesce_proof'):
        report(case, 'quiesced', True, 'unknown', checkpoint_ref='Saved checkpoint for existing import')
    report(case, 'quiesced', True, 'completed', checkpoint_ref='Saved checkpoint for existing import')
    effect(case, 'restart-1', effect='restart')
    report(case, 'restarted', True, 'completed', restart_ref='Read back the exact restored session and checkpoint')

def test_child_control_preserves_actual_native_owner_and_writer_state():
    run = execution.SessionExecution()
    run.setUp()
    try:
        identity = run.task('native-task', ['src/primary'])['identity']
        run.start_task('native-task')
        child = run.apply('child_plan', 'native-plan', identity=identity, path='/root/verified',
                          objective='Check the assigned target', write_scope=['src/primary'])['child_id']
        run.apply('child_readback', 'native-started', child_id=child, operation_id='native-plan',
                  provider_id='/root/verified', outcome='confirmed', activity='running',
                  evidence='Original roster confirms the real provider handle is active.')
        run.apply('supervisor_order', 'order', identity=identity, issuer='lane', child_id=child,
                  action='restart', operations=[], evidence='Parent asks its own direct child to checkpoint.')
        binding = dict(order_id='order', identity=identity, child_id=child)
        with pytest.raises(ValueError):
            run.apply('supervisor_order_effect', **binding, effect='checkpoint',
                      target=dict(url='https://chatgpt.com/c/other', surface_ref='wrong', document_ref='doc', turn_ref='r'),
                      evidence='Different browser surface has a button.')
        with pytest.raises(ValueError, match='quiesce_proof'):
            run.apply('supervisor_order_readback', **binding, outcome='quiesced', operations=[], writers_released=True,
                      checkpoint_ref='Claimed checkpoint', evidence='Manual assertion while native writer still runs.')
        row = run.store.status()['children'][child]
        assert row['status'] == 'bound' and row['activity'] == 'running'
    finally:
        run.doCleanups()

def test_old_order_cannot_act_on_replaced_response_or_withdrawn_task(case):
    issue(case)
    with pytest.raises(ValueError, match='response_changed'):
        effect(case, visible_turn_ref='a-new-response')
    case.event('withdraw', {'task_id': 'job', 'reason': 'Original planned episode was withdrawn by its owner.'})
    with pytest.raises(ValueError, match='target_closed'):
        effect(case)
    report(case, 'unknown', False, 'unknown')
    assert action(case) == 'reconcile_supervisor_order'
