"""Independent supervision boundaries, using public stores and fixed old wires.

The golden packet hashes were captured from b70418e before the policy change.
Synthetic receipts test local state transitions; they do not certify provider
execution, delivery of a chat notice, or a reduction in model resumptions.
"""

import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from agent_os.safeio import GateError, digest
from agent_os.session_orchestration import chief_profile, model
from agent_os.session_orchestration.store import RunStore
from test_session_result_cursor_acceptance import run  # noqa: F401 - pytest fixture


AT = "2030-01-01T00:00:00+00:00"
RUN = "historical-policy-fixture"
LEGACY_CHIEF_SHA = "a340a192ae8da3e5918038ebcdecb0d96287fe2c79e1ecb831b12153b830b4c4"
LEGACY_TASK_SHA = {
    "chat_pro": "9c6041e8157d2d465a5fa0e23b5996a47a75112c0887376b2798c227b08e6a7e",
    "work": "fd2afb5a6f7b25e9618ea538ad4e40637d4612c823a1a301021009debb59c362",
}


def legacy_init():
    purposes = {
        "roadmap_coord": "Propose ready work, allocation and one-step lookahead; preserve the whole goal.",
        "contract_control": "Check source, contracts, input pins, scope and uncertain effects with concrete evidence.",
        "evidence_acceptance": "Independently compare artifacts with criteria and return acceptance evidence or a finding.",
    }
    profile = {
        "profile_id": "main-chat-chief/v1", "mode": "chat_pro", "count": 3,
        "roles": {role: {"purpose": purpose, "model": "gpt-6.2-astra",
                         "reasoning_effort": "ultra", "fork_turns": "none"}
                  for role, purpose in purposes.items()},
        "lineage": "own_direct_native", "product_writer": "chief",
    }
    policy = "Synthetic frozen policy for historical replay."
    files = {"session_orchestration/model.py": "22" * 32}
    source = {
        "package_version": "0.8.0rc2079", "implementation": files,
        "implementation_sha256": digest(files), "policy_path": "docs/CHATGPT_CHIEF.md",
        "policy_text": policy, "policy_sha256": hashlib.sha256(policy.encode()).hexdigest(),
    }
    return {
        "chief_id": "main", "objective": "Preserve the recorded policy", "protocol_version": 4,
        "result_cursor_version": 1, "chief_profile": profile, "chief_source": source,
        "chief_instructions": "Read the original source and continue the recorded work.",
    }


def task_data():
    return {
        "task_id": "task", "parent_id": "parent", "objective": "Check a bounded fixture",
        "write_scope": ["output"], "dependencies": [], "criteria": ["Exact fixture bytes"],
        "base": "33" * 20, "worktree": "fixture",
    }


def start_store(tmp_path, **options):
    root = tmp_path / "coordinator"
    root.mkdir(mode=0o700)
    clock = [datetime.fromisoformat(AT)]
    store = RunStore(root, "supervision-fixture", clock=lambda: clock[0])
    created = store.create({"event_id": "init", "chief_id": "main",
                            "objective": "Verify bounded supervision", **options})
    return store, clock, created


def emit(store, kind, **data):
    revision = store.status()["revision"]
    return store.apply({"event_id": f"event-{revision}", "expected_revision": revision,
                        "chief_id": "main", "kind": kind, "data": data})


def assert_notice(policy, seconds, label):
    assert policy["interval_seconds"] == seconds
    notice = policy["startup_notice"]
    assert notice["required"] is True and notice["before_substantive_delegation"] is True
    assert notice["destination"] == "current_chat" and notice["delivery"] == "UNKNOWN"
    assert notice["interval_seconds"] == seconds and label in notice["text"]
    assert notice["renew_on_interval_change"] is True
    monitor = policy["monitoring"]
    assert monitor["interval_seconds"] == seconds
    assert monitor["current_chat_updates_required"] is True
    assert monitor["notification_delivery"] == "UNKNOWN"
    assert monitor["background_scheduler"] is False and monitor["wait_proves_delivery"] is False


