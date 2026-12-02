"""Deterministic reducer for one chief, its lanes and their exact assignment episodes."""

import re

from ..safeio import digest, identifier
from .validation import (MODES, ROLES, UNKNOWN, capabilities, conversation, enum, fields,
                         hex_digest, instant, number, observed, overlap, parent_profile, relpath, require, scope,
                         string, strings, window)

SCHEMA = 'agentos.chatgpt-run/v1'
TERMINAL = {'accepted', 'returned', 'withdrawn'}
RESERVED = {'dispatch_unknown', 'dispatched', 'ack', 'running', 'result'}


def lookup(rows, key):
    identifier(key)
    require(key in rows, 'unknown_id')
    return rows[key]


def active(state, parent, at):
    for timer in (state['rotation'], parent['rotation']):
        require(timer['phase'] == 'active' and instant(at) < instant(timer['deadline']), 'rotation_drain_required')


def init(run, data, at):
    fields(data, ('chief_id', 'objective'), ('development_level', 'started_at'))
    start = data.get('started_at', at)
    require(instant(start) <= instant(at), 'future_start')
    rotation = window(start)
    return {'schema': SCHEMA, 'run_id': run, 'revision': 0, 'chief_id': identifier(data['chief_id']),
            'objective': string(data['objective']), 'development_level': number(data.get('development_level', 1), 1, 5),
            'rotation': rotation, 'parents': {}, 'children': {}, 'tasks': {}, 'archives': {}, 'handoffs': []}


def new_parent(state, data, at):
    fields(data, ('parent_id', 'mode', 'role'), ('requested', 'started_at', 'agreement'))
    key = identifier(data['parent_id'])
    mode = enum(data['mode'], MODES)
    role = enum(data['role'], ROLES)
    require(key not in state['parents'] and key != state['chief_id'], 'id_conflict')
    require(len(state['parents']) < 256, 'parent_bound')
    siblings = [p for p in state['parents'].values() if p['rotation']['phase'] != 'handed_off']
    require(sum(p['mode'] == mode for p in siblings) < (3 if mode == 'chat_pro' else 6), 'parent_cap')
    if role == 'supervisor':
        require(not supervisor_present(state), 'supervisor_exists')
    start = data.get('started_at', at)
    require(instant(start) <= instant(at), 'future_start')
    lane = {'parent_id': key, 'mode': mode, 'role': role, 'session_id': None, 'url': None,
            'phase': 'planned', 'surface_ref': None, 'evidence': None, 'observed_at': None, 'capabilities_at': None,
            'requested': parent_profile(mode, data.get('requested', {}), data.get('agreement')),
            'agreement': data.get('agreement'), 'observed': observed({}),
            'capabilities': capabilities({}), 'rotation': window(start)}
    state['parents'][key] = lane
    return lane


def supervisor_present(state):
    return any(p['role'] == 'supervisor' and p['rotation']['phase'] != 'handed_off'
               for p in state['parents'].values()) or any(
        child['role'] == 'supervisor' and child['status'] != 'released' for child in state['children'].values())


def bind_url(state, parent, url):
    conversation(url)
    require(parent['url'] in {None, url}, 'conversation_mismatch')
    require(all(p['url'] != url or p is parent for p in state['parents'].values()), 'conversation_in_use')
    parent.update(url=url, session_id=url.rsplit('/', 1)[1])


def configure(state, data, at):
    fields(data, ('parent_id', 'mode', 'surface_ref', 'observed', 'evidence'), ('url', 'capabilities'))
    parent = lookup(state['parents'], data['parent_id'])
    require(parent['rotation']['phase'] != 'handed_off', 'parent_retired')
    require(enum(data['mode'], MODES) == parent['mode'], 'surface_mode_mismatch')
    ref = identifier(data['surface_ref'])
    # A new conversation starts on a transient tab. Do not rebind an unconfirmed
    # dispatch to a different tab after a timeout or a coordinator restart.
    if parent['surface_ref'] and parent['surface_ref'] != ref:
        parent.update(capabilities=capabilities({}), capabilities_at=None)
        require(parent['url'] is not None and data.get('url') == parent['url'], 'surface_rebind_requires_url')
    require(all(p is parent or p['surface_ref'] != ref or p['rotation']['phase'] == 'handed_off'
                for p in state['parents'].values()), 'surface_in_use')
    if 'url' in data:
        bind_url(state, parent, data['url'])
    parent.update(phase='configured', surface_ref=ref, observed=observed(data['observed']),
                  observed_at=at, evidence=string(data['evidence'], 500))
    if 'capabilities' in data:
        parent.update(capabilities=capabilities(data['capabilities']), capabilities_at=at)


