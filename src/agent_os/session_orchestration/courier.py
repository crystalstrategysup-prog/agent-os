"""Project-folder recovery and addressed courier receipts in the existing run journal."""

import re
from datetime import timedelta, timezone
from urllib.parse import urlsplit

from ..safeio import identifier
from .validation import enum, evidence_text, fields, instant, number, require, string, strings

EVENTS = {
    'courier_bind', 'courier_tab', 'courier_tab_intent', 'courier_tab_readback',
    'courier_queue', 'courier_send', 'courier_observe', 'courier_pass', 'courier_probe',
    'courier_pause', 'courier_resume', 'courier_estimate', 'courier_usage', 'courier_request_work',
}
VLADIVOSTOK = timezone(timedelta(hours=10))
MODES = ('chat_pro', 'chat', 'work', 'codex_cli', 'native', 'mcp')
RETRYABLE = {'queued', 'busy', 'not_sent', 'rejected_size', 'pre_call_error', 'blocked'}
PROBE_STEPS = ('assignment', 'courier_read', 'delivery', 'ack', 'worker_publication', 'courier_reread')


def _row(rows, key):
    require(identifier(key) in rows, 'courier_unknown_id')
    return rows[key]


def _pro(model):
    return isinstance(model, str) and bool(re.fullmatch(r'(?:GPT[- ]?)?(?:[0-9]+(?:\.[0-9]+)?[ -]+)?Pro', model.strip(), re.I))


def chat_address(url):
    value = string(url, 360)
    parts = urlsplit(value)
    require(parts.scheme == 'https' and parts.netloc == 'chatgpt.com' and not parts.query and
            not parts.fragment and re.fullmatch(r'/(?:g/[A-Za-z0-9_-]+/)?c/[A-Za-z0-9_-]+', parts.path),
            'invalid_conversation')
    return value


