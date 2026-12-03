"""Declared session duties and bounded, caller-driven supervision cadence.

This module never observes a provider, sends a message or runs a background timer.
Recorded configuration and supplied observations remain distinct from delivery.
"""

from .validation import UNKNOWN, enum, fields, number, require

DEFAULT_INTERVAL_SECONDS = 480
ULTRAFAST_INTERVAL_SECONDS = 180
MAX_INTERVAL_SECONDS = 86400

INSTRUCTION = (
    'Every Chief and main Chat or Work agent coordinates, delegates, reviews evidence and accepts results. '
    'Delegate substantive implementation, research and artifact generation to subagents. '
    'Executing leaf subagents may do their assigned work directly; recursive delegation is not required. '
    'At session start, before substantive delegation, tell the user in the current chat that subagents perform the work, you coordinate it, '
    'and updates will arrive at the effective supervision interval, which the user may increase. '
    'Announce a changed effective interval again. During an active response, inspect actual progress, '
    'evidence, correctness and next actions and send a concise current-chat update every check interval. '
    'Use 180 seconds for the manager\'s observed or explicitly configured Ultrafast service, otherwise '
    '480 seconds; Ultra reasoning and a child\'s requested speed do not select Ultrafast. '
    'An explicit longer interval is allowed. Preserve the absolute UTC next_check_at across wait slices; '
    'new results and actual earlier deadlines win, and an overdue check runs immediately. '
    'Prefer a supported passive native wait or push notification. A transport slice ending is not a due check: '
    'resume the same deadline without a fresh provider scan, substantive model work or status message unless '
    'a real event or earlier deadline needs attention. Use bounded waits without ending an ordinary active wait. '
    'A wait return proves neither external progress nor message delivery. If native children or current-chat '
    'delivery are unavailable, state that limitation and use a supported worker or notification route; '
    'do not silently substitute substantive work by the main agent or promise a background timer. '
    'Preserve existing writers, authority and original uncertain effects.'
)


def settings(value):
    """Bound a saved configuration without turning a requested tier into observation."""
    fields(value, ('version',), ('service_tier', 'interval_seconds'))
    number(value['version'], 1, 1)
    result = {'version': 1, 'service_tier': enum(value.get('service_tier', UNKNOWN),
                                              (UNKNOWN, 'standard', 'ultrafast'))}
    if 'interval_seconds' in value:
        result['interval_seconds'] = number(value['interval_seconds'], ULTRAFAST_INTERVAL_SECONDS,
                                            MAX_INTERVAL_SECONDS)
    return result


def _observed_speed(state, parent):
    if parent is not None:
        return state['parents'][parent]['observed']['speed']
    row = state.get('chief_generations', {}).get(state['chief_id'], {})
    return row.get('observed', {}).get('speed', UNKNOWN)


def _native_capability(state, parent):
    if parent is not None:
        return state['parents'][parent]['capabilities']['native_children']
    if state.get('protocol_version') == 4 and 'chief' in state:
        team = state['chief']
        row = team['generations'].get(str(team['generation']), {})
        return (row.get('observation') or {}).get('capabilities', {}).get('native_children', UNKNOWN)
    return state.get('chief_generations', {}).get(state['chief_id'], {}).get('capabilities', {}).get(
        'native_children', UNKNOWN)


def duration(seconds):
    minutes, remaining = divmod(seconds, 60)
    if not remaining:
        return f'{minutes} minute' + ('s' if minutes != 1 else '')
    return f'{minutes} minutes {remaining} seconds'


