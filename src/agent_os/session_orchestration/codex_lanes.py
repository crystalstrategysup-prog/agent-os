"""Replayable terminal sessions. An attempt is reserved before the provider is touched."""

from ..codex_launch import PROVIDER
from ..safeio import digest, identifier
from .execution import reserves_scope
from .project_work import execution_target, target_path
from .validation import (
    enum,
    fields,
    hex_digest,
    instant,
    number,
    overlap,
    require,
    scope,
    string,
    strings,
)

TERMINAL = {'completed', 'failed', 'interrupted', 'unavailable'}
EVENTS = {'codex_start', 'codex_continue', 'codex_thread', 'codex_turn', 'codex_dispatch', 'codex_outcome', 'codex_stop'}


def selection(value):
    fields(value, optional=('family', 'reason', 'effort', 'speed', 'owner_instruction'))
    family = enum(value.get('family', 'sol'), ('sol', 'astra'))
    speed = enum(value.get('speed', 'standard'), ('standard', 'fast', 'ultrafast'))
    if family == 'astra':
        string(value.get('reason'), 500)
    if speed != 'standard' or 'owner_instruction' in value:
        instruction = fields(value.get('owner_instruction'), ('speed',))
        require(instruction['speed'] == speed, 'owner_speed_instruction_mismatch')
    if 'effort' in value:
        enum(value['effort'], ('low', 'medium', 'high', 'xhigh', 'max', 'ultra'))
    return {**value, 'family': family, 'speed': speed}


def latest(lane):
    return lane['attempts'][-1]


def plan_node(value):
    """Bounded handoff from an owning plan; references remain caller declarations."""
    fields(value, ('work_id', 'basis_sha256', 'inputs', 'outcome', 'receiver'))
    return {'work_id': identifier(value['work_id']), 'basis_sha256': hex_digest(value['basis_sha256']),
            'inputs': strings(value['inputs'], string), 'outcome': string(value['outcome']),
            'receiver': string(value['receiver'])}


def check_writers(state, writes, own=None):
    for lane in state.get('codex_sessions', {}).values():
        if lane is not own and lane['attempts'] and latest(lane)['status'] not in TERMINAL:
            require(not overlap(writes, latest(lane)['write_scope']), 'write_scope_reserved')


