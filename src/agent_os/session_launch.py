"""Provider-neutral, explicit admission for new worker sessions.

This is a dispatch boundary, not a permission grant or an OS sandbox. The
provider and target guard are trusted integrations; self-written receipts alone
cannot establish live permissions, fencing or business authority.
"""

from __future__ import annotations

import copy
import json
import re
import time
import uuid
from pathlib import Path
from typing import Callable, Protocol

from .safeio import GateError, atomic_json, digest, lock, read_json, sha, within


class LaunchError(GateError):
    def __init__(self, code: str, *, status: str = "MISMATCH", receipt: dict | None = None):
        self.code = code
        self.status = status
        self.receipt = receipt or {}
        super().__init__("session_launch:" + status + ":" + code)


class LaunchProvider(Protocol):
    def describe(self, request: dict, attempt: str) -> dict: ...
    def create(self, request: dict, attempt: str) -> dict: ...
    def probe(self, request: dict, startup: dict, attempt: str) -> dict: ...
    def dispatch(self, request: dict, startup: dict, envelope: str) -> dict: ...


def probe_budget_seconds(request: dict) -> int:
    """Finite request-bound observation budget; absence preserves the 45s default."""
    value = request.get("probe_budget_seconds", 45)
    if type(value) is not int or not 1 <= value <= 240:
        raise LaunchError("bounded_probe_budget_required")
    return value


