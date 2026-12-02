"""Receiver contracts using isolated synthetic checkpoints only."""

import argparse
import hashlib
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import stat
import sys
import zipfile

import tempfile
import unittest
from unittest.mock import patch

from agent_os import session_archive as archive


def fixture(tmp_path):
    store = tmp_path / "store"
    store.mkdir(mode=0o700)
    archive.init_store(store)
    source = tmp_path / "selected"
    (source / "notes").mkdir(parents=True)
    (source / "notes/review.txt").write_text("second phase \N{SNOWMAN}\n")
    (source / "unselected.txt").write_text("belongs to a different run")
    meta = dict(project="example", run_id="run1", checkpoint="review", objective="Recover review",
                status="Phase two", source="Pinned source rev 01", evidence="UTF-8 output",
                owners="Reviewer and chief", next_steps="Open notes/review.txt")
    return store, source, meta


def make_zip(setup, name="first.zip", **changes):
    store, source, meta = setup
    path = source.parent / name
    result = archive.pack(source, ["notes/review.txt"], {**meta, **changes}, path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == result["sha256"]
    return path, result["sha256"]


class SessionArchives(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.case = fixture(Path(temp.name))

    def test_external_format_index_and_resume(self):
        root, _, _ = self.case
        path, digest = make_zip(self.case)
        with zipfile.ZipFile(path) as z:
            assert set(z.namelist()) == {"INTRODUCTION.md", "MANIFEST.json", "files/notes/review.txt"}
            manifest = json.loads(z.read("MANIFEST.json"))
            assert manifest["files"]["notes/review.txt"]["sha256"] == hashlib.sha256(
                "second phase \N{SNOWMAN}\n".encode()).hexdigest()
            assert all(heading in z.read("INTRODUCTION.md").decode() for heading in
                       ("Objective", "Status", "Source", "Evidence", "Owners", "Next steps"))
        row = archive.ingest(root, path, digest)
        assert row["receipt"] == "COMMITTED"
        assert hashlib.sha256((root / row["archive_path"]).read_bytes()).hexdigest() == digest
        found, = archive.search(root, "review phase TWO")
        assert found["archive_id"] == "example/run1/review"
        assert found["received_at"].endswith("Z")
        assert archive.search(root, found["received_at"][:10])[0]["sha256"] == digest
        assert "objects/example/INDEX.md" in (root / "INDEX.md").read_text()
        assert "run1/INDEX.md" in (root / "objects/example/INDEX.md").read_text()
        assert (root / row["archive_path"]).name in (root / "objects/example/run1/INDEX.md").read_text()
        for dest in (root.parent / "missing", root.parent / "empty"):
            if dest.name == "empty":
                dest.mkdir()
                inode = dest.stat().st_ino
            archive.restore(root / row["archive_path"], dest, digest)
            assert (dest / "files/notes/review.txt").read_text() == "second phase \N{SNOWMAN}\n"
            assert stat.S_IMODE((dest / "files/notes/review.txt").stat().st_mode) == 0o600
            if dest.name == "empty":
                assert dest.stat().st_ino == inode


    def test_pinned_integrity_and_non_clobber(self):
        root, source, _ = self.case
        path, digest = make_zip(self.case)
        with self.assertRaisesRegex(archive.ArchiveError, "SHA-256"):
            archive.ingest(root, path, "0" * 64)
        with self.assertRaisesRegex(archive.ArchiveError, "transfer"):
            archive.ingest_stream(root, io.BytesIO(path.read_bytes()[:-1]), path.stat().st_size, digest)
        assert not archive.search(root)
        first = archive.ingest(root, path, digest)
        (source / "notes/review.txt").write_text("other change")
        other, alt = make_zip(self.case, "other.zip")
        with self.assertRaisesRegex(archive.ArchiveError, "different content"):
            archive.ingest(root, other, alt)
        dest = root.parent / "receiver"
        dest.mkdir()
        (dest / "existing").write_text("keep")
        with self.assertRaisesRegex(archive.ArchiveError, "empty"):
            archive.restore(path, dest, digest)
        assert list(dest.iterdir()) == [dest / "existing"]
        assert (root / first["archive_path"]).read_bytes() == path.read_bytes()
        assert not list(root.glob(".stage-*"))


    def test_committed_before_index_error_then_exact_repair(self):
        root, _, _ = self.case
        path, digest = make_zip(self.case)
        replace = archive._replace

        def fail_update(target, data):
            if target == root / "INDEX.md":
                raise OSError("simulated index interruption")
            replace(target, data)

        with patch.object(archive, "_replace", fail_update):
            with self.assertRaisesRegex(OSError, "simulated"):
                archive.ingest(root, path, digest)
        row, = archive.search(root)
        assert row["sha256"] == digest
        partial = root / ".stage-uncertain"
        partial.mkdir()
        (partial / "received.zip").write_bytes(b"partial")
        repaired = archive.reconcile(root)
        assert repaired["held_paths"] == [partial.name]
        assert repaired["archives"] == 1
        assert (partial / "received.zip").read_bytes() == b"partial"
        assert archive.ingest(root, path, digest)["receipt"] == "ALREADY_COMMITTED"


    def test_concurrent_publishers_and_cas(self):
        root, *_ = self.case
        first, digest = make_zip(self.case)
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda _: archive.ingest(root, first, digest), range(4)))
        assert [r["receipt"] for r in results].count("COMMITTED") == 1
        assert [r["receipt"] for r in results].count("ALREADY_COMMITTED") == 3
        a, da = make_zip(self.case, "a.zip", checkpoint="other", status="A")
        b, db = make_zip(self.case, "b.zip", checkpoint="other", status="B")

        def try_commit(item):
            try:
                return archive.ingest(root, *item)["receipt"]
            except archive.ArchiveError:
                return "conflict"

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(try_commit, [(a, da), (b, db)])) == ["COMMITTED", "conflict"]
        assert len(archive.search(root)) == 2


    def test_explicit_portable_paths(self):
        _, source, meta = self.case
        for bad in (["../outside"], ["absolute//leaf"], ["x", "x"], ["notes", "notes/review.txt"],
                    ["A/a", "a/b"], [".git/config"], ["NUL"], ["bad\\name"]):
            with self.subTest(bad=bad), self.assertRaises(archive.ArchiveError):
                archive.pack(source, bad, meta, source.parent / "rejected.zip")


    def test_symlinks_mount_bindings_and_budget(self):
        root, source, meta = self.case
        (source / "alias").symlink_to(source / "notes", target_is_directory=True)
        with self.assertRaises(archive.ArchiveError):
            archive.pack(source, ["alias/review.txt"], meta, source.parent / "bad.zip")
        with self.assertRaisesRegex(archive.ArchiveError, "use ingest"):
            archive.pack(source, ["notes/review.txt"], meta, root / "bypass.zip")
        path, digest = make_zip(self.case)
        # Use a matching bound test marker to exercise actual admission at an artificially small cap.
        with patch.object(archive, "BUDGET", 1000):
            marker = json.loads((root / archive.MARKER).read_text())
            marker["budget_bytes"] = archive.BUDGET
            (root / archive.MARKER).write_text(json.dumps(marker))
            with self.assertRaisesRegex(archive.ArchiveError, "budget"):
                archive.ingest(root, path, digest)
            assert not list(root.glob(".stage-*"))
        marker["budget_bytes"] = archive.BUDGET
        (root / archive.MARKER).write_text(json.dumps(marker))
        (root / "redirect").symlink_to(source, target_is_directory=True)
        with self.assertRaisesRegex(archive.ArchiveError, "link"):
            archive.ingest(root, path, digest)
        (root / "redirect").unlink()
        with patch.object(archive, "_linux_mounts", lambda: {root / "other"}):
            with self.assertRaisesRegex(archive.ArchiveError, "nested"):
                archive.ingest(root, path, digest)
        with patch.object(archive, "FREE_MARGIN", 1 << 80):
            with self.assertRaisesRegex(archive.ArchiveError, "headroom"):
                archive.ingest(root, path, digest)


    def test_untrusted_members_and_manifest_are_refused_before_publication(self):
        root, *_ = self.case
        path, _ = make_zip(self.case)
        with zipfile.ZipFile(path) as orig:
            original = {info.filename: orig.read(info) for info in orig.infolist()}
        for kind in ("path", "mode", "manifest", "directory", "count"):
            bad = path.with_name(kind + ".zip")
            with zipfile.ZipFile(bad, "w") as z:
                for name, original_data in original.items():
                    info = archive._zipinfo(name)
                    data = original_data
                    if name.startswith("files/"):
                        if kind == "path":
                            info = archive._zipinfo("files/../outside.txt")
                        if kind == "mode":
                            info.external_attr = (stat.S_IFLNK | 0o777) << 16
                        if kind == "manifest":
                            data = b"x" * len(data)
                    z.writestr(info, data)
            if kind == "directory":
                bad.write_bytes(bad.read_bytes()[:-5])
            if kind == "count":
                d = bytearray(bad.read_bytes())
                d[-12:-10] = (2049).to_bytes(2, "little")
                bad.write_bytes(d)
            digest = hashlib.sha256(bad.read_bytes()).hexdigest()
            with self.assertRaises((archive.ArchiveError, ValueError)):
                archive.ingest(root, bad, digest)
            assert not archive.search(root)
            assert not list(root.glob(".stage-*"))


    def test_streaming_cli_and_existing_marker_refusal(self):
        root, _, _ = self.case
        path, digest = make_zip(self.case)
        parser = argparse.ArgumentParser()
        archive.register_archive_cli(parser.add_subparsers())
        args = parser.parse_args(["archive", "ingest", "--root", str(root), "--archive", "-",
                                  "--bytes", str(path.stat().st_size), "--sha256", digest])
        with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(path.read_bytes()))):
            assert archive.dispatch_archive(args)["receipt"] == "COMMITTED"
        old = root.with_name("original")
        os.rename(root, old)
        root.mkdir(mode=0o700)
        (root / archive.MARKER).write_bytes((old / archive.MARKER).read_bytes())
        with self.assertRaisesRegex(archive.ArchiveError, "identity"):
            archive.search(root)
        assert not (root / "objects").exists()