def assign(state, data, event):
    fields(data, ('task_id', 'parent_id', 'objective', 'write_scope', 'dependencies'),
           ('development_level', 'deadline', 'criteria', 'base', 'worktree', 'continues', 'instructions', 'canary'))
    parent = lookup(state['parents'], data['parent_id'])
    active(state, parent, event['at'])
    key = identifier(data['task_id'])
    require(key not in state['tasks'] and len(state['tasks']) < 1024, 'duplicate_or_excess_task')
    dependencies = strings(data['dependencies'])
    require(all(dep in state['tasks'] for dep in dependencies), 'unknown_dependency')
    write_scope = scope(data['write_scope'])
    level = number(data.get('development_level', 5 if parent['role'] == 'supervisor' else state['development_level']), 1, 5)
    require(parent['role'] != 'supervisor' or (not write_scope and level == 5), 'independent_supervisor_required')
    deadline = min(state['rotation']['deadline'], parent['rotation']['deadline'], key=instant)
    requested_deadline = data.get('deadline', deadline)
    require(instant(event['at']) < instant(requested_deadline) <= instant(deadline), 'invalid_task_deadline')
    if 'continues' in data:
        prior = lookup(state['tasks'], data['continues'])
        require(prior['phase'] in TERMINAL, 'prior_writer_unreleased')
    episode = 1 + sum(t['parent_id'] == parent['parent_id'] for t in state['tasks'].values())
    identity = {'run_id': state['run_id'], 'task_id': key, 'parent_id': parent['parent_id'],
                'episode': episode, 'nonce': event['token']}
    if 'base' in data:
        require(isinstance(data['base'], str) and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', data['base']), 'invalid_source_digest')
    if 'canary' in data:
        fields(data['canary'], ('path', 'sha256'))
        relpath(data['canary']['path'])
        hex_digest(data['canary']['sha256'])
    task = {**identity, 'identity': identity, 'role': parent['role'], 'objective': string(data['objective']),
            'development_level': level, 'deadline': requested_deadline, 'write_scope': write_scope,
            'dependencies': dependencies, 'criteria': strings(data.get('criteria', []), string),
            'base': data.get('base'), 'canary': data.get('canary'),
            'worktree': relpath(data['worktree']) if 'worktree' in data else None,
            'instructions': string(data['instructions'], 8000) if 'instructions' in data else None,
            'continues': data.get('continues'), 'receipts': {}, 'reviews': [], 'open_reviews': [], 'phase': 'planned', 'attempt_id': None}
    state['tasks'][key] = task


def assignment(state, key):
    task = lookup(state['tasks'], key)
    keys = ('identity', 'objective', 'role', 'development_level', 'deadline', 'write_scope', 'dependencies',
            'criteria', 'base', 'worktree', 'instructions', 'continues', 'canary')
    packet = {'schema': 'agentos.chatgpt-task/v1', 'chief_objective': state['objective'],
              **{k: task[k] for k in keys},
              'receipt_protocol': 'Return identity unchanged with ACK. Start writes only on chief confirmation of running. '
                                  'Stay inside assigned scope, reserve any native child scopes through the chief, and release '
                                  'all writers before RESULT. Preserve attempt IDs for uncertain effects.'}
    return {**packet, 'packet_sha256': digest(packet)}


def ready(state, task, at):
    parent = state['parents'][task['parent_id']]
    active(state, parent, at)
    require(parent['phase'] == 'configured', 'parent_not_configured')
    for key, expected in parent['requested'].items():
        if key == 'speed' and expected == 'ultrafast' and parent['capabilities']['parent_speed'] == 'unavailable':
            continue
        seen = parent['observed'][key].casefold()
        if key == 'model' and parent['mode'] == 'work':
            seen = re.sub(r'^gpt-(\d+\.\d+) (astra|sol)$', r'gpt-\1-\2', seen)
        require(expected == UNKNOWN or seen == expected.casefold(), 'parent_setting_unconfirmed_' + key)
    require(instant(at) < instant(task['deadline']), 'task_deadline')
    require(all(state['tasks'][d]['phase'] == 'accepted' for d in task['dependencies']), 'dependency_pending')
    for other in state['tasks'].values():
        if other is not task and other['phase'] in RESERVED:
            require(other['parent_id'] != task['parent_id'], 'parent_busy')
            require(not overlap(other['write_scope'], task['write_scope']), 'write_scope_reserved')


def task_receipt(state, data):
    identity = data['identity']
    fields(identity, ('run_id', 'task_id', 'parent_id', 'episode', 'nonce'))
    number(identity['episode'], 1, 1024)
    task = lookup(state['tasks'], identity['task_id'])
    require(identity == task['identity'], 'receipt_identity_mismatch')
    return task


def dispatch(state, data, event):
    fields(data, ('task_id',))
    task = lookup(state['tasks'], data['task_id'])
    require(task['phase'] == 'planned', 'dispatch_already_started')
    ready(state, task, event['at'])
    task.update(phase='dispatch_unknown', attempt_id=event['event_id'], dispatch_at=event['at'])


def readback(state, data, at):
    fields(data, ('task_id', 'attempt_id', 'outcome', 'evidence'),
           ('url', 'packet_sha256', 'user_ref', 'assistant_ref', 'surface_ref'))
    task = lookup(state['tasks'], data['task_id'])
    require(task['phase'] == 'dispatch_unknown' and identifier(data['attempt_id']) == task['attempt_id'], 'attempt_mismatch')
    outcome = enum(data['outcome'], ('unknown', 'absent', 'delivered'))
    evidence = string(data['evidence'], 500)
    parent = state['parents'][task['parent_id']]
    if 'surface_ref' in data:
        require(identifier(data['surface_ref']) == parent['surface_ref'], 'readback_wrong_surface')
    if 'url' in data:
        conversation(data['url'])
    if outcome == 'delivered':
        require(parent['url'] is not None or 'surface_ref' in data, 'first_readback_requires_surface')
        require(data.get('packet_sha256') == assignment(state, task['task_id'])['packet_sha256'], 'packet_mismatch')
        user = identifier(data.get('user_ref'))
        reply = identifier(data.get('assistant_ref'))
        require(user != reply, 'two_distinct_turns_required')
        bind_url(state, parent, data.get('url'))
        task['phase'] = 'dispatched'
    else:
        require(not any(k in data for k in ('packet_sha256', 'user_ref', 'assistant_ref')), 'unexpected_readback_fields')
    if outcome == 'absent':
        require(data.get('surface_ref') == parent['surface_ref'], 'absence_wrong_surface')
        if parent['url']:
            require(data.get('url') == parent['url'], 'absence_wrong_conversation')
        task['phase'] = 'planned'
    task['receipts']['readback'] = {'at': at, 'evidence': evidence, **data}


def receipt(state, kind, data, at):
    required = {'ack': (), 'running': (), 'result': ('summary', 'writers_released'),
                'accept': ('verification',), 'return': ('summary', 'writers_released')}[kind]
    fields(data, ('identity', 'evidence', *required), ('source_readback',) if kind == 'ack' else ())
    task = task_receipt(state, data)
    phases = {'ack': {'dispatched'}, 'running': {'ack'}, 'result': {'running'},
              'accept': {'result'}, 'return': {'dispatched', 'ack', 'running'}}
    require(task['phase'] in phases[kind], 'invalid_receipt_transition')
    if kind == 'ack':
        assigned = {k: task[k] for k in ('base', 'worktree', 'canary') if task[k] is not None}
        if assigned or 'source_readback' in data:
            proof = data.get('source_readback')
            fields(proof, (*assigned, 'evidence', 'checked_at'))
            require(all(assigned[k] == proof[k] for k in assigned), 'source_readback_mismatch')
            string(proof['evidence'], 500)
            require(instant(task['dispatch_at']) <= instant(proof['checked_at']) <= instant(at), 'source_readback_stale')
    if kind == 'running':
        ready(state, task, at)
    if kind in {'result', 'return'}:
        require(data['writers_released'] is True, 'writer_release_required')
        require(all(c['status'] == 'released' for c in state['children'].values() if c['task_id'] == task['task_id']),
                'child_release_required')
        string(data['summary'], 4000)
    if kind == 'accept':
        require(not task['open_reviews'], 'unresolved_independent_review')
        string(data['verification'])
    string(data['evidence'], 500)
    task['receipts'][kind] = {**data, 'at': at}
    task['phase'] = {'ack': 'ack', 'running': 'running', 'result': 'result', 'accept': 'accepted', 'return': 'returned'}[kind]
