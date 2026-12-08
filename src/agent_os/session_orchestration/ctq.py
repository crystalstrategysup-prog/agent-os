"""Personal queues over the canonical roadmap, assignments and event journal."""

from ..safeio import GateError, identifier
from . import execution, model, roadmap
from .validation import enum, evidence_text, fields, instant, number, require, strings

EVENTS = {
    'ctq_configure', 'ctq_enqueue', 'ctq_priority', 'ctq_move', 'ctq_claim',
    'ctq_pause', 'ctq_resume', 'ctq_cursor', 'ctq_cancel', 'ctq_fail', 'ctq_availability',
}


def queue_for(state, queue_id):
    return model.lookup(state.get('ctq', {}).get('queues', {}), queue_id)


def _position(state, key):
    return model.lookup(state['ctq']['items'], key)


def _latest(state):
    return {task['roadmap_item']: task for task in state['tasks'].values() if 'roadmap_item' in task}


def _status(state, key, latest, at):
    position = _position(state, key)
    item = state['roadmap']['items'][key]
    task = latest.get(key)
    phase = task and task['phase']
    if 'disposition' in position:
        return position['disposition'], position.get('reason')
    if phase and phase not in ('withdrawn', 'returned'):
        if phase == 'result':
            return ('IN_REVIEW' if task['reviews'] or task.get('result_handling') else 'RESULT_READY'), None
        return {
            'planned': 'CLAIMED', 'dispatch_unknown': 'CLAIMED', 'dispatched': 'CLAIMED',
            'ack': 'ACKNOWLEDGED', 'go_unknown': 'ACKNOWLEDGED', 'go_delivered': 'ACKNOWLEDGED',
            'running': 'RUNNING', 'accepted': 'ACCEPTED',
        }[phase], None

    if state['ctq'].get('paused'):
        return 'QUEUED', 'project_paused'
    if key in state['roadmap']['blockers']:
        return 'BLOCKED', 'roadmap_item_blocked'
    if not all(latest.get(dep, {}).get('phase') == 'accepted' for dep in item['dependencies']):
        return 'BLOCKED', 'roadmap_dependency_pending'
    if any(name not in item for name in item['requirements']['source']):
        return 'BLOCKED', 'required_source_missing'
    queue = queue_for(state, position['queue_id'])
    parent = state['parents'][queue['parent_id']]
    if not roadmap._fits(item, parent):
        return 'BLOCKED', 'roadmap_lane_mismatch'
    try:
        ensure_available(queue)
        model.active(state, parent, at)
        if model.chief.enabled(state):
            model.chief.ready_to_dispatch(state)
        if model.chief_profile.enabled(state):
            require(model.chief_profile.generation(state)['adoption'] is not None, 'chief_adoption_required')
        if state.get('supervisor_orders'):
            from .supervisor_orders import guard
            guard(state, 'assign', {'roadmap_item': key})
        model.lane_ready(parent, item['requirements']['capabilities'])
        model.check_unread_before_dispatch(state, {'parent_id': parent['parent_id'],
                                                   'ctq_queue': position['queue_id'], 'write_scope': item['write_scope']})
    except GateError as exc:
        return 'BLOCKED', str(exc)
    if state.get('codex_sessions'):
        from .codex_lanes import check_writers
        try:
            check_writers(state, item['write_scope'])
        except GateError as exc:
            return 'BLOCKED', str(exc)
    if any(execution.reserves_scope(state, other) and
           model.overlap(other['write_scope'], item['write_scope']) for other in state['tasks'].values()):
        return 'BLOCKED', 'write_scope_reserved'
    return ('REWORK' if phase == 'returned' else 'READY'), None


def _entries(state, queue_id, at):
    latest = _latest(state)
    rows = []
    for key, position in state['ctq']['items'].items():
        if position['queue_id'] != queue_id:
            continue
        status, reason = _status(state, key, latest, at)
        task = latest.get(key, {})
        rows.append({'item_id': key, 'priority': position['priority'], 'order': position['order'],
                     'status': status, 'reason': reason, 'task_id': task.get('task_id'),
                     'phase': task.get('phase'), 'dependencies': state['roadmap']['items'][key]['dependencies']})
    return sorted(rows, key=lambda row: (-row['priority'], row['order']))


def _ready(rows):
    return [row for row in rows if row['status'] in ('READY', 'REWORK')]


