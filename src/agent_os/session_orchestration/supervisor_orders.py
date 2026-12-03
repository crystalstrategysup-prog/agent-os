"""Deadline and scope of an explicit supervisor instruction. No provider I/O."""
from datetime import timedelta

from ..safeio import identifier
from . import chief_profile, stall
from .model import task_receipt
from .validation import enum, evidence_text, fields, instant, overlap, require, strings

EFFECTS = {'supervisor_order', 'supervisor_order_effect'}
EVENTS = EFFECTS | {'supervisor_order_readback'}
CONTROL = {'stop': 'stopped', 'checkpoint': 'checkpointed', 'restart': 'restarted'}


def _open(state):
    return (o for o in state.get('supervisor_orders', {}).values() if not o['resolved'])


def _issue(state, data, event):
    fields(data, ('identity', 'issuer', 'action', 'evidence', 'operations'),
           ('child_id', 'helper_role', 'delegation_evidence', 'checkpoint_by', 'report_by', 'target'))
    task = task_receipt(state, data)
    require(task['phase'] not in {'accepted', 'returned', 'withdrawn'}, 'supervisor_target_closed')
    parent = task['parent_id']
    child_id = data.get('child_id')
    child = None
    if child_id is not None:
        child = state['children'].get(identifier(child_id))
        require(child and child['task_id'] == task['task_id'] and child['status'] != 'released', 'supervisor_child_binding')
    if 'target' in data:
        require(not child_id, 'supervisor_effect_target')
        stall.binding(fields(data['target'], stall.BINDING))
    issuer = data['issuer']
    if 'helper_role' in data or 'delegation_evidence' in data:
        evidence_text(data.get('delegation_evidence'))
        helper = chief_profile.generation(state)['helpers'].get(identifier(data.get('helper_role')))
        require(helper and helper.get('provider_id') and issuer == helper['native_path'] and
                helper.get('launch_receipt', {}).get('controls_qualified'), 'supervisor_helper_binding')
    else:
        require(issuer == state['chief_id'] or (child is not None and issuer == parent), 'supervisor_authority')
    require(all(o['task_id'] != task['task_id'] or
                (child_id and o.get('child_id') and o['child_id'] != child_id) for o in _open(state)),
            'supervisor_order_already_open')
    action = enum(data['action'], CONTROL)
    ops = strings(data['operations'])
    evidence_text(data['evidence'])
    now = instant(event['at'])
    checkpoint_by = instant(data['checkpoint_by']) if 'checkpoint_by' in data else now + timedelta(seconds=120)
    report_by = instant(data['report_by']) if 'report_by' in data else now + timedelta(seconds=180)
    require(now < checkpoint_by <= now + timedelta(seconds=120) and checkpoint_by <= report_by <= now + timedelta(seconds=180),
            'supervisor_order_time_budget')
    order = {**data, 'order_id': event['event_id'], 'parent_id': parent, 'task_id': task['task_id'],
             'action': action, 'write_scope': list((child or task)['write_scope']), 'operations': ops,
             'issued_at': event['at'], 'checkpoint_by': checkpoint_by.isoformat(),
             'report_by': report_by.isoformat(), 'resolved': False,
             'checkpoint': None, 'report': None, 'effects': []}
    state.setdefault('supervisor_orders', {})[event['event_id']] = order


