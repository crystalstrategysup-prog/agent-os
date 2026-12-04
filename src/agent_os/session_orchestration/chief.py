"""Versioned starter-to-chief delivery and native coordination duty ownership."""

from ..safeio import digest, identifier
from . import supervision
from .validation import (
    UNKNOWN,
    capabilities,
    conversation,
    enum,
    evidence_text,
    fields,
    hex_digest,
    instant,
    observed,
    require,
    string,
    strings,
)

DUTIES = {
    'roadmap': 'Monitor the Chat and Work parents, their current and next tasks, and roadmap dependencies.',
    'contracts': 'Check source pins, task scope, capability evidence and the contracts for each next assignment.',
    'acceptance': 'Independently verify returned artifacts and record the result while disjoint work continues.',
}
SETTINGS = {'model': 'gpt-6.2-astra', 'effort': 'ultra'}
CHAT_POLICY = {
    'coordinator': 'Plan, dispatch native execution, collect its evidence and prepare the next independent task.',
    'native_model': 'gpt-6.2-astra', 'effort': 'Select the supported reasoning effort for this assignment.',
    'implementation': 'Delegate substantive work to this Chat session’s own native assistants.',
    'acceptance': 'Delegate independent verification. Keep implementation and verification ownership distinct.',
}

WORK_POLICY = {
    **CHAT_POLICY, 'native_model': 'gpt-6.2-sol',
    'effort': 'Select task-appropriate reasoning, normally medium or high.',
    'implementation': 'Delegate substantive work to this Work session’s own native assistants.',
}


def enabled(state):
    return state.get('protocol_version') == 3


def generation(state, key):
    identifier(key)
    require(enabled(state) and key in state['chief_generations'], 'unknown_chief_generation')
    return state['chief_generations'][key]


def prepare_generation(state, key, predecessor=None, checkpoint=None):
    require(key not in state['chief_generations'], 'chief_generation_exists')
    state['chief_generations'][key] = {'chief_id': key, 'predecessor': predecessor, 'checkpoint_sha256': checkpoint,
                                       'phase': 'planned', 'url': None, 'surface_ref': None, 'holds': {}}


def check_destination(state, owner, surface, url):
    others = [*state['parents'].values(), *state['chief_generations'].values()]
    for other in others:
        if other is owner:
            continue
        require(url is None or other.get('url') != url, 'conversation_in_use')
        # A reused transient tab cannot replace an unresolved send to another generation.
        require(other.get('surface_ref') != surface or other.get('phase') in {'retired', 'absent'}
                or other.get('rotation', {}).get('phase') == 'handed_off', 'surface_in_use')


def bootstrap(state, row, data, event):
    fields(data, ('chief_id', 'surface_ref', 'source'), ('url',))
    require(row['phase'] in {'planned', 'absent'}, 'chief_bootstrap_requires_reconciliation')
    source = fields(data['source'], ('ref', 'sha256'))
    evidence_text(source['ref'])
    hex_digest(source['sha256'])
    surface = identifier(data['surface_ref'])
    url = conversation(data['url']) if 'url' in data else None
    check_destination(state, row, surface, url)
    packet = {
        'schema': 'agentos.chatgpt-chief/v3', 'run_id': state['run_id'], 'chief_id': row['chief_id'],
        'attempt_id': event['event_id'], 'nonce': event['token'], 'source': source,
        'objective': state['objective'], 'development_level': state['development_level'],
        'predecessor': row['predecessor'], 'checkpoint_sha256': row['checkpoint_sha256'],
        'helper_count': len(DUTIES), 'native_helpers': [
            {'duty': duty, 'path': '/root/' + duty, 'objective': objective, 'requested': SETTINGS}
            for duty, objective in DUTIES.items()],
        'chief_mode': 'chat_pro', 'requested_composer': '6 Pro', 'chat_policy': CHAT_POLICY, 'work_policy': WORK_POLICY,
        'instructions': (
            'You are the main Chat coordinator. Read the pinned source and, on handoff, the linked checkpoint. '
            'Return this packet digest, source pins, exact reply and native capability readback. '
            'Start your own three direct native assistants, distinct from the hired parents. '
            'Request GPT-6.2 Astra Ultra for all three; retain any unsupported setting or missing slot explicitly. '
            'Your three helpers monitor hired parent sessions, receive their results and report to you. '
            'Each hired Chat or Work coordinator alone operates its own native children. '
            'Delegate implementation and independent acceptance. '
            'Prepare an independent successor for each busy lane. On released RESULT send its eligible next '
            'assignment and concurrently pass the returned result to the acceptance assistant. '
            'Preserve original uncertain operations and prior write scopes until resolved. Report observed activity.'
        ),
    }
    if 'supervision_policy' in state:
        packet.update(supervision=supervision.packet_description(state),
                      chat_policy=supervision.packet_delegation(state, CHAT_POLICY),
                      work_policy=supervision.packet_delegation(state, WORK_POLICY))
        packet['supervision']['startup_notice']['fresh_notice_required'] = True
        packet['instructions'] += ' ' + supervision.packet_instruction(packet['supervision']['version'], codex_location=packet['supervision'].get('codex_location'))
    row.update(phase='send_unknown', attempt_id=event['event_id'], surface_ref=surface, url=url,
               packet={**packet, 'packet_sha256': digest(packet)})


