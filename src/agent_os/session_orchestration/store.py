"""A bounded crash-consistent event journal; every projection is rebuilt from it."""

import os
import secrets
import stat
from datetime import UTC, datetime
from pathlib import Path

from ..handoff_store import bounded, durable, encoded, parse, publisher_lock, scan_secrets, sync_directory
from ..safeio import GateError, digest, identifier
from .children import qualify_new_spawn
from .lifecycle import reduce_event
from .model import SCHEMA, assignment, ready, supervisor_present
from .validation import UNKNOWN, archive_slug, fields, instant, number, require, timestamp

MAX_JOURNAL = 16 * 1024 * 1024
MAX_COMMAND = 128 * 1024
MAX_EVENTS = 8192


def queue(state, now):
    actions = []
    view = {'schema': 'agentos.chatgpt-poll/v1', 'run_id': state['run_id'], 'revision': state['revision'],
            'checked_at': timestamp(now), 'current_live_child_count': UNKNOWN, 'actions': actions}
    if state['rotation']['phase'] == 'completed':
        return {**view, 'phase': 'completed', 'finished_at': state['rotation']['finished_at']}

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
    if not supervisor_present(state):
        add('assign_independent_supervisor', preferred_mode='chat_pro', development_level=5)
    for p in state['parents'].values():
        if p['rotation']['phase'] != 'active' or state['rotation']['phase'] != 'active':
            continue
        if now >= min(instant(p['rotation']['deadline']), instant(state['rotation']['deadline'])):
            continue
        if p['phase'] == 'planned':
            add('configure_parent_in_browser', parent_id=p['parent_id'], mode=p['mode'])
        elif not any(t['parent_id'] == p['parent_id'] and t['phase'] not in {'accepted','returned','withdrawn'} for t in state['tasks'].values()):
            add('assign_scoped_task', parent_id=p['parent_id'])
    for t in state['tasks'].values():
        phase = t['phase']
        if phase == 'planned':
            try:
                ready(state, t, timestamp(now))
            except GateError as exc:
                add('hold_task', task_id=t['task_id'], reason=str(exc))
            else:
                add('prepare_dispatch', task_id=t['task_id'])
        else:
            action = {'dispatch_unknown': 'reconcile_original_send', 'dispatched': 'read_bound_ack', 'ack': 'confirm_start',
                      'running': 'observe_progress_or_result', 'result': 'verify_before_accepting'}.get(phase)
            if action:
                if phase == 'ack':
                    try:
                        ready(state, t, timestamp(now))
                    except GateError:
                        action = 'obtain_writer_release'
                add(action, task_id=t['task_id'], attempt_id=t['attempt_id'])
    for child in state['children'].values():
        if child['status'] != 'released':
            add('reconcile_native_operation' if child['operation']['outcome'] == 'unknown' else 'read_native_activity',
                child_id=child['child_id'], operation_id=child['operation']['id'], parent_id=child['parent_id'])
    return view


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
        return {**state, **{k: state['rotation'][k] for k in ('started_at', 'checkpoint_at', 'deadline')},
                'current_live_child_count': UNKNOWN}

    def history(self):
        _state, events = self._read()
        return events

    def packet(self, task):
        return assignment(self.status(), task)

    def poll(self):
        return queue(self.status(), self.clock())

    def create(self, command):
        fields(command, ('event_id', 'chief_id', 'objective'), ('development_level', 'started_at'))
        return self._commit('init', {k: v for k, v in command.items() if k != 'event_id'}, command['event_id'], 0, command['chief_id'])

    def apply(self, command):
        fields(command, ('event_id', 'expected_revision', 'kind', 'data'), ('chief_id',))
        kind = identifier(command['kind'])
        require(kind != 'init', 'use_init')
        return self._commit(kind, command['data'], command['event_id'], command['expected_revision'], command.get('chief_id'))

    def _commit(self, kind, data, event_id, revision, actor):
        identifier(event_id)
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
                    require(event['kind'] == kind and event['chief_id'] == owner and digest(event['data']) == digest(data), 'event_id_conflict')
                    return {'run_id': self.run_id, 'revision': len(events), 'event_revision': event['revision'],
                            'event_id': event_id, 'committed': False, 'external_attempt_once': False}
            require(len(events) == revision, 'revision_conflict')
            require(len(events) < MAX_EVENTS, 'journal_bound')
            require(not state or owner == state['chief_id'], 'chief_owner_mismatch')
            at = timestamp(self.clock())
            event = {'revision': revision + 1, 'event_id': event_id, 'at': at, 'chief_id': owner,
                     'kind': kind, 'data': data, 'token': secrets.token_hex(16)}
            if kind == 'child_readback' and data.get('outcome') == 'confirmed':
                provider = data.get('provider_id')
                require(isinstance(provider, str) and provider.strip().upper() != UNKNOWN, 'child_provider_unconfirmed')
            state = reduce_event(state, self.run_id, event)
            native_child = None
            if kind in {'child_plan', 'child_control'}:
                native_child = next(c for c in state['children'].values() if c['operation']['id'] == event_id)
                if kind == 'child_plan':
                    qualify_new_spawn(state, native_child)
                else:
                    require(native_child['provider_id'].strip().upper() != UNKNOWN, 'child_provider_unconfirmed')
            events.append(event)
            raw = encoded({'schema': SCHEMA, 'run_id': self.run_id, 'events': events, 'sha256': digest([SCHEMA, self.run_id, events])})
            require(len(raw) <= MAX_JOURNAL, 'journal_bound')
            durable(self.file, raw)
            result = {'run_id': self.run_id, 'revision': state['revision'], 'event_id': event_id,
                      'committed': True, 'external_attempt_once': kind in {'dispatch', 'child_plan', 'child_control'}}
            if kind == 'dispatch':
                task = state['tasks'][data['task_id']]
                parent = state['parents'][task['parent_id']]
                result.update(packet=assignment(state, task['task_id']), surface_ref=parent['surface_ref'], url=parent['url'])
            elif native_child is not None:
                result.update(child_id=native_child['child_id'], operation=native_child['operation'],
                              applicable_settings=native_child['applicable_settings'])
                if 'confirmed_inheritance' in native_child:
                    result['confirmed_inheritance'] = native_child['confirmed_inheritance']
            if kind == 'finish':
                result['completion'] = state['completion']
            if kind == 'plan':
                result['actions'] = queue(state, instant(at))['actions']
            return result
