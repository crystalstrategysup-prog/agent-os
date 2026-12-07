"""Concurrent real Codex CLI work using the project run's one-shot journal."""

import re
import shutil
import socket
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from .. import codex_evidence
from ..codex_launch import PROVIDER, StdioRpc
from ..codex_team_provider import TeamProvider
from ..config import AgentOSPaths, load_config
from ..handoff_store import encoded, scan_secrets
from ..safeio import GateError, digest, identifier
from ..session_hub import CodexRunner, validate_workspace
from ..session_launch import LaunchError, launch, validate_request
from .codex_lanes import latest
from .project_work import execution_target, lookup, target_choices
from .validation import fields, require

_WRITE_LOCK = threading.Lock()


def write_event(store, actor, kind, data):
    event_id = 'codex-' + digest([kind, data['id'], data['attempt_id']])[:48]
    with _WRITE_LOCK:
        for retry in range(20):
            revision = store._read()[0]['revision']
            try:
                return store.apply({'event_id': event_id, 'expected_revision': revision, 'chief_id': actor,
                                    'kind': kind, 'data': data})
            except ValueError as exc:
                if str(exc) not in ('sessions_revision_conflict', 'GENERATION_CONFLICT') or retry == 19:
                    raise
                time.sleep(.025 * (retry + 1))


