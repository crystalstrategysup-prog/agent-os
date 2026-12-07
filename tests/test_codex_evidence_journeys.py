"""Cross-process acceptance for an owner reviewing a release through the shipped CLI."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

from test_codex_launch import fixture, fixture_python_commands
from test_codex_team import batch, setup_run
from test_screen_launch import screen_fixture as screen_fixture

from agent_os import codex_launch, dispatch_gate
from agent_os.config import default_config
from agent_os.screen_launch import continue_managed, create_screen
from agent_os.session_hub import CodexRunner
from agent_os.session_orchestration import codex_team


ROOT = Path(__file__).resolve().parents[1]


def inspect(home, *args, ok=True):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(ROOT / "src"),
           "AGENTOS_USER_HOME": str(home)}
    env.pop("AGENT_OS_HOME", None)
    command = [sys.executable, "-B", "-m", "agent_os", "--home", str(home), "codex-evidence", *map(str, args)]
    observed = subprocess.run(command, env=env, cwd=home.parent, capture_output=True, text=True,
                              timeout=20, check=False)
    assert (observed.returncode == 0) == ok, (observed.stdout, observed.stderr)
    return json.loads(observed.stdout)


def declaration(tmp_path, key):
    source = tmp_path / ("private-artifact-" + key)
    source.write_text("private fixture contents, never exported")
    value = {"schema": "agentos.codex-evidence-declaration/v1", "agent": "codex",
             "attempt_id": key, "source_ref": str(source),
             "started_at": "2026-01-11T15:00:00Z", "ended_at": "2026-01-11T15:01:00Z",
             "status": "completed"}
    path = tmp_path / (key + ".json")
    path.write_text(json.dumps(value))
    return path


def test_unmanaged_parallel_declarations_are_idempotent_private_and_scoped(tmp_path):
    home = tmp_path / "selected-owner"
    missing = tmp_path / "other-owner"
    empty = inspect(missing, "report")
    assert empty["records"] == [] and "UNKNOWN" in json.dumps(empty)
    assert not missing.exists()

    docs = [declaration(tmp_path, key) for key in ("attempt-a", "attempt-b")]
    followup = json.loads(docs[1].read_text())
    followup.update(prior_attempt_id="attempt-a", rework="declared", check_status="passed", check_source_sha256="ab" * 32)
    docs[1].write_text(json.dumps(followup))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda path: inspect(home, "record", "--input", path), [*docs, docs[0]]))
    report = inspect(home, "report")
    records = report["records"]
    assert len(records) == len({item["id"] for item in records}) == 2
    assert all(item["record_kind"] == "UNMANAGED_DECLARATION" for item in records)
    [followup] = [item for item in records if item["rework"] == "declared"]
    assert followup["check"] == {"declared_status": "passed", "source_sha256": "ab" * 32}
    assert followup["acceptance"]["independent"] == "UNKNOWN"
    first = inspect(home, "report", "--limit", "1")
    assert len(first["records"]) == 1 and first["next_before"] == first["records"][0]["id"]
    last = inspect(home, "report", "--limit", "1", "--before", first["next_before"])
    assert last["next_before"] is None
    assert {first["records"][0]["id"], last["records"][0]["id"]} == {item["id"] for item in records}
    portable = inspect(home, "export")
    clean = json.dumps(portable)
    assert str(tmp_path) not in clean and "private fixture contents" not in clean
    assert "private-artifact-" not in clean
    for item in records:
        assert item["settings"]["observed"]["model"] == "UNKNOWN"
        assert item["metrics"]["tokens"] == item["metrics"]["cost"] == "UNKNOWN"
        assert item["acceptance"]["business"] == "UNKNOWN"
        selected = json.dumps(inspect(home, "show", item["id"]))
        assert any(json.loads(p.read_text())["source_ref"] in selected for p in docs)
    assert inspect(missing, "report")["records"] == [] and not missing.exists()


def test_managed_launch_visible_before_provider_create_and_after_process_exit(tmp_path, monkeypatch):
    home = tmp_path / "owner"
    monkeypatch.setenv("AGENTOS_USER_HOME", str(home))
    monkeypatch.delenv("AGENT_OS_HOME", raising=False)
    request, binary, _trace = fixture(tmp_path)
    monkeypatch.setattr(codex_launch, "_commands", fixture_python_commands)
    monkeypatch.setattr(dispatch_gate, "claim", lambda *_args, **_kwargs: None)
    config = default_config()
    config["codex"].update(executable=str(binary), default_workspace=str(tmp_path),
                           allowed_workspaces=[str(tmp_path)], launch_request=request, turn_timeout_seconds=3)
    provider_create = codex_launch.CodexLaunchProvider.create
    observed_ids = []

    def observed_create(provider, req, attempt):
        before = inspect(home, "report")["records"]
        assert len(before) == 1 and before[0]["status"] != "completed"
        observed_ids.append(before[0]["id"])
        return provider_create(provider, req, attempt)

    monkeypatch.setattr(codex_launch.CodexLaunchProvider, "create", observed_create)
    result = CodexRunner(config).create_session(request["original_goal"])
    assert result.status == "turn_completed_unaccepted"
    [record] = inspect(home, "export")["records"]
    assert observed_ids == [record["id"]]
    assert record["record_kind"] == "MANAGED_OBSERVATION" and record["status"] == "completed"
    assert record["acceptance"]["business"] == "UNKNOWN"
    # The synthetic backend supplies actual thread configuration, while its
    # completed tool turn supplies no per-turn inference setting.
    assert record["settings"]["configured"]["model"] != "UNKNOWN"
    assert record["settings"]["configured"]["effort"] == "medium"
    assert record["settings"]["observed"]["model"] == record["settings"]["observed"]["effort"] == "UNKNOWN"
    portable = json.dumps(record)
    assert request["original_goal"] not in portable and request["acceptance"][0] not in portable
    assert str(tmp_path) not in portable
    [receipt] = (home / "state/session-launch").glob("*.json")
    selected = inspect(home, "show", record["id"])
    assert str(receipt) in json.dumps(selected)


def test_team_failure_and_replay_remain_one_durable_attempt(tmp_path, monkeypatch):
    store = setup_run(tmp_path, monkeypatch)
    home = tmp_path / "private-config"
    submitted = batch(store, 1)
    submitted["data"]["jobs"][0]["acceptance"] = ["Open the original evidence in the selected fixture"]
    monkeypatch.setattr(codex_team.shutil, "which", lambda _name: None)
    outcome = codex_team.submit(store, "codex-start", submitted)
    assert outcome["status"] == "unavailable" and not outcome["dispatched"]
    original = store.file.read_bytes()
    found = inspect(home, "report")
    [record] = found["records"]
    assert record["record_kind"] == "MANAGED_OBSERVATION"
    assert record["source"]["kind"] == "codex_team" and record["status"] == "unavailable"
    assert record["task"]["criteria_count"] == 1
    assert isinstance(record["metrics"]["elapsed_ms"], int)
    assert record["metrics"]["tokens"] == "UNKNOWN"
    assert record["settings"]["observed"]["model"] == "UNKNOWN"
    assert record["settings"]["requested"]["family"] == "sol"
    local = inspect(home, "show", record["id"])
    assert local["private_source_locator"]["path"] == str(store.file)
    assert store.run_id in local["private_source_locator"]["identifiers"]
    assert not codex_team.submit(store, "codex-start", submitted)["dispatched"]
    assert store.file.read_bytes() == original
    assert inspect(home, "export")["records"] == [record]


def test_screen_first_turn_and_continuation_resolve_to_two_original_attempts(screen_fixture):
    service = screen_fixture
    first = create_screen(**service, dispatch_claim=lambda: None)
    home = service["home"]
    records = inspect(home, "export")["records"]
    assert len(records) == 1 and records[0]["status"] == "completed"
    assert records[0]["source"]["kind"] == "session_launch"
    second = continue_managed(home, first["screen"]["socket"], "Check the same unit in the synthetic result.",
                              screen_binary=service["screen_binary"], environment=service["environment"],
                              dispatch_claim=lambda *_args: None)
    assert second["work"]["status"] == "completed" and not second["work_accepted"]
    records = inspect(home, "export")["records"]
    assert len({row["id"] for row in records}) == 2
    assert {row["source"]["kind"] for row in records} == {"session_launch", "screen_continuation"}
    for row in records:
        source = inspect(home, "show", row["id"])["private_source_locator"]
        assert Path(source["path"]).is_file() and source["identifiers"]
        assert row["acceptance"]["business"] == "UNKNOWN"


def test_declaration_requires_the_actual_regular_source_in_the_selected_location(tmp_path):
    home = tmp_path / "owner"
    declaration_path = declaration(tmp_path, "attempt-a")
    original = json.loads(declaration_path.read_text())
    for name in ("absent-source", "linked-source"):
        target = tmp_path / name
        if name == "linked-source":
            target.symlink_to(original["source_ref"])
        declaration_path.write_text(json.dumps({**original, "source_ref": str(target)}))
        refused = inspect(home, "record", "--input", declaration_path, ok=False)
        assert "regular_evidence_source_required" in json.dumps(refused)
        assert inspect(home, "report")["records"] == []
    assert not home.exists()


def test_two_roots_with_equal_run_and_job_names_have_distinct_source_reports(tmp_path, monkeypatch):
    home = tmp_path / "shared-owner"
    monkeypatch.setattr(codex_team.shutil, "which", lambda _name: None)
    journals = set()
    for project in ("catalog", "checkout"):
        workspace = tmp_path / project
        workspace.mkdir()
        store = setup_run(workspace, monkeypatch)
        monkeypatch.setenv("AGENTOS_USER_HOME", str(home))
        outcome = codex_team.submit(store, "codex-start", batch(store, 1))
        assert outcome["status"] == "unavailable"
        journals.add(str(store.file))
    records = inspect(home, "report")["records"]
    assert len({item["id"] for item in records}) == 2
    locators = {inspect(home, "show", row["id"])["private_source_locator"]["path"] for row in records}
    assert locators == journals
