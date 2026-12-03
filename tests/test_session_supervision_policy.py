"""Saved manager policy, immutable task packets and truthful notification metadata."""

import json
from datetime import UTC, datetime

import pytest

from agent_os.safeio import GateError
from agent_os.session_orchestration.store import RunStore


@pytest.fixture
def run(tmp_path):
    now = datetime(2030, 1, 1, tzinfo=UTC)
    store = RunStore(tmp_path, 'policy', clock=lambda: now)
    created = store.create({'event_id': 'init', 'chief_id': 'chief', 'objective': 'Verify the fixture',
                            'protocol_version': 2, 'development_level': 3})
    return store, created


def emit(store, kind, **data):
    revision = store.status()['revision']
    return store.apply({'event_id': 'event-' + str(revision), 'expected_revision': revision,
                        'kind': kind, 'data': data})


def parent(store, key='worker', **extra):
    return emit(store, 'parent', parent_id=key, mode='work', role='worker', owner_instruction={'work': True}, **extra)


def configure(store, key='worker', speed='standard', **extra):
    return emit(store, 'configure', parent_id=key, mode='work', surface_ref='tab-' + key,
                observed={'model': 'GPT-6.2 Sol', 'effort': 'Ultra', 'speed': speed},
                evidence='Read the fixture manager controls', **extra)


def test_new_intake_exposes_required_start_notice_before_any_wait_or_task(run):
    store, created = run
    policy = created['supervision']
    assert policy['version'] == 3 and policy['mode'] == 'quiet' and policy['timing'] == 'auto'
    assert policy['interval_seconds'] == 600
    assert policy['startup_notice']['fresh_notice_required'] is True
    assert policy['startup_notice']['before_substantive_delegation'] is True
    assert '10 minutes' in policy['startup_notice']['text']
    assert 'Quiet mode' in policy['startup_notice']['text']
    assert policy['startup_notice']['delivery'] == 'UNKNOWN'
    assert policy['delegation']['substantive_work_owner'] == 'subagents'
    assert policy['delegation']['leaf_execution_allowed'] is True
    assert policy['delegation']['recursive_delegation_required'] is False
    assert policy['delegation']['provider_behavior_enforced'] is False
    assert policy['monitoring']['background_scheduler'] is False
    assert policy['monitoring']['current_chat_updates_required'] is False
    assert policy['monitoring']['notification_reasons_allowed'] == ['completion', 'material_blocker', 'owner_decision']
    assert store.history()[0]['data']['supervision_policy'] == {'version': 3, 'mode': 'quiet'}
    assert store.status()['development_level'] == 3
    before = store.file.read_bytes()
    cycle = store.wait(after_revision=0)
    assert cycle['supervision']['startup_notice']['fresh_notice_required'] is None
    assert cycle['supervision']['startup_notice']['repeat_on_unchanged_cycle'] is False
    assert cycle['supervision']['startup_notice']['applicability'] == 'session_start_or_explicit_policy_change'
    assert cycle['wait']['notification_delivery'] == 'UNKNOWN'
    assert cycle['wait']['current_chat_update_required'] is False
    assert store.file.read_bytes() == before


def test_legacy_tier_metadata_is_retained_without_selecting_quiet_cadence(run):
    store, _ = run
    parent(store, supervision_policy={'version': 1, 'service_tier': 'standard'})
    configure(store, speed='ultrafast')
    own = store.wait(after_revision=0, parent='worker')['supervision']
    assert own['interval_seconds'] == 600
    assert own['service_tier_source'] == 'parent_configuration'
    assert own['observed_service_tier'] == 'ultrafast'
    assert store.wait(after_revision=0)['supervision']['service_tier'] == 'UNKNOWN'
    configure(store, speed='UNKNOWN', supervision_policy={'version': 1, 'service_tier': 'ultrafast'})
    own = store.wait(after_revision=0, parent='worker')['supervision']
    assert own['interval_seconds'] == 600
    assert own['service_tier_affects_interval'] is False
    assert own['observed_service_tier'] == 'UNKNOWN'
    assert own['service_tier_source'] == 'parent_configuration'
    assert store.status()['parents']['worker']['observed']['speed'] == 'UNKNOWN'


def test_larger_saved_interval_survives_reopen_and_does_not_rewrite_assignment(run):
    store, _ = run
    parent(store)
    configure(store, speed='standard', capabilities={'native_children': 'unavailable'})
    emit(store, 'assign', task_id='job', parent_id='worker', objective='Produce the fixture',
         dependencies=[], write_scope=['src/fixture'])
    packet = store.packet('job')
    assert packet['supervision']['interval_seconds'] == 600
    assert packet['supervision']['delegation']['capability_gap'] is True
    assert packet['supervision']['delegation']['main_agent_substantive_fallback'] is False
    assert packet['supervision']['mode'] == 'quiet'
    assert store.history()[-1]['data']['active_wait_version'] == 3
    requested = store.status()['parents']['worker']['requested']
    changed = configure(store, speed='ultrafast', supervision_policy={'version': 2, 'mode': 'quiet', 'interval_seconds': 1800})
    assert changed['supervision']['startup_notice']['renew_on_explicit_policy_change'] is True
    assert changed['supervision']['startup_notice']['notice_key'] != packet['supervision']['startup_notice']['notice_key']
    assert '30 minutes' in changed['supervision']['startup_notice']['text']
    reopened = RunStore(store.root, store.run_id, clock=store.clock)
    assert reopened.packet('job') == packet
    assert reopened.status()['parents']['worker']['requested'] == requested
    assert reopened.next('worker')['supervision']['interval_seconds'] == 1800
    assert reopened.wait(after_revision=0, parent='worker')['wait']['interval_seconds'] == 1800