def test_markerless_chief_packet_keeps_the_prechange_digest():
    state = model.init(RUN, legacy_init(), AT, "11" * 16)
    packet = chief_profile.packet(state)
    assert "supervision_policy" not in state and "supervision" not in packet
    assert packet["packet_sha256"] == LEGACY_CHIEF_SHA
    assert packet["profile_sha256"] == "dbe1ebf568a8b8292c84428af528b0bf235f7a3b1a8d6498f2a334e40c1036f4"


@pytest.mark.parametrize("mode", ["chat_pro", "work"])
def test_markerless_assignment_keeps_the_prechange_digest(mode):
    state = model.init(RUN, {"chief_id": "main", "objective": "Preserve the recorded policy",
                             "protocol_version": 3}, AT, "11" * 16)
    model.new_parent(state, {"parent_id": "parent", "mode": mode, "role": "worker"}, AT)
    model.assign(state, {**task_data(), "active_wait_version": 1, "role_faq_version": 1},
                 {"at": AT, "token": "44" * 16})
    packet = model.assignment(state, "task")
    assert packet["packet_sha256"] == LEGACY_TASK_SHA[mode]
    assert "supervision" not in packet
    assert "60 seconds only" in packet["receipt_protocol"]  # Recorded historical instructions.


def test_old_init_retry_does_not_migrate_the_journal_or_bootstrap(tmp_path):
    root = tmp_path / "historical"
    root.mkdir(mode=0o700)
    event = {"revision": 1, "event_id": "init", "kind": "init", "data": legacy_init(),
             "at": AT, "token": "11" * 16, "chief_id": "main"}
    journal = {"schema": model.SCHEMA, "run_id": RUN, "events": [event],
               "sha256": digest([model.SCHEMA, RUN, [event]])}
    path = root / (RUN + ".json")
    before = (json.dumps(journal, ensure_ascii=False, sort_keys=True) + "\n").encode()
    path.write_bytes(before)
    store = RunStore(root, RUN, clock=lambda: datetime.fromisoformat(AT))
    result = store.create({"event_id": "init", "chief_id": "main",
                           "objective": "Preserve the recorded policy",
                           "chief_instructions": "Read the original source and continue the recorded work."})
    assert result["committed"] is False and result["external_attempt_once"] is False
    assert path.read_bytes() == before
    assert "supervision_policy" not in store.history()[0]["data"]
    assert store.packet(kind="chief-bootstrap")["packet_sha256"] == LEGACY_CHIEF_SHA
    assert result["supervision"]["policy_recorded"] is False
    assert result["supervision"]["startup_notice"]["delivery"] == "UNKNOWN"


def test_canonical_and_packaged_chief_policy_fit_the_actual_source_reader():
    # A packaged-only test can miss an oversized new canonical document until
    # delivery sync. Qualify both through the retained reader, not a copied limit.
    source = chief_profile.default_source()
    root = Path(__file__).resolve().parents[1]
    for path in (root / "docs/CHATGPT_CHIEF.md",
                 root / "src/agent_os/resources/docs/CHATGPT_CHIEF.md"):
        raw = path.read_bytes()
        candidate = {**source, "policy_text": raw.decode(),
                     "policy_sha256": hashlib.sha256(raw).hexdigest()}
        assert chief_profile.checked_source(candidate) == candidate


def test_new_start_declares_leaf_work_and_the_actual_eight_minute_notice(tmp_path):
    store, _clock, created = start_store(tmp_path)
    policy = created["supervision"]
    assert_notice(policy, 480, "8 minutes")
    assert policy["service_tier"] == "UNKNOWN"
    assert policy["service_tier_source"] == "default_unknown"
    delegate = policy["delegation"]
    assert delegate["required"] is True and delegate["substantive_work_owner"] == "subagents"
    assert delegate["leaf_execution_allowed"] is True
    assert delegate["recursive_delegation_required"] is False
    assert delegate["main_agent_substantive_fallback"] is False
    assert delegate["provider_behavior_enforced"] is False
    packet = store.packet(kind="chief-bootstrap")
    assert packet["supervision"] == policy
    assert store.history()[0]["data"]["supervision_policy"] == {"version": 1, "service_tier": "UNKNOWN"}
    assert not store.status()["children"]
    assert not store.status()["chief"]["generations"]["1"]["attempts"]


