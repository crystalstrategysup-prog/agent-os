"""Protocol-4 integration: real fixture repair and public Store, synthetic provider observations."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import test_session_chief_pipeline_acceptance as parent_fixture
import test_session_chief_profile as profile_fixture

import agent_os
from agent_os.safeio import GateError
from agent_os.session_orchestration import (
    chief_helpers,
    chief_profile,
    chief_profile_review,
    children,
    lifecycle,
    model,
    store,
)

ROLES, CONTROLS = profile_fixture.ROLES, profile_fixture.CONTROLS


def sha(b):
    return hashlib.sha256(b).hexdigest()


def digest(o):
    return sha(
        json.dumps(
            o, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    )


def run():
    h = profile_fixture.MainChief()
    h.setUp()
    rejected = {}

    def refuse(key, fn, *codes):
        revision = h.store.status()["revision"]
        try:
            fn()
        except GateError as exc:
            code = str(exc)
            assert code in codes, (key, code, codes)
            assert h.store.status()["revision"] == revision
            rejected[key] = code
        else:
            raise AssertionError("accepted invalid operation: " + key)

    try:
        p = parent_fixture.ChiefPipelineAcceptance()
        p.root, p.now, p.store = h.root, h.now, h.store
        p.source = {
            "base": "71" * 20,
            "worktree": "trees/catalog",
            "canary": {"path": "fixtures/prices", "sha256": sha(b"12\n")},
        }
        p.requirements = {
            "source": ["base", "worktree", "canary"],
            "capabilities": ["linux"],
        }
        expected = h.root / "expected-label.txt"
        expected.write_bytes(b"BLUE")
        h.start()
        state = h.store.status()
        assert (
            state["protocol_version"] == 4 and state["chief_adoption"]["source_adopted"]
        )
        launches = {}
        for role, instruction in zip(
            ROLES,
            (
                "Find ready disjoint B and blocked dependency C.",
                "Check whether input map for D has been supplied.",
                "Compare independent expected-label.txt with catalog/labels once available.",
            ),
            strict=True,
        ):
            launch = h.emit(
                "chief_helper_intent",
                generation=1,
                role=role,
                action="spawn_agent",
                instruction=instruction,
            )
            assert {k: launch["arguments"][k] for k in CONTROLS} == CONTROLS
            assert launch["arguments"]["task_name"] == role
            h.emit("chief_helper_readback", **h.native_receipt(launch, role))
            launches[role] = launch
        r, c, e = ROLES

        def result(role, op, number, msg, evidence):
            return h.returned(
                role,
                op,
                episode=number,
                summary=msg,
                evidence=evidence,
                report_sha256=sha((msg + "\n" + evidence).encode()),
            )

        def apply_use(role, num, report, decision, why):
            return h.emit(
                "chief_use",
                generation=1,
                role=role,
                episode=num,
                result_id=report["event_id"],
                disposition="applied",
                decision_event=decision["event_id"],
                reason=why,
                evidence="Observed " + why,
            )

        rr = result(
            r,
            launches[r],
            1,
            "B is independent; C needs corrected A",
            "B writes catalog/prices; C reads accepted label",
        )
        cr = result(
            c,
            launches[c],
            1,
            "D cannot proceed without the zone mapping",
            "No zone-map input in this fixture",
        )
        plan = h.emit(
            "roadmap",
            items=[
                p.spec("a", "catalog/labels"),
                p.spec("b", "catalog/prices"),
                p.spec("c", "catalog/guide", ["a"]),
                p.spec("d", "zones"),
            ],
        )
        apply_use(
            r,
            1,
            rr,
            plan,
            "Recorded A, independently ready B, dependent C and D in the roadmap",
        )
        hold = h.emit(
            "roadmap_block",
            item_id="d",
            reason="Required zone mapping missing",
            owner="source-owner",
            next_action="Obtain the exact pinned zone mapping",
            evidence="Verified fixture manifest omits the mapping",
        )
        apply_use(
            c,
            1,
            cr,
            hold,
            "Place only D on hold until the source owner supplies its input",
        )
        for lane in ("chat-color", "work-repair"):
            p.hire(lane)
        p.bind("a", "chat-color")
        p.start("a", "chat-color")
        p.bind("b", "chat-color")
        refuse(
            "hired-result-without-native-worker",
            lambda: h.emit("result", **p.result_data("a")),
            "sessions_parent_native_result_required",
        )
        physical_red = p.delegated_output("a", b"RED", "medium")
        def publish_and_route(task, artifact_sha, done, successor=None):
            packet = p.store.packet(task)
            parent_id = packet["identity"]["parent_id"]
            report = {
                "parent_url": p.store.status()["parents"][parent_id]["url"],
                "source_version": packet["base"], "result_version": artifact_sha,
                "artifacts": [{"ref": "catalog/labels", "sha256": artifact_sha}],
                "criteria_done": packet["criteria"] if done else [],
                "criteria_open": [] if done else packet["criteria"],
                "next_eligible": True, "operations": [],
            }
            received = p.store.submit_result({
                "event_id": "result-" + task, "data": {**p.result_data(task), "report": report}})
            unread = p.store.inbox()["unread"]
            assert len(unread) == 1 and unread[0]["result_event_id"] == received["event_id"]
            h.emit("result_handled", task_id=task, result_sha256=unread[0]["result_sha256"],
                   checks=["Compared assigned version, label digest, scope and remaining criteria."],
                   reviewer="evidence_acceptance", next_owner=parent_id if successor else "main",
                   next_action="Start prices" if successor else "Independently verify corrected label",
                   blocked_items=["c"], **({"next_task": successor} if successor else {}))
            return received

        A = publish_and_route("a", physical_red, False, "b")
        assert any(
            a["action"] == "prepare_dispatch" and a.get("task_id") == "b"
            for a in p.store.next()["actions"]
        )
        p.start("b", "chat-color")
        assert h.store.status()["tasks"]["a"]["phase"] == "result"
        refuse(
            "consumer-while-A-unaccepted",
            lambda: h.emit(
                "assign", parent_id="work-repair", roadmap_item="c", task_id="too-early"
            ),
            "sessions_roadmap_dependency_pending",
        )
        refuse(
            "accept-without-independently-reviewed-result",
            lambda: h.emit(
                "accept",
                identity=h.store.packet("a")["identity"],
                verification="Plain operator statement",
                evidence="Visible RED output",
            ),
            "sessions_chief_acceptance_review_required",
        )
        data = h.root / "catalog/labels"
        assert (
            data.read_bytes() == b"RED" and data.read_bytes() != expected.read_bytes()
        )
        er = result(
            e,
            launches[e],
            1,
            "Catalog label is RED; expected BLUE",
            "sha256-" + physical_red,
        )
        unmet = h.emit(
            "roadmap_unmet",
            item_id="a",
            criterion="Fixture matches",
            evidence="Independent read RED vs BLUE",
        )
        apply_use(e, 1, er, unmet, "Recorded the concrete label mismatch against A")
        checks = []

        def verify(task, num, verdict, wrong_result, prior=None):
            args = {
                "generation": 1,
                "role": e,
                "action": "followup_task",
                "review_task": task,
                "instruction": "Read the exact hired RESULT and compare catalog/labels with expected-label.txt",
            }
            op = h.emit("chief_helper_intent", **args)
            t = h.store.status()["tasks"][task]
            wanted = digest(t["receipts"]["result"])
            identity = op["operation"]["identity"]
            assert (
                identity["review_task"] == task and identity["result_sha256"] == wanted
            )
            h.emit("chief_helper_readback", **h.native_receipt(op, e))
            body = {
                "task_id": task,
                "generation": 1,
                "episode": num,
                "result_id": wrong_result,
                "verdict": verdict,
                "evidence": "Reader SHA " + sha(data.read_bytes()),
                "verification": "Independent reader compared actual label and expected BLUE",
            }
            if prior:
                body["resolves"] = [prior["event_id"]]
            refuse(
                task + "-stale-result-id-before-report",
                lambda: h.emit("chief_review", **body),
                "sessions_native_review_return_required",
            )
            observed = data.read_bytes()
            assert (observed == expected.read_bytes()) == (verdict == "pass")
            returned = result(
                e,
                op,
                num,
                "Expected BLUE; observed " + observed.decode(),
                "Byte digests actual="
                + sha(observed)
                + " reference="
                + sha(expected.read_bytes()),
            )
            refuse(
                task + "-stale-result-id-after-report",
                lambda: h.emit("chief_review", **body),
                "sessions_native_review_return_required",
            )
            body["result_id"] = returned["event_id"]
            if prior:
                stale = {**body, "episode": num - 1, "result_id": wrong_result}
                refuse(
                    task + "-older-episode-for-new-result",
                    lambda: h.emit("chief_review", **stale),
                    "sessions_native_review_return_required",
                )
            reviewed = h.emit("chief_review", **body)
            refuse(
                task + "-duplicate-report",
                lambda: h.emit("chief_review", **body),
                "sessions_native_review_return_required",
            )
            apply_use(
                e,
                num,
                returned,
                reviewed,
                "Used the exact bound "
                + task
                + " verification and recorded "
                + verdict,
            )
            checks.append(
                {
                    "task": task,
                    "episode": num,
                    "work_operation": op["event_id"],
                    "first_hired_result": t["receipts"]["result"],
                    "actual_result_digest": wanted,
                    "packet_bound_digest": identity["result_sha256"],
                    "actual_bytes": observed.decode(),
                    "actual_file_sha256": sha(observed),
                    "independent_file_sha256": sha(expected.read_bytes()),
                    "native_report_event": returned["event_id"],
                    "review_event": reviewed["event_id"],
                    "verdict": verdict,
                    "resolves": body.get("resolves", []),
                }
            )
            return reviewed, returned

        fail, red_report = verify("a", 2, "fail", er["event_id"])
        h.emit(
            "return",
            **p.result_data("a"),
            reason="RED must be repaired and reread before acceptance",
        )
        p.bind("a2", "work-repair", "a")
        p.start("a2", "work-repair")
        physical_blue = p.delegated_output("a2", b"BLUE", "high")
        publish_and_route("a2", physical_blue, True)
        h.emit(
            "roadmap_probe",
            item_id="a",
            criterion="Fixture matches",
            outcome="met",
            evidence="Physical replacement catalog/labels now BLUE",
        )
        passed, _ = verify("a2", 3, "pass", red_report["event_id"], fail)
        accepted = h.emit(
            "accept",
            identity=h.store.packet("a2")["identity"],
            verification="Actual BLUE exactly equals frozen reference",
            evidence="Matching SHA " + physical_blue,
        )
        p.bind("consumer", "work-repair", "c")
        # Cold CLI reads the actual store from another interpreter, independent of the event writer.
        cold = [
            sys.executable,
            "-m",
            "agent_os",
            "sessions",
            "status",
            "--root",
            str(h.root),
            "--run",
            "chief-fixture",
        ]
        final = json.loads(
            subprocess.check_output(
                cold,
                cwd=h.root,
                text=True,
                env={
                    **os.environ,
                    "PYTHONPATH": str(Path(agent_os.__file__).resolve().parents[1]),
                },
                timeout=15,
            )
        )
        events = h.store.history()
        order = {item["event_id"]: item["revision"] for item in events}
        timeline = [
            A["event_id"],
            "started-b",
            fail["event_id"],
            "result-a2",
            passed["event_id"],
            accepted["event_id"],
        ]
        assert [order[i] for i in timeline] == sorted(order[i] for i in timeline)
        assert [final["tasks"][k]["phase"] for k in ("a", "a2", "b")] == [
            "returned",
            "accepted",
            "running",
        ]
        assert (
            final["tasks"]["consumer"]["dependencies"] == ["a2"]
            and not final["tasks"]["a2"]["open_reviews"]
        )
        assert len({x["actual_result_digest"] for x in checks}) == 2
        assert (
            final["chief_adoption"]["status"] == "qualified"
            and final["chief_adoption"]["used_count"] == 3
        )
        hired = {
            v["task_id"]: {
                "parent": v["parent_id"],
                "model": v["requested"]["model"],
                "effort": v["requested"]["effort"],
                "native_result": v["result"]["activity_ref"],
            }
            for v in final["children"].values()
        }
        assert (
            hired["a"]["model"] == "gpt-6.2-astra"
            and hired["a2"]["model"] == "gpt-6.2-sol"
        )
        uses = [
            {
                "revision": x["revision"],
                "role": x["data"]["role"],
                "episode": x["data"]["episode"],
                "report": x["data"]["result_id"],
                "decision": x["data"]["decision_event"],
            }
            for x in events
            if x["kind"] == "chief_use"
        ]
        for use in uses:
            assert order[use["report"]] < order[use["decision"]] < use["revision"]
        return {
            "status": "SCOPED PASS",
            "scope": "Public RunStore, genuine local fixture bytes, synthetic provider observations",
            "sources": {
                Path(v.__file__).name: sha(Path(v.__file__).read_bytes())
                for v in (
                    chief_profile,
                    chief_helpers,
                    chief_profile_review,
                    children,
                    lifecycle,
                    model,
                    store,
                )
            },
            "revision": final["revision"],
            "checks": checks,
            "timeline": [{"event": i, "revision": order[i]} for i in timeline],
            "hired_native_results": hired,
            "three_direct_handles": {
                r: final["chief_adoption"]["roles"][r]["provider_id"] for r in ROLES
            },
            "chief_decisions": uses,
            "dropped_wrong_attempts": rejected,
            "final_phases": {k: final["tasks"][k]["phase"] for k in ["a", "a2", "b"]},
            "new_dependency": final["tasks"]["consumer"]["dependencies"],
            "remaining_D": final["roadmap_progress"]["items"]["d"]["status"],
            "cold_cli_projection_equal": final["chief_adoption"]
            == h.store.status()["chief_adoption"],
        }
    finally:
        h.doCleanups()


def test_strict_chief_uses_roles_and_reviews_exact_hired_result_during_parallel_repair():
    result = run()
    assert result["status"] == "SCOPED PASS"
    assert result["remaining_D"] == "blocked"