def test_legacy_explicit_run_interval_is_honored_for_all_tiers(tmp_path):
    store = RunStore(tmp_path, 'configured', clock=lambda: datetime(2030, 1, 1, tzinfo=UTC))
    store.create({'event_id': 'init', 'chief_id': 'chief', 'objective': 'Verify manager identity',
                  'protocol_version': 2,
                  'supervision_policy': {'version': 1, 'service_tier': 'ultrafast', 'interval_seconds': 240}})
    parent(store)
    chief = store.wait(after_revision=0)['supervision']
    own = store.wait(after_revision=0, parent='worker')['supervision']
    assert chief['interval_seconds'] == 240
    assert chief['service_tier_source'] == 'run_configuration'
    assert own['interval_seconds'] == 240
    assert own['service_tier'] == 'UNKNOWN'
    assert own['interval_source'] == 'run_configuration'
    assert own['timing'] == 'fixed'


@pytest.mark.parametrize('value', [-1, 0, True, 600.5, 86401])
def test_invalid_fixed_override_cannot_mutate_journal(run, value):
    store, _ = run
    before = store.file.read_bytes()
    with pytest.raises(GateError, match='invalid_number'):
        store.wait(after_revision=0, interval_seconds=value)
    assert store.file.read_bytes() == before


@pytest.mark.parametrize('value', [1, 180, 479, 86400])
def test_explicit_positive_interval_wins_without_a_tier_change(run, value):
    store, _ = run
    before = store.file.read_bytes()
    policy = store.wait(after_revision=0, interval_seconds=value)['supervision']
    assert policy['interval_seconds'] == value and policy['timing'] == 'fixed'
    assert policy['adaptive_basis'] is None
    assert store.file.read_bytes() == before


def test_saved_short_interval_works_for_standard_service_and_invalid_config_is_atomic(run):
    store, _ = run
    parent(store)
    before = store.file.read_bytes()
    with pytest.raises(GateError, match='invalid_number'):
        configure(store, supervision_policy={'version': 2, 'interval_seconds': 0})
    assert store.file.read_bytes() == before
    configure(store, speed='standard', supervision_policy={'version': 2, 'interval_seconds': 180})
    assert store.next('worker')['supervision']['interval_seconds'] == 180
    configure(store, speed='ultrafast')
    assert store.next('worker')['supervision']['interval_seconds'] == 180


def test_explicit_parent_auto_resets_its_scope_while_omission_inherits_run(tmp_path):
    store = RunStore(tmp_path, 'scoped', clock=lambda: datetime(2030, 1, 1, tzinfo=UTC))
    store.create({'event_id': 'init', 'chief_id': 'chief', 'objective': 'Verify scoped timing',
                  'protocol_version': 2, 'supervision_policy': {'version': 2, 'interval_seconds': 1800}})
    parent(store)
    assert store.next('worker')['supervision']['interval_seconds'] == 1800
    configure(store, supervision_policy={'version': 2, 'mode': 'quiet'})
    scoped = store.next('worker')['supervision']
    assert scoped['timing'] == 'auto' and scoped['interval_seconds'] == 600
    assert store.next()['supervision']['interval_seconds'] == 1800
    explicit = store.wait(after_revision=0, parent='worker', interval_seconds=180)['supervision']
    assert explicit['timing'] == 'fixed' and explicit['interval_seconds'] == 180


def test_nonintegral_minutes_are_disclosed_exactly_and_old_deadline_is_retained(run):
    store, _ = run
    first = store.wait(after_revision=0, interval_seconds=1815)
    assert '30 minutes 15 seconds' in first['supervision']['startup_notice']['text']
    original = first['wait']['next_check_at']
    resumed = store.wait(original, after_revision=0)
    assert resumed['wait']['next_check_at'] == original
    assert resumed['wait']['cycle_interval_seconds'] is None
    assert resumed['wait']['configured_next_cycle_interval_seconds'] == 600
    assert resumed['supervision']['interval_applies_to'] == 'next_new_cycle'
    assert resumed['supervision']['startup_notice']['fresh_notice_required'] is False
    assert resumed['supervision']['startup_notice']['text'] is None
    assert resumed['supervision']['startup_notice']['delivery'] == 'UNKNOWN'


def test_current_chief_observation_can_save_new_interval_without_rewriting_bootstrap():
    import test_session_chief_profile as fixture

    chief = fixture.MainChief('runTest')
    chief.setUp()
    try:
        initial = chief.store.packet(kind='chief-bootstrap')
        assert initial['supervision']['startup_notice']['fresh_notice_required'] is True
        chief.start()
        changed = chief.emit('chief_observe', generation=1, url=chief.url, capabilities=fixture.CAPS,
                             checked_at=chief.at, evidence='Read current fixture native controls',
                             supervision_policy={'version': 2, 'mode': 'quiet', 'interval_seconds': 1800})
        assert changed['supervision']['interval_seconds'] == 1800
        assert chief.reopen().packet(kind='chief-bootstrap') == initial
        assert chief.reopen().next()['supervision']['startup_notice']['interval_seconds'] == 1800
        chief.offer()
        sent = chief.sent(generation=2)
        carrier = json.loads(sent['message'])
        assert carrier['schema'] == 'agentos.chief-bootstrap-ref/v1'
        assert carrier['supervision']['startup_notice']['interval_seconds'] == 1800
        assert '30 minutes' in carrier['supervision']['startup_notice']['text']
        assert carrier['supervision']['mode'] == 'quiet'
        assert 'or 60 seconds only' not in carrier['required_action']
        assert '600 seconds' in carrier['required_action']
        assert chief.reopen().status()['chief']['generations']['2']['attempts'][0]['reference'] == carrier
    finally:
        chief.doCleanups()
