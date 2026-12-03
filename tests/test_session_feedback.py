"""Participant bindings, recovery of a private export and independent issue depth."""

import json

import pytest

from agent_os.safeio import GateError
from agent_os.session_orchestration.role_faq import read
from test_feedback_cursor_acceptance import disposition, report
from test_session_result_cursor_acceptance import parent_result, run  # noqa: F401


def test_real_reporter_bindings_scoped_diagnosis_and_immutable_export(run):
    chief, parent = run
    original = report(parent, 'a', 'child-fallback')
    manager_report = original['data']
    parent_result(parent, 'a', b'first evidence')
    state = chief.store.status()
    child = next(c for c in state['children'].values() if c['task_id'] == 'a' and c['provider_id'])
    manager_report['reporter']['child_id'] = child['child_id']
    manager_report.update(attempted_level=0, required_level=state['tasks']['a']['development_level'])
    with pytest.raises(GateError):
        chief.emit('feedback', **manager_report)
    foreign = {**manager_report['reporter'], 'identity': chief.store.packet('d')['identity'],
               'url': parent.observation(chief.store.packet('d')['identity']['parent_id'])['url']}
    with pytest.raises(GateError):
        chief.store.submit_feedback({'event_id': 'foreign', 'data': {**manager_report, 'reporter': foreign}})
    receipt = chief.store.submit_feedback(original)
    path = chief.root / receipt['artifact']['ref']
    content = path.read_bytes()
    current = chief.store.status()['revision']
    path.unlink()
    reopened = chief.reopen()
    assert not reopened.submit_feedback(original)['committed'] and path.read_bytes() == content
    path.write_bytes(b'incorrect bytes')
    with pytest.raises(GateError):
        reopened.submit_feedback(original)
    assert path.read_bytes() == b'incorrect bytes' and reopened.status()['revision'] == current


def test_chief_and_qualified_direct_helper_share_inbox_and_correct_role_guidance(run):
    chief, parent = run
    body = report(parent, 'a', 'unused')['data']
    chief_report = {**body, 'reporter': {'role': 'chief', 'chief_id': 'main'}}
    with pytest.raises(GateError):
        chief.store.submit_feedback({'event_id': 'wrong-route', 'data': chief_report})
    submitted = chief.emit('feedback', **chief_report)
    role = 'contract_control'
    helper = {**body, 'reporter': {'role': 'chief_helper', 'generation': 1, 'helper_role': role,
                                    'provider_id': '/root/' + role}}
    with pytest.raises(GateError):
        chief.store.submit_feedback({'event_id': 'helper', 'data': helper})
    launch = chief.launch(role)
    assert 'sessions faq --role helper' in launch['arguments']['message']
    chief.emit('chief_helper_readback', **chief.native_receipt(launch, role))
    assert chief.store.submit_feedback({'event_id': 'helper', 'data': helper})['committed']
    assert [row['feedback_id'] for row in chief.reopen().inbox()['unread']] == [submitted['event_id'], 'helper']
    assert 'sessions faq --role native' in json.dumps(chief.store.packet('a'))
    for actor in ('chief', 'helper', 'parent', 'native'):
        assert 'Common questions' in read(actor)['common'] and read(actor)['guidance'].startswith('## ')
    chief.emit('feedback_update', **disposition('helper'))
    assert chief.store.next()['open_feedback'][1]['condition'] == 'A signed adjustment is still missing.'