def test_requested_child_speed_and_ultra_reasoning_do_not_lower_the_chief_cadence(tmp_path):
    store, _clock, _created = start_store(tmp_path)
    emit(store, "parent", parent_id="parent", mode="work", role="worker")
    assert store.status()["parents"]["parent"]["requested"]["speed"] == "ultrafast"
    unobserved = store.wait(after_revision=0, parent="parent")
    assert_notice(unobserved["supervision"], 480, "8 minutes")
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"model": "GPT-6.2 Astra", "effort": "Ultra", "speed": "Standard"},
         evidence="Synthetic exact-parent observation")
    assert_notice(store.wait(after_revision=0, parent="parent")["supervision"], 480, "8 minutes")
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Ultrafast"}, evidence="Synthetic exact-parent Ultrafast observation")
    parent = store.wait(after_revision=0, parent="parent")["supervision"]
    assert_notice(parent, 180, "3 minutes")
    assert parent["service_tier_source"] == "observed_parent"
    assert_notice(store.wait(after_revision=0)["supervision"], 480, "8 minutes")


def test_explicit_standard_and_parent_floor_override_stale_or_foreign_fast_settings(tmp_path):
    store, _clock, created = start_store(
        tmp_path, supervision_policy={"version": 1, "service_tier": "ultrafast", "interval_seconds": 180})
    assert_notice(created["supervision"], 180, "3 minutes")
    emit(store, "parent", parent_id="parent", mode="work", role="worker")
    parent = store.wait(after_revision=0, parent="parent")["supervision"]
    assert_notice(parent, 480, "8 minutes")
    assert parent["service_tier"] == "UNKNOWN" and parent["interval_source"] == "current_default_floor"
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Ultrafast"}, evidence="Synthetic stale observed fast tier",
         supervision_policy={"version": 1, "service_tier": "standard"})
    policy = store.wait(after_revision=0, parent="parent")["supervision"]
    assert_notice(policy, 480, "8 minutes")
    assert policy["service_tier_source"] == "parent_configuration"
    assert policy["observed_service_tier"] == "Ultrafast"


def test_saved_half_hour_policy_survives_cold_reopen_and_packet_configure(tmp_path):
    store, clock, created = start_store(
        tmp_path, supervision_policy={"version": 1, "interval_seconds": 1800})
    assert_notice(created["supervision"], 1800, "30 minutes")
    emit(store, "parent", parent_id="parent", mode="work", role="worker")
    emit(store, "assign", **task_data())
    original = store.packet("task")
    assert_notice(original["supervision"], 1800, "30 minutes")
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Ultrafast"}, evidence="Synthetic later exact-parent change",
         supervision_policy={"version": 1, "service_tier": "ultrafast", "interval_seconds": 240})
    reopened = RunStore(store.root, store.run_id, clock=lambda: clock[0])
    assert reopened.packet("task") == original
    assert_notice(reopened.wait(after_revision=0)["supervision"], 1800, "30 minutes")
    assert_notice(reopened.wait(after_revision=0, parent="parent")["supervision"], 240, "4 minutes")


@pytest.mark.parametrize("interval", [True, 0, 179, 180, 479, 480.0, 86401])
def test_invalid_standard_wait_override_preserves_the_journal(tmp_path, interval):
    store, _clock, _created = start_store(tmp_path)
    before = store.file.read_bytes()
    with pytest.raises(GateError):
        store.wait(after_revision=0, interval_seconds=interval)
    assert store.file.read_bytes() == before


