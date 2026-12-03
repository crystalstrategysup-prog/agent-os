"""Bound dynamic calls from a local Codex thread to an active Owner Hosts client."""

import json
import os
import re
import stat
import time
from pathlib import Path

from ..handoff_store import durable, publisher_lock, scan_secrets
from ..safeio import digest, identifier, read_json
from .validation import fields, hex_digest, number, require, string

PREFIX = 'mcp__codex_apps__owner_hosts_mcp_'
COMMANDS = {'hostname', 'uname -s', 'uname -m', 'pwd', 'df -Pk .', 'codex --version'}
METHODS = {'hosts_list', 'operation_get', 'host_execute'}


def validate_policy(policy):
    fields(policy, optional=('allow_hosts_list', 'operations', 'read_operations', 'task'))
    allow_list = policy.get('allow_hosts_list', False)
    require(type(allow_list) is bool, 'invalid_hosts_list_policy')
    operations = policy.get('operations', [])
    reads = policy.get('read_operations', [])
    for seq in (operations, reads):
        require(isinstance(seq, list) and len(seq) <= 32, 'owner_hosts_operation_bound')
    ids = set()
    for op in operations:
        fields(op, ('host_id', 'operation_id', 'command', 'purpose'), ('timeout_seconds', 'cwd'))
        identifier(op['host_id'])
        key = identifier(op['operation_id'])
        require(key not in ids and isinstance(op['command'], str) and op['command'] in COMMANDS, 'owner_hosts_diagnostic_not_allowed')
        ids.add(key)
        string(op['purpose'], 500)
        number(op.get('timeout_seconds', 15), 1, 60)
        if 'cwd' in op:
            path = Path(string(op['cwd'], 500))
            require(path.is_absolute() and '..' not in path.parts, 'owner_hosts_invalid_cwd')
    require(len({identifier(x) for x in reads}) == len(reads), 'owner_hosts_duplicate_operation')
    task = policy.get('task')
    if 'task' in policy:
        fields(task, ('task_id', 'host_id', 'project_root', 'objective'))
        identifier(task['task_id'])
        identifier(task['host_id'])
        path = Path(string(task['project_root'], 500))
        require(path.is_absolute() and '..' not in path.parts, 'owner_hosts_invalid_cwd')
        string(task['objective'], 2000)
    require(allow_list or operations or reads or task, 'owner_hosts_empty_scope')
    return {'allow_hosts_list': allow_list or bool(operations) or bool(task),
            'operations': [dict(op) for op in operations], 'read_operations': sorted(set(reads) | ids),
            **({'task': dict(task)} if task else {})}


def _private(directory, *, create=False):
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o700, 'owner_hosts_private_directory_required')


def _save(path, value):
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True).encode()
    require(len(raw) <= 262144, 'owner_hosts_payload_bound')
    durable(path, raw, immutable=True)


def _check_client_arguments(task, operation_id, arguments):
    fields(arguments, ('operation_id', 'host_id', 'cwd', 'command', 'purpose'), ('timeout_seconds',))
    require(arguments['host_id'] == task['host_id'] and arguments['operation_id'] == operation_id,
            'owner_hosts_argument_mismatch')
    cwd = Path(string(arguments['cwd'], 500))
    require(cwd.is_absolute() and '..' not in cwd.parts and cwd.is_relative_to(task['project_root']),
            'owner_hosts_invalid_cwd')
    string(arguments['command'], 16000)
    string(arguments['purpose'], 500)
    number(arguments.get('timeout_seconds', 30), 1, 3600)
    scan_secrets(json.dumps(arguments, ensure_ascii=False).encode())


def _bound_arguments(policy, method, args, directory):
    if method == 'hosts_list':
        fields(args)
        require(policy['allow_hosts_list'], 'owner_hosts_method_not_authorized')
        return {}
    require(method in ('operation_get', 'host_execute'), 'owner_hosts_method_not_authorized')
    fields(args, ('operation_id',), ('goal', 'proposal', 'patch') if method == 'host_execute' and 'task' in policy else ())
    key = identifier(args['operation_id'])
    if method == 'operation_get':
        if key not in policy['read_operations']:
            marker = directory.parent / ('operation-' + digest(key) + '.json')
            require('task' in policy and marker.exists()
                    and read_json(marker).get('task') == policy['task'], 'owner_hosts_operation_not_authorized')
        return {'operation_id': key}
    op = next((op for op in policy['operations'] if op['operation_id'] == key), None)
    if op is not None:
        require(len(args) == 1, 'owner_hosts_bound_operation_changed')
        return op
    require('task' in policy, 'owner_hosts_operation_not_authorized')
    request = {'operation_id': key, 'host_id': policy['task']['host_id'], 'goal': string(args.get('goal'), 2000)}
    if 'proposal' in args:
        _check_client_arguments(policy['task'], key, args['proposal'])
        request['proposal'] = args['proposal']
    if 'patch' in args:
        request['patch'] = string(args['patch'], 48000)
        scan_secrets(request['patch'].encode())
    return request


