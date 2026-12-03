"""Concurrent real Codex CLI work using the project run's one-shot journal."""

import re
import shutil
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..codex_launch import PROVIDER, StdioRpc
from ..codex_team_provider import TeamProvider
from ..config import AgentOSPaths, load_config
from ..handoff_store import encoded, scan_secrets
from ..safeio import GateError, digest
from ..session_hub import CodexRunner, validate_workspace
from ..session_launch import LaunchError, launch, validate_request
from .codex_lanes import latest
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


def execute_lane(store, actor, lane, batch, config, executable):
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
    return {'id': lane['id'], **outcome}


def submit(store, action, command, *, executor=execute_lane):
    fields(command, ('event_id', 'expected_revision', 'data'), ('chief_id',))
    kind = action.replace('-', '_')
    before = store._read()[0]
    actor = command.get('chief_id', before['chief_id'])
    data = command['data']
    if kind == 'codex_stop':
        return store.apply({**command, 'chief_id': actor, 'kind': kind})
    paths = AgentOSPaths.discover()
    config = load_config(paths) if paths.config.exists() else {'codex': {'allowed_workspaces': [str(Path.cwd())]}}
    if isinstance(data, dict) and 'workspace' in data:
        require(str(validate_workspace(config, data['workspace'])) == data['workspace'], 'canonical_workspace_required')
    result = store.apply({**command, 'kind': kind, 'chief_id': actor})
    if not result['committed']:
        return {**result, 'dispatched': False}
    state = store._read()[0]
    lanes = [state['codex_sessions'][row['id']] for row in data['jobs']]
    binary = shutil.which(CodexRunner(config).executable)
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
