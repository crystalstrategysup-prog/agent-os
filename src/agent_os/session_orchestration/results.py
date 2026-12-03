"""Parent result intake and Chief decisions, projected from the existing run journal."""

from ..safeio import digest, identifier
from . import chief, chief_profile
from .validation import (
    UNKNOWN,
    conversation,
    enum,
    evidence_text,
    fields,
    hex_digest,
    require,
    string,
    strings,
)


def check_report(state, task, report):
    fields(report, ('parent_url', 'source_version', 'result_version', 'artifacts',
                    'criteria_done', 'criteria_open', 'next_eligible', 'operations'))
    require(conversation(report['parent_url']) == state['parents'][task['parent_id']]['url'],
            'result_parent_url_mismatch')
    source = evidence_text(report['source_version'])
    assigned = task['base'] or (task.get('canary') or {}).get('sha256')
    require(not assigned or assigned == source, 'result_source_mismatch')
    evidence_text(report['result_version'])
    artifacts = report['artifacts']
    require(isinstance(artifacts, list) and 1 <= len(artifacts) <= 64, 'result_artifacts_required')
    refs = set()
    for artifact in artifacts:
        fields(artifact, ('ref', 'sha256'))
        ref = evidence_text(artifact['ref'])
        require(ref not in refs, 'duplicate_artifact')
        refs.add(ref)
        hex_digest(artifact['sha256'])
    done = set(strings(report['criteria_done'], string))
    opened = set(strings(report['criteria_open'], string))
    require(not done.intersection(opened) and done.union(opened) == set(task['criteria']),
            'result_criteria_mismatch')
    require(type(report['next_eligible']) is bool, 'result_eligibility_required')
    operations = report['operations']
    require(isinstance(operations, list) and len(operations) <= 64, 'result_operations')
    ids = set()
    for operation in operations:
        fields(operation, ('operation_id', 'status', 'owner', 'url'))
        key = identifier(operation['operation_id'])
        require(key not in ids, 'duplicate_operation')
        ids.add(key)
        enum(operation['status'], ('running', 'unknown'))
        identifier(operation['owner'])
        conversation(operation['url'])


def pending_availability(task):
    report = task['receipts'].get('result', {}).get('report', {})
    return report.get('next_eligible') is False and 'parent_ready' not in task


def open_operations(task):
    report = task['receipts'].get('result', {}).get('report', {})
    latest = task.get('result_operation_readbacks', {})
    for operation in report.get('operations', []):
        readback = latest.get(operation['operation_id'], {})
        status = readback.get('status', operation['status'])
        if status in ('running', 'unknown'):
            yield {**operation, 'status': status}


def followup(state, kind, data, event):
    from .model import lookup
    fields(data, ('task_id', 'result_sha256', 'evidence') if kind == 'parent_ready' else
           ('task_id', 'operation_id', 'url', 'status', 'evidence'))
    task = lookup(state['tasks'], data['task_id'])
    evidence_text(data['evidence'])
    entry = {**data, 'event_id': event['event_id'], 'at': event['at']}
    if kind == 'parent_ready':
        require(pending_availability(task) and digest(task['receipts']['result']) == data['result_sha256'],
                'parent_availability_mismatch')
        task['parent_ready'] = entry
    else:
        operation = next((op for op in open_operations(task) if op['operation_id'] == data['operation_id']), None)
        require(operation and operation['url'] == data['url'], 'result_operation_mismatch')
        enum(data['status'], ('running', 'unknown', 'completed', 'absent'))
        task.setdefault('result_operation_readbacks', {})[operation['operation_id']] = entry


