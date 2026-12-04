"""The project journal owns reservations and exact terminal-session episodes."""

import socket
import threading
from uuid import uuid5, NAMESPACE_URL

import pytest

from agent_os.codex_team_provider import TeamProvider, select_model
from agent_os.handoff_store import durable, encoded
from agent_os.safeio import digest
from agent_os.session_orchestration.codex_lanes import selection
from agent_os.session_orchestration.codex_team import submit, write_event
from agent_os.session_orchestration.store import RunStore


def setup_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('AGENTOS_USER_HOME', str(tmp_path / 'private-config'))
    store = RunStore(tmp_path / 'journal', 'development')
    store.create({'event_id': 'init', 'chief_id': 'chief', 'objective': 'Check routing', 'protocol_version': 2,
                  'project_id': 'example', 'execution_target': {'host_id': socket.gethostname(), 'workspace': str(tmp_path),
                                                               'launcher': 'codex', 'transport': 'terminal'}})
    return store


def batch(store, n, event='launch'):
    return {'event_id': event, 'expected_revision': store.status()['revision'],
            'data': {'workspace': str(store.root.parent), 'jobs': [
                {'id': 'worker-' + str(i), 'prompt': 'Check case ' + str(i)} for i in range(n)]}}


@pytest.mark.parametrize('count', [2, 3, 5, 10])
def test_parallel_start_duplicate_and_exact_continuation(tmp_path, monkeypatch, count):
    store = setup_run(tmp_path, monkeypatch)
    barrier = threading.Barrier(count, timeout=6)
    started = []

    def fixture_executor(store, actor, lane, data, _config, _binary):
        op = lane['attempts'][-1]
        ident = {'id': lane['id'], 'attempt_id': op['attempt_id']}
        thread = str(uuid5(NAMESPACE_URL, lane['id']))
        assert lane['thread_id'] in (None, thread)
        started.append(ident)
        barrier.wait()
        for kind, evidence in [('codex_thread', {'thread_id': thread, 'configured': {'model': 'gpt-6.2-sol', 'effort': 'medium', 'speed': 'default'},
                                                  'observed': dict.fromkeys(('model','effort','speed'), 'UNKNOWN')}),
                               ('codex_dispatch', {}), ('codex_turn', {'turn_id': op['attempt_id'] + '-turn', 'thread_id': thread}),
                               ('codex_outcome', {'status': 'completed', 'reason': 'provider_turn_completed', 'text': lane['id'],
                                                  'result_sha256': digest(lane['id'])})]:
            write_event(store, actor, kind, {**ident, **evidence})
        return ident

    command = batch(store, count)
    assert len(submit(store, 'codex-start', command, executor=fixture_executor)['workers']) == count
    assert not submit(store, 'codex-start', command, executor=fixture_executor)['dispatched']
    previous = store.status()['codex_sessions']
    resumed = batch(store, 1, 'resume')
    barrier = threading.Barrier(1)
    submit(store, 'codex-continue', resumed, executor=fixture_executor)
    current = store.status()['codex_sessions']['worker-0']
    assert current['thread_id'] == previous['worker-0']['thread_id'] and len(current['attempts']) == 2
    assert current['attempts'][-1]['text'] == 'worker-0' and len(started) == count + 1


def test_old_journal_new_effect_and_explicit_speed_agreement(tmp_path, monkeypatch):
    store = setup_run(tmp_path, monkeypatch)
    state, events = store._read()
    init = events[0]
    init.pop('surface_policy_version')
    init['data'].pop('surface_policy_version')
    for i, (kind, data) in enumerate([('parent', {'parent_id': 'historical', 'mode': 'work', 'role': 'worker'})], 2):
        events.append({'kind': kind, 'data': data, 'chief_id': 'chief', 'revision': i,
                       'event_id': kind, 'at': init['at'], 'token': 'historic'})
    durable(store.file, encoded({'schema': state['schema'], 'run_id': store.run_id, 'events': events,
                                 'sha256': digest([state['schema'], store.run_id, events])}))
    assert store.status()['parents']['historical']['requested']['speed'] == 'ultrafast'
    new = {'expected_revision': 2, 'event_id': 'new', 'kind': 'parent',
           'data': {'parent_id': 'future', 'mode': 'work', 'role': 'worker'}}
    with pytest.raises(ValueError, match='explicit_work_request'):
        store.apply(new)
    new['data']['owner_instruction'] = {'work': True}
    store.apply(new)
    assert store.status()['parents']['future']['requested']['speed'] == 'standard'
    with pytest.raises(ValueError, match='owner_speed_instruction_mismatch'):
        selection({'speed':'ultrafast', 'owner_instruction':{'speed':'fast'}})


