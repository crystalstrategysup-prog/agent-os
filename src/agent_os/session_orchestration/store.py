"""A bounded crash-consistent event journal; every projection is rebuilt from it."""

import os
import re
import secrets
import stat
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..handoff_store import (
    bounded,
    durable,
    encoded,
    parse,
    publisher_lock,
    scan_secrets,
    sync_directory,
)
from ..safeio import GateError, digest, identifier, sha
from . import capacity, bootstrap_reference, codex_lanes, courier, ctq, chief, chief_profile, chief_profile_review, feedback, reassignment, results, stall, supervision, supervisor_orders
from .children import qualify_new_spawn
from .execution import go_packet, reserves_parent, strict
from .lifecycle import reduce_event
from .model import SCHEMA, TERMINAL, assignment, ready, supervisor_present
from .roadmap import roadmap_view
from .validation import (
    UNKNOWN,
    archive_slug,
    fields,
    instant,
    number,
    require,
    timestamp,
)

MAX_JOURNAL = 16 * 1024 * 1024
MAX_COMMAND = 128 * 1024
MAX_EVENTS = 8192

# Bound the exception to one external prerequisite of one ready action.
WAIT_READY_TARGET = {
    'prepare_dispatch': 'task_id', 'prepare_go': 'task_id', 'assign_roadmap_item': 'item_id',
    'assign_chief_review': 'task_id', 'record_chief_review': 'task_id',
    'use_chief_helper_result': 'result_id', 'verify_before_accepting': 'task_id',
    'prepare_chief_helper': 'role', 'send_chief_first_message': 'chief_id',
    'quiesce_supervisor_work': 'order_id', 'report_supervisor_order': 'order_id',
    'report_supervisor_order_status': 'order_id',
}


