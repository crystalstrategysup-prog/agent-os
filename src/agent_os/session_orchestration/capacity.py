"""Chief's read-only staffing assessment for the current scheduling frontier."""

from ..safeio import GateError
from . import chief, chief_profile, ctq, execution, model, results, roadmap, supervisor_orders
from .validation import instant, overlap


def _free_workers(state, at, committed, queues):
    """A free board slot is not evidence that its external session is idle."""
    for key, parent in state['parents'].items():
        if parent['role'] != 'worker' or key in committed:
            continue
        try:
            model.active(state, parent, at)
            model.lane_ready(parent)
            if key in queues:
                ctq.ensure_available(queues[key])
                observed = queues[key].get('session_observation', {}).get('status')
                if observed == 'ACTIVE':
                    continue
        except GateError:
            continue
        yield key


def _dispatch_hold(state, key, parent=None, queue_id=None):
    try:
        if chief.enabled(state):
            chief.ready_to_dispatch(state)
        if chief_profile.enabled(state) and chief_profile.generation(state)['adoption'] is None:
            return 'chief_adoption_required'
        if state.get('supervisor_orders'):
            supervisor_orders.guard(state, 'assign', {'roadmap_item': key})
        if parent:
            model.check_unread_before_dispatch(state, {
                'parent_id': parent, 'ctq_queue': queue_id,
                'write_scope': state['roadmap']['items'][key]['write_scope']})
    except GateError as exc:
        return str(exc)
    return None


def _balance(state, at, excess, free, queues):
    # Personal ownership changes only through a separately checked ctq_move.
    for key in excess:
        item = state['roadmap']['items'][key]
        source = state.get('ctq', {}).get('items', {}).get(key)
        if not source:
            continue
        for parent in roadmap._eligible(state, item, instant(at)):
            target = queues.get(parent)
            if parent not in free or not target or target['queue_id'] == source['queue_id']:
                continue
            if ctq._outstanding(state, target['queue_id']) >= target['maximum']:
                continue
            if target['ready'] or target['worker_cursor']['current_task']:
                continue
            if _dispatch_hold(state, key, parent, target['queue_id']):
                continue
            return {'item_id': key, 'from_queue': source['queue_id'], 'to_queue': target['queue_id']}
    return None