def _queue_view(state, key, at):
    queue = queue_for(state, key)
    rows = _entries(state, key, at)
    ready = _ready(rows)
    active = [row for row in rows if row['status'] in ('CLAIMED', 'ACKNOWLEDGED', 'RUNNING')]
    tasks = [t for t in state['tasks'].values() if t.get('ctq_queue') == key]
    current = next((t for t in tasks if execution.reserves_parent(state, t)), None)
    last = queue.get('last_event')
    return {**queue, 'queue_id': key, 'items': rows, 'ready': len(ready),
            'below_minimum': len(ready) < queue['minimum'], 'target_shortfall': max(0, queue['target'] - len(ready)),
            'worker_cursor': {'current_task': current['task_id'] if current else None,
                              'completed_attempts': sum('result' in task['receipts'] for task in tasks),
                              'next_item': ready[0]['item_id'] if ready else None,
                              'waiting': sum(r['status'] in ('READY', 'REWORK', 'QUEUED', 'BLOCKED') for r in rows),
                              'blocked_items': [r['item_id'] for r in rows if r['status'] == 'BLOCKED'],
                              'last_event': last},
            'claim_available': bool(ready and not active and not any(
                t['parent_id'] == queue['parent_id'] and execution.reserves_parent(state, t)
                for t in state['tasks'].values()))}


def view(state, at, queue_id=None):
    ctq = state.get('ctq', {})
    keys = [queue_id] if queue_id is not None else ctq.get('queues', {})
    return {'schema': 'agentos.ctq/v1', 'run_id': state['run_id'], 'project_id': state.get('project_work', {}).get('project_id'),
            'revision': state['revision'], 'paused': ctq.get('paused'),
            'courier_cursor': ctq.get('courier_cursor', {'revision': 0, 'event_id': None}),
            'queues': {key: _queue_view(state, key, at) for key in keys}}


def ensure_available(queue):
    observed = queue.get('session_observation', {})
    require(observed.get('status') not in ('UNREACHABLE', 'BLOCKED', 'UNKNOWN', 'ROTATING'),
            'ctq_session_unavailable')


def _configure(state, ctq, data):
    fields(data, ('queue_id', 'parent_id'), ('minimum', 'target', 'maximum'))
    key = identifier(data['queue_id'])
    parent = model.lookup(state['parents'], data['parent_id'])
    require(parent['rotation']['phase'] == 'active', 'ctq_parent_retired')
    existing = ctq['queues'].get(key, {})
    require(not existing or existing['parent_id'] == data['parent_id'], 'ctq_handoff_required')
    require(not any(q['parent_id'] == data['parent_id'] and k != key for k, q in ctq['queues'].items()),
            'ctq_parent_already_bound')
    minimum = number(data.get('minimum', existing.get('minimum', 3)), 0, roadmap.MAX_ITEMS)
    target = number(data.get('target', existing.get('target', 10)), minimum, roadmap.MAX_ITEMS)
    maximum = number(data.get('maximum', existing.get('maximum', roadmap.MAX_ITEMS)), target, roadmap.MAX_ITEMS)
    require(_outstanding(state, key) <= maximum, 'ctq_maximum')
    ctq['queues'][key] = {**existing, 'parent_id': parent['parent_id'], 'minimum': minimum,
                          'target': target, 'maximum': maximum}


def _outstanding(state, queue_id):
    latest = _latest(state)
    return sum(row['queue_id'] == queue_id and 'disposition' not in row and
               latest.get(key, {}).get('phase') != 'accepted'
               for key, row in state['ctq']['items'].items())


def _fits_queue(state, key, queue):
    item = model.lookup(state.get('roadmap', {}).get('items', {}), key)
    require(roadmap._fits(item, state['parents'][queue['parent_id']]), 'roadmap_lane_mismatch')
    return item