def check_new(state, events, kind, data):
    """Gate fresh intents only. Original effects and legacy events remain reconcilable."""
    if state and state.get('ctq', {}).get('paused'):
        new_work = kind in ('courier_send', 'courier_request_work', 'codex_start', 'codex_continue',
                            'codex_dispatch', 'child_plan', 'chief_helper_plan', 'chief_bootstrap_send')
        if kind in ('child_control', 'chief_helper_intent'):
            new_work = data.get('action') in ('spawn_agent', 'followup_task', 'send_message')
        require(not new_work, 'ctq_project_paused')
    if kind in ('parent', 'plan') and state:
        lanes = [data] if kind == 'parent' else data.get('lanes', [])
        for lane in lanes:
            if isinstance(lane, dict):
                parent = lane.get('parent', lane)
                if isinstance(parent, dict) and parent.get('mode') == 'work':
                    require(not str((parent.get('requested') or {}).get('model', '')).endswith('-astra'),
                            'astra_chat_pro_required')
    if kind in ('codex_start', 'codex_continue'):
        settings = [data.get('settings', {})] + [
            row.get('settings', {}) for row in data.get('jobs', []) if isinstance(row, dict)]
        require(all(isinstance(s, dict) and s.get('family') != 'astra' for s in settings),
                'astra_host_launch_forbidden')
    if kind == 'codex_dispatch' and state:
        previous = state.get('codex_sessions', {}).get(data.get('id'), {}).get('attempts', [])
        require(not previous or previous[-1].get('requested', {}).get('family') != 'astra', 'astra_host_launch_forbidden')
    if kind in ('child_plan', 'child_control') and state:
        identity = data.get('identity') or {}
        old_child = state['children'].get(data.get('child_id'), {})
        parent_id = old_child.get('parent_id') or identity.get('parent_id')
        parent = state['parents'].get(parent_id, {})
        if kind == 'child_plan' or data.get('action') in ('followup_task', 'send_message'):
            require(parent.get('mode') != 'chat', 'ordinary_chat_delegation_forbidden')
            if parent.get('mode') == 'chat_pro':
                require(_pro(parent.get('observed', {}).get('model', '')), 'courier_pro_unconfirmed')
    if kind in ('dispatch', 'go') and state:
        target = state['tasks'].get(data.get('task_id'))
        if target:
            role = target['parent_id']
            parent = state['parents'][role]
            if parent['mode'] == 'chat':
                tab = state.get('courier', {}).get('tabs', {}).get(role, {})
                require(tab.get('mode') == 'chat' and tab.get('status') == 'bound' and
                        tab.get('url') == parent.get('url') and
                        tab.get('model') == parent['requested']['model'] and
                        tab.get('effort') == parent['requested']['effort'], 'courier_chat_settings_unconfirmed')
    if kind in ('courier_queue', 'courier_probe'):
        original = next((e for e in events if e['event_id'] == data.get('source_event_id')), None)
        require(original is not None, 'courier_source_event_missing')
        if kind == 'courier_queue':
            source = original['data']
            ref = source.get('task_id') or (source.get('identity') or {}).get('task_id')
            if not ref and original['kind'] == 'plan':
                ref = next((lane.get('task', {}).get('task_id') for lane in source.get('lanes', [])
                            if (lane.get('task') or {}).get('task_id') == data.get('task_id')), None)
            require(ref == data.get('task_id'), 'courier_source_task_mismatch')
            task = _row(state['tasks'], ref)
            tab = _row(state.get('courier', {}).get('tabs', {}), data.get('role'))
            if tab['generation'] > 1:
                require(original['revision'] >= tab['generation_revision'], 'courier_stale_generation')
            if original['kind'] in ('plan', 'assign', 'ctq_claim', 'go', 'dispatch'):
                dispatched = task.get('dispatch_observation', {})
                require(not dispatched.get('url') or tab['url'] == dispatched['url'], 'courier_wrong_binding')
            if original['kind'] in ('plan', 'assign', 'ctq_claim', 'go', 'dispatch', 'return', 'chief_review', 'review'):
                require(data.get('role') == task['parent_id'], 'courier_wrong_recipient')
            elif original['kind'] == 'result':
                allowed = {state['chief_id']}
                assigned_reviewer = task.get('result_handling', {}).get('reviewer')
                if assigned_reviewer:
                    allowed.add(assigned_reviewer)
                require(data.get('role') in allowed, 'courier_wrong_recipient')
            else:
                require(data.get('role') == state['chief_id'], 'courier_wrong_recipient')
        else:
            step = data.get('step')
            allowed = {'assignment': {'assign', 'ctq_claim', 'plan'}, 'courier_read': {'ctq_cursor'},
                       'delivery': {'courier_observe'}, 'ack': {'ack'}, 'worker_publication': {'result'},
                       'courier_reread': {'ctq_cursor'}}
            require(original['kind'] in allowed.get(step, ()), 'courier_probe_source_kind')
            require(state and 'courier' in state, 'courier_binding_required')
            prior = state['courier'].get('probe', [])
            require(not prior or original['revision'] > prior[-1]['source_revision'], 'courier_probe_order')
            if step in ('courier_read', 'courier_reread') and prior:
                require(original['data']['revision'] >= prior[-1]['source_revision'], 'courier_probe_cursor_before_source')
            if step == 'delivery':
                require(original['data']['outcome'] == 'message_observed', 'courier_probe_delivery_missing')
                op = state['courier']['deliveries'][original['data']['operation_id']]
                task = _row(state['tasks'], data.get('task_id'))
                require(op['task_id'] == data.get('task_id') and op['source_event_id'] == prior[0]['source_event_id']
                        and op['role'] == task['parent_id'] and op.get('attempts') and
                        original['data'].get('attempt_id') == op['attempts'][-1]['attempt_id'], 'courier_probe_task_mismatch')
            if step == 'assignment':
                role = _row(state['tasks'], data.get('task_id'))['parent_id']
                tab = _row(state['courier']['tabs'], role)
                require(tab['generation'] == 1 or original['revision'] >= tab['generation_revision'],
                        'courier_stale_generation')
            if step in ('assignment', 'ack', 'worker_publication'):
                source = original['data']
                ref = source.get('task_id') or (source.get('identity') or {}).get('task_id')
                if original['kind'] == 'plan':
                    require(any((lane.get('task') or {}).get('task_id') == data.get('task_id')
                                for lane in source.get('lanes', [])), 'courier_probe_task_mismatch')
                else:
                    require(ref == data.get('task_id'), 'courier_probe_task_mismatch')
            require(data.get('source_revision') == original['revision'], 'courier_probe_revision')


