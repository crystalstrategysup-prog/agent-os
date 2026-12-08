"""Whole-team planning, age decisions and explicit writer-preserving rotation."""

from ..safeio import digest, identifier
from . import codex_lanes, courier, ctq, chief, chief_helpers, chief_profile, chief_profile_review, feedback, reassignment, results, stall, supervision, supervisor_orders
from .children import child_result, control_child, plan_child, read_child
from .execution import go, go_readback, started, strict
from .model import (
    MODES,
    ROLES,
    TERMINAL,
    assign,
    configure,
    dispatch,
    init,
    lookup,
    new_parent,
    readback,
    receipt,
    supervisor_present,
)
from .roadmap import roadmap_event, roadmap_view
from .validation import (
    archive_slug,
    enum,
    evidence_text,
    fields,
    hex_digest,
    instant,
    number,
    relpath,
    require,
    string,
    strings,
    window,
)


def plan(state, data, event):
    fields(data, ('chat_pro', 'work'), ('lanes', 'active_wait_version', 'role_faq_version', 'owner_instruction'))
    if 'active_wait_version' in data:
        number(data['active_wait_version'], 1, 3)
    wanted = {'chat_pro': number(data['chat_pro'], 0, 3), 'work': number(data['work'], 0, 6)}
    require(sum(wanted.values()) > 0, 'empty_plan')
    lanes = data.get('lanes', [])
    require(isinstance(lanes, list) and len(lanes) <= 9, 'invalid_plan_lanes')
    explicit_supervisor = any(isinstance(lane, dict) and lane.get('role') == 'supervisor' for lane in lanes)
    preferred_mode = 'chat_pro' if wanted['chat_pro'] else 'work'
    named = set()
    for lane in lanes:
        fields(lane, ('parent_id', 'mode'), ('role', 'task', 'requested', 'agreement', 'supervision_policy', 'owner_instruction'))
        require('task' not in lane or isinstance(lane['task'], dict), 'invalid_plan_task')
        key = identifier(lane['parent_id'])
        require(key not in named, 'duplicate_lane')
        named.add(key)
        mode = enum(lane['mode'], MODES)
        if key in state['parents']:
            parent = state['parents'][key]
            require(parent['mode'] == mode and parent['role'] == lane.get('role', parent['role'])
                    and parent['rotation']['phase'] == 'active' and 'requested' not in lane
                    and 'supervision_policy' not in lane, 'plan_binding_conflict')
        else:
            default_role = 'supervisor' if mode == preferred_mode and not explicit_supervisor and not supervisor_present(state) and not lane.get('task', {}).get('write_scope') else 'worker'
            instruction = {k: data[k] for k in ('owner_instruction',) if k in data and mode == 'work'}
            parent = new_parent(state, {k: v for k, v in {**instruction, **lane, 'role': lane.get('role', default_role)}.items() if k != 'task'}, event['at'])
        if 'task' in lane:
            require(isinstance(lane['task'], dict) and 'parent_id' not in lane['task'], 'invalid_plan_task')
            task = {**lane['task'], 'parent_id': key}
            if 'role_faq_version' in data:
                task['role_faq_version'] = number(data['role_faq_version'], 1, 1)
            if 'active_wait_version' in data:
                if 'active_wait_version' in task:
                    number(task['active_wait_version'], 1, 3)
                task['active_wait_version'] = data['active_wait_version']
            # Every assignment has an independent nonce even in one bulk command.
            assign(state, task, {**event, 'token': digest([event['token'], key, task.get('task_id')])})
    for mode, total in wanted.items():
        live = [p for p in state['parents'].values() if p['mode'] == mode and p['rotation']['phase'] != 'handed_off']
        require(len(live) <= total, 'explicit_handoff_needed_to_reduce_team')
        index = 0
        while len(live) < total:
            index += 1
            key = ('chat' if mode == 'chat_pro' else 'work') + '-' + str(index)
            if key in state['parents']:
                continue
            role = 'supervisor' if mode == preferred_mode and not supervisor_present(state) else 'worker'
            instruction = {k: data[k] for k in ('owner_instruction',) if k in data and mode == 'work'}
            live.append(new_parent(state, {'parent_id': key, 'mode': mode, 'role': role, **instruction}, event['at']))