def reserve(state, kind, data, event):
    fields(data, ('workspace', 'jobs'), ('settings', 'executor', 'target_gates', 'timeout_seconds', 'owner_hosts', 'project_id', 'execution_target', 'origin_readbacks', 'planning_version'))
    planned = 'planning_version' in data
    if planned:
        number(data['planning_version'], 1, 1)
    require(state['rotation']['phase'] == 'active' and instant(event['at']) < instant(state['rotation']['deadline']),
            'chief_drain_required')
    workspace = target_path(data['workspace'])
    target = execution_target(data['execution_target']) if 'execution_target' in data else None
    if target:
        require(target['workspace'] == workspace, 'project_workspace_conflict')
    if 'project_id' in data:
        require(data['project_id'] == state.get('project_work', {}).get('project_id'), 'project_identity_conflict')
    settings = selection(data.get('settings', {}))
    if 'owner_hosts' in data:
        from .owner_hosts_bridge import validate_policy
        validate_policy(data['owner_hosts'])
    limits = data.get('timeout_seconds', 120)
    number(limits, 1, 1800)
    jobs = data['jobs']
    require(isinstance(jobs, list) and 1 <= len(jobs) <= 256, 'codex_batch_size')
    lanes = state.setdefault('codex_sessions', {})
    for job in jobs:
        fields(job, ('id', 'prompt'), ('write_scope', 'acceptance', 'development_level', 'role', 'settings', 'capabilities',
                                      *(('plan_node',) if planned else ())))
        key = identifier(job['id'])
        prompt = string(job['prompt'], 20000)
        role = enum(job.get('role', 'leaf'), ('leaf', 'manager'))
        writes = scope(job.get('write_scope', []))
        if kind == 'codex_start':
            require(key not in state['parents'] and key != state['chief_id'], 'codex_session_in_use')
            if key in lanes:
                lane = lanes[key]
                require(lane['thread_id'] is None and lane['workspace'] == workspace
                        and latest(lane)['status'] == 'unavailable', 'codex_session_in_use')
            else:
                lane = lanes[key] = {'id': key, 'mode': 'codex_cli', 'provider': PROVIDER, 'workspace': workspace,
                                     'thread_id': None, 'attempts': []}
        else:
            require(key in lanes, 'codex_session_unknown')
            lane = lanes[key]
            require(lane['thread_id'] and lane['workspace'] == workspace and latest(lane)['status'] in TERMINAL,
                    'codex_original_attempt_pending')
        if target:
            previous = lane.get('execution_target')
            if previous:
                require(all(previous.get(k) == target.get(k) for k in ('host_id', 'workspace', 'launcher'))
                        and (not previous.get('hostname') or not target.get('hostname')
                             or previous['hostname'].casefold() == target['hostname'].casefold()),
                        'codex_original_execution_target_required')
            elif lane['attempts'] and lane['thread_id']:
                evidence = data.get('origin_readbacks', {}).get(key, {})
                require(latest(lane)['status'] in TERMINAL and lane['thread_id'] is not None
                        and evidence.get('thread_id') == lane['thread_id'] and evidence.get('host_id') == target['host_id']
                        and string(evidence.get('evidence'), 500), 'codex_original_host_evidence_required')
            lane['execution_target'] = target
        check_writers(state, writes, own=lane)
        for task in state['tasks'].values():
            if reserves_scope(state, task):
                require(not overlap(writes, task['write_scope']), 'write_scope_reserved')
        for order in state.get('supervisor_orders', {}).values():
            if not order['resolved']:
                require(not overlap(writes, order['write_scope']), 'supervisor_order_scope_held')
        prior = latest(lane) if planned and kind == 'codex_continue' else {}
        previous_node = prior.get('plan_node')
        node = plan_node(job['plan_node']) if 'plan_node' in job else previous_node
        same_work = bool(prior) and (not node or (previous_node and node['work_id'] == previous_node['work_id']))
        same_basis = same_work and node == previous_node and (node is not None or prompt == prior['prompt'])
        level = prior['development_level'] if same_work else state['development_level']
        acceptance = job.get('acceptance', [prompt])
        provenance = 'explicit' if 'acceptance' in job else 'goal_fallback'
        if 'acceptance' not in job and same_basis and prior.get('criteria_source') in ('explicit', 'retained'):
            acceptance, provenance = prior['acceptance'], 'retained'
        if planned and writes:
            require(provenance != 'goal_fallback', 'codex_write_acceptance_required')
        require(isinstance(acceptance, list) and 0 < len(acceptance) <= 32, 'codex_acceptance')
        for criterion in acceptance:
            string(criterion, 20000)
        required = job.get('capabilities', ['filesystem_read', *(['filesystem_write'] if writes else [])])
        require(isinstance(required, list) and 0 < len(required) <= 4
                and all(x in ('filesystem_read', 'filesystem_write', 'network_http', 'loopback_http') for x in required)
                and len(set(required)) == len(required)
                and bool(writes) == ('filesystem_write' in required), 'codex_capability_scope')
        lane['attempts'].append({'attempt_id': event['event_id'], 'at': event['at'], 'status': 'reserved',
                                 'requested': selection(job['settings']) if 'settings' in job else settings,
                                 'role': role, 'write_scope': writes, 'prompt': prompt, 'acceptance': acceptance,
                                 'development_level': number(job.get('development_level', level), 1, 5),
                                 'required_capabilities': required, 'turn_id': None, 'stop': None})
        if planned:
            latest(lane).update(planning_version=1, criteria_source=provenance)
            if node:
                latest(lane)['plan_node'] = node
        if target:
            latest(lane)['execution_target'] = target
            latest(lane)['transport_request_id'] = 'codex-' + digest([state['run_id'], event['event_id'], key, target])[:40]


