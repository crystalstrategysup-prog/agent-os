"""A bounded crash-consistent event journal; every projection is rebuilt from it."""

import os
import secrets
import stat
from datetime import UTC, datetime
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
from ..safeio import GateError, digest, identifier
from . import chief, chief_profile, chief_profile_review, results, stall
from .children import qualify_new_spawn
from .execution import go_packet, reserves_parent, strict
from .lifecycle import reduce_event
from .model import SCHEMA, assignment, ready, supervisor_present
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


def queue(state, now, events=(), *, original_bindings=False):
    actions = []
    view = {'schema': 'agentos.chatgpt-poll/v1', 'run_id': state['run_id'], 'revision': state['revision'],
            'checked_at': timestamp(now), 'current_live_child_count': UNKNOWN, 'actions': actions}
    roadmap = roadmap_view(state, timestamp(now))
    if strict(state) or 'roadmap' in state:
        view.update(roadmap=roadmap, goal_status=roadmap['goal_status'])
    if chief_profile.enabled(state):
        view['chief_adoption'] = chief_profile.view(state)
    inbox = results.rows(state, events)
    view['result_cursor'] = inbox['cursor']
    view['unread_results'] = len(inbox['unread'])
    if state['rotation']['phase'] == 'completed':
        return {**view, 'phase': 'completed', 'finished_at': state['rotation']['finished_at'],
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
    actions.extend(stall.actions(state, now))
    actions.extend(results.pending_actions(state))
    for action in actions:
        if (original_bindings or 'result_cursor_version' in state) and action['action'] in (
                'reconcile_original_send', 'reconcile_original_go'):
            task = state['tasks'][action['task_id']]
            observation = task.get('go_observation' if action['action'] == 'reconcile_original_go' else
                                   'dispatch_observation', state['parents'][task['parent_id']])
            action.update(url=observation.get('url'), surface_ref=observation.get('surface_ref'))
    actions[:0] = [{'action': 'handle_parent_result', **{k: row[k] for k in
                   ('task_id', 'parent_id', 'parent_url', 'episode', 'result_event_id', 'result_revision', 'result_sha256')}}
                   for row in inbox['unread']]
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
            fields(event, ('revision', 'event_id', 'kind', 'data', 'at', 'token', 'chief_id'))
            require(type(event['revision']) is int and event['revision'] == revision, 'journal_revision')
            key = identifier(event['event_id'])
            require(key not in seen and (state is None or event['chief_id'] == state['chief_id']), 'journal_identity')
            seen.add(key)
            state = reduce_event(state, self.run_id, event)
        return state, events

    def status(self):
        state, _events = self._read()
        result = {**state, **{k: state['rotation'][k] for k in ('started_at', 'checkpoint_at', 'deadline')},
                  'current_live_child_count': UNKNOWN}
        if 'result_cursor_version' in state or any('result_handling' in t for t in state['tasks'].values()):
            inbox = results.rows(state, _events)
            result.update(result_cursor=inbox['cursor'], unread_results=len(inbox['unread']))
        if strict(state) or 'roadmap' in state:
            result['roadmap_progress'] = roadmap_view(state, timestamp(self.clock()))
        if chief_profile.enabled(state):
            result['chief_adoption'] = chief_profile.view(state)
        return result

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
        inbox['open_actions'] = queue(state, self.clock(), original_bindings=True)['actions']
        return inbox

    def poll(self):
        state, events = self._read()
        return queue(state, self.clock(), events)

    def next(self, parent=None):
        """Ready work and lookahead, without claiming or sending anything."""
        state, _events = self._read()
        result = queue(state, self.clock(), _events)
        if parent is not None:
            identifier(parent)
            require(parent in state['parents'], 'unknown_id')
            own = {key for key, task in state['tasks'].items() if task['parent_id'] == parent}
            result['actions'] = [action for action in result['actions']
                                 if action.get('parent_id') == parent or action.get('task_id') in own
                                 or action.get('subject') in {parent, state['chief_id']}]
            result['parent_id'] = parent
        return result

    def create(self, command):
        fields(command, ('event_id', 'chief_id', 'objective'), ('development_level', 'started_at', 'protocol_version',
                                                               'chief_profile', 'chief_source', 'chief_instructions'))
        require(type(command.get('protocol_version', 4)) is int and command.get('protocol_version', 4) in {2, 3, 4},
                'unsupported_protocol_version')
        data = {k: v for k, v in command.items() if k != 'event_id'}
        defaults = []
        if 'protocol_version' not in data:
            data['protocol_version'] = 4
            defaults.append('protocol_version')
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

    def apply(self, command):
        fields(command, ('event_id', 'expected_revision', 'kind', 'data'), ('chief_id',))
        kind = identifier(command['kind'])
        require(kind != 'init', 'use_init')
        return self._commit(kind, command['data'], command['event_id'], command['expected_revision'], command.get('chief_id'))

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
                    if kind == 'init':
                        compared = dict(data)
                        for key in init_defaults:
                            if key in event['data']:
                                compared[key] = event['data'][key]
                            else:
                                compared.pop(key, None)
                    require(event['kind'] == kind and event['chief_id'] == owner and digest(event['data']) == digest(compared), 'event_id_conflict')
                    return {'run_id': self.run_id, 'revision': len(events), 'event_revision': event['revision'],
                            'event_id': event_id, 'committed': False, 'external_attempt_once': False}
            if parent_submission:
                owner = state['chief_id']
                if revision is None:
                    revision = len(events)
            require(len(events) == revision, 'revision_conflict')
            require(len(events) < MAX_EVENTS, 'journal_bound')
            require(not state or owner == state['chief_id'], 'chief_owner_mismatch')
            if kind == 'init' and 'chief_source' in init_defaults:
                data = {**data, 'chief_source': chief_profile.default_source()}
                raw = encoded(data)
                require(len(raw) <= MAX_COMMAND, 'command_bound')
                scan_secrets(raw)
            at = timestamp(self.clock())
            event = {'revision': revision + 1, 'event_id': event_id, 'at': at, 'chief_id': owner,
                     'kind': kind, 'data': data, 'token': secrets.token_hex(16)}
            if kind == 'child_readback' and data.get('outcome') == 'confirmed':
                provider = data.get('provider_id')
                require(isinstance(provider, str) and provider.strip().upper() != UNKNOWN, 'child_provider_unconfirmed')
            state = reduce_event(state, self.run_id, event)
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
            durable(self.file, raw)
            result = {'run_id': self.run_id, 'revision': state['revision'], 'event_id': event_id,
                      'committed': True, 'external_attempt_once': kind in stall.EFFECTS or kind in {'dispatch', 'go', 'child_plan', 'child_control', 'chief_bootstrap', 'chief_helper_plan', 'chief_bootstrap_send', 'chief_helper_intent'}}
            if kind in stall.EFFECTS:
                case = state['response_recoveries'][data['recovery_id']]
                result.update(attempt_id=event_id, target=case['binding'], observer=case['observer'])
                if kind == 'response_continue':
                    result.update(message=case['message'], message_sha256=case['continuation']['message_sha256'],
                                  checkpoint_sha256=case['checkpoint_sha256'])
            elif kind == 'chief_bootstrap_send':
                value = chief_profile.generation(state, data['generation'])
                result.update(packet=value['packet'], message=chief_profile.render_message(value['packet']),
                              surface_ref=data['surface_ref'], url=data.get('url'))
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
                if 'confirmed_inheritance' in native_child:
                    result['confirmed_inheritance'] = native_child['confirmed_inheritance']
            if kind == 'finish':
                result['completion'] = state['completion']
            if kind == 'plan':
                result['actions'] = queue(state, instant(at), events)['actions']
            if strict(state) and kind in {'chief_ack', 'chief_review', 'upgrade', 'roadmap', 'roadmap_block', 'roadmap_unblock', 'roadmap_unmet',
                                           'roadmap_probe', 'result', 'result_handled', 'parent_ready', 'result_operation_readback', 'accept', 'return', 'started', 'withdraw'}:
                progress = queue(state, instant(at), events)
                result['continuation'] = {'revision': state['revision'], 'goal_status': progress['goal_status'],
                                          'actions': progress['actions'], 'cursor': progress['result_cursor'],
                                          'unread_results': progress['unread_results']}
                if 'lanes' in progress:
                    result['continuation']['lanes'] = progress['lanes']
            return result
