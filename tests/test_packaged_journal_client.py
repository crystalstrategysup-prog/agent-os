"""The shipped CLI reaches a disposable protocol fixture, never a live service."""
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.parse import parse_qs, urlsplit

import pytest

from agent_os import cli
from agent_os.config import AgentOSPaths
from agent_os.external_journal import journal_cli
from agent_os.external_journal.journal_client import RemoteStore
from agent_os.external_journal.journal_core import JournalError, Store, canonical, new_key, write_private


@pytest.fixture
def protocol_fixture(tmp_path):
    store = Store(tmp_path / "server")
    owner = {"creator_key": new_key()}
    store.provision_tenant("fixture-owner", owner["creator_key"])
    records = []
    fail_after_create = [True]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def handle_request(self):
            split = urlsplit(self.path)
            if split.path == "/redirect/v1/tenants/fixture-owner/journals/" + "a" * 32:
                self.send_response(302)
                self.send_header("Location", "/must-not-follow")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            key = self.headers.get("Authorization", "").removeprefix("Bearer ")
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
            # Test memory only; no log or artifact contains credential material.
            records.append((self.command, split.path, body))
            parts = split.path.split("/")
            try:
                assert parts[:3] == ["", "v1", "tenants"] and parts[4] == "journals"
                tenant = parts[3]
                if len(parts) == 5:
                    result = store.create(tenant, key, **body)
                    if fail_after_create and fail_after_create.pop():
                        raise JournalError("storage_unavailable", 503)
                else:
                    jid = parts[5]
                    suffix = parts[6:]
                    if suffix == ["events"]:
                        result = store.append(tenant, jid, key, **body)
                    elif len(suffix) == 2 and suffix[0] == "cursors":
                        result = store.ack(tenant, jid, key, suffix[1], body["seq"])
                    elif suffix == ["export"]:
                        result = store.export(tenant, jid, key)
                        self.send_response(200)
                        self.send_header("X-Content-SHA256", result["sha256"])
                        self.send_header("X-Journal-Revision", str(result["revision"]))
                        self.send_header("Content-Length", str(result["bytes"]))
                        self.end_headers()
                        self.wfile.write(result["data"])
                        return
                    elif self.command == "DELETE":
                        result = store.delete(tenant, jid, key)
                    else:
                        query = parse_qs(split.query)
                        result = store.read(tenant, jid, key, query["consumer_id"][0],
                                            after=int(query["after"][0]) if "after" in query else None)
                status = 200
            except JournalError as error:
                status, result = error.status, {"error": error.code}
            payload = canonical(result)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_DELETE = handle_request

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    endpoint = "http://127.0.0.1:" + str(server.server_address[1])
    yield store, owner, endpoint, records
    server.shutdown()
    server.server_close()
    worker.join(timeout=2)


def test_journal_help_and_missing_opt_in_cannot_initialize_state(tmp_path, monkeypatch, capsys):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("Journal help and missing arguments must remain effect-free")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(AgentOSPaths, "discover", forbidden)
    monkeypatch.setattr(journal_cli, "Store", forbidden)
    monkeypatch.setattr(journal_cli, "RemoteStore", forbidden)
    with pytest.raises(SystemExit) as result:
        cli.main(["journal", "--help"])
    assert result.value.code == 0
    capsys.readouterr()
    assert cli.main(["journal"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_arguments"
    assert list(tmp_path.iterdir()) == []


def test_packaged_client_reconciles_create_and_preserves_explicit_cursor(tmp_path, protocol_fixture, capsys):
    store, owner, endpoint, records = protocol_fixture
    creator = tmp_path / "creator.json"
    write_private(creator, canonical({"format": "private-journal-credential/v1", "role": "creator",
                                     "tenant_id": "fixture-owner", "key": owner["creator_key"],
                                     "endpoint": endpoint + "/v1"}))
    client_dir = tmp_path / "client"
    request_file = tmp_path / "create.json"
    prefix = ["journal", "--allow-local-http-test", "--client-dir", str(client_dir)]

    def invoke(*args, expected=0):
        assert cli.main(prefix + list(args)) == expected
        return json.loads(capsys.readouterr().out)

    args = ["create", "--creator-file", str(creator), "--request-file", str(request_file)]
    unknown = invoke(*args, expected=2)
    assert unknown["error"]["code"] == "transport_outcome_unknown"
    retained = request_file.read_bytes()
    created = invoke(*args)["result"]
    assert request_file.read_bytes() == retained
    assert records[0][2] == records[1][2]  # same durable request identity and same scoped keys
    worker, chief = (created["credentials"][role + "_file"] for role in ("worker", "chief"))
    for path in (creator, request_file, Path(worker), Path(chief)):
        assert path.stat().st_mode & 0o777 == 0o600
    payload = tmp_path / "event.json"
    payload.write_text('{"kind":"synthetic-progress","summary":"Ready for review"}')
    appended = invoke("append", "--credentials", worker, "--request-id", "synthetic-append",
                      "--input", str(payload))["result"]
    assert appended["receipt"]["seq"] == 1
    first = invoke("read", "--credentials", worker, "--consumer", "reviewer")["result"]
    second = invoke("read", "--credentials", worker, "--consumer", "reviewer")["result"]
    assert first == second and first["acknowledged_cursor"] == 0 and first["next_cursor"] == 1
    invoke("ack", "--credentials", worker, "--consumer", "reviewer", "--seq", "1")
    assert invoke("read", "--credentials", worker, "--consumer", "reviewer")["result"]["events"] == []
    exported = tmp_path / "export.json"
    assert invoke("export", "--credentials", worker, "--output", str(exported), expected=2)["error"]["code"] == "chief_required"
    assert not exported.exists()
    export = invoke("export", "--credentials", chief, "--output", str(exported))["result"]
    assert hashlib.sha256(exported.read_bytes()).hexdigest() == export["sha256"]
    assert json.loads(exported.read_bytes())["revision"] == export["revision"]
    invoke("delete", "--credentials", chief)
    assert not Path(worker).exists() and not Path(chief).exists()
    assert store.gc()["expired_journals"] == 0


def test_packaged_remote_client_refuses_redirect_without_forwarding_key(tmp_path, protocol_fixture):
    _store, owner, endpoint, records = protocol_fixture
    remote = RemoteStore(endpoint + "/redirect/v1", tmp_path / "remote", allow_local_http=True)
    before = len(records)
    with pytest.raises(JournalError) as failure:
        remote.read("fixture-owner", "a" * 32, owner["creator_key"], "synthetic")
    assert failure.value.code == "redirect_refused" and len(records) == before