def test_transport_slices_keep_the_deadline_and_do_not_request_progress_prose(tmp_path):
    store, clock, _created = start_store(tmp_path)
    seen = store.status()["revision"]
    before = store.file.read_bytes()
    elapsed = [0.0]
    sleeps = []

    def passive_sleep(seconds):
        assert 0 < seconds <= 1
        sleeps.append(seconds)
        elapsed[0] += seconds
        clock[0] += timedelta(seconds=seconds)

    with patch("agent_os.session_orchestration.store.time.monotonic", side_effect=lambda: elapsed[0]), \
            patch("agent_os.session_orchestration.store.time.sleep", side_effect=passive_sleep):
        first = store.wait(after_revision=seen, interval_seconds=1800,
                           awaiting=["send_chief_first_message:main"])
        original_due = first["wait"]["next_check_at"]
        assert_notice(first["supervision"], 1800, "30 minutes")
        assert elapsed[0] == 45
        for _ in range(2):
            continued = store.wait(original_due, seen, awaiting=["send_chief_first_message:main"])
            assert continued["wait"]["outcome"] == "slice_elapsed"
            assert continued["wait"]["next_check_at"] == original_due
            assert continued["wait"]["continuation"] == "resume_same_deadline_without_new_scan_or_update"
            assert continued["wait"]["current_chat_update_required"] is False
            assert continued["wait"]["cycle_interval_seconds"] is None
            assert continued["wait"]["configured_next_cycle_interval_seconds"] == 480
            assert continued["supervision"]["interval_applies_to"] == "next_new_cycle"
            notice = continued["supervision"]["startup_notice"]
            assert notice["fresh_notice_required"] is False and notice["text"] is None
            assert notice["interval_seconds"] is None and notice["delivery"] == "UNKNOWN"
        assert elapsed[0] == 135 and sum(sleeps) == 135
        clock[0] = datetime.fromisoformat(original_due) + timedelta(seconds=1)
        with patch("agent_os.session_orchestration.store.time.sleep", side_effect=AssertionError("Already overdue")):
            due = store.wait(original_due, seen)
    assert due["wait"]["outcome"] == "due"
    assert due["wait"]["current_chat_update_required"] is True
    assert due["wait"]["next_check_at"] == original_due
    assert due["wait"]["notification_delivery"] == "UNKNOWN"
    assert due["supervision"]["monitoring"]["notification_delivery"] == "UNKNOWN"
    assert store.file.read_bytes() == before and not store.status()["children"]


def test_unavailable_native_children_cannot_turn_into_a_parent_only_result(run):
    chief, parent = run
    state = chief.store.status()
    lane = state["parents"]["chat-primary"]
    chief.emit("configure", parent_id="chat-primary", mode=lane["mode"], surface_ref=lane["surface_ref"],
               url=lane["url"], observed=lane["observed"], evidence="Synthetic native control unavailable",
               capabilities={**lane["capabilities"], "native_children": "unavailable"})
    before = chief.store.file.read_bytes()
    policy = chief.store.wait(after_revision=0, parent="chat-primary")["supervision"]
    assert policy["delegation"]["capability_gap"] is True
    assert policy["delegation"]["main_agent_substantive_fallback"] is False
    with pytest.raises(GateError, match="parent_native_result_required"):
        chief.emit("result", **parent.result_data("a"))
    assert chief.store.file.read_bytes() == before
    assert chief.store.status()["tasks"]["a"]["phase"] == "running"


