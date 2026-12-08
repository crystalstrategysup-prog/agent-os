"""Run all 60 controlled tasks through AgentOS and verify the durable result from a new process."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from test_ctq_release_acceptance import CTQPersonalQueues, SessionCLI


def main(root):
    root = root.resolve()
    root.mkdir(mode=0o700, exist_ok=False)
    cli = SessionCLI(root)
    cli.call('init', payload={'event_id': 'create', 'chief_id': 'chief', 'objective': 'Read 60 fixed-price rows',
                               'protocol_version': 2})
    roles = ('frontend', 'backend', 'data', 'infra', 'integration', 'qa')
    rows = {(role, i): (role + '-' + str(i), f'{rank * 100 + i}\n'.encode())
            for rank, role in enumerate(roles, start=1) for i in range(10)}
    revision = 1

    def emit(kind, event_id, data):
        nonlocal revision
        envelope = {'event_id': event_id, 'expected_revision': revision, 'data': data}
        if kind == 'ctq_claim':
            result = cli.call('ctq-claim', payload=envelope)
        else:
            result = cli.call('apply', payload={**envelope, 'kind': kind})
        assert result['committed'] and result['revision'] == revision + 1
        revision = result['revision']
        return result

    def observation(role):
        return {'mode': 'work', 'surface_ref': 'tab-' + role, 'url': 'https://chatgpt.com/c/fixture-' + role,
                'observed': {'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Standard'},
                'capabilities': {}, 'evidence': 'Controlled provider observation for ' + role,
                'checked_at': datetime.now(UTC).isoformat()}

    emit('roadmap', 'initial-60', {'items': [CTQPersonalQueues.item(key) for key, _ in rows.values()]})
    emit('plan', 'six-workers', {'chat_pro': 0, 'work': 6, 'owner_instruction': {'work': True},
                                  'lanes': [{'parent_id': role, 'mode': 'work', 'role': 'worker'} for role in roles]})
    for role in roles:
        obs = observation(role)
        obs.pop('checked_at')
        emit('configure', 'configure-' + role, {'parent_id': role, **obs})
        emit('ctq_configure', 'queue-' + role, {'queue_id': role, 'parent_id': role})
        emit('ctq_enqueue', 'enqueue-' + role, {'queue_id': role, 'items': [rows[role, i][0] for i in range(10)]})

    output = root / 'outputs'
    output.mkdir()
    for index in range(10):
        for role in roles:
            key, content = rows[role, index]
            task_id = key + '-attempt'
            claimed = emit('ctq_claim', 'claim-' + key, {'queue_id': role, 'task_id': task_id})
            assert claimed['item_id'] == key and not claimed['external_attempt_once']
            sent = emit('dispatch', 'send-' + key, {'task_id': task_id, 'observation': observation(role)})
            packet = sent['packet']
            identity = packet['identity']
            observed = {'task_id': task_id, 'outcome': 'delivered', 'url': observation(role)['url'],
                        'surface_ref': 'tab-' + role, 'evidence': 'Controlled user turn and worker reply'}
            emit('readback', 'seen-' + key, {**observed, 'attempt_id': sent['event_id'],
                 'packet_sha256': packet['packet_sha256'], 'user_ref': 'assignment-' + key, 'assistant_ref': 'ack-' + key})
            emit('ack', 'ack-' + key, {'identity': identity, 'evidence': 'Worker acknowledged the specific fixture row'})
            go = emit('go', 'go-' + key, {'task_id': task_id, 'observation': observation(role)})
            emit('go_readback', 'seen-go-' + key, {**observed, 'attempt_id': go['event_id'],
                 'go_sha256': go['packet']['go_sha256'], 'user_ref': 'go-' + key, 'assistant_ref': 'activity-' + key})
            emit('started', 'start-' + key, {'identity': identity, 'attempt_id': go['event_id'],
                 'assistant_ref': 'activity-' + key, 'activity_ref': 'read-fixture-' + key,
                 'activity_kind': 'tool_call', 'evidence': 'Controlled worker opened this row'})
            # The worker writes an actual fixture result. The acceptance reader compares it with an independent input.
            artifact = output / key
            artifact.write_bytes(content)
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            emit('result', 'result-' + key, {'identity': identity, 'writers_released': True,
                 'summary': 'Row stored in ' + key, 'evidence': 'sha256-' + digest})
            assert artifact.read_bytes() == rows[role, index][1]
            emit('accept', 'accept-' + key, {'identity': identity, 'verification': 'Compared output bytes to fixture reference',
                 'evidence': 'sha256-' + hashlib.sha256(content).hexdigest()})
        print('accepted', (index + 1) * len(roles), 'journal_revision', revision, flush=True)
    state = cli.call('status', cold=True)
    view = cli.call('ctq', cold=True)
    history = cli.call('history', cold=True)
    assert state['roadmap_progress']['coverage'] == {'total': 60, 'accepted': 60, 'remaining': 0}
    assert {task['roadmap_item'] for task in state['tasks'].values() if task['phase'] == 'accepted'} == {key for key, _ in rows.values()}
    for role in roles:
        queue = view['queues'][role]
        assert queue['worker_cursor']['completed_attempts'] == 10 and queue['worker_cursor']['current_task'] is None
        assert [i['item_id'] for i in queue['items'] if i['status'] == 'ACCEPTED'] == [rows[role, i][0] for i in range(10)]
    assert len({r['event_id'] for r in history}) == len(history) == revision
    assert len(list(output.iterdir())) == 60
    evidence = {'schema': 'ctq-controlled-release-test/v1', 'provider': 'controlled', 'roles': len(roles),
                'initial': 60, 'accepted': 60, 'artifacts_read_back': 60, 'events': revision,
                'journal_sha256': hashlib.sha256((root / 'ctq-fixture.json').read_bytes()).hexdigest()}
    print(json.dumps(evidence, indent=2))
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='New private directory for the journal and the 60 fixture outputs')
    main(parser.parse_args().root)
