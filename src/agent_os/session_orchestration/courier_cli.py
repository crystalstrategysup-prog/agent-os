"""Read-only operational views of the current run, plus an active foreground watcher."""

import json
import math
import re
import time
from pathlib import Path

from . import courier, ctq, project_work, results
from .roadmap import roadmap_view
from .store import RunStore
from .validation import instant, number, require, timestamp

ACTIONS = ('courier', 'courier-watch', 'project-packet', 'summary', 'relay-result', 'rollback-export')


def register(commands):
    for action in ACTIONS:
        p = commands.add_parser(action)
        p.add_argument('--root', type=Path, required=True, help='Private project coordination folder')
        if action == 'project-packet':
            p.add_argument('--project', required=True)
            p.add_argument('--run', help='Select a run when the project has multiple bindings')
            p.add_argument('--generation', choices=('continue', 'new'), default='continue')
        else:
            p.add_argument('--run', required=True)
        if action == 'summary':
            p.add_argument('--format', choices=('json', 'text', 'html'), default='json')
        if action == 'courier-watch':
            p.add_argument('--passes', type=int, default=2, help='Bounded foreground journal scans; default 2')
        if action == 'rollback-export':
            p.add_argument('--output', required=True, type=Path)
            p.add_argument('--base-revision', required=True, type=int)
            p.add_argument('--base-event', required=True)
        if action == 'relay-result':
            p.add_argument('--task', required=True)


def _view(state):
    ctx = state.get('courier', {})
    deliveries = list(ctx.get('deliveries', {}).values())
    pending = [op for op in deliveries if op['status'] != 'message_observed']
    tabs = ctx.get('tabs', {})
    unknown = [op for op in pending if op['status'] in ('unknown', 'timeout')]
    confirmed = len(ctx.get('probe', [])) == len(courier.PROBE_STEPS)
    paused = bool(ctx.get('paused') or state.get('ctq', {}).get('paused'))
    return {
        'run_id': state['run_id'], 'revision': state['revision'], 'journal_confirmed': confirmed,
        'blocker': None if confirmed else {'owner': state['chief_id'], 'reason': 'journal_probe_incomplete',
                                           'next_step': courier.PROBE_STEPS[len(ctx.get('probe', []))]},
        'paused': paused, 'courier_paused': ctx.get('paused', False), 'project_paused': bool(state.get('ctq', {}).get('paused')), 'tabs': tabs,
        'expected_order': [tab['role'] for tab in sorted(tabs.values(), key=lambda t: (t['number'] == 0,t['number']))
                           if tab['status'] != 'released'],
        'pending': pending, 'reconcile': [op['operation_id'] for op in unknown],
        'ready': [op['operation_id'] for op in pending if op['status'] in ('queued', 'not_sent')
                  and tabs[op['role']]['status'] == 'bound' and tabs[op['role']]['url'] == op['url'] and not paused],
        'tab_operations': ctx.get('tab_operations', {}),
        'last_observed_pass': (ctx.get('passes') or [None])[-1],
        'last_journal_probe_step': (ctx.get('probe') or [None])[-1],
    }


def summary(state, events, now):
    road = roadmap_view(state, now)
    queues = ctq.view(state, timestamp(now))['queues']
    memberships = {r['item_id']: r for q in queues.values() for r in q['items']}
    estimates = state.get('courier', {}).get('estimates', {})
    rows, total, accepted, original, fully_estimated = [], 0, 0, 0, True
    tasks = state['tasks']
    by_item = {}
    for e in events:
        d = e['data']
        task = tasks.get(d.get('task_id') or (d.get('identity') or {}).get('task_id'), {})
        item = d.get('item_id') or task.get('roadmap_item')
        if item:
            by_item[item] = e
        if e['kind'] == 'roadmap':
            for definition in d.get('items', []):
                by_item[definition['item_id']] = e
    for key, row in road['items'].items():
        lane_row = memberships.get(key, {})
        display_state = lane_row.get('status', row['status']).lower()
        history = estimates.get(key, [])
        points = history[-1]['points'] if history else None
        initial = history[0]['points'] if history else None
        if points is None:
            fully_estimated = False
        else:
            original += initial
            total += points
            accepted += points if row['status'] == 'accepted' else 0
        event = by_item.get(key)
        rows.append({'item_id': key, 'task_id': row['task_id'], 'status': display_state, 'points': points,
                     'baseline_points': initial, 'estimate_changes': history[1:], 'last_changed_at': event['at'] if event else None,
                     'source_event_id': event['event_id'] if event else None, 'blocker': row.get('blocker') or lane_row.get('reason'),
                     'dependencies_pending': row['dependencies_pending'],
                     'planned_seconds': history[0].get('remaining_seconds') if history else None,
                     'remaining_seconds': history[-1].get('remaining_seconds') if history else None})
    elapsed = (now - instant(state['rotation']['started_at'])).total_seconds()
    weighted = bool(rows) and fully_estimated and total > 0
    return {'project_id': state.get('project_work', {}).get('project_id'), 'run_id': state['run_id'],
            'revision': state['revision'], 'checked_at': timestamp(now), 'elapsed_seconds': max(0, int(elapsed)),
            'stage': 'continuous_task_queue' if queues else 'session_orchestration', 'outcome': road['goal_status'],
            'in_progress': sum(r['status'] in ('running', 'claimed', 'acknowledged', 'dispatched','ack','go_delivered') for r in rows),
            'awaiting_review': sum(r['status'] in ('result', 'result_ready', 'in_review') for r in rows),
            'blocked': sum(r['status'] in ('blocked', 'waiting_dependencies','missing_source') for r in rows),
            'queues': queues, 'usage': state.get('courier', {}).get('usage', []),
            'coverage': road['coverage'], 'rows': rows, 'baseline_points': original if weighted else None,
            'current_points': total if weighted else None, 'accepted_points': accepted if weighted else None,
            'percent': round(accepted / total * 100, 2) if weighted else None,
            'forecast_remaining_seconds': math.ceil(elapsed * (total - accepted) / accepted)
                if weighted and accepted and elapsed > 0 else None,
            'forecast_basis': 'accepted points / elapsed wall time; unestimated work is unknown',
            'live_rollout': 'NO_RECEIPT'}


