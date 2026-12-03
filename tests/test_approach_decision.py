"""Approach feedback from existing stand evidence, independent of release authority."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from agent_os import investigation
from agent_os.investigation import approach_decision
from agent_os.safeio import GateError


def record():
    return {
        "goal": "A user can edit a document and reopen the saved version.",
        "criterion": "web/reopen-current-content",
        "current": {"mechanism": "remote store", "scope": "target/write"},
    }


def observed(evidence, outcome="FAIL", **changes):
    return {
        "criterion": "web/reopen-current-content", "mechanism": "remote store",
        "outcome": outcome, "frontier": "read after restart", "evidence": evidence,
        **changes,
    }


def alternate(scope="isolated/store"):
    return {
        "mechanism": "local transaction", "scope": scope,
        "probe": "save the same fixture, restart, reopen it",
        "prediction": "the committed edit will survive restart",
        "exit_when": "inspect the reopened content against the fixture",
    }


class ApproachDecisionTests(unittest.TestCase):
    def test_receipts_from_different_builds_reopen_the_same_stalled_criterion(self):
        for outcome in ("FAIL", "BLOCKED", "UNKNOWN"):
            request = record()
            request.update(observations=[observed("build-9/result", outcome), observed("build-10/result", outcome)],
                           alternatives=[alternate()])
            saved = deepcopy(request)
            decision = approach_decision(request)
            assert decision["decision"] == "COMPARE"
            assert decision["reason"] == "unchanged_criterion_frontier"
            assert decision["basis"] == ["build-9/result", "build-10/result"]
            assert decision["goal"] == request["goal"] and decision["criterion"] == request["criterion"]
            assert decision["next_probe"] == alternate()
            assert not decision["execution_authorized"] and not decision["user_acceptance_proven"]
            assert request == saved
            assert approach_decision(request) == decision


    def test_different_criterion_improving_frontier_or_new_finding_do_not_force_a_comparison(self):
        request = record()
        for next_row in (
            observed("other-check", criterion="helper/build"),
            observed("second", frontier="new boundary"),
            observed("second", new_finding="independent store read rules out a missing commit"),
            observed("first"),  # a repeated reference is one observation
        ):
            request["observations"] = [observed("first"), next_row]
            assert approach_decision(request)["decision"] == "CONTINUE"
        request["observations"] = [observed("first"), observed("second", "PASS"), observed("first")]
        assert approach_decision(request)["decision"] == "CRITERION_OBSERVED"
        request["observations"].append(observed("third"))
        assert approach_decision(request)["decision"] == "CONTINUE"


    def test_contradicted_prediction_is_reviewed_before_another_failure(self):
        request = record()
        request["observations"] = [observed("independent-control", "CONTRADICTED")]
        assert approach_decision(request)["decision"] == "REFRAME"
        request["alternatives"] = [alternate()]
        assert approach_decision(request)["decision"] == "COMPARE"
        request["observations"].extend([observed("undecided", "UNKNOWN"), observed("again")])
        result = approach_decision(request)
        assert result["decision"] == "COMPARE"
        assert "independent-control" in result["basis"]


    def test_historical_implementation_pin_is_revisable_but_a_scoped_owner_stop_is_preserved(self):
        request = record()
        request.update(boundaries=[{"kind": "implementation", "scope": "target/write", "reference": "old-plan"},
                                   {"kind": "protected", "scope": "target", "reference": "owner/stop"}],
                       alternatives=[alternate("target/write/relabelled")])
        assert approach_decision(request)["decision"] == "HOLD"
        assert approach_decision(request)["next_probe"] is None
        request["alternatives"].append({**alternate(), "mechanism": "disconnected storage"})
        decision = approach_decision(request)
        assert decision["decision"] == "COMPARE" and decision["next_probe"]["scope"] == "isolated/store"
        assert decision["held_boundaries"] == [request["boundaries"][1]]
        request["boundaries"] = request["boundaries"][:1]
        assert approach_decision(request)["next_probe"]["scope"] == "target/write/relabelled"


    def test_global_hold_includes_stand_and_unknown_operation_keeps_exact_reference(self):
        cases = (("protected", "HOLD"), ("unknown_effect", "RECONCILE"), ("unknown_authority", "HOLD"))
        for kind, decision in cases:
            request = record()
            request.update(boundaries=[{"kind": kind, "scope": "*", "reference": "operation/original-21"}],
                           alternatives=[alternate()])
            result = approach_decision(request)
            assert result["decision"] == decision and result["next_probe"] is None
            assert result["held_boundaries"][0]["reference"] == "operation/original-21"
            assert not result["execution_authorized"]


    def test_unclassified_stop_needs_its_source_and_cannot_select_equivalent_target_probe(self):
        request = record()
        request.update(observations=[observed("first", "BLOCKED")], alternatives=[alternate("target/write")])
        decision = approach_decision(request)
        assert decision["decision"] == "REFRAME" and not decision["next_probe"]
        request["observations"].append(observed("second", "BLOCKED"))
        assert approach_decision(request)["next_probe"] is None
        request["alternatives"] = [alternate("isolated/store")]
        assert approach_decision(request)["decision"] == "COMPARE"


    def test_tried_alternative_not_scheduled_again_by_reopening_report(self):
        request = record()
        request.update(observations=[observed("one"), observed("two"),
                                     observed("candidate", mechanism="local transaction", probe=alternate()["probe"])],
                       alternatives=[alternate()])
        assert approach_decision(request)["decision"] == "REFRAME"
        request["alternatives"][0]["probe"] = "observe durable data immediately before restart"
        assert approach_decision(request)["decision"] == "COMPARE"


    def test_unidentified_old_probe_does_not_exclude_every_new_discriminating_probe(self):
        request = record()
        request.update(observations=[observed("previous", mechanism="local transaction"),
                                     observed("disproof", "CONTRADICTED")],
                       alternatives=[alternate()])
        self.assertEqual(approach_decision(request)["decision"], "COMPARE")

    def test_ambiguous_or_unbound_input_is_a_controlled_refusal(self):
        cases = [
            {"alternatives": [{**alternate(), "mechanism": "REMOTE STORE"}]},
            {"alternatives": [{**alternate(), "prediction": ""}]},
            {"observations": [observed("first"), observed("first", "PASS")]},
            {"observations": [observed("first", "SUCCESS")]},
            {"boundaries": [{"kind": "unknown_effect", "scope": "target/write"}]},
            {"boundaries": [{"kind": "unknown_authority", "scope": "target//write", "reference": "source"}]},
            {"current": {"mechanism": "remote store", "scope": "*"}},
        ]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(GateError):
                approach_decision({**record(), **changes})

    def test_maximum_qa_identifiers_preserve_case_and_do_not_collapse_distinct_targets(self):
        request = record()
        scope = "/".join(["A" * 120, "Mac" + "T" * 117, "Q" * 120])
        request["current"]["scope"] = scope
        request["boundaries"] = [{"kind": "protected", "scope": scope, "reference": "owner/current"}]
        request["alternatives"] = [alternate(scope.lower())]
        decision = approach_decision(request)
        assert decision["decision"] == "COMPARE" and decision["next_probe"]["scope"] == scope.lower()
        assert decision["held_boundaries"][0]["scope"] == scope


    def test_stdin_plan_is_read_only_and_returns_no_execution_authority(self):
        request = record()
        request.update(observations=[observed("a"), observed("b")], alternatives=[alternate()])
        package_root = Path(investigation.__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run(
                [sys.executable, "-B", "-m", "agent_os.investigation", "--approach-plan", "-"],
                input=json.dumps(request), text=True, capture_output=True, cwd=work, check=True,
                env={**os.environ, "PYTHONPATH": str(package_root)}, timeout=10,
            )
            assert json.loads(result.stdout) == approach_decision(request)
            assert list(Path(work).iterdir()) == []