def queue(state, now, events=(), *, original_bindings=False):
    actions = []
    view = {'schema': 'agentos.chatgpt-poll/v1', 'run_id': state['run_id'], 'revision': state['revision'],
            'checked_at': timestamp(now), 'current_live_child_count': UNKNOWN, 'actions': actions,
            'supervision': supervision.describe(state)}
    roadmap = roadmap_view(state, timestamp(now))
    if strict(state) or 'roadmap' in state:
        view.update(roadmap=roadmap, goal_status=roadmap['goal_status'])
    if state.get('owner_reassignment'):
        view['owner_reassignment'] = state['owner_reassignment']
        view['journal_writer'] = state['owner_reassignment']['supervising_chief']
    if chief_profile.enabled(state):
        view['chief_adoption'] = chief_profile.view(state)
    inbox = results.rows(state, events)
    view['result_cursor'] = inbox['cursor']
    arrivals = []
    for row in inbox['unread']:
        if row.get('kind') == 'feedback':
            arrivals.append({'action': 'handle_feedback', 'feedback_id': row['feedback_id'], 'artifact': row['artifact']})
        else:
            arrivals.append({'action': 'handle_parent_result', **{k: row[k] for k in
                            ('task_id', 'parent_id', 'parent_url', 'episode', 'result_event_id', 'result_revision', 'result_sha256')}})
    view['unread_results'] = sum(action['action'] == 'handle_parent_result' for action in arrivals)
    if 'open_feedback' in inbox:
        view['open_feedback'] = inbox['open_feedback']
        view['unread_feedback'] = len(arrivals) - view['unread_results']
    if state['rotation']['phase'] == 'completed':
        followups = [{'action': 'revisit_feedback', 'feedback_id': issue['feedback_id'],
                      'owner': issue['owner'], 'condition': issue['condition'], 'next_action': issue['next_action']}
                     for issue in inbox.get('open_feedback', []) if issue['decision']]
        return {**view, 'actions': arrivals + followups, 'phase': 'completed', 'finished_at': state['rotation']['finished_at'],
                **({'completion': state['completion']} if strict(state) else {})}

    def add(action, **kwargs):
        actions.append({'action': action, **kwargs})

    rotations = [(state['chief_id'], state['rotation']), *((p['parent_id'], p['rotation']) for p in state['parents'].values())]
    for subject, timer in rotations:
        if timer['phase'] == 'handed_off':
            continue
        if timer['offer']:
            add('read_successor_ack', subject=subject, offer_id=timer['offer']['offer_id'])
        elif timer['phase'] == 'draining':
            add('release_writers_and_offer_handoff', subject=subject)
        elif now >= instant(timer['deadline']):
            add('checkpoint_and_drain' if not timer['checkpoint'] else 'drain', subject=subject, deadline=timer['deadline'])
        elif now >= instant(timer['checkpoint_at']) and not timer['checkpoint']:
            add('checkpoint', subject=subject, deadline=timer['deadline'])
    if chief.enabled(state):
        actions.extend(chief.actions(state))
    if chief_profile.enabled(state):
        actions.extend(chief_profile.actions(state))
    if not supervisor_present(state) and not chief.enabled(state):
        add('assign_independent_supervisor', preferred_mode='chat_pro', development_level=5)
    if strict(state) and 'roadmap' not in state:
        add('define_roadmap', owner=state['chief_id'], goal_status=UNKNOWN)
    for p in state['parents'].values():
        if p['rotation']['phase'] != 'active' or state['rotation']['phase'] != 'active':
            continue
        if now >= min(instant(p['rotation']['deadline']), instant(state['rotation']['deadline'])):
            continue
        if p['phase'] == 'planned':
            add('configure_parent_in_browser', parent_id=p['parent_id'], mode=p['mode'])
        elif 'roadmap' not in state and not any(
                t['parent_id'] == p['parent_id'] and
                ((reserves_parent(state, t) or t['phase'] == 'planned') if strict(state)
                 else t['phase'] not in {'accepted', 'returned', 'withdrawn'})
                for t in state['tasks'].values()):
            add('assign_scoped_task', parent_id=p['parent_id'])
    actions.extend(roadmap['actions'])
    for t in state['tasks'].values():
        phase = t['phase']
        if phase == 'planned':
            try:
                ready(state, t, timestamp(now))
            except GateError as exc:
                add('hold_task', task_id=t['task_id'], reason=str(exc))
            else:
                add('prepare_dispatch', task_id=t['task_id'])
        elif (chief.enabled(state) or chief_profile.enabled(state)) and phase == 'result':
            reviewer = chief_profile_review if chief_profile.enabled(state) else chief
            actions.append(reviewer.review_action(state, t))
        else:
            action = {'dispatch_unknown': 'reconcile_original_send', 'dispatched': 'read_bound_ack',
                      'ack': 'prepare_go' if strict(state) else 'confirm_start',
                      'go_unknown': 'reconcile_original_go', 'go_delivered': 'observe_started',
                      'running': 'observe_progress_or_result', 'result': 'verify_before_accepting'}.get(phase)
            if action:
                if phase == 'ack':
                    try:
                        ready(state, t, timestamp(now))
                    except GateError as exc:
                        reason = str(exc)
                        boundary = reason.removeprefix('sessions_')
                        if not strict(state) or boundary in {'parent_busy', 'write_scope_reserved'}:
                            action = 'obtain_writer_release'
                        elif boundary.startswith('parent_setting_') or boundary == 'parent_not_configured':
                            action = 'refresh_parent_configuration'
                        elif boundary.startswith('required_capability_') or boundary == 'roadmap_capability_unconfirmed':
                            action = 'qualify_parent_capabilities'
                        else:
                            action = 'hold_task'
                        if strict(state):
                            add(action, task_id=t['task_id'], parent_id=t['parent_id'], reason=reason,
                                attempt_id=t['attempt_id'])
                            continue
                add(action, task_id=t['task_id'], **({'parent_id': t['parent_id']} if strict(state) else {}),
                    attempt_id=t.get('go_attempt_id') if phase in {'go_unknown', 'go_delivered'} else t['attempt_id'])
    for child in state['children'].values():
        if child['status'] != 'released':
            add('reconcile_native_operation' if child['operation']['outcome'] == 'unknown' else 'read_native_activity',
                child_id=child['child_id'], operation_id=child['operation']['id'], parent_id=child['parent_id'])
    if chief.enabled(state) or chief_profile.enabled(state):
        view['lanes'] = lane_pipeline(state, timestamp(now), actions)
    if strict(state):
        priority = {'checkpoint_and_drain': 0, 'drain': 0, 'read_successor_ack': 1,
                    'release_writers_and_offer_handoff': 1, 'reconcile_original_go': 2,
                    'reconcile_original_send': 2, 'reconcile_native_operation': 2,
                    'prepare_chief_bootstrap': 2, 'reconcile_chief_bootstrap': 2, 'read_chief_ack': 2,
                    'plan_chief_helper': 3, 'prepare_dispatch': 3, 'prepare_go': 3, 'assign_roadmap_item': 3,
                    'read_bound_ack': 4, 'observe_started': 4, 'verify_before_accepting': 5,
                    'verify_result': 5, 'prepare_next': 6, 'recover_input': 6,
                    'review_approach': 6, 'hold_task': 10,
                    'send_chief_first_message': 1, 'read_chief_source_adoption': 2,
                    'reconcile_chief_native_operation': 2, 'prepare_chief_helper': 3,
                    'use_chief_helper_result': 4}
        actions.sort(key=lambda row: priority.get(row['action'], 7))
    actions.extend(codex_lanes.actions(state))
    actions.extend(stall.actions(state, now))
    actions.extend(supervisor_orders.actions(state, now))
    actions.extend(results.pending_actions(state))
    for action in actions:
        if (original_bindings or 'result_cursor_version' in state) and action['action'] in (
                'reconcile_original_send', 'reconcile_original_go'):
            task = state['tasks'][action['task_id']]
            observation = task.get('go_observation' if action['action'] == 'reconcile_original_go' else
                                   'dispatch_observation', state['parents'][task['parent_id']])
            action.update(url=observation.get('url'), surface_ref=observation.get('surface_ref'))
    actions[:0] = arrivals
    if 'ctq' in state:
        personal = ctq.view(state, timestamp(now))
        view['ctq'] = personal
        for key, lane in personal['queues'].items():
            if lane['claim_available']:
                actions.append({'action': 'claim_next_ctq_item', 'parent_id': lane['parent_id'],
                                'queue_id': key, 'item_id': lane['worker_cursor']['next_item']})
    if 'roadmap' in state:
        view['capacity'] = capacity.assess(state, view, events)
    return view


