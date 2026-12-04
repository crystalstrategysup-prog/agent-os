import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from agent_os.safeio import GateError, digest
from agent_os.session_orchestration.owner_hosts_bridge import OwnerHostsBridge, bind_client_command, claim_next, deliver


def call(method, args, token='call-a', turn='turn-a'):
    return {'id': 17, 'method': 'item/tool/call',
            'params': {'threadId': 'thread-a', 'turnId': turn, 'callId': token, 'tool': method, 'arguments': args}}


def exchange(pool, bridge, root, message, status='claimed'):
    pending = pool.submit(bridge.handle, message, thread_id='thread-a', turn_id='turn-a', deadline=time.monotonic()+3)
    for _ in range(200):
        claim = claim_next(root)
        if claim['status'] == status:
            return pending, claim['ticket']
        time.sleep(.005)
    raise AssertionError('pending call did not reach the client')


def test_real_client_boundary_for_registry_and_bound_diagnostic(tmp_path):
    root = tmp_path/'mailbox'
    op = {'host_id': 'build', 'operation_id': 'host-op', 'command': 'uname -s', 'purpose': 'Read build system'}
    bridge = OwnerHostsBridge(root / digest('lane'), {'operations': [op]})
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending, ticket = exchange(pool, bridge, root, call('hosts_list', {}))
        assert ticket['connector'].endswith('_hosts_list') and ticket['arguments'] == {}
        assert claim_next(root) == {'status': 'empty'}
        body = {'activation': 'ENABLED', 'hosts': [{'id': 'build', 'enabled': True, 'rules': 'Preserve current owner.'}]}
        receipt = {'content': [{'type': 'text', 'text': json.dumps(body)}]}
        deliver(root, ticket, receipt)
        deliver(root, ticket, receipt)
        response = pending.result()
        assert response['id'] == 17 and response['result']['success']
        assert json.loads(response['result']['contentItems'][0]['text']) == body

        pending, ticket = exchange(pool, bridge, root, call('host_execute', {'operation_id': 'host-op'}, 'call-b'))
        assert ticket['arguments'] == op
        with pytest.raises(GateError, match='receipt_identity'):
            deliver(root, ticket, {'content': [], 'structuredContent': {'operation_id': 'another', 'host_id': 'build'}})
        deliver(root, ticket, {'isError': True, 'content': [{'type': 'text', 'text': 'UNKNOWN after timeout'}]})
        assert not pending.result()['result']['success']
        # A different native call cannot issue the uncertain original command again.
        duplicate = bridge.handle(call('host_execute', {'operation_id': 'host-op'}, 'call-c'),
                                  thread_id='thread-a', turn_id='turn-a', deadline=time.monotonic()+.03)
        assert not duplicate['result']['success'] and claim_next(root) == {'status': 'empty'}
        pending, ticket = exchange(pool, bridge, root, call('operation_get', {'operation_id':'host-op'}, 'call-d'))
        assert ticket['arguments'] == {'operation_id': 'host-op'}
        deliver(root, ticket, {'content': [], 'structuredContent': {'operation_id': 'host-op', 'status': 'COMPLETED'}})
        assert pending.result()['result']['success']


def test_no_unbound_command_or_cross_turn_dispatch(tmp_path):
    root = tmp_path/'mailbox'
    bridge = OwnerHostsBridge(root/digest('lane'), {'allow_hosts_list': True})
    assert [tool['name'] for tool in bridge.tools] == ['hosts_list']
    with pytest.raises(GateError, match='identity_mismatch'):
        bridge.handle(call('hosts_list', {}, turn='other'), thread_id='thread-a', turn_id='turn-a', deadline=0)
    with pytest.raises(GateError):
        bridge.handle(call('host_execute', {'command': 'hostname'}), thread_id='thread-a', turn_id='turn-a', deadline=0)
    with pytest.raises(GateError, match='diagnostic_not_allowed'):
        OwnerHostsBridge(root/digest('other'), {'operations':[{'operation_id':'a','host_id':'build',
                        'command':'hostname && uname -a', 'purpose':'unbound command'}]})
    assert claim_next(root) == {'status': 'empty'}


def test_active_client_reviews_a_task_proposal_and_binds_its_own_connector_call(tmp_path):
    root = tmp_path/'mailbox'
    task = {'task_id': 'lint', 'host_id': 'build', 'project_root': '/srv/example', 'objective': 'Check formatting'}
    bridge = OwnerHostsBridge(root/digest('lane'), {'task': task})
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending, ticket = exchange(pool, bridge, root, call('hosts_list', {}))
        deliver(root, ticket, {'content': [], 'structuredContent': {'activation': 'ENABLED',
                'hosts': [{'id': 'build', 'enabled': True, 'rules': 'Respect the project writer.'}]}})
        assert pending.result()['result']['success']
        args = {'host_id': 'build', 'operation_id': 'format-check', 'cwd': '/srv/example',
                'command': 'git diff --check', 'purpose': 'Check formatting of the assigned project'}
        pending, ticket = exchange(pool, bridge, root, call('host_execute', {
                'operation_id': 'format-check', 'goal': 'Inspect the current changes', 'proposal': args}, 'call-b'),
                status='review_required')
        assert 'command' not in ticket['arguments'] and ticket['arguments']['proposal'] == args
        with pytest.raises(GateError, match='invalid_cwd'):
            bind_client_command(root, ticket, {**args, 'cwd': '/srv/other'})
        with pytest.raises(GateError, match='argument_mismatch'):
            bind_client_command(root, ticket, {**args, 'host_id': 'unrelated'})
        assert bind_client_command(root, ticket, args)['arguments'] == args
        with pytest.raises(GateError, match='already_issued'):
            bind_client_command(root, ticket, args)
        receipt = {'content':[], 'structuredContent': {'operation_id': 'format-check', 'host_id': 'build',
                                                       'status': 'COMPLETED', 'exit_code': 0}}
        deliver(root, ticket, receipt)
        assert pending.result()['result']['success']
