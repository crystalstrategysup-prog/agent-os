"""Independent acceptance for a bounded handoff with an unresolved predecessor operation."""

import hashlib
import json
import unittest
from unittest.mock import patch

import test_session_chief_profile as chief_fixture
from agent_os.safeio import GateError


def digest(data):
    return hashlib.sha256(data).hexdigest()


def render(packet):
    return json.dumps(packet, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")


class SuccessorCarrierAcceptance(unittest.TestCase):
    def setUp(self):
        self.harness = chief_fixture.MainChief()
        self.harness.setUp()
        self.addCleanup(self.harness.doCleanups)
        h = self.harness
        h.start()
        self.unresolved = h.launch("roadmap_coord")["event_id"]
        h.offer()
        self.packet = h.store.packet(kind="chief-bootstrap", generation=2)
        self.full = render(self.packet)
        self.assertGreater(len(self.full), 16_384)
        self.locator = {
            "journal_host": "fixture-host",
            "journal_root": str(h.root),
            "archive_host": "fixture-archive",
            "archive_root": "/fixture/archive",
        }

    def refused(self, operation):
        original = self.harness.store.file.read_bytes()
        with self.assertRaises(GateError):
            operation()
        self.assertEqual(self.harness.store.file.read_bytes(), original)

    def test_new_install_reads_committed_carrier_and_accepts_its_original_delivery(self):
        h = self.harness
        original = {
            "event_id": "frozen-successor-first-send", "expected_revision": h.store.status()["revision"],
            "chief_id": "main", "kind": "chief_bootstrap_send",
            "data": {"generation": 2, "surface_ref": "successor-surface", "sender_ref": "fixture-sender",
                     "mode": "chat_pro", "model": "6 Pro", "user_message_count": 0,
                     "checked_at": h.at, "evidence": "Confirmed empty composer", "handoff_locator": self.locator},
        }
        sent = h.store.apply(original)
        frozen = h.store.file.read_bytes()
        with patch("agent_os.session_orchestration.bootstrap_reference.reference",
                   side_effect=AssertionError("A later generator must never rewrite this committed first message")):
            h.store = h.reopen()
            attempt = h.store.status()["chief"]["generations"]["2"]["attempts"][-1]
            self.assertEqual(render(attempt["reference"]), sent["message"].encode())
            self.assertEqual(attempt["message_sha256"], sent["message_sha256"])
            replay = h.store.apply(original)
            self.assertFalse(replay["committed"])
            self.assertFalse(replay["external_attempt_once"])
            self.assertEqual(h.store.file.read_bytes(), frozen)
            delivery = h.delivery(sent, 2, "https://chatgpt.com/c/frozen-successor")
            h.emit("chief_bootstrap_readback", **delivery)
            accepted = h.reopen().status()["chief"]["generations"]["2"]["delivery"]
            self.assertEqual(accepted["message_sha256"], sent["message_sha256"])

    def test_original_unknown_cannot_be_retargeted_and_absence_releases_only_that_intent(self):
        h = self.harness
        self.refused(lambda: h.emit("chief_bootstrap_send", generation=2, surface_ref="chief-tab-2",
                                    sender_ref="fixture-sender", mode="chat_pro", model="6 Pro",
                                    user_message_count=0, checked_at=h.at, evidence="Empty fixture composer"))
        self.refused(lambda: h.sent(2, handoff_locator={**self.locator, "journal_root": "/different/root"}))
        for mismatched_pin in ({"coordinator_runtime": "/fixture/coordinator"},
                               {"coordinator_wheel_sha256": "ab" * 32},
                               {"coordinator_runtime": "/fixture/coordinator", "coordinator_wheel_sha256": "short"}):
            with self.subTest(mismatched_pin=mismatched_pin):
                self.refused(lambda: h.sent(2, handoff_locator={**self.locator, **mismatched_pin}))
        first = h.sent(2, handoff_locator=self.locator)
        h.store = h.reopen()
        self.refused(lambda: h.sent(2, surface_ref="replacement", handoff_locator=self.locator))
        original = h.store.history()[-1]
        replay = h.store.apply({
            "kind": original["kind"], "event_id": original["event_id"], "data": original["data"],
            "expected_revision": original["revision"] - 1, "chief_id": original["chief_id"],
        })
        self.assertFalse(replay["committed"])
        self.assertFalse(replay["external_attempt_once"])
        h.emit("chief_bootstrap_readback", generation=2, attempt_id=first["event_id"],
               surface_ref=first["surface_ref"], outcome="absent", checked_at=h.at,
               evidence="Sole fixture sender observed that Send was never invoked")
        second = h.sent(2, surface_ref="replacement", handoff_locator=self.locator)
        self.assertNotEqual(first["event_id"], second["event_id"])
        self.assertNotEqual(first["message_sha256"], second["message_sha256"])
        attempts = h.reopen().status()["chief"]["generations"]["2"]["attempts"]
        self.assertEqual([(row["event_id"], row["outcome"]) for row in attempts],
                         [(first["event_id"], "absent"), (second["event_id"], "unknown")])
        self.assertEqual(h.store.packet(kind="chief-bootstrap", generation=2), self.packet)

    def test_delivery_and_adoption_bind_exact_envelope_full_bytes_archive_and_source(self):
        h = self.harness
        self.locator.update(source_runtime="/fixture/original", coordinator_runtime="/fixture/coordinator",
                            coordinator_wheel_sha256="ab" * 32)
        sent = h.sent(2, handoff_locator=self.locator)
        message = sent["message"].encode()
        envelope = json.loads(message)
        self.assertLessEqual(len(message), 16_384)
        self.assertLess(len(json.dumps(sent, ensure_ascii=False).encode()), 18_000)
        self.assertEqual(sent["message_sha256"], digest(message))
        self.assertEqual((envelope["schema"], envelope["identity"], envelope["attempt_id"]),
                         ("agentos.chief-bootstrap-ref/v1", self.packet["identity"], sent["event_id"]))
        self.assertEqual(envelope["locator"], self.locator)
        self.assertEqual(envelope["full_message_sha256"], digest(self.full))
        self.assertEqual(envelope["full_message_bytes"], len(self.full))
        self.assertNotIn("packet", sent)
        self.assertNotIn("turnover", envelope)
        self.assertNotIn("full_read_sha256", envelope)

        url = "https://chatgpt.com/c/fixture-referenced-successor"
        delivery = {
            "generation": 2, "attempt_id": sent["event_id"], "surface_ref": sent["surface_ref"],
            "outcome": "delivered", "packet_sha256": self.packet["packet_sha256"], "url": url,
            "user_message_index": 0, "user_ref": "first-user-2", "assistant_ref": "first-assistant-2",
            "accepted_at": h.at, "checked_at": h.at, "evidence": "Observed matching fixture turns",
        }
        self.refused(lambda: h.emit("chief_bootstrap_readback", **delivery))
        self.refused(lambda: h.emit("chief_bootstrap_readback", **delivery, message_sha256=digest(self.full)))
        h.emit("chief_bootstrap_readback", **delivery, message_sha256=digest(message))

        h.store = h.reopen()
        pinned = h.store.packet(kind="chief-bootstrap", generation=2)
        full_read = render(pinned)
        offer = pinned["turnover"]["offer"]
        archive = next(iter(pinned["turnover"]["archives"].values()))
        proof = {
            "packet_sha256": pinned["packet_sha256"], "full_message_sha256": digest(full_read),
            "full_read_sha256": digest(sent["event_id"].encode() + b"\n" + full_read),
            "checkpoint_sha256": offer["checkpoint_sha256"], "archive_sha256": archive["sha256"],
            "checked_at": h.at, "evidence": "Fixture read the packet and recorded receiver archive binding",
        }
        adoption = {
            "generation": 2, "identity": pinned["identity"], "url": url,
            **{key: pinned[key] for key in ("packet_sha256", "profile_sha256", "source_sha256")},
            "source_readback": {**{key: pinned["source"][key] for key in ("implementation_sha256", "policy_sha256")},
                                "checked_at": h.at, "evidence": "Read pinned implementation and policy"},
            "assistant_ref": "first-assistant-2", "capabilities": chief_fixture.CAPS, "checked_at": h.at,
            "evidence": "Fixture successor inspected its controls and historical source",
        }
        self.refused(lambda: h.emit("chief_adopt", **adoption))
        for key in ("packet_sha256", "full_message_sha256", "full_read_sha256", "checkpoint_sha256", "archive_sha256"):
            with self.subTest(key=key):
                self.refused(lambda: h.emit("chief_adopt", **adoption,
                                            handoff_readback={**proof, key: "01" * 32}))
        incomplete_source = {**adoption, "source_readback": {**adoption["source_readback"], "policy_sha256": "02" * 32}}
        self.refused(lambda: h.emit("chief_adopt", **incomplete_source, handoff_readback=proof))
        h.emit("chief_adopt", **adoption, handoff_readback=proof)
        h.emit("handoff_ack", subject="main", evidence="Successor accepted the retained work",
               **{key: offer[key] for key in ("successor_id", "offer_id", "checkpoint_sha256", "nonce")})
        state = h.reopen().status()
        self.assertEqual((state["chief_id"], state["chief"]["generation"]), ("successor", 2))
        old = state["chief"]["generations"]["1"]["helpers"]["roadmap_coord"]["operations"]
        self.assertEqual([(op["id"], op["outcome"]) for op in old], [(self.unresolved, "unknown")])