def _effect(state, data, event):
    fields(data, ('order_id', 'identity', 'effect', 'target', 'evidence'), ('child_id', 'previous_stop', 'observed_at', 'visible_turn_ref'))
    order = _bound_order(state, data)
    now = instant(event['at'])
    effect = enum(data['effect'], (order['action'], 'checkpoint'))
    task = task_receipt(state, data)
    closed = {'result', 'accepted', 'returned', 'withdrawn'}
    replaced = any(t['parent_id'] == task['parent_id'] and t['episode'] > task['episode'] and
                   t['phase'] != 'planned' for t in state['tasks'].values())
    require(task['phase'] not in closed and not replaced, 'supervisor_target_closed')
    parent = state['parents'][order['parent_id']]
    if order.get('child_id'):
        child = state['children'][order['child_id']]
        target = fields(data['target'], ('child_id', 'provider_id', 'session_id', 'path'))
        require(child['provider_id'] and (child['status'] != 'released' or effect == 'restart') and
                target == {k: child[k] for k in target},
                'supervisor_effect_target')
    else:
        target = stall.binding(fields(data['target'], stall.BINDING))
        require(parent.get('url') and target['url'] == parent['url'] and
                target['surface_ref'] == parent['surface_ref'], 'supervisor_effect_target')
        observed = next((t['assistant_ref'] for name in ('go_readback', 'readback')
                         if (t := task['receipts'].get(name)) and t.get('outcome') == 'delivered'), None)
        if observed:
            require(target['turn_ref'] == observed, 'supervisor_response_changed')
        if order.get('target'):
            require(order['target'] == target, 'supervisor_response_changed')
        require(observed or order.get('target'), 'supervisor_original_response_required')
        if 'visible_turn_ref' in data:
            require(data['visible_turn_ref'] == target['turn_ref'], 'supervisor_response_changed')
        if 'observed_at' in data:
            require(0 <= (now - instant(data['observed_at'])).total_seconds() <= 300, 'supervisor_observation_stale')
    require(not order['report'] or effect == 'stop' and order['effects'], 'supervisor_order_reported')
    evidence_text(data['evidence'])
    previous = [e for e in order['effects'] if e['effect'] == effect]
    if previous:
        require(effect == 'stop' and len(previous) == 1 and previous[0]['target'] == target and
                not order['checkpoint'], 'supervisor_effect_already_issued')
        prior = fields(data.get('previous_stop'), ('attempt_id', 'performed_at', 'observed_at', 'generation',
                                                  'stop_available', 'evidence'))
        performed, observed = instant(prior['performed_at']), instant(prior['observed_at'])
        require(prior['attempt_id'] == previous[0]['attempt_id'] and instant(previous[0]['at']) <= performed and
                observed <= now and round((observed - performed).total_seconds()) >= 60 and prior['generation'] == 'generating' and
                prior['stop_available'] is True, 'supervisor_second_stop_evidence')
        evidence_text(prior['evidence'])
    else:
        require('previous_stop' not in data, 'supervisor_unexpected_stop_readback')
    if effect == 'restart':
        require(order['checkpoint'] and not order['report'] and _released_children(state, order),
                'supervisor_restart_before_quiescence')
    order['effects'].append({**data, 'attempt_id': event['event_id'], 'at': event['at']})


def _bound_order(state, data):
    order = state.get('supervisor_orders', {}).get(identifier(data['order_id']))
    require(order and not order['resolved'] and data['identity'] == order['identity'] and
            data.get('child_id') == order.get('child_id'), 'supervisor_readback_binding')
    return order


def _released_children(state, order):
    return all(c['status'] == 'released' for c in state['children'].values()
               if c['task_id'] == order['task_id'] and (not order.get('child_id') or c['child_id'] == order['child_id']))