def _schema(method, keys):
    props = {} if method == 'hosts_list' else {'operation_id': {'type': 'string', 'enum': keys}}
    return {'type': 'function', 'name': method,
            'description': {'hosts_list': 'Read the owner host registry and its operating rules.',
                            'operation_get': 'Read the recorded outcome of a scoped original operation.',
                            'host_execute': 'Request one diagnostic already bound by the operator.'}[method],
            'inputSchema': {'type': 'object', 'properties': props, 'required': list(props), 'additionalProperties': False}}


class OwnerHostsBridge:
    def __init__(self, directory, policy):
        self.directory = Path(directory)
        hex_digest(self.directory.name)
        _private(self.directory.parent, create=True)
        _private(self.directory, create=True)
        self.policy = validate_policy(policy)
        _save(self.directory / 'scope.json', self.policy)

    @property
    def tools(self):
        allowed = {'hosts_list': self.policy['allow_hosts_list'], 'operation_get': self.policy['read_operations'],
                   'host_execute': [x['operation_id'] for x in self.policy['operations']]}
        tools = [_schema(name, ids) for name, ids in allowed.items() if ids]
        if 'task' in self.policy:
            tools = [tool for tool in tools if tool['name'] == 'hosts_list']
            for method in ('operation_get', 'host_execute'):
                tool = _schema(method, [])
                props = tool['inputSchema']['properties']
                props['operation_id'] = {'type': 'string'}
                if method == 'host_execute':
                    tool['description'] = 'Ask the active authorized client to perform work in the bound project. Supply the goal and original operation ID.'
                    props['goal'] = {'type': 'string'}
                    props['proposal'] = {'type': 'object', 'description': 'Optional exact proposed connector arguments for client review.'}
                    props['patch'] = {'type': 'string', 'description': 'Optional proposed change to review as data.'}
                    # An operation already bound to a fixed diagnostic needs no new goal.
                    if not self.policy['operations']:
                        tool['inputSchema']['required'].append('goal')
                tools.append(tool)
        return tools

    def handle(self, message, *, thread_id, turn_id, deadline):
        fields(message, ('method', 'id', 'params'), ('jsonrpc',))
        require(message['method'] == 'item/tool/call', 'owner_hosts_wrong_request')
        p = fields(message['params'], ('threadId', 'turnId', 'callId', 'tool', 'arguments'), ('namespace',))
        require(identifier(thread_id) == p['threadId'] and identifier(turn_id) == p['turnId']
                and p.get('namespace') is None, 'owner_hosts_identity_mismatch')
        rpc_id = message['id']
        require(type(rpc_id) is int or isinstance(rpc_id, str) and 0 < len(rpc_id) <= 128, 'owner_hosts_rpc_id')
        call_id = identifier(p['callId'])
        args = _bound_arguments(self.policy, p['tool'], p['arguments'], self.directory)
        key = digest([thread_id, turn_id, call_id])
        ticket = {'lane': self.directory.name, 'call': key, 'rpc_id': rpc_id, 'thread_id': thread_id,
                  'turn_id': turn_id, 'call_id': call_id, 'connector': PREFIX + p['tool'], 'arguments': args}
        if 'goal' in args:
            ticket['task'] = self.policy['task']
        path = self.directory / (key + '.request.json')
        if not path.exists():
            _save(path, {'ticket': ticket, 'expires_at': int((time.time() + max(0, deadline-time.monotonic()))*1000)})
        require(read_json(path)['ticket'] == ticket, 'owner_hosts_call_identity_reused')
        response = self.directory / (key + '.response.json')
        while time.monotonic() < deadline:
            if response.exists():
                effect = read_json(response)
                return {'id': rpc_id, 'result': {'success': not effect['isError'],
                        'contentItems': [{'type': 'inputText', 'text': json.dumps(effect['body'], ensure_ascii=False)}]}}
            time.sleep(min(.1, max(0, deadline-time.monotonic())))
        return {'id': rpc_id, 'result': {'success': False, 'contentItems': [{'type': 'inputText',
                'text': 'Client response UNKNOWN. Preserve the original call and operation ID.'}]}}


def _ticket(directory, ticket):
    key = hex_digest(ticket['call'])
    require(ticket['lane'] == directory.name, 'owner_hosts_ticket_mismatch')
    row = read_json(directory / (key + '.request.json'))
    require(row['ticket'] == ticket, 'owner_hosts_ticket_mismatch')
    name = ticket['connector'].removeprefix(PREFIX)
    require(name in METHODS and ticket['connector'] == PREFIX + name, 'owner_hosts_method_not_authorized')
    policy = validate_policy(read_json(directory / 'scope.json'))
    args = {} if name == 'hosts_list' else {'operation_id': ticket['arguments']['operation_id']}
    if 'task' in ticket:
        require(ticket['task'] == policy.get('task') and name == 'host_execute', 'owner_hosts_ticket_mismatch')
        args['goal'] = ticket['arguments'].get('goal')
        args.update({k: ticket['arguments'][k] for k in ('proposal', 'patch') if k in ticket['arguments']})
    require(_bound_arguments(policy, name, args, directory) == ticket['arguments'], 'owner_hosts_argument_mismatch')
    return row