def timer_for(state, subject):
    if subject == state['chief_id']:
        return state['rotation']
    return lookup(state['parents'], subject)['rotation']



def recovery_digest(state, subject):
    """Bind the archived work view without invalidating it on archive/drain bookkeeping."""
    parents = {k: {name: value for name, value in p.items() if name != 'rotation'}
               for k, p in state['parents'].items() if subject == state['chief_id'] or k == subject}
    tasks = {k: t for k, t in state['tasks'].items() if t['parent_id'] in parents}
    children = {k: c for k, c in state['children'].items() if c['parent_id'] in parents}
    payload = [subject, parents, tasks, children]
    # Keep historical checkpoints byte-for-byte stable. New plans must survive
    # handoff with their original outcome/dependency and blocker semantics.
    if 'codex_sessions' in state and subject == state['chief_id']:
        payload.append(state['codex_sessions'])
    if 'ctq' in state:
        if subject == state['chief_id']:
            payload.append(state['ctq'])
        else:
            for key, queue in state['ctq']['queues'].items():
                if queue['parent_id'] == subject:
                    payload.extend([queue, {item: row for item, row in state['ctq']['items'].items()
                                            if row['queue_id'] == key}])
    if 'courier' in state and subject == state['chief_id']:
        payload.append(state['courier'])
    if 'roadmap' in state and subject == state['chief_id']:
        payload.append(state['roadmap'])
    if chief.enabled(state) and subject == state['chief_id']:
        payload.extend([chief.generation(state, subject), chief.helpers(state, subject)])
    if strict(state):
        payload.append({'protocol_version': state['protocol_version']})
    if chief_profile.enabled(state) and subject == state['chief_id']:
        payload.append(chief_profile.work_snapshot(state))
    if 'response_recoveries' in state and subject == state['chief_id']:
        payload.append(state['response_recoveries'])
    controls = {key: order for key, order in state.get('supervisor_orders', {}).items()
                if subject == state['chief_id'] or order['parent_id'] == subject}
    if controls:
        payload.append(controls)
    return digest(payload)

