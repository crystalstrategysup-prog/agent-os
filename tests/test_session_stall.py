"""Drive the public journal and replay boundary with a simulated external observer."""
import hashlib
import json
from datetime import UTC, datetime, timedelta

import pytest

from agent_os.handoff_store import encoded
from agent_os.safeio import digest
from agent_os.session_orchestration.store import RunStore


class Observer:
    def __init__(self, root):
        self.root = root
        self.now = datetime(2030, 1, 1, tzinfo=UTC)
        self.open()
        self.store.create({'event_id': 'init', 'chief_id': 'lead', 'objective': 'Observe two independent tasks'})
        self.binding = {'url': 'https://chatgpt.com/c/catalog', 'surface_ref': 'tab-2', 'document_ref': 'doc-1',
                            'turn_ref': 'reply-2'}
        self.policy = {'stop': 'authorized', 'continuation': 'authorized', 'notification': 'report_deviations',
                           'evidence': 'Original scoped owner instruction'}
        self.message = 'Continue checking the catalog from checkpoint 4, retaining the original import attempt.'
        self.watch = dict(recovery_id='catalog', **self.binding, policy=self.policy, observer='external-codex',
                          checkpoint='Catalog checkpoint 4', checkpoint_sha256='4' * 64,
                          continuation=self.message, operations=['original-import'])
        self.event('response_watch', self.watch)

    def open(self):
        self.store = RunStore(self.root, 'test', clock=lambda: self.now)

    def event(self, kind, data, event_id=None):
        rev = self.store.status()['revision']
        event_id = event_id or 'e-' + str(rev)
        if kind != 'response_watch':
            data = dict(recovery_id='catalog', **self.binding, details=data)
        return self.store.apply({'kind': kind, 'data': data, 'event_id': event_id, 'expected_revision': rev})

    def snapshot(self, seconds=1, **overrides):
        self.now += timedelta(seconds=seconds)
        return dict({'answer_sha256': '1' * 64, 'tools_sha256': '2' * 64, 'reasoning_sha256': 'a' * 64, 'files_sha256': 'b' * 64, 'work_cue': 'idle',
                         'stop_available': True, 'generation': 'generating', 'visible_turn_ref': 'reply-2', 'observed_at': self.now.isoformat(),
                         'evidence': 'tab observation '+self.now.isoformat()}, **overrides)

    def observe(self, seconds, **changes):
        self.event('response_observe', self.snapshot(seconds, **changes))

    def action(self):
        return [a['action'] for a in self.store.next()['actions'] if a.get('recovery_id') == 'catalog'
                and a['action'] != 'reconcile_recovery_operation']

    def stall(self):
        self.observe(0)
        self.observe(601)
        assert self.action() == ['notify_owner']
        self.event('response_notified', {'evidence': 'Owner status notification delivered'})
        assert self.action() == ['stop_response']

    def stopped(self, attempt='stop-1'):
        self.event('response_stop_readback', {'attempt_id': attempt, 'outcome': 'stopped',
                   'observation': self.snapshot(generation='stopped', stop_available=False)})

    def reconcile(self, decision):
        self.event('response_reconciled', {'evidence': 'Inspected the original import receipt', 'operations': [
            {'operation_id': 'original-import', 'status': 'unknown', 'needs_decision': decision,
                 'evidence': 'Import still unresolved at its original destination'}]})

    def resume(self):
        return self.event('response_continue', {'checkpoint_sha256': '4'*64,
                          'message_sha256': hashlib.sha256(self.message.encode()).hexdigest()}, 'resume-1')


