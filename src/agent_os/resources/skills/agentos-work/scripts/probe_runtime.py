#!/usr/bin/env python3
"""Read-only managed AgentOS audit; fixed CLI calls, no install/service API."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(argv):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, start_new_session=True)
    captured = {"stdout": bytearray(), "stderr": bytearray()}
    deadline = time.monotonic() + 12
    try:
        with selectors.DefaultSelector() as selector:
            for name, pipe in (("stdout", proc.stdout), ("stderr", proc.stderr)):
                selector.register(pipe, selectors.EVENT_READ, name)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ValueError("CLI_TIMEOUT")
                events = selector.select(remaining)
                if not events:
                    raise ValueError("CLI_TIMEOUT")
                for key, _ in events:
                    buf = captured[key.data]
                    total = sum(map(len, captured.values()))
                    chunk = os.read(key.fileobj.fileno(), min(8192, 65537 - total))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    buf.extend(chunk)
                    if sum(map(len, captured.values())) > 65536:
                        raise ValueError("CLI_OUTPUT_LIMIT")
            proc.wait(timeout=max(0.001, deadline - time.monotonic()))
        if proc.returncode:
            raise ValueError("CLI_FAILED:" + Path(argv[0]).name)
        return {"argv": argv, "exit_code": proc.returncode,
                **{name: data.decode("utf-8", "strict") for name, data in captured.items()}}
    except subprocess.TimeoutExpired:
        raise ValueError("CLI_TIMEOUT") from None
    finally:
        # Only the new session/process group created by this call is addressed.
        # This is cleanup for the fixed trusted CLI, not an OS sandbox.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=3)
        proc.stdout.close()
        proc.stderr.close()


def strict_profile(text):
    def reject_constant(value):
        raise ValueError("PROFILE_NONFINITE_JSON")
    def finite_float(value):
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError("PROFILE_NONFINITE_JSON")
        return parsed
    def unique(pairs):
        result = {}
        for key, value in pairs:
            try:
                key.encode("utf-8", "strict")
            except UnicodeError:
                raise ValueError("PROFILE_INVALID_UNICODE") from None
            if key in result:
                raise ValueError("PROFILE_DUPLICATE_KEY")
            result[key] = value
        return result
    try:
        profile = json.loads(text, parse_constant=reject_constant,
                             parse_float=finite_float, object_pairs_hook=unique)
    except RecursionError:
        raise ValueError("PROFILE_JSON_DEPTH") from None
    stack = [(profile, 0)]
    while stack:
        value, depth = stack.pop()
        if depth > 32:
            raise ValueError("PROFILE_JSON_DEPTH")
        if isinstance(value, dict):
            stack.extend((child, depth + 1) for child in value.values())
        elif isinstance(value, list):
            stack.extend((child, depth + 1) for child in value)
        elif isinstance(value, str):
            try:
                value.encode("utf-8", "strict")
            except UnicodeError:
                raise ValueError("PROFILE_INVALID_UNICODE") from None
    if not isinstance(profile, dict):
        raise ValueError("INVALID_PROFILE")
    expected = {"schema": "atlas.work-profile/v1", "status": "FAST_PATH",
                "mode": "READ_ONLY", "native_hooks": "DISABLED", "writes": [],
                "external_authority_granted": False, "product_writes_authorized": False,
                "ready_granted": False, "execution": "NOT_RUN"}
    if any(key not in profile or type(profile[key]) is not type(value)
           or profile[key] != value for key, value in expected.items()):
        raise ValueError("PROFILE_NOT_READ_ONLY_AUDIT")
    route = profile.get("foundation_route")
    expected_route = {"schema": "agentos.workflow-route/v1", "status": "PASS",
                      "kind": "audit", "mode": "FAST_PATH", "native_hooks": "DISABLED",
                      "effects": [], "writes": [], "external_authority_granted": False,
                      "product_writes_authorized": False}
    if not isinstance(route, dict) or any(
            key not in route or type(route[key]) is not type(value) or route[key] != value
            for key, value in expected_route.items()):
        raise ValueError("PROFILE_ROUTE_NOT_READ_ONLY_AUDIT")
    return profile


def link_pin(path):
    st = path.lstat()
    return (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_ctime_ns, os.readlink(path))


def probe(foundation, expected):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:rc[0-9]+)?", expected):
        raise ValueError("INVALID_EXPECTED_VERSION")
    root = Path(foundation).resolve(strict=True)
    current = root / "current"
    if not current.is_symlink():
        raise ValueError("CURRENT_NOT_SYMLINK")
    initial_link = link_pin(current)
    selected = current.resolve(strict=True)
    if selected.parent != (root / "releases").resolve(strict=True):
        raise ValueError("RELEASE_OUTSIDE_MANAGED_ROOT")
    bins = {n: selected / ".venv" / "bin" / n for n in ("agentos", "atlasctl")}
    if not all(p.is_file() and os.access(p, os.X_OK) for p in bins.values()):
        raise ValueError("CLI_MISSING")
    metadata = list((selected / ".venv" / "lib").glob(
        "python*/site-packages/crystal_agent_os-*.dist-info/METADATA"))
    if len(metadata) != 1 or metadata[0].stat().st_size > 1048576:
        raise ValueError("METADATA_AMBIGUOUS_OR_OVERSIZED")
    versions = re.findall(r"^Version: (.+)$", metadata[0].read_text(), re.M)
    if versions != [expected]:
        raise ValueError("METADATA_VERSION_MISMATCH")
    version = command([str(bins["agentos"]), "--version"])
    if version["stdout"].strip() != expected:
        raise ValueError("CLI_VERSION_MISMATCH")
    profile = command([str(bins["agentos"]), "atlas", "profile", "--kind", "audit"])
    profile_json = strict_profile(profile["stdout"])
    atlas = command([str(bins["atlasctl"]), "--help"])
    if current.resolve(strict=True) != selected or link_pin(current) != initial_link:
        raise ValueError("CURRENT_CHANGED")
    return {"schema": "agentos-work-runtime-probe/v1", "status": "PASS",
            "selected_release": str(selected), "version": expected,
            "metadata_sha256": sha(metadata[0]),
            "entrypoint_sha256": {n: sha(p) for n, p in bins.items()},
            "version_command": version, "audit_profile": profile_json,
            "atlas_help_exit_code": atlas["exit_code"],
            "current_link_observation": "MATCHED_BEFORE_AND_AFTER; continuous quiescence not established",
            "existing_workers_new_code": "UNPROVEN",
            "deployment_authority_granted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--foundation", required=True)
    parser.add_argument("--expect-version", required=True)
    args = parser.parse_args()
    try:
        result = probe(args.foundation, args.expect_version)
        encoded = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError) as exc:
        print(json.dumps({"schema": "agentos-work-runtime-probe/v1",
                          "status": "STOP", "reason": "PROFILE_JSON_DEPTH" if isinstance(exc, RecursionError) else str(exc)}, ensure_ascii=True, allow_nan=False))
        return 1
    print(encoded)
    return 0


if __name__ == "__main__":
    sys.exit(main())
