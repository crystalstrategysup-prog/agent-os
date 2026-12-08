"""Codex terminal worker on its own stdio connection with inherited permissions."""

import re
import sys
import time

from .codex_launch import CodexLaunchProvider, MAX_MODEL_PAGES, MODEL_PAGE_SIZE, _safe_turn_failure, _policy
from .safeio import digest
from .session_launch import LaunchError


def select_model(rpc, policy):
    """Resolve only the named family and advertised accelerated tier on this connection."""
    cursor, seen, matches = None, set(), []
    family = policy['family']
    if family == 'astra':
        raise LaunchError('astra_host_launch_forbidden')
    for _ in range(MAX_MODEL_PAGES):
        response = rpc.call('model/list', {'cursor': cursor, 'limit': MODEL_PAGE_SIZE, 'includeHidden': False})
        rows = response.get('data')
        if not isinstance(rows, list) or len(rows) > MODEL_PAGE_SIZE:
            raise LaunchError('model_catalog_invalid')
        for row in rows:
            if not isinstance(row, dict) or row.get('hidden') is True:
                continue
            match = re.fullmatch(r'gpt-(\d{1,3}(?:\.\d{1,3})*)-' + family, str(row.get('model', '')))
            if match:
                matches.append((tuple(map(int, match[1].split('.'))), row))
        cursor = response.get('nextCursor')
        if cursor is None:
            break
        if not isinstance(cursor, str) or not 0 < len(cursor) <= 4096 or cursor in seen:
            raise LaunchError('model_catalog_cursor_invalid')
        seen.add(cursor)
    else:
        raise LaunchError('model_catalog_page_limit')
    if not matches:
        raise LaunchError('requested_model_family_unavailable', status='UNAVAILABLE')
    row = max(matches, key=lambda item: item[0])[1]
    effort = policy.get('effort', row.get('defaultReasoningEffort'))
    if not isinstance(effort, str) or effort not in [r.get('reasoningEffort') for r in row.get('supportedReasoningEfforts', [])]:
        raise LaunchError('requested_effort_unavailable', status='UNAVAILABLE')
    tier = 'default'
    if policy['speed'] != 'standard':
        tiers = [t['id'] for t in row.get('serviceTiers', []) if isinstance(t, dict) and
                 isinstance(t.get('id'), str) and re.fullmatch('[A-Za-z0-9_-]{1,64}', t['id'])
                 and policy['speed'] in {t['id'].casefold(), str(t.get('name', '')).casefold().replace(' ', '')}]
        if len(tiers) != 1:
            raise LaunchError('requested_speed_unavailable', status='UNAVAILABLE')
        tier = tiers[0]
    return {'model': row['model'], 'effort': effort, 'speed': tier}