def apply(state, kind, data, event):
    if kind in ('codex_start', 'codex_continue'):
        reserve(state, kind, data, event)
        return
    common = ('id', 'attempt_id')
    extra = {'codex_thread': ('thread_id', 'configured', 'observed'),
             'codex_dispatch': (), 'codex_turn': ('thread_id', 'turn_id'), 'codex_stop': ('turn_id',),
             'codex_outcome': ('status', 'reason')}[kind]
    optional = {'codex_thread': ('execution_platform',), 'codex_outcome': ('text', 'result_sha256', 'truncated')}
    fields(data, (*common, *extra), (*optional.get(kind, ()), 'transport_operation_id'))
    lane = state.get('codex_sessions', {}).get(identifier(data['id']))
    require(lane and latest(lane)['attempt_id'] == data['attempt_id'], 'codex_attempt_mismatch')
    attempt = latest(lane)
    if 'transport_operation_id' in data:
        operation = string(data['transport_operation_id'], 200)
        require(attempt.get('transport_operation_id', operation) == operation, 'transport_operation_mismatch')
        attempt['transport_operation_id'] = operation
    if kind == 'codex_thread':
        thread = identifier(data['thread_id'])
        require(attempt['status'] == 'reserved' and lane['thread_id'] in (None, thread)
                and all(other is lane or other['thread_id'] != thread for other in state['codex_sessions'].values()),
                'codex_thread_mismatch')
        for name in ('configured', 'observed'):
            fields(data[name], ('model', 'effort', 'speed'))
            for value in data[name].values():
                string(value, 120)
        if 'execution_platform' in data:
            attempt['execution_platform'] = string(data['execution_platform'], 64)
        lane['thread_id'] = thread
        attempt.update(status='bound', configured=data['configured'], observed=data['observed'])
    elif kind == 'codex_dispatch':
        require(attempt['status'] == 'bound', 'codex_dispatch_mismatch')
        attempt['status'] = 'dispatching'
    elif kind == 'codex_turn':
        require(attempt['status'] == 'dispatching' and data['thread_id'] == lane['thread_id'], 'codex_thread_mismatch')
        attempt.update(status='running', turn_id=identifier(data['turn_id']))
    elif kind == 'codex_stop':
        require(attempt['status'] == 'running' and attempt['turn_id'] == data['turn_id'] and not attempt['stop'],
                'codex_turn_mismatch')
        attempt['stop'] = event['event_id']
    else:
        outcome = enum(data['status'], TERMINAL | {'unknown'})
        require(attempt['status'] not in TERMINAL and (outcome != 'completed' or attempt['turn_id']), 'codex_outcome_mismatch')
        attempt.update(status=outcome, reason=string(data['reason'], 300))
        if 'text' in data:
            require(outcome == 'completed', 'codex_result_mismatch')
            attempt.update(text=string(data['text'], 12000), result_sha256=hex_digest(data.get('result_sha256')),
                           truncated=data.get('truncated') is True)
        attempt['observed_at'] = event['at']


def actions(state):
    for lane in state.get('codex_sessions', {}).values():
        op = latest(lane)
        yield {'action': {'unknown': 'reconcile_original_codex_attempt', 'completed': 'read_codex_result',
                          'failed': 'read_codex_failure', 'unavailable': 'read_codex_failure',
                          'interrupted': 'read_codex_interruption'}.get(op['status'], 'observe_codex_attempt'),
               'session_id': lane['id'], 'attempt_id': op['attempt_id'], 'thread_id': lane['thread_id'],
               'turn_id': op['turn_id'], 'status': op['status'],
               **{k: op[k] for k in ('execution_target', 'transport_request_id', 'transport_operation_id') if k in op}}
