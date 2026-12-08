"""Bounded values shared by the event decoder and coordination transitions."""

import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from ..safeio import GateError, identifier
from ..session_archive import SLUG
from ..work_coordination import overlaps

UNKNOWN = 'UNKNOWN'
SETTINGS = ('model', 'effort', 'speed')
CAPABILITIES = ('parent_speed', 'linux', 'cloud_browser', 'native_children', 'child_model', 'child_effort', 'child_speed')
MODES = ('chat_pro', 'chat', 'work')
ROLES = ('worker', 'supervisor')


def require(test, code):
    if not test:
        raise GateError('sessions_' + code)


def fields(value, required=(), optional=()):
    require(isinstance(value, dict) and set(required) <= value.keys()
            and value.keys() <= set(required) | set(optional), 'invalid_fields')
    return value



def archive_slug(value):
    require(isinstance(value, str) and re.fullmatch(SLUG, value), 'invalid_archive_slug')
    return value

def enum(value, allowed):
    require(isinstance(value, str) and value in allowed, 'invalid_choice')
    return value


def string(value, limit=2048):
    require(isinstance(value, str) and 0 < len(value) <= limit and value.strip()
            and all(ord(c) >= 32 or c in '\n\t' for c in value), 'invalid_text')
    return value


def number(value, low, high):
    require(type(value) is int and low <= value <= high, 'invalid_number')
    return value


def strings(values, validate=identifier, maximum=32):
    require(isinstance(values, list) and len(values) <= maximum, 'invalid_list')
    checked = [validate(v) for v in values]
    require(len(set(checked)) == len(checked), 'duplicate_value')
    return checked


def relpath(value):
    string(value, 360)
    require(all(re.fullmatch(r'[A-Za-z0-9_.@+-][A-Za-z0-9_.@+ -]{0,79}', p)
                and p not in {'.', '..'} and not p.endswith((' ', '.'))
                for p in value.split('/')), 'invalid_relative_path')
    return value


def scope(values):
    return strings(values, relpath, maximum=64)


def overlap(a, b):
    # The coordinator owns one project tree per run. Use the existing conservative
    # ancestor rule, folding case for paths that may be checked out on macOS.
    def write_set(paths):
        return [{'resource': 'project', 'paths': [p.casefold() for p in paths]}]
    return overlaps(write_set(a), write_set(b))


def covered(subset, parent):
    return all(any(p == root or p.startswith(root + '/') for root in parent) for p in subset)


def hex_digest(value):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), 'invalid_sha256')
    return value


def instant(value):
    require(isinstance(value, str) and len(value) <= 48, 'invalid_time')
    try:
        dt = datetime.fromisoformat(value)
    except ValueError as exc:
        raise GateError('sessions_invalid_time') from exc
    require(dt.utcoffset() is not None, 'timezone_required')
    return dt.astimezone(UTC)


def timestamp(dt):
    return dt.astimezone(UTC).isoformat().replace('+00:00', 'Z')


def window(start):
    value = instant(start)
    return {'started_at': timestamp(value), 'checkpoint_at': timestamp(value + timedelta(minutes=100)),
            'deadline': timestamp(value + timedelta(minutes=120)), 'phase': 'active', 'checkpoint': None,
            'offer': None}


def conversation(value):
    string(value, 220)
    try:
        parts = urlsplit(value)
    except ValueError as exc:
        raise GateError('sessions_invalid_conversation') from exc
    require(parts.scheme == 'https' and parts.netloc == 'chatgpt.com'
            and re.fullmatch(r'/(?:g/[A-Za-z0-9_-]+/)?c/[a-zA-Z0-9][a-zA-Z0-9_-]{0,100}', parts.path)
            and value == 'https://chatgpt.com' + parts.path, 'invalid_conversation')
    return value


def observed(value):
    fields(value, optional=SETTINGS)
    return {k: string(value.get(k, UNKNOWN), 120) for k in SETTINGS}


def capabilities(value):
    fields(value, optional=CAPABILITIES)
    return {k: enum(value.get(k, UNKNOWN), ('supported', 'unavailable', UNKNOWN)) for k in CAPABILITIES}


def requirements(value):
    """Validate task-local prerequisites using the same capability names as the surface."""
    fields(value, optional=('capabilities', 'source'))
    return {
        'capabilities': strings(value.get('capabilities', []), lambda item: enum(item, CAPABILITIES)),
        'source': strings(value.get('source', []), lambda item: enum(item, ('base', 'worktree', 'canary'))),
    }


def evidence_text(value, limit=500):
    value = string(value, limit)
    require(value.strip().casefold() not in {'unknown', 'n/a', 'none', 'pending', 'ack', 'go', 'started', 'running'},
            'observation_evidence_required')
    return value


def child_profile(mode, data):
    fields(data, optional=('model', 'effort', 'reason'))
    model = data.get('model', 'gpt-6.2-astra' if mode == 'chat_pro' else 'gpt-6.2-sol')
    require(isinstance(model, str) and re.fullmatch(r'gpt-\d{1,2}\.\d{1,2}-(astra|sol)', model), 'invalid_child_model')
    astra = model.endswith('-astra')
    require(mode != 'chat_pro' or astra, 'chat_child_astra_required')
    require(mode != 'work' or not astra, 'work_child_sol_required')
    effort = data.get('effort', 'ultra' if mode == 'chat_pro' else 'medium')
    allowed = ('low', 'medium', 'high', 'xhigh', 'max', 'ultra') if mode == 'chat_pro' else ('low', 'medium', 'high')
    enum(effort, allowed)
    default_effort = 'ultra' if mode == 'chat_pro' else 'medium'
    require(effort == default_effort or 'reason' in data, 'effort_reason_required')
    if 'reason' in data:
        string(data['reason'], 500)
    return {**data, 'model': model, 'effort': effort, 'speed': 'ultrafast' if mode == 'work' and not astra else 'default',
            'selection': 'latest supported family version; verify the current catalog'}


def parent_profile(mode, requested, agreement):
    fields(requested, optional=SETTINGS)
    if mode == 'chat_pro':
        require(agreement is None, 'unexpected_parent_agreement')
        return observed({'model': '6 Pro', **requested})
    result = {'model': 'gpt-6.2-sol', 'effort': 'medium', 'speed': 'ultrafast', **requested}
    model = result['model']
    require(isinstance(model, str) and re.fullmatch(r'gpt-\d{1,2}\.\d{1,2}-(astra|sol)', model), 'invalid_work_parent_model')
    if model.endswith('-astra'):
        string(agreement, 500)
        result['speed'] = requested.get('speed', 'standard')
        enum(result['speed'], ('standard',))
        enum(result['effort'], ('low', 'medium', 'high', 'xhigh', 'max', 'ultra'))
    else:
        require(agreement is None, 'unexpected_parent_agreement')
        enum(result['effort'], ('low', 'medium', 'high'))
        enum(result['speed'], ('standard', 'ultrafast'))
    return result