def validate_request(request: dict) -> None:
    if not isinstance(request, dict) or request.get("schema") != "agentos.session-launch/v1":
        raise LaunchError("request_required", status="UNKNOWN")
    try:
        size = len(json.dumps(request, ensure_ascii=False))
    except (ValueError, TypeError, RecursionError) as exc:
        raise LaunchError("request_not_json_data") from exc
    probe_budget_seconds(request)
    if size > 64000:
        raise LaunchError("request_size_limit")
    for key in ("launch_id", "original_goal", "scope", "authority"):
        if not isinstance(request.get(key), str) or not request[key].strip():
            raise LaunchError("request_field_required:" + key, status="UNKNOWN")
    if len(request["launch_id"]) > 200 or len(request["original_goal"]) > 20000:
        raise LaunchError("request_field_size_limit")
    if not isinstance(request.get("context"), dict) or not isinstance(request.get("acceptance"), list) or not 1 <= len(request["acceptance"]) <= 64 or any(not isinstance(a, str) or not a.strip() for a in request["acceptance"]):
        raise LaunchError("retained_context_and_acceptance_required", status="UNKNOWN")
    if not isinstance(request.get("workspace"), str) or not Path(request["workspace"]).is_absolute():
        raise LaunchError("absolute_workspace_required")
    if not isinstance(request.get("autonomous_ordinary_work"), bool):
        raise LaunchError("ordinary_work_mode_required", status="UNKNOWN")
    caps = request.get("required_capabilities")
    if not isinstance(caps, list) or not 1 <= len(caps) <= 32 or any(not isinstance(c, str) or not c for c in caps) or len(caps) != len(set(caps)):
        raise LaunchError("required_capabilities_invalid")
    executor = request.get("executor")
    if not isinstance(executor, dict) or any(not isinstance(executor.get(k), str) or not executor[k].strip() for k in ("id", "provider", "owner_approved_ref")):
        raise LaunchError("owner_selected_executor_required", status="UNKNOWN")
    gates = request.get("target_gates")
    if not isinstance(gates, list) or len(gates) > 32 or any(not isinstance(g, str) or not g for g in gates):
        raise LaunchError("target_gate_inventory_required", status="UNKNOWN")
    if request.get("transfer") is not None:
        transfer = request["transfer"]
        if not isinstance(transfer, dict) or not transfer.get("source_session"):
            raise LaunchError("transfer_source_required", status="UNKNOWN")
        source_path = Path(str(transfer.get("source_workspace", "")))
        source = source_path.resolve()
        destination = Path(request["workspace"]).resolve()
        if not source_path.is_absolute() or source == destination or source in destination.parents or destination in source.parents:
            raise LaunchError("transfer_source_must_be_disjoint")
        if not isinstance(transfer.get("source_snapshot_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", transfer["source_snapshot_sha256"]) or not transfer.get("target"):
            raise LaunchError("transfer_snapshot_and_target_required", status="UNKNOWN")


def _observation(request: dict, observation: dict, attempt: str, *, startup: bool, clock: Callable[[], float]) -> None:
    if not isinstance(observation, dict):
        raise LaunchError("effective_metadata_missing", status="UNKNOWN")
    expected_source = "provider_startup" if startup else "provider_effective"
    if observation.get("source") != expected_source or observation.get("attempt_id") != attempt:
        raise LaunchError("copied_or_unbound_metadata", status="UNKNOWN")
    observed = observation.get("observed_at")
    if not isinstance(observed, (int, float)) or isinstance(observed, bool) or not 0 <= clock() - observed <= 60:
        raise LaunchError("stale_effective_metadata", status="UNKNOWN")
    for key in ("executor_id", "provider", "connection_id", "workspace", "sandbox", "approval_policy"):
        if observation.get(key) is None or observation.get(key) == "" or (isinstance(observation.get(key), str) and observation[key].lower() in {"unknown", "unavailable", "unset"}):
            raise LaunchError("effective_metadata_missing:" + key, status="UNKNOWN")
    if observation["executor_id"] != request["executor"]["id"] or observation["provider"] != request["executor"]["provider"]:
        raise LaunchError("executor_identity_mismatch")
    if observation["workspace"] != request["workspace"]:
        raise LaunchError("workspace_mismatch")
    if request["autonomous_ordinary_work"]:
        if observation.get("ordinary_commands") == "interactive":
            raise LaunchError("ordinary_commands_require_interactive_approval")
        if observation.get("ordinary_commands") not in {"noninteractive", "within_policy"}:
            raise LaunchError("ordinary_command_mode_unknown", status="UNKNOWN")
    capabilities = observation.get("capabilities", {})
    for capability in request["required_capabilities"]:
        state = capabilities.get(capability)
        if state is False:
            raise LaunchError("insufficient_capability:" + capability)
        if state is not True:
            raise LaunchError("capability_metadata_unknown:" + capability, status="UNKNOWN")
    if startup and not observation.get("session_id"):
        raise LaunchError("startup_session_missing", status="UNKNOWN")


def _targets(request: dict, guard: Callable[[dict, str], dict] | None, phase: str, attempt: str, clock: Callable[[], float]) -> None:
    if not request["target_gates"] and request.get("transfer") is None:
        return
    if guard is None:
        raise LaunchError("independent_target_readback_required", status="UNKNOWN")
    record = guard(copy.deepcopy(request), phase)
    if not isinstance(record, dict) or record.get("request_sha256") != digest(request) or record.get("phase") != phase:
        raise LaunchError("target_readback_not_bound", status="UNKNOWN")
    if record.get("source") != "target_readback" or record.get("attempt_id") != attempt:
        raise LaunchError("target_readback_not_current", status="UNKNOWN")
    observed = record.get("observed_at")
    if not isinstance(observed, (float, int)) or isinstance(observed, bool) or not 0 <= clock() - observed <= 60:
        raise LaunchError("target_readback_stale", status="UNKNOWN")
    for name in request["target_gates"]:
        gate = record.get("gates", {}).get(name, {})
        if gate.get("status") != "PASS" or not gate.get("evidence_ref"):
            raise LaunchError("target_gate_unsatisfied:" + name, status="BLOCKED")
    transfer = request.get("transfer")
    if transfer is not None:
        state = record.get("transfer", {})
        if state.get("source_session") != transfer["source_session"]:
            raise LaunchError("transfer_reconciliation_not_bound", status="UNKNOWN")
        if state.get("old_writer") not in {"stopped_and_reconciled", "fenced_and_reconciled"} or not state.get("fence_evidence_ref"):
            raise LaunchError("old_writer_reconciliation_required", status="BLOCKED")
        if state.get("source_workspace") != transfer["source_workspace"] or state.get("isolated_workspace") != request["workspace"] or not state.get("isolation_evidence_ref") or state.get("isolated_snapshot_sha256") != transfer["source_snapshot_sha256"]:
            raise LaunchError("source_isolation_not_verified", status="BLOCKED")
        if state.get("lease_holder") != request["launch_id"] or state.get("lease_status") != "held" or not state.get("lease_evidence_ref") or state.get("lease_target") != transfer["target"] or state.get("lease_scope_sha256") != digest([request["scope"], request["authority"]]):
            raise LaunchError("destination_lease_required", status="BLOCKED")


class LaunchJournal:
    """Crash-visible one-shot launch journal, separate from business authority."""

    def __init__(self, home: Path, launch_id: str):
        self.home = home
        self.path = within(home, "state/session-launch/" + digest(launch_id) + ".json")
        self.lock_path = within(home, "state/session-launch.lock")

    def reserve(self, request: dict, attempt: str) -> None:
        with lock(self.lock_path):
            if self.path.exists():
                previous = read_json(self.path)
                if previous.get("request_sha256") != digest(request):
                    raise LaunchError("launch_id_reused_for_different_request")
                if previous.get("provider_mutation_started"):
                    raise LaunchError("previous_launch_requires_reconciliation", status="UNKNOWN", receipt=previous)
            atomic_json(self.path, {"schema": "agentos.session-launch-receipt/v1", "attempt_id": attempt,
                                    "request_sha256": digest(request), "phase": "RESERVED", "provider_mutation_started": False})

    def save(self, receipt: dict) -> None:
        with lock(self.lock_path):
            previous = read_json(self.path)
            if previous.get("attempt_id") != receipt["attempt_id"]:
                raise LaunchError("concurrent_launch_attempt", status="UNKNOWN")
            atomic_json(self.path, receipt)


def _method_bytes(value: object, limit: int, code: str) -> bytes:
    """Check the supplied text against its own bounds and digest, without opening a path."""
    if not isinstance(value, dict) or not isinstance(value.get("content"), str):
        raise LaunchError(code)
    try:
        raw = value["content"].encode("utf-8")
    except UnicodeEncodeError as exc:
        raise LaunchError(code) from exc
    if (not value["content"].strip() or len(raw) > limit or type(value.get("content_bytes")) is not int
            or value["content_bytes"] != len(raw) or value.get("content_sha256") != sha(raw)):
        raise LaunchError(code)
    return raw


def _check_planning_method(method: object) -> None:
    from .planning import METHOD
    from .work_module import MAX_METHOD_BYTES

    code = "retained_codex_planning_source_invalid"
    _method_bytes(method, MAX_METHOD_BYTES, code)
    if method.get("source") != "docs/PROCESS.md#" + METHOD:
        raise LaunchError(code)


def _check_hygiene_method(method: object) -> None:
    from .engineering_guidance import HYGIENE_METHOD, MAX_SECTION_BYTES

    code = "retained_codex_hygiene_source_invalid"
    _method_bytes(method, MAX_SECTION_BYTES, code)
    if method.get("source") != "docs/PROCESS.md#" + HYGIENE_METHOD:
        raise LaunchError(code)


def _check_retained_guidance(guidance: object) -> None:
    from .engineering_guidance import MAX_CONTENT_BYTES

    code = "retained_codex_foundation_guidance_invalid"
    raw = _method_bytes(guidance, MAX_CONTENT_BYTES, code)
    if (guidance.get("schema") != "agentos.engineering-guidance/v1" or guidance.get("status") != "MATERIALIZED"
            or not re.fullmatch(r"docs/PROCESS[.]md#[a-z0-9-]+", str(guidance.get("source", "")))
            or not re.fullmatch(r"[0-9a-f]{64}", str(guidance.get("document_sha256", "")))):
        raise LaunchError(code)
    # Early v1 receipts contain a single full method without a sections array.
    if "sections" in guidance:
        sections = guidance["sections"]
        if not isinstance(sections, list) or not 1 <= len(sections) <= 2:
            raise LaunchError(code)
        pos = 0
        for index, row in enumerate(sections):
            if index:
                if raw[pos:pos + 2] != b"\n\n":
                    raise LaunchError(code)
                pos += 2
            if (not isinstance(row, dict) or type(row.get("content_bytes")) is not int
                    or not 0 < row["content_bytes"] <= len(raw) - pos
                    or not re.fullmatch(r"docs/PROCESS[.]md#[a-z0-9-]+", str(row.get("source", "")))):
                raise LaunchError(code)
            end = pos + row["content_bytes"]
            if sha(raw[pos:end]) != row.get("content_sha256"):
                raise LaunchError(code)
            pos = end
        if pos != len(raw) or sections[-1]["source"] != guidance["source"]:
            raise LaunchError(code)
    plan = guidance.get("planning")
    if isinstance(plan, dict) and {"content", "content_bytes", "content_sha256"} & plan.keys():
        _check_planning_method(plan)
    if "workspace_hygiene" in guidance:
        _check_hygiene_method(guidance["workspace_hygiene"])
        from .engineering_guidance import PLANNING_METHODS

        if guidance["source"] in {"docs/PROCESS.md#" + method for method in PLANNING_METHODS}:
            # New hygiene-bearing entry carriers retain their planning body.
            # Historical selected-only causal/law/instrument carriers remain valid.
            _check_planning_method(plan)


def check_retained_codex_context(context: dict) -> bool:
    """Return whether the caller supplied a self-consistent retained method."""
    from . import work_module

    work = context.get("work")
    frozen = False
    if isinstance(work, dict) and "external_journal" in work:
        try:
            work_module.checked_snapshot(work)
        except (GateError, UnicodeError) as exc:
            raise LaunchError("retained_codex_work_snapshot_invalid") from exc
        frozen = True
    if "foundation_guidance" in context:
        _check_retained_guidance(context["foundation_guidance"])
        frozen = True
    if "project_planning_method" in context:
        _check_planning_method(context["project_planning_method"])
        frozen = True
    if "workspace_hygiene" in context:
        _check_hygiene_method(context["workspace_hygiene"])
        # A new hygiene-only carrier cannot suppress the established planning
        # admission or justify silently mixing in a newer installed policy.
        if not frozen:
            raise LaunchError("retained_codex_hygiene_context_incomplete")
    return frozen


def launch(request: dict, provider: LaunchProvider, *,
           target_guard: Callable[[dict, str], dict] | None = None,
           dispatch_claim: Callable[[], None], journal: LaunchJournal | None = None,
           fresh_codex_task: bool = False,
           clock: Callable[[], float] = time.time) -> dict:
    """Admit, create, probe and dispatch once; never change settings or retry.

    The target guard receives a private `_launch_attempt_id` in its request copy
    so a fresh response can bind itself to this call. It must hash the original
    request with that transport-only key removed. No third-party target gate is
    inferred from an empty gate list: that inventory belongs to the task contract.
    """
    validate_request(request)
    request = copy.deepcopy(request)
    context = request["context"]
    # Produce an instruction carrier without changing the authorized request or
    # its target-gate digest. A transfer or frozen source keeps its own revision.
    retained = check_retained_codex_context(context) if fresh_codex_task else False
    if fresh_codex_task and not request.get("transfer") and not retained:
        from .engineering_guidance import load
        from .planning import METHOD

        guidance = load(METHOD)
        context = {**context, "project_planning_method": guidance["planning"],
                   "workspace_hygiene": guidance["workspace_hygiene"]}
    contract = {key: request.get(key) for key in ("scope", "acceptance", "authority", "target_gates", "transfer")}
    contract["context"] = context
    envelope = request["original_goal"] + "\n\nRetained task contract (no additional authority):\n" + json.dumps(
        contract, ensure_ascii=False, sort_keys=True)
    attempt = str(uuid.uuid4())
    if journal:
        journal.reserve(request, attempt)
    receipt = {"schema": "agentos.session-launch-receipt/v1", "attempt_id": attempt,
               "request_sha256": digest(request), "goal_sha256": digest(request["original_goal"]),
               "authority_sha256": digest(request["authority"]), "provider_mutation_started": False,
               "phase": "PREFLIGHT", "work_accepted": False, "trace": []}

    def phase(value: str) -> None:
        receipt["phase"] = value
        receipt["trace"].append(value)
        if journal:
            journal.save(receipt)

    observation = None
    if journal and request["executor"]["provider"] == "codex-app-server-stdio":
        from . import codex_evidence
        try:
            observation = codex_evidence.begin(journal.home, "session_launch", [journal.path.stem, attempt],
                                               journal.path, request, context=context, checkpoint=digest(request))
        except codex_evidence.STORE_ERRORS as exc:
            raise LaunchError("codex_evidence_begin_unavailable", status="BLOCKED", receipt=receipt) from exc

    guard = None
    if target_guard:
        def guard(bound_request: dict, guard_phase: str) -> dict:
            bound_request["_launch_attempt_id"] = attempt
            return target_guard(bound_request, guard_phase)

    try:
        description = provider.describe(copy.deepcopy(request), attempt)
        explicit_read_only = description.get("source") == "provider_read_only_admission"
        if explicit_read_only:
            # Only a read-only terminal worker may defer unset optional config to
            # startup. No model turn or capability probe happens before readback.
            if (request["executor"]["provider"] != "codex-app-server-stdio"
                    or request["executor"].get("approved_sandbox") != "read-only"
                    or request["required_capabilities"] != ["filesystem_read"]
                    or description.get("attempt_id") != attempt or description.get("workspace") != request["workspace"]
                    or not description.get("connection_id")):
                raise LaunchError("read_only_admission_mismatch")
        else:
            _observation(request, description, attempt, startup=False, clock=clock)
        receipt["preflight"] = description
        _targets(request, guard, "before_create", attempt, clock)
        phase("ADMITTED_FOR_STARTUP_ONLY")
        receipt["provider_mutation_started"] = True
        phase("CREATING")
        startup = provider.create(copy.deepcopy(request), attempt)
        receipt["session_id"] = startup.get("session_id") if isinstance(startup, dict) else None
        _observation(request, startup, attempt, startup=True, clock=clock)
        for key in ("connection_id", "sandbox", "approval_policy"):
            if explicit_read_only and key == "sandbox":
                if startup[key] != "read-only":
                    raise LaunchError("read_only_startup_policy_mismatch")
                continue
            if explicit_read_only and key == "approval_policy" and description[key] is None:
                continue
            if startup[key] != description[key]:
                raise LaunchError("startup_changed:" + key)
        receipt["startup"] = startup
        phase("STARTUP_READBACK_VERIFIED")
        probe = provider.probe(copy.deepcopy(request), startup, attempt)
        receipt["probe"] = probe
        if not isinstance(probe, dict) or probe.get("source") != "provider_tool_evidence" or probe.get("attempt_id") != attempt or probe.get("session_id") != startup["session_id"] or not probe.get("turn_id"):
            raise LaunchError("probe_evidence_missing", status="UNKNOWN")
        if probe.get("status") != "PASS" or set(probe.get("capabilities", [])) != set(request["required_capabilities"]):
            raise LaunchError("harmless_probe_failed", status="BLOCKED")
        proofs = probe.get("proofs", [])
        if not isinstance(proofs, list) or {p.get("capability") for p in proofs if isinstance(p, dict) and p.get("status") == "PASS" and p.get("evidence_ref")} != set(request["required_capabilities"]):
            raise LaunchError("probe_tool_proofs_missing", status="UNKNOWN")
        phase("RUNNABLE")
        _targets(request, guard, "before_dispatch", attempt, clock)
        dispatch_claim()
        if fresh_codex_task or "assignment" in context:
            receipt["outbound_envelope_sha256"] = sha(envelope.encode("utf-8"))
        phase("DISPATCHING")
        work = provider.dispatch(copy.deepcopy(request), startup, envelope)
        receipt["work"] = work
        phase("DISPATCH_OBSERVED")
        return receipt
    except LaunchError as exc:
        if exc.receipt and exc.receipt is not receipt:
            # Provider adapters expose normalized failure metadata here, such
            # as an actual thread created before startup binding was refused.
            # Keep it for reconciliation instead of losing the thread identity.
            receipt["provider_failure"] = copy.deepcopy(exc.receipt)
        receipt["status"], receipt["error"] = exc.status, exc.code
        phase("STOPPED")
        exc.receipt = receipt
        raise
    except GateError as exc:
        receipt["status"], receipt["error"] = "BLOCKED", str(exc)
        phase("STOPPED")
        raise LaunchError("independent_dispatch_gate_refused", status="BLOCKED", receipt=receipt) from exc
    except (OSError, TimeoutError, ValueError) as exc:
        receipt["status"] = "UNKNOWN" if receipt["provider_mutation_started"] else "UNAVAILABLE"
        receipt["error"] = type(exc).__name__
        phase("OUTCOME_REQUIRES_RECONCILIATION" if receipt["provider_mutation_started"] else "STOPPED")
        raise LaunchError("provider_io_unresolved", status=receipt["status"], receipt=receipt) from exc
    finally:
        if observation and receipt["phase"] in ("DISPATCH_OBSERVED", "STOPPED", "OUTCOME_REQUIRES_RECONCILIATION"):
            try:
                codex_evidence.finish_launch(journal.home, observation, receipt)
            except codex_evidence.STORE_ERRORS:
                # Keep the provider outcome; BEGIN and canonical journal survive.
                receipt["codex_evidence"] = codex_evidence.warning(observation)