def bootstrap_readback(state, row, data, at):
    fields(data, ('chief_id', 'attempt_id', 'surface_ref', 'url', 'outcome', 'evidence'),
           ('packet_sha256', 'user_ref', 'assistant_ref'))
    require(row['phase'] == 'send_unknown' and data['attempt_id'] == row['attempt_id'], 'chief_attempt_mismatch')
    require(data['surface_ref'] == row['surface_ref'], 'chief_surface_mismatch')
    outcome = enum(data['outcome'], ('unknown', 'absent', 'delivered'))
    if outcome == 'delivered':
        url = conversation(data['url'])
        require(row['url'] in {None, url}, 'chief_surface_mismatch')
        check_destination(state, row, row['surface_ref'], url)
        require(data.get('packet_sha256') == row['packet']['packet_sha256'], 'chief_packet_mismatch')
        require(identifier(data.get('user_ref')) != identifier(data.get('assistant_ref')), 'two_distinct_turns_required')
        row.update(phase='delivered', url=url)
    else:
        require(data['url'] == row['url'], 'chief_surface_mismatch')
        require(not any(k in data for k in ('packet_sha256', 'user_ref', 'assistant_ref')), 'unexpected_readback_fields')
        if outcome == 'absent':
            row['phase'] = 'absent'
    if outcome != 'unknown':
        evidence_text(data['evidence'])
    else:
        string(data['evidence'], 500)
    row['readback'] = {**data, 'at': at}


def observe_chief(row, data, at):
    mode = enum(data.get('mode', UNKNOWN), ('chat_pro', UNKNOWN))
    settings = observed(data.get('observed', {}))
    require(settings['model'].casefold() in {'6 pro', 'unknown'}, 'chief_pro_required')
    row.update(mode=mode, observed=settings, observed_at=at, capabilities=capabilities(data['capabilities']))


def ack(row, data, at):
    fields(data, ('chief_id', 'packet_sha256', 'source', 'assistant_ref', 'capabilities', 'evidence'), ('mode', 'observed'))
    require(row['phase'] == 'delivered', 'chief_delivery_required')
    require(data['source'] == row['packet']['source'] and data['packet_sha256'] == row['packet']['packet_sha256']
            and data['assistant_ref'] == row['readback']['assistant_ref'], 'chief_ack_mismatch')
    observe_chief(row, data, at)
    row.update(phase='ack',
               session_id=row['url'].rsplit('/', 1)[1], ack_evidence=evidence_text(data['evidence']))


def helpers(state, owner):
    return [child for child in state['children'].values()
            if child.get('lineage') == 'chief' and child['parent_id'] == owner]


