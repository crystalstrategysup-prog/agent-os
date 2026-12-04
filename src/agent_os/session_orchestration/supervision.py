"""Declared session duties and bounded, caller-driven supervision cadence.

This module never observes a provider, sends a message or runs a background timer.
Recorded configuration and supplied observations remain distinct from delivery.
"""

from .validation import UNKNOWN, enum, fields, number, require

DEFAULT_INTERVAL_SECONDS = 480
ULTRAFAST_INTERVAL_SECONDS = 180
MAX_INTERVAL_SECONDS = 86400
STEADY_INTERVAL_SECONDS = 960
CURRENT_INTERVAL_SECONDS = 600

# Retained c901 wire instruction. Historical active_wait_version=2 packets
# continue to use these exact bytes; the current policy is QUIET_INSTRUCTION.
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
    if isinstance(value, dict) and value.get('version') in (2, 3):
        fields(value, ('version',), ('mode', 'interval_seconds'))
        number(value['version'], 2, 3)
        result = {'version': value['version'], 'mode': enum(value.get('mode', 'quiet'), ('quiet',))}
        if 'interval_seconds' in value:
            result['interval_seconds'] = number(value['interval_seconds'], 1, MAX_INTERVAL_SECONDS)
        return result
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


def legacy_describe(state, parent=None, *, ultrafast=False, interval_seconds=None):
    """Render the c901 v1 policy verbatim for previously committed packets."""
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
    if result['version'] in (2, 3):
        return result
    candidate = dict(state)
    if parent is not None:
        candidate['parents'] = {**state['parents'], parent: dict(state['parents'][parent])}
    target = candidate if parent is None else candidate['parents'][parent]
    target['supervision_policy'] = result
    if 'interval_seconds' in result:
        legacy_describe(candidate, parent, interval_seconds=result['interval_seconds'])
    return result


def delegation(base):
    return {
        **base,
        'coordinator': 'Coordinate, delegate substantive work, evaluate evidence, accept results and update the user.',
        'leaf_execution': 'Executing subagents may complete their assigned work directly; no recursive delegation is required.',
        'capability_gap': 'Report unavailable native children and select a supported subagent route; no silent main-agent execution fallback.',
        'enforcement': 'Declared role policy; the coordinator does not police arbitrary provider tools.',
    }


QUIET_INSTRUCTION = (
    'Every Chief and main Chat or Work agent coordinates, delegates, reviews evidence and accepts results. '
    'Delegate substantive implementation, research and artifact generation to subagents. '
    'Executing leaf subagents may perform their assigned work directly; recursive delegation is not required. '
    'Use quiet mode by default. At session start, briefly tell the current chat that subagents perform the work '
    'under your coordination and state the initial internal check cadence: automatic checks at least 480 seconds '
    'apart for every service tier, or the exact user-selected fixed interval. The user\'s fixed interval takes '
    'priority. Automatic timing may become less frequent when existing journal evidence supports it; do not '
    'infer a worker ETA, hidden speed, live activity or real provider idleness. Do not repeat the startup notice '
    'for routine automatic timing changes. Internal checks are separate from user messages: remain silent on '
    'ordinary checks, wait slices and intermediate child results. Write to the user only for completion, a '
    'material blocker or a decision requiring the owner. Assess those events before reporting them. '
    'Preserve the absolute UTC next_check_at across slices. Real earlier deadlines and new events may wake '
    'the coordinator earlier without changing the periodic cadence. Prefer supported passive native waits or '
    'push signals; an unchanged transport slice resumes the same deadline without fresh provider scans or '
    'substantive model work. A wait return proves neither progress nor delivery and creates no background timer. '
    'If native workers or a required communication route are unavailable, report that material capability gap '
    'and select an authorized supported route; do not silently execute substantive work in the main agent. '
    'Preserve existing writers, authority and original uncertain effects.'
)


CURRENT_INSTRUCTION = (
    'Chief and browser managers coordinate and review. Delegate substantive work to native workers or project-host '
    'Codex CLI sessions. In quiet mode check every 600 seconds by default. Use the exact owner-selected interval '
    'when specified. Keep that cadence across idle and busy work. Preserve the existing absolute UTC next_check_at. '
    'An earlier result or a one-minute recovery confirmation can wake the coordinator. Keep routine checks internal. '
    'Never reload a working browser page. A UI limit or HTTP 429 leaves backend progress unconfirmed. Compare '
    'reasoning, tool activity and working files across observations more than five minutes apart. When all stay '
    'idle, use at most two Stop attempts about one minute apart; check again after the second minute. If the '
    'result is still unavailable, continue from the checkpoint in a fresh browser Chat on the same run, preserving '
    'original operation IDs, uncertain effects and writer ownership.'
)


def _automatic_interval(state, parent):
    tasks = [task for task in state['tasks'].values()
             if task['phase'] not in {'accepted', 'returned', 'withdrawn'}
             and (parent is None or task['parent_id'] == parent)]
    children = [child for child in state['children'].values() if child['status'] != 'released'
                and (parent is None or child['parent_id'] == parent)]
    steady = bool(tasks) and all(task['phase'] == 'running' for task in tasks)
    steady = steady and bool(children) and all(
        child['operation']['outcome'] == 'confirmed' and child['activity'] == 'running'
        for child in children)
    steady = steady and all(any(child['task_id'] == task['task_id']
                                and child['parent_id'] == task['parent_id'] for child in children)
                            for task in tasks)
    if parent is None and state.get('protocol_version') == 4 and 'chief' in state:
        team = state['chief']
        helpers = team['generations'].get(str(team['generation']), {}).get('helpers', {})
        steady = steady and not any(helper['operations'] and helper['operations'][-1]['outcome'] == 'unknown'
                                    for helper in helpers.values())
    return (STEADY_INTERVAL_SECONDS if steady else DEFAULT_INTERVAL_SECONDS), {
        'reason': 'recorded_native_execution' if steady else 'conservative_default',
        'evidence': 'journal_state_only', 'live_activity_proven': False,
        'task_count': len(tasks), 'native_child_count': len(children),
    }


