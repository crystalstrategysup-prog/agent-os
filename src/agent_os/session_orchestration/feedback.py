"""Protective fallback reports and their issue-scoped decisions in the run journal."""

import os
import stat

from ..handoff_store import bounded, encoded, sync_directory
from ..safeio import create_only_bytes, identifier, sha
from . import chief_profile
from .validation import conversation, enum, evidence_text, fields, number, require, strings


def artifact(run, key, report):
    body = encoded({'run_id': run, 'feedback_id': key, 'report': report})
    checksum = sha(body)
    return {'ref': f'feedback/{run}/{checksum}.json', 'sha256': checksum}, body


def publish(root, run, key, data):
    descriptor, body = artifact(run, key, data)
    folder = root
    for part in ('feedback', run):
        folder = folder / part
        if not folder.exists():
            folder.mkdir(mode=0o700, exist_ok=True)
            sync_directory(folder.parent)
        mode = folder.lstat()
        require(stat.S_ISDIR(mode.st_mode) and mode.st_uid == os.geteuid()
                and not stat.S_IMODE(mode.st_mode) & 0o077, 'feedback_private_directory_required')
    path = root / descriptor['ref']
    try:
        create_only_bytes(path, body)
    except FileExistsError:
        require(bounded(path, len(body)) == body, 'feedback_artifact_conflict')
    sync_directory(folder)
    return descriptor


def validate_step(data, saved):
    for key in ('owner', 'condition', 'next_action'):
        evidence_text(data[key])
    require(strings(data['evidence'], evidence_text), 'feedback_evidence_required')
    attempted = number(data['attempted_level'], 0, 5)
    required = number(data['required_level'], 1, 5)
    require(required == saved if attempted == 0 else attempted <= required <= attempted + 1,
            'feedback_issue_level_step')


def submit(state, data, event):
    from .model import task_receipt
    fields(data, ('reporter', 'situation', 'reason', 'protected', 'continuing', 'evidence',
                  'owner', 'condition', 'next_action', 'attempted_level', 'required_level'))
    reporter = data['reporter']
    require(isinstance(reporter, dict), 'feedback_reporter_required')
    role = enum(reporter.get('role'), ('chief', 'chief_helper', 'parent'))
    saved = state['development_level']
    if role == 'parent':
        fields(reporter, ('role', 'identity', 'url'), ('child_id',))
        task = task_receipt(state, reporter)
        require(conversation(reporter['url']) == state['parents'][task['parent_id']]['url'], 'feedback_parent_mismatch')
        if 'child_id' in reporter:
            child = state['children'].get(identifier(reporter['child_id']))
            require(child and child['task_id'] == task['task_id'] and child['parent_id'] == task['parent_id'],
                    'feedback_child_mismatch')
        saved = task['development_level']
    elif role == 'chief_helper':
        fields(reporter, ('role', 'generation', 'helper_role', 'provider_id'))
        require(chief_profile.enabled(state), 'feedback_helper_missing')
        cohort = chief_profile.generation(state)
        helper = cohort['helpers'].get(identifier(reporter['helper_role']))
        require(reporter['generation'] == cohort['generation'] and helper and helper['provider_id'] and
                helper['provider_id'] == reporter['provider_id'] and helper.get('launch_receipt', {}).get('controls_qualified'),
                'feedback_helper_mismatch')
    else:
        fields(reporter, ('role', 'chief_id'))
        require(reporter['chief_id'] == state['chief_id'], 'feedback_chief_mismatch')
    for key in ('situation', 'reason', 'protected', 'continuing'):
        evidence_text(data[key], 4000)
    validate_step(data, saved)
    require(data['attempted_level'] in (0, 1, saved), 'feedback_unbound_initial_level')
    key = event['event_id']
    ref, _ = artifact(state['run_id'], key, data)
    state.setdefault('feedback', {})[key] = {
        'feedback_id': key, 'revision': event['revision'], 'report': data, 'artifact': ref,
        'saved_level': saved, 'status': 'critical' if data['attempted_level'] == 5 else 'open',
        'decision': None, 'seen_evidence': list(data['evidence']),
        **{field: data[field] for field in ('owner', 'condition', 'next_action', 'attempted_level', 'required_level')},
    }


def update(state, data, event):
    fields(data, ('feedback_id', 'status', 'owner', 'condition', 'next_action', 'evidence',
                  'attempted_level', 'required_level'), ('resolution',))
    issue = state.get('feedback', {}).get(identifier(data['feedback_id']))
    require(issue and issue['status'] != 'resolved', 'feedback_not_open')
    previous = issue['decision'] or issue['report']
    saved = previous['required_level']
    validate_step(data, saved)
    attempted = data['attempted_level']
    require(attempted in (0, previous['attempted_level'], saved), 'feedback_issue_level_jump')
    status = enum(data['status'], ('open', 'deferred', 'critical', 'resolved'))
    require(issue['status'] != 'critical' or status in ('critical', 'resolved'), 'feedback_critical_unresolved')
    if status == 'resolved':
        evidence_text(data.get('resolution'), 4000)
        require(set(data['evidence']).difference(issue['seen_evidence']),
                'feedback_resolution_proof_required')
    else:
        require('resolution' not in data and (attempted != 5 or status == 'critical') and
                (status != 'critical' or attempted == 5 or (attempted == 0 and issue['status'] == 'critical')), 'feedback_open_status_mismatch')
    if data['required_level'] > saved:
        require(set(data['evidence']).difference(issue['seen_evidence']), 'feedback_attempt_evidence_required')
    issue['seen_evidence'] = sorted(set(issue['seen_evidence']).union(data['evidence']))
    issue.update({k: data[k] for k in ('owner', 'condition', 'next_action', 'attempted_level', 'required_level')})
    issue['status'] = status
    issue['decision'] = {**data, 'event_id': event['event_id'], 'revision': event['revision'],
                         'at': event['at'], 'chief_id': event['chief_id']}
    issue.setdefault('first_handled', issue['decision'])
