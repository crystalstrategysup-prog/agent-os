"""Recovery decisions for an external observer of a selected ChatGPT response.

All evidence is supplied by a supported observer. This reducer performs no I/O.
"""
import hashlib
from datetime import timedelta

from ..safeio import identifier
from .validation import (
    conversation,
    enum,
    evidence_text,
    fields,
    hex_digest,
    instant,
    number,
    require,
    string,
    strings,
)

EFFECTS = {'response_stop', 'response_continue'}
EVENTS = EFFECTS | {'response_watch', 'response_policy', 'response_observe', 'response_notified',
                    'response_stop_readback', 'response_reconciled', 'response_continue_readback'}
PERMISSIONS = {'authorized', 'approval_required', 'revoked', 'uncovered', 'human_required',
               'authority_change', 'unknown_effect'}
BINDING = ('url', 'surface_ref', 'document_ref', 'turn_ref')


def message_sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def continuation_message(case, new_chat):
    if not new_chat:
        return case['message']
    return (case['message'] + '\n\nContinue from the existing run checkpoint. Preserve the original workers and '
            'operation IDs. Until their results and writer release are reconciled, perform only read-only or '
            'disjoint work. Original operations: ' + ', '.join(case['original_operations']))


def policy(data):
    fields(data, ('stop', 'continuation', 'notification', 'evidence'))
    return {'stop': enum(data['stop'], PERMISSIONS), 'continuation': enum(data['continuation'], PERMISSIONS),
            'notification': enum(data['notification'], ('report_deviations', 'routine')),
            'evidence': evidence_text(data['evidence'])}


def binding(data):
    return {'url': conversation(data['url']), **{k: string(data[k], 240) for k in BINDING[1:]}}


def is_idle_generation(obs):
    return (obs['generation'] == 'generating' or (obs['generation'] == 'unknown' and obs.get('ui_limit'))) and obs['work_cue'] == 'idle'


def observe(case, data, event):
    fields(data, ('generation', 'work_cue', 'answer_sha256', 'tools_sha256', 'stop_available',
                  'observed_at', 'evidence', 'visible_turn_ref'), ('reasoning_sha256', 'files_sha256', 'ui_limit'))
    current = case.get('stall_policy_version') == 3
    for key in ('reasoning_sha256', 'files_sha256'):
        if key in data:
            hex_digest(data[key])
    if 'ui_limit' in data:
        enum(data['ui_limit'], ('429', 'limit'))
        require(data['generation'] not in ('stopped', 'completed'), 'ui_limit_is_not_backend_completion')
    string(data['visible_turn_ref'], 240)
    at = instant(data['observed_at'])
    require(0 <= (instant(event['at']) - at).total_seconds() <= 300, 'stale_response_observation')
    enum(data['generation'], ('generating', 'stopped', 'completed', 'waiting_user', 'unknown'))
    enum(data['work_cue'], ('active', 'idle', 'unknown'))
    hex_digest(data['answer_sha256'])
    hex_digest(data['tools_sha256'])
    require(type(data['stop_available']) is bool, 'stop_control_observation_required')
    previous = case.get('observation')
    evidence_text(data['evidence'])
    if previous:
        require(at > instant(previous['observed_at']) and data['evidence'] != previous['evidence'],
                'distinct_response_observation_required')
    quiet = (previous and is_idle_generation(data) and is_idle_generation(previous)
             and all(data[k] == previous[k] for k in ('answer_sha256', 'tools_sha256')))
    if current:
        quiet = quiet and all(key in data and data[key] == previous.get(key) for key in ('reasoning_sha256', 'files_sha256'))
    if not quiet:
        case['steady_since'] = data['observed_at']
        if not case['stops']:
            case['notice'] = None
    case['observation'] = dict(data)
    return data