def qualify_supervision_cli(python, root, *, source=None):
    """Exercise the same cold CLI with an explicit source or installed-only Python.

    A caller may reuse the one virtual environment created by the Microscope
    wheel qualifier. This function does not install, build or download anything.
    Every journal below is an explicit synthetic temporary input.
    """
    root = Path(root)
    root.mkdir(mode=0o700)
    home, cwd, journal_root = root / "home", root / "unrelated-cwd", root / "coordinator"
    home.mkdir(mode=0o700)
    cwd.mkdir(mode=0o700)
    (cwd / "agent_os.py").write_text("raise AssertionError('Do not import from the current directory')\n")
    env = {**os.environ, "HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTHONPATH", None)
    entry = """
import sys
def deny_external(event, arguments):
    if event in {'socket.connect', 'socket.connect_ex', 'socket.getaddrinfo',
                 'subprocess.Popen', 'os.system', 'os.posix_spawn', 'os.spawn'}:
        raise AssertionError('Unexpected external effect: ' + event)
sys.addaudithook(deny_external)
source = sys.argv.pop(1)
if source != '--installed':
    sys.path.insert(0, source)
from agent_os.cli import main
raise SystemExit(main(sys.argv[1:]))
"""

    def call(action, *args, data=None, expected=0, run_id="cli-supervision"):
        command = [str(python), "-I", "-B", "-c", entry,
                   str(source) if source is not None else "--installed",
                   "sessions", action, "--root", str(journal_root), "--run", run_id, *args]
        result = subprocess.run(command, input=json.dumps(data) if data is not None else None,
                                capture_output=True, text=True, cwd=cwd, env=env,
                                timeout=15, check=False)
        assert result.returncode == expected, (result.returncode, result.stdout, result.stderr)
        return json.loads(result.stdout if expected == 0 else result.stderr)

    created = call("init", "--input", "-", data={
        "event_id": "init", "chief_id": "main", "objective": "Verify installed supervision"})
    assert_notice(created["supervision"], 480, "8 minutes")
    assert created["supervision"]["startup_notice"]["fresh_notice_required"] is True
    packet = call("packet", "--kind", "chief-bootstrap")
    assert_notice(packet["supervision"], 480, "8 minutes")
    assert packet["supervision"]["delegation"]["main_agent_substantive_fallback"] is False
    path = journal_root / "cli-supervision.json"
    before = path.read_bytes()
    first = call("wait", "--after-revision", "0", "--interval-seconds", "1800")
    assert_notice(first["supervision"], 1800, "30 minutes")
    original_due = first["wait"]["next_check_at"]
    continued = call("wait", "--after-revision", "0", "--until", original_due)
    assert continued["wait"]["next_check_at"] == original_due
    assert continued["wait"]["cycle_interval_seconds"] is None
    assert continued["wait"]["configured_next_cycle_interval_seconds"] == 480
    assert continued["supervision"]["startup_notice"]["text"] is None
    assert continued["supervision"]["startup_notice"]["fresh_notice_required"] is False
    overdue = call("wait", "--after-revision", "1", "--until", "2000-01-01T00:00:00+00:00")
    assert overdue["wait"]["outcome"] == "due"
    assert overdue["wait"]["current_chat_update_required"] is True
    assert overdue["wait"]["notification_delivery"] == "UNKNOWN"
    assert overdue["wait"]["background_scheduler"] is False
    assert call("wait", "--after-revision", "0", "--interval-seconds", "180", expected=2)["status"] == "REFUSED"
    assert path.read_bytes() == before

    call("apply", "--input", "-", data={
        "event_id": "parent", "expected_revision": 1, "kind": "parent", "chief_id": "main",
        "data": {"parent_id": "worker", "mode": "work", "role": "worker"}})
    assert_notice(call("wait", "--after-revision", "0", "--parent", "worker")["supervision"],
                  480, "8 minutes")
    configured = call("apply", "--input", "-", data={
        "event_id": "configured", "expected_revision": 2, "kind": "configure", "chief_id": "main",
        "data": {"parent_id": "worker", "mode": "work", "surface_ref": "synthetic-surface",
                 "observed": {"speed": "Ultrafast"}, "evidence": "Synthetic installed-CLI observation"}})
    assert_notice(configured["supervision"], 180, "3 minutes")
    assert_notice(call("wait", "--after-revision", "0", "--parent", "worker")["supervision"],
                  180, "3 minutes")
    assert_notice(call("wait", "--after-revision", "0")["supervision"], 480, "8 minutes")

    longer = call("init", "--input", "-", run_id="saved-half-hour", data={
        "event_id": "init", "chief_id": "main", "objective": "Retain the selected longer cadence",
        "supervision_policy": {"version": 1, "interval_seconds": 1800}})
    assert_notice(longer["supervision"], 1800, "30 minutes")
    assert_notice(call("wait", "--after-revision", "0", run_id="saved-half-hour")["supervision"],
                  1800, "30 minutes")
    assert not list(home.iterdir())
    assert not call("status")["children"]
    return {"status": "PASS", "origin": "installed_only" if source is None else "explicit_source",
            "default_seconds": 480, "observed_parent_seconds": 180, "saved_override_seconds": 1800,
            "absolute_deadline_preserved": True, "notification_delivery": "UNKNOWN",
            "background_scheduler": False, "provider_idle_behavior": "NOT_OBSERVED",
            "external_effect_guard": "ACTIVE", "user_home_created": False}


def test_public_cli_keeps_notices_scope_and_cycle_identity(tmp_path):
    import agent_os

    source = Path(agent_os.__file__).resolve().parents[1]
    report = qualify_supervision_cli(sys.executable, tmp_path / "public-cli", source=source)
    assert report["status"] == "PASS"
