"""Independent recovery checks with synthetic project bytes and subprocesses."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest

from agent_os import session_archive
from agent_os.handoff_store import HandoffError
from agent_os.safeio import GateError
from agent_os.session_orchestration.store import RunStore


SOURCE = Path(__file__).resolve().parents[1] / "src"


class ArchiveRecovery(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.base = Path(area.name)
        self.source = self.base / "original"
        self.source.mkdir()
        self.store = self.base / "durable"
        self.store.mkdir(mode=0o700)
        session_archive.init_store(self.store)
        self.recovery = {
            "objective": "Resume the catalog fixture's label correction",
            "source_revision": "d4" * 20,
            "accepted": ["original labels independently checked"],
            "open_send": {"attempt_id": "try-17", "status": "UNKNOWN"},
            "current_writer": "catalog-owner",
            "handoff_at": "2030-01-03T11:40:00Z",
            "hard_stop": "2030-01-03T12:00:00Z",
            "next_action": "Read attempt try-17 in its saved conversation",
        }
        self.metadata = {
            "project": "catalog-fixture", "run_id": "run-one", "checkpoint": "first",
            "objective": self.recovery["objective"], "status": "handoff",
            "source": self.recovery["source_revision"], "evidence": "recovery.json",
            "owners": self.recovery["current_writer"], "next_steps": self.recovery["next_action"],
        }
        self.members = {"recovery.json": json.dumps(self.recovery).encode(),
                        "fixtures/catalog.bin": b"\x00synthetic labels\r\n\xff"}
        (self.source / "fixtures").mkdir()
        for relative, data in self.members.items():
            (self.source / relative).write_bytes(data)

    def pack(self, output_name):
        archive = self.base / output_name
        session_archive.pack(self.source, list(self.members), self.metadata, archive)
        return archive, hashlib.sha256(archive.read_bytes()).hexdigest()

    def test_new_process_recovers_from_handoff_archive_alone(self):
        checkout = self.source / "checkout"
        checkout.mkdir()
        (checkout / "labels.txt").write_text("checked label\n", encoding="utf-8")

        def git(*args):
            return subprocess.run(["git", "-C", str(checkout), *args], check=True,
                                  capture_output=True, text=True).stdout.strip()

        git("init", "-b", "main")
        git("add", "labels.txt")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "Synthetic label")
        accepted_head = git("rev-parse", "HEAD")
        git("bundle", "create", str(self.source / "source.bundle"), "HEAD", "refs/heads/main")
        self.recovery["source_revision"] = accepted_head
        self.metadata["source"] = accepted_head
        self.members["recovery.json"] = json.dumps(self.recovery).encode()
        (self.source / "recovery.json").write_bytes(self.members["recovery.json"])
        self.members["source.bundle"] = (self.source / "source.bundle").read_bytes()
        archive, digest = self.pack("candidate.zip")
        receipt = session_archive.ingest(self.store, archive, digest)
        stored = self.store / receipt["archive_path"]
        self.assertEqual(hashlib.sha256(stored.read_bytes()).hexdigest(), digest)
        # The receiving environment only has the archive, the expected digest and the software.
        empty = self.base / "receiver"
        empty.mkdir()
        transfer = self.base / "received.zip"
        shutil.copyfile(stored, transfer)
        shutil.rmtree(self.source)
        archive.unlink()
        receive = """import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from agent_os import session_archive