def test_report_deviations_already_authorized_once_from_checkpoint(tmp_path):
    o = Observer(tmp_path)
    o.stall()
    assert o.event('response_stop', {}, 'stop-1')['external_attempt_once']
    o.open()
    assert o.action() == ['reconcile_original_stop']
    assert not o.event('response_stop', {}, 'stop-1')['external_attempt_once']
    with pytest.raises(ValueError):
        o.event('response_stop', {})
    o.stopped()
    with pytest.raises(ValueError):
        o.event('response_stop', {})
    with pytest.raises(ValueError):
        o.event('response_reconciled', {'evidence': 'Read original state', 'operations': []})
    o.reconcile(True)
    assert o.action() == ['await_affected_effect_decision']
    assert any(a['action'] != o.action()[0] for a in o.store.next()['actions'])
    o.reconcile(False)
    assert o.resume()['external_attempt_once']
    o.open()
    assert not o.resume()['external_attempt_once']
    assert o.action() == ['reconcile_original_continuation']
    delivered = {'attempt_id': 'resume-1', 'outcome': 'delivered', 'user_ref': 'user-3',
                     'message_sha256': hashlib.sha256(o.message.encode()).hexdigest(),
                     'evidence': 'Exact user message visible on original tab'}
    o.event('response_continue_readback', delivered)
    assert o.action() == ['observe_continuation_start']
    with pytest.raises(ValueError):
        o.event('response_continue_readback', dict(delivered, outcome='started', activity_ref='reply-2'))
    o.event('response_continue_readback', dict(delivered, outcome='started', activity_ref='new-tool-8'))
    assert o.action() == []
    work = [a for a in o.store.next()['actions'] if a['action'] == 'reconcile_recovery_operation']
    assert [a['operation_id'] for a in work] == ['original-import']
    o.event('response_reconciled', {'evidence': 'Read original completed import receipt', 'operations': [
        {'operation_id': 'original-import', 'status': 'completed', 'needs_decision': False, 'evidence': 'Verified original file'}]})
    assert not [a for a in o.store.next()['actions'] if a.get('recovery_id') == 'catalog']


@pytest.mark.parametrize('changes', [
    {'answer_sha256': '5'*64}, {'tools_sha256': '6'*64}, {'work_cue': 'active'}, {'work_cue': 'unknown'},
    {'visible_turn_ref': 'later-reply'}, {'generation': 'waiting_user'}, {'generation': 'completed'}, {'generation': 'unknown'}, {'stop_available': False},
])
def test_visible_progress_wait_completion_or_missing_evidence_protects_the_response(tmp_path, changes):
    o = Observer(tmp_path)
    o.observe(0)
    o.observe(620, **changes)
    assert 'notify_owner' not in o.action()
    with pytest.raises(ValueError):
        o.event('response_stop', {})


@pytest.mark.parametrize('reason', ['approval_required', 'human_required', 'uncovered', 'revoked', 'authority_change'])
def test_only_the_affected_step_waits_for_authority(tmp_path, reason):
    o = Observer(tmp_path)
    o.stall()
    o.event('response_policy', dict(o.policy, stop=reason))
    assert o.action() == ['await_stop_authority']
    with pytest.raises(ValueError):
        o.event('response_stop', {})
    o.event('response_policy', dict(o.policy, continuation=reason))
    o.event('response_stop', {}, 'stop-1')
    o.stopped()
    o.reconcile(False)
    assert o.action() == ['await_continuation_authority']
    with pytest.raises(ValueError):
        o.resume()


def test_two_stops_only_with_new_same_document_readback_after_one_minute(tmp_path):
    o = Observer(tmp_path)
    o.observe(0)
    o.observe(300)
    assert o.action() == ['observe_response']
    o.observe(1)
    o.event('response_notified', {'evidence': 'Owner status notification delivered'})
    o.event('response_stop', {}, 'stop-1')
    wrong = {'attempt_id': 'stop-1', 'outcome': 'still_generating', 'observation': o.snapshot(1)}
    o.binding['document_ref'] = 'new-navigation'
    with pytest.raises(ValueError):
        o.event('response_stop_readback', wrong)
    o.binding['document_ref'] = 'doc-1'
    o.event('response_stop_readback', wrong)
    o.observe(58)
    with pytest.raises(ValueError):
        o.event('response_stop', {})
    o.observe(1)
    assert o.event('response_stop', {}, 'stop-2')['external_attempt_once']
    original_second = o.now
    o.event('response_stop_readback', {'attempt_id': 'stop-2', 'outcome': 'still_generating', 'observation': o.snapshot()})
    row = next(a for a in o.store.next()['actions'] if a.get('recovery_id') == 'catalog')
    assert datetime.fromisoformat(row['next_check_at']) == original_second + timedelta(seconds=60)
    o.observe(87)
    with pytest.raises(ValueError):
        o.event('response_stop', {})
    o.stopped('stop-2')
    assert o.action() == ['reconcile_original_effects']