def _bind(state, data):
    fields(data, ('project_id', 'profile', 'group', 'source_revision', 'repository', 'inputs', 'authority', 'acceptance'),
           ('project_url', 'decisions', 'courier_model', 'courier_speed'))
    require(state.get('project_work', {}).get('project_id') == identifier(data['project_id']), 'project_identity_conflict')
    for field in ('inputs', 'authority', 'acceptance', 'decisions'):
        values = strings(data.get(field, []), lambda x: string(x, 500))
        require(values or field == 'decisions', 'courier_packet_incomplete')
    for field in ('profile', 'group', 'repository', 'source_revision'):
        string(data[field], 512)
    if 'project_url' in data:
        require(re.fullmatch(r'https://chatgpt\.com/g/[A-Za-z0-9_-]+/project', string(data['project_url'])),
                'courier_project_url')
    if 'courier_model' in data or 'courier_speed' in data:
        require(data.get('courier_model') == 'gpt-6.1-terra' and data.get('courier_speed') == 'fast',
                'courier_mac_profile')
    previous = state.get('courier')
    require(previous is None, 'courier_binding_exists')
    state['courier'] = {'binding': dict(data), 'tabs': {}, 'deliveries': {}, 'tab_operations': {},
                        'probe': [], 'paused': False, 'passes': [], 'estimates': {}}


def _tab(state, ctx, data, event):
    fields(data, ('role', 'number', 'url', 'mode', 'model', 'effort', 'observed_at', 'evidence'),
           ('catalog', 'assigned_effort', 'project_url', 'title', 'opened_at', 'generation'))
    role = identifier(data['role'])
    tab = number(data['number'], 0, 10000)
    require((tab == 0) == (role == state['chief_id']), 'courier_chief_tab_number')
    url = chat_address(data['url'])
    mode = enum(data['mode'], MODES)
    model = string(data['model'], 120)
    string(data['effort'], 120)
    if mode == 'chat_pro':
        require(_pro(model), 'courier_pro_unconfirmed')
    elif mode == 'chat':
        catalog = strings(data.get('catalog', []), lambda x: string(x, 120), 128)
        require(len(catalog) >= 2 and catalog[-2] == model and
                data.get('assigned_effort') == data['effort'], 'courier_chat_settings_unconfirmed')
    if 'project_url' in ctx['binding']:
        require(data.get('project_url') == ctx['binding']['project_url'], 'courier_wrong_project')
        if '/g/' in url:
            require(url.rsplit('/c/', 1)[0] == data['project_url'].removesuffix('/project'), 'courier_wrong_project')
    require(instant(data['observed_at']) <= instant(event['at']), 'future_observation')
    evidence_text(data['evidence'])
    old = ctx['tabs'].get(role)
    generation = number(data.get('generation', old.get('generation', 1) if old else 1), 1, 100000)
    if old and generation != old['generation']:
        require(old['status'] == 'released' and generation == old['generation'] + 1
                and url != old['url'] and old['number'] == tab, 'courier_generation_requires_release')
        ctx.setdefault('previous_tabs', {}).setdefault(role, []).append(dict(old))
        if ctx['probe']:
            ctx.setdefault('previous_probes', []).append(ctx['probe'])
            ctx['probe'] = []
        old = None
    else:
        require((old and old['url'] == url and old['number'] == tab and old['status'] == 'bound')
                or (not old and generation == 1), 'courier_existing_binding')
    require(all(k == role or (v['number'] != tab and v['url'] != url) for k, v in ctx['tabs'].items()
                if v['status'] != 'released'), 'courier_tab_collision')
    opened = old['opened_at'] if old else data.get('opened_at', data['observed_at'])
    require(instant(opened) <= instant(data['observed_at']), 'courier_opened_time')
    stamp = instant(opened).astimezone(VLADIVOSTOK).strftime('%Y%m%d-%H%M')
    title = f"{tab}. {ctx['binding']['project_id']}-{role}-{stamp}"
    if 'title' in data:
        require(data['title'] == title, 'courier_tab_title')
    ctx['tabs'][role] = {**data, 'generation': generation, 'generation_revision': old['generation_revision'] if old else event['revision'], 'title': title, 'opened_at': opened, 'status': 'bound'}


