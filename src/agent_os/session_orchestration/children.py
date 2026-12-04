"""Record native child intent and parent observations without invoking a provider."""

from ..safeio import digest, identifier
from . import surface_policy
from .execution import strict
from .model import active, lookup, supervisor_present, task_receipt
from .validation import (
    ROLES,
    UNKNOWN,
    covered,
    enum,
    evidence_text,
    fields,
    instant,
    observed,
    overlap,
    require,
    scope,
    string,
)


def child_path(value):
    string(value, 240)
    require(value.startswith('/') and all(identifier(part) for part in value[1:].split('/')), 'invalid_child_path')
    return value


def child_work_allowed(state, task):
    # Applies only to a new work-producing effect; readback and interruption remain available.
    if 'roadmap_item' in task:
        require(task['roadmap_item'] not in state['roadmap']['blockers'], 'roadmap_item_blocked')


def plan_child(state, data, event):
    fields(data, ('identity', 'path', 'objective', 'write_scope'), ('role', 'settings', 'confirmed_inheritance'))
    task = task_receipt(state, data)
    parent = state['parents'][task['parent_id']]
    active(state, parent, event['at'])
    require(task['phase'] == 'running' and instant(event['at']) < instant(task['deadline']), 'child_requires_running_task')
    child_work_allowed(state, task)
    require(parent['session_id'] is not None, 'child_needs_bound_parent')
    require(parent['capabilities']['native_children'] != 'unavailable', 'native_children_unavailable')
    path = child_path(data['path'])
    role = enum(data.get('role', 'worker'), ROLES)
    scopes = scope(data['write_scope'])
    require(covered(scopes, task['write_scope']), 'child_scope_exceeds_parent')
    if role == 'supervisor':
        require(not scopes and not supervisor_present(state), 'independent_supervisor_required')
    settings = data.get('settings', {})
    if state.get('protocol_version') in (3, 4):
        expected = 'gpt-6.2-astra' if parent['mode'] == 'chat_pro' else 'gpt-6.2-sol'
        require(settings.get('model', expected) == expected, 'parent_native_model_required')
    child = reserve_child(state, parent, path, scopes, role, data['objective'], task['task_id'],
                          5 if role == 'supervisor' else task['development_level'], settings, event)
    if 'confirmed_inheritance' in data:
        record_inheritance(child, parent, data['confirmed_inheritance'], task['dispatch_at'], event['at'])


def reserve_child(state, parent, path, scopes, role, objective, task_id, level, settings, event):
    siblings = [c for c in state['children'].values() if c['session_id'] == parent['session_id']]
    for child in siblings:
        if child['status'] != 'released':
            require(child['path'] != path and not overlap(scopes, child['write_scope']), 'child_scope_or_path_busy')
    episode = 1 + sum(c['path'] == path for c in siblings)
    identity = {'parent_id': parent['parent_id'], 'session_id': parent['session_id'], 'path': path, 'episode': episode}
    key = digest(identity)
    require(len(state['children']) < 2048, 'child_bound')
    requested = surface_policy.child(state, parent, settings)
    applicable = {k: requested[k] for k in ('model', 'effort', 'speed')
                  if parent['capabilities']['child_' + k] == 'supported' and requested[k] != 'default'}
    child = {'child_id': key, **identity, 'task_id': task_id, 'role': role,
             'objective': string(objective), 'write_scope': scopes, 'development_level': level,
             'requested': requested, 'applicable_settings': applicable, 'observed': observed({}),
             'status': 'spawn_unknown', 'activity': UNKNOWN, 'provider_id': None, 'source': None, 'observed_at': None,
             'operation': {'id': event['event_id'], 'action': 'spawn_agent', 'outcome': 'unknown'}}
    state['children'][key] = child
    return child


def record_inheritance(child, parent, proof, earliest, at):
    fields(proof, ('session_id', 'settings', 'evidence', 'checked_at'))
    fields(proof['settings'], optional=('model', 'effort'))
    require(proof['settings'] and proof['session_id'] == parent['session_id'], 'unbound_child_inheritance')
    require(all(v == child['requested'][k] for k, v in proof['settings'].items()), 'child_inheritance_mismatch')
    require(max(instant(earliest), instant(parent['observed_at'])) <= instant(proof['checked_at']) <= instant(at),
            'child_inheritance_stale')
    string(proof['evidence'], 500)
    child['confirmed_inheritance'] = proof


def qualify_new_spawn(state, child):
    """Gate a new external attempt. Old uncertain intents must remain readable and reconcilable."""
    owners = state['chief_generations'] if child.get('lineage') == 'chief' else state['parents']
    controls = owners[child['parent_id']]['capabilities']
    require(controls['native_children'] == 'supported', 'native_child_creation_unconfirmed')
    inherited = child.get('confirmed_inheritance', {}).get('settings', {})
    for key in ('model', 'effort'):
        require(controls['child_' + key] == 'supported' or inherited.get(key) == child['requested'][key],
                'child_' + key + '_control_or_confirmed_inheritance_required')


