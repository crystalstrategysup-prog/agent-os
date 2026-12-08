"""Deterministic reducer for one chief, its lanes and their exact assignment episodes."""

import re

from ..safeio import digest, identifier
from . import chief, chief_profile, execution, results, roadmap, supervision, surface_policy
from .validation import (
    MODES,
    ROLES,
    UNKNOWN,
    capabilities,
    conversation,
    enum,
    evidence_text,
    fields,
    hex_digest,
    instant,
    number,
    observed,
    overlap,
    relpath,
    require,
    requirements,
    scope,
    string,
    strings,
    window,
)

SCHEMA = 'agentos.chatgpt-run/v1'
TERMINAL = {'accepted', 'returned', 'withdrawn'}
RESERVED = {'dispatch_unknown', 'dispatched', 'ack', 'running', 'result'}


def lookup(rows, key):
    identifier(key)
    require(key in rows, 'unknown_id')
    return rows[key]


def active(state, parent, at):
    for timer in (state['rotation'], parent['rotation']):
        require(timer['phase'] == 'active' and instant(at) < instant(timer['deadline']), 'rotation_drain_required')


def init(run, data, at, token=None):
    fields(data, ('chief_id', 'objective'), ('development_level', 'started_at', 'protocol_version',
                                               'chief_profile', 'chief_source', 'chief_instructions', 'result_cursor_version', 'surface_policy_version', 'project_host_policy', 'project_id', 'scope', 'supervising_run', 'execution_target', 'target_generation', 'supervision_policy'))
    start = data.get('started_at', at)
    require(instant(start) <= instant(at), 'future_start')
    rotation = window(start)
    version = {'protocol_version': number(data['protocol_version'], 2, 4)} if 'protocol_version' in data else {}
    state = {'schema': SCHEMA, **version, 'run_id': run, 'revision': 0, 'chief_id': identifier(data['chief_id']),
            'objective': string(data['objective']), 'development_level': number(data.get('development_level', 1), 1, 5),
            'rotation': rotation, 'parents': {}, 'children': {}, 'tasks': {}, 'archives': {}, 'handoffs': []}
    if 'project_host_policy' in data:
        state['project_host_policy'] = number(data['project_host_policy'], 1, 1)
    if 'surface_policy_version' in data:
        state['surface_policy_version'] = number(data['surface_policy_version'], 1, 1)
    if 'supervision_policy' in data:
        state['supervision_policy'] = supervision.checked_settings(data['supervision_policy'], state)
    if any(key in data for key in ('project_id', 'scope', 'supervising_run', 'execution_target', 'target_generation')):
        from .project_work import bind
        bind(state, {key: data[key] for key in ('project_id', 'scope', 'supervising_run', 'execution_target', 'target_generation') if key in data})
    if 'result_cursor_version' in data:
        require(data['result_cursor_version'] == 1 and type(data['result_cursor_version']) is int
                and chief_profile.enabled(state), 'invalid_result_cursor_version')
        state['result_cursor_version'] = 1
    if chief.enabled(state):
        state['chief_generations'] = {}
        chief.prepare_generation(state, state['chief_id'])
    if chief_profile.enabled(state):
        chief_profile.initialize(state, data, token, at)
    else:
        require(not any(key in data for key in ('chief_profile', 'chief_source', 'chief_instructions')),
                'chief_profile_requires_protocol_v4')
    return state