def handle(state, data, event):
    from .model import lookup, ready
    fields(data, ('task_id', 'result_sha256', 'checks', 'reviewer', 'next_owner', 'next_action',
                  'blocked_items'), ('next_task',))
    task = lookup(state['tasks'], data['task_id'])
    receipt = task['receipts'].get('result')
    require(receipt and digest(receipt) == hex_digest(data['result_sha256']), 'handled_result_mismatch')
    require('result_handling' not in task, 'result_already_handled')
    require(strings(data['checks'], evidence_text), 'result_checks_required')
    reviewer = identifier(data['reviewer'])
    if chief_profile.enabled(state):
        require(reviewer == 'evidence_acceptance', 'independent_reviewer_required')
    elif chief.enabled(state):
        require(reviewer == 'acceptance', 'independent_reviewer_required')
    else:
        parent = lookup(state['parents'], reviewer)
        require(parent['role'] == 'supervisor' and task['parent_id'] != reviewer, 'independent_reviewer_required')
    identifier(data['next_owner'])
    evidence_text(data['next_action'], 2048)
    if 'next_task' in data:
        successor = lookup(state['tasks'], data['next_task'])
        require(successor['phase'] == 'planned' and successor['parent_id'] == task['parent_id'],
                'independent_successor_required')
        ready(state, successor, event['at'])
    plan = state.get('roadmap', {})
    blocks = {}
    for key in strings(data['blocked_items']):
        if key in plan.get('blockers', {}):
            blocks[key] = plan['blockers'][key].copy()
        else:
            item = plan.get('items', {}).get(key)
            require(item and task.get('roadmap_item') in item['dependencies'] and task['phase'] != 'accepted',
                    'result_branch_not_blocked')
            blocks[key] = {'owner': reviewer, 'next_action': 'Accept dependency ' + task['task_id'],
                           'dependency_task': task['task_id']}
    task['result_handling'] = {**data, 'blocks': blocks, 'chief_id': event['chief_id'],
                               'event_id': event['event_id'], 'revision': event['revision'], 'at': event['at']}
    task['result_handling']['verified_binding'] = {
        'identity': task['identity'], 'parent_url': state['parents'][task['parent_id']]['url'],
        'assigned_base': task['base'], 'write_scope': task['write_scope'], 'writers_released': receipt['writers_released'],
        'report_sha256': digest(receipt['report']) if 'report' in receipt else None}
    if chief_profile.enabled(state):
        task['result_handling']['generation'] = state['chief']['generation']


def rows(state, events):
    cursor = {'revision': 0, 'event_id': None}
    unread, handled = [], []
    for event in events:
        if event['kind'] == 'feedback':
            issue = state['feedback'][event['event_id']]
            row = {'kind': 'feedback', 'feedback_id': issue['feedback_id'], 'revision': issue['revision'],
                   'artifact': issue['artifact'], 'report': issue['report']}
            if issue.get('first_handled'):
                handled.append({**row, 'decision': issue['first_handled']})
                if not unread:
                    cursor = {'revision': event['revision'], 'event_id': event['event_id']}
            else:
                unread.append(row)
            continue
        if event['kind'] != 'result':
            continue
        task = state['tasks'][event['data']['identity']['task_id']]
        receipt = task['receipts']['result']
        report = receipt.get('report')
        decision = task.get('result_handling')
        if not decision and report is None and 'result_cursor_version' not in state and task['phase'] in ('accepted', 'returned'):
            decision = {'kind': 'legacy_disposition', 'receipt': task['receipts'][
                'accept' if task['phase'] == 'accepted' else 'return']}
        entry = {'task_id': task['task_id'], 'parent_id': task['parent_id'], 'episode': task['episode'],
                 'parent_url': state['parents'][task['parent_id']]['url'], 'result_event_id': event['event_id'],
                 'result_revision': event['revision'], 'result_sha256': digest(receipt)}
        if decision:
            handled.append({**entry, 'decision': decision})
            if not unread:
                cursor = {'revision': event['revision'], 'event_id': event['event_id']}
        else:
            unread.append({**entry, 'summary': receipt['summary'], 'evidence': receipt['evidence'],
                           'write_scope': task['write_scope'], 'writers_released': receipt['writers_released'],
                           'criteria': task['criteria'], 'report': report or {
                               'source_version': task['base'] or UNKNOWN, 'result_version': UNKNOWN,
                               'artifacts': UNKNOWN, 'criteria_done': UNKNOWN, 'criteria_open': UNKNOWN,
                               'next_eligible': UNKNOWN, 'operations': UNKNOWN}})
    result = {'revision': state['revision'], 'run_id': state['run_id'], 'cursor': cursor,
              'unread': unread, 'handled': handled}
    if 'feedback' in state:
        result['open_feedback'] = [issue for issue in state['feedback'].values() if issue['status'] != 'resolved']
    return result


def pending_actions(state):
    for task in state['tasks'].values():
        if pending_availability(task):
            yield {'action': 'confirm_parent_availability', 'parent_id': task['parent_id'], 'task_id': task['task_id']}
        for operation in open_operations(task):
            yield {'action': 'reconcile_result_operation' if operation['status'] == 'unknown' else 'observe_result_operation',
                   'parent_id': task['parent_id'], 'task_id': task['task_id'], **operation}