class TeamProvider(CodexLaunchProvider):
    def __init__(self, rpc, settings, resume_id, publish, stop_requested, *, timeout, bridge=None):
        super().__init__(rpc, work_timeout=timeout)
        self.settings = settings
        self.resume_id = resume_id
        self.publish = publish
        self.stop_requested = stop_requested
        self.mutating = False
        self.selected = None
        self.explicit_read_only = False
        self.bridge = bridge

    def describe(self, request, attempt):
        self.explicit_read_only = (request['executor'].get('approved_sandbox') == 'read-only'
                                   and request['required_capabilities'] == ['filesystem_read'])
        if self.explicit_read_only:
            # Optional config keys can be absent. The native API accepts an explicit
            # narrowing of the sandbox while retaining the effective approval policy.
            response = self.rpc.call('config/read', {'includeLayers': False, 'cwd': request['workspace']})
            config = response.get('config')
            if not isinstance(config, dict):
                raise LaunchError('effective_config_missing', status='UNKNOWN')
            observed = self._observation(request, attempt, source='provider_read_only_admission',
                                         policy=config.get('approval_policy'), mode=config.get('sandbox_mode'),
                                         workspace=request['workspace'], network=None)
        else:
            observed, _config = self._describe_policy(request, attempt)
        self.selected = select_model(self.rpc, self.settings)
        return observed

    def create(self, request, attempt):
        selected = self.selected
        self.mutating = True
        options = {'model': selected['model'], 'config': {'model_reasoning_effort': selected['effort']},
                   'serviceTier': selected['speed']}
        if self.explicit_read_only:
            options['sandbox'] = 'read-only'
        if self.resume_id:
            response = self.rpc._request('thread/resume', {'threadId': self.resume_id, 'excludeTurns': True, **options})
        else:
            if self.bridge:
                options['dynamicTools'] = self.bridge.tools
            response = self.rpc._request('thread/start', {'cwd': request['workspace'], **options})
        thread = (response.get('thread') or {}).get('id')
        if not isinstance(thread, str) or not re.fullmatch('[a-f0-9-]{36}', thread) or self.resume_id and thread != self.resume_id:
            raise LaunchError('provider_thread_identity_mismatch', status='UNKNOWN')
        configured = {'model': response.get('model') or 'UNKNOWN', 'effort': response.get('reasoningEffort') or 'UNKNOWN',
                      'speed': response.get('serviceTier') or 'UNKNOWN'}
        # A thread configuration is not per-turn inference telemetry.
        self.publish('codex_thread', {'thread_id': thread, 'configured': configured, 'execution_platform': sys.platform,
                                      'observed': dict.fromkeys(('model', 'effort', 'speed'), 'UNKNOWN')})
        if configured['model'] != selected['model'] or configured['effort'] not in (selected['effort'], 'UNKNOWN'):
            raise LaunchError('provider_profile_mismatch')
        if configured['speed'] not in (selected['speed'], 'UNKNOWN'):
            raise LaunchError('provider_speed_mismatch')
        sandbox = response.get('sandbox') or {}
        actual = self._observation(request, attempt, source='provider_startup', policy=response.get('approvalPolicy'),
                                 mode=sandbox.get('type'), network=sandbox.get('networkAccess'),
                                 workspace=response.get('cwd'), session_id=thread)
        if self.explicit_read_only:
            expected = request['executor'].get('approved_approval_policy', 'inherit')
            if actual['sandbox'] != 'read-only' or (expected != 'inherit' and actual['approval_policy'] != _policy(expected)):
                raise LaunchError('read_only_startup_policy_mismatch')
        return actual

    def _start(self, thread, prompt):
        selected = self.selected
        response = self.rpc._request('turn/start', {'threadId': thread, 'input': [{'type': 'text', 'text': prompt}],
                                    'model': selected['model'], 'effort': selected['effort'],
                                    'serviceTierForTurn': selected['speed']})
        turn = (response.get('turn') or {}).get('id')
        if not isinstance(turn, str) or not re.fullmatch('[a-zA-Z0-9_.-]{1,80}', turn):
            raise LaunchError('provider_turn_identity_missing', status='UNKNOWN')
        return turn

    def _turn(self, session_id, prompt, timeout, *, compact_work=False):
        turn = self._start(session_id, prompt)
        return turn, self.rpc.events_until_complete(session_id, turn, timeout, compact_work=compact_work)

    def dispatch(self, request, startup, envelope):
        thread = startup['session_id']
        turn = self._start(thread, envelope)
        self.publish('codex_turn', {'thread_id': thread, 'turn_id': turn})
        deadline = time.monotonic() + self.work_timeout
        count, last_stop_check, interrupted = 0, 0, False
        replies = []
        while count < 8192 and time.monotonic() < deadline:
            if not interrupted and time.monotonic() - last_stop_check >= 2:
                last_stop_check = time.monotonic()
                if self.stop_requested():
                    interrupted = True
                    self.rpc._request('turn/interrupt', {'threadId': thread, 'turnId': turn}, deadline=deadline)
            try:
                if self.rpc.pending:
                    message = self.rpc.pending.pop(0)
                else:
                    receive_deadline = min(deadline, time.monotonic() + 2)
                    message = (self.rpc._receive(receive_deadline, allow_client_tool=True) if self.bridge
                               else self.rpc._receive(receive_deadline))
            except TimeoutError:
                continue
            count += 1
            if self.bridge and message.get('method') == 'item/tool/call' and 'id' in message:
                reply = self.bridge.handle(message, thread_id=thread, turn_id=turn, deadline=deadline)
                self.rpc._send(reply, deadline)
                continue
            params = message.get('params') or {}
            if params.get('threadId') != thread or (params.get('turnId') or (params.get('turn') or {}).get('id')) != turn:
                continue
            if message.get('method') == 'item/completed':
                item = params.get('item') or {}
                if item.get('type') == 'agentMessage' and isinstance(item.get('text'), str):
                    replies.append(item['text'])
                    if sum(map(len, replies)) > 262144:
                        raise LaunchError('bounded_turn_evidence_exceeded', status='UNKNOWN')
            elif message.get('method') == 'turn/completed':
                terminal = params.get('turn') or {}
                if terminal.get('id') != turn:
                    raise LaunchError('provider_turn_identity_mismatch', status='UNKNOWN')
                result = {'session_id': thread, 'turn_id': turn, 'status': terminal.get('status', 'unknown'),
                          'failure': _safe_turn_failure(terminal)}
                if replies:
                    body = '\n'.join(replies)
                    result.update(text=body[:12000], result_sha256=digest(body), truncated=len(body) > 12000)
                return result
        raise LaunchError('bounded_turn_wait_elapsed', status='UNKNOWN')
