"""Task-scoped preflight, one-shot start authorization and observed worker activity."""

import re
from datetime import timedelta

from ..safeio import digest, identifier
from . import model, results
from .validation import enum, evidence_text, fields, instant, require

# A preflight is a current UI read, inside the command for this particular Send.
MAX_PREFLIGHT_AGE = timedelta(minutes=5)


def strict(state):
    return state.get('protocol_version') in (2, 3, 4)


def reserves_scope(state, task):
    if task.get('ctq_queue') and task['phase'] == 'planned':
        return True
    phases = model.RESERVED
    if strict(state):
        return task['phase'] in phases or task['phase'] in {'go_unknown', 'go_delivered'}
    return task['phase'] in phases


def reserves_parent(state, task):
    if results.pending_availability(task):
        return True
    if strict(state) and task['phase'] == 'result':
        released = task['receipts'].get('result', {}).get('writers_released') is True
        children_released = all(c['status'] == 'released' for c in state['children'].values()
                                if c['task_id'] == task['task_id'])
        return not (released and children_released)
    return reserves_scope(state, task)


def observe_for_send(state, task, snapshot, at, earliest):
    """Read back the bound tab and selection; normalize a complete capability snapshot."""
    fields(snapshot, ('mode', 'surface_ref', 'observed', 'capabilities', 'evidence', 'checked_at'), ('url',))
    parent = state['parents'][task['parent_id']]
    require(parent['phase'] == 'configured', 'parent_not_configured')
    require(snapshot['surface_ref'] == parent['surface_ref'] and snapshot.get('url') == parent['url'],
            'preflight_surface_mismatch')
    checked = instant(snapshot['checked_at'])
    require(max(instant(earliest), instant(parent['observed_at'])) <= checked <= instant(at)
            and instant(at) - checked <= MAX_PREFLIGHT_AGE, 'preflight_stale')
    evidence_text(snapshot['evidence'])
    model.configure(state, {'parent_id': parent['parent_id'],
                            **{k: v for k, v in snapshot.items() if k != 'checked_at'}}, snapshot['checked_at'])


def conversation_turns(state, url):
    for task in state['tasks'].values():
        for name in ('readback', 'go_readback'):
            seen = task['receipts'].get(name)
            if seen and seen['outcome'] == 'delivered' and seen['url'] == url:
                yield seen['user_ref']
                yield seen['assistant_ref']


def fresh_turns(state, data):
    """Accept a literal provider turn ID or its observed user-bound assistant render key."""
    user = identifier(data.get('user_ref'))
    assistant = data.get('assistant_ref')
    if 'assistant_ref_namespace' in data:
        require(data['assistant_ref_namespace'] == 'chatgpt.content-search-unit-key', 'unknown_turn_namespace')
        require(isinstance(assistant, str) and len(assistant) <= 80, 'invalid_assistant_render_key')
        match = re.fullmatch(r'([0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}):(0|[1-9][0-9]*):assistant', assistant)
        require(match and match[1] == user, 'assistant_render_key_user_mismatch')
    else:
        identifier(assistant)
    pair = {user, assistant}
    require(len(pair) == 2, 'two_distinct_turns_required')
    require(pair.isdisjoint(conversation_turns(state, data.get('url'))), 'conversation_turn_reused')


def go_packet(state, key):
    task = model.lookup(state['tasks'], key)
    require(strict(state) and task.get('go_attempt_id') is not None, 'go_intent_required')
    packet = {'schema': 'agentos.chatgpt-go/v2', 'identity': task['identity'], 'attempt_id': task['go_attempt_id'],
              'packet_sha256': model.assignment(state, key)['packet_sha256'], 'deadline': task['deadline'],
              'instruction': 'GO for this assignment only. Report the first observed action with its evidence reference.'}
    return {**packet, 'go_sha256': digest(packet)}


def go(state, data, event):
    require(strict(state), 'execution_protocol_required')
    fields(data, ('task_id', 'observation'))
    task = model.lookup(state['tasks'], data['task_id'])
    require(task['phase'] == 'ack', 'go_requires_ack')
    earliest = task['receipts']['ack']['at']
    if task.get('go_attempt_id'):
        # A fresh GO is possible only after an authoritative absence on the original attempt.
        earliest = task['receipts']['go_readback']['at']
    observe_for_send(state, task, data['observation'], event['at'], earliest)
    model.ready(state, task, event['at'])
    task.update(phase='go_unknown', go_attempt_id=event['event_id'], go_at=event['at'],
                go_observation=data['observation'])


def go_readback(state, data, at):
    require(strict(state), 'execution_protocol_required')
    fields(data, ('task_id', 'attempt_id', 'outcome', 'evidence', 'surface_ref', 'url'),
           ('go_sha256', 'user_ref', 'assistant_ref', 'assistant_ref_namespace'))
    task = model.lookup(state['tasks'], data['task_id'])
    require(task['phase'] == 'go_unknown' and identifier(data['attempt_id']) == task['go_attempt_id'],
            'go_attempt_mismatch')
    original = task['go_observation']
    require(data['surface_ref'] == original['surface_ref'] and data['url'] == original['url'], 'go_readback_wrong_surface')
    require(instant(at) >= instant(task['go_at']), 'go_readback_stale')
    evidence_text(data['evidence'])
    outcome = enum(data['outcome'], ('unknown', 'absent', 'delivered'))
    if outcome == 'delivered':
        require(data.get('go_sha256') == go_packet(state, task['task_id'])['go_sha256'], 'go_mismatch')
        fresh_turns(state, data)
        task['phase'] = 'go_delivered'
    else:
        require(not any(k in data for k in ('go_sha256', 'user_ref', 'assistant_ref', 'assistant_ref_namespace')), 'unexpected_readback_fields')
        if outcome == 'absent':
            task['phase'] = 'ack'
    task['receipts']['go_readback'] = {**data, 'at': at}


def started(state, data, at):
    require(strict(state), 'execution_protocol_required')
    fields(data, ('identity', 'attempt_id', 'assistant_ref', 'activity_kind', 'activity_ref', 'evidence'))
    task = model.task_receipt(state, data)
    require(task['phase'] == 'go_delivered' and data['attempt_id'] == task['go_attempt_id'], 'started_requires_delivered_go')
    delivery = task['receipts']['go_readback']
    require(data['assistant_ref'] == delivery['assistant_ref'] and instant(at) >= instant(delivery['at']),
            'started_readback_mismatch')
    enum(data['activity_kind'], ('tool_call', 'artifact', 'analysis', 'review'))
    ref = identifier(data['activity_ref'])
    evidence_text(ref)
    require(ref not in {task['go_attempt_id'], task['attempt_id']} and ref not in conversation_turns(state, delivery['url']),
            'worker_activity_reference_required')
    for earlier in state['tasks'].values():
        prior = earlier['receipts'].get('started')
        if prior and earlier['receipts']['go_readback']['url'] == delivery['url']:
            require(ref != prior['activity_ref'], 'conversation_activity_reused')
    evidence_text(data['evidence'])
    task['receipts']['started'] = {**data, 'at': at}
    task['phase'] = 'running'
