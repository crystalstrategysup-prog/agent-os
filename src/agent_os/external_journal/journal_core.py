"""Transport-neutral private journal core. Python stdlib, Linux local filesystems.

There is no HTTP server, scheduler, automatic opt-in, or AgentOS integration here.
Every externally callable operation includes a tenant and scoped credential.
"""
from __future__ import annotations

import contextlib
import base64
import dataclasses
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import tempfile
import time
from datetime import datetime, timezone


class JournalError(Exception):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code, self.status = code, status


@dataclasses.dataclass(frozen=True)
class Limits:
    max_journal_bytes: int = 10 * 1024 * 1024
    max_entry_bytes: int = 64 * 1024
    max_page_bytes: int = 1024 * 1024
    max_journals: int = 100
    max_total_bytes: int = 256 * 1024 * 1024
    max_tenant_journals: int = 25
    max_tenant_bytes: int = 100 * 1024 * 1024
    default_ttl_seconds: int = 72 * 3600
    max_renew_seconds: int = 7 * 24 * 3600
    hard_ttl_seconds: int = 30 * 24 * 3600
    max_create_requests: int = 10000
    max_tenant_create_requests: int = 1000
    max_tenants: int = 100
    create_replay_seconds: int = 7 * 24 * 3600
    request_future_skew_seconds: int = 300

    def __post_init__(self):
        if any(type(v) is not int or v <= 0 for v in dataclasses.asdict(self).values()):
            raise JournalError("invalid_limits")
        if not self.default_ttl_seconds <= self.max_renew_seconds <= self.hard_ttl_seconds:
            raise JournalError("invalid_ttl_limits")


def canonical(value) -> bytes:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise JournalError("invalid_json") from None


def new_key() -> str:
    return secrets.token_urlsafe(32)


def new_request_id(now=None) -> str:
    """Client persists this timestamped identity before create is attempted."""
    return "c1." + str(int((time.time() if now is None else now) * 1000)) + "." + secrets.token_hex(16)


def key_digest(key: str) -> bytes:
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", key):
        raise JournalError("authentication_failed", 401)
    decoded = base64.urlsafe_b64decode(key + "=")
    if len(decoded) != 32 or base64.urlsafe_b64encode(decoded).decode().rstrip("=") != key:
        raise JournalError("authentication_failed", 401)
    return hashlib.sha256(key.encode("ascii")).digest()


def identifier(value, name="identifier") -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", value):
        raise JournalError("invalid_" + name)
    return value