def exhausted_stops(case, now):
    stops = case['stops']
    obs = case.get('observation')
    return (case.get('stall_policy_version') == 3 and len(stops) == 2 and obs
            and obs['visible_turn_ref'] == case['binding']['turn_ref']
            and obs['generation'] not in ('completed', 'waiting_user')
            and obs['work_cue'] == 'idle' and 'files_sha256' in obs and 'reasoning_sha256' in obs
            and 0 <= (now - instant(obs['observed_at'])).total_seconds() <= 300
            and (instant(obs['observed_at']) - instant(stops[-1]['at'])).total_seconds() >= 60
            and all(obs.get(key) == value for key, value in stops[-1].get('progress_at_stop', {}).items()))


def decide(case, now):
    """Return the next permissible step for this response only."""
    if case.get('continuation'):
        return {'unknown': 'reconcile_original_continuation', 'delivered': 'observe_continuation_start',
                'started': 'resumed'}[case['continuation']['outcome']]
    stops = case['stops']
    obs = case.get('observation')
    if obs and obs['visible_turn_ref'] != case['binding']['turn_ref']:
        return 'reconcile_original_stop' if stops and stops[-1]['outcome'] == 'unknown' else 'response_replaced'
    if exhausted_stops(case, now):
        if not case.get('reconciliation'):
            return 'reconcile_original_effects'
        return 'start_checkpoint_chat' if case['policy']['continuation'] == 'authorized' else 'await_continuation_authority'
    if stops and stops[-1]['outcome'] == 'unknown':
        return 'reconcile_original_stop'
    if obs and obs['generation'] in {'completed', 'waiting_user'}:
        return 'response_completed' if obs['generation'] == 'completed' else 'response_waiting_user'
    if stops and stops[-1]['outcome'] == 'stopped':
        if (obs['generation'] != 'stopped' or obs['stop_available']
                or (now - instant(obs['observed_at'])).total_seconds() > 300):
            return 'observe_response'
        if not case.get('reconciliation'):
            return 'reconcile_original_effects'
        if any(o['needs_decision'] for o in case['reconciliation']['operations']):
            return 'await_affected_effect_decision'
        return 'send_checkpoint_continuation' if case['policy']['continuation'] == 'authorized' else 'await_continuation_authority'
    if not obs:
        return 'observe_response'
    if stops and obs['generation'] == 'stopped':
        return 'reconcile_original_stop'
    if not is_idle_generation(obs) or not obs['stop_available']:
        return 'observe_response'
    if (now - instant(obs['observed_at'])).total_seconds() > 300:
        return 'observe_response'
    quiet_seconds = (instant(obs['observed_at']) - instant(case['steady_since'])).total_seconds()
    version = case.get('stall_policy_version')
    if version == 3:
        if 'files_sha256' not in obs or 'reasoning_sha256' not in obs or quiet_seconds <= 300:
            return 'observe_response'
    elif (quiet_seconds < 300 if version == 2 else quiet_seconds <= 600):
        return 'observe_response'
    if not case['notice']:
        return 'notify_owner'
    if case['policy']['stop'] != 'authorized':
        return 'await_stop_authority'
    if not stops:
        return 'stop_response'
    stop_age = (instant(obs['observed_at']) - instant(stops[0]['at'])).total_seconds()
    if case.get('stall_policy_version') in (2, 3):
        stop_age = round(stop_age)
    if len(stops) >= 2 or stop_age < 60:
        return 'observe_response'
    return 'stop_response'


