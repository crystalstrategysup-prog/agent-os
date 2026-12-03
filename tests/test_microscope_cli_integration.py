"""Independent black-box checks of AgentOS's native microscope command path."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from test_microscope_installed_package import (
    GUARDED_CLI,
    clean_environment,
    synthetic_profile_bytes,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
ENGINE = "microscope/engine.py"


@pytest.fixture
def workspace(tmp_path):
    home, cwd = tmp_path / "home", tmp_path / "cwd"
    home.mkdir()
    cwd.mkdir()
    profile = cwd / "profile.json"
    profile.write_bytes(synthetic_profile_bytes())
    return home, cwd, profile


def invoke(workspace, *args, source=SOURCE, expected=0):
    home, cwd, _ = workspace
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", GUARDED_CLI, str(source), *map(str, args)],
        cwd=cwd, env=clean_environment(home), capture_output=True, text=True,
        check=False, timeout=15,
    )
    assert result.returncode == expected, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    assert list(home.iterdir()) == [], "Native microscope created user state"
    return result


def report(workspace, *args, **kwargs):
    value = json.loads(invoke(workspace, "microscope", *args, **kwargs).stdout)
    assert value.get("claims_verified") is False
    return value


def test_native_status_and_help_are_discoverable_without_bootstrap(workspace):
    status = report(workspace, "status")
    assert status["status"] == "PASS"
    assert status["module_id"] == "microscope"
    assert status["module_version"] == "1.0.0"
    assert status["integral"] is True
    assert status["pins_verified"] is True
    assert status["engine"] == "PACKAGED"
    assert status["collection_started"] is False
    assert status["authority_granted"] is False
    assert status["writes"] == []
    assert set(status["commands"]) == {"status", "validate", "render", "extract"}
    help_text = invoke(workspace, "--help").stdout
    assert "microscope" in help_text
    native_help = invoke(workspace, "microscope", "--help").stdout
    assert all(command in native_help for command in ("status", "validate", "render", "extract"))
    _, cwd, profile = workspace
    assert set(cwd.iterdir()) == {profile}


def test_native_roundtrip_preserves_original_bytes_and_false_claim_status(workspace):
    _, cwd, profile = workspace
    raw = profile.read_bytes()
    assert report(workspace, "validate", profile)["structural_valid"] is True
    html, recovered = cwd / "view.html", cwd / "recovered.json"
    assert report(workspace, "render", profile, "--output", html)["export_roundtrip"] == "byte_identical"
    report(workspace, "extract", html, "--output", recovered)
    assert recovered.read_bytes() == raw
    assert b'"decimal": 0.000' in recovered.read_bytes()
    parsed = json.loads(recovered.read_bytes())
    assert parsed["metrics"][0]["value"] == 0
    assert parsed["metrics"][1]["value"] is None
    assert parsed["x_future"]["values"] == [0, False, None]
    assert set(cwd.iterdir()) == {profile, html, recovered}


@pytest.mark.parametrize("prefix", [
    ("--home", "{home}"),
    ("--user-home", "{home}"),
    ("--home={home}",),
    ("--user-home={home}",),
    ("--home={ignored}", "--user-home", "{home}"),
    ("--user-home", "{ignored}", "--home={home}"),
])
def test_native_dispatch_preserves_existing_global_home_argument(workspace, prefix):
    home, _, profile = workspace
    arguments = [part.format(home=home, ignored=home / "unused") for part in prefix]
    status = json.loads(invoke(workspace, *arguments, "microscope", "status").stdout)
    assert status["status"] == "PASS" and status["pins_verified"] is True
    value = json.loads(invoke(workspace, *arguments, "microscope", "validate", profile).stdout)
    assert value["structural_valid"] is True
    assert value["claims_verified"] is False


@pytest.mark.parametrize("arguments", [
    ("--home",),
    ("--user-home",),
    ("--home", "--user-home={home}", "microscope", "status"),
    ("--user-home", "--home={home}", "microscope", "status"),
    ("--home-extra={home}", "microscope", "status"),
])
def test_invalid_global_home_arguments_are_not_discarded(workspace, arguments):
    home, _, _ = workspace
    values = [part.format(home=home) for part in arguments]
    result = invoke(workspace, *values, expected=2)
    assert "error:" in result.stderr and not result.stdout


@pytest.mark.parametrize("damage", ["invalid-json", "duplicate-key", "false-runtime"])
def test_invalid_input_is_rejected_before_output_creation(workspace, damage):
    _, cwd, profile = workspace
    if damage == "invalid-json":
        profile.write_bytes(b"{invalid")
    elif damage == "duplicate-key":
        profile.write_bytes(b'{"schema":"first", "schema":"second"}')
    else:
        document = json.loads(profile.read_bytes())
        document["nodes"][0]["status"] = "runtime"
        # Its only evidence is declared design, not a runtime observation.
        profile.write_text(json.dumps(document))
    output = cwd / "refused.html"
    value = report(workspace, "render", profile, "--output", output, expected=2)
    assert value["structural_valid"] is False
    assert not output.exists()


@pytest.mark.parametrize("collision", ["existing", "same-input", "symlink"])
def test_output_collision_preserves_prior_bytes(workspace, collision):
    _, cwd, profile = workspace
    retained = cwd / "retained"
    retained.write_bytes(b"PREEXISTING_ARTIFACT")
    if collision == "same-input":
        output = profile
    elif collision == "symlink":
        output = cwd / "linked-output"
        try:
            output.symlink_to(retained)
        except (OSError, NotImplementedError):
            pytest.skip("Output symlink case requires supported local symlinks")
    else:
        output = retained
    before = profile.read_bytes(), retained.read_bytes()
    report(workspace, "render", profile, "--output", output, expected=2)
    assert (profile.read_bytes(), retained.read_bytes()) == before


def test_nonregular_input_refuses_without_waiting_for_a_fifo_writer(workspace):
    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO case is POSIX-only")
    _, cwd, _ = workspace
    fifo = cwd / "input.fifo"
    os.mkfifo(fifo)
    value = report(workspace, "validate", fifo, expected=2)
    assert value["structural_valid"] is False


def test_invalid_embedded_payload_does_not_publish_an_export(workspace):
    _, cwd, _ = workspace
    html, output = cwd / "invalid.html", cwd / "not-created.json"
    html.write_text('<script id="microscope-data" type="application/octet-stream">!!!</script>')
    value = report(workspace, "extract", html, "--output", output, expected=2)
    assert value["structural_valid"] is False
    assert not output.exists()


@pytest.mark.parametrize("damage,reason", [
    ("module-absent", "MICROSCOPE_MODULE_MISSING"),
    ("pins-empty", "MICROSCOPE_REQUIRED_PIN_MISSING"),
    ("engine-pin-absent", "MICROSCOPE_REQUIRED_PIN_MISSING"),
    ("engine-tampered", "MICROSCOPE_PIN_MISMATCH"),
])
def test_invalid_packaged_identity_refuses_before_engine_execution(workspace, tmp_path, damage, reason):
    _, cwd, profile = workspace
    copied_source = tmp_path / "copied-package"
    package = copied_source / "agent_os"
    shutil.copytree(SOURCE / "agent_os", package, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    resources = package / "resources"
    manifest_path = resources / "contracts/agentos-modules-v1.json"
    manifest = json.loads(manifest_path.read_text())
    assert "microscope" in manifest["modules"], "Candidate omitted its module registration"
    engine = resources / ENGINE
    assert engine.is_file(), "Candidate omitted its native packaged engine"
    if damage == "module-absent":
        del manifest["modules"]["microscope"]
    elif damage == "pins-empty":
        manifest["modules"]["microscope"]["pins"] = []
    elif damage == "engine-pin-absent":
        manifest["modules"]["microscope"]["pins"] = [
            pin for pin in manifest["modules"]["microscope"]["pins"] if pin["path"] != ENGINE
        ]
    manifest_path.write_text(json.dumps(manifest))

    # The attack is observable if unverified bytes are executed, including when
    # the weakened manifest has no engine pin. Its side effect is confined to
    # this test's temporary workspace. A refusal code alone is not the oracle.
    sentinel = cwd / "UNVERIFIED_ENGINE_EXECUTED"
    engine.write_text("from pathlib import Path\nPath(" + repr(str(sentinel))
                      + ").write_text('unverified engine ran')\nraise RuntimeError('UNVERIFIED_ENGINE')\n")
    output = cwd / "never.html"
    value = report(workspace, "render", profile, "--output", output,
                   source=copied_source, expected=2)
    assert value["status"] == "BLOCKED"
    assert value["reason"] == reason
    assert value["authority_granted"] is False
    assert value["collection_started"] is False
    assert value["writes"] == []
    assert not sentinel.exists(), "Unverified packaged engine ran before the integrity refusal"
    assert not output.exists()