def integer(value, name, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise JournalError("invalid_" + name)
    return value


def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def no_symlink_path(path: Path):
    for part in [path, *path.parents]:
        if part.is_symlink():
            raise JournalError("symlink_refused")


def private_file(path: Path, max_bytes=131072) -> bytes:
    no_symlink_path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid != os.geteuid() or s.st_mode & 0o077 or s.st_nlink != 1:
            raise JournalError("private_file_required")
        if s.st_size > max_bytes:
            raise JournalError("file_too_large", 413)
        data = os.read(fd, max_bytes + 1)
        if len(data) > max_bytes:
            raise JournalError("file_too_large", 413)
        return data
    finally:
        os.close(fd)


def write_private(path, data, expected=None):
    """Atomic private file publication; no silent overwrite and no symlinks."""
    path = Path(path).absolute()
    no_symlink_path(path)
    if path.exists():
        old = private_file(path, max_bytes=max(len(data), 131072))
        if old == data:
            return
        if expected is None or hashlib.sha256(old).hexdigest() != expected:
            raise JournalError("output_exists", 409)
    elif expected is not None:
        raise JournalError("output_changed", 409)
    fd, name = tempfile.mkstemp(prefix=".journal-write-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if expected is None:
            os.link(name, path)
        else:
            if hashlib.sha256(private_file(path, max(len(data), 131072))).hexdigest() != expected:
                raise JournalError("output_changed", 409)
            os.replace(name, path)
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(name):
            os.unlink(name)


SCHEMA = """
CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tenants(
 tenant_id TEXT PRIMARY KEY, creator_digest BLOB NOT NULL, active INTEGER NOT NULL DEFAULT 1,
 created_ms INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS journals(
 journal_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants,
 worker_digest BLOB NOT NULL, chief_digest BLOB NOT NULL,
 created_ms INTEGER NOT NULL, expires_ms INTEGER NOT NULL, hard_expires_ms INTEGER NOT NULL,
 revision INTEGER NOT NULL DEFAULT 0, last_seq INTEGER NOT NULL DEFAULT 0,
 state TEXT NOT NULL, logical_bytes INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS journals_tenant ON journals(tenant_id);
CREATE TABLE IF NOT EXISTS creations(
 tenant_id TEXT NOT NULL REFERENCES tenants, request_id TEXT NOT NULL,
 request_digest BLOB NOT NULL, journal_id TEXT NOT NULL, status TEXT NOT NULL,
 created_ms INTEGER NOT NULL, PRIMARY KEY(tenant_id, request_id));
CREATE TABLE IF NOT EXISTS events(
 journal_id TEXT NOT NULL REFERENCES journals ON DELETE CASCADE,
 seq INTEGER NOT NULL, request_id TEXT NOT NULL, body TEXT NOT NULL,
 created_ms INTEGER NOT NULL, revision INTEGER NOT NULL, logical_bytes INTEGER NOT NULL,
 PRIMARY KEY(journal_id, seq), UNIQUE(journal_id, request_id));
CREATE TABLE IF NOT EXISTS cursors(
 journal_id TEXT NOT NULL REFERENCES journals ON DELETE CASCADE,
 consumer_id TEXT NOT NULL, seq INTEGER NOT NULL, updated_ms INTEGER NOT NULL,
 logical_bytes INTEGER NOT NULL, PRIMARY KEY(journal_id, consumer_id));
CREATE TABLE IF NOT EXISTS credential_refs(
 filename TEXT PRIMARY KEY, journal_id TEXT NOT NULL, digest BLOB NOT NULL);
"""


class Store:
    """Each call owns a short SQLite transaction and a separate connection.

    provision_tenant/set_tenant_active/gc are LOCAL ADMIN ONLY. Never expose them
    anonymously in a network adapter. The HTTP edge must enforce that boundary.
    """

    def __init__(self, root, limits: Limits | None = None, clock=time.time):
        self.root = Path(os.path.abspath(os.path.expanduser(str(root))))
        self.clock = clock
        no_symlink_path(self.root)
        self.root.mkdir(mode=0o700, exist_ok=True)
        s = self.root.stat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.geteuid() or s.st_mode & 0o077:
            raise JournalError("private_store_directory_required")
        self._local_filesystem()
        self.db = self.root / "journal.sqlite3"
        try:
            fd = os.open(self.db, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        except FileExistsError:
            pass
        self._validate_db()
        c = self._connect()
        try:
            c.execute("PRAGMA journal_mode=DELETE")
            c.executescript("BEGIN IMMEDIATE;" + SCHEMA + "COMMIT;")
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT body FROM settings WHERE id=1").fetchone()
            if row:
                self.limits = Limits(**json.loads(row[0]))
                if limits is not None and self.limits != limits:
                    raise JournalError("store_limits_mismatch", 409)
            else:
                self.limits = limits or Limits()
                c.execute("INSERT INTO settings VALUES(1,?)", (canonical(dataclasses.asdict(self.limits)).decode(),))
            c.commit()
        finally:
            c.close()

    def _local_filesystem(self):
        # Qualification deliberately limited to known Linux local filesystems.
        try:
            rows = Path("/proc/self/mountinfo").read_text().splitlines()
        except OSError:
            raise JournalError("unsupported_filesystem_platform") from None
        matches = []
        for line in rows:
            left, right = line.split(" - ", 1)
            mount = left.split()[4].replace("\\040", " ").replace("\\134", "\\")
            if str(self.root) == mount or str(self.root).startswith(mount.rstrip("/") + "/"):
                matches.append((len(mount), right.split()[0]))
        if not matches or max(matches)[1] not in {"ext2", "ext3", "ext4", "xfs", "btrfs", "tmpfs", "ramfs", "overlay", "zfs"}:
            raise JournalError("local_filesystem_required")

    def _validate_db(self):
        no_symlink_path(self.db)
        s = self.db.stat()
        if not stat.S_ISREG(s.st_mode) or s.st_uid != os.geteuid() or s.st_mode & 0o077 or s.st_nlink != 1:
            raise JournalError("private_database_required")
        for suffix in ("-wal", "-shm", "-journal"):
            p = Path(str(self.db) + suffix)
            try:
                # DELETE-mode rollback journals legitimately vanish between
                # connections. One lstat snapshot avoids a false exists/is_file race.
                sidecar = p.lstat()
            except FileNotFoundError:
                continue
            if (not stat.S_ISREG(sidecar.st_mode) or sidecar.st_nlink != 1
                    or sidecar.st_uid != os.geteuid() or sidecar.st_mode & 0o077):
                raise JournalError("unsafe_database_sidecar")

    def _connect(self):
        self._validate_db()
        c = sqlite3.connect(self.db, timeout=5, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA synchronous=FULL")
        c.execute("PRAGMA busy_timeout=5000")
        return c

    @contextlib.contextmanager
    def _tx(self, write=False):
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield c
            c.commit()
        except sqlite3.Error as e:
            c.rollback()
            code = "busy" if "locked" in str(e).lower() or "busy" in str(e).lower() else "storage_error"
            raise JournalError(code, 503) from None
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def _now(self):
        return int(self.clock() * 1000)

    def _create_request_time(self, request_id):
        if not isinstance(request_id, str):
            raise JournalError("invalid_create_request_id")
        match = re.fullmatch(r"c1\.(0|[1-9][0-9]{0,15})\.([0-9a-f]{32})", request_id)
        if not match:
            raise JournalError("invalid_create_request_id")
        timestamp, now = int(match[1]), self._now()
        if timestamp > now + self.limits.request_future_skew_seconds * 1000:
            raise JournalError("request_from_future")
        if timestamp + self.limits.create_replay_seconds * 1000 <= now:
            raise JournalError("create_request_expired", 410)
        return timestamp

    def _body(self, value, object_only=False):
        if object_only and not isinstance(value, dict):
            raise JournalError("state_must_be_object")
        b = canonical(value)
        if len(b) > self.limits.max_entry_bytes:
            raise JournalError("entry_too_large", 413)
        return b

    def _tenant(self, c, tenant_id, creator_key):
        digest = key_digest(creator_key)
        row = c.execute("SELECT * FROM tenants WHERE tenant_id=? AND active=1", (tenant_id,)).fetchone()
        if row is None or not hmac.compare_digest(row["creator_digest"], digest):
            raise JournalError("authentication_failed", 401)
        return row

    def _auth(self, c, tenant_id, journal_id, key, chief=False, allow_expired=False):
        digest = key_digest(key)
        row = c.execute("SELECT j.* FROM journals j JOIN tenants t USING(tenant_id) "
                        "WHERE j.tenant_id=? AND j.journal_id=? AND t.active=1", (tenant_id, journal_id)).fetchone()
        if row is None:
            raise JournalError("authentication_failed", 401)
        is_chief = hmac.compare_digest(row["chief_digest"], digest)
        if not is_chief and not hmac.compare_digest(row["worker_digest"], digest):
            raise JournalError("authentication_failed", 401)
        if chief and not is_chief:
            raise JournalError("chief_required", 403)
        if not allow_expired and self._now() >= row["expires_ms"]:
            raise JournalError("journal_expired", 410)
        return row

    def _quota(self, c, tenant_id, old_bytes, new_bytes, adding=False):
        if new_bytes > self.limits.max_journal_bytes:
            raise JournalError("journal_quota_exceeded", 413)
        total = c.execute("SELECT COUNT(*),COALESCE(SUM(logical_bytes),0) FROM journals").fetchone()
        own = c.execute("SELECT COUNT(*),COALESCE(SUM(logical_bytes),0) FROM journals WHERE tenant_id=?", (tenant_id,)).fetchone()
        if adding and (total[0] >= self.limits.max_journals or own[0] >= self.limits.max_tenant_journals):
            raise JournalError("journal_count_exceeded", 409)
        delta = new_bytes - old_bytes
        if total[1] + delta > self.limits.max_total_bytes or own[1] + delta > self.limits.max_tenant_bytes:
            raise JournalError("aggregate_quota_exceeded", 413)

    @staticmethod
    def _info(row):
        return {"tenant_id": row["tenant_id"], "journal_id": row["journal_id"],
                "revision": row["revision"], "last_seq": row["last_seq"],
                "created_at": utc(row["created_ms"]), "expires_at": utc(row["expires_ms"]),
                "hard_expires_at": utc(row["hard_expires_ms"]), "logical_bytes": row["logical_bytes"]}

    def provision_tenant(self, tenant_id, creator_key):
        identifier(tenant_id, "tenant_id")
        digest = key_digest(creator_key)
        with self._tx(True) as c:
            if c.execute("SELECT 1 FROM tenants WHERE tenant_id=?", (tenant_id,)).fetchone():
                raise JournalError("tenant_exists", 409)
            if c.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] >= self.limits.max_tenants:
                raise JournalError("tenant_capacity", 409)
            c.execute("INSERT INTO tenants VALUES(?,?,1,?)", (tenant_id, digest, self._now()))
        return {"tenant_id": tenant_id, "status": "provisioned"}

    def set_tenant_active(self, tenant_id, active):
        if type(active) is not bool:
            raise JournalError("invalid_active")
        with self._tx(True) as c:
            if c.execute("UPDATE tenants SET active=? WHERE tenant_id=?", (int(active), tenant_id)).rowcount != 1:
                raise JournalError("tenant_not_found", 404)
        return {"tenant_id": tenant_id, "active": active}

    def create(self, tenant_id, creator_key, request_id, worker_key, chief_key,
               initial_state=None, ttl_seconds=None):
        """Client durably saves keys/request before this call. Never returns keys."""
        self._create_request_time(request_id)
        wd, cd = key_digest(worker_key), key_digest(chief_key)
        if hmac.compare_digest(wd, cd) or hmac.compare_digest(wd, key_digest(creator_key)) or hmac.compare_digest(cd, key_digest(creator_key)):
            raise JournalError("distinct_keys_required")
        ttl = self.limits.default_ttl_seconds if ttl_seconds is None else integer(ttl_seconds, "ttl_seconds", 1, self.limits.max_renew_seconds)
        state = self._body({} if initial_state is None else initial_state, True)
        request = canonical({"state": json.loads(state), "ttl_seconds": ttl, "worker_digest": wd.hex(), "chief_digest": cd.hex()})
        rd = hashlib.sha256(request).digest()
        with self._tx(True) as c:
            self._tenant(c, tenant_id, creator_key)
            request_time = self._create_request_time(request_id)
            prior = c.execute("SELECT * FROM creations WHERE tenant_id=? AND request_id=?", (tenant_id, request_id)).fetchone()
            if prior:
                if not hmac.compare_digest(prior["request_digest"], rd):
                    raise JournalError("idempotency_conflict", 409)
                row = c.execute("SELECT * FROM journals WHERE journal_id=?", (prior["journal_id"],)).fetchone()
                status = prior["status"] if row is None else ("expired" if self._now() >= row["expires_ms"] else "active")
                return {"journal_id": prior["journal_id"], "tenant_id": tenant_id, "replayed": True,
                        "status": status, "expires_at": utc(row["expires_ms"]) if row else None}
            if c.execute("SELECT COUNT(*) FROM creations").fetchone()[0] >= self.limits.max_create_requests:
                raise JournalError("create_request_capacity", 409)
            if c.execute("SELECT COUNT(*) FROM creations WHERE tenant_id=?", (tenant_id,)).fetchone()[0] >= self.limits.max_tenant_create_requests:
                raise JournalError("tenant_create_request_capacity", 409)
            self._quota(c, tenant_id, 0, len(state), True)
            now, jid = self._now(), secrets.token_hex(16)
            expiry, hard = now + ttl * 1000, now + self.limits.hard_ttl_seconds * 1000
            c.execute("INSERT INTO journals VALUES(?,?,?,?,?,?,?,0,0,?,?)",
                      (jid, tenant_id, wd, cd, now, expiry, hard, state.decode(), len(state)))
            c.execute("INSERT INTO creations VALUES(?,?,?,?,?,?)", (tenant_id, request_id, rd, jid, "active", request_time))
            return {"journal_id": jid, "tenant_id": tenant_id, "replayed": False, "status": "active", "expires_at": utc(expiry)}

    def append(self, tenant_id, journal_id, key, request_id, body, expected_revision=None):
        identifier(request_id, "request_id")
        body_b = self._body(body)
        if expected_revision is not None:
            integer(expected_revision, "expected_revision")
        with self._tx(True) as c:
            row = self._auth(c, tenant_id, journal_id, key)
            previous = c.execute("SELECT * FROM events WHERE journal_id=? AND request_id=?", (journal_id, request_id)).fetchone()
            if previous:
                if previous["body"].encode() != body_b:
                    raise JournalError("idempotency_conflict", 409)
                return {"receipt": self._event_receipt(journal_id, previous), "replayed": True}
            if expected_revision is not None and expected_revision != row["revision"]:
                raise JournalError("revision_conflict", 409)
            seq, rev, now = row["last_seq"] + 1, row["revision"] + 1, self._now()
            event = {"seq": seq, "request_id": request_id, "body": body, "created_at": utc(now), "revision": rev}
            size = len(canonical(event))
            self._quota(c, tenant_id, row["logical_bytes"], row["logical_bytes"] + size)
            c.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?)", (journal_id, seq, request_id, body_b.decode(), now, rev, size))
            c.execute("UPDATE journals SET last_seq=?,revision=?,logical_bytes=logical_bytes+? WHERE journal_id=?", (seq, rev, size, journal_id))
            return {"receipt": {"journal_id": journal_id, "seq": seq, "revision": rev, "created_at": utc(now)}, "replayed": False}

    @staticmethod
    def _event_receipt(journal_id, row):
        return {"journal_id": journal_id, "seq": row["seq"], "revision": row["revision"], "created_at": utc(row["created_ms"])}

    @staticmethod
    def _event(row):
        return {"seq": row["seq"], "request_id": row["request_id"], "body": json.loads(row["body"]),
                "created_at": utc(row["created_ms"]), "revision": row["revision"]}

    def read(self, tenant_id, journal_id, key, consumer_id, after=None, limit=100, page_bytes=None):
        identifier(consumer_id, "consumer_id")
        integer(limit, "limit", 1, 1000)
        budget = self.limits.max_page_bytes if page_bytes is None else integer(page_bytes, "page_bytes", 1, self.limits.max_page_bytes)
        with self._tx() as c:
            row = self._auth(c, tenant_id, journal_id, key)
            cr = c.execute("SELECT seq FROM cursors WHERE journal_id=? AND consumer_id=?", (journal_id, consumer_id)).fetchone()
            acknowledged = cr[0] if cr else 0
            start = acknowledged if after is None else integer(after, "after")
            if start > row["last_seq"]:
                raise JournalError("cursor_ahead")
            result = {**self._info(row), "state": json.loads(row["state"]), "consumer_id": consumer_id,
                      "acknowledged_cursor": acknowledged, "after": start, "next_cursor": start, "has_more": start < row["last_seq"], "events": []}
            if len(canonical(result)) > budget:
                raise JournalError("page_too_small", 413)
            base_bytes = len(canonical(result))
            event_bytes = 0
            initial_more = len(canonical(result["has_more"]))
            for item in c.execute("SELECT * FROM events WHERE journal_id=? AND seq>? ORDER BY seq LIMIT ?", (journal_id, start, limit)):
                candidate = self._event(item)
                size = len(canonical(candidate))
                count_after = len(result["events"]) + 1
                more = item["seq"] < row["last_seq"]
                projected = (base_bytes + event_bytes + size + count_after - 1
                             + len(str(item["seq"])) - len(str(start))
                             + len(canonical(more)) - initial_more)
                if projected > budget:
                    if not result["events"]:
                        raise JournalError("page_too_small", 413)
                    break
                result["events"].append(candidate)
                event_bytes += size
                result["next_cursor"], result["has_more"] = item["seq"], more
            return result

    def ack(self, tenant_id, journal_id, key, consumer_id, seq):
        identifier(consumer_id, "consumer_id")
        integer(seq, "seq")
        with self._tx(True) as c:
            row = self._auth(c, tenant_id, journal_id, key)
            if seq > row["last_seq"]:
                raise JournalError("cursor_ahead")
            prior = c.execute("SELECT * FROM cursors WHERE journal_id=? AND consumer_id=?", (journal_id, consumer_id)).fetchone()
            if prior and seq < prior["seq"]:
                raise JournalError("cursor_regression", 409)
            if prior and seq == prior["seq"]:
                return {"consumer_id": consumer_id, "cursor": seq, "replayed": True}
            now = self._now()
            size = len(canonical({"consumer_id": consumer_id, "seq": seq, "updated_at": utc(now)}))
            delta = size - (prior["logical_bytes"] if prior else 0)
            self._quota(c, tenant_id, row["logical_bytes"], row["logical_bytes"] + delta)
            c.execute("INSERT INTO cursors VALUES(?,?,?,?,?) ON CONFLICT(journal_id,consumer_id) DO UPDATE SET seq=excluded.seq,updated_ms=excluded.updated_ms,logical_bytes=excluded.logical_bytes", (journal_id, consumer_id, seq, now, size))
            c.execute("UPDATE journals SET logical_bytes=logical_bytes+? WHERE journal_id=?", (delta, journal_id))
            return {"consumer_id": consumer_id, "cursor": seq, "replayed": False}

    def update_state(self, tenant_id, journal_id, chief_key, state, expected_revision):
        integer(expected_revision, "expected_revision")
        body = self._body(state, True)
        with self._tx(True) as c:
            row = self._auth(c, tenant_id, journal_id, chief_key, chief=True)
            if expected_revision != row["revision"]:
                raise JournalError("revision_conflict", 409)
            delta = len(body) - len(row["state"].encode())
            self._quota(c, tenant_id, row["logical_bytes"], row["logical_bytes"] + delta)
            c.execute("UPDATE journals SET state=?,revision=revision+1,logical_bytes=logical_bytes+? WHERE journal_id=?", (body.decode(), delta, journal_id))
            return {"journal_id": journal_id, "revision": row["revision"] + 1, "expires_at": utc(row["expires_ms"])}

    def renew(self, tenant_id, journal_id, chief_key, ttl_seconds):
        integer(ttl_seconds, "ttl_seconds", 1, self.limits.max_renew_seconds)
        with self._tx(True) as c:
            row = self._auth(c, tenant_id, journal_id, chief_key, chief=True)
            expiry = min(self._now() + ttl_seconds * 1000, row["hard_expires_ms"])
            if expiry <= row["expires_ms"]:
                raise JournalError("renewal_must_extend")
            c.execute("UPDATE journals SET expires_ms=? WHERE journal_id=?", (expiry, journal_id))
            return {"journal_id": journal_id, "expires_at": utc(expiry), "hard_expires_at": utc(row["hard_expires_ms"])}

    def export(self, tenant_id, journal_id, chief_key):
        with self._tx() as c:
            row = self._auth(c, tenant_id, journal_id, chief_key, chief=True)
            fields = {"format": "private-journal-export/v1", **self._info(row),
                      "state": json.loads(row["state"]), "events": None, "cursors": None}
            # Preserve canonical JSON bytes without retaining every decoded event.
            # Authentication, metadata and both ordered arrays share this snapshot.
            output = io.BytesIO()
            output.write(b"{")
            for index, name in enumerate(sorted(fields)):
                if index:
                    output.write(b",")
                output.write(canonical(name) + b":")
                if name == "events":
                    items = (self._event(e) for e in c.execute(
                        "SELECT * FROM events WHERE journal_id=? ORDER BY seq", (journal_id,)))
                elif name == "cursors":
                    items = ({"consumer_id": r["consumer_id"], "seq": r["seq"],
                              "updated_at": utc(r["updated_ms"])} for r in c.execute(
                        "SELECT * FROM cursors WHERE journal_id=? ORDER BY consumer_id", (journal_id,)))
                else:
                    output.write(canonical(fields[name]))
                    continue
                output.write(b"[")
                for item_index, item in enumerate(items):
                    if item_index:
                        output.write(b",")
                    output.write(canonical(item))
                output.write(b"]")
            output.write(b"}\n")
            data = output.getvalue()
            return {"data": data, "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data), "revision": row["revision"]}

    def delete(self, tenant_id, journal_id, chief_key):
        with self._tx(True) as c:
            self._auth(c, tenant_id, journal_id, chief_key, chief=True, allow_expired=True)
            c.execute("UPDATE creations SET status='deleted' WHERE journal_id=?", (journal_id,))
            c.execute("DELETE FROM journals WHERE journal_id=?", (journal_id,))
        return {"journal_id": journal_id, "status": "deleted", "credential_cleanup": self._cleanup_credentials()}

    def register_credential_file(self, journal_id, filename):
        """Local CLI only. Register exact private managed files for later cleanup."""
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,200}\.json", filename):
            raise JournalError("invalid_credential_filename")
        data = private_file(self.root / "credentials" / filename)
        with self._tx(True) as c:
            if not c.execute("SELECT 1 FROM journals WHERE journal_id=?", (journal_id,)).fetchone():
                raise JournalError("journal_not_found", 404)
            c.execute("INSERT INTO credential_refs VALUES(?,?,?) ON CONFLICT(filename) DO UPDATE SET journal_id=excluded.journal_id,digest=excluded.digest", (filename, journal_id, hashlib.sha256(data).digest()))

    def _cleanup_credentials(self):
        # Delete only our registered names whose current bytes still match.
        with self._tx() as c:
            rows = list(c.execute("SELECT r.* FROM credential_refs r LEFT JOIN journals j USING(journal_id) WHERE j.journal_id IS NULL"))
        cleaned, pending = 0, 0
        for row in rows:
            p = self.root / "credentials" / row["filename"]
            try:
                data = private_file(p)
                if not hmac.compare_digest(hashlib.sha256(data).digest(), row["digest"]):
                    pending += 1
                    continue
                p.unlink()
            except FileNotFoundError:
                pass
            except (JournalError, OSError):
                pending += 1
                continue
            with self._tx(True) as c:
                c.execute("DELETE FROM credential_refs WHERE filename=? AND digest=?", (row["filename"], row["digest"]))
            cleaned += 1
        return {"removed_refs": cleaned, "pending_refs": pending}

    def gc(self):
        """Local admin cleanup. No network scheduler or automatic GC is installed."""
        with self._tx(True) as c:
            ids = [r[0] for r in c.execute("SELECT journal_id FROM journals WHERE expires_ms<=?", (self._now(),))]
            for jid in ids:
                c.execute("UPDATE creations SET status='expired' WHERE journal_id=?", (jid,))
                c.execute("DELETE FROM journals WHERE journal_id=?", (jid,))
            expired_requests = c.execute("DELETE FROM creations WHERE created_ms<=?", (self._now() - self.limits.create_replay_seconds * 1000,)).rowcount
        return {"expired_journals": len(ids), "expired_create_requests": expired_requests,
                "credential_cleanup": self._cleanup_credentials()}
