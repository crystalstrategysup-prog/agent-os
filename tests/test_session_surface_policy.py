import pytest

from agent_os.safeio import GateError
from agent_os.session_orchestration import surface_policy


CURRENT = {'surface_policy_version': 1}
WORK = {'work': True}


@pytest.mark.parametrize(('label', 'mode'), [
    (None, 'chat_pro'), ('две сессии', 'chat_pro'), ('сессии чат', 'chat_pro'),
    ('сессия Work', 'work'), ('Работа', 'work'),
    ('2 сессии кодекса', 'codex_cli'), ('три сессии Codex', 'codex_cli'),
    ('пять сессий кодекса', 'codex_cli'), ('10 Codex CLI sessions', 'codex_cli'),
])
def test_surface_follows_scoped_owner_label(label, mode):
    assert surface_policy.resolve_surface(label) == mode


def test_unknown_surface_is_not_routed_to_a_different_executor():
    with pytest.raises(GateError, match='unknown_session_surface'):
        surface_policy.resolve_surface('сессии не знаю где')


def test_new_work_must_be_explicit_and_defaults_to_standard():
    with pytest.raises(GateError, match='explicit_work_request_required'):
        surface_policy.parent(CURRENT, 'work', {})
    with pytest.raises(GateError, match='explicit_work_request_required'):
        surface_policy.parent(CURRENT, 'work', {}, owner_instruction={'speed': 'fast'})
    profile = surface_policy.parent(CURRENT, 'work', {}, owner_instruction=WORK)
    assert (profile['model'], profile['speed']) == ('gpt-6.2-sol', 'standard')
    assert surface_policy.parent(CURRENT, 'chat_pro', {})['speed'] == 'UNKNOWN'


def test_bound_work_readback_resets_legacy_speed_without_inventing_owner_authority():
    assert surface_policy.parent(CURRENT, 'work', {}, existing=True)['speed'] == 'standard'
    with pytest.raises(GateError, match='owner_speed_instruction_mismatch'):
        surface_policy.parent(CURRENT, 'work', {'speed': 'fast'}, existing=True)


@pytest.mark.parametrize('speed', ['fast', 'ultrafast'])
def test_work_speed_requires_exact_owner_choice(speed):
    with pytest.raises(GateError, match='owner_speed_instruction_mismatch'):
        surface_policy.parent(CURRENT, 'work', {'speed': speed}, owner_instruction=WORK)
    other = 'ultrafast' if speed == 'fast' else 'fast'
    with pytest.raises(GateError, match='owner_speed_instruction_mismatch'):
        surface_policy.parent(CURRENT, 'work', {'speed': speed}, owner_instruction={**WORK, 'speed': other})
    assert surface_policy.parent(CURRENT, 'work', {}, owner_instruction={**WORK, 'speed': speed})['speed'] == speed


def test_work_child_does_not_inherit_parents_speed_instruction():
    lane = {'mode': 'work', 'owner_instruction': {**WORK, 'speed': 'ultrafast'}}
    assert surface_policy.child(CURRENT, lane, {})['speed'] == 'standard'
    with pytest.raises(GateError, match='owner_speed_instruction_mismatch'):
        surface_policy.child(CURRENT, lane, {'speed': 'ultrafast'})
    assert surface_policy.child(CURRENT, lane, {'owner_instruction': {'speed': 'fast'}})['speed'] == 'fast'


def test_exceptional_browser_astra_keeps_its_agreement_and_standard_speed():
    request = {'model': 'gpt-6.2-astra'}
    with pytest.raises(GateError):
        surface_policy.parent(CURRENT, 'work', request, owner_instruction=WORK)
    assert surface_policy.parent(CURRENT, 'work', request, 'scoped architecture review', WORK)['speed'] == 'standard'
    with pytest.raises(GateError, match='work_astra_standard_required'):
        surface_policy.parent(CURRENT, 'work', request, 'scoped architecture review', {**WORK, 'speed': 'fast'})


def test_prior_events_keep_their_profiles_when_replayed():
    assert surface_policy.parent({}, 'work', {})['speed'] == 'ultrafast'
    assert surface_policy.child({}, {'mode': 'work'}, {})['speed'] == 'ultrafast'
