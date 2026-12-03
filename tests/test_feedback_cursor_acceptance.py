"""Exercise mixed feedback/result intake across independent CLI processes."""

from hashlib import sha256
from pathlib import Path

import pytest

from agent_os.safeio import GateError
from test_session_result_cursor_acceptance import cold, decision, parent_result, run  # noqa: F401


def report(parent, task, key):
    identity = parent.store.packet(task)['identity']
    return {'event_id': key, 'data': {
        'reporter': {'role': 'parent', 'identity': identity,
                     'url': parent.observation(identity['parent_id'])['url']},
        'situation': 'Source totals disagree with the two verified supplier snapshots.',
        'reason': 'The missing signed adjustment prevents a reliable reconciliation.',
        'protected': 'The assigned output file is preserved at its original version.',
        'continuing': 'The independent price extraction can finish from its pinned inputs.',
        'evidence': ['receipts/supplier-totals-observed.json'],
        'owner': 'accounting-owner', 'condition': 'Supply the signed adjustment.',
        'next_action': 'Compare the signed adjustment to both frozen source totals.',
        'attempted_level': 1, 'required_level': 2,
    }}


def disposition(key, **changes):
    return {'feedback_id': key, 'status': 'deferred', 'owner': 'accounting-owner',
            'condition': 'A signed adjustment is still missing.',
            'next_action': 'Review the two source totals with the adjustment after catalog delivery.',
            'evidence': ['receipts/adjustment-request.json'], 'attempted_level': 1, 'required_level': 2,
            **changes}


def test_feedback_arriving_during_result_handling_uses_one_cursor_and_survives_restart(run):
    chief, parent = run
    first = report(parent, 'a', 'adjustment-a')
    result = parent_result(parent, 'd', b'West zone 12\n')
    assert cold(chief, 'submit-feedback', '--input', '-', data=first)['committed']
    assert cold(chief, 'submit-result', '--input', '-', data=result)['committed']
    initial = cold(chief, 'inbox')
    feedback, returned = initial['unread']
    assert feedback['kind'] == 'feedback' and feedback['feedback_id'] == 'adjustment-a'
    assert returned['result_event_id'] == 'published-d'
    ref = Path(feedback['artifact']['ref'])
    assert 'feedback' in ref.parts
    artifact = chief.root / ref
    original_bytes = artifact.read_bytes()
    assert sha256(original_bytes).hexdigest() == feedback['artifact']['sha256']

    # The Chief is still handling the first snapshot as another report arrives.
    second = report(parent, 'a', 'adjustment-followup')
    second['data']['evidence'] = ['receipts/second-supplier-confirmation.json']
    assert cold(chief, 'submit-feedback', '--input', '-', data=second)['committed']
    chief.emit('result_handled', **decision(returned))
    gap = cold(chief, 'inbox')
    assert gap['cursor'] == initial['cursor']
    assert [row['feedback_id'] for row in gap['unread']] == ['adjustment-a', 'adjustment-followup']
    chief.emit('feedback_update', **disposition('adjustment-a'))
    resumed = cold(chief, 'inbox')
    assert resumed['cursor']['event_id'] == 'published-d'
    assert [row['feedback_id'] for row in resumed['unread']] == ['adjustment-followup']
    assert resumed['unread'][0]['artifact'] != feedback['artifact']
    prior_revision = resumed['revision']
    duplicate = cold(chief, 'submit-feedback', '--input', '-', data=first)
    assert not duplicate['committed'] and not duplicate['external_attempt_once']
    assert cold(chief, 'inbox')['revision'] == prior_revision
    assert artifact.read_bytes() == original_bytes
    chief.emit('feedback_update', **disposition('adjustment-followup'))
    drained = cold(chief, 'inbox')
    assert drained['cursor']['event_id'] == 'adjustment-followup' and drained['unread'] == []
    assert {item['feedback_id'] for item in drained['open_feedback']} == {'adjustment-a', 'adjustment-followup'}
    assert all(item['owner'] == 'accounting-owner' and item['condition'] for item in drained['open_feedback'])


def test_wrong_parent_cannot_create_feedback_files_or_replace_original_content(run):
    chief, parent = run
    command = report(parent, 'd', 'original-d')
    wrong = {**command['data']['reporter'], 'url': parent.observation('chat-primary')['url']}
    baseline = chief.store.status()['revision']
    with pytest.raises(GateError):
        chief.store.submit_feedback({**command, 'data': {**command['data'], 'reporter': wrong}})
    assert chief.store.status()['revision'] == baseline
    assert not any(f.is_file() for f in (chief.root / 'feedback').rglob('*'))
    assert chief.store.submit_feedback(command)['committed']
    known = cold(chief, 'inbox')
    with pytest.raises(GateError):
        chief.store.submit_feedback({**command, 'data': {**command['data'], 'reason': 'A different cause.'}})
    assert cold(chief, 'inbox') == known


def test_escalation_evidence_and_critical_level_five_survive_empty_inbox(run):
    chief, parent = run
    initial = report(parent, 'a', 'unbalanced-totals')
    chief.store.submit_feedback(initial)
    key = initial['event_id']
    chief.emit('feedback_update', **disposition(key))
    saved = cold(chief, 'inbox')['cursor']
    with pytest.raises(GateError):
        chief.emit('feedback_update', **disposition(key, status='critical', attempted_level=5, required_level=5,
                                                    evidence=['receipts/unverified-jump-to-five.json']))
    for tried, needed in [(2, 3), (3, 4), (4, 5), (5, 5)]:
        evidence = f'receipts/level-{tried}-totals-still-disagree.json'
        chief.emit('feedback_update', **disposition(key, status='critical' if tried == 5 else 'open',
                                                    attempted_level=tried, required_level=needed, evidence=[evidence]))
    before = cold(chief, 'inbox')
    assert before['cursor'] == saved and before['unread'] == []
    critical, = before['open_feedback']
    assert critical['status'] == 'critical' and critical['owner'] == 'accounting-owner'
    assert critical['required_level'] == 5 and critical['attempted_level'] == 5
    with pytest.raises(GateError):
        chief.emit('feedback_update', **disposition(key, status='deferred', attempted_level=0, required_level=5))
    assert cold(chief, 'inbox') == before
    resolve = disposition(key, status='resolved', attempted_level=5, required_level=5,
                          evidence=['receipts/level-5-totals-still-disagree.json'])
    claimed = {**resolve, 'resolution': 'Claimed reconciliation using a known failed observation.'}
    for invalid in [resolve, claimed, {**claimed, 'evidence': ['receipts/level-2-totals-still-disagree.json']}]:
        with pytest.raises(GateError):
            chief.emit('feedback_update', **invalid)
        assert cold(chief, 'inbox') == before
    chief.emit('feedback_update', **{**resolve, 'resolution': 'Reconciled the two original totals against the signed adjustment.',
                                    'evidence': ['receipts/signed-adjustment-reconciliation.json']})
    assert cold(chief, 'inbox')['open_feedback'] == []
