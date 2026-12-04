"""Qualify one supplied wheel through its installed CLI, outside the checkout.

Run once per release candidate, without rebuilding a wheel per test::

    python -B tests/test_microscope_installed_package.py --wheel /ABSOLUTE/file.whl

Pytest/unittest can run the same acceptance by setting
MICROSCOPE_ACCEPTANCE_WHEEL to that exact existing wheel. Without a selected
wheel the installed-package test is explicitly skipped, not counted as proof.
Only the standard library is needed for the standalone acceptance runner.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import venv
import zipfile


# A hand-authored profile, independent of the engine and its example generator.
# The numerical values are illustrative. They assert no measured behaviour.
def synthetic_profile_bytes() -> bytes:
    return '''{
  "schema": "crystal-microscope/v1",
  "metadata": {
    "revision": "acceptance-fixture-1", "environment": "Synthetic only",
    "question": "Can supplied bytes survive the installed command path?",
    "scope": "Offline artifact roundtrip", "unknowns": ["No execution was measured"]
  },
  "nodes": [
    {"id": "root", "parent": null, "kind": "scenario", "title": "Проверка",
     "contract": {"input": "Explicit JSON", "output": "Exact export"},
     "source": null, "evidence": ["design"], "status": "declared"},
    {"id": "unknown", "parent": "root", "kind": "dependency", "title": "Unknown",
     "contract": {"input": "Not observed"}, "source": null,
     "evidence": [], "status": "unknown", "unknown_reason": "No runtime supplied"}
  ],
  "edges": [{"id": "wait", "from": "root", "to": "unknown", "kind": "wait",
             "status": "hypothesis", "evidence": ["design"]}],
  "runs": [{"id": "fixture", "scenario": "Synthetic contract example",
            "environment": "No collector", "revision": "acceptance-fixture-1"}],
  "evidence": [{"id": "design", "kind": "declared", "locator": "fixture.json",
                "summary": "Hand-authored fixture", "run": null,
                "limits": ["No runtime evidence"]},
               {"id": "estimate", "kind": "hypothesis", "locator": "fixture.json",
                "summary": "Illustrative zero", "run": "fixture",
                "limits": ["Not a measurement"]}],
  "metrics": [
    {"id": "zero", "node": "root", "name": "Illustrative zero", "value": 0,
     "unit": "count", "status": "hypothesis", "run": "fixture",
     "scenario": "Synthetic fixture", "method": "Hand-authored",
     "evidence": ["estimate"], "sample": {"na_reason": "No sample"},
     "clock": "Not applicable", "time_basis": "not_applicable",
     "overlap": "Not applicable", "overhead": "No collector", "limits": []},
    {"id": "missing", "node": "unknown", "name": "Unknown latency", "value": null,
     "unit": "ms", "status": "unknown", "unknown_reason": "No measurement"}
  ],
  "x_future": {"decimal": 0.000, "huge": 10000000000000000000000000000000000000000,
               "values": [0, false, null], "text": "Unicode сохраняется"}
}

'''.encode("utf-8")


# The guard fails at the operation boundary; absence of network text in output
# is not treated as proof. Neither config discovery nor an update call is needed
# by any native microscope operation. An explicit source path is used only in
# the separate source integration tests; --installed leaves sys.path untouched.
GUARDED_CLI = r'''
import sys
selected = sys.argv.pop(1)
if selected != "--installed":
    sys.path.insert(0, selected)
def forbidden(*args, **kwargs):
    raise AssertionError("Microscope entered user bootstrap or update processing")
def audit(event, args):
    if event in {"socket.connect", "socket.connect_ex", "socket.getaddrinfo",
                 "subprocess.Popen", "os.system", "os.posix_spawn", "os.spawn"}:
        raise AssertionError("Unexpected external effect: " + event)
sys.addaudithook(audit)
from agent_os import cli
cli.AgentOSPaths.discover = forbidden
cli.load_config = forbidden
cli.update_advisory_check = forbidden
raise SystemExit(cli.main(sys.argv[1:]))
'''


def clean_environment(home: Path) -> dict[str, str]:
    values = {
        "HOME": str(home), "PATH": os.defpath, "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "PIP_NO_INPUT": "1", "PIP_NO_CACHE_DIR": "1",
    }
    # Python/venv needs the Windows system location when this acceptance is
    # explicitly run there. No ambient Python/user package path is inherited.
    if "SYSTEMROOT" in os.environ:
        values["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return values


def run_checked(args, *, cwd, env, expected=0, timeout=30):
    result = subprocess.run(list(map(str, args)), cwd=cwd, env=env,
                            capture_output=True, text=True, check=False,
                            timeout=timeout)
    if result.returncode != expected:
        raise AssertionError(
            f"Expected exit {expected}, observed {result.returncode}: "
            f"{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
        )
    return result


def qualify_installed_wheel(wheel: Path, root: Path) -> dict:
    wheel = wheel.resolve(strict=True)
    if not wheel.is_file() or wheel.suffix != ".whl":
        raise AssertionError("Select one existing wheel file")
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        required = {
            "agent_os/microscope_module.py",
            "agent_os/resources/microscope/engine.py",
            "agent_os/resources/skills/crystal-microscope/scripts/microscope.py",
            "agent_os/resources/contracts/agentos-modules-v1.json",
        }
        if not required <= names:
            raise AssertionError("Wheel omits native microscope files: " + repr(required - names))
        native_bytes = archive.read("agent_os/resources/microscope/engine.py")
        portable_bytes = archive.read(
            "agent_os/resources/skills/crystal-microscope/scripts/microscope.py")
        if native_bytes != portable_bytes:
            raise AssertionError("Portable engine differs from the shipped canonical engine")

    environment, home, cwd = root / "venv", root / "home", root / "unrelated-cwd"
    home.mkdir()
    cwd.mkdir()
    env = clean_environment(home)
    venv.EnvBuilder(with_pip=True, clear=False).create(environment)
    bindir = environment / ("Scripts" if os.name == "nt" else "bin")
    python = bindir / ("python.exe" if os.name == "nt" else "python")
    console = bindir / ("agentos.exe" if os.name == "nt" else "agentos")
    run_checked([python, "-I", "-B", "-m", "pip", "install", "--no-index",
                 "--no-deps", "--no-cache-dir", "--disable-pip-version-check",
                 wheel], cwd=cwd, env=env, timeout=60)
    if list(home.iterdir()):
        raise AssertionError("Package installation unexpectedly populated the clean user home")

    identity = json.loads(run_checked(
        [python, "-I", "-B", "-c",
         "import json,agent_os,importlib.metadata,sys; "
         "print(json.dumps({'package':agent_os.__file__,'prefix':sys.prefix,"
         "'version':importlib.metadata.version('crystal-agent-os')}))"],
        cwd=cwd, env=env).stdout)
    if not Path(identity["package"]).resolve().is_relative_to(environment.resolve()):
        raise AssertionError("Acceptance imported AgentOS outside the installed venv")

    # These files would expose an accidental cwd import or skill fallback.
    (cwd / "agent_os.py").write_text("raise RuntimeError('CWD_AGENTOS_USED')\n")
    (cwd / "microscope.py").write_text("raise RuntimeError('CWD_MICROSCOPE_USED')\n")
    profile, html, recovered = cwd / "profile.json", cwd / "view.html", cwd / "restored.json"
    raw = synthetic_profile_bytes()
    profile.write_bytes(raw)

    def call(*args, expected=0):
        result = run_checked([python, "-I", "-B", "-c", GUARDED_CLI,
                              "--installed", "microscope", *args],
                             cwd=cwd, env=env, expected=expected)
        value = json.loads(result.stdout)
        if value.get("claims_verified") is not False:
            raise AssertionError("CLI must not certify supplied claims")
        return value

    direct = json.loads(run_checked([console, "microscope", "status"],
                                    cwd=cwd, env=env).stdout)
    status = call("status")
    for value in (direct, status):
        if not (value.get("status") == "PASS" and value.get("module_id") == "microscope"
                and value.get("module_version") == "1.0.0"
                and value.get("integral") is True and value.get("pins_verified") is True
                and value.get("claims_verified") is False):
            raise AssertionError("Installed module identity/integrity is not established")
    validation = call("validate", profile)
    if validation.get("structural_valid") is not True:
        raise AssertionError("Independent valid fixture was refused")
    rendered = call("render", profile, "--output", html)
    if rendered.get("export_roundtrip") != "byte_identical":
        raise AssertionError("Native renderer did not report its byte-preservation check")
    call("extract", html, "--output", recovered)
    if recovered.read_bytes() != raw:
        raise AssertionError("Installed command roundtrip changed the original bytes")

    before = html.read_bytes()
    call("render", profile, "--output", html, expected=2)
    if html.read_bytes() != before:
        raise AssertionError("Native renderer overwrote an existing artifact")

    bad = cwd / "invalid.json"
    bad.write_bytes(b'{"schema":"crystal-microscope/v1","nodes":[]}')
    bad_output = cwd / "not-created.html"
    call("render", bad, "--output", bad_output, expected=2)
    if bad_output.exists():
        raise AssertionError("Invalid input created an output artifact")
    if list(home.iterdir()):
        raise AssertionError("Native operations created user state")

    # A separately exported skill must remain usable with no site packages,
    # without requiring the native AgentOS installation or user integration.
    standalone = root / "portable-microscope.py"
    standalone.write_bytes(portable_bytes)
    portable = json.loads(run_checked(
        [sys.executable, "-I", "-S", "-B", standalone, "validate", profile],
        cwd=cwd, env=env).stdout)
    if portable.get("structural_valid") is not True or portable.get("claims_verified") is not False:
        raise AssertionError("Portable engine contract changed")

    return {
        "schema": "agentos.microscope-installed-acceptance/v1", "status": "PASS",
        "wheel": wheel.name, "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "release": identity["version"], "module_id": "microscope", "module_version": "1.0.0",
        "installed_import_verified": True, "separate_skill_installation": False,
        "clean_home_preserved": True, "ordinary_console_status": True,
        "roundtrip": "byte_identical", "input_sha256": hashlib.sha256(raw).hexdigest(),
        "overwrite_refused": True, "invalid_input_output_absent": True,
        "guarded_external_effects": "none observed", "portable_without_site_packages": True,
        "claims_verified": False, "browser_interaction": "NOT_RUN",
        "limits": ["Synthetic structural artifact scenario only",
                   "This receipt does not establish profiling, research claims or host rollout"],
    }


class InstalledMicroscopeAcceptance(unittest.TestCase):
    def test_selected_wheel_without_checkout_or_separate_skill(self):
        selected = os.environ.get("MICROSCOPE_ACCEPTANCE_WHEEL")
        if not selected:
            self.skipTest("Set MICROSCOPE_ACCEPTANCE_WHEEL to an already built wheel")
        with tempfile.TemporaryDirectory(prefix="agentos-microscope-installed-") as temporary:
            result = qualify_installed_wheel(Path(selected), Path(temporary))
        self.assertEqual(result["status"], "PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", required=True, type=Path)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="agentos-microscope-installed-") as temporary:
            result = qualify_installed_wheel(args.wheel, Path(temporary))
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc), "claims_verified": False}))
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