def rotate(state, kind, data, event):
    at = event['at']
    common = ('subject', 'evidence')
    directed = state.get('owner_reassignment') and data.get('subject') == state['chief_id']
    required = {'checkpoint': ('remaining', 'next_action'), 'drain': (), 'handoff_offer': ('successor_id',) if directed else ('successor_id', 'writers_released'),
                'handoff_ack': ('successor_id', 'offer_id', 'checkpoint_sha256', 'nonce')}[kind]
    optional = {'handoff_ack': ('url', 'surface_ref', 'observed'), 'checkpoint': ('supersedes',)}.get(kind, ())
    if directed and kind == 'handoff_offer':
        optional = ('writers_released',)
    fields(data, (*common, *required), optional)
    subject = identifier(data['subject'])
    timer = timer_for(state, subject)
    evidence = string(data['evidence'], 500)
    require(timer['phase'] != 'handed_off', 'already_handed_off')
    if kind == 'checkpoint':
        archive_slug(event['event_id'])
        if timer['offer']:
            require(data.get('supersedes') == timer['offer']['offer_id'], 'handoff_offer_pending')
            if chief.enabled(state) and subject == state['chief_id']:
                incoming = chief.generation(state, timer['offer']['successor_id'])
                require(incoming['phase'] in {'planned', 'absent'}, 'reconcile_successor_bootstrap')
                del state['chief_generations'][incoming['chief_id']]
            timer['offer'] = None
        else:
            require('supersedes' not in data, 'unknown_handoff_offer')
        remaining = string(data['remaining'], 4000)
        next_action = string(data['next_action'])
        item = {'subject': subject, 'remaining': remaining, 'next_action': next_action,
                'evidence': evidence, 'event_id': event['event_id'], 'at': at,
                'run_revision': state['revision'], 'projection_sha256': digest(state), 'work_sha256': recovery_digest(state, subject)}
        timer['checkpoint'] = {**item, 'sha256': digest(item)}
    elif kind == 'drain':
        require(timer['checkpoint'] is not None and timer['phase'] == 'active', 'checkpoint_required')
        timer['phase'] = 'draining'
    elif kind == 'handoff_offer':
        require(directed or data['writers_released'] is True, 'outgoing_writer_release_required')
        require(timer['phase'] == 'draining' and not timer['offer'], 'drain_required')
        # A directed transfer keeps the same live journal: late participant receipts
        # remain above the saved cursor without requiring another predecessor cycle.
        require(directed or timer['checkpoint']['work_sha256'] == recovery_digest(state, subject), 'checkpoint_work_changed')
        require(any(a['checkpoint_sha256'] == timer['checkpoint']['sha256'] for a in state['archives'].values()), 'durable_archive_receipt_required')
        successor = identifier(data['successor_id'])
        used = set(state['parents']) | {state['chief_id']} | {h['subject'] for h in state['handoffs']}
        require(successor not in used, 'successor_in_use')
        if subject == state['chief_id'] and chief.enabled(state):
            require(all(c['status'] == 'released' for c in chief.helpers(state, subject)), 'chief_helpers_unreleased')
            chief.prepare_generation(state, successor, predecessor=subject, checkpoint=timer['checkpoint']['sha256'])
        if subject != state['chief_id']:
            for task in state['tasks'].values():
                if task['parent_id'] != subject or task['phase'] in TERMINAL:
                    continue
                released_review = ('ctq_queue' in task and task['phase'] == 'result'
                                   and task['receipts']['result']['writers_released']
                                   and not results.pending_availability(task) and not any(results.open_operations(task)))
                require(released_review, 'parent_assignments_unreleased')
        timer['offer'] = {'offer_id': event['event_id'], 'successor_id': successor, 'nonce': event['token'],
                          'checkpoint_sha256': timer['checkpoint']['sha256'], 'evidence': evidence}
        if chief_profile.enabled(state) and subject == state['chief_id']:
            chief_profile.offered(state, event)
    else:
        offer = timer['offer']
        require(offer and all(data[k] == offer[k] for k in ('successor_id', 'offer_id', 'checkpoint_sha256', 'nonce')), 'handoff_receipt_mismatch')
        # A directed transfer keeps the same live journal: late participant receipts
        # remain above the saved cursor without requiring another predecessor cycle.
        require(directed or timer['checkpoint']['work_sha256'] == recovery_digest(state, subject), 'checkpoint_work_changed')
        successor = offer['successor_id']
        require(successor not in state['parents'] and successor != state['chief_id'], 'successor_in_use')
        next_chief = chief_profile.qualified_successor(state, successor) if chief_profile.enabled(state) and subject == state['chief_id'] else None
        timer['phase'] = 'handed_off'
        state['handoffs'].append({'subject': subject, 'at': at, 'timer': timer, 'ack_evidence': evidence})
        if subject == state['chief_id']:
            require(not any(k in data for k in optional), 'unexpected_chief_surface')
            if chief.enabled(state):
                require(chief.generation(state, successor)['phase'] == 'ack', 'successor_bootstrap_ack_required')
                chief.generation(state, subject)['phase'] = 'retired'
            state.update(chief_id=successor, rotation=window(at))
            if next_chief is not None:
                state['chief']['generation'] = next_chief['generation']
            if directed:
                state['handoffs'][-1]['owner_reassignment'] = state.pop('owner_reassignment')
        else:
            old = state['parents'][subject]
            incoming = new_parent(state, {'parent_id': successor, 'role': old['role'], 'mode': old['mode'], 'requested': old['requested'],
                                          **({k: old[k] for k in ('owner_instruction',) if k in old}),
                                          **({'agreement': old['agreement']} if old['agreement'] else {})}, at)
            configure(state, {'parent_id': successor, 'mode': old['mode'], 'url': data.get('url'), 'surface_ref': data.get('surface_ref'),
                              'observed': data.get('observed', {}), 'evidence': evidence}, at)
            for lane in state.get('ctq', {}).get('queues', {}).values():
                if lane['parent_id'] == subject:
                    lane['parent_id'] = successor
                    lane.pop('session_observation', None)
            if 'supervision_policy' in old:
                incoming['supervision_policy'] = dict(old['supervision_policy'])



