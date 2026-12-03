"""Exercise the public result cursor with real fixture files and simulated provider receipts."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import test_session_chief_pipeline_acceptance as hired
import test_session_chief_profile as chief

import agent_os
from agent_os.safeio import GateError


@pytest.fixture
def run():
    h = chief.MainChief()
    h.setUp()
    try:
        h.start()
        parent = hired.ChiefPipelineAcceptance()
        parent.root, parent.now, parent.store = h.root, h.now, h.store
        parent.source = {'base': 'b3' * 20, 'worktree': 'fixture',
                         'canary': {'path': 'input', 'sha256': hashlib.sha256(b'12\n').hexdigest()}}
        parent.requirements = {'source': ['base', 'worktree', 'canary'], 'capabilities': ['linux']}
        h.emit('roadmap', items=[parent.spec('a', 'data/labels'), parent.spec('b', 'data/prices'),
                                 parent.spec('d', 'data/zones'), parent.spec('c', 'data/guide', ['a'])])
        for lane, task in (('chat-primary', 'a'), ('chat-zones', 'd')):
            parent.hire(lane)
            parent.bind(task, lane)
            parent.start(task, lane)
        parent.bind('b', 'chat-primary')
        yield h, parent
    finally:
        h.doCleanups()


def cold(h, cmd, *args, data=None):
    env = {**os.environ, 'PYTHONPATH': str(Path(agent_os.__file__).resolve().parents[1])}
    command = [sys.executable, '-m', 'agent_os', 'sessions', cmd, '--root', str(h.root),
               '--run', 'chief-fixture', *args]
    result = subprocess.run(command, input=json.dumps(data) if data else None, text=True,
                            capture_output=True, env=env, cwd=h.root, timeout=20, check=False)
    assert result.returncode == 0, (result.stderr, result.stdout)
    return json.loads(result.stdout)


def parent_result(p, task, content, *, missing=False, operations=()):
    digest = p.delegated_output(task, content, 'medium')
    packet = p.store.packet(task)
    artifact = p.root / packet['write_scope'][0]
    assert digest == hashlib.sha256(artifact.read_bytes()).hexdigest()
    report = {'parent_url': p.observation(packet['identity']['parent_id'])['url'],
              'source_version': packet['base'], 'result_version': digest,
              'artifacts': [{'ref': packet['write_scope'][0], 'sha256': digest}],
              'criteria_done': [] if missing else packet['criteria'],
              'criteria_open': packet['criteria'] if missing else [], 'next_eligible': True,
              'operations': list(operations)}
    return {'event_id': 'published-' + task, 'data': {**p.result_data(task), 'report': report}}


def decision(entry, **overrides):
    return {'task_id': entry['task_id'], 'result_sha256': entry['result_sha256'],
            'reviewer': 'evidence_acceptance', 'next_owner': 'main',
            'next_action': 'Issue the pinned review to the independent helper.',
            'checks': ['Verified the exact task, source, artifact digest and release.'],
            'blocked_items': [], **overrides}


def test_parent_arrivals_survive_cold_reopen_and_do_not_hide_parallel_work(run):
    h, p = run
    basis = cold(h, 'inbox')
    assert basis['cursor'] == {'revision': 0, 'event_id': None}
    a = parent_result(p, 'a', b'BLUE')
    d = parent_result(p, 'd', b'Zone label reference absent.\n', missing=True)
    for payload in (a, d):
        assert cold(h, 'submit-result', '--input', '-', data=payload)['committed']
    opened = cold(h, 'inbox')
    assert opened['cursor'] == basis['cursor']
    rows = opened['unread']
    assert [r['result_event_id'] for r in rows] == ['published-a', 'published-d']
    assert [r['report']['result_version'] for r in rows] == [
        a['data']['report']['result_version'], d['data']['report']['result_version']]
    queue = cold(h, 'next')['actions']
    assert [(r['action'], r['task_id']) for r in queue[:2]] == [
        ('handle_parent_result', 'a'), ('handle_parent_result', 'd')]

    h.emit('roadmap_block', item_id='d', owner='source-owner', reason='Zone reference missing',
           evidence='Read the published zone artifact.', next_action='Provide the named zone reference.')
    h.emit('result_handled', **decision(rows[1], next_owner='source-owner',
                                       next_action='Supply the reference to unblock D.', blocked_items=['d']))
    gap = cold(h, 'inbox')
    assert gap['cursor'] == basis['cursor']
    assert [r['task_id'] for r in gap['unread']] == ['a']
    h.emit('result_handled', **decision(rows[0], next_task='b', blocked_items=['c']))
    drained = cold(h, 'inbox')
    assert not drained['unread']
    assert drained['cursor'] == {'revision': rows[1]['result_revision'], 'event_id': 'published-d'}
    state = cold(h, 'status')
    assert state['tasks']['a']['phase'] == 'result'
    assert state['roadmap_progress']['items']['d']['blocker']['owner'] == 'source-owner'
    assert state['tasks']['b']['phase'] == 'planned'

    p.start('b', 'chat-primary')
    b = parent_result(p, 'b', b'12\n')
    assert cold(h, 'submit-result', '--input', '-', data=b)['committed']
    revision = cold(h, 'inbox')['revision']
    assert not cold(h, 'submit-result', '--input', '-', data=b)['committed']
    resumed = cold(h, 'inbox')
    assert resumed['revision'] == revision and resumed['cursor'] == drained['cursor']
    assert [r['result_event_id'] for r in resumed['unread']] == ['published-b']
    h.emit('result_handled', **decision(resumed['unread'][0]))
    final = cold(h, 'inbox')
    assert final['cursor']['event_id'] == 'published-b'
    assert not final['unread']
    assert [r['task_id'] for r in final['handled']] == ['a', 'd', 'b']
    for kind in ('dispatch', 'go'):
        events = [e['event_id'] for e in h.store.history() if e['kind'] == kind]
        assert len(events) == len(set(events)) == 3


def test_rejected_publication_cannot_move_cursor_or_take_another_parents_identity(run):
    h, p = run
    payload = parent_result(p, 'a', b'BLUE')
    original = payload['data']
    rev = h.store.status()['revision']
    invalid = [
        {**original, 'identity': p.store.packet('d')['identity']},
        {**original, 'report': {**original['report'], 'parent_url': p.observation('chat-zones')['url']}},
        {**original, 'report': {**original['report'], 'source_version': '90' * 20}},
        {**original, 'report': {**original['report'], 'criteria_open': original['report']['criteria_done']}},
    ]
    for data in invalid:
        with pytest.raises(GateError):
            h.store.submit_result({**payload, 'data': data})
        assert h.store.status()['revision'] == rev
    assert not h.store.inbox()['unread']
    committed = h.store.submit_result(payload)
    assert committed['committed']
    row = h.store.inbox()['unread'][0]
    with pytest.raises(GateError):
        h.emit('result_handled', **decision(row, result_sha256='ea' * 32))
    assert h.store.inbox()['unread'] == [row]
