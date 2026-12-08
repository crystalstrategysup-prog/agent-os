"""A chief's bounded execution plan. Task receipts remain the source for progress."""

import re
from datetime import datetime
from graphlib import CycleError, TopologicalSorter
from typing import Any

from ..safeio import GateError, identifier
from .validation import (
    MODES,
    ROLES,
    UNKNOWN,
    enum,
    evidence_text,
    fields,
    hex_digest,
    instant,
    number,
    overlap,
    relpath,
    require,
    requirements,
    scope,
    string,
    strings,
)

Row = dict[str, Any]
MAX_ITEMS = 128
SOURCE_FIELDS = ('base', 'worktree', 'canary')
ROADMAP_EVENTS = {'roadmap', 'roadmap_block', 'roadmap_unblock', 'roadmap_unmet', 'roadmap_probe'}


def _item(data: Row) -> Row:
    fields(data, ('item_id', 'objective', 'criteria', 'dependencies', 'requirements', 'write_scope'),
           ('mode', 'role', 'priority', 'source_ref', *SOURCE_FIELDS))
    criteria = strings(data['criteria'], string)
    require(criteria, 'roadmap_criteria_required')
    item = {'item_id': identifier(data['item_id']), 'objective': string(data['objective']),
            'criteria': criteria, 'dependencies': strings(data['dependencies']),
            'requirements': requirements(data['requirements']), 'write_scope': scope(data['write_scope']),
            'role': enum(data.get('role', 'worker'), ROLES), 'priority': number(data.get('priority', 0), 0, 100)}
    require(item['role'] != 'supervisor' or not item['write_scope'], 'independent_supervisor_required')
    if 'mode' in data:
        item['mode'] = enum(data['mode'], MODES)
    if 'source_ref' in data:
        item['source_ref'] = string(data['source_ref'], 500)
    if 'base' in data:
        require(isinstance(data['base'], str) and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', data['base']), 'invalid_source_digest')
        item['base'] = data['base']
    if 'worktree' in data:
        item['worktree'] = relpath(data['worktree'])
    if 'canary' in data:
        canary = fields(data['canary'], ('path', 'sha256'))
        item['canary'] = {'path': relpath(canary['path']), 'sha256': hex_digest(canary['sha256'])}
    return item


def _graph(items: dict[str, Row], blockers: dict[str, Row]) -> tuple[dict[str, list[str]], tuple[str, ...]]:
    edges = {key: list(item['dependencies']) for key, item in items.items()}
    for key, blocker in blockers.items():
        if 'recovery_item' in blocker:
            edges[key].append(blocker['recovery_item'])
    require(all(dep in items for deps in edges.values() for dep in deps), 'unknown_roadmap_dependency')
    try:
        return edges, tuple(TopologicalSorter(edges).static_order())
    except CycleError as exc:
        raise GateError('sessions_roadmap_cycle') from exc


def _tasks(state: Row) -> dict[str, Row]:
    # Reducer insertion order is the durable assignment order, including retries on another parent.
    return {t['roadmap_item']: t for t in state['tasks'].values() if 'roadmap_item' in t}


def _lookup(state: Row, key: str) -> Row:
    require(identifier(key) in state.get('roadmap', {}).get('items', {}), 'unknown_roadmap_item')
    return state['roadmap']['items'][key]


def roadmap_event(state: Row, kind: str, data: Row, event: Row) -> None:
    """Append outcome specifications or record scoped holds and criterion observations."""
    require(state.get('protocol_version') in (2, 3, 4), 'roadmap_requires_v2')
    plan = state.get('roadmap') or {'items': {}, 'blockers': {}, 'unmet': {}}
    if kind == 'roadmap':
        fields(data, ('items',))
        batch = data['items']
        require(isinstance(batch, list) and 0 < len(batch) <= MAX_ITEMS - len(plan['items']), 'roadmap_bound')
        items = dict(plan['items'])
        for raw in batch:
            item = _item(raw)
            require(item['item_id'] not in items, 'duplicate_roadmap_item')
            items[item['item_id']] = item
        _graph(items, plan['blockers'])
        state['roadmap'] = {**plan, 'items': items}
        return
    require(kind in ROADMAP_EVENTS, 'unknown_event_kind')
    key = identifier(data.get('item_id'))
    item = _lookup(state, key)
    latest = _tasks(state)
    require(latest.get(key, {}).get('phase') != 'accepted', 'roadmap_item_accepted')
    evidence = evidence_text(data.get('evidence'))
    if kind == 'roadmap_block':
        fields(data, ('item_id', 'reason', 'owner', 'next_action', 'evidence'), ('recovery_item',))
        require(key not in plan['blockers'], 'roadmap_blocker_open')
        blocker = {'reason': string(data['reason']), 'owner': identifier(data['owner']),
                   'next_action': string(data['next_action']), 'evidence': evidence, 'event_id': event['event_id']}
        if 'recovery_item' in data:
            blocker['recovery_item'] = identifier(data['recovery_item'])
            _graph(plan['items'], {**plan['blockers'], key: blocker})
        plan['blockers'][key] = blocker
    elif kind == 'roadmap_unblock':
        fields(data, ('item_id', 'evidence'))
        require(key in plan['blockers'], 'roadmap_blocker_missing')
        require(plan['blockers'][key]['evidence'] != evidence, 'roadmap_recovery_evidence_required')
        recovery = plan['blockers'][key].get('recovery_item')
        require(not recovery or latest.get(recovery, {}).get('phase') == 'accepted', 'roadmap_recovery_pending')
        del plan['blockers'][key]
    else:
        probe = kind == 'roadmap_probe'
        required = ('item_id', 'criterion', 'evidence')
        details = ('mechanism', 'prediction', 'exit_condition')
        fields(data, (*required, 'outcome') if probe else required, details if probe else ())
        criterion = string(data['criterion'])
        require(criterion in item['criteria'], 'unknown_roadmap_criterion')
        pending = plan['unmet'].get(key, {})
        trail = pending.get(criterion, [])
        require(all(row['evidence'] != evidence for row in trail), 'duplicate_criterion_evidence')
        observation = {'event_id': event['event_id'], 'evidence': evidence}
        if probe:
            require(trail, 'unmet_criterion_required')
            if len(trail) >= 2 or any(name in data for name in details):
                require(all(name in data for name in details), 'approach_probe_details_required')
                observation.update((name, string(data[name])) for name in details)
            observation['outcome'] = enum(data['outcome'], ('met', 'unmet'))
            if observation['outcome'] == 'met':
                del pending[criterion]
                return
        require(len(trail) < 64, 'criterion_observation_bound')
        plan['unmet'].setdefault(key, {})[criterion] = [*trail, observation]


def _fits(item: Row, parent: Row) -> bool:
    return parent['role'] == item['role'] and item.get('mode', parent['mode']) == parent['mode']


def _dependency_tasks(item: Row, latest: dict[str, Row]) -> list[str]:
    deps = [latest.get(key, {}) for key in item['dependencies']]
    require(all(t.get('phase') == 'accepted' for t in deps), 'roadmap_dependency_pending')
    return [t['task_id'] for t in deps]


def bind_roadmap_assignment(state: Row, data: Row) -> Row:
    """Resolve one outcome to exact accepted upstream task IDs, pins and assignment criteria."""
    if 'roadmap_item' not in data:
        return data
    item = _lookup(state, data['roadmap_item'])
    key = item['item_id']
    parent_id = identifier(data.get('parent_id'))
    require(parent_id in state['parents'] and _fits(item, state['parents'][parent_id]), 'roadmap_lane_mismatch')
    latest = _tasks(state)
    require(latest.get(key, {}).get('phase') in {None, 'returned', 'withdrawn'}, 'roadmap_item_already_assigned')
    require(key not in state['roadmap']['blockers'], 'roadmap_item_blocked')
    fixed = {k: item[k] for k in ('objective', 'criteria', 'write_scope', 'requirements', *SOURCE_FIELDS) if k in item}
    fixed['dependencies'] = _dependency_tasks(item, latest)
    if 'requirements' in data:
        data = {**data, 'requirements': requirements(data['requirements'])}
    require(all(k not in data or data[k] == value for k, value in fixed.items()), 'roadmap_assignment_mismatch')
    result = {**data, **fixed}
    require(all(k in result for k in item['requirements']['source']), 'roadmap_source_input_required')
    return result


def roadmap_ready(state: Row, task: Row) -> None:
    if 'roadmap_item' not in task:
        return
    key = task['roadmap_item']
    item = _lookup(state, key)
    require(key not in state['roadmap']['blockers'], 'roadmap_item_blocked')
    parent = state['parents'][task['parent_id']]
    require(_fits(item, parent), 'roadmap_lane_mismatch')
    require(all(parent['capabilities'].get(k) == 'supported' for k in item['requirements']['capabilities']), 'roadmap_capability_unconfirmed')
    require(_dependency_tasks(item, _tasks(state)) == task['dependencies'], 'roadmap_dependency_mismatch')


def roadmap_accept(state: Row, task: Row) -> None:
    if 'roadmap_item' in task:
        key = task['roadmap_item']
        require(key not in state['roadmap']['blockers'], 'roadmap_item_blocked')
        require(not state['roadmap']['unmet'].get(key), 'roadmap_criterion_unmet')


def _eligible(state: Row, item: Row, at: datetime) -> list[str]:
    from .model import lane_ready
    if state.get('codex_sessions'):
        from .codex_lanes import check_writers
        try:
            check_writers(state, item['write_scope'])
        except GateError:
            return []

    parents = []
    for key, parent in state['parents'].items():
        rotation = parent['rotation']
        if not _fits(item, parent) or rotation['phase'] != 'active' or at >= instant(rotation['deadline']):
            continue
        try:
            lane_ready(parent, item['requirements']['capabilities'])
        except GateError:
            continue
        parents.append(key)
    return sorted(parents)


def _summarize(state: Row, item: Row, latest: dict[str, Row], actions: list[Row]) -> Row:
    key = item['item_id']
    plan = state['roadmap']
    task = latest.get(key, {})
    phase = task.get('phase')
    status = phase if phase not in {None, 'returned', 'withdrawn'} else 'ready'
    pending = [d for d in item['dependencies'] if latest.get(d, {}).get('phase') != 'accepted']
    missing = [name for name in item['requirements']['source'] if name not in item and (status == 'ready' or not task.get(name))]
    row = {'status': status, 'task_id': task.get('task_id'), 'task_phase': phase, 'dependencies_pending': pending,
           'criteria': item['criteria'], 'requirements': item['requirements'], 'missing_source': missing}
    if 'source_ref' in item:
        row['source_ref'] = item['source_ref']
    if key in plan['blockers']:
        blocker = plan['blockers'][key]
        row.update(status='blocked', blocker=blocker)
        actions.append({'action': 'recover_input', 'item_id': key, **blocker})
    elif status == 'ready':
        if pending:
            row['status'] = 'waiting_dependencies'
        elif missing:
            row['status'] = 'missing_source'
        if missing:
            actions.append({'action': 'bind_source_inputs', 'item_id': key, 'owner': state['chief_id'],
                            'source': missing, 'dependencies_pending': pending})
    for criterion, trail in plan['unmet'].get(key, {}).items():
        actions.append({'action': 'review_approach' if len(trail) >= 2 else 'verify_criterion', 'item_id': key,
                        'owner': state['chief_id'], 'criterion': criterion, 'evidence': [r['evidence'] for r in trail],
                        'next_action': ('Compare an alternative mechanism and record its prediction, exit condition and observed probe result.'
                                        if len(trail) >= 2 else 'Check the criterion and record the observed result.')})
    return row


def _schedule(state: Row, now: datetime, items: dict[str, Row], rows: dict[str, Row],
              depth: dict[str, int], held_branches: set[str]) -> list[Row]:
    from .execution import reserves_parent, reserves_scope
    from .model import ready
    from .validation import timestamp

    tasks = state['tasks']
    occupied = {t['parent_id']: t['task_id'] for t in tasks.values() if reserves_parent(state, t)}
    writers = [t for t in tasks.values() if reserves_scope(state, t)]
    held = [t['write_scope'] for t in writers]
    taken = set()
    actions = []
    # Existing dispatchable packets own the first opportunities; a held packet need not idle another lane.
    for task in tasks.values():
        parent = task['parent_id']
        if task['phase'] != 'planned' or parent in occupied or any(overlap(task['write_scope'], w) for w in held):
            continue
        try:
            ready(state, task, timestamp(now))
        except GateError:
            continue
        occupied[parent] = task['task_id']
        held.append(task['write_scope'])
        if 'roadmap_item' in task:
            taken.add(task['roadmap_item'])

    eligible = {}
    qualifications = []
    for key, row in rows.items():
        # A personal queue selects its own next item and keeps its logical owner during handoff.
        if key in state.get('ctq', {}).get('items', {}):
            continue
        if row['status'] not in {'ready', 'planned', 'waiting_dependencies'} or row['missing_source']:
            continue
        lanes = _eligible(state, items[key], now)
        if row['status'] == 'planned':
            assigned = tasks[row['task_id']]
            lanes = [p for p in lanes if p == assigned['parent_id'] and now < instant(assigned['deadline'])]
        eligible[key] = lanes
        row['scope_task_ids'] = [t['task_id'] for t in writers if t['task_id'] != row['task_id']
                                 and overlap(items[key]['write_scope'], t['write_scope'])]
        if lanes and row['status'] == 'ready' and row['scope_task_ids']:
            row['status'] = 'waiting_scope'
        if not lanes and row['status'] == 'ready':
            row['status'] = 'await_executor'
            qualifications.append({'action': 'qualify_executor', 'item_id': key, 'owner': state['chief_id'],
                            'role': items[key]['role'], 'mode': items[key].get('mode'),
                            'capabilities': items[key]['requirements']['capabilities']})

    def order(key: str) -> tuple:
        return -items[key]['priority'], -depth[key], len(eligible[key]), key

    def conflicts(key: str) -> bool:
        return any(overlap(items[key]['write_scope'], scope_) for scope_ in held)

    ordered = sorted(eligible, key=order)
    proposed: dict[str, str] = {}
    demand = {p: sum(p in eligible[k] for k in ordered if rows[k]['status'] == 'ready') for p in state['parents']}

    def place(key: str, choices_by_lane: dict[str, str], lanes: set[str], visited: set[str]) -> bool:
        # Rebalance advisory matches within one frontier. A bound packet has only its original eligible lane.
        choices = [p for p in eligible[key] if p in lanes]
        for lane in sorted(choices, key=lambda p: (p in choices_by_lane, demand[p], p)):
            if lane in visited:
                continue
            visited.add(lane)
            if lane not in choices_by_lane or place(choices_by_lane[lane], choices_by_lane, lanes, visited):
                choices_by_lane[lane] = key
                return True
        return False

    free_lanes = set(state['parents']).difference(occupied)
    for key in ordered:
        if rows[key]['status'] == 'ready' and not conflicts(key) and place(key, proposed, free_lanes, set()):
            taken.add(key)
            held.append(items[key]['write_scope'])
    lanes = {key: lane for lane, key in proposed.items()}
    for key in ordered:
        if key in lanes:
            lane = lanes[key]
            occupied[lane] = None
            actions.append({'action': 'assign_roadmap_item', 'item_id': key, 'parent_id': lane,
                            'assign': {'roadmap_item': key, 'parent_id': lane}})

    future_lanes = set(occupied)
    lookahead: dict[str, str] = {}
    candidates = [k for k in ordered if k not in taken and k not in held_branches
                  and rows[k]['status'] in {'ready', 'planned', 'waiting_scope', 'waiting_dependencies'}]
    for key in sorted(candidates, key=lambda k: (bool(rows[k]['dependencies_pending']), conflicts(k),
                                                 rows[k]['status'] != 'planned', order(k))):
        place(key, lookahead, future_lanes, set())
    for lane, key in sorted(lookahead.items()):
        actions.append({'action': 'prepare_next', 'item_id': key, 'parent_id': lane, 'after_task_id': occupied[lane],
                        'task_id': rows[key]['task_id'] if rows[key]['status'] == 'planned' else None,
                        'dependencies_pending': rows[key]['dependencies_pending'], 'await_scope_release': conflicts(key)})
    return actions + qualifications


def roadmap_view(state: Row, at: datetime | str) -> Row:
    """Return an advisory frontier. Reading it never reserves an assignment or sends work."""
    plan = state.get('roadmap') or {}
    items = plan.get('items', {})
    followup = []
    latest = _tasks(state)
    rows = {key: _summarize(state, item, latest, followup) for key, item in items.items()}
    for key, entry in state.get('ctq', {}).get('items', {}).items():
        if 'disposition' in entry:
            rows[key]['status'] = entry['disposition'].lower()
    now = instant(at) if isinstance(at, str) else at
    rotation = state['rotation']
    actions = []
    terminal = state.get('completion') if rotation['phase'] == 'completed' else None
    if terminal:
        now = instant(terminal['finished_at'])
    if items and (rotation['phase'] == 'active' or terminal) and now < instant(rotation['deadline']):
        edges, topological = _graph(items, plan['blockers'])
        depth = dict.fromkeys(items, 1)
        for key in reversed(topological):
            for dep in edges[key]:
                depth[dep] = max(depth[dep], depth[key] + 1)
        # A high-priority descendant cannot open until every upstream hold is reconciled.
        held_branches = {k for k, row in rows.items() if row['status'] in {'blocked', 'dispatch_unknown', 'go_unknown'}}
        for key in topological:
            if any(dep in held_branches for dep in rows[key]['dependencies_pending']):
                held_branches.add(key)
        actions = _schedule(state, now, items, rows, depth, held_branches)
    accepted = sum(row['status'] == 'accepted' for row in rows.values())
    statuses = {row['status'] for row in rows.values()}
    if not items:
        goal = UNKNOWN
    elif accepted == len(items):
        goal = 'accepted'
    elif statuses <= {'accepted', 'blocked', 'waiting_dependencies', 'missing_source', 'await_executor'}:
        goal = 'blocked'
    else:
        goal = 'in_progress'
    view = {'goal_status': goal, 'coverage': {'total': len(items), 'accepted': accepted, 'remaining': len(items) - accepted},
            'items': rows, 'actions': [] if rotation['phase'] == 'completed' else actions + followup}
    if terminal:
        view.update({k: terminal[k] for k in ('goal_status', 'remaining', 'next_action') if k in terminal})
    return view