def claim_next(run_mailbox_root, *, scope=None):
    root = Path(run_mailbox_root)
    if not root.exists():
        return {'status': 'empty'}
    _private(root)
    directories = [root / hex_digest(scope)] if scope is not None else sorted(root.iterdir())
    with publisher_lock(root / 'client.lock'):
        for directory in directories:
            if not re.fullmatch('[a-f0-9]{64}', directory.name) or not directory.exists():
                continue
            _private(directory)
            for path in sorted(directory.glob('*.request.json')):
                item = read_json(path)
                ticket = item['ticket']
                _ticket(directory, ticket)
                claimed = directory / (ticket['call'] + '.claimed.json')
                if claimed.exists() or item['expires_at'] <= int(time.time()*1000):
                    continue
                if ticket['connector'] == PREFIX + 'host_execute':
                    registry = directory / 'registry-read.json'
                    if not registry.exists() or ticket['arguments']['host_id'] not in read_json(registry)['enabled_hosts']:
                        continue
                    # Issuance survives client failure. Later clients read the original operation ID.
                    marker = root / ('operation-' + digest(ticket['arguments']['operation_id']) + '.json')
                    if marker.exists():
                        continue
                    _save(marker, ticket)
                _save(claimed, ticket)
                return {'status': 'review_required' if 'task' in ticket else 'claimed', 'ticket': ticket}
    return {'status': 'empty'}


def bind_client_command(run_mailbox_root, ticket, arguments):
    """Bind the active client's own scoped decision before its existing connector call."""
    root = Path(run_mailbox_root)
    _private(root)
    directory = root / hex_digest(ticket['lane'])
    _private(directory)
    row = _ticket(directory, ticket)
    require('task' in ticket and read_json(directory / (ticket['call'] + '.claimed.json')) == ticket,
            'owner_hosts_review_required')
    require(row['expires_at'] > int(time.time()*1000), 'owner_hosts_call_expired')
    _check_client_arguments(ticket['task'], ticket['arguments']['operation_id'], arguments)
    # One issuance. After a client interruption use the original operation_get.
    bound = directory / (ticket['call'] + '.bound.json')
    with publisher_lock(root / 'client.lock'):
        require(not bound.exists(), 'owner_hosts_command_already_issued')
        _save(bound, arguments)
    return {'status': 'bound', 'connector': ticket['connector'], 'arguments': arguments}


def deliver(run_mailbox_root, ticket, result):
    root = Path(run_mailbox_root)
    _private(root)
    directory = root / hex_digest(ticket['lane'])
    _private(directory)
    _ticket(directory, ticket)
    require(read_json(directory / (ticket['call'] + '.claimed.json')) == ticket, 'owner_hosts_unclaimed')
    require(isinstance(result, dict) and isinstance(result.get('content'), list)
            and type(result.get('isError', False)) is bool, 'owner_hosts_connector_receipt_required')
    body = result.get('structuredContent')
    if body is None:
        blocks = result['content']
        if len(blocks) == 1 and isinstance(blocks[0], dict) and blocks[0].get('type') == 'text':
            data = string(blocks[0].get('text'), 262144)
            try:
                body = json.loads(data)
            except ValueError:
                body = data
    outcome = {'isError': result.get('isError', False), 'body': body}
    method = ticket['connector'].removeprefix(PREFIX)
    if not outcome['isError']:
        require(isinstance(body, dict), 'owner_hosts_structured_receipt_required')
        if 'task' in ticket:
            require((directory / (ticket['call'] + '.bound.json')).is_file(), 'owner_hosts_review_required')
        if method in ('operation_get', 'host_execute'):
            require(body.get('operation_id') == ticket['arguments']['operation_id'], 'owner_hosts_receipt_identity')
        if method == 'host_execute':
            require(body.get('host_id') == ticket['arguments']['host_id'], 'owner_hosts_receipt_identity')
        if method == 'hosts_list':
            require(isinstance(body.get('hosts'), list), 'owner_hosts_registry_receipt_required')
    try:
        scan_secrets(json.dumps(body, ensure_ascii=False).encode())
    except ValueError:
        outcome = {'isError': True, 'body': {'status': 'WITHHELD', 'reason': 'private_connector_output'}}
    _save(directory / (ticket['call'] + '.response.json'), outcome)
    if method == 'hosts_list' and not outcome['isError']:
        enabled = sorted(row['id'] for row in body['hosts'] if isinstance(row, dict) and row.get('enabled') is True
                         and isinstance(row.get('id'), str) and body.get('activation') == 'ENABLED')
        durable(directory / 'registry-read.json', json.dumps({'enabled_hosts': enabled}).encode())
    return {'status': 'recorded', 'call': ticket['call']}