def apply(state, kind, data, event):
    require(execution.strict(state), 'ctq_requires_versioned_protocol')
    if kind == 'ctq_configure':
        ctq = state.setdefault('ctq', {'queues': {}, 'items': {}, 'sequence': 0})
        _configure(state, ctq, data)
        return
    require('ctq' in state, 'ctq_not_configured')
    ctq = state['ctq']
    if kind == 'ctq_availability':
        fields(data, ('queue_id', 'parent_id', 'status', 'evidence'))
        queue = queue_for(state, data['queue_id'])
        require(queue['parent_id'] == data['parent_id'], 'ctq_session_owner_mismatch')
        enum(data['status'], ('ACTIVE', 'WAITING', 'IDLE', 'BLOCKED', 'UNREACHABLE', 'UNKNOWN', 'ROTATING'))
        evidence_text(data['evidence'])
        queue['session_observation'] = {**data, 'at': event['at'], 'event_id': event['event_id']}
        return
    if kind == 'ctq_cursor':
        fields(data, ('revision', 'event_id'))
        # The store verifies the original event ID both on commit and replay.
        number(data['revision'], ctq.get('courier_cursor', {}).get('revision', 0), state['revision'])
        identifier(data['event_id'])
        ctq['courier_cursor'] = dict(data)
        return
    if kind in ('ctq_pause', 'ctq_resume'):
        fields(data, ('reason',))
        evidence_text(data['reason'])
        pause = kind == 'ctq_pause'
        require(bool(ctq.get('paused')) != pause, 'ctq_pause_state')
        ctq['paused'] = {'reason': data['reason'], 'event_id': event['event_id'], 'at': event['at']} if pause else None
        return

    require(state['rotation']['phase'] == 'active' and instant(event['at']) < instant(state['rotation']['deadline']),
            'chief_drain_required')
    if kind == 'ctq_enqueue':
        fields(data, ('queue_id', 'items'))
        queue = queue_for(state, data['queue_id'])
        keys = strings(data['items'], maximum=roadmap.MAX_ITEMS)
        latest = _latest(state)
        require(keys and _outstanding(state, data['queue_id']) + len(keys) <= queue['maximum'], 'ctq_maximum')
        for key in keys:
            require(key not in ctq['items'] and key not in latest, 'ctq_item_already_bound')
            item = _fits_queue(state, key, queue)
            ctq['sequence'] += 1
            ctq['items'][key] = {'queue_id': data['queue_id'], 'priority': item['priority'], 'order': ctq['sequence']}
        return
    if kind == 'ctq_claim':
        fields(data, ('queue_id', 'task_id'), ('item_id',))
        queue = queue_for(state, data['queue_id'])
        require(not ctq.get('paused'), 'ctq_project_paused')
        require(not any(t['parent_id'] == queue['parent_id'] and execution.reserves_parent(state, t)
                        for t in state['tasks'].values()), 'parent_busy')
        candidates = _ready(_entries(state, data['queue_id'], event['at']))
        require(candidates, 'ctq_no_ready_item')
        key = candidates[0]['item_id']
        require(data.get('item_id', key) == key, 'ctq_frontier_changed')
        task_id = identifier(data['task_id'])
        model.assign(state, {'task_id': task_id, 'parent_id': queue['parent_id'], 'roadmap_item': key,
                             'role_faq_version': 1, 'active_wait_version': 3}, event, ctq_claim=True)
        task = state['tasks'][task_id]
        task['ctq_queue'] = data['queue_id']
        model.ready(state, task, event['at'])
        return

    key = identifier(data.get('item_id'))
    row = _position(state, key)
    latest = _latest(state).get(key, {})
    phase = latest.get('phase')
    require('disposition' not in row and phase in (None, 'returned', 'withdrawn'), 'ctq_item_started')
    if kind == 'ctq_move':
        fields(data, ('item_id', 'queue_id'))
        queue = queue_for(state, data['queue_id'])
        _fits_queue(state, key, queue)
        require(row['queue_id'] != data['queue_id'], 'ctq_already_in_queue')
        require(_outstanding(state, data['queue_id']) < queue['maximum'], 'ctq_maximum')
        ctq['sequence'] += 1
        row.update(queue_id=data['queue_id'], order=ctq['sequence'])
    elif kind == 'ctq_priority':
        fields(data, ('item_id', 'priority'))
        row['priority'] = number(data['priority'], 0, 100)
    else:
        fields(data, ('item_id', 'reason'))
        evidence_text(data['reason'])
        require(kind == 'ctq_cancel' or (kind == 'ctq_fail' and phase == 'returned'), 'ctq_failure_release_required')
        row.update(disposition='CANCELLED' if kind == 'ctq_cancel' else 'FAILED', reason=data['reason'])


def observe_task(state, event):
    data = event['data']
    task_id = data.get('task_id') or data.get('identity', {}).get('task_id')
    task = state['tasks'].get(task_id) if isinstance(task_id, str) else None
    if task and 'ctq_queue' in task and event['kind'] in {
            'ctq_claim', 'dispatch', 'readback', 'ack', 'go', 'go_readback', 'started',
            'result', 'return', 'withdraw', 'parent_ready'}:
        queue_for(state, task['ctq_queue'])['last_event'] = {
            'task_id': task_id, 'event_id': event['event_id'], 'revision': event['revision'],
            'kind': event['kind'], 'at': event['at'],
        }


def verify_cursor(events, revision, event_id):
    require(type(revision) is int and 0 <= revision <= len(events), 'ctq_cursor_revision')
    require((revision == 0 and event_id is None) or
            (revision > 0 and events[revision - 1]['event_id'] == event_id), 'ctq_cursor_mismatch')
