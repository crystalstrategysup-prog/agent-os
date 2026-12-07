"""A question's evidence depth is portable across engineering scopes and causes no collection."""
import json
import unittest
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent_os import cli, microscope_module
from agent_os.safeio import GateError

QUESTION = "Why is confirmation missing after retry?"


def status(*args):
    buf = StringIO()
    with redirect_stdout(buf):
        code = cli.main(["microscope", "status", *args])
    return code, json.loads(buf.getvalue())


class MicroscopeDepthTests(unittest.TestCase):
    def test_question_is_optional_and_a_new_question_defaults_to_observation(self):
        ordinary = microscope_module.describe_context()
        self.assertIsNone(ordinary["investigation"])
        self.assertIsNone(ordinary["requested_evidence"])
        self.assertEqual(ordinary["default_depth"], 1)
        selected = microscope_module.describe_context(investigation={"question": QUESTION})
        self.assertEqual(selected["investigation"], {"question": QUESTION, "depth": 1})
        self.assertIn("observation", selected["requested_evidence"])
        code, result = status("--question", QUESTION)
        self.assertEqual(code, 0)
        self.assertEqual(result["investigation"], selected["investigation"])

    def test_evidence_follows_the_carried_question_across_development_levels(self):
        anchors = ("observation", "boundary", "scenario", "prediction", "independent")
        for depth, expected in enumerate(anchors, start=1):
            investigation = {"question": QUESTION, "depth": depth}
            for level in (1, 5):
                with self.subTest(depth=depth, development=level):
                    development = {"level": level, "scope": "confirmation"}
                    current = microscope_module.describe_context(development, investigation=investigation)
                    self.assertEqual(current["investigation"], investigation)
                    self.assertIn(expected, current["requested_evidence"])
                    self.assertEqual(current["development"], development)
                    self.assertEqual(current["writes"], [])
                    self.assertFalse(current["collection_started"])
                    self.assertFalse(current["claims_verified"])
                    investigation = json.loads(json.dumps(current["investigation"]))

    def test_reject_invalid_question_or_depth(self):
        invalid = [None, {}, {"question": " "}, {"question": "x" * 4001}, {"question": "bad\x00"},
                   {"question": QUESTION, "scope": "module"}]
        invalid.extend({"question": QUESTION, "depth": depth} for depth in (None, False, True, 0, 6, 3.0, "5"))
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(GateError):
                microscope_module.normalize_investigation(value)

    def test_status_selects_depth_without_engine_or_user_state(self):
        with TemporaryDirectory() as tmp, chdir(tmp), patch.object(microscope_module, "_load_engine") as engine:
            code, result = status("--question", QUESTION, "--depth", "5")
            self.assertEqual(code, 0)
            self.assertEqual(result["investigation"], {"question": QUESTION, "depth": 5})
            self.assertTrue(result["pins_verified"])
            self.assertIn("independent", result["requested_evidence"])
            self.assertFalse(result["collection_started"])
            self.assertFalse(result["claims_verified"])
            self.assertEqual(result["writes"], [])
            self.assertEqual(list(Path(tmp).iterdir()), [])
            engine.assert_not_called()

    def test_status_refuses_unbound_or_invalid_depth(self):
        cases = [(["--depth", "3"], "microscope_question_required"),
                 (["--question", QUESTION, "--depth", "0"], "microscope_depth_must_be_1_to_5"),
                 (["--question", QUESTION, "--depth", "6"], "microscope_depth_must_be_1_to_5")]
        for args, expected_reason in cases:
            with self.subTest(args=args):
                code, failure = status(*args)
                self.assertEqual(code, 2)
                self.assertEqual(failure["reason"], expected_reason)
                self.assertEqual(failure["writes"], [])
