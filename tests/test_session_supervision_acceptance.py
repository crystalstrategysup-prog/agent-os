"""Independent quiet supervision boundaries and fixed historical packet wires.

Golden packet hashes were captured from isolated published rc2077 source,
b70418e and the accepted c90164e source export before quiet-mode changes.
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
HISTORICAL_PACKETS = {
    "rc2077": {
        "run_id": "rc2077-policy-fixture",
        "journal": "d337e9bfe1c09ba470dd43bdd0a3eeea436542735aec4d221b10a001ca180d4c",
        "chief": "c0fb30fcd46fbe15b0ec70f4de56e07bf19aa36cf6610201e24b6563abeb4ad1",
        "task": "4a09fb1ab207e593decc20491f62c2a758380d4cee94b49a0a8efa2ce56e1817",
    },
    "c901": {
        "run_id": "c901-policy-fixture",
        "journal": "43add00dbbaabc36d1020f53edc377c59e3be8e01581750bd4e3bcc43238d116",
        "chief": "9b77c3ddd7c4399069bff21a8cc26b50bd939ec62706dcbe3056fefb5a1a43b8",
        "task": "9561fc3b7cf9d289355608f106e7ed77c864d61f2adf0faa201afdc40b0c1994",
    },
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
    assert policy["mode"] == "quiet"
    assert policy["version"] == 3
    assert policy["timing"] in {"auto", "fixed"}
    assert policy["service_tier_affects_interval"] is False
    assert policy["automatic_min_interval_seconds"] == 600
    assert policy["interval_seconds"] == seconds
    notice = policy["startup_notice"]
    assert notice["required"] is True and notice["before_substantive_delegation"] is True
    assert notice["destination"] == "current_chat" and notice["delivery"] == "UNKNOWN"
    assert notice["interval_seconds"] == seconds and label in notice["text"]
    assert "quiet" in notice["text"].casefold()
    assert notice["applicability"] == "session_start_or_explicit_policy_change"
    assert notice["renew_on_interval_change"] is False
    assert notice["renew_on_explicit_policy_change"] is True
    assert notice["repeat_on_automatic_adaptation"] is False
    monitor = policy["monitoring"]
    assert monitor["interval_seconds"] == seconds
    assert monitor["checks_required"] is True
    assert monitor["current_chat_updates_required"] is False
    assert monitor["routine_chat_updates"] is False
    assert set(monitor["notification_reasons_allowed"]) == {
        "completion", "material_blocker", "owner_decision"}
    assert monitor["notification_delivery"] == "UNKNOWN"
    assert monitor["background_scheduler"] is False and monitor["wait_proves_delivery"] is False


def historical_journal(revision):
    """Reconstruct fixed input wires; never derive the expected packet from new code."""
    init_data = legacy_init()
    parent_data = {"parent_id": "parent", "mode": "work", "role": "worker"}
    assign_data = {**task_data(), "active_wait_version": 1, "role_faq_version": 1}
    if revision == "rc2077":
        init_data["chief_source"]["package_version"] = "0.8.0rc2077"
    else:
        assert revision == "c901"
        init_data["supervision_policy"] = {"version": 1, "service_tier": "ultrafast"}
        parent_data["supervision_policy"] = {
            "version": 1, "service_tier": "ultrafast", "interval_seconds": 240}
        assign_data["active_wait_version"] = 2
    rows = [("init", init_data, "11" * 16), ("parent", parent_data, "22" * 16),
            ("assign", assign_data, "44" * 16)]
    events = [{"revision": i, "event_id": kind, "kind": kind, "data": data,
               "at": AT, "token": token, "chief_id": "main"}
              for i, (kind, data, token) in enumerate(rows, start=1)]
    run_id = HISTORICAL_PACKETS[revision]["run_id"]
    checksum = digest(["agentos.chatgpt-run/v1", run_id, events])
    assert checksum == HISTORICAL_PACKETS[revision]["journal"]
    return {"schema": "agentos.chatgpt-run/v1", "run_id": run_id, "events": events,
            "sha256": checksum}


@pytest.mark.parametrize("revision", ["rc2077", "c901"])
def test_prior_journals_preserve_packets_while_live_supervision_is_quiet(tmp_path, revision):
    root = tmp_path / "historical"
    root.mkdir(mode=0o700)
    wire = historical_journal(revision)
    path = root / (wire["run_id"] + ".json")
    before = (json.dumps(wire, ensure_ascii=False, sort_keys=True) + "\n").encode()
    path.write_bytes(before)
    store = RunStore(root, wire["run_id"], clock=lambda: datetime.fromisoformat(AT))
    assert store.status()["revision"] == 3
    chief = store.packet(kind="chief-bootstrap")
    task = store.packet("task")
    assert chief["packet_sha256"] == HISTORICAL_PACKETS[revision]["chief"]
    assert task["packet_sha256"] == HISTORICAL_PACKETS[revision]["task"]
    assert_notice(store.wait(after_revision=0)["supervision"], 600, "10 minutes")
    assert_notice(store.wait(after_revision=0, parent="parent")["supervision"],
                  240 if revision == "c901" else 600,
                  "4 minutes" if revision == "c901" else "10 minutes")
    if revision == "c901":
        # Historical instructions stay frozen; they do not define the live default.
        assert chief["supervision"]["interval_seconds"] == 180
        assert task["supervision"]["interval_seconds"] == 240
        assert task["supervision"]["monitoring"]["current_chat_updates_required"] is True
    else:
        assert "supervision" not in chief and "supervision" not in task
    assert path.read_bytes() == before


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


def test_new_start_declares_leaf_work_and_quiet_auto_at_least_ten_minutes(tmp_path):
    store, _clock, created = start_store(tmp_path)
    policy = created["supervision"]
    assert_notice(policy, 600, "10 minutes")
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
    assert store.history()[0]["data"]["supervision_policy"] == {"version": 3, "mode": "quiet"}
    assert not store.status()["children"]
    assert not store.status()["chief"]["generations"]["1"]["attempts"]


def test_all_service_tiers_and_compatibility_flag_keep_the_same_auto_default(tmp_path):
    store, _clock, _created = start_store(tmp_path)
    emit(store, "parent", parent_id="parent", mode="work", role="worker", owner_instruction={"work": True})
    assert store.status()["parents"]["parent"]["requested"]["speed"] == "standard"
    unobserved = store.wait(after_revision=0, parent="parent")
    assert_notice(unobserved["supervision"], 600, "10 minutes")
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"model": "GPT-6.2 Astra", "effort": "Ultra", "speed": "Standard"},
         evidence="Synthetic exact-parent observation")
    assert_notice(store.wait(after_revision=0, parent="parent")["supervision"], 600, "10 minutes")
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Ultrafast"}, evidence="Synthetic exact-parent Ultrafast observation")
    parent = store.wait(after_revision=0, parent="parent")["supervision"]
    assert_notice(parent, 600, "10 minutes")
    assert parent["service_tier_source"] == "observed_parent"
    assert_notice(store.wait(after_revision=0)["supervision"], 600, "10 minutes")
    explicit_speed = store.wait(after_revision=0, ultrafast=True)["supervision"]
    assert_notice(explicit_speed, 600, "10 minutes")
    assert explicit_speed["service_tier"] == "ultrafast"


def test_explicit_user_interval_is_inherited_and_parent_override_wins_without_a_tier_floor(tmp_path):
    store, _clock, created = start_store(
        tmp_path, supervision_policy={"version": 2, "mode": "quiet", "interval_seconds": 180})
    assert_notice(created["supervision"], 180, "3 minutes")
    emit(store, "parent", parent_id="parent", mode="work", role="worker", owner_instruction={"work": True})
    parent = store.wait(after_revision=0, parent="parent")["supervision"]
    assert_notice(parent, 180, "3 minutes")
    assert parent["service_tier"] == "UNKNOWN"
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Ultrafast"}, evidence="Synthetic stale observed fast tier",
         supervision_policy={"version": 2, "mode": "quiet", "interval_seconds": 60})
    policy = store.wait(after_revision=0, parent="parent")["supervision"]
    assert_notice(policy, 60, "1 minute")
    assert policy["observed_service_tier"] == "Ultrafast"
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Standard"}, evidence="Synthetic later ordinary service")
    assert_notice(store.wait(after_revision=0, parent="parent")["supervision"], 60, "1 minute")
    assert_notice(store.wait(after_revision=0)["supervision"], 180, "3 minutes")
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Standard"}, evidence="Synthetic explicit return of this parent to AUTO",
         supervision_policy={"version": 2, "mode": "quiet"})
    restored = store.wait(after_revision=0, parent="parent")["supervision"]
    assert_notice(restored, 600, "10 minutes")
    assert restored["timing"] == "auto"
    assert_notice(store.wait(after_revision=0)["supervision"], 180, "3 minutes")


def test_saved_half_hour_policy_survives_cold_reopen_and_packet_configure(tmp_path):
    store, clock, created = start_store(
        tmp_path, supervision_policy={"version": 2, "mode": "quiet", "interval_seconds": 1800})
    assert_notice(created["supervision"], 1800, "30 minutes")
    emit(store, "parent", parent_id="parent", mode="work", role="worker", owner_instruction={"work": True})
    emit(store, "assign", **task_data())
    original = store.packet("task")
    assert_notice(original["supervision"], 1800, "30 minutes")
    emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
         observed={"speed": "Ultrafast"}, evidence="Synthetic later exact-parent change",
         supervision_policy={"version": 2, "mode": "quiet", "interval_seconds": 240})
    reopened = RunStore(store.root, store.run_id, clock=lambda: clock[0])
    assert reopened.packet("task") == original
    assert_notice(reopened.wait(after_revision=0)["supervision"], 1800, "30 minutes")
    assert_notice(reopened.wait(after_revision=0, parent="parent")["supervision"], 240, "4 minutes")


@pytest.mark.parametrize("interval", [True, False, 0, -1, 600.0, 86401, "180"])
def test_invalid_numeric_wait_override_preserves_the_journal(tmp_path, interval):
    store, _clock, _created = start_store(tmp_path)
    before = store.file.read_bytes()
    with pytest.raises(GateError):
        store.wait(after_revision=0, interval_seconds=interval)
    assert store.file.read_bytes() == before


def test_only_quiet_mode_is_accepted_for_new_policy_records(tmp_path):
    store, _clock, _created = start_store(tmp_path)
    emit(store, "parent", parent_id="parent", mode="work", role="worker", owner_instruction={"work": True})
    before = store.file.read_bytes()
    with pytest.raises(GateError):
        emit(store, "configure", parent_id="parent", mode="work", surface_ref="surface",
             observed={"speed": "Standard"}, evidence="Synthetic unsupported mode request",
             supervision_policy={"version": 2, "mode": "slow"})
    assert store.file.read_bytes() == before


@pytest.mark.parametrize("interval", [1, 60, 180, 479, 1800, 86400])
def test_user_override_can_be_shorter_than_auto_and_never_changes_saved_policy(tmp_path, interval):
    store, _clock, _created = start_store(
        tmp_path, supervision_policy={"version": 2, "mode": "quiet", "interval_seconds": 1800})
    before = store.file.read_bytes()
    result = store.wait(after_revision=0, interval_seconds=interval)
    assert result["supervision"]["mode"] == "quiet"
    assert result["supervision"]["interval_seconds"] == interval
    assert result["supervision"]["timing"] == "fixed"
    assert result["wait"]["cycle_interval_seconds"] == interval
    assert datetime.fromisoformat(result["wait"]["next_check_at"]) == (
        datetime.fromisoformat(AT) + timedelta(seconds=interval))
    assert result["wait"]["current_chat_update_required"] is False
    assert_notice(store.wait(after_revision=0)["supervision"], 1800, "30 minutes")
    assert store.file.read_bytes() == before


def test_transport_slices_keep_the_deadline_and_do_not_request_progress_prose(tmp_path):
    store, clock, _created = start_store(tmp_path)
    emit(store, "parent", parent_id="parent", mode="work", role="worker", owner_instruction={"work": True})
    emit(store, "assign", **task_data())
    seen = store.status()["revision"]
    before = store.file.read_bytes()
    full = store.next()
    elapsed = [0.0]
    sleeps = []

    def assert_compact(result):
        assert result["wait"]["outcome"] == "slice_elapsed"
        assert result["terminal"] is False and result["continuation_required"] is True
        assert result["phase"] == "active"
        assert result["actions"] == [] and result["actions_omitted"] is True
        assert result["current_live_child_count"] == "UNKNOWN"
        assert not any(key in result for key in ("roadmap", "lanes", "chief_adoption", "tasks"))
        policy = result["supervision"]
        assert policy["mode"] == "quiet"
        assert "delegation" not in policy and "monitoring" not in policy
        notice = policy["startup_notice"]
        assert notice["text"] is None and notice["fresh_notice_required"] is False
        assert notice["action"] == "retain_original_cycle_notice"
        assert notice["delivery"] == "UNKNOWN"
        assert result["wait"]["current_chat_update_required"] is False
        assert len(json.dumps(result)) < len(json.dumps(full)) / 2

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
        assert_compact(first)
        assert first["supervision"]["interval_seconds"] == 1800
        assert first["supervision"]["timing"] == "fixed"
        assert first["wait"]["cycle_interval_seconds"] == 1800
        assert elapsed[0] == 45
        for _ in range(2):
            continued = store.wait(original_due, seen, awaiting=["send_chief_first_message:main"])
            assert_compact(continued)
            assert continued["wait"]["next_check_at"] == original_due
            assert continued["wait"]["continuation"] == "resume_same_deadline_without_new_scan_or_update"
            assert continued["wait"]["current_chat_update_required"] is False
            assert continued["wait"]["cycle_interval_seconds"] is None
            assert continued["wait"]["configured_next_cycle_interval_seconds"] == 600
            assert continued["supervision"]["interval_applies_to"] == "next_new_cycle"
            notice = continued["supervision"]["startup_notice"]
            assert notice["fresh_notice_required"] is False and notice["text"] is None
            assert notice.get("interval_seconds") is None and notice["delivery"] == "UNKNOWN"
        assert elapsed[0] == 135 and sum(sleeps) == 135
        clock[0] = datetime.fromisoformat(original_due) + timedelta(seconds=1)
        with patch("agent_os.session_orchestration.store.time.sleep", side_effect=AssertionError("Already overdue")):
            due = store.wait(original_due, seen)
    assert due["wait"]["outcome"] == "due"
    assert due["wait"]["current_chat_update_required"] is False
    assert "update_current_chat" not in due["wait"]["continuation"]
    assert due["wait"]["next_check_at"] == original_due
    assert due["wait"]["notification_delivery"] == "UNKNOWN"
    assert due["supervision"]["monitoring"]["notification_delivery"] == "UNKNOWN"
    assert "roadmap" in due and "delegation" in due["supervision"]
    assert due.get("actions_omitted") is not True
    assert store.file.read_bytes() == before and not store.status()["children"]
    assert store.status()["tasks"]["task"]["phase"] == "planned"


def test_auto_adaptation_requires_complete_local_running_evidence_and_fixed_values_win(run):
    chief, parent = run

    def view(lane="chat-zones", interval=None):
        before = chief.store.file.read_bytes()
        result = chief.store.wait(after_revision=0, parent=lane, interval_seconds=interval)
        assert chief.store.file.read_bytes() == before
        assert result["wait"]["current_chat_update_required"] is False
        assert result["wait"]["notification_delivery"] == "UNKNOWN"
        return result

    def spawn(task, label, write_scope=None):
        packet = chief.store.packet(task)
        return chief.emit(
            "child_plan", identity=packet["identity"], path="/root/quiet-" + label,
            objective="Perform only the assigned synthetic task",
            write_scope=packet["write_scope"] if write_scope is None else write_scope,
            settings={"model": "gpt-6.2-astra", "effort": "medium",
                      "reason": "Bounded independent supervision fixture"})

    # A running parent assignment alone proves no running native execution.
    initial = view()["supervision"]
    assert initial["interval_seconds"] == 600 and initial["timing"] == "auto"
    foreign = spawn("a", "foreign")
    parent.child_read(foreign, "quiet-foreign")
    assert view()["supervision"]["interval_seconds"] == 600
    chief.emit("child_control", child_id=foreign["child_id"], owner_id="chat-primary",
               action="followup_task", instruction="Continue only the original fixture scope")

    own = spawn("d", "own")
    assert view()["supervision"]["interval_seconds"] == 600
    binding = {"child_id": own["child_id"], "operation_id": own["event_id"],
               "outcome": "confirmed", "provider_id": "native-quiet-own"}
    chief.emit("child_readback", **binding, activity="UNKNOWN",
               evidence="Synthetic native identity confirmed, current activity not observed")
    assert view()["supervision"]["interval_seconds"] == 600
    seen = chief.store.status()["revision"]
    chief.emit("child_readback", **binding, activity="running",
               evidence="Synthetic assigned native child is recorded running")
    arrival = chief.store.wait(after_revision=seen, parent="chat-zones")
    assert arrival["wait"]["outcome"] == "journal_changed"
    assert arrival["wait"]["current_chat_update_required"] is False
    adaptive = view()
    assert adaptive["supervision"]["interval_seconds"] == 600
    assert adaptive["supervision"]["timing"] == "auto"
    assert adaptive["supervision"]["adaptive_basis"] is None
    assert adaptive["supervision"]["startup_notice"]["fresh_notice_required"] is not True
    assert adaptive["supervision"]["startup_notice"]["notice_key"] == initial["startup_notice"]["notice_key"]
    # The other parent has a planned task and an uncertain operation. Neither
    # its running child nor its uncertainty substitutes for this parent's state.
    assert view("chat-primary")["supervision"]["interval_seconds"] == 600
    assert view(None)["supervision"]["interval_seconds"] == 600
    for fixed in (180, 1800):
        explicit = view(interval=fixed)["supervision"]
        assert explicit["interval_seconds"] == fixed and explicit["timing"] == "fixed"

    # Even with one confirmed running worker, an additional original uncertain
    # operation in this same scope prevents the relaxed automatic interval.
    spawn("d", "unresolved", write_scope=[])
    assert view()["supervision"]["interval_seconds"] == 600
    for fixed in (180, 1800):
        assert view(interval=fixed)["supervision"]["interval_seconds"] == fixed


def test_real_task_deadline_wakes_before_auto_without_replacing_the_cycle_deadline(tmp_path):
    store, clock, _created = start_store(tmp_path)
    emit(store, "parent", parent_id="parent", mode="work", role="worker", owner_instruction={"work": True})
    real_deadline = clock[0] + timedelta(seconds=20)
    emit(store, "assign", **task_data(), deadline=real_deadline.isoformat())
    seen = store.status()["revision"]
    before = store.file.read_bytes()
    elapsed = [0.0]

    def passive_sleep(seconds):
        assert 0 < seconds <= 1
        elapsed[0] += seconds
        clock[0] += timedelta(seconds=seconds)

    with patch("agent_os.session_orchestration.store.time.monotonic", side_effect=lambda: elapsed[0]), \
            patch("agent_os.session_orchestration.store.time.sleep", side_effect=passive_sleep):
        result = store.wait(after_revision=seen, awaiting=["send_chief_first_message:main"])
    assert result["wait"]["outcome"] == "time_boundary"
    assert datetime.fromisoformat(result["wait"]["checked_at"]) == real_deadline
    assert datetime.fromisoformat(result["wait"]["next_check_at"]) == (
        datetime.fromisoformat(AT) + timedelta(seconds=600))
    assert elapsed[0] == 20
    assert result["wait"]["notification_delivery"] == "UNKNOWN"
    assert store.file.read_bytes() == before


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
    assert_notice(created["supervision"], 600, "10 minutes")
    assert created["supervision"]["startup_notice"]["fresh_notice_required"] is True
    packet = call("packet", "--kind", "chief-bootstrap")
    assert_notice(packet["supervision"], 600, "10 minutes")
    assert packet["supervision"]["delegation"]["main_agent_substantive_fallback"] is False
    path = journal_root / "cli-supervision.json"
    before = path.read_bytes()
    first = call("wait", "--after-revision", "0", "--interval-seconds", "1800")
    assert_notice(first["supervision"], 1800, "30 minutes")
    original_due = first["wait"]["next_check_at"]
    continued = call("wait", "--after-revision", "0", "--until", original_due)
    assert continued["wait"]["next_check_at"] == original_due
    assert continued["wait"]["cycle_interval_seconds"] is None
    assert continued["wait"]["configured_next_cycle_interval_seconds"] == 600
    assert continued["supervision"]["startup_notice"]["text"] is None
    assert continued["supervision"]["startup_notice"]["fresh_notice_required"] is False
    overdue = call("wait", "--after-revision", "1", "--until", "2000-01-01T00:00:00+00:00")
    assert overdue["wait"]["outcome"] == "due"
    assert overdue["wait"]["current_chat_update_required"] is False
    assert overdue["wait"]["notification_delivery"] == "UNKNOWN"
    assert overdue["wait"]["background_scheduler"] is False
    assert_notice(call("wait", "--after-revision", "0", "--interval-seconds", "180")["supervision"],
                  180, "3 minutes")
    assert_notice(call("wait", "--after-revision", "0", "--ultrafast")["supervision"], 600, "10 minutes")
    assert call("wait", "--after-revision", "0", "--interval-seconds", "0", expected=2)["status"] == "REFUSED"
    assert path.read_bytes() == before

    call("apply", "--input", "-", data={
        "event_id": "parent", "expected_revision": 1, "kind": "parent", "chief_id": "main",
        "data": {"parent_id": "worker", "mode": "work", "role": "worker", "owner_instruction": {"work": True}}})
    assert_notice(call("wait", "--after-revision", "0", "--parent", "worker")["supervision"],
                  600, "10 minutes")
    configured = call("apply", "--input", "-", data={
        "event_id": "configured", "expected_revision": 2, "kind": "configure", "chief_id": "main",
        "data": {"parent_id": "worker", "mode": "work", "surface_ref": "synthetic-surface",
                 "observed": {"speed": "Ultrafast"}, "evidence": "Synthetic installed-CLI observation"}})
    assert_notice(configured["supervision"], 600, "10 minutes")
    assert_notice(call("wait", "--after-revision", "0", "--parent", "worker")["supervision"],
                  600, "10 minutes")
    assert_notice(call("wait", "--after-revision", "0")["supervision"], 600, "10 minutes")
    fixed = call("apply", "--input", "-", data={
        "event_id": "fixed", "expected_revision": 3, "kind": "configure", "chief_id": "main",
        "data": {"parent_id": "worker", "mode": "work", "surface_ref": "synthetic-surface",
                 "observed": {"speed": "Standard"}, "evidence": "Synthetic ordinary service with user interval",
                 "supervision_policy": {"version": 2, "mode": "quiet", "interval_seconds": 180}}})
    assert_notice(fixed["supervision"], 180, "3 minutes")
    assert_notice(call("wait", "--after-revision", "0", "--parent", "worker")["supervision"],
                  180, "3 minutes")
    assert_notice(call("wait", "--after-revision", "0")["supervision"], 600, "10 minutes")

    longer = call("init", "--input", "-", run_id="saved-half-hour", data={
        "event_id": "init", "chief_id": "main", "objective": "Retain the selected longer cadence",
        "supervision_policy": {"version": 2, "mode": "quiet", "interval_seconds": 1800}})
    assert_notice(longer["supervision"], 1800, "30 minutes")
    assert_notice(call("wait", "--after-revision", "0", run_id="saved-half-hour")["supervision"],
                  1800, "30 minutes")
    for revision in ("rc2077", "c901"):
        wire = historical_journal(revision)
        historical_path = journal_root / (wire["run_id"] + ".json")
        historical_bytes = (json.dumps(wire, sort_keys=True) + "\n").encode()
        with historical_path.open("xb") as stream:
            stream.write(historical_bytes)
        assert call("status", run_id=wire["run_id"])["revision"] == 3
        chief_packet = call("packet", "--kind", "chief-bootstrap", run_id=wire["run_id"])
        task_packet = call("packet", "--task", "task", run_id=wire["run_id"])
        assert chief_packet["packet_sha256"] == HISTORICAL_PACKETS[revision]["chief"]
        assert task_packet["packet_sha256"] == HISTORICAL_PACKETS[revision]["task"]
        assert historical_path.read_bytes() == historical_bytes
    assert not list(home.iterdir())
    assert not call("status")["children"]
    return {"status": "PASS", "origin": "installed_only" if source is None else "explicit_source",
            "mode": "quiet", "default_seconds": 600, "observed_parent_seconds": 600,
            "explicit_short_interval_seconds": 180, "saved_override_seconds": 1800,
            "periodic_current_chat_updates": False,
            "historical_packet_replay": {"rc2077": "PASS", "c901": "PASS"},
            "absolute_deadline_preserved": True, "notification_delivery": "UNKNOWN",
            "background_scheduler": False, "provider_idle_behavior": "NOT_OBSERVED",
            "external_effect_guard": "ACTIVE", "user_home_created": False}


def test_public_cli_keeps_notices_scope_and_cycle_identity(tmp_path):
    import agent_os

    source = Path(agent_os.__file__).resolve().parents[1]
    report = qualify_supervision_cli(sys.executable, tmp_path / "public-cli", source=source)
    assert report["status"] == "PASS"