def _tab_operation(ctx, data, kind):
    if kind == 'courier_tab_intent':
        fields(data, ('operation_id', 'role', 'url', 'profile', 'group', 'action', 'owner_evidence'), ('successor',))
        key = identifier(data['operation_id'])
        tab = _row(ctx['tabs'], data['role'])
        enum(data['action'], ('release', 'transfer', 'restore'))
        require(key not in ctx['tab_operations'] and tab['status'] in ('bound', 'released') and
                (tab['status'] == 'released') == (data['action'] == 'restore'), 'courier_tab_ownership')
        require(data['profile'] == ctx['binding']['profile'] and data['group'] == ctx['binding']['group']
                and data['url'] == tab['url'], 'courier_wrong_binding')
        evidence_text(data['owner_evidence'])
        if data['action'] == 'transfer':
            identifier(data.get('successor'))
        ctx['tab_operations'][key] = {**data, 'previous': tab['status'], 'outcome': 'unknown'}
        tab['status'] = 'pending'
    else:
        fields(data, ('operation_id', 'outcome', 'url', 'evidence'), ('same_url_open', 'binding_readback'))
        op = _row(ctx['tab_operations'], data['operation_id'])
        require(op['outcome'] == 'unknown' and data['url'] == op['url'], 'courier_tab_operation_mismatch')
        evidence_text(data['evidence'])
        outcome = enum(data['outcome'], ('confirmed', 'refused', 'unknown'))
        tab = ctx['tabs'][op['role']]
        if outcome == 'confirmed':
            require(data.get('same_url_open') is True, 'courier_tab_readback_required')
            expected = {'release': 'released', 'transfer': op.get('successor'), 'restore': 'bound'}[op['action']]
            require(data.get('binding_readback') == expected, 'courier_tab_readback_required')
            tab['status'] = 'released' if op['action'] == 'release' else 'bound'
            if op['action'] == 'transfer':
                tab['owner'] = op['successor']
        elif outcome == 'refused':
            tab['status'] = op['previous']
        op.update(data)


def _delivery(state, ctx, kind, data, event):
    ops = ctx['deliveries']
    if kind == 'courier_queue':
        fields(data, ('operation_id', 'task_id', 'role', 'source_event_id', 'text'))
        key = identifier(data['operation_id'])
        task = _row(state['tasks'], data['task_id'])
        tab = _row(ctx['tabs'], data['role'])
        require(tab['status'] == 'bound' and key not in ops and not any(
            op['source_event_id'] == data['source_event_id'] and op['role'] == data['role'] for op in ops.values()),
            'courier_duplicate_or_unbound')
        string(data['text'], 32768)
        ctx.get('work_requests', {}).pop(data['role'], None)
        ops[key] = {**data, 'item_id': task.get('roadmap_item'), 'url': tab['url'], 'status': 'queued',
                    'queued_at': event['at'], 'attempts': []}
        return
    op = _row(ops, data.get('operation_id'))
    if kind == 'courier_send':
        fields(data, ('operation_id', 'method', 'text'))
        require(not ctx['paused'] and op['status'] in RETRYABLE, 'courier_original_readback_required')
        tab = _row(ctx['tabs'], op['role'])
        require(tab['status'] == 'bound' and tab['url'] == op['url'], 'courier_wrong_binding')
        enum(data['method'], ('enter', 'button'))
        require(data['text'] == op['text'], 'courier_payload_changed')
        op['attempts'].append({'attempt_id': event['event_id'], 'method': data['method'], 'at': event['at']})
        op['status'] = 'unknown'
    else:
        fields(data, ('operation_id', 'outcome', 'evidence'), ('message_ref', 'text', 'url', 'calls', 'attempt_id'))
        outcome = enum(data['outcome'], ('message_observed', 'busy', 'timeout', 'unknown', 'rejected_size',
                                         'pre_call_error', 'not_sent', 'blocked'))
        evidence_text(data['evidence'])
        if op['attempts'] and op['status'] in ('unknown', 'timeout'):
            require(data.get('attempt_id') == op['attempts'][-1]['attempt_id'], 'courier_original_readback_required')
            require(outcome not in ('busy', 'blocked', 'pre_call_error', 'rejected_size'),
                    'courier_original_readback_required')
        else:
            require(op['status'] in RETRYABLE and outcome in ('busy', 'blocked', 'pre_call_error', 'rejected_size'),
                    'courier_send_observation_required')
        if outcome in ('message_observed', 'not_sent'):
            require(data.get('url') == op['url'], 'courier_wrong_binding')
        if outcome == 'message_observed':
            identifier(data.get('message_ref'))
            require(data.get('text') == op['text'] and not any(
                prior.get('url') == op['url'] and prior.get('message_ref') == data['message_ref']
                for prior in ops.values()), 'courier_message_mismatch')
            op.update(message_ref=data['message_ref'], delivered_at=event['at'])
        if 'calls' in data:
            number(data['calls'], 1, 10000)
        op.update(status=outcome, observation=dict(data))