def lane_pipeline(state, at, actions):
    lanes = {}
    for key, parent in state['parents'].items():
        if parent['rotation']['phase'] == 'handed_off':
            continue
        tasks = [t for t in state['tasks'].values() if t['parent_id'] == key]
        current = next((t['task_id'] for t in tasks if reserves_parent(state, t)), None)
        successor = None
        blocked = {}
        for planned in tasks:
            if planned['phase'] != 'planned':
                continue
            try:
                ready(state, planned, at, after_release=True)
            except GateError as exc:
                blocked[planned['task_id']] = str(exc)
            else:
                successor = planned['task_id']
                break
        lanes[key] = {'current': current, 'next': successor, 'held_next': blocked,
                      'awaiting_review': [t['task_id'] for t in tasks if t['phase'] == 'result']}
        if current and not successor:
            suggestion = next((a for a in actions if a['action'] == 'prepare_next' and a['parent_id'] == key
                               and not a['dependencies_pending'] and not a['await_scope_release']), None)
            if suggestion is None:
                actions.append({'action': 'refill_independent_next', 'parent_id': key, 'task_id': current,
                                'reason': 'No admissible independent successor packet is prepared.', 'held': blocked})
    return lanes


class RunStore:
    """Private POSIX directory controlled by one OS principal; no provider I/O."""

    def __init__(self, root: Path, run_id: str, *, clock=None):
        self.root = Path(root).expanduser().absolute()
        self.run_id = archive_slug(run_id)
        self.file = self.root / (self.run_id + '.json')
        self.clock = clock or (lambda: datetime.now(UTC))

    def _check_root(self, create=False):
        require(os.name == 'posix' and '..' not in self.root.parts, 'private_posix_root_required')
        for path in (*reversed(self.root.parents), self.root):
            require(not path.is_symlink(), 'root_symlink')
        if create and not self.root.exists():
            missing = []
            path = self.root
            while not path.exists():
                missing.append(path)
                path = path.parent
            for path in reversed(missing):
                path.mkdir(mode=0o700, exist_ok=True)
                sync_directory(path.parent)
        require(self.root.is_dir(), 'root_missing')
        mode = self.root.stat()
        require(mode.st_uid == os.geteuid() and stat.S_IMODE(mode.st_mode) & 0o077 == 0, 'private_root_permissions_required')

    def _read(self):
        self._check_root()
        journal = parse(bounded(self.file, MAX_JOURNAL))
        fields(journal, ('schema', 'run_id', 'events', 'sha256'))
        events = journal['events']
        require(journal['schema'] == SCHEMA and journal['run_id'] == self.run_id
                and isinstance(events, list) and 0 < len(events) <= MAX_EVENTS
                and journal['sha256'] == digest([SCHEMA, self.run_id, events]), 'journal_integrity')
        state = None
        seen = set()
        for revision, event in enumerate(events, start=1):
            fields(event, ('revision', 'event_id', 'kind', 'data', 'at', 'token', 'chief_id'), ('surface_policy_version', 'project_host_policy'))
            require(type(event['revision']) is int and event['revision'] == revision, 'journal_revision')
            key = identifier(event['event_id'])
            participant = event['kind'] in ('result', 'feedback')
            require(key not in seen and (state is None or reassignment.writer(state, event['kind'], event['data'],
                    event['chief_id'], participant=participant)), 'journal_identity')
            seen.add(key)
            if event['kind'] == 'ctq_cursor':
                data = event['data']
                ctq.verify_cursor(events, data.get('revision'), data.get('event_id'))
                require(data['revision'] < revision, 'ctq_cursor_revision')
            state = reduce_event(state, self.run_id, event)
        return state, events

    def status(self):
        state, _events = self._read()
        result = {**state, **{k: state['rotation'][k] for k in ('started_at', 'checkpoint_at', 'deadline')},
                  'current_live_child_count': UNKNOWN, 'supervision': supervision.describe(state)}
        if state.get('owner_reassignment'):
            result['journal_writer'] = state['owner_reassignment']['supervising_chief']
        if 'result_cursor_version' in state or 'feedback' in state or any('result_handling' in t for t in state['tasks'].values()):
            inbox = results.rows(state, _events)
            count = sum(row.get('kind') == 'feedback' for row in inbox['unread'])
            result.update(result_cursor=inbox['cursor'], unread_results=len(inbox['unread']) - count)
            if 'feedback' in state:
                result.update(unread_feedback=count, open_feedback=inbox['open_feedback'])
        if strict(state) or 'roadmap' in state:
            result['roadmap_progress'] = roadmap_view(state, timestamp(self.clock()))
        if chief_profile.enabled(state):
            result['chief_adoption'] = chief_profile.view(state)
        return result

    def ctq(self, queue_id=None):
        state, events = self._read()
        view = ctq.view(state, timestamp(self.clock()), queue_id)
        view['result_cursor'] = results.rows(state, events)['cursor']
        return view

    def ctq_work(self, task_id):
        state, _events = self._read()
        task = state['tasks'].get(identifier(task_id))
        require(task and 'ctq_queue' in task, 'ctq_task_required')
        material = chief_profile.work_delivery(state)
        require('work' in material, 'ctq_work_method_unavailable')
        return {'run_id': self.run_id, 'task_id': task_id, 'sha256': digest(material['work']), **material}

    def ctq_events(self, after_revision=None, after_event=None, limit=20):
        state, events = self._read()
        if after_revision is None:
            require(after_event is None, 'ctq_cursor_revision')
            cursor = state.get('ctq', {}).get('courier_cursor', {'revision': 0, 'event_id': None})
            after_revision, after_event = cursor['revision'], cursor['event_id']
        ctq.verify_cursor(events, after_revision, after_event)
        size = number(limit, 1, 100)
        page = events[after_revision:after_revision + size]
        last = page[-1] if page else {'revision': after_revision, 'event_id': after_event}
        return {'schema': 'agentos.ctq-events/v1', 'run_id': self.run_id, 'revision': state['revision'],
                'events': [{key: event[key] for key in ('revision', 'event_id', 'at', 'kind', 'data')} for event in page],
                'next_cursor': {key: last[key] for key in ('revision', 'event_id')},
                'has_more': last['revision'] < state['revision']}

    def history(self):
        _state, events = self._read()
        return events

    def packet(self, task=None, kind='assignment', generation=None):
        require(kind in {'assignment', 'go', 'chief-bootstrap'}, 'packet_kind')
        state, _events = self._read()
        if kind == 'chief-bootstrap':
            require(task is None, 'chief_packet_has_no_task')
            return chief_profile.packet(state, generation)
        require(task is not None and generation is None, 'task_packet_requires_task')
        return go_packet(state, task) if kind == 'go' else assignment(state, task)

    def chief_packet(self, owner):
        state, _events = self._read()
        if chief_profile.enabled(state):
            values = [g for g in state['chief']['generations'].values() if g['chief_id'] == owner]
            require(len(values) == 1, 'chief_generation_unknown')
            return chief_profile.packet(state, values[0]['generation'])
        row = chief.generation(state, owner)
        require('packet' in row, 'chief_bootstrap_intent_required')
        return row['packet']

    def inbox(self):
        state, events = self._read()
        inbox = results.rows(state, events)
        # The current work queue is independent of the decision boundary.
        inbox['open_actions'] = queue(state, self.clock(), events if 'feedback' in state else (), original_bindings=True)['actions']
        return inbox

    def poll(self):
        state, events = self._read()
        return queue(state, self.clock(), events)

    def next(self, parent=None):
        """Ready work and lookahead, without claiming or sending anything."""
        state, events = self._read()
        return self._next_view(state, events, self.clock(), parent)

    @staticmethod
    def _next_view(state, events, now, parent):
        result = queue(state, now, events)
        if parent is not None:
            identifier(parent)
            require(parent in state['parents'], 'unknown_id')
            result.pop('capacity', None)
            own = {key for key, task in state['tasks'].items() if task['parent_id'] == parent}
            if 'open_feedback' in result:
                result['open_feedback'] = [issue for issue in result['open_feedback']
                                           if issue['owner'] == parent or
                                           issue['report']['reporter'].get('identity', {}).get('parent_id') == parent]
                result.pop('unread_feedback', None)
            result['actions'] = [action for action in result['actions']
                                 if action.get('parent_id') == parent or action.get('task_id') in own
                                 or action.get('subject') in {parent, state['chief_id']}]
            result['parent_id'] = parent
            result['supervision'] = supervision.describe(state, parent)
        return result

    def wait(self, until=None, after_revision=None, parent=None, awaiting=(), *, ultrafast=False, interval_seconds=None):
        """Yield within the caller's response. One short slice, no lock, daemon or new owner."""
        requested_due = instant(until) if until is not None else None
        require(type(ultrafast) is bool, 'invalid_wait_service_tier')
        due = None
        seen = number(after_revision, 0, MAX_EVENTS)
        require(isinstance(awaiting, (tuple, list)) and len(awaiting) <= 32, 'invalid_wait_target')
        pending = set()
        for key in awaiting:
            require(isinstance(key, str), 'invalid_wait_target')
            kind, separator, target = key.partition(':')
            require(kind in WAIT_READY_TARGET and separator and identifier(target), 'invalid_wait_target')
            pending.add(key)
        slice_end = time.monotonic() + 45  # Leave room for journal readback on 60-second transports.
        started = self.clock()
        while True:
            # Capture the file identity before reading: an atomic append racing this read
            # either appears in the projection or wakes the wait, even at the same file size.
            stamp = self.file.lstat()
            state, events = self._read()
            now = self.clock()
            view = self._next_view(state, events, now, parent)
            policy = supervision.describe(state, parent, ultrafast=ultrafast, interval_seconds=interval_seconds)
            view['supervision'] = policy
            interval = policy['interval_seconds']
            if requested_due is not None:
                # A timestamp alone cannot recover the cadence announced at the
                # start of an older slice. Keep that notice, do not invent a new one.
                policy['interval_applies_to'] = 'next_new_cycle'
                policy['startup_notice'].update(action='retain_original_cycle_notice', fresh_notice_required=False,
                                               text=None, interval_seconds=None)
                policy['monitoring']['interval_seconds'] = interval_seconds
                policy['monitoring']['cycle_cadence'] = 'retained_original' if interval_seconds is None else 'explicit_override'
            if due is None:
                # An explicit UTC deadline is carried across transport slices, even
                # after a longer per-call override. It is not a saved setting.
                due = requested_due if requested_due is not None else started + timedelta(seconds=interval)
            if parent is not None:
                # Unlike the Chief's next --parent planning filter, this is the manager's own wait.
                view['actions'] = [row for row in view['actions'] if row.get('parent_id') == parent and
                                   ('order_id' in row or row['action'] in {'observe_progress_or_result', 'observe_started',
                                                     'read_native_activity', 'reconcile_native_operation',
                                                     'reconcile_result_operation', 'observe_result_operation',
                                                     'confirm_parent_availability'})]
                view.pop('unread_results', None)
                view.pop('unread_feedback', None)
                view.pop('chief_adoption', None)
                view.pop('roadmap', None)
                own_items = {t.get('roadmap_item') for t in state['tasks'].values()
                             if t['parent_id'] == parent and t['phase'] not in TERMINAL}
                view['parent_blockers'] = {
                    key: blocker for key, blocker in state.get('roadmap', {}).get('blockers', {}).items()
                    if key in own_items and blocker['owner'] == parent
                }
                if 'lanes' in view:
                    view['lanes'] = {k: v for k, v in view['lanes'].items() if k == parent}
            require(seen <= state['revision'], 'wait_future_revision')
            timers = [state['rotation'], *(p['rotation'] for k, p in state['parents'].items()
                                           if parent is None or k == parent)]
            boundaries = [instant(t[key]) for t in timers if t['phase'] == 'active'
                          for key in ('checkpoint_at', 'deadline') if started < instant(t[key])
                          and (key == 'deadline' or t['checkpoint'] is None)]
            boundaries.extend(instant(t['deadline']) for t in state['tasks'].values()
                              if t['phase'] not in {'accepted', 'withdrawn', 'returned', 'result'}
                              and (parent is None or t['parent_id'] == parent) and started < instant(t['deadline']))
            boundaries.extend(instant(value) for value in supervisor_orders.deadlines(state, parent)
                              if started < instant(value))
            boundaries.extend(instant(row['next_check_at']) for row in view['actions']
                              if 'next_check_at' in row and started < instant(row['next_check_at']))
            boundary = min(boundaries, default=None)
            actions = {row['action'] for row in view['actions']}
            ready = []
            for row in view['actions']:
                action = row['action']
                field = WAIT_READY_TARGET.get(action)
                if field == 'order_id' and parent is None and action != 'report_supervisor_order_status':
                    continue
                if field == 'order_id' and action == 'quiesce_supervisor_work' and row.get('stop_confirmation_check_at'):
                    continue
                if field and row.get(field):
                    key = f'{action}:{row[field]}'
                    if key not in pending:
                        ready.append(key)
            if 'handle_feedback' in actions and 'handle_parent_result' not in actions:
                outcome = 'unread_feedback'
            elif view.get('phase') == 'completed':
                outcome = 'completed'
            elif 'handle_parent_result' in actions:
                outcome = 'unread_results'
            elif state['revision'] != seen:
                outcome = 'journal_changed'
            elif now >= due:
                outcome = 'due'
            elif ready:
                outcome = 'ready_work'
            elif boundary is not None and now >= boundary:
                outcome = 'time_boundary'
            elif time.monotonic() >= slice_end:
                outcome = 'slice_elapsed'
            else:
                wake_at = min(due, boundary) if boundary is not None else due
                # UTC controls the operator's check. Monotonic time bounds one invocation.
                while True:
                    remaining = min((wake_at - self.clock()).total_seconds(), slice_end - time.monotonic())
                    if remaining <= 0:
                        break
                    latest = self.file.lstat()
                    if (latest.st_dev, latest.st_ino, latest.st_mtime_ns) != (stamp.st_dev, stamp.st_ino, stamp.st_mtime_ns):
                        break
                    time.sleep(min(1, remaining))
                continue
            view['wait'] = {'outcome': outcome, 'next_check_at': timestamp(due),
                            'checked_at': timestamp(now), 'interval_seconds': interval, 'ready_actions': ready,
                            'cycle_interval_seconds': interval if requested_due is None else interval_seconds,
                            'configured_next_cycle_interval_seconds': interval,
                            'deadline_carried': requested_due is not None, 'background_scheduler': False,
                            'current_chat_update_required': False, 'notification_delivery': UNKNOWN,
                            'notification_reasons_allowed': policy['monitoring']['notification_reasons_allowed'],
                            'continuation': ('resume_same_deadline_without_new_scan_or_update' if outcome == 'slice_elapsed'
                                             else 'inspect_actual_progress_internally' if outcome == 'due'
                                             else 'assess_event_materiality_or_handle_ready_work')}
            if outcome == 'slice_elapsed':
                # Transport expiry is not a new work snapshot. Repeating the
                # full policy, roadmap and worker view would grow chat context
                # while no journal event, due check or ready action has arrived.
                return {
                    **{key: view[key] for key in ('schema', 'run_id', 'revision', 'checked_at', 'current_live_child_count', 'parent_id') if key in view},
                    'phase': state['rotation']['phase'], 'terminal': False, 'continuation_required': True,
                    'actions': [], 'actions_omitted': True, 'wait': view['wait'],
                    'supervision': {
                        'version': policy['version'], 'mode': 'quiet', 'timing': policy['timing'],
                        'interval_seconds': interval, 'interval_applies_to': 'next_new_cycle',
                        'startup_notice': {'action': 'retain_original_cycle_notice',
                                           'fresh_notice_required': False, 'text': None, 'delivery': UNKNOWN},
                    },
                }
            return view

    def create(self, command):
        fields(command, ('event_id', 'chief_id', 'objective'), ('development_level', 'started_at', 'protocol_version',
                                                               'chief_profile', 'chief_source', 'chief_instructions', 'project_id', 'scope', 'supervising_run', 'execution_target', 'supervision_policy'))
        require(type(command.get('protocol_version', 4)) is int and command.get('protocol_version', 4) in {2, 3, 4},
                'unsupported_protocol_version')
        data = {k: v for k, v in command.items() if k != 'event_id'}
        data['surface_policy_version'] = 1
        data['project_host_policy'] = 1
        defaults = ['surface_policy_version', 'project_host_policy']
        if 'protocol_version' not in data:
            data['protocol_version'] = 4
            defaults.append('protocol_version')
        if 'supervision_policy' not in data:
            data['supervision_policy'] = {'version': 3, 'mode': 'quiet'}
            defaults.append('supervision_policy')
        if data['protocol_version'] == 4:
            data['result_cursor_version'] = 1
            defaults.append('result_cursor_version')
            if 'chief_profile' not in data:
                data['chief_profile'] = chief_profile.profile()
                defaults.append('chief_profile')
            if 'chief_source' not in data:
                # Resolve the installed source only for a new init under the
                # journal lock. Retrying old intake needs no new source files.
                defaults.append('chief_source')
        return self._commit('init', data, command['event_id'], 0, command['chief_id'],
                            init_defaults=defaults)

    def reassign_chief(self, command):
        fields(command, ('event_id', 'expected_revision', 'data'))
        data = command['data']
        require(isinstance(data, dict) and isinstance(data.get('supervising_chief'), str),
                'owner_reassignment_identity')
        return self._commit('owner_reassign', data, command['event_id'], command['expected_revision'],
                            data['supervising_chief'])

    def apply(self, command):
        fields(command, ('event_id', 'expected_revision', 'kind', 'data'), ('chief_id',))
        kind = identifier(command['kind'])
        require(kind != 'init', 'use_init')
        require(kind != 'owner_reassign', 'use_reassign_chief')
        if kind == 'feedback':
            data = command['data']
            require(isinstance(data, dict) and isinstance(data.get('reporter'), dict)
                    and data['reporter'].get('role') == 'chief', 'feedback_use_participant_submission')
        return self._commit(kind, command['data'], command['event_id'], command['expected_revision'], command.get('chief_id'))

    def submit_feedback(self, command):
        fields(command, ('event_id', 'data'), ('expected_revision',))
        data = command['data']
        require(isinstance(data, dict) and isinstance(data.get('reporter'), dict)
                and data['reporter'].get('role') in ('parent', 'chief_helper'), 'feedback_submitter_required')
        return self._commit('feedback', data, command['event_id'], command.get('expected_revision'),
                            None, parent_submission=True)

    def submit_result(self, command):
        fields(command, ('event_id', 'data'), ('expected_revision',))
        data = command['data']
        require(isinstance(data, dict) and isinstance(data.get('report'), dict), 'parent_report_required')
        result = self._commit('result', data, command['event_id'], command.get('expected_revision'),
                              None, parent_submission=True)
        return {k: v for k, v in result.items() if k != 'continuation'}

    def _commit(self, kind, data, event_id, revision, actor, *, init_defaults=(), parent_submission=False):
        identifier(event_id)
        if not parent_submission or revision is not None:
            number(revision, 0, MAX_EVENTS)
        require(isinstance(data, dict), 'event_object_required')
        raw = encoded(data)
        require(len(raw) <= MAX_COMMAND, 'command_bound')
        scan_secrets(raw)
        self._check_root(create=kind == 'init')
        lock_path = self.root / (self.run_id + '.lock')
        require(not lock_path.is_symlink() and (not lock_path.exists() or lock_path.is_file()), 'invalid_writer_lock')
        with publisher_lock(lock_path):
            if self.file.exists() or self.file.is_symlink():
                state, events = self._read()
            else:
                require(kind == 'init', 'run_missing')
                state, events = None, []
            initial_actor = events[0]['chief_id'] if events else data.get('chief_id')
            owner = identifier(initial_actor if actor is None else actor)
            for event in events:
                if event['event_id'] == event_id:
                    if parent_submission:
                        owner = event['chief_id']
                    compared = data
                    marker = {'plan': 'active_wait_version', 'assign': 'active_wait_version',
                              'response_watch': 'stall_policy_version'}.get(kind)
                    if marker and marker not in data and marker in event['data']:
                        compared = {**data, marker: event['data'][marker]}
                    if kind in ('plan', 'assign', 'chief_helper_intent') and 'role_faq_version' not in data and 'role_faq_version' in event['data']:
                        compared = {**compared, 'role_faq_version': event['data']['role_faq_version']}
                    if (kind == 'chief_bootstrap_send' and 'frozen_carrier' in event['data']
                            and 'frozen_carrier' not in data):
                        compared = {**data, 'frozen_carrier': event['data']['frozen_carrier']}
                    if kind == 'init':
                        compared = dict(data)
                        for key in init_defaults:
                            if key in event['data']:
                                compared[key] = event['data'][key]
                            else:
                                compared.pop(key, None)
                    if kind in ('init', 'project_bind') and 'execution_target' in data and 'target_generation' in event['data']:
                        compared = {**compared, 'target_generation': event['data']['target_generation']}
                    require(event['kind'] == kind and event['chief_id'] == owner and digest(event['data']) == digest(compared), 'event_id_conflict')
                    artifact = {'artifact': feedback.publish(self.root, self.run_id, event_id, event['data'])} if kind == 'feedback' else {}
                    result = {**artifact, 'run_id': self.run_id, 'revision': len(events), 'event_revision': event['revision'],
                              'event_id': event_id, 'committed': False, 'external_attempt_once': False}
                    if kind == 'init':
                        result['supervision'] = supervision.describe(state)
                    if kind == 'ctq_claim':
                        task = state['tasks'][data['task_id']]
                        result.update(queue_id=task['ctq_queue'], item_id=task['roadmap_item'], task_id=task['task_id'])
                    return result
            if parent_submission:
                owner = (state.get('owner_reassignment') or {}).get('supervising_chief', state['chief_id'])
                if revision is None:
                    revision = len(events)
            require(len(events) == revision, 'revision_conflict')
            require(len(events) < MAX_EVENTS, 'journal_bound')
            if kind == 'ctq_cursor':
                ctq.verify_cursor(events, data.get('revision'), data.get('event_id'))
            courier.check_new(state, events, kind, data)
            require(not state or reassignment.writer(state, kind, data, owner, participant=parent_submission),
                    'chief_owner_mismatch')
            if kind in ('codex_start', 'codex_continue'):
                require('execution_target' in data, 'execution_target_required')
            if kind in ('init', 'project_bind') and 'execution_target' in data:
                from .project_work import lookup, target_choices
                generation, _choices = target_choices(lookup(self.root, data.get('project_id'))['work'])
                data = {**data, 'target_generation': generation + 1}
            # Freeze the supervisor instruction in new task episodes only; old receipts and
            # attempts still render their exact historical packet during reducer replay.
            if kind == 'assign' or (kind == 'plan' and isinstance(data.get('lanes'), list)
                                    and any(isinstance(row, dict) and 'task' in row for row in data['lanes'])):
                data = {'active_wait_version': 3, 'role_faq_version': 1, **data}
            if kind == 'chief_helper_intent' and data.get('action') == 'spawn_agent':
                data = {'role_faq_version': 1, **data}
            if kind == 'response_watch':
                data = {**data, 'stall_policy_version': 3}
            if kind == 'init' and 'chief_source' in init_defaults:
                data = {**data, 'chief_source': chief_profile.default_source()}
                raw = encoded(data)
                require(len(raw) <= MAX_COMMAND, 'command_bound')
                scan_secrets(raw)
            if kind == 'chief_bootstrap_send':
                require('frozen_carrier' not in data, 'carrier_is_store_owned')
                if 'handoff_locator' in data:
                    require('generation' in data, 'invalid_fields')
                    packet = chief_profile.generation(state, data['generation'])['packet']
                    ref = bootstrap_reference.reference(packet, data['handoff_locator'], event_id,
                                                        chief_profile.render_message(packet).encode())
                    message = chief_profile.render_message(ref)
                    data = {**data, 'frozen_carrier': {'message': message, 'sha256': sha(message.encode())}}
                    require(len(encoded(data)) <= MAX_COMMAND, 'command_bound')
            at = timestamp(self.clock())
            event = {'revision': revision + 1, 'event_id': event_id, 'at': at, 'chief_id': owner,
                     'kind': kind, 'data': data, 'token': secrets.token_hex(16), 'surface_policy_version': 1, 'project_host_policy': 1}
            if kind in {'readback', 'go_readback'} and data.get('outcome') == 'delivered':
                # Older journals may contain labels accepted by their original reducer.
                # A new observation needs an actual user/assistant ref, never a generic UI placeholder.
                for key in ('user_ref', 'assistant_ref'):
                    ref = data.get(key)
                    require(not isinstance(ref, str) or not re.fullmatch(r'fallback-turn-[0-9]+|UNKNOWN', ref, re.I),
                            'unidentified_turn')
            if kind == 'child_readback' and data.get('outcome') == 'confirmed':
                provider = data.get('provider_id')
                require(isinstance(provider, str) and provider.strip().upper() != UNKNOWN, 'child_provider_unconfirmed')
            state = reduce_event(state, self.run_id, event)
            bootstrap_message = None
            if kind == 'chief_bootstrap_send':
                item = chief_profile.generation(state, data['generation'])
                attempt = item['attempts'][-1]
                bootstrap_message = (data['frozen_carrier']['message'] if 'frozen_carrier' in data
                                     else chief_profile.render_message(item['packet']))
                # Keep historical reducers/replays identical; only a new Send must fit the text budget.
                if data['generation'] > 1:
                    require(len(bootstrap_message.encode()) <= bootstrap_reference.MAX_FIRST_MESSAGE,
                            'successor_bootstrap_locator_required')
                if 'reference' in attempt:
                    require(data['handoff_locator']['journal_root'] == str(self.root), 'bootstrap_journal_root_mismatch')
            native_child = None
            if kind in {'child_plan', 'chief_helper_plan', 'child_control'}:
                native_child = next(c for c in state['children'].values() if c['operation']['id'] == event_id)
                if kind in {'child_plan', 'chief_helper_plan'}:
                    qualify_new_spawn(state, native_child)
                else:
                    require(native_child['provider_id'].strip().upper() != UNKNOWN, 'child_provider_unconfirmed')
            events.append(event)
            raw = encoded({'schema': SCHEMA, 'run_id': self.run_id, 'events': events, 'sha256': digest([SCHEMA, self.run_id, events])})
            require(len(raw) <= MAX_JOURNAL, 'journal_bound')
            if kind == 'feedback':
                feedback.publish(self.root, self.run_id, event_id, data)
            durable(self.file, raw)
            result = {'run_id': self.run_id, 'revision': state['revision'], 'event_id': event_id,
                      'committed': True, 'external_attempt_once': kind in stall.EFFECTS or kind in supervisor_orders.EFFECTS or kind in {'dispatch', 'go', 'child_plan', 'child_control', 'chief_bootstrap', 'chief_helper_plan', 'chief_bootstrap_send', 'chief_helper_intent', 'courier_send', 'courier_tab_intent'}}
            if kind in {'init', 'parent', 'configure', 'chief_observe', 'chief_capabilities', 'supervision_set'}:
                result['supervision'] = supervision.describe(state, data.get('parent_id'))
                if kind == 'init':
                    result['supervision']['startup_notice']['fresh_notice_required'] = True
            if kind == 'owner_reassign':
                result['handoff_writer'] = state['owner_reassignment']['supervising_chief']
                result['successor_id'] = data['successor_id']
            if kind == 'feedback':
                result['artifact'] = state['feedback'][event_id]['artifact']
            if kind in stall.EFFECTS:
                case = state['response_recoveries'][data['recovery_id']]
                result.update(attempt_id=event_id, target=case['binding'], observer=case['observer'])
                if kind == 'response_continue':
                    result.update(target=case['continuation'].get('new_chat', case['binding']),
                                  message=stall.continuation_message(case, 'new_chat' in case['continuation']),
                                  message_sha256=case['continuation']['message_sha256'],
                                  checkpoint_sha256=case['checkpoint_sha256'])
            elif kind == 'chief_bootstrap_send':
                result.update(message=bootstrap_message, surface_ref=data['surface_ref'], url=data.get('url'))
                if 'reference' in attempt:
                    result.update(packet_sha256=attempt['packet_sha256'], message_sha256=attempt['message_sha256'])
                else:
                    result['packet'] = item['packet']
            elif kind == 'chief_helper_intent':
                value = chief_profile.generation(state, data['generation'])['helpers'][data['role']]['operations'][-1]
                result.update(operation=value, native_control=value['action'], arguments=value['call'])
            elif kind == 'chief_bootstrap':
                row = chief.generation(state, data['chief_id'])
                result.update(packet=row['packet'], surface_ref=row['surface_ref'], url=row['url'])
            elif kind in {'dispatch', 'go'}:
                task = state['tasks'][data['task_id']]
                parent = state['parents'][task['parent_id']]
                packet = go_packet(state, task['task_id']) if kind == 'go' else assignment(state, task['task_id'])
                result.update(packet=packet, surface_ref=parent['surface_ref'], url=parent['url'])
            elif native_child is not None:
                result.update(child_id=native_child['child_id'], operation=native_child['operation'],
                              applicable_settings=native_child['applicable_settings'])
                if chief.enabled(state) or chief_profile.enabled(state):
                    owner = native_child['parent_id']
                    surface = (state['chief_generations'] if native_child.get('lineage') == 'chief'
                               else state['parents'])[owner]
                    result.update(native_owner={'owner_id': owner, 'session_id': surface['session_id'], 'url': surface['url']},
                                  path=native_child['path'], provider_id=native_child['provider_id'])
                if kind == 'child_plan':
                    result['native_role_guidance'] = 'sessions faq --role native; report protective fallback to your manager.'
                if 'confirmed_inheritance' in native_child:
                    result['confirmed_inheritance'] = native_child['confirmed_inheritance']
            if kind == 'ctq_claim':
                task = state['tasks'][data['task_id']]
                result.update(queue_id=task['ctq_queue'], item_id=task['roadmap_item'], task_id=task['task_id'])
            if kind == 'finish':
                result['completion'] = state['completion']
            if kind == 'plan':
                result['actions'] = queue(state, instant(at), events)['actions']
            if strict(state) and kind in {'chief_ack', 'chief_review', 'upgrade', 'roadmap', 'roadmap_block', 'roadmap_unblock', 'roadmap_unmet',
                                           'roadmap_probe', 'result', 'result_handled', 'parent_ready', 'result_operation_readback', 'accept', 'return', 'started', 'withdraw'}:
                progress = queue(state, instant(at), events)
                result['continuation'] = {'revision': state['revision'], 'goal_status': progress['goal_status'],
                                          'actions': progress['actions'], 'cursor': progress['result_cursor'],
                                          'unread_results': progress['unread_results'], 'supervision': progress['supervision']}
                if 'capacity' in progress:
                    result['continuation']['capacity'] = progress['capacity']
                if 'lanes' in progress:
                    result['continuation']['lanes'] = progress['lanes']
            return result