def actions(state, now):
    pending = []
    for key, case in state.get('response_recoveries', {}).items():
        decision = decide(case, now)
        for op in (case.get('reconciliation') or {}).get('operations', []):
            if op['status'] in {'unknown', 'running'}:
                pending.append({'action': 'reconcile_recovery_operation', 'recovery_id': key,
                                **case['binding'], 'operation_id': op['operation_id'], 'status': op['status']})
        if decision in {'resumed', 'response_completed', 'response_waiting_user', 'response_replaced'}:
            continue
        row = {'action': decision, 'recovery_id': key, **case['binding']}
        if (case.get('stall_policy_version') in (2, 3) and case['stops']
                and case['stops'][-1]['outcome'] in ('unknown', 'still_generating')):
            # Browser Stop is asynchronous. An earlier conclusive observation remains valid.
            row['next_check_at'] = (instant(case['stops'][-1]['at']) + timedelta(seconds=60)).isoformat()
        if case.get('stall_policy_version') == 3:
            row['reload_allowed'] = False
        if decision == 'start_checkpoint_chat':
            row.update(destination_mode='chat_pro', run_id=state['run_id'], checkpoint_sha256=case['checkpoint_sha256'],
                       message_sha256=message_sha(continuation_message(case, True)),
                       original_operations=case['original_operations'][:], writers_released=False)
        if decision == 'reconcile_original_stop':
            row['attempt_id'] = case['stops'][-1]['attempt_id']
        elif decision in {'reconcile_original_continuation', 'observe_continuation_start'}:
            row['attempt_id'] = case['continuation']['attempt_id']
        elif decision == 'reconcile_original_effects':
            row['operation_ids'] = case['original_operations'][:]
        elif decision == 'await_affected_effect_decision':
            row['operation_ids'] = [op['operation_id'] for op in case['reconciliation']['operations']
                                    if op['needs_decision']]
        elif decision in {'await_stop_authority', 'await_continuation_authority'}:
            target = 'stop' if decision == 'await_stop_authority' else 'continuation'
            row['reason'] = case['policy'][target]
        pending.append(row)
    return pending