def apply(state, kind, data, event):
    if kind == 'courier_bind':
        _bind(state, data)
        return
    require('courier' in state, 'courier_binding_required')
    ctx = state['courier']
    if kind == 'courier_tab':
        _tab(state, ctx, data, event)
    elif kind in ('courier_tab_intent', 'courier_tab_readback'):
        _tab_operation(ctx, data, kind)
    elif kind in ('courier_queue', 'courier_send', 'courier_observe'):
        _delivery(state, ctx, kind, data, event)
    elif kind == 'courier_probe':
        fields(data, ('step', 'task_id', 'source_event_id', 'source_revision', 'evidence'))
        steps = ctx['probe']
        require(len(steps) < len(PROBE_STEPS) and data['step'] == PROBE_STEPS[len(steps)] and
                (not steps or data['task_id'] == steps[0]['task_id']), 'courier_probe_sequence')
        evidence_text(data['evidence'])
        steps.append(dict(data))
    elif kind == 'courier_pass':
        fields(data, ('started_at', 'finished_at', 'roles', 'errors'), ('skipped', 'deliveries'))
        start, end = instant(data['started_at']), instant(data['finished_at'])
        require(start <= end <= instant(event['at']), 'courier_pass_time')
        previous = ctx['passes'][-1] if ctx['passes'] else None
        require(not previous or instant(previous['finished_at']) <= start, 'courier_pass_overlap')
        covered = strings(data['roles'], maximum=256)
        skipped = strings(data.get('skipped', []), maximum=256)
        require(not set(covered).intersection(skipped) and set(covered + skipped) <= ctx['tabs'].keys(),
                'courier_pass_roles')
        strings(data['errors'], evidence_text)
        for key in strings(data.get('deliveries', []), maximum=256):
            op = _row(ctx['deliveries'], key)
            require(op['role'] in covered and 'delivered_at' in op and start <= instant(op['delivered_at']) <= end,
                    'courier_pass_delivery_unconfirmed')
        ctx['passes'].append({**data, 'uninspected': sorted(ctx['tabs'].keys() - set(covered)),
                              'interval_seconds': (start - instant(previous['started_at'])).total_seconds()
                              if previous else None})
    elif kind == 'courier_estimate':
        fields(data, ('item_id', 'points', 'reason'), ('remaining_seconds',))
        if 'remaining_seconds' in data:
            number(data['remaining_seconds'], 0, 315360000)
        key = identifier(data['item_id'])
        require(key in state.get('roadmap', {}).get('items', {}), 'unknown_roadmap_item')
        number(data['points'], 1, 1000000)
        evidence_text(data['reason'])
        ctx['estimates'].setdefault(key, []).append({**data, 'at': event['at']})
    elif kind == 'courier_usage':
        fields(data, ('role', 'model', 'effort', 'speed', 'input_tokens', 'cached_input_tokens',
                      'output_tokens', 'calls', 'duration_seconds', 'evidence'), ('account_limit_percent',))
        _row(ctx['tabs'], data['role'])
        for key in ('model', 'effort', 'speed', 'evidence'):
            evidence_text(data[key])
        for key in ('input_tokens', 'output_tokens', 'calls', 'duration_seconds'):
            number(data[key], 0, 2**53 - 1)
        number(data['cached_input_tokens'], 0, data['input_tokens'])
        if 'account_limit_percent' in data:
            number(data['account_limit_percent'], 0, 100)
        ctx.setdefault('usage', []).append({**data, 'event_id': event['event_id'], 'at': event['at']})
    elif kind == 'courier_request_work':
        fields(data, ('role', 'reason'))
        role = identifier(data['role'])
        _row(ctx['tabs'], role)
        evidence_text(data['reason'])
        require(not ctx['paused'] and role not in ctx.setdefault('work_requests', {}),
                'courier_work_request_already_pending')
        require(not any(op['role'] == role and op['status'] != 'message_observed' for op in ctx['deliveries'].values()),
                'courier_delivery_pending')
        require(not any(t['parent_id'] == role and t['phase'] not in ('result','returned','accepted','withdrawn')
                        for t in state['tasks'].values()), 'courier_role_has_work')
        ctx['work_requests'][role] = event['event_id']
    elif kind in ('courier_pause', 'courier_resume'):
        fields(data, ('reason',))
        evidence_text(data['reason'])
        paused = kind == 'courier_pause'
        require(ctx['paused'] != paused, 'courier_pause_state')
        ctx['paused'] = paused