def apply(state, kind, data, event):
    if kind == 'supervisor_order':
        return _issue(state, data, event)
    if kind == 'supervisor_order_effect':
        return _effect(state, data, event)
    fields(data, ('order_id', 'identity', 'outcome', 'evidence', 'writers_released', 'operations'),
           ('checkpoint_ref', 'restart_ref', 'child_id'))
    order = _bound_order(state, data)
    outcome = enum(data['outcome'], ('quiesced', 'pending', 'unknown', CONTROL[order['action']]))
    require(type(data['writers_released']) is bool, 'supervisor_writer_state')
    evidence_text(data['evidence'])
    rows = data['operations']
    require(isinstance(rows, list) and len(rows) <= 64, 'supervisor_operation_readback')
    for row in rows:
        fields(row, ('operation_id', 'status', 'evidence'))
        identifier(row['operation_id'])
        enum(row['status'], ('completed', 'absent', 'running', 'unknown'))
        evidence_text(row['evidence'])
    ids = {r['operation_id'] for r in rows}
    require(len(ids) == len(rows) and set(order['operations']) <= ids, 'supervisor_original_operations')
    order['operations'] = sorted(ids)
    ready = data['writers_released'] and _released_children(state, order) and all(r['status'] in ('completed', 'absent') for r in rows)
    receipt = {**data, 'at': event['at']}
    if 'checkpoint_ref' in data:
        evidence_text(data['checkpoint_ref'])
    if 'restart_ref' in data:
        require(outcome == 'restarted', 'supervisor_restart_outcome')
        evidence_text(data['restart_ref'])
    if outcome == 'quiesced':
        require(ready and data.get('checkpoint_ref') and not order['checkpoint'], 'supervisor_quiesce_proof')
        order['checkpoint'] = receipt
        return
    if outcome not in ('pending', 'unknown'):
        require(ready and (data.get('checkpoint_ref') or order['checkpoint']), 'supervisor_checkpoint_evidence')
        if outcome == 'restarted':
            require(order['checkpoint'] and data.get('restart_ref'), 'supervisor_restart_evidence')
    order['resolved'] = outcome not in ('pending', 'unknown')
    order['report'] = receipt


def deadlines(state, parent=None):
    for order in _open(state):
        if parent is not None and order['parent_id'] != parent:
            continue
        if order['effects'] and order['effects'][-1]['effect'] == 'stop':
            yield (instant(order['effects'][-1]['at']) + timedelta(seconds=60)).isoformat()
        if not order['report']:
            if not order['checkpoint']:
                yield order['checkpoint_by']
            yield order['report_by']


def actions(state, now):
    tasks = []
    for order in _open(state):
        if order['report']:
            action = 'reconcile_supervisor_order'
        elif now >= instant(order['report_by']):
            action = 'report_supervisor_order_status'
        elif order['checkpoint'] or now >= instant(order['checkpoint_by']):
            action = 'report_supervisor_order'
        else:
            action = 'quiesce_supervisor_work'
        timing = {}
        if order['effects'] and order['effects'][-1]['effect'] == 'stop':
            timing['stop_confirmation_check_at'] = (instant(order['effects'][-1]['at']) + timedelta(seconds=60)).isoformat()
        tasks.append({'action': action, **timing, **{k: order[k] for k in ('order_id', 'parent_id', 'task_id',
                      'identity', 'checkpoint_by', 'report_by', 'operations')},
                      **({'child_id': order['child_id']} if order.get('child_id') else {})})
    return tasks


def guard(state, kind, data):
    if kind not in ('assign', 'dispatch', 'go', 'child_plan', 'child_control'):
        return
    identity = data.get('identity', {})
    task_id = data.get('task_id') or identity.get('task_id')
    child = state.get('children', {}).get(data.get('child_id'), {})
    if kind == 'child_control':
        if data.get('action') not in ('followup_task', 'send_message'):
            return
        task_id = child.get('task_id')
    task = state.get('tasks', {}).get(task_id, {})
    paths = data.get('write_scope', task.get('write_scope', ()))
    if kind == 'assign' and data.get('roadmap_item'):
        item = (state.get('roadmap') or {}).get('items', {}).get(data['roadmap_item'], {})
        paths = item.get('write_scope', paths)
    if kind == 'child_control':
        paths = child.get('write_scope', ())
    for order in _open(state):
        direct = order['task_id'] == task_id and (not order.get('child_id') or
                 data.get('child_id') == order['child_id'] or kind in ('dispatch', 'go'))
        require(not direct and not overlap(paths, order['write_scope']), 'supervisor_order_scope_held')
