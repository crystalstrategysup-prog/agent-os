"""Built-in instrument delivery and binding, not proof of observed execution."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import subprocess

import pytest

from agent_os import cli, context_gate, microscope_module, project, project_diagnostics
from agent_os import engineering_guidance as guidance, workflow
from agent_os.config import AgentOSPaths
from agent_os.safeio import GateError, filemap, sha
from test_development_levels import choice, enter, request
from test_diagnostic_context import bound, finish_result, run_args
from test_foundation import setup as setup


def method_body(raw, method):
    start = f"<!-- agentos:{method}:start -->"
    end = f"<!-- agentos:{method}:end -->"
    return raw.decode().split(start, 1)[1].split(end, 1)[0].strip()


def receipt(capsule):
    return {**{name: capsule[name]
               for name in ("session_id", "turn_id", "capsule_sha256")},
            "event_kind": "tool_result", "event_ref": "synthetic-context-observation"}


def marked(method, text):
    return f"<!-- agentos:{method}:start -->\n{text}\n<!-- agentos:{method}:end -->"


def copied_module(tmp_path, monkeypatch):
    """Only own module pins are copied; unrelated catalog entries remain absent."""
    source = microscope_module._RESOURCES
    destination = tmp_path / "packaged-resources"
    manifest = json.loads((source / "contracts/agentos-modules-v1.json").read_text())
    names = [pin["path"] for pin in manifest["modules"]["microscope"]["pins"]]
    for name in ["contracts/agentos-modules-v1.json", *names]:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((source / name).read_bytes())
    monkeypatch.setattr(microscope_module, "_RESOURCES", destination)
    return destination, manifest


@pytest.mark.parametrize("level", [1, 3, 5])
@pytest.mark.parametrize("purpose", ["project-change", "continuation"])
def test_ordinary_engineering_path_delivers_builtin_instrument_without_owner_state(
        tmp_path, monkeypatch, level, purpose):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("Context delivery cannot contact a host or initialize owner state")

    monkeypatch.setattr(AgentOSPaths, "discover", forbidden)
    monkeypatch.setattr(cli, "update_advisory_check", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(microscope_module, "_load_engine", forbidden)
    selected = choice(level, "module:synthetic-catalog")
    req = request(selected, purpose=purpose)
    original_goal = deepcopy(req["goal"])
    before = filemap(tmp_path)
    direct = guidance.load(development=selected)
    routed = workflow.route("project-change", development=selected)
    capsule = context_gate.build(tmp_path / "absent-owner", req)

    assert routed["foundation_guidance"] == capsule["foundation_guidance"] == direct
    instrument = direct["microscope"]
    assert instrument["schema"] == "agentos.microscope-context/v1"
    assert instrument["module_id"] == "microscope"
    assert instrument["module_version"] == "1.0.0"
    assert instrument["profile_schema"] == "crystal-microscope/v1"
    assert instrument["required"] is True and instrument["integral"] is True
    assert instrument["development"] == capsule["development"] == selected
    assert instrument["collection_started"] is False
    assert instrument["claims_verified"] is False
    assert instrument["integrity_checked"] is True and instrument["pins_verified"] is True
    assert instrument["engine_sha256"] == hashlib.sha256(
        (microscope_module._RESOURCES / instrument["engine_path"]).read_bytes()).hexdigest()
    assert instrument["authority_granted"] is False and instrument["writes"] == []
    assert instrument["full_audit_required"] is False
    assert instrument["profile_creation_required"] is False
    assert instrument["method"]["content_loaded"] is False
    assert instrument["method"]["content_sha256"] is None
    assert instrument["method"]["document_sha256"] == sha(guidance.PROCESS_PATH.read_bytes())
    assert instrument["method"]["lookup"][-4:] == [
        "--development-level", str(level), "--development-scope", selected["scope"]]
    assert capsule["goal"] == original_goal

    binding = capsule["microscope_binding"]
    assert binding["instrument"] == "/foundation_guidance/microscope"
    assert binding["question"] == "/goal/original"
    assert binding["scope"] == "/goal/scope"
    assert binding["acceptance"] == "/goal/acceptance"
    assert binding["source_ref"] == "/goal/source_ref"
    assert binding["development"] == "/development"
    assert binding["task_source"] is None and binding["diagnostic"] is None
    assert binding["profile"] is None and binding["profile_unknown_reason"]
    assert binding["execution_evidence"] is None and binding["execution_unknown_reason"]
    assert binding["collection_started"] is binding["claims_verified"] is False
    assert filemap(tmp_path) == before


def test_selected_microscope_method_identifies_actual_loaded_fragment():
    result = guidance.load("crystal-microscope", development=choice(3))
    method = result["microscope"]["method"]
    raw = guidance.PROCESS_PATH.read_bytes()
    fragment = method_body(raw, "crystal-microscope").encode()
    assert method["id"] == "crystal-microscope"
    assert method["source"] == "docs/PROCESS.md#crystal-microscope"
    assert method["document_sha256"] == sha(raw)
    assert method["content_loaded"] is True
    assert method["content_sha256"] == sha(fragment)
    assert method["content_bytes"] == len(fragment)
    assert result["microscope"]["claims_verified"] is False


def test_standalone_laws_do_not_require_an_unselected_method(tmp_path, monkeypatch):
    source = tmp_path / "PROCESS.md"
    source.write_text(marked("solution-integrity", "Retain the original useful result."))
    monkeypatch.setattr(guidance, "PROCESS_PATH", source)
    result = guidance.load("solution-integrity")
    assert result["content"] == "Retain the original useful result."
    assert len(result["sections"]) == 1
    assert result["microscope"]["method"]["content_loaded"] is False
    assert result["microscope"]["method"]["content_sha256"] is None


@pytest.mark.parametrize("level", [1, 3, 5])
def test_builtin_binding_preserves_native_diagnostic_and_saved_return(setup, tmp_path, level):
    root, home, _ = setup
    selected = choice(level, "module:synthetic-catalog")
    task = enter(setup, selected)["task_id"]
    started = project_diagnostics.start(
        root, task, **run_args(root, home, task),
        scope="Selected data chain", reason="Its current execution boundary is unknown.")
    req = bound(root, task)
    before = filemap(root), filemap(home)
    capsule = context_gate.build(tmp_path / "unused-owner", req)
    assert capsule["effective_level"] == 0
    assert capsule["diagnostic"] == started["diagnostic"]["active"]
    assert capsule["foundation_guidance"]["microscope"]["development"] == selected
    assert capsule["foundation_guidance"]["execution"]["return_development"] == selected
    assert capsule["microscope_binding"]["task_source"] == "/development_source"
    assert capsule["microscope_binding"]["diagnostic"] == "/diagnostic"
    assert (filemap(root), filemap(home)) == before
    project_diagnostics.finish(root, task, **run_args(root, home, task), result=finish_result())
    after = context_gate.build(tmp_path / "unused-owner", req)
    assert "effective_level" not in after
    assert after["microscope_binding"]["diagnostic"] is None
    assert after["foundation_guidance"]["microscope"]["development"] == selected
    assert project.load_task(root, task)["answers"]["development"] == selected


@pytest.mark.parametrize("purpose", ["question", "search", "audit", "discovery"])
def test_read_only_fast_path_does_not_depend_on_builtin_instrument(tmp_path, monkeypatch, purpose):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("An ordinary read cannot depend on the engineering instrument")

    monkeypatch.setattr(microscope_module, "describe_context", forbidden)
    monkeypatch.setattr(guidance, "load", forbidden)
    req = request(purpose=purpose)
    req["goal"] = None
    capsule = context_gate.build(tmp_path / "absent-owner", req)
    assert capsule["status"] == "FAST_PATH"
    assert "microscope_binding" not in capsule
    assert workflow.route(purpose)["mode"] == "FAST_PATH"
    assert not (tmp_path / "absent-owner").exists()


def test_changed_instrument_descriptor_invalidates_existing_context_receipt(tmp_path, monkeypatch):
    req = request(choice(3), purpose="continuation")
    original = context_gate.build(tmp_path, req)
    saved_receipt = receipt(original)
    assert context_gate.verify(tmp_path, req, saved_receipt)["status"] == "CURRENT_BINDING_MATCH"
    actual = microscope_module.describe_context

    def revised(*args, **kwargs):
        result = actual(*args, **kwargs)
        result["module_version"] = "1.0.1"
        return result

    monkeypatch.setattr(microscope_module, "describe_context", revised)
    changed = context_gate.build(tmp_path, req)
    assert changed["foundation_guidance"]["content"] == original["foundation_guidance"]["content"]
    assert changed["goal"] == original["goal"]
    assert changed["capsule_sha256"] != original["capsule_sha256"]
    with pytest.raises(GateError, match="context_receipt_binding_mismatch"):
        context_gate.verify(tmp_path, req, saved_receipt)


def test_repinned_actual_engine_bytes_invalidate_previous_context_receipt(tmp_path, monkeypatch):
    resources, manifest = copied_module(tmp_path, monkeypatch)
    req = request(choice(3), purpose="continuation")
    original = context_gate.build(tmp_path / "absent-owner", req)
    instrument = original["foundation_guidance"]["microscope"]
    saved_receipt = receipt(original)
    for name in (instrument["engine_path"], instrument["portable_path"]):
        path = resources / name
        path.write_bytes(path.read_bytes() + b"\n# Synthetic repinned source change.\n")
    for pin in manifest["modules"]["microscope"]["pins"]:
        pin["sha256"] = hashlib.sha256((resources / pin["path"]).read_bytes()).hexdigest()
    (resources / "contracts/agentos-modules-v1.json").write_text(json.dumps(manifest))
    changed = context_gate.build(tmp_path / "absent-owner", req)
    new_instrument = changed["foundation_guidance"]["microscope"]
    assert new_instrument["integrity_checked"] is True
    assert new_instrument["engine_sha256"] != instrument["engine_sha256"]
    assert changed["goal"] == original["goal"]
    assert changed["foundation_guidance"]["content"] == original["foundation_guidance"]["content"]
    assert changed["capsule_sha256"] != original["capsule_sha256"]
    with pytest.raises(GateError, match="context_receipt_binding_mismatch"):
        context_gate.verify(tmp_path / "absent-owner", req, saved_receipt)


def test_missing_required_module_is_controlled_without_blocking_ordinary_reads(tmp_path, monkeypatch):
    resources, manifest = copied_module(tmp_path, monkeypatch)
    del manifest["modules"]["microscope"]
    (resources / "contracts/agentos-modules-v1.json").write_text(json.dumps(manifest))
    with pytest.raises(GateError, match="^engineering_microscope_unavailable:MICROSCOPE_"):
        guidance.load(development=choice(3))
    with pytest.raises(GateError, match="^engineering_microscope_unavailable:MICROSCOPE_"):
        context_gate.build(tmp_path / "absent-owner", request(choice(3)))
    req = request(purpose="question")
    req["goal"] = None
    assert context_gate.build(tmp_path / "absent-owner", req)["status"] == "FAST_PATH"
    assert workflow.route("question")["mode"] == "FAST_PATH"


def test_instrument_descriptor_change_during_read_refuses_mixed_context(tmp_path, monkeypatch):
    actual = microscope_module.describe_context
    calls = []

    def drifting(*args, **kwargs):
        result = actual(*args, **kwargs)
        if calls:
            result["module_version"] = "1.0.1"
        calls.append(True)
        return result

    monkeypatch.setattr(microscope_module, "describe_context", drifting)
    with pytest.raises(GateError, match="context_foundation_guidance_changed_during_read"):
        context_gate.build(tmp_path, request(choice(3)))
    assert len(calls) == 2


def test_current_project_method_fits_narrow_successor_capacity():
    raw = guidance.PROCESS_PATH.read_bytes()
    body = method_body(raw, "project-development")
    assert guidance.MAX_SECTION_BYTES == 16 * 1024
    assert guidance.MAX_PROJECT_DEVELOPMENT_BYTES == 17 * 1024
    assert guidance.MAX_CONTENT_BYTES == 2 * 16 * 1024 + 2
    assert len(body.encode()) <= guidance.MAX_PROJECT_DEVELOPMENT_BYTES
    result = guidance.load()
    assert result["content"].endswith(body)
    assert result["content_bytes"] <= guidance.MAX_CONTENT_BYTES
    assert len(json.dumps(result, ensure_ascii=False).encode()) < context_gate.LIMIT


@pytest.mark.parametrize("method,common_bytes,method_bytes", [
    ("project-development", 1, 17 * 1024 + 1),
    ("project-development", 16 * 1024 + 1, 1),
    ("causal-debugging", 1, 16 * 1024 + 1),
    ("project-development", 16 * 1024, 17 * 1024),
])
def test_narrow_capacity_correction_keeps_other_and_aggregate_bounds(
        tmp_path, monkeypatch, method, common_bytes, method_bytes):
    source = tmp_path / "PROCESS.md"
    source.write_text(marked("solution-integrity", "s" * common_bytes)
                      + "\n" + marked(method, "x" * method_bytes))
    monkeypatch.setattr(guidance, "PROCESS_PATH", source)
    with pytest.raises(GateError, match="engineering_guidance_section_bound"):
        guidance.load(method)