def plan_helper(state, row, data, event):
    from .children import reserve_child
    fields(data, ('chief_id', 'duty'), ('confirmed_inheritance',))
    require(row['phase'] == 'ack' and row['chief_id'] == state['chief_id'], 'chief_ack_required')
    require(row['mode'] == 'chat_pro' and row['observed']['model'].casefold() == '6 pro', 'chief_pro_unconfirmed')
    timer = state['rotation']
    require(timer['phase'] == 'active' and instant(event['at']) < instant(timer['deadline']), 'chief_drain_required')
    duty = enum(data['duty'], DUTIES)
    parent = {**row, 'parent_id': row['chief_id'], 'mode': 'chat_pro'}
    child = reserve_child(state, parent, '/root/' + duty, [], 'worker', DUTIES[duty], None,
                          5 if duty == 'acceptance' else state['development_level'], {}, event)
    child.update(lineage='chief', duty=duty)
    row['holds'].pop(duty, None)
    if 'confirmed_inheritance' in data:
        from .children import record_inheritance
        record_inheritance(child, parent, data['confirmed_inheritance'], row['observed_at'], event['at'])


def apply(state, kind, data, event):
    row = generation(state, data.get('chief_id'))
    offer = state['rotation']['offer'] or {}
    require(row['chief_id'] in {state['chief_id'], offer.get('successor_id')}, 'chief_generation_not_current')
    if kind == 'chief_bootstrap':
        require(row['chief_id'] != state['chief_id'] or state['rotation']['phase'] == 'active'
                and instant(event['at']) < instant(state['rotation']['deadline']), 'chief_drain_required')
        bootstrap(state, row, data, event)
    elif kind == 'chief_bootstrap_readback':
        bootstrap_readback(state, row, data, event['at'])
    elif kind == 'chief_ack':
        ack(row, data, event['at'])
    elif kind == 'chief_helper_hold':
        fields(data, ('chief_id', 'duty', 'reason', 'evidence', 'next_action'))
        duty = enum(data['duty'], DUTIES)
        require(row['chief_id'] == state['chief_id'] and row['phase'] == 'ack', 'chief_ack_required')
        require(not any(c['duty'] == duty and c['status'] != 'released' for c in helpers(state, row['chief_id'])),
                'chief_helper_already_reserved')
        row['holds'][duty] = {k: evidence_text(data[k]) for k in ('reason', 'evidence', 'next_action')}
    elif kind == 'chief_capabilities':
        fields(data, ('chief_id', 'url', 'capabilities', 'evidence'), ('mode', 'observed', 'supervision_policy'))
        require(row['phase'] == 'ack' and row['url'] == data['url'], 'chief_binding_mismatch')
        observe_chief(row, data, event['at'])
        row['capabilities_evidence'] = evidence_text(data['evidence'])
        if 'supervision_policy' in data:
            require(row['chief_id'] == state['chief_id'], 'chief_generation_not_current')
            state['supervision_policy'] = supervision.checked_settings(data['supervision_policy'], state)
    else:
        plan_helper(state, row, data, event)


def actions(state):
    offer = state['rotation']['offer'] or {}
    owner = offer.get('successor_id', state['chief_id'])
    row = generation(state, owner)
    phase = row['phase']
    if phase != 'ack':
        action = {'planned': 'prepare_chief_bootstrap', 'absent': 'prepare_chief_bootstrap',
                  'send_unknown': 'reconcile_chief_bootstrap', 'delivered': 'read_chief_ack'}[phase]
        return [{'action': action, 'chief_id': owner, 'attempt_id': row.get('attempt_id')}]
    if owner != state['chief_id'] or state['rotation']['phase'] != 'active':
        return []
    current = {c['duty']: c for c in helpers(state, owner) if c['status'] != 'released'}
    out = []
    for duty in DUTIES:
        if duty in current:
            continue
        missing = [k for k in ('native_children', 'child_model', 'child_effort') if row['capabilities'][k] != 'supported']
        if row['mode'] != 'chat_pro' or row['observed']['model'].casefold() != '6 pro':
            missing.append('chief_chat_pro')
        hold = row['holds'].get(duty)
        action = 'qualify_chief_helper' if missing or hold else 'plan_chief_helper'
        out.append({'action': action, 'chief_id': owner, 'duty': duty, 'requested': SETTINGS,
                    'missing_capabilities': missing, **({'hold': hold} if hold else {})})
    return out