session_archive.restore(Path(sys.argv[2]), Path.cwd(), sys.argv[3])
assert Path('INTRODUCTION.md').is_file()
assert Path('files/recovery.json').is_file()
"""
        subprocess.run([sys.executable, "-I", "-c", receive, str(SOURCE), str(transfer), digest],
                       cwd=empty, check=True, capture_output=True)
        for relative, original in self.members.items():
            self.assertEqual((empty / "files" / relative).read_bytes(), original)
        self.assertTrue((empty / "INTRODUCTION.md").is_file())
        recovered = json.loads((empty / "files" / "recovery.json").read_bytes())
        restored_checkout = empty / "checkout"
        subprocess.run(["git", "clone", "--quiet", str(empty / "files/source.bundle"), str(restored_checkout)],
                       cwd=empty, check=True, capture_output=True)
        restored_head = subprocess.check_output(["git", "-C", str(restored_checkout), "rev-parse", "HEAD"], text=True)
        self.assertEqual(restored_head.strip(), accepted_head)
        self.assertEqual(recovered["source_revision"], accepted_head)
        self.assertEqual((restored_checkout / "labels.txt").read_text(encoding="utf-8"), "checked label\n")
        self.assertEqual(recovered["open_send"], {"attempt_id": "try-17", "status": "UNKNOWN"})
        self.assertEqual(recovered["hard_stop"], "2030-01-03T12:00:00Z")

    def test_duplicate_conflict_and_partial_transfer_preserve_original(self):
        archive, digest = self.pack("initial.zip")
        original = session_archive.ingest(self.store, archive, digest)
        repeated = session_archive.ingest(self.store, archive, digest)
        self.assertEqual(original["archive_id"], repeated["archive_id"])
        (self.source / "fixtures/catalog.bin").write_bytes(b"different candidate")
        changed, other_digest = self.pack("changed.zip")
        self.assertNotEqual(other_digest, digest)
        with self.assertRaises(session_archive.ArchiveError):
            session_archive.ingest(self.store, changed, other_digest)
        cut = self.base / "partial.zip"
        cut.write_bytes(archive.read_bytes()[:19])
        with self.assertRaises(session_archive.ArchiveError):
            session_archive.ingest(self.store, cut, digest)
        rows = session_archive.search(self.store)
        self.assertEqual([row["sha256"] for row in rows], [digest])
        self.assertEqual(hashlib.sha256((self.store / original["archive_path"]).read_bytes()).hexdigest(), digest)

    def test_existing_destination_and_wrong_digest_preserve_receiver(self):
        archive, digest = self.pack("initial.zip")
        target = self.base / "receiver"
        target.mkdir()
        marker = target / "current.txt"
        marker.write_text("keep this state", encoding="utf-8")
        with self.assertRaises(session_archive.ArchiveError):
            session_archive.restore(archive, target, digest)
        self.assertEqual(list(target.iterdir()), [marker])
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep this state")
        wrong = ("1" if digest[0] == "0" else "0") + digest[1:]
        missing = self.base / "fresh-receiver"
        with self.assertRaises(session_archive.ArchiveError):
            session_archive.restore(archive, missing, wrong)
        self.assertFalse(missing.exists() and any(missing.iterdir()))


class AssignmentRecovery(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.start = datetime(2030, 1, 3, 10, tzinfo=UTC)
        self.now = self.start
        self.store = RunStore(self.root, "review-run", clock=lambda: self.now)
        # Exercise recovery of a pre-GO journal, including its original packet digests.
        self.store._commit("init", {"chief_id": "chief", "objective": "Correct synthetic catalog labels"},
                           "start", 0, "chief")

    def apply(self, kind, event_id, **data):
        return self.store.apply({"event_id": event_id, "expected_revision": self.store.status()["revision"],
                                 "kind": kind, "data": data})

    def parent(self, key, role="worker"):
        self.apply("parent", "add-" + key, parent_id=key, mode="work", role=role, owner_instruction={"work": True, "speed": "ultrafast"})
        self.apply("configure", "config-" + key, parent_id=key, mode="work", surface_ref="tab-" + key,
                   observed={"model": "GPT-6.2 Sol", "effort": "Medium", "speed": "Ultrafast"}, evidence="fixture UI snapshot",
                   capabilities={"native_children": "supported", "child_model": "supported", "child_effort": "supported"})

    def assign(self, task, parent, scope):
        self.apply("assign", "plan-" + task, task_id=task, parent_id=parent, objective="Check fixture " + task,
                   write_scope=scope, dependencies=[])
        return self.store.packet(task)

    def delivered(self, task, parent, **override):
        return {"task_id": task, "attempt_id": "send-" + task, "outcome": "delivered", "evidence": "fixture readback",
                "url": "https://chatgpt.com" + "/c/synthetic-" + parent, "surface_ref": "tab-" + parent,
                "packet_sha256": self.store.packet(task)["packet_sha256"], "user_ref": "u-" + task,
                "assistant_ref": "a-" + task, **override}

    def running(self, task, parent, scope, role="worker"):
        self.parent(parent, role)
        packet = self.assign(task, parent, scope)
        self.apply("dispatch", "send-" + task, task_id=task)
        self.apply("readback", "seen-" + task, **self.delivered(task, parent))
        for phase in ("ack", "running"):
            self.apply(phase, phase + "-" + task, identity=packet["identity"], evidence="fixture " + phase)
        return packet["identity"]

    def test_ambiguous_send_survives_restart_and_rejects_wrong_surface_or_payload(self):
        self.parent("first")
        packet = self.assign("labels", "first", ["catalog/labels"])
        original = self.apply("dispatch", "send-labels", task_id="labels")
        self.assertTrue(original["external_attempt_once"])
        # Another process reads the journal after local loss of the Send result.
        read = "import sys; sys.path.insert(0, sys.argv.pop(1)); from agent_os.cli import main; raise SystemExit(main())"
        result = subprocess.run([sys.executable, "-I", "-c", read, str(SOURCE), "sessions", "poll", "--root",
                                 str(self.root), "--run", "review-run"], check=True, capture_output=True, text=True)
        actions = json.loads(result.stdout)["actions"]
        self.assertIn({"action": "reconcile_original_send", "task_id": "labels", "attempt_id": "send-labels"}, actions)
        self.assertFalse(self.apply("dispatch", "send-labels", task_id="labels")["external_attempt_once"])
        with self.assertRaises(GateError):
            self.apply("dispatch", "another-send", task_id="labels")
        for override in ({"surface_ref": "other-tab"}, {"packet_sha256": "0" * 64}):
            with self.subTest(override=override), self.assertRaises(GateError):
                self.apply("readback", "bad-receipt", **self.delivered("labels", "first", **override))
        self.assertEqual(self.store.status()["tasks"]["labels"]["phase"], "dispatch_unknown")
        self.apply("readback", "reconciled", **self.delivered("labels", "first"))
        with self.assertRaises(GateError):
            self.apply("ack", "old-ack", identity={**packet["identity"], "nonce": "stale"}, evidence="old fixture")
        self.apply("ack", "bound-ack", identity=packet["identity"], evidence="current fixture")
        self.assertEqual(self.store.status()["tasks"]["labels"]["phase"], "ack")

    def test_native_child_identity_and_writer_releases_are_independent(self):
        first = self.running("one", "alpha", ["catalog/labels"])
        second = self.running("two", "bravo", ["catalog/prices"])
        child_by_task = {}
        for task, identity, scope in (("one", first, "catalog/labels"), ("two", second, "catalog/prices")):
            self.apply("child_plan", "spawn-" + task, identity=identity, path="/root/shared/leaf",
                       objective="Review the fixture field", write_scope=[scope])
            child = next(row for row in self.store.status()["children"].values() if row["task_id"] == task)
            child_by_task[task] = child["child_id"]
            self.assertNotIn("speed", child["applicable_settings"])
            self.apply("child_readback", "seen-child-" + task, child_id=child["child_id"], operation_id="spawn-" + task,
                       outcome="confirmed", provider_id="/root/shared/leaf", activity="completed", evidence="fixture card")
        self.assertNotEqual(child_by_task["one"], child_by_task["two"])
        self.assertEqual(self.store.status()["current_live_child_count"], "UNKNOWN")
        row = self.store.status()["children"][child_by_task["one"]]
        self.assertEqual(row["observed"]["speed"], "UNKNOWN")
        # One completed child card does not release parent or child write ownership.
        with self.assertRaises(GateError):
            self.apply("result", "early", identity=first, evidence="fixture", summary="prepared", writers_released=True)
        self.apply("child_readback", "release-one", child_id=child_by_task["one"], operation_id="spawn-one",
                   outcome="confirmed", provider_id="/root/shared/leaf", activity="completed", evidence="fixture release", release=True)
        self.apply("result", "result-one", identity=first, evidence="fixture artifact", summary="prepared", writers_released=True)
        status = self.store.status()
        self.assertEqual(status["tasks"]["one"]["phase"], "result")
        self.assertEqual(status["tasks"]["two"]["phase"], "running")
        self.assertNotEqual(status["children"][child_by_task["two"]]["status"], "released")

    def test_wrong_parent_settings_are_observable_and_stop_new_dispatch(self):
        self.parent("first")
        self.assign("labels", "first", [])
        mismatched = {"model": "GPT-6.2 Sol", "effort": "Ultra", "speed": "Standard"}
        self.apply("configure", "old-settings", parent_id="first", mode="work", surface_ref="tab-first",
                   observed=mismatched, evidence="current selector after family change")
        self.assertEqual(self.store.status()["parents"]["first"]["observed"], mismatched)
        with self.assertRaises(GateError):
            self.apply("dispatch", "unexpected", task_id="labels")
        self.apply("configure", "corrected", parent_id="first", mode="work", surface_ref="tab-first",
                   observed={"model": "GPT-6.2 Sol", "effort": "Medium", "speed": "Ultrafast"},
                   evidence="fresh selection snapshot")
        self.assertTrue(self.apply("dispatch", "send-labels", task_id="labels")["external_attempt_once"])
        self.apply("readback", "seen", **self.delivered("labels", "first"))
        self.apply("configure", "new-handle", parent_id="first", mode="work", surface_ref="rebound-tab",
                   url=self.delivered("labels", "first")["url"], observed={}, evidence="fresh handle")
        parent = self.store.status()["parents"]["first"]
        self.assertEqual(parent["capabilities"]["child_model"], "UNKNOWN")

    def test_work_child_profiles_preserve_ceiling_and_exception_scope(self):
        identity = self.running("one", "alpha", ["catalog"])
        for settings in ({"effort": "ultra", "reason": "hard case"}, {"model": "gpt-6.2-astra"}):
            with self.subTest(settings=settings), self.assertRaises(GateError):
                self.apply("child_plan", "bad-child", identity=identity, path="/root/check",
                           objective="Check catalog", write_scope=[], settings=settings)
        self.apply("child_plan", "check", identity=identity, path="/root/check", objective="Check catalog",
                   write_scope=[], settings={"effort": "high", "reason": "compare inconsistent fixture contracts"})
        child = next(iter(self.store.status()["children"].values()))
        self.assertEqual(child["requested"]["effort"], "high")
        self.assertEqual(child["observed"]["effort"], "UNKNOWN")

    def test_matching_nonce_cannot_open_writes_on_stale_source(self):
        self.parent("first")
        expected = "ef" * 20
        canary = {"path": "checks/source-fixture.txt", "sha256": hashlib.sha256(b"accepted fixture").hexdigest()}
        self.apply("assign", "plan-labels", parent_id="first", task_id="labels", objective="Correct the fixture",
                   write_scope=["catalog"], dependencies=[], base=expected, worktree="checkout/first", canary=canary)
        identity = self.store.packet("labels")["identity"]
        self.apply("dispatch", "send-labels", task_id="labels")
        self.apply("readback", "confirmed", **self.delivered("labels", "first"))
        readback = {"base": expected, "worktree": "checkout/first", "canary": canary,
                    "evidence": "fixture Git and canary readback", "checked_at": "2030-01-03T10:00:00Z"}
        for wrong in ({"base": "ab" * 20}, {"worktree": "checkout/other"},
                      {"canary": {**canary, "sha256": "0" * 64}}, {"checked_at": "2030-01-03T09:59:00Z"}):
            with self.subTest(wrong=wrong), self.assertRaises(GateError):
                self.apply("ack", "stale", identity=identity, evidence="ack from wrong checkout",
                           source_readback={**readback, **wrong})
        self.assertEqual(self.store.status()["tasks"]["labels"]["phase"], "dispatched")
        self.apply("ack", "fresh", identity=identity, evidence="current source", source_readback=readback)
        self.apply("running", "start-writer", identity=identity, evidence="current chief disposition")
        self.assertEqual(self.store.status()["tasks"]["labels"]["phase"], "running")

    def test_role_change_preserves_old_episode_and_explicit_development_level(self):
        former = self.running("one", "alpha", ["catalog"])
        change = {"parent_id": "alpha", "role": "supervisor", "reason": "independent evidence review"}
        with self.assertRaises(GateError):
            self.apply("role", "early-switch", **change)
        self.apply("return", "released", identity=former, summary="released catalog ownership",
                   evidence="fixture readback", writers_released=True)
        self.apply("role", "change", **change)
        with self.assertRaises(GateError):
            self.assign("two", "alpha", ["catalog"])
        new = self.assign("two", "alpha", [])
        self.assertEqual(new["role"], "supervisor")
        self.assertEqual(new["development_level"], 5)
        self.assertNotEqual(new["identity"]["nonce"], former["nonce"])
        self.assertGreater(new["identity"]["episode"], former["episode"])
        old = self.store.status()["tasks"]["one"]
        self.assertEqual((old["role"], old["write_scope"], old["development_level"]), ("worker", ["catalog"], 1))

    def test_partial_review_requires_a_bound_disposition_before_acceptance(self):
        writer = self.running("implementation", "alpha", ["catalog"])
        self.running("reviewer", "bravo", [], role="supervisor")
        subject = {"task_id": "implementation", "reviewer_task": "reviewer"}
        self.apply("review", "partial-observation", **subject, verdict="partial", evidence="catalog scenarios",
                   verification="Current labels passed. Legacy label remains unchecked.")
        self.apply("result", "prepared", identity=writer, evidence="candidate fixture", summary="labels changed",
                   writers_released=True)
        with self.assertRaises(GateError):
            self.apply("accept", "too-early", identity=writer, verification="candidate exists", evidence="fixture")
        self.apply("review", "legacy-verified", **subject, verdict="pass", evidence="legacy fixture check",
                   verification="Legacy and current labels both verified", resolves=["partial-observation"])
        self.apply("accept", "accepted", identity=writer, verification="original criteria checked", evidence="fixture results")
        accepted = self.store.status()["tasks"]["implementation"]
        self.assertEqual(accepted["phase"], "accepted")
        self.assertEqual([r["verdict"] for r in accepted["reviews"]], ["partial", "pass"])

    def test_casefolded_ancestor_conflict_and_checkpoint_clock(self):
        self.parent("alpha")
        self.parent("bravo")
        self.assign("one", "alpha", ["Catalog/Labels"])
        self.apply("dispatch", "send-one", task_id="one")
        self.assign("two", "bravo", ["catalog/labels/entry.txt"])
        with self.assertRaises(GateError):
            self.apply("dispatch", "send-two", task_id="two")
        self.now = self.start + timedelta(minutes=100)
        self.assertIn("checkpoint", [a["action"] for a in self.store.poll()["actions"] if a.get("subject") == "chief"])
        self.apply("checkpoint", "checkpoint-one", subject="chief", remaining="Read original send-one",
                   next_action="Reconcile one in the same conversation", evidence="original attempt")
        self.now = self.start + timedelta(minutes=110)
        self.assign("disjoint", "bravo", ["catalog/prices"])
        self.assertTrue(self.apply("dispatch", "send-disjoint", task_id="disjoint")["external_attempt_once"])
        self.now = self.start + timedelta(minutes=120)
        status = self.store.status()
        self.assertEqual(status["deadline"], "2030-01-03T12:00:00Z")
        self.assertEqual(status["tasks"]["one"]["attempt_id"], "send-one")
        with self.assertRaises(GateError):
            self.assign("late", "bravo", [])

    def test_two_coordinators_cannot_claim_a_revision_twice(self):
        before = self.store.status()["revision"]
        ready = Barrier(2)

        def claim(label):
            writer = RunStore(self.root, "review-run", clock=lambda: self.now)
            ready.wait(timeout=5)
            try:
                return writer.apply({"event_id": "lane-" + label, "expected_revision": before, "kind": "parent",
                                     "data": {"parent_id": label, "mode": "work", "role": "worker", "owner_instruction": {"work": True}}})["committed"]
            except (GateError, HandoffError) as exc:
                self.assertIn(str(exc), {"GENERATION_CONFLICT", "sessions_revision_conflict"})
                return False

        with ThreadPoolExecutor(max_workers=2) as agents:
            results = list(agents.map(claim, ["one", "two"]))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(self.store.status()["revision"], before + 1)
        self.assertEqual(len(self.store.status()["parents"]), 1)

    def test_handoff_cannot_lose_a_send_made_after_the_archived_checkpoint(self):
        self.parent("first")
        self.assign("labels", "first", ["catalog"])
        durable = self.root / "store"
        durable.mkdir(mode=0o700)
        session_archive.init_store(durable)

        def checkpoint(name):
            self.apply("checkpoint", name, subject="chief", remaining="Inspect outstanding attempts",
                       next_action="Read the recorded operation", evidence="fixture ledger")
            cp = self.store.status()["rotation"]["checkpoint"]
            candidate = self.root / (name + ".zip")
            metadata = {"project": "catalog", "run_id": "review-run", "checkpoint": name,
                        "objective": "Fix labels", "status": "handoff", "source": "fixture journal",
                        "owners": "chief", "next_steps": "Read the journal", "evidence": "review-run.json"}
            session_archive.pack(self.root, ["review-run.json"], metadata, candidate)
            digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
            stored = session_archive.ingest(durable, candidate, digest)
            obj = durable / stored["archive_path"]
            self.assertEqual(hashlib.sha256(obj.read_bytes()).hexdigest(), digest)
            self.apply("archive", "stored-" + name, checkpoint=name, checkpoint_sha256=cp["sha256"], sha256=digest,
                       archive_path=stored["archive_path"], archive_id=stored["archive_id"], readback="verified private store")
            return obj, digest

        early, early_digest = checkpoint("first-checkpoint")
        self.apply("dispatch", "send-labels", task_id="labels")
        self.apply("drain", "drain", subject="chief", evidence="stop new assignments")
        early_restore = self.root / "old-receiver"
        session_archive.restore(early, early_restore, early_digest)
        early_journal = json.loads((early_restore / "files/review-run.json").read_bytes())
        self.assertNotIn("send-labels", [e["event_id"] for e in early_journal["events"]])
        offer = {"subject": "chief", "evidence": "original coordinator release", "successor_id": "successor",
                 "writers_released": True}
        with self.assertRaises(GateError):
            self.apply("handoff_offer", "offer-stale", **offer)
        latest, digest = checkpoint("second-checkpoint")
        fresh_restore = self.root / "new-receiver"
        session_archive.restore(latest, fresh_restore, digest)
        journal = json.loads((fresh_restore / "files/review-run.json").read_bytes())
        self.assertIn("send-labels", [e["event_id"] for e in journal["events"]])
        self.apply("handoff_offer", "offer-current", **offer)
        bound = self.store.status()["rotation"]["offer"]
        returned = {k: bound[k] for k in ("offer_id", "successor_id", "checkpoint_sha256", "nonce")}
        with self.assertRaises(GateError):
            self.apply("handoff_ack", "wrong-offer", subject="chief", evidence="old ACK", **{**returned, "nonce": "stale"})
        self.apply("handoff_ack", "received", subject="chief", evidence="successor readback", **returned)
        self.assertEqual(self.store.status()["chief_id"], "successor")
        self.assertEqual(self.store.status()["tasks"]["labels"]["attempt_id"], "send-labels")