def assess(state, view, events):
    at = view['checked_at']
    tasks = state['tasks']
    items = state['roadmap']['items']
    rows = view['roadmap']['items']
    queues = {q['parent_id']: q for q in view.get('ctq', {}).get('queues', {}).values()}
    personal = {r['item_id']: r for q in queues.values() for r in q['items']}
    held = [t['write_scope'] for t in tasks.values() if execution.reserves_scope(state, t)]
    reserved = {t['parent_id'] for t in tasks.values() if execution.reserves_parent(state, t)
                or t['phase'] == 'planned'}
    reserved.update(c['parent_id'] for c in state['children'].values() if c['status'] != 'released')
    reviews = [k for k, t in tasks.items() if t['phase'] == 'result']
    unknown = [k for k, t in tasks.items() if t['phase'] in ('dispatch_unknown', 'go_unknown')
               or any(results.open_operations(t))]
    uncertain_children = [k for k, c in state['children'].items() if c['operation']['outcome'] == 'unknown']
    window = []
    for event in reversed(events):
        if event['kind'] in ('result', 'accept', 'return'):
            window.append(event['kind'])
            if len(window) == 6:
                break
    oldest = min((instant(tasks[k]['receipts']['result']['at']) for k in reviews), default=None)
    occupied = set(reserved)
    # Account for bound packets before considering unassigned work.
    held.extend(t['write_scope'] for t in tasks.values() if t['phase'] == 'planned' and not t.get('ctq_queue'))
    heads = {}
    for action in view['actions']:
        if action['action'] in ('assign_roadmap_item', 'claim_next_ctq_item'):
            heads[action['item_id']] = action['parent_id']
    available = set(_free_workers(state, at, reserved, queues))
    candidates, blocked, qualify = [], {}, []
    for key, row in rows.items():
        if items[key]['role'] != 'worker':
            continue
        if key in personal:
            entry = personal[key]
            if entry['status'] in ('READY', 'REWORK'):
                candidates.append(key)
            elif entry['status'] in ('BLOCKED', 'QUEUED'):
                blocked[key] = entry['reason']
        elif row['status'] == 'ready':
            candidates.append(key)
        elif row['status'] == 'await_executor':
            qualify.append(key)
        elif row['status'] in ('waiting_dependencies', 'waiting_scope', 'blocked', 'missing_source'):
            blocked[key] = row['status']

    # Preserve scheduler choices, then estimate a conservative disjoint subset.
    # Two personal queues may have simultaneously ready but overlapping heads.
    reuse, excess = {}, []
    for key in sorted(candidates, key=lambda k: (k not in heads, -personal.get(k, items[k])['priority'], k)):
        parent = heads.get(key)
        queue_id = state.get('ctq', {}).get('items', {}).get(key, {}).get('queue_id')
        reason = _dispatch_hold(state, key, parent, queue_id)
        if reason or (parent and parent not in available):
            blocked[key] = reason or 'worker_unavailable'
            continue
        scope = items[key]['write_scope']
        if any(overlap(scope, current) for current in held):
            blocked[key] = 'shared_scope'
            continue
        held.append(scope)
        if parent and parent not in occupied:
            reuse[parent] = key
            occupied.add(parent)
        else:
            excess.append(key)

    free = available - occupied
    move = _balance(state, at, excess, free, queues)
    workers = {k for k, v in state['parents'].items() if v['role'] == 'worker'}
    # An earlier IDLE readback cannot survive an intervening task episode.
    idle = []
    for key in sorted(free & queues.keys()):
        observed = queues[key].get('session_observation', {})
        if observed.get('status') != 'IDLE' or observed.get('parent_id') != key:
            continue
        for event in reversed(events):
            if event['event_id'] == observed['event_id']:
                idle.append(key)
                break
            data = event['data']
            identity = data.get('identity')
            task_id = data.get('task_id') or (identity.get('task_id') if isinstance(identity, dict) else None)
            task = tasks.get(task_id) if isinstance(task_id, str) else None
            if (task and task['parent_id'] == key) or data.get('parent_id') == key:
                break
    pressure = len(reviews) >= 2
    unavailable = any(q.get('session_observation', {}).get('status') in ('UNKNOWN', 'UNREACHABLE', 'ROTATING', 'BLOCKED')
                      for q in queues.values())
    uncertain = unknown or uncertain_children or unavailable
    paused = bool(view.get('ctq', {}).get('paused'))
    draining = state['rotation']['phase'] != 'active' or instant(at) >= instant(state['rotation']['deadline'])
    recovery = any(a.get('recovery_id') for a in view['actions'])
    # Recommendations never override dispatch, supervision or adoption gates.
    if draining or paused:
        decision = 'HOLD'
    elif pressure:
        decision = 'RELIEVE_REVIEW'
    elif recovery:
        decision = 'RECOVER'
    elif move:
        decision = 'REDISTRIBUTE'
    elif reuse:
        decision = 'REUSE'
    elif excess and not free and not uncertain and not reviews:
        decision = 'CONSIDER_EXPANSION'
    elif uncertain:
        decision = 'RECONCILE'
    elif excess or qualify:
        decision = 'CHECK_FIT'
    elif reviews:
        decision = 'REVIEW'
    elif blocked:
        decision = 'UNBLOCK'
    elif idle and not any(t['phase'] == 'planned' for t in tasks.values()):
        decision = 'CONSIDER_REDUCTION'
    else:
        decision = 'MAINTAIN'
    return {'schema': 'agentos.capacity/v1', 'revision': state['revision'], 'advisory_only': True,
            'decision': decision, 'idle_observations': idle, 'uncertain_children': uncertain_children,
            'recent_results': window.count('result'), 'recent_acceptances': window.count('accept'),
            'recent_returns': window.count('return'),
            'oldest_review_seconds': max(0, int((instant(at) - oldest).total_seconds())) if oldest else None,
            'reserved_workers': sorted(reserved & workers),
            'unassigned_slots': sorted(free), 'reuse': reuse if not (paused or draining) else {},
            'independent_waiting': excess, 'blocked': blocked, 'needs_qualification': qualify,
            'review_tasks': reviews, 'uncertain_tasks': unknown,
            'move_candidate': move if decision == 'REDISTRIBUTE' else None,
            'trial_delta': {'CONSIDER_EXPANSION': 1, 'CONSIDER_REDUCTION': -1}.get(decision, 0)}