def finish(state, data, at):
    fields(data, ('summary', 'evidence'), ('remaining', 'next_action') if strict(state) else ())
    timer = state['rotation']
    require(not timer['offer'] and not any(p['rotation']['offer'] for p in state['parents'].values()
                if p['rotation']['phase'] != 'handed_off'), 'handoff_offer_pending')
    require(all(codex_lanes.latest(lane)['status'] in codex_lanes.TERMINAL for lane in state.get('codex_sessions', {}).values()), 'unfinished_codex_sessions')
    require(all(t['phase'] in TERMINAL for t in state['tasks'].values()), 'unfinished_assignments')
    require(not any(list(results.open_operations(t)) for t in state['tasks'].values()), 'result_operation_pending')
    require(all('result' not in t['receipts'] or 'result_handling' in t
                for t in state['tasks'].values() if 'result_cursor_version' in state or
                'report' in t['receipts'].get('result', {})), 'result_handling_required')
    require(all(c['status'] == 'released' and c['operation']['outcome'] != 'unknown'
                for c in state['children'].values()), 'child_release_required')
    if chief_profile.enabled(state):
        for generation in state['chief']['generations'].values():
            require(not any(attempt['outcome'] == 'unknown' for attempt in generation['attempts']), 'chief_bootstrap_unknown')
            for helper in generation['helpers'].values():
                require(all(op['outcome'] != 'unknown' for op in helper['operations']), 'chief_native_operation_unknown')
                require(helper['provider_id'] is None or helper['activity'] in {'completed', 'idle', 'interrupted'},
                        'chief_helper_still_active')
    require(all(order['resolved'] for order in state.get('supervisor_orders', {}).values()),
            'supervisor_order_pending')
    if state.get('response_recoveries'):
        require(not stall.actions(state, instant(at)), 'response_recovery_pending')
    checkpoint = timer['checkpoint']
    require(checkpoint is not None, 'checkpoint_required')
    require(checkpoint['work_sha256'] == recovery_digest(state, state['chief_id']), 'checkpoint_work_changed')
    archive = next((a for a in state['archives'].values() if a['checkpoint_sha256'] == checkpoint['sha256']), None)
    require(archive is not None, 'durable_archive_receipt_required')
    completion = {'summary': string(data['summary'], 4000), 'evidence': string(data['evidence'], 500),
                  'chief_id': state['chief_id'], 'finished_at': at, 'checkpoint': checkpoint['event_id'],
                  'checkpoint_sha256': checkpoint['sha256'], 'archive_id': archive['archive_id'],
                  'archive_sha256': archive['sha256']}
    if strict(state):
        progress = roadmap_view(state, at)
        explicit_remaining = 'remaining' in data or 'next_action' in data
        completion['goal_status'] = progress['goal_status']
        incomplete_chief = chief_profile.enabled(state) and (chief_profile.view(state)['status'] != 'qualified' or chief_profile.pending_reports(state))
        if chief_profile.enabled(state):
            completion['chief_adoption'] = chief_profile.view(state)
        if progress['goal_status'] != 'accepted' or explicit_remaining or incomplete_chief:
            completion.update(remaining=string(data.get('remaining'), 4000),
                              next_action=string(data.get('next_action')))
            if progress['goal_status'] == 'accepted':
                completion['goal_status'] = 'in_progress'
    state['completion'] = completion
    timer.update(phase='completed', finished_at=at)