def apply(state, kind, data, event):
    key = identifier(data.get('recovery_id'))
    rows = state.setdefault('response_recoveries', {})
    if kind == 'response_watch':
        fields(data, ('recovery_id', *BINDING, 'observer', 'policy', 'checkpoint', 'checkpoint_sha256',
                      'continuation', 'operations'), ('stall_policy_version',))
        target = binding(data)
        require(key not in rows and not any(
            (c['binding']['url'], c['binding']['turn_ref']) == (target['url'], target['turn_ref'])
            for c in rows.values()), 'response_already_watched')
        rows[key] = {'binding': target, 'observer': identifier(data['observer']), 'policy': policy(data['policy']),
                     'checkpoint': evidence_text(data['checkpoint']), 'checkpoint_sha256': hex_digest(data['checkpoint_sha256']),
                     'message': string(data['continuation'], 4000), 'original_operations': strings(data['operations']),
                     'stops': [], 'notice': None}
        if 'stall_policy_version' in data:
            rows[key]['stall_policy_version'] = number(data['stall_policy_version'], 2, 3)
        return
    require(key in rows, 'response_watch_missing')
    case = rows[key]
    fields(data, ('recovery_id', *BINDING, 'details'))
    require(binding(data) == case['binding'], 'response_target_changed')
    details = data['details']
    action = decide(case, instant(event['at']))
    if kind == 'response_policy':
        case['policy'] = policy(details)
    elif kind == 'response_observe':
        observe(case, details, event)
    elif kind == 'response_notified':
        fields(details, ('evidence',))
        require(action == 'notify_owner', 'response_notice_not_due')
        case['notice'] = evidence_text(details['evidence'])
    elif kind == 'response_stop':
        fields(details)
        require(action == 'stop_response', 'response_stop_not_authorized')
        stop = {'attempt_id': event['event_id'], 'at': event['at'], 'outcome': 'unknown'}
        if case.get('stall_policy_version') == 3:
            stop['progress_at_stop'] = {k: case['observation'].get(k) for k in
                                        ('answer_sha256', 'tools_sha256', 'files_sha256', 'reasoning_sha256')}
        case['stops'].append(stop)
    elif kind == 'response_stop_readback':
        fields(details, ('attempt_id', 'outcome', 'observation'))
        stops = case['stops']
        require(stops and stops[-1]['attempt_id'] == details['attempt_id']
                and stops[-1]['outcome'] in {'unknown', 'still_generating'}, 'response_stop_attempt_mismatch')
        obs = observe(case, details['observation'], event)
        require(instant(obs['observed_at']) >= instant(stops[-1]['at']), 'response_stop_observation_predates_attempt')
        outcome = enum(details['outcome'], ('unknown', 'still_generating', 'stopped', 'completed', 'waiting_user', 'replaced'))
        if outcome == 'replaced':
            require(obs['visible_turn_ref'] != case['binding']['turn_ref'], 'same_response_still_selected')
        elif outcome != 'unknown':
            require(obs['visible_turn_ref'] == case['binding']['turn_ref'], 'response_turn_changed')
        if outcome in {'completed', 'waiting_user'}:
            require(obs['generation'] == outcome, 'response_terminal_state_unproven')
        if outcome == 'stopped':
            require(obs['generation'] == 'stopped' and not obs['stop_available'], 'same_document_stop_unproven')
        if outcome == 'still_generating':
            require(obs['generation'] == 'generating', 'same_document_still_generating_unproven')
        stops[-1].update(outcome=outcome, evidence=obs['evidence'])
    elif kind == 'response_reconciled':
        fields(details, ('evidence', 'operations'))
        require(case['stops'] and (case['stops'][-1]['outcome'] == 'stopped' or exhausted_stops(case, instant(event['at']))),
                'response_stop_readback_required')
        ops = details['operations']
        require(isinstance(ops, list) and len(ops) <= 128, 'invalid_recovery_operations')
        for op in ops:
            fields(op, ('operation_id', 'status', 'needs_decision', 'evidence'))
            identifier(op['operation_id'])
            enum(op['status'], ('unknown', 'running', 'completed', 'absent'))
            require(type(op['needs_decision']) is bool, 'effect_decision_required')
            evidence_text(op['evidence'])
        ids = [op['operation_id'] for op in ops]
        previous = (case.get('reconciliation') or {}).get('operations', [])
        require(len(ids) == len(set(ids)) and set(case['original_operations']) | {op['operation_id'] for op in previous}
                <= set(ids), 'original_operation_missing')
        case['reconciliation'] = {'operations': ops, 'evidence': evidence_text(details['evidence'])}
    elif kind == 'response_continue':
        fields(details, ('checkpoint_sha256', 'message_sha256'), ('new_chat',))
        new_chat = 'new_chat' in details
        expected = 'start_checkpoint_chat' if new_chat else 'send_checkpoint_continuation'
        require(action == expected and details['checkpoint_sha256'] == case['checkpoint_sha256']
                and details['message_sha256'] == message_sha(continuation_message(case, new_chat)), 'checkpoint_continuation_not_authorized')
        if new_chat:
            target = details['new_chat']
            fields(target, ('mode', 'surface_ref'))
            require(target['mode'] == 'chat_pro' and identifier(target['surface_ref']) != case['binding']['surface_ref'],
                    'fresh_chat_surface_required')
        case['continuation'] = {'attempt_id': event['event_id'], 'message_sha256': details['message_sha256'],
                                'outcome': 'unknown'}
        if new_chat:
            case['continuation']['new_chat'] = dict(details['new_chat'])
    elif kind == 'response_continue_readback':
        fields(details, ('attempt_id', 'outcome', 'evidence'), ('message_sha256', 'user_ref', 'activity_ref', 'url', 'surface_ref'))
        send = case.get('continuation')
        require(send and send['attempt_id'] == details['attempt_id'] and send['outcome'] != 'started',
                'response_continuation_attempt_mismatch')
        outcome = enum(details['outcome'], ('unknown', 'delivered', 'started'))
        evidence_text(details['evidence'])
        if outcome == 'unknown':
            require(send['outcome'] == 'unknown', 'response_delivery_already_observed')
        else:
            if 'new_chat' in send:
                url = conversation(details.get('url'))
                require(url != case['binding']['url'] and url == send.get('url', url)
                        and details.get('surface_ref') == send['new_chat']['surface_ref'], 'fresh_chat_binding_required')
            require(details.get('message_sha256') == send['message_sha256'], 'response_continuation_digest_differs')
            user_ref = evidence_text(details.get('user_ref'))
            require(user_ref != case['binding']['turn_ref'] and send.get('user_ref', user_ref) == user_ref,
                    'response_user_readback_mismatch')
            if outcome == 'started':
                activity = evidence_text(details.get('activity_ref'))
                require(activity not in {user_ref, case['binding']['turn_ref']}, 'response_start_unproven')
        send.update(details)
