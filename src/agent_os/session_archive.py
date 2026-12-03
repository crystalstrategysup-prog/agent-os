"""Bounded checkpoint ZIPs and their owner-private POSIX archive store."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import struct
import sys
import tempfile
import unicodedata
import zipfile
import zlib
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .handoff_store import encoded, scan_secrets, sync_directory
from .safeio import GateError, _parse_json

BUDGET = 10_000_000_000
FREE_MARGIN = 256 * 1024**2
MAX_EXPANDED = 128 * 1024**2
MAX_FILE = 64 * 1024**2
MAX_ARCHIVE = 160 * 1024**2
MAX_DIRECTORY = 2 * 1024**2
MAX_MANIFEST = 1024**2
MAX_FILES = 2048
SLUG = r"[a-z0-9][a-z0-9_-]{0,63}"
HEX = r"[0-9a-f]{64}"
IDS = ("project", "run_id", "checkpoint")
NOTES = ("objective", "status", "source", "evidence", "owners", "next_steps")
MARKER = "ARCHIVE.json"
FORMAT = "agentos.session-archive/v1"


class ArchiveError(GateError):
    """Invalid input, store identity, capacity or content."""


def check(condition, message):
    if not condition:
        raise ArchiveError(message)


def _path(path, *, directory=False):
    path = Path(path).absolute()
    check(path.resolve(strict=True) == path, "canonical path without symlinks required")
    if directory:
        check(path.is_dir(), "directory required")
    return path


def _regular(path, limit):
    path = _path(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        st = os.fstat(stream.fileno())
        check(stat.S_ISREG(st.st_mode) and st.st_size <= limit, "regular bounded file required")
        data = stream.read(limit + 1)
        check(len(data) == st.st_size and len(data) <= limit, "input size changed")
        return data


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(data):
    try:
        return _parse_json(data)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ArchiveError("invalid JSON") from exc


def _metadata(value):
    check(isinstance(value, dict) and set(value) == set(IDS + NOTES), "invalid checkpoint fields")
    for key in IDS:
        check(isinstance(value[key], str) and re.fullmatch(SLUG, value[key]), f"invalid {key}")
    for key in NOTES:
        note = value[key]
        check(isinstance(note, str) and 0 < len(note.strip()) <= 4096 and len(note) <= 4096
              and all(c in "\n\t" or c.isprintable() for c in note), f"invalid {key}")
    return value


def _intro(meta):
    lines = [f"# {meta['project']} / {meta['run_id']} / {meta['checkpoint']}"]
    for key in NOTES:
        lines.extend(("", "## " + key.replace("_", " ").capitalize(), "", meta[key]))
    return ("\n".join(lines) + "\n").encode()


def _files(names):
    check(isinstance(names, list) and 0 < len(names) <= MAX_FILES, "select 1–2048 explicit files")
    tree = {}
    for name in names:
        check(isinstance(name, str) and 0 < len(name.encode()) <= 240
              and name == unicodedata.normalize("NFC", name), "invalid selected name")
        parts = name.split("/")
        check(len(parts) <= 24, "too many path components")
        current = tree
        for part in parts:
            check(part and part not in (".", "..") and not part.endswith((" ", "."))
                  and all(c.isalnum() or c in " ._+-@" for c in part), "unsafe member path")
            folded = part.casefold()
            check(folded not in (".git", ".ssh", ".gnupg") and
                  not re.fullmatch(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", folded),
                  "reserved member name")
            original, current = current.setdefault(folded, (part, {}))
            check(original == part and "" not in current, "member path collision")
        check(not current, "duplicate or conflicting member")
        current[""] = True


def _zipinfo(name):
    info = zipfile.ZipInfo(name)
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o600) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


def _bounded_zip(stream):
    # Bound central-directory memory *before* constructing Python's ZipInfo list.
    end = stream.seek(0, 2)
    check(22 <= end <= MAX_ARCHIVE, "archive size limit")
    stream.seek(-22, 2)
    sig, disk, start, local_count, count, size, offset, comment = struct.unpack(
        "<4s4H2LH", stream.read(22))
    check(sig == b"PK\x05\x06" and disk == start == comment == 0 and local_count == count
          and 3 <= count <= MAX_FILES + 2 and size <= MAX_DIRECTORY and offset + size == end - 22,
          "invalid or oversized ZIP central directory")
    # Count the actual records too. A forged EOCD count alone does not bound ZipFile's allocations.
    stream.seek(offset)
    central = stream.read(size)
    pos = 0
    for _ in range(count):
        check(central[pos:pos + 4] == b"PK\x01\x02" and pos + 46 <= size, "invalid central entry")
        name, extra, note = struct.unpack_from("<3H", central, pos + 28)
        check(0 < name <= 256 and extra == note == 0, "unsupported ZIP extension")
        pos += 46 + name
    check(pos == size, "ZIP entry count mismatch")
    stream.seek(0)


def _member(z, name):
    # Fixed-size reads also bound inflater output for dishonest size declarations.
    with z.open(name) as stream:
        chunks = iter(lambda: stream.read(64 * 1024), b"")
        return b"".join(chunks)


def _read_format(z):
    infos = z.infolist()
    names = [i.filename for i in infos]
    check(len(names) == len(set(names)) and {"MANIFEST.json", "INTRODUCTION.md"} <= set(names),
          "missing or duplicate checkpoint member")
    check(sum(i.file_size for i in infos) <= MAX_EXPANDED, "expanded archive limit")
    for info in infos:
        check(info.orig_filename == info.filename and info.file_size <= MAX_FILE
              and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
              and info.flag_bits & ~0x800 == 0 and info.external_attr >> 16 == stat.S_IFREG | 0o600,
              "unsupported member type, permissions or encoding")
    check(z.getinfo("MANIFEST.json").file_size <= MAX_MANIFEST, "manifest too large")
    manifest = _json(_member(z, "MANIFEST.json"))
    check(isinstance(manifest, dict) and set(manifest) == {"schema", "metadata", "files", "intro_sha256"}
          and manifest["schema"] == FORMAT, "invalid archive manifest")
    meta = _metadata(manifest["metadata"])
    files = manifest["files"]
    check(isinstance(files, dict), "manifest inventory required")
    _files(list(files))
    check(set(names) == {"INTRODUCTION.md", "MANIFEST.json", *("files/" + n for n in files)},
          "manifest and members differ")
    intro = _intro(meta)
    check(z.getinfo("INTRODUCTION.md").file_size == len(intro)
          and _member(z, "INTRODUCTION.md") == intro and _sha(intro) == manifest["intro_sha256"],
          "introduction differs from checkpoint")
    for name, row in files.items():
        check(isinstance(row, dict) and set(row) == {"size", "sha256"}
              and type(row["size"]) is int and row["size"] == z.getinfo("files/" + name).file_size
              and isinstance(row["sha256"], str) and re.fullmatch(HEX, row["sha256"]),
              "invalid member inventory")
    return manifest


@contextmanager
def _format_reader(stream):
    try:
        _bounded_zip(stream)
        with zipfile.ZipFile(stream) as z:
            yield z
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError) as exc:
        raise ArchiveError("invalid ZIP stream") from exc


def _write_file(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verify_stream(stream, expected, dest=None):
    check(isinstance(expected, str) and re.fullmatch(HEX, expected), "sender SHA-256 required")
    check(os.fstat(stream.fileno()).st_size <= MAX_ARCHIVE, "archive size limit")
    stream.seek(0)
    check(hashlib.file_digest(stream, "sha256").hexdigest() == expected, "archive SHA-256 mismatch")
    with _format_reader(stream) as z:
        manifest = _read_format(z)
        for info in z.infolist():
            data = _member(z, info)
            check(len(data) == info.file_size, "member length mismatch")
            digest = _sha(data)
            if info.filename.startswith("files/"):
                row = manifest["files"][info.filename[6:]]
                check(digest == row["sha256"], "member SHA-256 mismatch")
            scan_secrets(data)
            if dest is not None:
                target = dest / info.filename
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                _write_file(target, data)
                check(_digest_file(target) == digest, "restored file readback mismatch")
    if dest is not None:
        for parent, _, _ in os.walk(dest, topdown=False):
            sync_directory(Path(parent))
    return manifest


@contextmanager
def _archive_stream(path):
    path = _path(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        check(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "regular archive required")
        yield stream


def pack(source: Path, files: list[str], metadata: dict, output: Path) -> dict:
    """Package explicit files under one source; never walk a checkout."""
    source = _path(source, directory=True)
    _metadata(metadata)
    _files(files)
    output = Path(output).absolute()
    _path(output.parent, directory=True)
    _outside_store(output)
    check(not os.path.lexists(output), "output already exists")
    intro = _intro(metadata)
    scan_secrets(intro)
    total = len(intro)
    inventory = {}
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".pack-") as stage:
        archive = Path(stage) / "checkpoint.zip"
        with archive.open("xb") as out:
            os.fchmod(out.fileno(), 0o600)
            with zipfile.ZipFile(out, "w", allowZip64=False) as z:
                z.writestr(_zipinfo("INTRODUCTION.md"), intro)
                for name in sorted(files):
                    path = source / name
                    check(path.lstat().st_nlink == 1, "hard-linked inputs require an explicit snapshot")
                    data = _regular(path, min(MAX_FILE, MAX_EXPANDED - total))
                    scan_secrets(data)
                    total += len(data)
                    z.writestr(_zipinfo("files/" + name), data)
                    inventory[name] = {"size": len(data), "sha256": _sha(data)}
                manifest = encoded({"schema": FORMAT, "metadata": metadata, "files": inventory,
                                    "intro_sha256": _sha(intro)})
                check(total + len(manifest) <= MAX_EXPANDED and len(manifest) <= MAX_MANIFEST,
                      "expanded archive limit")
                z.writestr(_zipinfo("MANIFEST.json"), manifest)
            out.flush()
            os.fsync(out.fileno())
        digest = _digest_file(archive)
        result = verify(archive, digest)
        os.link(archive, output)
        sync_directory(output.parent)
    return result


def verify(archive: Path, sha256: str) -> dict:
    with _archive_stream(archive) as stream:
        manifest = _verify_stream(stream, sha256)
        return {**manifest["metadata"], "sha256": sha256, "files": len(manifest["files"]),
                "bytes": os.fstat(stream.fileno()).st_size}


def restore(archive: Path, destination: Path, sha256: str) -> dict:
    """Publish read-back-verified files in an absent or empty work directory."""
    dest = Path(destination).absolute()
    _path(dest.parent, directory=True)
    _outside_store(dest)
    check(dest.name not in ("", ".", "..") and not dest.is_symlink(), "unsafe restore destination")
    if dest.exists():
        check(_path(dest, directory=True) == dest and not any(dest.iterdir()), "destination must be empty")
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".restore-") as stage:
        work = Path(stage) / "verified"
        work.mkdir(mode=0o700)
        with _archive_stream(archive) as stream:
            manifest = _verify_stream(stream, sha256, work)
        with _lock(dest.parent, True):
            if dest.exists():
                with _lock(dest, True):
                    check(not any(dest.iterdir()), "destination must be empty")
                    moved = []
                    try:
                        for name in ("files", "MANIFEST.json", "INTRODUCTION.md"):
                            os.rename(work / name, dest / name)
                            moved.append(name)
                        sync_directory(dest)
                    except OSError:
                        for name in reversed(moved):
                            os.rename(dest / name, work / name)
                        raise
            else:
                check(not dest.is_symlink(), "unsafe restore destination")
                os.rename(work, dest)
            sync_directory(dest.parent)
    return {**manifest["metadata"], "sha256": sha256, "files": len(manifest["files"]),
            "status_readback": "RESTORED_AND_VERIFIED"}


def _outside_store(path):
    for parent in path.parents:
        marker = parent / MARKER
        if not marker.is_file() or marker.is_symlink() or marker.stat().st_size > 4096:
            continue
        try:
            value = _json(_regular(marker, 4096))
        except ValueError:
            continue
        check(not isinstance(value, dict) or value.get("schema") != FORMAT,
              "use ingest for writes beneath an archive store")


def _linux_mounts():
    table = Path("/proc/self/mountinfo")
    if not table.exists():
        return set()
    mounts = set()
    with table.open(encoding="utf-8", errors="surrogateescape") as src:
        for line in src:
            field = line.split(" ", 5)[4]
            mounts.add(Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), field)))
    return mounts


def _store_identity(root, mount, volume_uuid):
    st = root.stat()
    check(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o700,
          "store requires an owned mode-0700 directory")
    check((mount is None) == (volume_uuid is None), "mount and volume UUID required together")
    mounts = _linux_mounts()
    check(not any(root in point.parents for point in mounts), "nested archive mount refused")
    identity = {"schema": FORMAT, "budget_bytes": BUDGET, "root_inode": st.st_ino}
    if mount is None:
        return {**identity, "device": st.st_dev, "mount": None, "volume_uuid": None}
    mount = _path(mount, directory=True)
    check(isinstance(volume_uuid, str)
          and re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", volume_uuid),
          "invalid filesystem UUID")
    check(root.parent == mount and mount in mounts and mount.stat().st_dev == st.st_dev,
          "dedicated root on exact mount required")
    node = Path("/dev/disk/by-uuid") / volume_uuid
    block = node.stat()
    check(stat.S_ISBLK(block.st_mode) and block.st_rdev == st.st_dev, "mounted volume UUID mismatch")
    return {**identity, "mount": str(mount), "volume_uuid": volume_uuid}


@contextmanager
def _lock(root, exclusive):
    check(os.name == "posix", "durable receiver requires POSIX")
    import fcntl

    root = _path(root, directory=True)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        check(os.path.samestat(os.fstat(fd), root.stat()), "archive root changed")
        yield root
    finally:
        os.close(fd)


def _binding(root):
    marker = _json(_regular(root / MARKER, 4096))
    check(isinstance(marker, dict) and {"mount", "volume_uuid"} <= set(marker), "invalid store marker")
    actual = _store_identity(root, marker["mount"], marker["volume_uuid"])
    check(marker == actual, "archive root identity mismatch")
    return actual


def _replace(path, content):
    if path.exists():
        previous = _regular(path, MAX_DIRECTORY * 8)
        if previous == content:
            return
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".index-")
    try:
        with os.fdopen(fd, "wb") as dst:
            dst.write(content)
            dst.flush()
            os.fsync(dst.fileno())
        os.replace(name, path)
        sync_directory(path.parent)
    finally:
        Path(name).unlink(missing_ok=True)


def init_store(root: Path, *, mount: Path | None = None, volume_uuid: str | None = None) -> dict:
    with _lock(root, True) as root:
        _outside_store(root)
        identity = _store_identity(root, mount, volume_uuid)
        if (root / MARKER).exists():
            check(_binding(root) == identity, "store already bound elsewhere")
        else:
            check(not any(root.iterdir()), "initialization requires an empty private directory")
            _replace(root / MARKER, encoded(identity))
        return _reindex(root, _inventory(root), verify_all=False)


def _inventory(root):
    dev = root.stat().st_dev
    size = 0
    archives = {}
    held = set()
    for directory, dirs, files in os.walk(root, onerror=_raise):
        parent = Path(directory)
        for name in dirs + files:
            path = parent / name
            st = path.lstat()
            rel = path.relative_to(root)
            check(st.st_dev == dev and (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)),
                  "unexpected mount, link or special file in store")
            if rel.parts[0].startswith(".stage-") or name.startswith(".index-"):
                held.add(rel.parts[0] if rel.parts[0].startswith(".stage-") else rel.as_posix())
            if stat.S_ISREG(st.st_mode):
                size += st.st_size
            if len(rel.parts) == 4 and rel.parts[0] == "objects" and name.endswith(".zip"):
                _, project, run_id, filename = rel.parts
                checkpoint, sep, digest = filename[:-4].rpartition("--")
                check(all(re.fullmatch(SLUG, x) for x in (project, run_id, checkpoint))
                      and sep and re.fullmatch(HEX, digest) and stat.S_ISREG(st.st_mode)
                      and st.st_size <= MAX_ARCHIVE, "invalid canonical object")
                key = (project, run_id, checkpoint)
                check(key not in archives, "conflicting checkpoint objects require review")
                archives[key] = (rel, digest, st.st_size, st.st_mtime_ns)
    return size, archives, sorted(held)


def _raise(exc):
    raise exc


def _room(root, used, peak, inodes=8):
    check(used + peak <= BUDGET, "logical archive budget exceeded")
    fs = os.statvfs(root)
    check(fs.f_bavail * fs.f_frsize >= FREE_MARGIN + peak and
          (fs.f_files == 0 or fs.f_favail >= inodes), "insufficient filesystem headroom")


def _received_at(nanoseconds):
    return datetime.fromtimestamp(nanoseconds // 1_000_000_000, UTC).isoformat().replace("+00:00", "Z")


def _recent(archives):
    return sorted(archives.items(), key=lambda item: (-item[1][3], item[0]))


def _index_pages(archives):
    projects = {}
    for (project, run, checkpoint), (rel, digest, size, arrived) in _recent(archives):
        projects.setdefault(project, {}).setdefault(run, []).append(
            f"- {_received_at(arrived)} · [{checkpoint}]({rel.name}) · {size} bytes · SHA-256 `{digest}`")
    pages = {}
    top = ["# Session checkpoint archive", "", "10 GB logical budget (10,000,000,000 bytes).",
           "Open a project, then a run. Each ZIP starts with INTRODUCTION.md.", "", "## Projects", ""]
    for project, runs in sorted(projects.items()):
        pp = Path("objects") / project
        top.append(f"- [{project}]({pp.as_posix()}/INDEX.md) · {len(runs)} run(s)")
        lines = [f"# {project}", "", "## Runs", ""]
        for run, records in sorted(runs.items()):
            lines.append(f"- [{run}]({run}/INDEX.md) · {len(records)} checkpoint(s)")
            pages[pp / run / "INDEX.md"] = [f"# {project} / {run}", "", *records]
        pages[pp / "INDEX.md"] = lines
    if not projects:
        top.append("No checkpoints received yet.")
    pages[Path("INDEX.md")] = top
    return {path: ("\n".join(lines) + "\n").encode() for path, lines in pages.items()}


def _entry(key, row):
    rel, digest, size, arrived = row
    return {**dict(zip(IDS, key)), "archive_id": "/".join(key), "archive_path": rel.as_posix(),
            "bytes": size, "sha256": digest, "received_at": _received_at(arrived)}


def _reindex(root, inventory, *, verify_all):
    used, archives, held = inventory
    if verify_all:
        for key, (rel, digest, _, _) in archives.items():
            record = verify(root / rel, digest)
            check(tuple(record[k] for k in IDS) == key, "checkpoint and object path differ")
    pages = _index_pages(archives)
    check(all(len(body) <= MAX_DIRECTORY * 8 for body in pages.values()), "partition index too large")
    # Charge replacements until their predecessors are released. Old plus new is conservative.
    changes = {path: body for path, body in pages.items() if not (root / path).exists()
               or _regular(root / path, MAX_DIRECTORY * 8) != body}
    if changes:
        _room(root, used, sum(map(len, changes.values())))
    for path, body in changes.items():
        _replace(root / path, body)
        check(_regular(root / path, MAX_DIRECTORY * 8) == body, "index readback mismatch")
    return {"archives": len(archives), "budget_bytes": BUDGET, "held_paths": held,
            "index": "INDEX.md", "logical_bytes": _inventory(root)[0]}


def _make_parents(root, relative):
    parent = root
    for part in relative.parts:
        child = parent / part
        if not child.exists():
            child.mkdir(mode=0o700)
            sync_directory(parent)
        _path(child, directory=True)
        parent = child


def _transfer(stream, size, target=None):
    remaining = size
    digest = hashlib.sha256()
    while remaining:
        block = stream.read(min(1024**2, remaining))
        check(block and len(block) <= remaining, "transfer length mismatch")
        digest.update(block)
        if target is not None:
            target.write(block)
        remaining -= len(block)
    check(not stream.read(1), "transfer grew")
    return digest.hexdigest()


def ingest(root: Path, archive: Path, sha256: str) -> dict:
    with _archive_stream(archive) as stream:
        return ingest_stream(root, stream, os.fstat(stream.fileno()).st_size, sha256)


def ingest_stream(root: Path, stream, size: int, sha256: str) -> dict:
    """Receive a bounded transport stream directly into the selected store."""
    check(type(size) is int and 22 <= size <= MAX_ARCHIVE, "archive size limit")
    check(isinstance(sha256, str) and re.fullmatch(HEX, sha256), "sender SHA-256 required")
    with _lock(root, True) as root:
        _binding(root)
        used, archives, held = _inventory(root)
        for key, row in archives.items():
            if row[1] == sha256:
                check(size == row[2] and _transfer(stream, size) == sha256, "archive SHA-256 mismatch")
                record = verify(root / row[0], sha256)
                check(key == tuple(record[k] for k in IDS), "checkpoint and object path differ")
                _reindex(root, (used, archives, held), verify_all=False)
                return {**_entry(key, row), "receipt": "ALREADY_COMMITTED"}
        _room(root, used, size)
        with tempfile.TemporaryDirectory(dir=root, prefix=".stage-") as staging:
            stage = Path(staging)
            candidate = stage / "received.zip"
            with candidate.open("xb") as out:
                os.fchmod(out.fileno(), 0o600)
                check(_transfer(stream, size, out) == sha256, "archive SHA-256 mismatch")
                out.flush()
                os.fsync(out.fileno())
            rehearsal = stage / "rehearsal"
            with _archive_stream(candidate) as src:
                with _format_reader(src) as z:
                    man = _read_format(z)
                    expanded = sum(info.file_size for info in z.infolist())
                key = tuple(man["metadata"][k] for k in IDS)
                check(key not in archives, "checkpoint already committed with different content")
                rel = Path("objects", key[0], key[1], f"{key[2]}--{sha256}.zip")
                row = (rel, sha256, size, candidate.stat().st_mtime_ns)
                pages = _index_pages({**archives, key: row})
                index_size = sum(map(len, pages.values()))
                _room(root, used + size, expanded + index_size, 8 + 25 * len(man["files"]))
                rehearsal.mkdir(mode=0o700)
                _verify_stream(src, sha256, rehearsal)
            shutil.rmtree(rehearsal)
            _binding(root)
            _make_parents(root, rel.parent)
            os.rename(candidate, root / rel)
            sync_directory((root / rel).parent)
            sync_directory(stage)
        verify(root / rel, sha256)
        _reindex(root, _inventory(root), verify_all=False)
        return {**_entry(key, row), "receipt": "COMMITTED"}


def search(root: Path, query: str = "") -> list[dict]:
    check(isinstance(query, str) and len(query) <= 4096, "invalid archive query")
    words = query.casefold().split()
    result = []
    with _lock(root, False) as root:
        _binding(root)
        _, archives, _ = _inventory(root)
        for key, row in _recent(archives):
            rel = row[0]
            with _archive_stream(root / rel) as stream:
                with _format_reader(stream) as z:
                    meta = _read_format(z)["metadata"]
            check(tuple(meta[k] for k in IDS) == key, "checkpoint and object path differ")
            terms = (" ".join(meta.values()) + " " + row[1] + " " + _received_at(row[3])).casefold()
            if all(word in terms for word in words):
                result.append({**meta, **_entry(key, row)})
    return result


def reconcile(root: Path) -> dict:
    """Verify committed objects and rebuild their projections; preserve interrupted staging."""
    with _lock(root, True) as root:
        _binding(root)
        return _reindex(root, _inventory(root), verify_all=True)


def register_archive_cli(subparsers, name="archive"):
    group = subparsers.add_parser(name, help="Store and restore durable session checkpoints")
    subs = group.add_subparsers(dest="archive_action", required=True)
    init = subs.add_parser("init", help="Bind an existing empty private directory")
    init.add_argument("--root", type=Path, required=True)
    init.add_argument("--mount", type=Path)
    init.add_argument("--volume-uuid")
    packer = subs.add_parser("pack", help="Prepare a portable checkpoint ZIP")
    packer.add_argument("--source", type=Path, required=True)
    packer.add_argument("--file", action="append", required=True, dest="files")
    packer.add_argument("--metadata", type=Path, required=True)
    packer.add_argument("--output", type=Path, required=True)
    for action in ("ingest", "verify", "restore", "search", "reconcile"):
        parser = subs.add_parser(action)
        if action in ("ingest", "search", "reconcile"):
            parser.add_argument("--root", type=Path, required=True)
        if action in ("ingest", "verify", "restore"):
            parser.add_argument("--archive", type=Path, required=True)
            parser.add_argument("--sha256", required=True)
        if action == "ingest":
            parser.add_argument("--bytes", type=int, dest="stream_bytes",
                                help="Exact byte length when --archive - reads standard input")
        if action == "restore":
            parser.add_argument("--destination", type=Path, required=True)
        if action == "search":
            parser.add_argument("--query", default="")
    return group


def dispatch_archive(args: argparse.Namespace):
    action = args.archive_action
    if action == "init":
        return init_store(args.root, mount=args.mount, volume_uuid=args.volume_uuid)
    if action == "pack":
        return pack(args.source, args.files, _json(_regular(args.metadata, MAX_MANIFEST)), args.output)
    if action == "verify":
        return verify(args.archive, args.sha256)
    if action == "ingest":
        if str(args.archive) == "-":
            return ingest_stream(args.root, sys.stdin.buffer, args.stream_bytes, args.sha256)
        check(args.stream_bytes is None, "--bytes applies to a streamed archive")
        return ingest(args.root, args.archive, args.sha256)
    if action == "restore":
        return restore(args.archive, args.destination, args.sha256)
    if action == "search":
        return search(args.root, args.query)
    if action == "reconcile":
        return reconcile(args.root)
    raise ArchiveError("unknown archive action")