def test_other_response_cannot_receive_second_stop_or_stale_continuation(tmp_path):
    o = Observer(tmp_path)
    o.stall()
    o.event('response_stop', {}, 'stop-1')
    o.stopped()
    o.reconcile(False)
    o.observe(61, visible_turn_ref='another-reply')
    assert o.action() == []
    with pytest.raises(ValueError):
        o.resume()
    with pytest.raises(ValueError):
        o.event('response_stop', {})


def test_historical_watch_and_its_original_retry_keep_the_original_ten_minute_rule(tmp_path):
    o = Observer(tmp_path)
    payload = {'kind': 'response_watch', 'data': o.watch, 'event_id': 'e-1', 'expected_revision': 1}
    assert not o.store.apply(payload)['committed']
    journal = json.loads(o.store.file.read_bytes())
    assert journal['events'][1]['data'].pop('stall_policy_version') == 3
    journal['sha256'] = digest([journal['schema'], journal['run_id'], journal['events']])
    legacy = encoded(journal)
    o.store.file.write_bytes(legacy)
    o.open()
    assert not o.store.apply(payload)['committed']
    assert o.store.file.read_bytes() == legacy
    o.observe(0)
    o.observe(301)
    assert o.action() == ['observe_response']
    o.observe(300)
    assert o.action() == ['notify_owner']


def test_unchanged_files_and_reasoning_required_and_new_chat_preserves_old_operations(tmp_path):
    o = Observer(tmp_path)
    o.observe(0)
    o.observe(302, files_sha256='c'*64)
    assert o.action() == ['observe_response']
    o.observe(300, files_sha256='c'*64)
    assert o.action() == ['observe_response']
    o.observe(1, files_sha256='c'*64)
    o.event('response_notified', {'evidence': 'Actual operator notice'})
    o.event('response_stop', {}, 'first')
    for attempt, seconds in [('first', 61), ('second', 61)]:
        if attempt == 'second':
            o.event('response_stop', {}, 'second')
        obs = o.snapshot(seconds, files_sha256='c'*64)
        o.event('response_stop_readback', {'attempt_id': attempt, 'outcome': 'still_generating', 'observation': obs})
    assert o.action() == ['reconcile_original_effects']
    o.reconcile(True)
    new = next(row for row in o.store.next()['actions'] if row['action'] == 'start_checkpoint_chat')
    assert new['writers_released'] is False and new['original_operations'] == ['original-import']
    sent = o.event('response_continue', {'new_chat': {'mode': 'chat_pro', 'surface_ref': 'tab-fresh'},
                   'checkpoint_sha256': new['checkpoint_sha256'], 'message_sha256': new['message_sha256']}, 'send-fresh')
    assert sent['target']['surface_ref'] == 'tab-fresh' and 'disjoint' in sent['message']
    o.event('response_continue_readback', {'attempt_id': 'send-fresh', 'outcome': 'started',
            'evidence': 'Original checkpoint observed in fresh Chat', 'url': 'https://chatgpt.com/c/replacement',
            'surface_ref': 'tab-fresh', 'user_ref': 'new-user', 'activity_ref': 'new-reply',
            'message_sha256': new['message_sha256']})
    case=o.store.status()['response_recoveries']['catalog']
    assert case['binding']['url'] == o.binding['url'] and case['reconciliation']['operations'][0]['status'] == 'unknown'


def test_rate_limit_does_not_prove_backend_completion(tmp_path):
    o = Observer(tmp_path)
    with pytest.raises(ValueError, match='ui_limit_is_not_backend_completion'):
        o.observe(1, generation='completed', ui_limit='429')
    o.observe(2, generation='unknown', ui_limit='429')
    assert o.action() == ['observe_response']


def test_owner_replaces_thirty_minutes_without_rewriting_existing_deadline(tmp_path):
    o = Observer(tmp_path)
    def set_interval(seconds):
        revision = o.store.status()['revision']
        return o.store.apply({'event_id': 'policy-'+str(seconds), 'kind': 'supervision_set', 'expected_revision':revision,
                              'data':{'policy':{'version':3,'interval_seconds':seconds}}})
    set_interval(1800)
    old=o.store.wait(after_revision=0)['wait']['next_check_at']
    set_interval(600)
    carried=o.store.wait(until=old, after_revision=0)['wait']
    assert carried['next_check_at'] == old and carried['configured_next_cycle_interval_seconds'] == 600
