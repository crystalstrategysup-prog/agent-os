"""Project and scope discovery derived from existing private run journals."""

import re
from collections import Counter

from ..safeio import GateError, identifier
from ..session_archive import SLUG
from . import chief_profile
from .validation import archive_slug, fields, require, string

# Intents and elapsed time do not establish actual work.
OBSERVATIONS = {'started', 'result', 'result_handled', 'accept', 'return', 'child_readback', 'child_result',
                'chief_adopt', 'chief_helper_readback', 'chief_helper_result', 'chief_helper_use', 'chief_review',
                'response_observe', 'feedback', 'feedback_update', 'checkpoint', 'handoff_ack', 'finish'}


def archive_projects(state):
    return {key.split('/', 1)[0] for key in state['archives']}


def bind(state, data):
    fields(data, ('project_id',), ('scope', 'supervising_run'))
    project = identifier(data['project_id'])
    previous = state.get('project_work', {})
    require(previous.get('project_id', project) == project, 'project_identity_conflict')
    updated = {**previous, 'project_id': project}
    if 'scope' in data:
        updated['scope'] = string(data['scope'], 500)
    if 'supervising_run' in data:
        supervisor = archive_slug(data['supervising_run'])
        require(supervisor != state['run_id'], 'self_supervising_run')
        updated['supervising_run'] = supervisor
    state['project_work'] = updated


def last_observation(events, chief=None, url=None, generation=None):
    for event in reversed(events):
        if event['kind'] not in OBSERVATIONS:
            continue
        data = event['data']
        if chief is not None:
            kind = event['kind']
            qualifying = (kind == 'chief_adopt' and data.get('generation') == generation or
                          kind == 'checkpoint' and data.get('subject') == chief or
                          kind == 'response_observe' and url is not None and data.get('url') == url or
                          kind in ('result_handled', 'feedback_update', 'chief_helper_use', 'finish') and event['chief_id'] == chief)
            if not qualifying:
                continue
        detail = data.get('details', data)
        result = {'kind': event['kind'], 'event_id': event['event_id'], 'recorded_at': event['at']}
        if isinstance(detail, dict):
            for key in ('observed_at', 'checked_at', 'completed_at', 'evidence', 'activity_ref', 'work_cue',
                        'generation', 'outcome', 'summary', 'next_action'):
                if key in detail:
                    result[key] = detail[key]
        return result
    return None


def lookup(root, project, scope=None):
    from .store import RunStore
    project = identifier(project)
    if scope is not None:
        scope = string(scope, 500).casefold()
    RunStore(root, 'project-work')._check_root()
    rows, unbound, incomplete = [], [], []
    for path in sorted(root.glob('*.json')):
        if not re.fullmatch(SLUG, path.stem):
            continue
        store = RunStore(root, path.stem)
        try:
            state, events = store._read()
        except (GateError, OSError, ValueError):
            # Roots also contain ordinary application JSON. Only identify a failed
            # ledger when the coordinator's own persistent lock identifies it.
            if path.with_suffix('.lock').exists():
                incomplete.append(path.stem)
            continue
        context = state.get('project_work')
        if context:
            bound, origin = context['project_id'], 'explicit'
        else:
            candidates = archive_projects(state)
            if len(candidates) != 1:
                unbound.append(state['run_id'])
                continue
            bound, origin = next(iter(candidates)), 'archive'
            context = {}
        description = context.get('scope', state['objective'])
        if bound != project or scope is not None and scope not in (description + ' ' + state['objective']).casefold():
            continue
        actor = state['chief_id']
        if chief_profile.enabled(state):
            generation = chief_profile.generation(state)
        else:
            generation = state.get('chief_generations', {}).get(actor, {})
        row = {'run_id': state['run_id'], 'revision': state['revision'], 'objective': state['objective'],
               'scope': description, 'supervising_run': context.get('supervising_run'), 'binding_source': origin,
               'chief_id': actor, 'chief_url': generation.get('url'), 'declared_phase': state['rotation']['phase'],
               'task_phases': dict(Counter(t['phase'] for t in state['tasks'].values())),
               'last_observation': last_observation(events),
               'last_chief_observation': last_observation(events, actor, generation.get('url'), generation.get('generation'))}
        if state.get('completion'):
            row['completion'] = state['completion']
        if state.get('owner_reassignment'):
            row['handoff_writer'] = state['owner_reassignment']['supervising_chief']
            row['successor_id'] = state['owner_reassignment']['successor_id']
        rows.append(row)
    return {'project_id': project, 'work': rows, 'unbound_runs': unbound, 'unreadable_runs': incomplete}
