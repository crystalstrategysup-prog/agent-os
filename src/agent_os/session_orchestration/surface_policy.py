"""Owner-selected browser surfaces and speed profiles for new session journals."""

import re

from .validation import SETTINGS, child_profile, enum, fields, parent_profile, require, string


def resolve_surface(label=None):
    """Resolve a session label. Counts and full task prose belong to the planner."""
    if label is None:
        return 'chat_pro'
    label = ' '.join(string(label, 120).casefold().split())
    label = re.sub(r'^(?:[0-9]+|две|два|три|пять|десять|two|three|five|ten) ', '', label)
    session = r'(?:sessions?|сесси(?:я|ю|и|й))'
    if label in ('chat_pro', 'chat', 'чат', 'browser chat', 'chat session', 'chat sessions') or re.fullmatch(
            session + r'(?: (?:чат|чата|chat))?', label):
        return 'chat_pro'
    if label in ('chat_standard', 'chat without pro', 'chat non-pro', 'чат без про'):
        return 'chat'
    if label in ('work', 'работа', 'browser work', 'work session', 'work sessions') or re.fullmatch(
            session + r' (?:work|работа|работы)', label):
        return 'work'
    codex = r'(?:codex(?: cli)?|кодекс(?:а)?(?: cli)?)'
    if label in ('codex_cli', 'cli') or re.fullmatch(codex, label) or re.fullmatch(
            session + ' ' + codex + '|' + codex + ' ' + session, label):
        return 'codex_cli'
    require(False, 'unknown_session_surface')


def _instruction(value):
    if value is None:
        return {}
    fields(value, optional=('work', 'speed'))
    if 'work' in value:
        require(value['work'] is True, 'explicit_work_request_required')
    if 'speed' in value:
        enum(value['speed'], ('standard', 'fast', 'ultrafast'))
    return value


def check_work(state, owner_instruction):
    if 'surface_policy_version' in state:
        require(_instruction(owner_instruction).get('work') is True, 'explicit_work_request_required')


def _speed(requested, instruction, default):
    speed = requested.get('speed', instruction.get('speed', default))
    if 'speed' in requested or 'speed' in instruction:
        enum(speed, ('standard', 'fast', 'ultrafast'))
    if speed in ('fast', 'ultrafast') or 'speed' in instruction:
        require(instruction.get('speed') == speed, 'owner_speed_instruction_mismatch')
    return speed


def parent(state, mode, requested, agreement=None, owner_instruction=None, *, existing=False):
    if mode == 'chat':
        fields(requested, ('model', 'effort'), ('speed',))
        string(requested['model'], 120)
        enum(requested['effort'], ('low', 'medium', 'high', 'xhigh', 'max', 'ultra'))
        return {**requested, 'speed': requested.get('speed', 'UNKNOWN')}
    if 'surface_policy_version' not in state:
        return parent_profile(mode, requested, agreement)
    fields(requested, optional=SETTINGS)
    enum(mode, ('chat_pro', 'work'))
    instruction = _instruction(owner_instruction)
    if mode == 'chat_pro':
        result = parent_profile(mode, requested, agreement)
        result['speed'] = _speed(requested, instruction, result['speed'])
        return result
    if not existing:
        check_work(state, instruction)
    # The historical validator already owns model, effort and Astra agreement.
    result = parent_profile(mode, {**requested, 'speed': 'standard'}, agreement)
    result['speed'] = _speed(requested, instruction, 'standard')
    if result['model'].endswith('-astra'):
        require(result['speed'] == 'standard', 'work_astra_standard_required')
    return result


def child(state, parent, settings):
    mode = parent['mode']
    if 'surface_policy_version' not in state:
        return child_profile(mode, settings)
    fields(settings, optional=('model', 'effort', 'reason', 'speed', 'owner_instruction'))
    result = child_profile(mode, {k: v for k, v in settings.items() if k not in ('speed', 'owner_instruction')})
    # A parent's speed instruction has no implicit scope over a new child.
    instruction = _instruction(settings.get('owner_instruction'))
    result['speed'] = _speed(settings, instruction, 'standard' if mode == 'work' else result['speed'])
    return result


def delegation(mode):
    from .chief import CHAT_POLICY, WORK_POLICY
    if mode == 'chat':
        return {'native_children': False, 'implementation': 'Complete the assigned work directly in this Chat.'}
    return CHAT_POLICY if mode == 'chat_pro' else WORK_POLICY
