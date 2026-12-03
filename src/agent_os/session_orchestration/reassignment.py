"""A named owner's direction fences the former journal writer during transfer."""

from copy import deepcopy

from ..safeio import identifier
from . import chief_profile
from .validation import enum, evidence_text, fields, require


def claim(state, data, event):
    fields(data, ('incumbent_id', 'successor_id', 'supervising_chief', 'owner_instruction_ref',
                  'incumbent_activity', 'observation'), ('owner_disposition',))
    current = state['chief_id']
    successor = identifier(data['successor_id'])
    supervisor = identifier(data['supervising_chief'])
    require(chief_profile.enabled(state) and current == data['incumbent_id'] and supervisor != current
            and event['chief_id'] == supervisor, 'owner_reassignment_identity')
    previous = state['rotation']['offer']
    known = {item['chief_id'] for item in state['chief']['generations'].values()}
    require(successor not in state['parents'] and successor != current and
            (successor not in known or previous and previous['successor_id'] == successor),
            'owner_reassignment_conflict')
    activity = enum(data['incumbent_activity'], ('active', 'inactive', 'unknown'))
    for key in ('owner_instruction_ref', 'observation'):
        evidence_text(data[key], 2048)
    if activity == 'active' or 'owner_disposition' in data:
        evidence_text(data.get('owner_disposition'), 2048)
    timer = state['rotation']
    prior = timer['offer']
    if prior and prior['successor_id'] != successor:
        # The former offer and all of its real attempts stay in retained generations.
        # Revoking its journal authority does not declare its physical effect absent.
        timer['offer'] = None
    state['owner_reassignment'] = {**data, 'event_id': event['event_id'], 'at': event['at'],
                                   'previous_offer': deepcopy(prior)}


def writer(state, kind, data, actor, *, participant=False):
    """Authorize the one administrative transfer, or the ordinary unchanged route."""
    if kind == 'owner_reassign':
        return isinstance(data, dict) and actor == data.get('supervising_chief')
    assignment = state.get('owner_reassignment')
    if not assignment:
        return actor == state['chief_id']
    if actor != assignment['supervising_chief']:
        return False
    if participant:
        return kind == 'result' or (kind == 'feedback' and data.get('reporter', {}).get('role') in ('parent', 'chief_helper'))
    if kind == 'archive':
        checkpoint = state['rotation']['checkpoint']
        return bool(checkpoint and data.get('checkpoint') == checkpoint['event_id'])
    if kind in ('checkpoint', 'drain', 'handoff_offer', 'handoff_ack'):
        return (data.get('subject') == assignment['incumbent_id']
                and (kind in ('checkpoint', 'drain') or data.get('successor_id') == assignment['successor_id']))
    if kind in ('chief_bootstrap_send', 'chief_bootstrap_readback', 'chief_adopt'):
        generation = state['chief']['generations'].get(str(data.get('generation')), {})
        offer = state['rotation']['offer']
        return bool(offer and generation.get('chief_id') == assignment['successor_id'] and
                    generation.get('packet', {}).get('turnover', {}).get('offer') == offer)
    return False