def test_latest_visible_sol_standard_turn_and_no_foreign_results():
    class Rpc:
        def call(self, method, params):
            assert method == 'model/list' and params['includeHidden'] is False
            base = {'defaultReasoningEffort':'medium','supportedReasoningEfforts':[{'reasoningEffort':'medium'}]}
            return {'data':[{'model':model, **base} for model in ('gpt-6.2-sol', 'gpt-6.10-sol', 'gpt-7.0-astra')]}

        def _request(self, method, params):
            assert method == 'turn/start' and params['serviceTierForTurn'] == 'default'
            return {'turn':{'id':'exact-turn'}}

    rpc = Rpc()
    configured = select_model(rpc, selection({}))
    assert configured == {'model':'gpt-6.10-sol', 'effort':'medium', 'speed':'default'}
    p = TeamProvider(rpc, selection({}), None, lambda *_: None, lambda: False, timeout=1)
    p.selected = configured
    rpc.pending = [{'method':'item/completed', 'params':{'threadId':thread, 'turnId':'exact-turn',
                   'item':{'type':'agentMessage', 'text':text}}} for thread,text in [('other','foreign'),('own','mine')]]
    rpc.pending.append({'method':'turn/completed','params':{'threadId':'own','turn':{'id':'exact-turn','status':'completed'}}})
    assert p.dispatch({}, {'session_id':'own'}, 'check')['text'] == 'mine'


def test_optional_config_requires_actual_readonly_thread_before_any_turn(tmp_path):
    from agent_os.codex_launch import PROVIDER
    from agent_os.session_launch import LaunchError, launch

    class Rpc:
        version = '0.172.0'
        connection_id = 'qa-connection'

        def __init__(self):
            self.calls = []

        def call(self, method, params):
            if method == 'config/read':
                return {'config': {'sandbox_mode': None, 'approval_policy': None}}
            assert method == 'model/list'
            return {'data': [{'model': 'gpt-6.2-sol', 'defaultReasoningEffort': 'low',
                              'supportedReasoningEfforts': [{'reasoningEffort': 'low'}]}]}

        def _request(self, method, params):
            self.calls.append(method)
            assert method == 'thread/start' and params['sandbox'] == 'read-only' and 'approvalPolicy' not in params
            return {'thread': {'id': str(uuid5(NAMESPACE_URL, 'misconfigured'))}, 'cwd': str(tmp_path),
                    'approvalPolicy': 'never', 'sandbox': {'type': 'workspaceWrite'},
                    'model': params['model'], 'reasoningEffort': 'low', 'serviceTier': 'default'}

    rpc = Rpc()
    provider = TeamProvider(rpc, selection({}), None, lambda *_: None, lambda: False, timeout=1)
    request = {'schema': 'agentos.session-launch/v1', 'launch_id':'readback', 'original_goal': 'Check the unit',
               'scope': 'read-only', 'authority': 'fixture', 'context': {}, 'acceptance': ['Return the unit'],
               'workspace': str(tmp_path), 'required_capabilities': ['filesystem_read'], 'target_gates': [],
               'autonomous_ordinary_work': False, 'executor': {'id': 'checked', 'provider': PROVIDER,
               'approved_sandbox': 'read-only', 'approved_approval_policy': 'inherit', 'owner_approved_ref': 'fixture'}}
    with pytest.raises(LaunchError, match='read_only_startup_policy_mismatch'):
        launch(request, provider, dispatch_claim=lambda: pytest.fail('no work may be dispatched'))
    assert rpc.calls == ['thread/start']


