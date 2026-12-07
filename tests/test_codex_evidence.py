"""Failure boundaries for the derived Codex report. No live provider or network."""
import json
import sqlite3
from pathlib import Path

import pytest
from test_session_launch import Provider, request

from agent_os import codex_evidence as ev
from agent_os.safeio import GateError, digest, read_json
from agent_os.session_launch import LaunchError, LaunchJournal, launch


def direct(tmp_path):
    req = request(tmp_path)
    req["executor"]["provider"] = "codex-app-server-stdio"
    journal = LaunchJournal(tmp_path / "overlay", req["launch_id"])
    return req, journal


def test_refused_capture_before_provider_and_after_effect_warning(tmp_path, monkeypatch):
    req, journal = direct(tmp_path)
    provider = Provider()
    original = ev.begin

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("private details")

    monkeypatch.setattr(ev, "begin", broken)
    with pytest.raises(LaunchError, match="codex_evidence_begin_unavailable"):
        launch(req, provider, journal=journal, dispatch_claim=lambda: None, clock=lambda: 100)
    assert provider.trace == []
    monkeypatch.setattr(ev, "begin", original)
    monkeypatch.setattr(ev, "finish_launch", broken)
    result = launch(req, provider, journal=journal, dispatch_claim=lambda: None, clock=lambda: 100)
    assert result["work"]["status"] == "completed"
    assert result["codex_evidence"]["status"] == "EVIDENCE_UPDATE_UNAVAILABLE"
    row, = ev.report(journal.home)["records"]
    assert row["status"] == "incomplete" and row["id"] == result["codex_evidence"]["id"]
    canonical = read_json(journal.path)
    assert canonical["work"]["status"] == "completed" and canonical["attempt_id"] == result["attempt_id"]
    with pytest.raises(LaunchError, match="previous_launch_requires_reconciliation"):
        launch(req, provider, journal=journal, dispatch_claim=lambda: None, clock=lambda: 100)
    assert provider.trace.count("dispatch") == 1


def test_execution_crash_preserves_open_attempt(tmp_path):
    req, journal = direct(tmp_path)

    class Crash(Provider):
        def create(self, req, attempt):
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        launch(req, Crash(), journal=journal, dispatch_claim=lambda: None, clock=lambda: 100)
    row, = ev.report(journal.home)["records"]
    assert row["status"] == "incomplete" and row["ended_at"] == ev.UNKNOWN
    assert read_json(journal.path)["phase"] == "CREATING"


def test_conflicting_terminal_observation_cannot_replace_first(tmp_path):
    locator = tmp_path / "source"
    row = ev.begin(tmp_path, "session_launch", ["one", "a"], locator, {}, context={"work": {"planning": 1}})
    ev.finish(tmp_path, row, status="failed", checkpoint=digest("original"))
    stored = ev.show(tmp_path, row["id"])
    ev.finish(tmp_path, row, status="failed", checkpoint=digest("original"))
    with pytest.raises(GateError, match="terminal_checkpoint_conflict"):
        ev.finish(tmp_path, row, status="completed", checkpoint=digest("second"))
    assert ev.show(tmp_path, row["id"]) == stored


@pytest.mark.parametrize("bad", ["unknown-field", "model", "stage", "status"])
def test_corrupted_payload_never_becomes_portable_public_json(tmp_path, bad):
    row = ev.begin(tmp_path, "codex_team", ["run", "job", "attempt"], tmp_path / "canonical", {})
    private = "should never reach an exported view"
    if bad == "model":
        row["settings"]["observed"]["model"] = private
    else:
        row["source_stage" if bad == "stage" else bad] = private
    with ev.database(tmp_path, write=True) as db, db:
        db.execute("UPDATE attempts SET payload=?", (json.dumps(row),))
    with pytest.raises(GateError, match="invalid_stored_evidence"):
        ev.report(tmp_path, portable=True)


def test_directory_permissions_and_symlink_exclusion(tmp_path):
    home = tmp_path / "one"
    home.mkdir()
    foreign = tmp_path / "other"
    foreign.mkdir()
    (home / "state").symlink_to(foreign, target_is_directory=True)
    with pytest.raises(GateError, match="symlink"):
        ev.begin(home, "codex_team", ["opaque"], Path("/unused"), {})
    assert list(foreign.iterdir()) == []