def execute_lane(store, actor, lane, batch, config, executable, *, evidence_home=None):
    op = latest(lane)
    oid = {'id': lane['id'], 'attempt_id': op['attempt_id']}

    def publish(kind, details):
        return write_event(store, actor, kind, {**oid, **details})

    def current():
        return latest(store._read()[0]['codex_sessions'][lane['id']])

    journal_stamp = None
    stop_event = None

    def stop_requested():
        nonlocal journal_stamp, stop_event
        info = store.file.stat()
        stamp = (info.st_ino, info.st_mtime_ns)
        if stamp != journal_stamp:
            stop_event = current()['stop']
            journal_stamp = stamp
        return stop_event

    def claim():
        require(current()['attempt_id'] == op['attempt_id'], 'codex_attempt_mismatch')
        publish('codex_dispatch', {})

    home = codex_evidence.user_home(evidence_home)
    state, events = store._read()
    origin = digest(events[0])
    from .chief_profile import work_delivery
    context = {**work_delivery(state), "write_scope": op["write_scope"],
               "assignment": {"original_objective": state.get("objective"), "run_id": store.run_id, "job_id": lane["id"], "plan_node": op.get("plan_node"),
                              "criteria_source": op.get("criteria_source")}}
    try:
        observation = codex_evidence.begin(
            home, "codex_team", [origin, store.run_id, lane["id"], op["attempt_id"]], store.file,
            {"original_goal": op["prompt"], "acceptance": op["acceptance"]},
            context=context, started=op["at"], requested=op["requested"],
            target=op.get("execution_target", {}).get("host_id"), checkpoint=digest(op),
            prior_attempt=lane["attempts"][-2]["attempt_id"] if len(lane["attempts"]) > 1 else None)
    except codex_evidence.STORE_ERRORS:
        # The run reservation already exists. Record the refusal before provider I/O.
        outcome = {"status": "unavailable", "reason": "codex_evidence_begin_unavailable"}
        publish("codex_outcome", outcome)
        return {"id": lane["id"], **outcome}

    rpc = provider = None
    outcome = {'status': 'unavailable', 'reason': 'codex_binary_unavailable'}
    try:
        if not executable:
            raise LaunchError('codex_binary_unavailable', status='UNAVAILABLE')
        configured = config.get('codex', {}).get('launch_request') or {}
        executor = batch.get('executor', configured.get('executor', {}))
        require(isinstance(executor, dict), 'codex_executor_required')
        executor = {**executor, 'id': executor.get('id', 'local-codex'),
                    'owner_approved_ref': executor.get('owner_approved_ref', store.run_id), 'provider': PROVIDER}
        if op['required_capabilities'] == ['filesystem_read']:
            executor.setdefault('approved_sandbox', 'read-only')
            executor.setdefault('approved_approval_policy', 'inherit')
        if 'approved_version' not in executor:
            version = subprocess.run([executable, '--version'], capture_output=True, text=True,
                                     check=True, timeout=10).stdout.strip()
            actual = re.fullmatch(r'codex(?:-cli)? ([0-9]+\.[0-9]+\.[0-9]+(?:[-.][A-Za-z0-9.-]+)?)', version)
            require(actual is not None, 'codex_binary_version_unknown')
            executor['approved_version'] = actual[1]
        workspace = validate_workspace(config, lane['workspace'])
        request = {'schema': 'agentos.session-launch/v1', 'launch_id': digest([store.run_id, oid]),
                   'original_goal': op['prompt'], 'scope': 'Write only the listed paths; empty write_scope means read-only.',
                   'authority': 'Bound assignment in project run ' + store.run_id, 'workspace': str(workspace),
                   'context': {'role': op['role'], 'write_scope': op['write_scope'], 'development_level': op['development_level'],
                               'delegation': ('Delegate independent substantive goals to available workers.'
                                              if op['role'] == 'manager' else 'Perform this bounded leaf assignment directly.')},
                   'acceptance': op['acceptance'], 'required_capabilities': op['required_capabilities'],
                   'target_gates': batch.get('target_gates', []),
                   'autonomous_ordinary_work': op['required_capabilities'] != ['filesystem_read'], 'executor': executor}
        request['context'].update(work_delivery(state))
        if 'planning_version' in op:
            # Never infer accepted prerequisites or a checked artifact from a prompt.
            node = op.get('plan_node')
            request['context']['assignment'] = {
                'run_id': store.run_id, 'job_id': lane['id'], 'attempt_id': op['attempt_id'],
                'original_objective': state['objective'], 'plan_node': node,
                'criteria_source': op['criteria_source'], 'inputs_verified': False,
                'method_source': ('work.planning' if 'planning' in request['context'].get('work', {})
                                  else 'NOT_RETAINED'),
                'return_instruction': (
                    'Work within the stated scope. Use the selected outcome and inputs, check the changed '
                    'boundary with its actual consumer, and return the artifact or observation, the check '
                    'and its result, remaining work and next action. For a simple task one step suffices. '
                    'If criteria came from the goal, identify a check that could fail. A returned result '
                    'still needs review.'),
            }
        validate_request(request)
        runner = CodexRunner(config)
        environment = runner._environment()
        environment.pop('CODEX_THREAD_ID', None)
        rpc = StdioRpc(Path(executable).resolve(), workspace, environment, executor.get('approved_version', ''),
                       max_frame_bytes=4 * 1024 * 1024)
        bridge = None
        if 'owner_hosts' in batch:
            from .owner_hosts_bridge import OwnerHostsBridge
            directory = store.root / (store.run_id + '.owner-hosts') / digest([lane['id'], op['attempt_id']])
            bridge = OwnerHostsBridge(directory, batch['owner_hosts'])
        provider = TeamProvider(rpc, op['requested'], lane['thread_id'], publish, stop_requested,
                                timeout=batch.get('timeout_seconds', 120), bridge=bridge)
        receipt = launch(request, provider, dispatch_claim=claim)
        work = receipt['work']
        status = work['status'] if work['status'] in ('completed', 'failed', 'interrupted') else 'unknown'
        outcome = {'status': status, 'reason': 'provider_turn_' + status}
        if status == 'completed' and work.get('text'):
            try:
                scan_secrets(encoded(work['text']))
            except ValueError:
                outcome['reason'] = 'provider_completed_private_output_withheld'
            else:
                outcome.update({k: work[k] for k in ('text', 'result_sha256', 'truncated')})
    except (ValueError, OSError, TimeoutError, subprocess.SubprocessError) as exc:
        code = getattr(exc, 'code', None)
        if not isinstance(code, str):
            code = str(exc) if isinstance(exc, GateError) else type(exc).__name__
        status = 'unknown' if provider and provider.mutating else 'unavailable'
        detail = (getattr(exc, 'receipt', {}) or {}).get('provider_failure', {})
        if code == 'provider_rpc_error' and isinstance(detail.get('rpc_error_code'), int):
            rpc_code = detail['rpc_error_code']
            method = detail.get('rpc_method')
            if method in ('thread/start', 'thread/resume') and (rpc_code in (-32600, -32601, -32602)
                    or detail.get('category') == 'filesystem_sandbox_start_denied'):
                status = 'unavailable'
            code += f' {method} {rpc_code}'
            if detail.get('category') == 'filesystem_sandbox_start_denied':
                code += ' filesystem_sandbox_start_denied'
            if detail.get('mentioned_fields'):
                code += ' (' + ', '.join(detail['mentioned_fields']) + ')'
        outcome = {'status': status, 'reason': code[:300]}
    finally:
        if rpc:
            rpc.close()
    publish('codex_outcome', outcome)
    try:
        saved = next(row for row in store._read()[0]["codex_sessions"][lane["id"]]["attempts"]
                     if row["attempt_id"] == op["attempt_id"])
        codex_evidence.finish(home, observation, status=saved["status"], checkpoint=digest(saved),
                              ended=saved["observed_at"], configured=saved.get("configured"), observed=saved.get("observed"),
                              result=saved.get("result_sha256"), error=saved.get("reason") if saved["status"] != "completed" else None,
                              effect=True if saved.get("turn_id") else codex_evidence.UNKNOWN,
                              elapsed_basis="run_reservation_to_outcome", codex_version=getattr(rpc, "version", None),
                              stage="turn" if saved.get("turn_id") else "startup" if saved.get("configured") else "preflight")
    except codex_evidence.STORE_ERRORS:
        outcome["codex_evidence"] = codex_evidence.warning(observation)
    return {'id': lane['id'], **outcome}