def quiet_duration(seconds):
    minutes, remaining = divmod(seconds, 60)
    units = []
    if minutes:
        units.append(f'{minutes} minute' + ('s' if minutes != 1 else ''))
    if remaining:
        units.append(f'{remaining} second' + ('s' if remaining != 1 else ''))
    return ' '.join(units)


def describe(state, parent=None, *, ultrafast=False, interval_seconds=None, historical=False):
    """Current quiet policy; legacy service-tier inputs do not choose its cadence."""
    # Reuse bounded identity/capability metadata, without changing the historical
    # renderer that old packet hashes and in-flight effects still depend on.
    previous = legacy_describe(state, parent, ultrafast=ultrafast)
    run = state.get('supervision_policy', {})
    own = state['parents'][parent].get('supervision_policy', {}) if parent is not None else run
    scoped_auto = parent is not None and own.get('version') in (2, 3) and 'interval_seconds' not in own
    configured = None if scoped_auto else own.get('interval_seconds', run.get('interval_seconds'))
    fixed = interval_seconds if interval_seconds is not None else configured
    if fixed is not None:
        interval = number(fixed, 1, MAX_INTERVAL_SECONDS)
        timing, basis = 'fixed', None
        source = ('wait_override' if interval_seconds is not None else
                  'parent_configuration' if parent is not None and 'interval_seconds' in own else 'run_configuration')
        cadence = f'internal checks are fixed at {quiet_duration(interval)} as requested'
        notice_key = 'quiet:fixed:' + str(interval)
    elif not historical:
        interval, timing, source, basis = CURRENT_INTERVAL_SECONDS, 'auto', 'default', None
        cadence = 'internal checks run every 10 minutes by default'
        notice_key = 'quiet:default:600'
    else:
        interval, basis = _automatic_interval(state, parent)
        timing, source = 'auto', 'automatic'
        cadence = (f'automatic internal checks start at {quiet_duration(interval)} and may become less frequent '
                   '(at least 8 minutes apart)')
        notice_key = 'quiet:auto'
    message = ('Quiet mode: subagents work under my coordination; ' + cadence + '. '
               'I will write only for completion, a material blocker or a decision requiring you.')
    reasons = ['completion', 'material_blocker', 'owner_decision']
    return {
        **previous, 'version': 2 if historical else 3, 'mode': 'quiet', 'timing': timing,
        **({'codex_location': 'project_host'} if state.get('project_host_policy') and not historical else {}),
        'recorded_policy_version': own.get('version', run.get('version')),
        'service_tier_affects_interval': False, 'default_interval_seconds': DEFAULT_INTERVAL_SECONDS if historical else CURRENT_INTERVAL_SECONDS,
        'automatic_min_interval_seconds': DEFAULT_INTERVAL_SECONDS if historical else CURRENT_INTERVAL_SECONDS, 'interval_seconds': interval,
        'interval_source': source, 'adaptive_basis': basis,
        'startup_notice': {
            'required': True, 'destination': 'current_chat', 'before_substantive_delegation': True,
            'fresh_notice_required': None, 'action': 'announce_quiet_mode',
            'applicability': 'session_start_or_explicit_policy_change', 'notice_key': notice_key,
            'renew_on_interval_change': False, 'renew_on_explicit_policy_change': True,
            'repeat_on_unchanged_cycle': False, 'repeat_on_automatic_adaptation': False,
            'timing': timing, 'interval_seconds': interval, 'text': message, 'delivery': UNKNOWN,
        },
        'monitoring': {
            'checks_required': True, 'current_chat_updates_required': False, 'routine_chat_updates': False,
            'interval_seconds': interval, 'notification_reasons_allowed': reasons,
            'on_due': 'Inspect actual progress and evidence internally; speak only for an assessed material event.',
            'earlier_results_and_deadlines_win': True, 'background_scheduler': False,
            'notification_delivery': UNKNOWN, 'wait_proves_delivery': False,
            'preferred_wait': 'supported_passive_native_wait_or_push', 'transport_slice_is_check': False,
            'slice_continuation': 'Resume the same absolute deadline silently without fresh provider scans unless a real event needs attention.',
            'unsupported_delivery': 'Expose a material communication gap without claiming delivery or a background scheduler.',
        },
    }


def quiet_delegation(base):
    return {**delegation(base),
            'coordinator': 'Coordinate, delegate substantive work, evaluate evidence and accept results; communicate only completion, material blockers or owner decisions.'}


def packet_description(state):
    return legacy_describe(state) if state['supervision_policy']['version'] == 1 else describe(state, historical='surface_policy_version' not in state)


def packet_delegation(state, base):
    return delegation(base) if state['supervision_policy']['version'] == 1 else quiet_delegation(base)


def packet_instruction(version, *, codex_location=None):
    if version == 3 and codex_location != 'project_host':
        # rc2080 assignment and bootstrap packet digests included this literal.
        return CURRENT_INSTRUCTION.replace('project-host', 'local Linux')
    return {1: INSTRUCTION, 2: QUIET_INSTRUCTION, 3: CURRENT_INSTRUCTION}[version]