def describe(state, parent=None, *, ultrafast=False, interval_seconds=None):
    """Read current manager policy; callers freeze this value inside new packets."""
    require(type(ultrafast) is bool, 'invalid_wait_service_tier')
    require(parent is None or parent in state['parents'], 'unknown_id')
    run = state.get('supervision_policy', {})
    own = state['parents'][parent].get('supervision_policy', {}) if parent is not None else run
    declared = own.get('service_tier', UNKNOWN)
    observed = _observed_speed(state, parent)
    if ultrafast:
        tier, tier_source = 'ultrafast', 'explicit_wait'
    elif declared != UNKNOWN:
        tier, tier_source = declared, 'parent_configuration' if parent is not None else 'run_configuration'
    elif observed.casefold() == 'ultrafast':
        tier, tier_source = 'ultrafast', 'observed_parent' if parent is not None else 'observed_chief'
    elif observed.casefold() in ('standard', 'default'):
        tier, tier_source = 'standard', 'observed_parent' if parent is not None else 'observed_chief'
    else:
        tier, tier_source = UNKNOWN, 'default_unknown'
    default = ULTRAFAST_INTERVAL_SECONDS if tier == 'ultrafast' else DEFAULT_INTERVAL_SECONDS
    if interval_seconds is not None:
        interval = number(interval_seconds, default, MAX_INTERVAL_SECONDS)
        interval_source = 'wait_override'
    else:
        configured = own.get('interval_seconds', run.get('interval_seconds'))
        # A run-wide short Ultrafast override cannot shorten an ordinary parent's
        # default, and a later truthful observation must remain recordable.
        interval = max(default, configured) if configured is not None else default
        interval_source = ('parent_configuration' if 'interval_seconds' in own and parent is not None
                           else 'run_configuration') if configured is not None else 'default'
        if configured is not None and configured < default:
            interval_source = 'current_default_floor'
    native = _native_capability(state, parent)
    message = ('Subagents perform the substantive work. I coordinate tasks and accept results, '
               f'and will send updates here every {duration(interval)} while this response remains active. '
               'You can increase this interval.')
    return {
        'version': 1, 'subject': parent if parent is not None else state['chief_id'],
        'policy_recorded': bool(own or run),
        'service_tier': tier, 'service_tier_source': tier_source, 'observed_service_tier': observed,
        'default_interval_seconds': default, 'interval_seconds': interval, 'interval_source': interval_source,
        'delegation': {
            'required': True, 'main_agent_role': 'orchestration_delegation_acceptance',
            'substantive_work_owner': 'subagents', 'leaf_execution_allowed': True,
            'recursive_delegation_required': False, 'native_children': native,
            'execution_route': 'native_subagents' if native == 'supported' else 'qualify_supported_subagent_route',
            'capability_gap': native != 'supported',
            'main_agent_substantive_fallback': False, 'provider_behavior_enforced': False,
        },
        'startup_notice': {
            'required': True, 'destination': 'current_chat', 'before_substantive_delegation': True,
            'renew_on_interval_change': True, 'fresh_notice_required': None, 'action': 'announce_effective_cadence',
            'applicability': 'session_start_or_effective_interval_change', 'repeat_on_unchanged_cycle': False,
            'interval_seconds': interval, 'text': message, 'delivery': UNKNOWN,
        },
        'monitoring': {
            'checks_required': True, 'current_chat_updates_required': True, 'interval_seconds': interval,
            'on_due': 'Inspect actual worker progress and evidence, decide the next action, then update the current chat.',
            'earlier_results_and_deadlines_win': True, 'background_scheduler': False,
            'notification_delivery': UNKNOWN, 'wait_proves_delivery': False,
            'preferred_wait': 'supported_passive_native_wait_or_push',
            'transport_slice_is_check': False,
            'slice_continuation': 'Resume the same absolute deadline without fresh provider scans or status generation unless a real event needs attention.',
            'unsupported_delivery': 'Report the capability gap and a supported notification route; do not claim delivery.',
        },
    }


def checked_settings(value, state, parent=None):
    """Validate a new saved interval against this manager's effective service tier."""
    result = settings(value)
    candidate = dict(state)
    if parent is not None:
        candidate['parents'] = {**state['parents'], parent: dict(state['parents'][parent])}
    target = candidate if parent is None else candidate['parents'][parent]
    target['supervision_policy'] = result
    if 'interval_seconds' in result:
        describe(candidate, parent, interval_seconds=result['interval_seconds'])
    return result


def delegation(base):
    return {
        **base,
        'coordinator': 'Coordinate, delegate substantive work, evaluate evidence, accept results and update the user.',
        'leaf_execution': 'Executing subagents may complete their assigned work directly; no recursive delegation is required.',
        'capability_gap': 'Report unavailable native children and select a supported subagent route; no silent main-agent execution fallback.',
        'enforcement': 'Declared role policy; the coordinator does not police arbitrary provider tools.',
    }
