"""Own direct Chief native helpers, separate from hired parent/task children."""

from copy import deepcopy

from ..safeio import digest, identifier
from . import chief_profile as chief
from .validation import (
    UNKNOWN,
    enum,
    evidence_text,
    fields,
    hex_digest,
    instant,
    number,
    require,
    string,
)

ACTIVITY = ('running', 'idle', 'completed', 'interrupted', UNKNOWN)


def helper_for(item, role):
    enum(role, chief.ROLES)
    require(role in item['helpers'], 'chief_helper_unknown')
    return item['helpers'][role]


def direct_binding(item, helper, data):
    require(data['url'] == item['url'] and data['native_path'] == '/root/' + helper['role']
            and data['parent_path'] == '/root', 'chief_helper_lineage_mismatch')
    provider = evidence_text(data['provider_id'], 256)
    # Path-shaped handles must agree with the independently supplied lineage.
    # Opaque provider IDs remain usable; this is not provider authentication.
    require(provider == provider.strip() and provider not in {'root', '.', '..'},
            'chief_helper_handle_mismatch')
    if '/' in provider:
        require(provider == helper['native_path'], 'chief_helper_handle_mismatch')
    elif provider in chief.ROLES:
        require(provider == helper['role'], 'chief_helper_handle_mismatch')
    require(helper['provider_id'] in {None, provider}, 'chief_helper_provider_mismatch')
    require(all(other is helper or other['provider_id'] != provider for other in item['helpers'].values()),
            'chief_helper_handle_reused')
    return provider


def known_turns(item):
    values = set()
    if item['delivery']:
        values.update(item['delivery'][key] for key in ('user_ref', 'assistant_ref'))
    for helper in item['helpers'].values():
        for operation in helper['operations']:
            if (operation.get('readback') or {}).get('invocation_ref'):
                values.add(operation['readback']['invocation_ref'])
        for episode in helper['episodes']:
            if episode.get('result'):
                values.add(episode['result']['result_ref'])
    return values


def intent(state, data, event):
    fields(data, ('generation', 'role', 'action', 'instruction'), ('review_task', 'role_faq_version'))
    item = chief.generation(state, data['generation'])
    chief.current(state, item)
    require(state['rotation']['phase'] == 'active' and instant(event['at']) < instant(state['rotation']['deadline']),
            'chief_drain_required')
    require(item['adoption'] is not None, 'chief_adoption_required')
    role = enum(data['role'], chief.ROLES)
    action = enum(data['action'], ('spawn_agent', 'followup_task', 'send_message', 'interrupt_agent'))
    instruction = evidence_text(data['instruction'], 12000)
    observation = item['observation']
    chief.fresh(event['at'], observation['checked_at'], item['adoption']['checked_at'])
    required = chief.CAPABILITIES if action == 'spawn_agent' else ('native_children',)
    require(all(observation['capabilities'][key] == 'supported' for key in required),
            'chief_native_control_unavailable')
    helper = item['helpers'].get(role)
    if helper is None:
        require(action == 'spawn_agent', 'chief_helper_unknown')
        helper = {'role': role, 'generation': item['generation'], 'url': item['url'], 'provider_id': None,
                  'native_path': '/root/' + role, 'launch_receipt': None, 'episodes': [], 'operations': [],
                  'activity': UNKNOWN, 'observed_at': None}
        item['helpers'][role] = helper
    require(not helper['operations'] or helper['operations'][-1]['outcome'] != 'unknown', 'chief_native_operation_unknown')
    require(len(helper['operations']) < 256, 'chief_native_operation_bound')
    if action == 'spawn_agent':
        require(helper['provider_id'] is None and (not helper['operations'] or
                helper['operations'][-1]['outcome'] == 'absent'), 'chief_helper_already_exists')
    else:
        require(helper['provider_id'] and helper['launch_receipt'], 'chief_helper_unconfirmed')
        chief.fresh(event['at'], helper['observed_at'], helper['launch_receipt']['checked_at'])
        if action == 'followup_task':
            require(helper['activity'] in {'idle', 'completed', 'interrupted'}, 'chief_helper_not_idle')
        elif action == 'interrupt_agent':
            require(helper['activity'] == 'running', 'chief_helper_not_running')
    if action in {'spawn_agent', 'followup_task'}:
        for prior in helper['episodes']:
            if prior.get('review_task') and not prior.get('reviewed'):
                prior_op = next(op for op in helper['operations'] if op['id'] == prior['work_operation_id'])
                require(prior_op['outcome'] == 'absent' or
                        state['tasks'][prior['review_task']]['phase'] != 'result', 'native_review_return_pending')
        require(len(helper['episodes']) < 128, 'chief_helper_episode_bound')
        episode = {'episode': len(helper['episodes']) + 1, 'work_operation_id': event['event_id'],
                   'at': event['at'], 'instruction': instruction, 'result': None, 'use': None}
        if 'review_task' in data:
            from .model import lookup
            require(role == 'evidence_acceptance', 'chief_acceptance_helper_required')
            task = lookup(state['tasks'], data['review_task'])
            require(task['phase'] == 'result', 'review_requires_result')
            episode.update(review_task=task['task_id'], result_sha256=digest(task['receipts']['result']))
        helper['episodes'].append(episode)
    else:
        require('review_task' not in data, 'chief_review_requires_work_episode')
        episode = helper['episodes'][-1]
    identity = {'run_id': state['run_id'], 'chief_id': item['chief_id'], 'generation': item['generation'],
                'url': item['url'], 'role': role, 'episode': episode['episode'], 'operation_id': event['event_id']}
    if 'review_task' in episode and action in {'spawn_agent', 'followup_task'}:
        identity.update(review_task=episode['review_task'], result_sha256=episode['result_sha256'])
    if action == 'spawn_agent':
        payload = {'identity': identity, 'role': role, 'purpose': chief.PURPOSES[role],
                   'instruction': instruction, 'source_sha256': state['chief']['source_sha256'],
                   'profile_sha256': state['chief']['profile_sha256'], 'write_scope': [],
                   'return': 'Return concrete findings, primary evidence and an owned next action to this Chief.'}
        if 'role_faq_version' in data:
            number(data['role_faq_version'], 1, 1)
            payload['role_guidance'] = 'Read sessions faq --role helper and use the same journal for protective feedback.'
        payload.update(chief.work_delivery(state))
        call = {'task_name': role, **chief.CONTROLS, 'message': chief.render_message(payload)}
    else:
        call = {'target': helper['provider_id']}
        if action != 'interrupt_agent':
            payload = {'identity': identity, 'instruction': instruction}
            if action == 'followup_task':
                payload.update(chief.work_delivery(state))
            call['message'] = chief.render_message(payload)
    helper['operations'].append({'id': event['event_id'], 'action': action, 'episode': episode['episode'],
                                  'at': event['at'], 'identity': identity, 'call': call, 'call_sha256': digest(call),
                                  'outcome': 'unknown', 'readback': None})