def submit(store, action, command, *, executor=None, home=None):
    fields(command, ('event_id', 'expected_revision', 'data'), ('chief_id',))
    kind = action.replace('-', '_')
    before, events = store._read()
    actor = command.get('chief_id', before['chief_id'])
    data = command['data']
    if kind == 'codex_stop':
        return store.apply({**command, 'chief_id': actor, 'kind': kind})
    require(isinstance(data, dict), 'event_object_required')
    original = next((event for event in events if event['event_id'] == command['event_id']), None)
    if original:
        # Replay the recorded destination even when the project has since moved.
        replay = dict(data)
        for key in ('execution_target', 'workspace', 'planning_version'):
            if key in original['data']:
                replay.setdefault(key, original['data'][key])
        result = store.apply({**command, 'data': replay, 'kind': kind, 'chief_id': actor})
        return {**result, 'dispatched': False}

    context = before.get('project_work', {})
    declared_project = identifier(data['project_id']) if 'project_id' in data else None
    require(not declared_project or context.get('project_id', declared_project) == declared_project, 'project_identity_conflict')
    project = context.get('project_id', declared_project)
    required = {'status': 'execution_target_required', 'dispatched': False, 'project_id': project,
                'question': 'Which device should run Codex for this project?'}
    explicit = data.get('execution_target')
    if explicit is not None:
        explicit = execution_target(explicit, complete=False)
    if not project:
        return {**required, 'status': 'resolve_project_identity', 'question': None} if explicit else required
    rows = lookup(store.root, project)['work']
    _generation, choices = target_choices(rows)
    jobs = data.get('jobs')
    require(isinstance(jobs, list) and all(isinstance(job, dict) for job in jobs), 'codex_batch_size')
    existing = before.get('codex_sessions', {})
    origins = [existing[job['id']].get('execution_target') for job in jobs if job.get('id') in existing]
    if explicit:
        matches = [r for r in rows if r.get('execution_target', {}).get('host_id') == explicit['host_id']]
        _rank, previous = target_choices(matches)
        alternatives = [{**route, **explicit} for route in previous] or [explicit]
    elif origins and all(origins):
        alternatives = origins
    else:
        alternatives = choices
    if not alternatives or len({route['host_id'] for route in alternatives}) != 1:
        return required
    names = {r['hostname'].casefold() for r in alternatives if 'hostname' in r}
    if len(names) > 1:
        return {**required, 'reason': 'conflicting_host_identity'}
    workspaces = {r['workspace'] for r in alternatives if 'workspace' in r}
    workspace = data.get('workspace')
    if (workspace and workspaces and workspace not in workspaces) or (not workspace and len(workspaces) > 1):
        return {'status': 'resolve_project_workspace', 'host_id': alternatives[0]['host_id'], 'dispatched': False}
    # A choice of provider transport for the same machine does not change the
    # project location. Prefer its saved, complete route over partial metadata.
    compatible = [r for r in alternatives if not workspace or r.get('workspace', workspace) == workspace]
    target = dict(max(compatible, key=len))
    if workspace:
        target['workspace'] = workspace
    execution_target(target, complete=False)
    for origin in origins:
        if origin and any(origin.get(k) != target.get(k) for k in ('host_id', 'workspace', 'launcher')):
            return {**required, 'reason': 'codex_original_execution_target_required', 'execution_target': origin}
    if not explicit and origins and any(origin is None for origin in origins):
        return {'status': 'codex_original_host_evidence_required', 'dispatched': False}

    revision = command['expected_revision']
    bind_id = 'target-' + digest([command['event_id'], project, target])[:40]
    prior_bind = next((ev for ev in events if ev['event_id'] == bind_id), None)
    if explicit and (choices != [target] or not context or prior_bind):
        bound = store.apply({'event_id': bind_id, 'expected_revision': revision, 'kind': 'project_bind',
                             'chief_id': actor, 'data': {'project_id': project, 'execution_target': target}})
        revision = max(revision, bound.get('event_revision', bound['revision']))
    missing = sorted({'launcher', 'transport', 'workspace'} - target.keys())
    if missing:
        return {'status': 'resolve_execution_target', 'execution_target': target, 'missing': missing,
                'expected_revision': revision, 'dispatched': False}
    data = {'planning_version': 1, **data, 'workspace': target['workspace'], 'execution_target': target}
    paths = AgentOSPaths.discover(home)
    if executor is None:
        executor = partial(execute_lane, evidence_home=paths.home)
    config = load_config(paths) if paths.config.exists() else {'codex': {'allowed_workspaces': [str(Path.cwd())]}}
    machine = socket.gethostname().casefold()
    configured = config.get('codex', {}).get('host_id')
    alias_matches = configured == target['host_id'] if configured else (target.get('hostname') or target['host_id']).casefold() == machine
    if not alias_matches or ('hostname' in target and target['hostname'].casefold() != machine):
        request_id = 'codex-' + digest([project, store.run_id, command['event_id'], target])[:40]
        return {'status': 'route_to_execution_host', 'execution_target': target, 'event_id': command['event_id'],
                'transport_request_id': request_id,
                'expected_revision': revision, 'dispatched': False}
    require(str(validate_workspace(config, target['workspace'])) == target['workspace'], 'canonical_workspace_required')
    result = store.apply({**command, 'data': data, 'expected_revision': revision, 'kind': kind, 'chief_id': actor})
    if not result['committed']:
        return {**result, 'dispatched': False}
    state = store._read()[0]
    lanes = [state['codex_sessions'][row['id']] for row in data['jobs']]
    binary = shutil.which(target['launcher'])
    # The browser team caps do not apply; larger batches use the same worker pool.
    with ThreadPoolExecutor(max_workers=min(32, len(lanes))) as pool:
        futures = [pool.submit(executor, store, actor, lane, data, config, binary) for lane in lanes]
        outcomes = [future.result() for future in futures]
    final = store._read()[0]
    attempts = [latest(final['codex_sessions'][lane['id']]) for lane in lanes]
    statuses = {attempt['status'] for attempt in attempts}
    return {**result, 'status': statuses.pop() if len(statuses) == 1 else 'partial',
            'dispatched': any(attempt['turn_id'] for attempt in attempts), 'workers': outcomes,
            'revision': final['revision']}