def test_active_client_returns_tool_result_to_the_original_worker_turn(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    import time
    from agent_os.session_orchestration.owner_hosts_bridge import OwnerHostsBridge, claim_next, deliver

    bridge = OwnerHostsBridge(tmp_path / 'mailbox' / digest('lane'), {'allow_hosts_list': True})

    class Rpc:
        pending = []

        def __init__(self):
            self.replies = []

        def _request(self, method, params):
            assert method == 'turn/start'
            return {'turn': {'id': 'turn-1'}}

        def _receive(self, deadline, *, allow_client_tool):
            assert allow_client_tool
            if not self.replies:
                return {'id': 53, 'method': 'item/tool/call', 'params': {'threadId': 'thread-1', 'turnId': 'turn-1',
                        'callId': 'call-1', 'tool': 'hosts_list', 'arguments': {}}}
            return {'method': 'turn/completed', 'params': {'threadId': 'thread-1',
                    'turn': {'id': 'turn-1', 'status': 'completed'}}}

        def _send(self, message, deadline):
            self.replies.append(message)

    rpc = Rpc()
    provider = TeamProvider(rpc, selection({}), None, lambda *_: None, lambda: False, timeout=3, bridge=bridge)
    provider.selected = {'model': 'gpt-6.2-sol', 'effort': 'medium', 'speed': 'default'}
    with ThreadPoolExecutor(max_workers=1) as pool:
        running = pool.submit(provider.dispatch, {}, {'session_id': 'thread-1'}, 'Read the host registry')
        for _ in range(100):
            row = claim_next(tmp_path / 'mailbox')
            if row['status'] == 'claimed':
                break
            time.sleep(.01)
        assert row['ticket']['connector'] == 'mcp__codex_apps__owner_hosts_mcp_hosts_list'
        deliver(tmp_path / 'mailbox', row['ticket'], {'content': [], 'structuredContent': {'hosts': [], 'activation': 'ENABLED'}})
        assert running.result(timeout=3)['status'] == 'completed'
    assert rpc.replies[0]['id'] == 53 and rpc.replies[0]['result']['success'] is True


def test_project_device_selection_persists_without_touching_remote_workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('AGENTOS_USER_HOME', str(tmp_path / 'private-config'))
    journal = tmp_path / 'journal'
    def create(name, project='example'):
        store = RunStore(journal, name)
        store.create({'event_id': 'init', 'chief_id': name, 'objective': 'Inspect project',
                      'project_id': project, 'protocol_version': 2})
        return store

    a = create('first')
    command = batch(a, 2)
    del command['data']['workspace']
    assert submit(a, 'codex-start', command)['status'] == 'execution_target_required'
    target = {'host_id': 'remote-device', 'hostname': 'observed-device', 'transport': 'owner-connector',
              'workspace': '/remote/example', 'launcher': 'codex'}
    command['data'].update(execution_target=target, project_id='different')
    with pytest.raises(ValueError, match='project_identity_conflict'):
        submit(a, 'codex-start', command)
    assert a.status()['revision'] == 1 and 'execution_target' not in a.status()['project_work']
    command['data']['project_id'] = 'example'
    monkeypatch.setattr('agent_os.session_orchestration.codex_team.validate_workspace',
                        lambda *_: pytest.fail('remote workspace probed on coordinator'))
    destination = submit(a, 'codex-start', command)
    assert destination['status'] == 'route_to_execution_host' and destination['execution_target'] == target
    assert submit(a, 'codex-start', command) == destination
    b = create('successor')
    fresh = batch(b, 1)
    del fresh['data']['workspace']
    assert submit(b, 'codex-start', fresh)['execution_target'] == target

    replacement = {**target, 'host_id': 'different-device', 'hostname': 'observed-replacement'}
    fresh['data']['execution_target'] = replacement
    assert submit(b, 'codex-start', fresh)['execution_target'] == replacement
    c = create('later')
    new = batch(c, 1)
    del new['data']['workspace']
    assert submit(c, 'codex-start', new)['execution_target'] == replacement
    unrelated = create('unrelated', 'different')
    other = batch(unrelated, 1)
    del other['data']['workspace']
    assert submit(unrelated, 'codex-start', other)['status'] == 'execution_target_required'


def test_known_host_can_resolve_technical_fields_without_asking_owner_again(tmp_path, monkeypatch):
    store = setup_run(tmp_path, monkeypatch)
    command = batch(store, 1)
    del command['data']['workspace']
    command['data']['execution_target'] = {'host_id': 'another-device'}
    missing = submit(store, 'codex-start', command)
    assert missing['status'] == 'resolve_execution_target' and 'question' not in missing
    assert missing['missing'] == ['launcher', 'transport', 'workspace']
    assert store.status()['project_work']['execution_target'] == {'host_id': 'another-device'}
    command['expected_revision'] = missing['expected_revision']
    del command['data']['execution_target']
    assert submit(store, 'codex-start', command)['status'] == 'resolve_execution_target'