def new_parent(state, data, at):
    fields(data, ('parent_id', 'mode', 'role'), ('requested', 'started_at', 'agreement', 'supervision_policy', 'owner_instruction'))
    key = identifier(data['parent_id'])
    mode = enum(data['mode'], MODES)
    role = enum(data['role'], ROLES)
    require(key not in state['parents'] and key not in state.get('codex_sessions', {}) and key != state['chief_id'], 'id_conflict')
    require(key not in state.get('chief_generations', {}), 'id_conflict')
    require(not chief_profile.enabled(state) or all(g['chief_id'] != key for g in
            state['chief']['generations'].values()), 'id_conflict')
    require(len(state['parents']) < 256, 'parent_bound')
    siblings = [p for p in state['parents'].values() if p['rotation']['phase'] != 'handed_off']
    require(sum(p['mode'] == mode for p in siblings) < (3 if mode == 'chat_pro' else 6), 'parent_cap')
    if role == 'supervisor':
        require(not supervisor_present(state), 'supervisor_exists')
    start = data.get('started_at', at)
    require(instant(start) <= instant(at), 'future_start')
    lane = {'parent_id': key, 'mode': mode, 'role': role, 'session_id': None, 'url': None,
            'phase': 'planned', 'surface_ref': None, 'evidence': None, 'observed_at': None, 'capabilities_at': None,
            'requested': surface_policy.parent(state, mode, data.get('requested', {}), data.get('agreement'), data.get('owner_instruction')),
            'agreement': data.get('agreement'), 'observed': observed({}),
            'capabilities': capabilities({}), 'rotation': window(start)}
    if 'surface_policy_version' in state:
        lane['surface_policy_version'] = state['surface_policy_version']
    if 'owner_instruction' in data:
        lane['owner_instruction'] = data['owner_instruction']
    state['parents'][key] = lane
    if 'supervision_policy' in data:
        lane['supervision_policy'] = supervision.checked_settings(data['supervision_policy'], state, key)
    return lane


def supervisor_present(state):
    return any(p['role'] == 'supervisor' and p['rotation']['phase'] != 'handed_off'
               for p in state['parents'].values()) or any(
        child['role'] == 'supervisor' and child['status'] != 'released' for child in state['children'].values())


def bind_url(state, parent, url):
    conversation(url)
    require(all(g.get('url') != url for g in state.get('chief_generations', {}).values()), 'conversation_in_use')
    if chief_profile.enabled(state):
        require(all(g['url'] != url and not any(a['outcome'] != 'absent' and
                    a['observation'].get('url') == url for a in g['attempts'])
                    for g in state['chief']['generations'].values()), 'conversation_in_use')
    require(parent['url'] in {None, url}, 'conversation_mismatch')
    require(all(p['url'] != url or p is parent for p in state['parents'].values()), 'conversation_in_use')
    parent.update(url=url, session_id=url.rsplit('/', 1)[1])


def configure(state, data, at):
    fields(data, ('parent_id', 'mode', 'surface_ref', 'observed', 'evidence'), ('url', 'capabilities', 'supervision_policy', 'owner_instruction'))
    parent = lookup(state['parents'], data['parent_id'])
    require(parent['rotation']['phase'] != 'handed_off', 'parent_retired')
    if 'surface_policy_version' in state and ('surface_policy_version' not in parent or 'owner_instruction' in data):
        # Past Work selection belongs to the historical episode. A fresh readback
        # may authorize a new tier, otherwise use Standard on subsequent sends.
        selection = {key: value for key, value in parent['requested'].items() if key != 'speed' and value != UNKNOWN}
        owner = data.get('owner_instruction', {})
        bound = bool(parent['surface_ref'] and parent['url'] and parent['session_id'])
        parent['requested'] = surface_policy.parent(state, parent['mode'], selection, parent['agreement'], owner, existing=bound)
        parent['surface_policy_version'] = state['surface_policy_version']
        parent['owner_instruction'] = owner
    require(enum(data['mode'], MODES) == parent['mode'], 'surface_mode_mismatch')
    ref = identifier(data['surface_ref'])
    if execution.strict(state):
        for task in state['tasks'].values():
            original = task.get('dispatch_observation', {})
            if task['parent_id'] == parent['parent_id'] and task['phase'] == 'dispatch_unknown' and original.get('url') is None:
                require(ref == original.get('surface_ref') and data.get('url') is None,
                        'unknown_dispatch_binding_requires_readback')
    # A new conversation starts on a transient tab. Do not rebind an unconfirmed
    # dispatch to a different tab after a timeout or a coordinator restart.
    if parent['surface_ref'] and parent['surface_ref'] != ref:
        parent.update(capabilities=capabilities({}), capabilities_at=None)
        require(parent['url'] is not None and data.get('url') == parent['url'], 'surface_rebind_requires_url')
    require(all(p is parent or p['surface_ref'] != ref or p['rotation']['phase'] == 'handed_off'
                for p in state['parents'].values()), 'surface_in_use')
    if chief.enabled(state):
        chief.check_destination(state, parent, ref, data.get('url'))
    if chief_profile.enabled(state):
        require(all(not any(a['outcome'] != 'absent' and a['observation']['surface_ref'] == ref
                            for a in g['attempts']) for g in state['chief']['generations'].values()),
                'chief_surface_in_use')
    if 'url' in data:
        bind_url(state, parent, data['url'])
    parent.update(phase='configured', surface_ref=ref, observed=observed(data['observed']),
                  observed_at=at, evidence=string(data['evidence'], 500))
    if 'capabilities' in data:
        parent.update(capabilities=capabilities(data['capabilities']), capabilities_at=at)
    if 'supervision_policy' in data:
        parent['supervision_policy'] = supervision.checked_settings(data['supervision_policy'], state, parent['parent_id'])