def project_packet(args):
    matches = project_work.lookup(args.root, args.project)
    rows = [r for r in matches['work'] if args.run is None or args.run == r['run_id']]
    if len(rows) != 1 or (not args.run and matches['unreadable_runs']):
        return {'status': 'BLOCKED', 'owner': 'chief', 'reason': 'ambiguous_or_missing_journal',
                'project_id': args.project, 'runs': [r['run_id'] for r in rows],
                'unreadable_runs': matches['unreadable_runs']}
    store = RunStore(args.root, rows[0]['run_id'])
    state, events = store._read()
    view = _view(state)
    if args.generation == 'new':
        view['journal_confirmed'] = False
        view['blocker'] = {'owner': state['chief_id'], 'reason': 'new_generation_readback_required',
                           'next_step': 'reconcile_previous_bindings'}
    binding = state.get('courier', {}).get('binding')
    return {'status': 'CONFIRMED' if view['journal_confirmed'] else 'UNCONFIRMED',
            'project_id': args.project, 'run_id': store.run_id, 'journal': store.file.name,
            'objective': state['objective'], 'source': binding, 'target': state['project_work'].get('execution_target'),
            'generation_request': args.generation, 'chief_id': state['chief_id'], 'courier': view,
            'tasks': state['tasks'], 'ctq': ctq.view(state, timestamp(store.clock())), 'result_cursor': results.rows(state, events)['cursor'],
            'checkpoint': {'revision': state['revision'], 'event_id': events[-1]['event_id'],
                           'at': events[-1]['at'], 'rotation': state['rotation']},
            'next_action': view['blocker'] or (store.next().get('actions') or [None])[0]}


def relay(state, task_id):
    task = courier._row(state['tasks'], task_id)
    result = task.get('receipts', {}).get('result')
    require(result is not None, 'courier_result_not_published')
    tab = state.get('courier', {}).get('tabs', {}).get(task['parent_id'], {})
    body = {'task_id': task_id, 'item_id': task.get('roadmap_item'), 'role': task['parent_id'],
            'number': tab.get('number'), 'title': tab.get('title'), 'result': result}
    dispatched = task.get('dispatch_observation', {})
    origin = dispatched.get('url')
    published = result.get('report', {}).get('parent_url', origin)
    if (dispatched.get('mode') == 'chat_pro' and courier._pro(dispatched.get('observed', {}).get('model', ''))
            and origin and origin == published == tab.get('url') and tab.get('mode') == 'chat_pro'
            and courier._pro(tab['model'])):
        body['worker_url'] = tab['url']
        return body
    # A private permanent address can also be embedded in evidence strings.
    scrubbed = re.sub(r'https://chatgpt\.com/(?:g/[a-zA-Z0-9_-]+/)?c/[a-zA-Z0-9_-]+', '[private chat]', json.dumps(body))
    return json.loads(scrubbed)


def _watch(store, passes):
    number(passes, 1, 120)
    scans = []
    for index in range(passes):
        start = store.clock()
        state, _ = store._read()
        view = _view(state)
        scans.append({'started_at': timestamp(start), 'finished_at': timestamp(store.clock()), 'revision': state['revision'],
                      'journal_only': True, 'roles': sorted(view['tabs']), 'ready': view['ready'], 'reconcile': view['reconcile']})
        if view['ready'] or view['reconcile'] or view['paused'] or index + 1 == passes:
            break
        stamp = store.file.stat()
        if store._read()[0]['revision'] != state['revision']:
            continue
        # Journals are atomically replaced. Cheap identity checks avoid replaying
        # thousands of events four times a second while a real worker is idle.
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            time.sleep(min(0.25, max(0, deadline - time.monotonic())))
            latest = store.file.stat()
            if (stamp.st_ino, stamp.st_mtime_ns) != (latest.st_ino, latest.st_mtime_ns):
                break
    return {'run_id': store.run_id, 'scans': scans, 'active_after_return': False}


def handle(args, store):
    if args.action == 'rollback-export':
        from .rollback import export
        return export(store, args.output, args.base_revision, args.base_event)
    if args.action == 'courier-watch':
        return _watch(store, args.passes)
    state, events = store._read()
    if args.action == 'summary':
        from .owner_report import html_report, text_report
        report = summary(state, events, store.clock())
        if args.format == 'html':
            return html_report(report)
        if args.format == 'text':
            return text_report(report)
        return report
    if args.action == 'relay-result':
        return relay(state, args.task)
    return _view(state)