def reduce_event(state, run, event):
    kind, data, at = event['kind'], event['data'], event['at']
    if state is not None and 'project_host_policy' in event:
        state['project_host_policy'] = number(event['project_host_policy'], 1, 1)
    if state is not None and 'surface_policy_version' in event:
        state['surface_policy_version'] = number(event['surface_policy_version'], 1, 1)
    before = chief_profile.decision_basis(state) if state and chief_profile.enabled(state) else None
    require(state is None or state['rotation']['phase'] != 'completed' or kind in ('feedback', 'feedback_update'), 'run_completed')
    if state and state.get('supervisor_orders'):
        supervisor_orders.guard(state, kind, data)
    if state is None:
        require(kind == 'init', 'run_not_initialized')
        state = init(run, data, at, event['token'])
    elif chief_profile.enabled(state) and kind in chief_profile.HANDLERS:
        chief_profile.HANDLERS[kind](state, data, event)
    elif chief_profile.enabled(state) and kind in chief_helpers.HANDLERS:
        chief_helpers.HANDLERS[kind](state, data, event)
    elif kind in ctq.EVENTS:
        ctq.apply(state, kind, data, event)
    elif kind in courier.EVENTS:
        courier.apply(state, kind, data, event)
    elif kind in codex_lanes.EVENTS:
        codex_lanes.apply(state, kind, data, event)
    elif kind in supervisor_orders.EVENTS:
        supervisor_orders.apply(state, kind, data, event)
    elif kind in stall.EVENTS:
        stall.apply(state, kind, data, event)
    elif kind == 'supervision_set':
        fields(data, ('policy',), ('parent_id',))
        parent = data.get('parent_id')
        target = state if parent is None else lookup(state['parents'], parent)
        target['supervision_policy'] = supervision.checked_settings(data['policy'], state, parent)
    elif kind == 'upgrade':
        fields(data)
        require(state.get('protocol_version') == 2, 'upgrade_requires_v2')
        require(state['rotation']['phase'] == 'active' and not state['rotation']['offer']
                and instant(at) < instant(state['rotation']['deadline'])
                and not any(p['rotation']['offer'] for p in state['parents'].values())
                and all(t['phase'] in TERMINAL for t in state['tasks'].values())
                and all(c['status'] == 'released' for c in state['children'].values()), 'upgrade_requires_quiescence')
        state.update(protocol_version=3, chief_generations={})
        chief.prepare_generation(state, state['chief_id'])
    elif kind in ('chief_bootstrap', 'chief_bootstrap_readback', 'chief_ack', 'chief_capabilities', 'chief_helper_hold', 'chief_helper_plan'):
        chief.apply(state, kind, data, event)
    elif kind == 'chief_review':
        reviewer = chief_profile_review if chief_profile.enabled(state) else chief
        reviewer.review(state, data, event)
    elif kind == 'project_bind':
        from .project_work import bind
        bind(state, data)
    elif kind == 'owner_reassign':
        reassignment.claim(state, data, event)
    elif kind == 'feedback':
        feedback.submit(state, data, event)
    elif kind == 'feedback_update':
        feedback.update(state, data, event)
    elif kind == 'result_handled':
        results.handle(state, data, event)
    elif kind in ('parent_ready', 'result_operation_readback'):
        results.followup(state, kind, data, event)
    elif kind == 'child_result':
        child_result(state, data, event)
    elif kind in ('parent', 'plan'):
        require(state['rotation']['phase'] == 'active' and instant(at) < instant(state['rotation']['deadline']), 'chief_drain_required')
        if kind == 'parent':
            new_parent(state, data, at)
        else:
            plan(state, data, event)
    elif kind == 'configure':
        configure(state, data, at)
    elif kind == 'role':
        fields(data, ('parent_id', 'role', 'reason'))
        parent = lookup(state['parents'], data['parent_id'])
        role = enum(data['role'], ROLES)
        require(parent['rotation']['phase'] == 'active' and parent['role'] != role, 'role_change_invalid')
        require(all(t['phase'] in TERMINAL for t in state['tasks'].values() if t['parent_id'] == parent['parent_id']), 'parent_assignments_unreleased')
        require(role != 'supervisor' or not supervisor_present(state), 'supervisor_exists')
        string(data['reason'])
        parent['role'] = role
    elif kind == 'review':
        fields(data, ('task_id', 'reviewer_task', 'verdict', 'verification', 'evidence'), ('child_id', 'resolves'))
        target = lookup(state['tasks'], data['task_id'])
        reviewer = lookup(state['tasks'], data['reviewer_task'])
        require(target['phase'] in {'running', 'result'} and reviewer['phase'] == 'running', 'review_not_active')
        if 'child_id' in data:
            child = lookup(state['children'], data['child_id'])
            require(child['task_id'] == reviewer['task_id'] and child['role'] == 'supervisor' and child['status'] == 'bound', 'reviewer_not_independent')
        else:
            require(reviewer['role'] == 'supervisor' and target['parent_id'] != reviewer['parent_id'], 'reviewer_not_independent')
        enum(data['verdict'], ('pass', 'fail', 'partial', 'unknown'))
        if strict(state) and data['verdict'] == 'pass':
            evidence_text(data['verification'], 2048)
            evidence_text(data['evidence'])
        else:
            string(data['verification'])
            string(data['evidence'], 500)
        resolves = strings(data.get('resolves', []))
        require(not resolves or data['verdict'] == 'pass', 'review_resolution_requires_pass')
        require(all(key in target['open_reviews'] for key in resolves), 'review_resolution_not_open')
        target['open_reviews'] = [key for key in target['open_reviews'] if key not in resolves]
        if data['verdict'] != 'pass':
            target['open_reviews'].append(event['event_id'])
        target['reviews'].append({**data, 'event_id': event['event_id'], 'at': at})
    elif kind == 'assign':
        assign(state, data, event)
    elif kind in ('roadmap', 'roadmap_block', 'roadmap_unblock', 'roadmap_unmet', 'roadmap_probe'):
        require(strict(state), 'roadmap_requires_protocol_v2')
        require(state['rotation']['phase'] == 'active' and instant(at) < instant(state['rotation']['deadline']), 'chief_drain_required')
        roadmap_event(state, kind, data, event)
    elif kind == 'withdraw':
        fields(data, ('task_id', 'reason'))
        task = lookup(state['tasks'], data['task_id'])
        require(task['phase'] == 'planned', 'withdraw_requires_undispatched')
        string(data['reason'])
        task['phase'] = 'withdrawn'
    elif kind == 'dispatch':
        dispatch(state, data, event)
    elif kind == 'readback':
        readback(state, data, at)
    elif kind == 'go':
        go(state, data, event)
    elif kind == 'go_readback':
        go_readback(state, data, at)
    elif kind == 'started':
        started(state, data, at)
    elif kind in ('ack', 'running', 'result', 'accept', 'return'):
        receipt(state, kind, data, at)
    elif kind == 'child_plan':
        plan_child(state, data, event)
    elif kind == 'child_control':
        control_child(state, data, event)
    elif kind == 'child_readback':
        read_child(state, data, at)
    elif kind in ('checkpoint', 'drain', 'handoff_offer', 'handoff_ack'):
        rotate(state, kind, data, event)
    elif kind == 'finish':
        finish(state, data, at)
    elif kind == 'archive':
        fields(data, ('checkpoint', 'checkpoint_sha256', 'sha256', 'archive_path', 'archive_id', 'readback'))
        key = relpath(data['archive_id'])
        binding = key.split('/')
        require(len(binding) == 3 and binding[1:] == [state['run_id'], data['checkpoint']], 'archive_identity_mismatch')
        project, run_id, checkpoint_id = (archive_slug(part) for part in binding)
        sha256 = hex_digest(data['sha256'])
        require(data['archive_path'] == f'objects/{project}/{run_id}/{checkpoint_id}--{sha256}.zip', 'archive_path_mismatch')
        string(data['readback'], 500)
        require(key not in state['archives'], 'archive_id_conflict')
        checkpoint = identifier(data['checkpoint'])
        timers = [state['rotation'], *(p['rotation'] for p in state['parents'].values()), *(h['timer'] for h in state['handoffs'])]
        require(any(t['checkpoint'] and t['checkpoint']['event_id'] == checkpoint and t['checkpoint']['sha256'] == data['checkpoint_sha256'] for t in timers), 'checkpoint_unknown')
        state['archives'][key] = {**data, 'at': at}
    else:
        require(False, 'unknown_event_kind')
    if 'ctq' in state:
        ctq.observe_task(state, event)
    state['revision'] = event['revision']
    if chief_profile.enabled(state) and before is not None:
        chief_profile.remember_decision(state, event, before)
    return state
