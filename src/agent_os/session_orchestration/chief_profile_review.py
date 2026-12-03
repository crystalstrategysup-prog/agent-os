"""Bind a v4 Chief's actual acceptance episode to one hired RESULT digest."""

from ..safeio import digest
from . import chief_profile as chief
from .validation import enum, evidence_text, fields, number, require, strings


def review_action(state, task):
    reviews = [r for r in task['reviews'] if r.get('lineage') == 'chief']
    if reviews and reviews[-1]['verdict'] == 'pass' and not task['open_reviews']:
        return {'action': 'verify_before_accepting', 'task_id': task['task_id']}
    item = chief.generation(state)
    helper = item['helpers'].get('evidence_acceptance')
    binding = {'task_id': task['task_id'], 'generation': item['generation'],
               'role': 'evidence_acceptance', 'owner_id': item['chief_id']}
    if not helper or not helper['launch_receipt'] or not helper['launch_receipt']['controls_qualified']:
        return {'action': 'await_chief_acceptance_helper', **binding}
    for episode in reversed(helper['episodes']):
        if episode.get('review_task') != task['task_id'] or episode.get('reviewed'):
            continue
        operation = next(op for op in helper['operations'] if op['id'] == episode['work_operation_id'])
        if operation['outcome'] == 'absent':
            continue
        action = ('reconcile_chief_native_operation' if operation['outcome'] == 'unknown' else
                  'record_chief_review' if episode['result'] else 'observe_chief_helper')
        return {'action': action, **binding, 'episode': episode['episode'],
                'operation_id': operation['id'],
                'result_id': episode['result']['event_id'] if episode['result'] else None}
    if task['open_reviews']:
        return {'action': 'resolve_review_findings', **binding, 'open_reviews': task['open_reviews'][:]}
    for episode in helper['episodes']:
        if not episode.get('review_task') or episode.get('reviewed'):
            continue
        operation = next(op for op in helper['operations'] if op['id'] == episode['work_operation_id'])
        prior = state['tasks'].get(episode['review_task'], {})
        if operation['outcome'] == 'unknown' or (operation['outcome'] != 'absent' and prior.get('phase') == 'result'):
            return {'action': 'queue_chief_review', **binding, 'after_operation_id': operation['id']}
    return {'action': 'assign_chief_review', **binding, 'provider_id': helper['provider_id']}


def review(state, data, event):
    from .model import lookup
    fields(data, ('task_id', 'generation', 'episode', 'result_id', 'verdict', 'verification', 'evidence'),
           ('resolves',))
    item = chief.generation(state, data['generation'])
    chief.current(state, item)
    target = lookup(state['tasks'], data['task_id'])
    helper = item['helpers'].get('evidence_acceptance')
    require(target['phase'] == 'result' and helper and helper['provider_id'] and helper['launch_receipt']
            and helper['launch_receipt']['controls_qualified'], 'chief_acceptance_helper_required')
    episode = helper['episodes'][number(data['episode'], 1, len(helper['episodes'])) - 1]
    operation = next(op for op in helper['operations'] if op['id'] == episode['work_operation_id'])
    result = episode['result']
    require(episode.get('review_task') == target['task_id'] and
            episode.get('result_sha256') == digest(target['receipts']['result']) and
            operation['outcome'] == 'confirmed' and result and result['event_id'] == data['result_id']
            and not episode.get('reviewed'), 'native_review_return_required')
    verdict = enum(data['verdict'], ('pass', 'partial', 'fail', 'unknown'))
    evidence_text(data['verification'], 2048)
    evidence_text(data['evidence'])
    resolves = strings(data.get('resolves', []))
    require(not resolves or verdict == 'pass', 'review_resolution_requires_pass')
    require(all(key in target['open_reviews'] for key in resolves), 'review_resolution_not_open')
    target['open_reviews'] = [key for key in target['open_reviews'] if key not in resolves]
    if verdict != 'pass':
        target['open_reviews'].append(event['event_id'])
    target['reviews'].append({**data, 'lineage': 'chief', 'event_id': event['event_id'], 'at': event['at'],
                              'result_sha256': episode['result_sha256'], 'operation_id': operation['id']})
    episode['reviewed'] = event['event_id']