def readback(state, data, event):
    fields(data, ('generation', 'role', 'operation_id', 'url', 'outcome', 'checked_at', 'evidence'),
           ('provider_id', 'native_path', 'parent_path', 'invocation_ref', 'accepted_controls',
            'provider_effective', 'activity'))
    item = chief.generation(state, data['generation'])
    helper = helper_for(item, data['role'])
    matches = [op for op in helper['operations'] if op['id'] == data['operation_id']]
    require(len(matches) == 1, 'chief_native_operation_mismatch')
    operation = matches[0]
    require(operation['outcome'] == 'unknown', 'chief_native_operation_resolved')
    require(data['url'] == item['url'], 'chief_helper_lineage_mismatch')
    chief.fresh(event['at'], data['checked_at'], (operation.get('readback') or {}).get('checked_at', operation['at']))
    evidence_text(data['evidence'])
    outcome = enum(data['outcome'], ('unknown', 'absent', 'confirmed'))
    if outcome == 'confirmed':
        for key in ('provider_id', 'native_path', 'parent_path', 'invocation_ref', 'activity'):
            require(key in data, 'chief_native_receipt_incomplete')
        provider = direct_binding(item, helper, data)
        reference = evidence_text(data['invocation_ref'])
        require(reference not in known_turns(item), 'chief_native_receipt_reused')
        enum(data['activity'], ACTIVITY)
        if operation['action'] == 'spawn_agent':
            require(data.get('accepted_controls') == chief.CONTROLS, 'chief_native_controls_mismatch')
            effective = data.get('provider_effective', {key: UNKNOWN for key in chief.CONTROLS})
            fields(effective, chief.CONTROLS)
            for value in effective.values():
                string(value, 120)
            qualified = all(effective[key] in {UNKNOWN, value} for key, value in chief.CONTROLS.items())
            helper['launch_receipt'] = {'operation_id': operation['id'], 'accepted_controls': deepcopy(data['accepted_controls']),
                                         'provider_effective': deepcopy(effective), 'controls_qualified': qualified,
                                         'invocation_ref': reference, 'at': event['at'], 'checked_at': data['checked_at'],
                                         'evidence': data['evidence']}
        else:
            require('accepted_controls' not in data and 'provider_effective' not in data, 'chief_unexpected_controls')
        helper['provider_id'] = provider
        if helper['observed_at'] is None or instant(data['checked_at']) >= instant(helper['observed_at']):
            helper.update(activity=data['activity'], observed_at=data['checked_at'])
    else:
        require(not any(key in data for key in ('provider_id', 'native_path', 'parent_path', 'invocation_ref',
                                               'accepted_controls', 'provider_effective', 'activity')),
                'chief_unconfirmed_native_fields')
    operation.update(outcome=outcome, readback={**deepcopy(data), 'at': event['at'], 'event_id': event['event_id']})