def control_child(state, data, event):
    managed = state.get('protocol_version') in (3, 4)
    required = ('child_id', 'action', 'instruction', 'owner_id') if managed else ('child_id', 'action', 'instruction')
    fields(data, required, ('review_task',) if managed else ())
    child = lookup(state['children'], data['child_id'])
    if managed:
        require(data['owner_id'] == child['parent_id'], 'native_owner_mismatch')
    require(child['status'] == 'bound' and child['operation']['outcome'] != 'unknown', 'child_reconciliation_required')
    action = enum(data['action'], ('send_message', 'followup_task', 'interrupt_agent'))
    if child.get('lineage') == 'chief':
        require(child['parent_id'] == state['chief_id'], 'chief_generation_not_current')
        if action != 'interrupt_agent':
            timer = state['rotation']
            require(timer['phase'] == 'active' and instant(event['at']) < instant(timer['deadline']), 'chief_drain_required')
    elif action != 'interrupt_agent':
        task = state['tasks'][child['task_id']]
        child_work_allowed(state, task)
        active(state, state['parents'][child['parent_id']], event['at'])
        require(instant(event['at']) < instant(task['deadline']), 'task_deadline')
    previous = child['operation']
    if action != 'interrupt_agent' and previous.get('review_task') and previous['outcome'] != 'absent' and not previous.get('reviewed'):
        require(state['tasks'][previous['review_task']]['phase'] != 'result', 'native_review_return_pending')
    op = {'id': event['event_id'], 'action': action, 'outcome': 'unknown', 'instruction': string(data['instruction'])}
    if 'review_task' in data:
        require(child.get('lineage') == 'chief' and child['duty'] == 'acceptance' and action == 'followup_task',
                'chief_acceptance_helper_required')
        target = lookup(state['tasks'], data['review_task'])
        require(target['phase'] == 'result', 'review_requires_result')
        op.update(review_task=target['task_id'], result_sha256=digest(target['receipts']['result']))
    child['operation'] = op


def read_child(state, data, at):
    fields(data, ('child_id', 'operation_id', 'outcome', 'evidence'), ('provider_id', 'activity', 'observed', 'release'))
    child = lookup(state['children'], data['child_id'])
    op = child['operation']
    require(identifier(data['operation_id']) == op['id'] and child['status'] != 'released', 'child_operation_mismatch')
    outcome = enum(data['outcome'], ('unknown', 'confirmed', 'absent'))
    if op['outcome'] != 'unknown':
        require(outcome == op['outcome'], 'child_outcome_regression')
    absent_spawn = outcome == 'absent' and op['action'] == 'spawn_agent'
    if strict(state) and (outcome == 'absent' or data.get('release') is True):
        evidence_text(data['evidence'])
        if absent_spawn or data.get('release') is True:
            require(data.get('activity') != 'running', 'running_child_cannot_release')
    if outcome == 'confirmed':
        provider = string(data.get('provider_id'), 240)
        previous = child['provider_id']
        require(previous in {None, provider} or previous.strip().upper() == UNKNOWN, 'child_provider_mismatch')
        require(not any(c is not child and c['session_id'] == child['session_id'] and c['provider_id'] == provider
                        and c['status'] != 'released' for c in state['children'].values()), 'child_provider_in_use')
        child.update(status='bound', provider_id=provider)
    if absent_spawn:
        child['status'] = 'released'
    if 'release' in data:
        require(data['release'] is True and outcome == 'confirmed', 'child_release_needs_confirmation')
        child['status'] = 'released'
    child['activity'] = enum(data.get('activity', UNKNOWN), (UNKNOWN, 'running', 'idle', 'completed', 'interrupted', 'blocked'))
    child.update(source=string(data['evidence'], 500), observed_at=at, observed=observed(data.get('observed', {})))
    op['outcome'] = outcome



def child_result(state, data, event):
    fields(data, ('child_id', 'activity_ref', 'summary', 'evidence'))
    require(state.get('protocol_version') in (3, 4), 'chief_protocol_required')
    child = lookup(state['children'], data['child_id'])
    require(child['task_id'] and child['status'] == 'bound' and child['operation']['outcome'] == 'confirmed',
            'bound_task_child_required')
    task = state['tasks'][child['task_id']]
    require(task['phase'] == 'running' and child['role'] == 'worker', 'child_requires_running_task')
    require('result' not in child, 'child_result_already_recorded')
    ref = identifier(data['activity_ref'])
    evidence_text(ref)
    require(ref not in {child['operation']['id'], child['child_id'], child['provider_id'],
                        task['attempt_id'], task.get('go_attempt_id'), task['receipts']['started']['activity_ref']},
            'child_activity_reference_required')
    require(not any(c['session_id'] == child['session_id'] and c.get('result', {}).get('activity_ref') == ref
                    for c in state['children'].values()), 'child_activity_reused')
    evidence_text(data['summary'], 4000)
    evidence_text(data['evidence'])
    child['result'] = {**data, 'at': event['at'], 'event_id': event['event_id']}
