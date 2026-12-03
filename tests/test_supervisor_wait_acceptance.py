"""Exercise read-only supervision at both levels with the existing hired-parent fixture."""

from datetime import datetime, timedelta
from unittest.mock import patch

from test_session_result_cursor_acceptance import cold, parent_result, run  # noqa: F401 - pytest fixture


def instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_automatic_clock_is_600_for_all_service_tiers_and_keeps_the_deadline(run):
    chief, _ = run
    chief.emit("parent", parent_id="time-probe", mode="work", role="worker", owner_instruction={"work": True})
    ordinary = chief.store.wait(after_revision=0)
    requested = chief.store.status()["parents"]["time-probe"]["requested"]
    assert requested["speed"] == "standard"
    unobserved = chief.store.wait(after_revision=0, parent="time-probe")
    chief.emit("configure", parent_id="time-probe", mode="work", surface_ref="time-surface",
               observed={"model": "GPT-6.2 Astra", "effort": "Ultra", "speed": "Standard"},
               evidence="Read standard service with Ultra reasoning in the fixture")
    ultra_reasoning = chief.store.wait(after_revision=0, parent="time-probe")
    chief.emit("configure", parent_id="time-probe", mode="work", surface_ref="time-surface",
               observed={"model": "GPT-6.2 Sol", "effort": "Medium", "speed": "Ultrafast"},
               evidence="Read explicit Ultrafast service on the fixture surface")
    observed = chief.store.wait(after_revision=0, parent="time-probe")
    explicit = chief.store.wait(after_revision=0, ultrafast=True)
    for view, seconds in ((ordinary, 600), (unobserved, 600), (ultra_reasoning, 600),
                          (observed, 600), (explicit, 600)):
        assert view["wait"]["interval_seconds"] == seconds
        assert instant(view["wait"]["next_check_at"]) == chief.now + timedelta(seconds=seconds)

    original_check = observed["wait"]["next_check_at"]
    chief.now += timedelta(seconds=37)
    resumed = chief.store.wait(original_check, 0, parent="time-probe")
    assert resumed["wait"]["next_check_at"] == original_check
    chief.now = instant(original_check) + timedelta(seconds=2)
    current = chief.store.status()["revision"]
    with patch("agent_os.session_orchestration.store.time.sleep", side_effect=AssertionError("Already overdue")):
        late = chief.store.wait(original_check, current, parent="time-probe")
    assert late["wait"]["outcome"] == "due"
    assert late["wait"]["next_check_at"] == original_check


def test_one_named_external_prerequisite_leaves_other_ready_roles_and_incoming_results_visible(run):
    chief, parent = run
    report = parent_result(parent, "d", b"Missing fixture input.\n", missing=True)
    seen = chief.store.status()["revision"]
    until = (chief.now + timedelta(minutes=5)).isoformat()
    roadmap = "prepare_chief_helper:roadmap_coord"
    contracts = "prepare_chief_helper:contract_control"
    reviewer = "prepare_chief_helper:evidence_acceptance"
    with patch("agent_os.session_orchestration.store.time.sleep",
               side_effect=AssertionError("Other ready helpers must prevent an idle wait")):
        partial = chief.store.wait(until, seen, awaiting=[roadmap])
    assert partial["wait"]["outcome"] == "ready_work"
    assert contracts in partial["wait"]["ready_actions"] and reviewer in partial["wait"]["ready_actions"]
    assert roadmap not in partial["wait"]["ready_actions"]

    def publish_unrelated_parent(seconds):
        assert 0 < seconds <= 60
        chief.now += timedelta(seconds=1)
        assert cold(chief, "submit-result", "--input", "-", data=report)["committed"]

    with patch("agent_os.session_orchestration.store.time.sleep", side_effect=publish_unrelated_parent) as delay:
        arrived = chief.store.wait(until, seen, awaiting=[roadmap, contracts, reviewer])
    assert delay.call_count == 1
    assert arrived["wait"]["outcome"] == "unread_results"
    assert arrived["actions"][0]["result_event_id"] == "published-d"
    assert instant(arrived["wait"]["checked_at"]) < instant(arrived["wait"]["next_check_at"])


def test_parent_wait_observes_its_native_receipt_while_other_parent_and_chief_keep_their_roles(run):
    chief, parent = run
    packet = parent.store.packet("a")
    child = chief.emit(
        "child_plan", identity=packet["identity"], path="/root/acceptance-a",
        objective="Check the assigned fixture", write_scope=packet["write_scope"],
        settings={"model": "gpt-6.2-astra", "effort": "medium", "reason": "Bounded fixture check"},
    )
    original_time = chief.now
    until = original_time + timedelta(seconds=180)
    revision = chief.store.status()["revision"]

    def publish_child_receipt(seconds):
        assert 0 < seconds <= 60
        chief.now += timedelta(seconds=1)
        parent.child_read(child, "independent-child-a")

    with patch("agent_os.session_orchestration.store.time.sleep", side_effect=publish_child_receipt) as delay:
        observed = chief.store.wait(until.isoformat(), revision, parent="chat-primary")
    assert delay.call_count == 1
    assert observed["wait"]["outcome"] == "journal_changed"
    assert instant(observed["wait"]["next_check_at"]) == until
    assert instant(observed["wait"]["checked_at"]) == chief.now < until
    assert any(row.get("child_id") == child["child_id"] for row in observed["actions"])
    assert all(row.get("parent_id") != "chat-zones" for row in observed["actions"])
    assert chief.store.status()["children"][child["child_id"]]["operation"]["outcome"] == "confirmed"

    report = parent_result(parent, "d", b"Source reference not supplied.\n", missing=True)
    before_publish = chief.store.status()["revision"]
    assert cold(chief, "submit-result", "--input", "-", data=report)["committed"]
    before_wait = chief.store.file.read_bytes()
    current = chief.store.status()["revision"]
    due = (chief.now - timedelta(seconds=1)).isoformat()
    with patch("agent_os.session_orchestration.store.time.sleep",
               side_effect=AssertionError("Unread or already overdue work must be observed without sleeping")):
        chief_view = chief.store.wait(due, before_publish)
        assert chief_view["wait"]["outcome"] == "unread_results"
        assert chief_view["actions"][0]["result_event_id"] == "published-d"
        for lane in ("chat-primary", "chat-zones"):
            scoped = chief.store.wait(due, current, parent=lane)
            assert scoped["wait"]["outcome"] == "due"
            assert all(row["action"] != "handle_parent_result" for row in scoped["actions"])
            assert all(row.get("parent_id", lane) == lane for row in scoped["actions"])
    assert chief.store.file.read_bytes() == before_wait
    assert chief.store.inbox()["cursor"] == {"revision": 0, "event_id": None}