def assign(state, data, event, *, ctq_claim=False):
    if data.get('roadmap_item') in state.get('ctq', {}).get('items', {}):
        require(ctq_claim, 'ctq_claim_required')
    strict = execution.strict(state)
    extra = ('requirements', 'share_chief_objective', 'roadmap_item') if strict else ()
    if strict:
        data = roadmap.bind_roadmap_assignment(state, data)
    fields(data, ('task_id', 'parent_id', 'objective', 'write_scope', 'dependencies'),
           ('development_level', 'deadline', 'criteria', 'base', 'worktree', 'continues', 'instructions', 'canary', 'active_wait_version', 'role_faq_version', *extra))
    if state.get('supervisor_orders'):
        # A bulk plan also enters here for each nested assignment.
        from .supervisor_orders import guard
        guard(state, 'assign', data)
    parent = lookup(state['parents'], data['parent_id'])
    active(state, parent, event['at'])
    key = identifier(data['task_id'])
    require(key not in state['tasks'] and len(state['tasks']) < 1024, 'duplicate_or_excess_task')
    dependencies = strings(data['dependencies'])
    require(all(dep in state['tasks'] for dep in dependencies), 'unknown_dependency')
    write_scope = scope(data['write_scope'])
    level = number(data.get('development_level', 5 if parent['role'] == 'supervisor' else state['development_level']), 1, 5)
    require(parent['role'] != 'supervisor' or (not write_scope and level == 5), 'independent_supervisor_required')
    deadline = min(state['rotation']['deadline'], parent['rotation']['deadline'], key=instant)
    requested_deadline = data.get('deadline', deadline)
    require(instant(event['at']) < instant(requested_deadline) <= instant(deadline), 'invalid_task_deadline')
    if 'continues' in data:
        prior = lookup(state['tasks'], data['continues'])
        require(prior['phase'] in TERMINAL, 'prior_writer_unreleased')
    episode = 1 + sum(t['parent_id'] == parent['parent_id'] for t in state['tasks'].values())
    identity = {'run_id': state['run_id'], 'task_id': key, 'parent_id': parent['parent_id'],
                'episode': episode, 'nonce': event['token']}
    if 'base' in data:
        require(isinstance(data['base'], str) and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', data['base']), 'invalid_source_digest')
    if 'canary' in data:
        fields(data['canary'], ('path', 'sha256'))
        relpath(data['canary']['path'])
        hex_digest(data['canary']['sha256'])
    task = {**identity, 'identity': identity, 'role': parent['role'], 'objective': string(data['objective']),
            'development_level': level, 'deadline': requested_deadline, 'write_scope': write_scope,
            'dependencies': dependencies, 'criteria': strings(data.get('criteria', []), string),
            'base': data.get('base'), 'canary': data.get('canary'),
            'worktree': relpath(data['worktree']) if 'worktree' in data else None,
            'instructions': string(data['instructions'], 8000) if 'instructions' in data else None,
            'continues': data.get('continues'), 'receipts': {}, 'reviews': [], 'open_reviews': [], 'phase': 'planned', 'attempt_id': None}
    if 'role_faq_version' in data:
        task['role_faq_version'] = number(data['role_faq_version'], 1, 1)
    if 'active_wait_version' in data:
        task['active_wait_version'] = number(data['active_wait_version'], 1, 3)
        if task['active_wait_version'] == 2:
            # Configuration may change after dispatch. The ACK/GO must continue
            # naming these original assignment bytes, never a live policy view.
            task['supervision'] = supervision.legacy_describe(state, parent['parent_id'])
            task['delegation'] = supervision.delegation(
                chief.CHAT_POLICY if parent['mode'] == 'chat_pro' else chief.WORK_POLICY)
        elif task['active_wait_version'] == 3:
            planned = {**state, 'tasks': {**state['tasks'], key: task}}
            task['supervision'] = supervision.describe(planned, parent['parent_id'], historical='surface_policy_version' not in state)
            task['delegation'] = supervision.quiet_delegation(
                chief.CHAT_POLICY if parent['mode'] == 'chat_pro' else chief.WORK_POLICY)
    if strict:
        needed = requirements(data.get('requirements', {}))
        require(all(task[k] is not None for k in needed['source']), 'required_source_missing')
        task.update(requirements=needed, assigned_at=event['at'])
        if 'share_chief_objective' in data:
            sharing = fields(data['share_chief_objective'], ('reason',))
            task['share_chief_objective'] = {'reason': evidence_text(sharing['reason'])}
        if 'roadmap_item' in data:
            item = task['roadmap_item'] = data['roadmap_item']
            previous = [t for t in state['tasks'].values() if t.get('roadmap_item') == item and t['phase'] == 'returned']
            if previous:
                task['open_reviews'] = previous[-1]['open_reviews'][:]
    if chief.enabled(state) or chief_profile.enabled(state):
        task['execution_mode'] = parent['mode']
    if parent['mode'] == 'chat':
        task['delegation'] = {'native_children': False, 'method': 'Perform the assigned work in this chat.'}
    state['tasks'][key] = task


def assignment(state, key):
    task = lookup(state['tasks'], key)
    keys = ('identity', 'objective', 'role', 'development_level', 'deadline', 'write_scope', 'dependencies',
            'criteria', 'base', 'worktree', 'instructions', 'continues', 'canary')
    packet = {k: task[k] for k in keys}
    if execution.strict(state):
        packet.update(schema='agentos.chatgpt-task/v2', requirements=task['requirements'])
        if 'share_chief_objective' in task:
            packet['chief_objective'] = state['objective']
        if 'roadmap_item' in task:
            packet['roadmap_item'] = task['roadmap_item']
        packet['receipt_protocol'] = (
            'Return identity unchanged with ACK. Wait for a distinct GO naming this exact identity and packet digest. '
            'Report actual first activity with the GO attempt ID, activity kind, reference and evidence. '
            'Use only assigned scope, reserve native children through the chief, and release all writers before RESULT. '
            'Preserve the original attempt IDs for uncertain effects.')
    else:
        packet.update(schema='agentos.chatgpt-task/v1', chief_objective=state['objective'])
        packet['receipt_protocol'] = ('Return identity unchanged with ACK. Start writes only on chief confirmation of running. '
                                      'Stay inside assigned scope, reserve any native child scopes through the chief, and release '
                                      'all writers before RESULT. Preserve attempt IDs for uncertain effects.')
    if 'role_faq_version' in task:
        packet['role_guidance'] = 'Read sessions faq --role parent. Pass sessions faq --role native to every worker and reviewer. Report protective fallbacks via sessions submit-feedback using the same task identity and URL.'
    if task.get('active_wait_version') == 1:
        packet['receipt_protocol'] += (
            ' If you supervise subordinate sessions or native children, keep this response active during ordinary waits. '
            'Check their real progress, evidence, correctness and next action. Continue independent work. Otherwise set '
            'an absolute UTC next_check_at 180 seconds from now, or 60 seconds only on an explicitly selected ultrafast '
            'service tier. Ultra reasoning alone uses 180 seconds. An earlier actual deadline or new result wins. Use a bounded timed '
            'wait or yield; check the actual clock before sleeping. On wake inspect the real external receipt or activity '
            'and the shared journal. If overdue check immediately. Resume waiting on the same deadline when appropriate. '
            'A pending receipt or helper alone does not end your response. Preserve original effects and authority.')
    elif task.get('active_wait_version') == 2:
        packet['receipt_protocol'] += ' ' + supervision.INSTRUCTION
        packet['supervision'] = task['supervision']
        packet['delegation'] = task['delegation']
    elif task.get('active_wait_version') == 3:
        packet['receipt_protocol'] += ' ' + supervision.packet_instruction(task['supervision']['version'], codex_location=task['supervision'].get('codex_location'))
        packet['supervision'] = task['supervision']
        packet['delegation'] = task['delegation']
    if 'execution_mode' in task:
        packet['schema'] = 'agentos.chatgpt-task/v3'
        if 'delegation' not in packet:
            packet['delegation'] = chief.CHAT_POLICY if task['execution_mode'] == 'chat_pro' else chief.WORK_POLICY
    if 'result_cursor_version' in state:
        packet['result_submission'] = {
            'command': 'sessions submit-result', 'sender': 'assigned parent manager',
            'binding': 'Original identity and permanent parent_url. Submit one aggregate report on the shared journal.',
            'report_fields': ['parent_url', 'source_version', 'result_version', 'artifacts', 'criteria_done',
                              'criteria_open', 'next_eligible', 'operations']}
    if state['parents'][task['parent_id']]['mode'] == 'chat':
        packet['delegation'] = task['delegation']
        packet['role_guidance'] = 'Perform the assignment yourself. Publish the result and evidence in the journal.'
        packet['receipt_protocol'] = ('Return the assigned identity with ACK. Wait for its GO, report your own first '
                                      'observed activity and release your writers before publishing the result. '
                                      'Retain the original attempt ID for uncertain effects. Do not hire subagents.')
    work = state.get('chief', {}).get('source', {}).get('work')
    if 'ctq_queue' in task and work:
        packet['work_reference'] = {'run_id': state['run_id'], 'task_id': key, 'sha256': digest(work),
                                    'reader': 'sessions ctq --work-for-task TASK',
                                    'instruction': 'Read the pinned method from the project journal on first use or digest change.'}
    else:
        packet.update(chief_profile.work_delivery(state))
    return {**packet, 'packet_sha256': digest(packet)}


def lane_ready(parent, required_capabilities=()):
    require(parent['phase'] == 'configured', 'parent_not_configured')
    for key, expected in parent['requested'].items():
        if key == 'speed' and 'surface_policy_version' not in parent and expected == 'ultrafast' and parent['capabilities']['parent_speed'] == 'unavailable':
            continue
        seen = parent['observed'][key].casefold()
        if key == 'model' and parent['mode'] == 'work':
            seen = re.sub(r'^gpt-(\d+\.\d+) (astra|sol)$', r'gpt-\1-\2', seen)
        require(expected == UNKNOWN or seen == expected.casefold(), 'parent_setting_unconfirmed_' + key)
    for capability in required_capabilities:
        require(parent['capabilities'][capability] == 'supported', 'required_capability_' + capability)


def ready(state, task, at, *, after_release=False):
    require(not state.get('ctq', {}).get('paused'), 'ctq_project_paused')
    if 'ctq_queue' in task:
        from .ctq import ensure_available
        ensure_available(state['ctq']['queues'][task['ctq_queue']])
    if state.get('supervisor_orders'):
        from .supervisor_orders import guard
        guard(state, 'dispatch', {'task_id': task['task_id']})
    parent = state['parents'][task['parent_id']]
    active(state, parent, at)
    if chief.enabled(state):
        chief.ready_to_dispatch(state)
    if chief_profile.enabled(state):
        require(chief_profile.generation(state)['adoption'] is not None, 'chief_adoption_required')
    if 'surface_policy_version' in state and parent['mode'] == 'work' and 'surface_policy_version' not in parent:
        require(parent['observed']['speed'].casefold() == 'standard', 'parent_setting_unconfirmed_speed')
        parent = {**parent, 'requested': {**parent['requested'], 'speed': 'standard'}}
    lane_ready(parent, task.get('requirements', {}).get('capabilities', ()))
    if execution.strict(state):
        roadmap.roadmap_ready(state, task)
    require(instant(at) < instant(task['deadline']), 'task_deadline')
    require(all(state['tasks'][d]['phase'] == 'accepted' for d in task['dependencies']), 'dependency_pending')
    if state.get('codex_sessions'):
        from .codex_lanes import check_writers
        check_writers(state, task['write_scope'])
    for other in state['tasks'].values():
        if other is task:
            continue
        if not after_release and execution.reserves_parent(state, other):
            require(other['parent_id'] != task['parent_id'], 'parent_busy')
        if execution.reserves_scope(state, other):
            require(not overlap(other['write_scope'], task['write_scope']), 'write_scope_reserved')


def task_receipt(state, data):
    identity = data['identity']
    fields(identity, ('run_id', 'task_id', 'parent_id', 'episode', 'nonce'))
    number(identity['episode'], 1, 1024)
    task = lookup(state['tasks'], identity['task_id'])
    require(identity == task['identity'], 'receipt_identity_mismatch')
    return task


def check_unread_before_dispatch(state, task):
    if 'result_cursor_version' in state:
        for previous in state['tasks'].values():
            if previous['parent_id'] != task['parent_id'] or 'result' not in previous['receipts'] or 'result_handling' in previous:
                continue
            receipt = previous['receipts']['result']
            independent = (task.get('ctq_queue') is not None and task['ctq_queue'] == previous.get('ctq_queue')
                           and receipt['writers_released'] and receipt.get('report', {}).get('next_eligible') is True
                           and not any(results.open_operations(previous))
                           and not overlap(previous['write_scope'], task['write_scope']))
            require(independent, 'handle_parent_result_before_dispatch')


def dispatch(state, data, event):
    strict = execution.strict(state)
    fields(data, ('task_id', 'observation') if strict else ('task_id',))
    task = lookup(state['tasks'], data['task_id'])
    require(task['phase'] == 'planned', 'dispatch_already_started')
    check_unread_before_dispatch(state, task)
    if strict:
        earliest = task['receipts'].get('readback', {}).get('at', task['assigned_at'])
        execution.observe_for_send(state, task, data['observation'], event['at'], earliest)
        task['dispatch_observation'] = data['observation']
    ready(state, task, event['at'])
    task.update(phase='dispatch_unknown', attempt_id=event['event_id'], dispatch_at=event['at'])


def readback(state, data, at):
    fields(data, ('task_id', 'attempt_id', 'outcome', 'evidence'),
           ('url', 'packet_sha256', 'user_ref', 'assistant_ref', 'surface_ref', 'assistant_ref_namespace'))
    task = lookup(state['tasks'], data['task_id'])
    require(task['phase'] == 'dispatch_unknown' and identifier(data['attempt_id']) == task['attempt_id'], 'attempt_mismatch')
    outcome = enum(data['outcome'], ('unknown', 'absent', 'delivered'))
    evidence = string(data['evidence'], 500)
    parent = state['parents'][task['parent_id']]
    original = task.get('dispatch_observation', parent)
    if execution.strict(state):
        if outcome != 'unknown':
            evidence_text(evidence)
        require(instant(at) >= instant(task['dispatch_at']), 'dispatch_readback_stale')
        if outcome == 'delivered':
            require(data.get('surface_ref') == original['surface_ref'], 'readback_wrong_surface')
    if 'surface_ref' in data:
        require(identifier(data['surface_ref']) == original['surface_ref'], 'readback_wrong_surface')
    if 'url' in data:
        conversation(data['url'])
    if outcome == 'delivered':
        require(parent['url'] is not None or 'surface_ref' in data, 'first_readback_requires_surface')
        require(data.get('packet_sha256') == assignment(state, task['task_id'])['packet_sha256'], 'packet_mismatch')
        if execution.strict(state):
            execution.fresh_turns(state, data)
        else:
            require('assistant_ref_namespace' not in data, 'execution_protocol_required')
            require(identifier(data.get('user_ref')) != identifier(data.get('assistant_ref')), 'two_distinct_turns_required')
        bind_url(state, parent, data.get('url'))
        task['phase'] = 'dispatched'
    else:
        require(not any(k in data for k in ('packet_sha256', 'user_ref', 'assistant_ref', 'assistant_ref_namespace')), 'unexpected_readback_fields')
    if outcome == 'absent':
        require(data.get('surface_ref') == original['surface_ref'], 'absence_wrong_surface')
        if execution.strict(state) or parent['url']:
            expected_url = original.get('url') if execution.strict(state) else parent['url']
            require(data.get('url') == expected_url, 'absence_wrong_conversation')
        task['phase'] = 'planned'
    task['receipts']['readback'] = {'at': at, 'evidence': evidence, **data}


def receipt(state, kind, data, at):
    required = {'ack': (), 'running': (), 'result': ('summary', 'writers_released'),
                'accept': ('verification',), 'return': ('summary', 'writers_released')}[kind]
    optional = ('source_readback',) if kind == 'ack' else ('reason',) if kind == 'return' and execution.strict(state) else ()
    if kind == 'result':
        optional = ('report',)
    fields(data, ('identity', 'evidence', *required), optional)
    task = task_receipt(state, data)
    phases = {'ack': {'dispatched'}, 'running': {'ack'}, 'result': {'running'},
              'accept': {'result'}, 'return': {'dispatched', 'ack', 'running'}}
    if execution.strict(state) and kind == 'return':
        phases['return'].update(('go_delivered', 'result'))
    require(task['phase'] in phases[kind], 'invalid_receipt_transition')
    if execution.strict(state):
        evidence_text(data['evidence'])
        require(kind != 'running', 'started_requires_delivered_go')
        if kind == 'ack':
            require(instant(at) >= instant(task['receipts']['readback']['at']), 'ack_stale')
    if kind == 'ack':
        assigned = {k: task[k] for k in ('base', 'worktree', 'canary') if task[k] is not None}
        if assigned or 'source_readback' in data:
            proof = data.get('source_readback')
            fields(proof, (*assigned, 'evidence', 'checked_at'))
            require(all(assigned[k] == proof[k] for k in assigned), 'source_readback_mismatch')
            if execution.strict(state):
                evidence_text(proof['evidence'])
            else:
                string(proof['evidence'], 500)
            require(instant(task['dispatch_at']) <= instant(proof['checked_at']) <= instant(at), 'source_readback_stale')
    if kind == 'running':
        ready(state, task, at)
    if kind in {'result', 'return'}:
        require(data['writers_released'] is True, 'writer_release_required')
        require(all(c['status'] == 'released' for c in state['children'].values() if c['task_id'] == task['task_id']),
                'child_release_required')
        string(data['summary'], 4000)
        if execution.strict(state) and kind == 'return' and (task['phase'] == 'result' or 'reason' in data):
            evidence_text(data.get('reason'), 4000)
    if kind == 'result' and 'execution_mode' in task and task['execution_mode'] != 'chat':
        require(any(c['task_id'] == task['task_id'] and c.get('result') for c in state['children'].values()),
                'parent_native_result_required')
    if kind == 'result' and ('report' in data or 'result_cursor_version' in state):
        results.check_report(state, task, data.get('report'))
        if 'execution_mode' in task and task['execution_mode'] != 'chat':
            require(all(c.get('result') for c in state['children'].values()
                        if c['task_id'] == task['task_id'] and c['role'] == 'worker' and c['provider_id']),
                    'parent_native_result_required')
    if kind == 'accept':
        if 'execution_mode' in task:
            reviews = [r for r in task['reviews'] if r.get('lineage') == 'chief']
            require(reviews and reviews[-1]['verdict'] == 'pass', 'chief_acceptance_review_required')
        if execution.strict(state):
            roadmap.roadmap_accept(state, task)
            evidence_text(data['verification'], 2048)
        else:
            string(data['verification'])
        require(not task['open_reviews'], 'unresolved_independent_review')
        if 'result_cursor_version' in state or 'report' in task['receipts']['result']:
            require('result_handling' in task, 'result_handling_required')
    string(data['evidence'], 500)
    task['receipts'][kind] = {**data, 'at': at}
    task['phase'] = {'ack': 'ack', 'running': 'running', 'result': 'result', 'accept': 'accepted', 'return': 'returned'}[kind]
