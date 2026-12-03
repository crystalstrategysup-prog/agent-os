"""A repinned delivery must still match the canonical QA source."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("qa_sync_test", ROOT / "tools/sync_qa_resources.py")
SYNC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SYNC)


class QAPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.canonical = self.root / "modules/qa"
        (self.canonical / "stand").mkdir(parents=True)
        (self.canonical / "lab.py").write_text("# canonical CLI\n")
        (self.canonical / "stand/protocol.py").write_text("# canonical protocol\n")
        self.resources = self.root / "src/agent_os/resources"
        (self.resources / "contracts").mkdir(parents=True)
        self.manifest = self.resources / "contracts/agentos-modules-v1.json"
        self.manifest.write_text(json.dumps({"modules": {"unchanged": {"version": "old", "pins": []}}}))

    def test_read_only_check_and_explicit_delivery(self):
        self.assertEqual(SYNC.synchronize(self.root)["status"], "FAIL")
        self.assertFalse((self.resources / "qa").exists())
        self.assertEqual(SYNC.synchronize(self.root, apply=True)["status"], "SYNCED")
        self.assertEqual(SYNC.synchronize(self.root)["status"], "PASS")
        self.assertEqual(json.loads(self.manifest.read_text())["modules"]["unchanged"]["version"], "old")

    def test_changed_source_is_not_accepted_by_an_unchanged_resource_pin(self):
        SYNC.synchronize(self.root, apply=True)
        (self.canonical / "lab.py").write_text("# independently changed canonical source\n")
        checked = SYNC.synchronize(self.root)
        self.assertEqual(checked["status"], "FAIL")
        self.assertEqual(checked["changed"], ["lab.py"])

    def test_resource_tampering_cannot_be_hidden_by_its_own_pin(self):
        import hashlib
        SYNC.synchronize(self.root, apply=True)
        changed = self.resources / "qa/lab.py"
        changed.write_text("# different delivered program\n")
        metadata = json.loads(self.manifest.read_text())
        for pin in metadata["modules"]["qa"]["pins"]:
            if pin["path"] == "qa/lab.py":
                pin["sha256"] = hashlib.sha256(changed.read_bytes()).hexdigest()
        self.manifest.write_text(json.dumps(metadata))
        self.assertEqual(SYNC.synchronize(self.root)["status"], "FAIL")

    def test_unknown_delivery_is_retained_and_refuses_partial_update(self):
        SYNC.synchronize(self.root, apply=True)
        retained = self.resources / "qa/retained.py"
        retained.write_text("# retained independent content\n")
        before = (self.resources / "qa/lab.py").read_bytes()
        (self.canonical / "lab.py").write_text("# candidate\n")
        result = SYNC.synchronize(self.root, apply=True)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(retained.exists())
        self.assertEqual((self.resources / "qa/lab.py").read_bytes(), before)

    def test_symlink_is_not_a_valid_source_member(self):
        outside = self.root / "outside.py"
        outside.write_text("# another owner\n")
        (self.canonical / "outside.py").symlink_to(outside)
        with self.assertRaises(ValueError):
            SYNC.synchronize(self.root, apply=True)
        self.assertEqual(outside.read_text(), "# another owner\n")


if __name__ == "__main__":
    unittest.main()