def ready_to_dispatch(state):
    row = generation(state, state['chief_id'])
    require(row['phase'] == 'ack', 'chief_ack_required')
    # Preserve a scoped shortage or an uncertain spawn. Account for each promised duty before hiring.
    require(not any(a['action'] == 'plan_chief_helper' for a in actions(state)), 'chief_helper_intent_required')


def review_action(state, task):
    duty = next((c for c in helpers(state, state['chief_id']) if c['duty'] == 'acceptance'
                 and c['status'] != 'released'), None)
    passed = any(r.get('lineage') == 'chief' and r['verdict'] == 'pass' for r in task['reviews'])
    if passed and not task['open_reviews']:
        return {'action': 'verify_before_accepting', 'task_id': task['task_id']}
    if not duty or duty['status'] != 'bound':
        return {'action': 'await_chief_acceptance_helper', 'task_id': task['task_id']}
    op = duty['operation']
    binding = {'task_id': task['task_id'], 'child_id': duty['child_id'], 'owner_id': duty['parent_id']}
    if op.get('review_task') == task['task_id'] and not op.get('reviewed') and op['outcome'] != 'absent':
        action = ('reconcile_native_operation' if op['outcome'] == 'unknown' else
                  'record_chief_review' if duty['activity'] in {'idle', 'completed'} else 'observe_native_review')
        return {'action': action, **binding, 'operation_id': op['id']}
    if task['open_reviews']:
        return {'action': 'resolve_review_findings', **binding, 'open_reviews': task['open_reviews'][:]}
    prior = state['tasks'].get(op.get('review_task'), {})
    if op['outcome'] == 'unknown' or (prior.get('phase') == 'result' and op['outcome'] != 'absent' and not op.get('reviewed')):
        return {'action': 'queue_chief_review', **binding, 'after_operation_id': op['id']}
    return {'action': 'assign_chief_review', **binding}


def review(state, data, event):
    from .model import lookup
    fields(data, ('task_id', 'child_id', 'operation_id', 'verdict', 'verification', 'evidence'), ('resolves',))
    require(enabled(state), 'chief_protocol_required')
    target = lookup(state['tasks'], data['task_id'])
    child = lookup(state['children'], data['child_id'])
    require(target['phase'] == 'result' and child.get('lineage') == 'chief' and child['duty'] == 'acceptance'
            and child['parent_id'] == state['chief_id'] and child['status'] == 'bound'
            and child['operation']['outcome'] != 'unknown', 'chief_acceptance_helper_required')
    op = child['operation']
    require(op['id'] == data['operation_id'] and op.get('review_task') == target['task_id']
            and op.get('result_sha256') == digest(target['receipts']['result']) and op['outcome'] == 'confirmed'
            and child['activity'] in {'completed', 'idle'} and not op.get('reviewed'), 'native_review_return_required')
    verdict = enum(data['verdict'], ('pass', 'partial', 'fail', 'unknown'))
    evidence_text(data['verification'], 2048)
    evidence_text(data['evidence'])
    resolves = strings(data.get('resolves', []))
    require(not resolves or verdict == 'pass', 'review_resolution_requires_pass')
    require(all(key in target['open_reviews'] for key in resolves), 'review_resolution_not_open')
    target['open_reviews'] = [key for key in target['open_reviews'] if key not in resolves]
    if verdict != 'pass':
        target['open_reviews'].append(event['event_id'])
    target['reviews'].append({**data, 'lineage': 'chief', 'event_id': event['event_id'], 'at': event['at']})
    op['reviewed'] = event['event_id']