def observe(state, data, event):
    fields(data, ('generation', 'role', 'url', 'provider_id', 'native_path', 'parent_path',
                   'activity', 'checked_at', 'evidence'))
    item = chief.generation(state, data['generation'])
    helper = helper_for(item, data['role'])
    require(helper['launch_receipt'] is not None, 'chief_helper_unconfirmed')
    direct_binding(item, helper, data)
    chief.fresh(event['at'], data['checked_at'], helper['observed_at'])
    evidence_text(data['evidence'])
    helper.update(activity=enum(data['activity'], ACTIVITY), observed_at=data['checked_at'],
                  latest_observation={**data, 'event_id': event['event_id'], 'at': event['at']})


def result(state, data, event):
    fields(data, ('generation', 'role', 'url', 'provider_id', 'native_path', 'parent_path', 'episode',
                   'work_operation_id', 'result_ref', 'summary', 'evidence', 'completed_at'), ('report_sha256',))
    item = chief.generation(state, data['generation'])
    helper = helper_for(item, data['role'])
    direct_binding(item, helper, data)
    require(helper['launch_receipt'] is not None, 'chief_helper_unconfirmed')
    index = number(data['episode'], 1, len(helper['episodes']))
    episode = helper['episodes'][index - 1]
    require(episode['work_operation_id'] == data['work_operation_id'] and episode['result'] is None,
            'chief_helper_result_mismatch')
    operation = next(op for op in helper['operations'] if op['id'] == episode['work_operation_id'])
    require(operation['outcome'] == 'confirmed', 'chief_native_operation_unknown')
    completed = instant(data['completed_at'])
    require(instant(episode['at']) <= completed <= instant(event['at']), 'chief_result_time')
    reference = evidence_text(data['result_ref'])
    require(reference not in known_turns(item), 'chief_result_reused')
    evidence_text(data['evidence'])
    evidence_text(data['summary'], 4000)
    if 'report_sha256' in data:
        hex_digest(data['report_sha256'])
    episode['result'] = {**deepcopy(data), 'event_id': event['event_id'], 'revision': event['revision'], 'at': event['at']}
    if episode is helper['episodes'][-1] and completed >= instant(helper['observed_at']):
        helper.update(activity='completed', observed_at=data['completed_at'])


def use(state, data, event):
    fields(data, ('generation', 'role', 'episode', 'result_id', 'disposition', 'reason', 'evidence'),
           ('decision_event', 'owner', 'next_action', 'resolves'))
    item = chief.generation(state, data['generation'])
    require(item['generation'] <= state['chief']['generation'], 'chief_generation_not_current')
    helper = helper_for(item, data['role'])
    episode = helper['episodes'][number(data['episode'], 1, len(helper['episodes'])) - 1]
    receipt = episode['result']
    require(receipt and receipt['event_id'] == data['result_id'], 'chief_use_result_mismatch')
    disposition = enum(data['disposition'], ('applied', 'rejected', 'deferred'))
    if episode['use']:
        require(episode['use']['disposition'] == 'deferred' and disposition != 'deferred' and
                data.get('resolves') == episode['use']['event_id'], 'chief_use_result_mismatch')
    else:
        require('resolves' not in data, 'chief_use_result_mismatch')
    evidence_text(data['reason'], 2000)
    evidence_text(data['evidence'])
    if disposition == 'applied':
        if episode.get('review_task'):
            require(episode.get('reviewed') == data.get('decision_event'), 'chief_review_decision_required')
        decision = state['chief']['decisions'].get(identifier(data.get('decision_event')))
        require(decision and decision['revision'] > receipt['revision'] and decision['generation'] == state['chief']['generation'],
                'chief_later_decision_required')
        require(not any(key in data for key in ('owner', 'next_action')), 'chief_unexpected_defer_fields')
    else:
        require('decision_event' not in data, 'chief_unexpected_decision')
        evidence_text(data.get('owner'))
        evidence_text(data.get('next_action'))
    episode['use'] = {**data, 'event_id': event['event_id'], 'at': event['at'],
                      'used_by': state['chief_id'], 'used_in_generation': state['chief']['generation']}
    episode.setdefault('uses', []).append(deepcopy(episode['use']))


HANDLERS = {'chief_helper_intent': intent, 'chief_helper_readback': readback,
            'chief_helper_observe': observe, 'chief_helper_result': result, 'chief_use': use}
