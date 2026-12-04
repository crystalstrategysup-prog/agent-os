#!/usr/bin/env python3
"""Local trusted-owner CLI. Credentials are private files, never command arguments."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

from .journal_core import JournalError, Limits, Store, canonical, identifier, new_key, new_request_id, no_symlink_path, private_file, write_private
from .journal_client import RemoteStore, validate_endpoint


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise JournalError("invalid_arguments")


def read_json(path, maximum):
    if path == "-":
        data = sys.stdin.buffer.read(maximum + 1)
    else:
        p = Path(path).absolute()
        no_symlink_path(p)
        with p.open("rb") as f:
            data = f.read(maximum + 1)
    if len(data) > maximum:
        raise JournalError("request_too_large", 413)
    try:
        value = json.loads(data)
    except (ValueError, UnicodeError, RecursionError):
        raise JournalError("invalid_json") from None
    canonical(value)
    return value


def credential(path):
    try:
        value = json.loads(private_file(Path(path).absolute()))
        if value.get("format") != "private-journal-credential/v1":
            raise JournalError("invalid_credential_file")
        return value
    except (ValueError, TypeError, AttributeError):
        raise JournalError("invalid_credential_file") from None


def credentials_dir(store):
    p = store.root / "credentials"
    no_symlink_path(p)
    p.mkdir(mode=0o700, exist_ok=True)
    s = p.stat()
    if not p.is_dir() or s.st_uid != os.geteuid() or s.st_mode & 0o077:
        raise JournalError("private_credentials_directory_required")
    return p


def create_local(store, args):
    owner = credential(args.creator_file)
    if owner.get("role") != "creator":
        raise JournalError("creator_credential_required", 403)
    folder = credentials_dir(store)
    if args.request_file:
        pending = Path(args.request_file).absolute()
    else:
        tag = hashlib.sha256(canonical([owner["tenant_id"], args.request_id])).hexdigest()
        pending = folder / ("request-" + tag + ".json")
    supplied_state = read_json(args.input, store.limits.max_entry_bytes) if args.input else None
    endpoint = getattr(store, "endpoint", None)
    if pending.exists():
        bundle = json.loads(private_file(pending))
        options = bundle["options"]
        if (bundle.get("format") != "private-journal-create-request/v1"
                or options.get("tenant_id") != owner["tenant_id"]
                or options.get("endpoint") != endpoint
                or (args.request_id is not None and options["request_id"] != args.request_id)
                or (args.input and options["initial_state"] != supplied_state)
                or (args.ttl_seconds is not None and options["ttl_seconds"] != args.ttl_seconds)):
            raise JournalError("local_create_request_conflict", 409)
    else:
        options = {"tenant_id": owner["tenant_id"], "request_id": args.request_id or new_request_id(),
                   "initial_state": {} if supplied_state is None else supplied_state,
                   "ttl_seconds": args.ttl_seconds, "endpoint": endpoint}
        bundle = {"format": "private-journal-create-request/v1", "options": options,
                  "worker_key": new_key(), "chief_key": new_key()}
        # Required before the first call: recover the same keys after lost response.
        write_private(pending, canonical(bundle) + b"\n")
    result = store.create(owner["tenant_id"], owner["key"], options["request_id"],
                          bundle["worker_key"], bundle["chief_key"], options["initial_state"], options["ttl_seconds"])
    result["request_file"] = str(pending)
    result["request_id"] = options["request_id"]
    if result["status"] != "active":
        return result
    paths = {}
    for role in ("worker", "chief"):
        p = folder / (result["journal_id"] + "." + role + ".json")
        doc = {"format": "private-journal-credential/v1", "role": role,
               "tenant_id": owner["tenant_id"], "journal_id": result["journal_id"],
               "key": bundle[role + "_key"]}
        if endpoint:
            doc["endpoint"] = endpoint
        write_private(p, canonical(doc) + b"\n")
        store.register_credential_file(result["journal_id"], p.name)
        paths[role + "_file"] = str(p)
    if pending.parent == folder:
        store.register_credential_file(result["journal_id"], pending.name)
    result["credentials"] = paths
    return result


def parser():
    p = Parser(prog="agentos journal", description=__doc__)
    p.add_argument("--store", help="Local owner state directory; never needed by remote friends")
    p.add_argument("--endpoint", help="HTTPS endpoint; normally supplied by the private credential file")
    p.add_argument("--client-dir", default=str(Path.home() / ".agentos-journal-client"))
    p.add_argument("--allow-local-http-test", action="store_true", help="Tests only: HTTP to literal loopback IP")
    p.add_argument("--limits-file", help="Private JSON configuration on first store creation only")
    subs = p.add_subparsers(dest="command", required=True, parser_class=Parser)
    q = subs.add_parser("admin-provision", help="Trusted local owner only")
    q.add_argument("--tenant", required=True)
    q.add_argument("--public-endpoint", help="HTTPS endpoint to include in issued creator credential")
    q = subs.add_parser("admin-active", help="Trusted local owner only")
    q.add_argument("--tenant", required=True)
    q.add_argument("--active", choices=("yes", "no"), required=True)
    subs.add_parser("gc", help="Trusted local owner only; no scheduler is installed")
    q = subs.add_parser("create")
    q.add_argument("--creator-file", required=True)
    requests = q.add_mutually_exclusive_group(required=True)
    requests.add_argument("--request-id", help="Already persisted timestamped create ID")
    requests.add_argument("--request-file", help="Private durable request bundle; create once, reuse for retries")
    q.add_argument("--input", help="Initial state JSON file or - for stdin")
    q.add_argument("--ttl-seconds", type=int)
    for name in ("append", "read", "ack", "state", "renew", "export", "delete"):
        q = subs.add_parser(name)
        q.add_argument("--credentials", required=True)
        if name == "append":
            q.add_argument("--request-id", required=True)
            q.add_argument("--input", required=True)
            q.add_argument("--expected-revision", type=int)
        if name in ("read", "ack"):
            q.add_argument("--consumer", required=True)
        if name == "read":
            q.add_argument("--after", type=int)
            q.add_argument("--limit", type=int, default=100)
            q.add_argument("--page-bytes", type=int)
        if name == "ack":
            q.add_argument("--seq", type=int, required=True)
        if name == "state":
            q.add_argument("--expected-revision", type=int, required=True)
            q.add_argument("--input", required=True)
        if name == "renew":
            q.add_argument("--seconds", type=int, required=True)
        if name == "export":
            q.add_argument("--output", required=True)
    return p


def run(args):
    route_credential = None
    if args.store:
        if args.endpoint:
            raise JournalError("choose_one_transport")
        limits = Limits(**read_json(args.limits_file, 8192)) if args.limits_file else None
        store = Store(args.store, limits)
    else:
        if args.command in ("admin-provision", "admin-active", "gc"):
            raise JournalError("local_admin_required", 403)
        if args.limits_file:
            raise JournalError("remote_limits_configuration_forbidden")
        source = args.creator_file if args.command == "create" else args.credentials
        route_credential = credential(source)
        endpoint = args.endpoint or route_credential.get("endpoint")
        endpoint = validate_endpoint(endpoint, args.allow_local_http_test)
        if route_credential.get("endpoint") and endpoint != route_credential["endpoint"].rstrip("/"):
            raise JournalError("endpoint_credential_mismatch")
        store = RemoteStore(endpoint, args.client_dir, args.allow_local_http_test)
    if args.command == "admin-provision":
        tid = identifier(args.tenant, "tenant_id")
        folder = credentials_dir(store)
        p = folder / ("tenant-" + hashlib.sha256(tid.encode()).hexdigest() + ".creator.json")
        if p.exists():
            doc = credential(p)
        else:
            doc = {"format": "private-journal-credential/v1", "role": "creator", "tenant_id": tid, "key": new_key()}
            if args.public_endpoint:
                doc["endpoint"] = validate_endpoint(args.public_endpoint)
            write_private(p, canonical(doc) + b"\n")
        result = store.provision_tenant(tid, doc["key"])
        return {**result, "creator_file": str(p)}
    if args.command == "admin-active":
        return store.set_tenant_active(args.tenant, args.active == "yes")
    if args.command == "gc":
        return store.gc()
    if args.command == "create":
        return create_local(store, args)
    cred = route_credential or credential(args.credentials)
    tid, jid, key = cred["tenant_id"], cred["journal_id"], cred["key"]
    if args.command == "append":
        return store.append(tid, jid, key, args.request_id, read_json(args.input, store.limits.max_entry_bytes), args.expected_revision)
    if args.command == "read":
        return store.read(tid, jid, key, args.consumer, args.after, args.limit, args.page_bytes)
    if args.command == "ack":
        return store.ack(tid, jid, key, args.consumer, args.seq)
    if args.command == "state":
        return store.update_state(tid, jid, key, read_json(args.input, store.limits.max_entry_bytes), args.expected_revision)
    if args.command == "renew":
        return store.renew(tid, jid, key, args.seconds)
    if args.command == "delete":
        return store.delete(tid, jid, key)
    if args.command == "export":
        result = store.export(tid, jid, key)
        write_private(Path(args.output), result.pop("data"))
        return {**result, "journal_id": jid, "output": str(Path(args.output).absolute())}
    raise JournalError("invalid_arguments")


def main(argv=None):
    try:
        value = run(parser().parse_args(argv))
        print(json.dumps({"ok": True, "result": value}, ensure_ascii=False))
        return 0
    except JournalError as e:
        print(json.dumps({"ok": False, "error": {"code": e.code, "status": e.status}}))
        return 2
    except (OSError, ValueError, KeyError, TypeError):
        print(json.dumps({"ok": False, "error": {"code": "local_input_or_storage_error", "status": 400}}))
        return 2
    except Exception:
        # Never leak provider text, credentials, filesystem details, or traceback.
        print(json.dumps({"ok": False, "error": {"code": "internal_error", "status": 500}}))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
