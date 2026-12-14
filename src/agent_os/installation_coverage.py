"""Read-only evidence for one integration and the invoking process's PATH."""

from __future__ import annotations

import shutil
import stat
import sys
import sysconfig
from hashlib import file_digest
from pathlib import Path

from .safeio import GateError, sha, within


def _entrypoint(resources: Path) -> dict:
    """Compare actual invocation and PATH without executing a discovered candidate."""
    found = shutil.which("agentos")
    result = {"scope": "PROCESS_PATH", "path": found, "status": "MISSING"}
    if not found:
        return result
    try:
        target = Path(found).resolve(strict=True)
        expected = Path(sysconfig.get_path("scripts")) / target.name
        result["resolved"] = str(target)
        if target != expected.resolve() or target.name not in {"agentos", "agentos.exe"}:
            result["status"] = "DIFFERENT"
        elif (sys.argv and Path(sys.argv[0]).resolve() == target
              and resources.resolve().is_relative_to(Path(sysconfig.get_path("purelib")).resolve())):
            result["status"] = "MATCHED"
        else:
            result["status"] = "UNVERIFIED"
    except (OSError, RuntimeError, ValueError):
        result["status"] = "UNVERIFIED"
    return result


def _inspect(root: Path, relative: str, expected: str, previous: str | None) -> str:
    try:
        path = within(root, relative)
        if not stat.S_ISREG(path.stat().st_mode):
            return "UNKNOWN"
        with path.open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
    except FileNotFoundError:
        return "MISSING"
    except (GateError, OSError, RuntimeError, ValueError):
        return "UNKNOWN"
    if actual == expected:
        return "MATCHED" if previous == expected else "UNTRACKED_CHANGE"
    return "STALE" if previous == actual else "CONFLICT"


def inventory(resources: Path, skills: Path, agents: Path, paths: dict[str, bytes],
              managed: dict, *, applied: bool) -> dict:
    """Receipt keys select shipped names only. Never follow arbitrary ledger paths."""
    shipped = resources / "skills"
    aliases = {}
    issues = {}
    expected = {key: sha(value) for key, value in paths.items()}
    previous = dict(managed)
    if applied:
        previous.update(expected)
    known = set()
    for key in set(previous) | set(expected):
        path = Path(key)
        if skills in path.parents:
            known.add(path.relative_to(skills).parts[0])
        elif key != str(agents) and path == Path.home() / ".codex" / agents.name:
            try:
                if path.parent.resolve(strict=True) == agents.parent:
                    aliases[key] = str(agents)
            except (OSError, RuntimeError):
                pass
    # Compare registration identities only. Equal bytes in two directories
    # still leave two independent registrations. Never open the other copy.
    registrations = agents.parent / "skills"
    if registrations != skills:
        for name in sorted(known):
            if name in {".", ".."} or "/" in name or "\\" in name or "\x00" in name:
                continue
            alternate = registrations / name
            try:
                alternate.lstat()
            except FileNotFoundError:
                continue
            except OSError:
                issues.setdefault("UNKNOWN", []).append(str(alternate))
                continue
            try:
                if not stat.S_ISDIR(alternate.stat().st_mode):
                    continue
                manifest = alternate / "SKILL.md"
                if not manifest.exists() and not manifest.is_symlink():
                    continue
                if not stat.S_ISREG(manifest.stat().st_mode):
                    issues.setdefault("UNKNOWN", []).append(str(alternate))
                elif alternate.samefile(skills / name):
                    aliases[str(alternate)] = str(skills / name)
                else:
                    issues.setdefault("DUPLICATE_REGISTRATION", []).append(str(alternate))
            except (OSError, RuntimeError):
                issues.setdefault("UNKNOWN", []).append(str(alternate))

    # Enumerate the release side, never a private directory. A previously
    # installed skill also needs files newly introduced in this release.
    try:
        for directory in shipped.iterdir():
            if directory.name not in known:
                continue
            for source in directory.rglob("*"):
                if source.is_file() and "__pycache__" not in source.relative_to(directory).parts:
                    key = str(skills / source.relative_to(shipped))
                    if key not in expected:
                        expected[key] = sha(source.read_bytes())
    except (OSError, RuntimeError):
        issues.setdefault("UNKNOWN", []).append(str(shipped))

    if not applied and str(agents) not in managed:
        issues.setdefault("UNKNOWN", []).append(str(agents.parent / "agentos-integration.json"))
    matched = 0
    for key in sorted((set(previous) | set(expected)) - set(aliases)):
        if key not in expected:
            status = "UNKNOWN"
        else:
            root = agents.parent if key == str(agents) else skills
            status = _inspect(root, Path(key).relative_to(root).as_posix(), expected[key], previous.get(key))
        if status == "MATCHED":
            matched += 1
        else:
            issues.setdefault(status, []).append(key)
    entry = _entrypoint(resources)
    if issues.keys() - {"UNKNOWN"} or entry["status"] in {"MISSING", "DIFFERENT"}:
        status = "NOT_READY"
    elif issues or entry["status"] != "MATCHED":
        status = "UNKNOWN"
    else:
        status = "MATCHED"
    return {
        "scope": "SELECTED_AND_PREVIOUSLY_MANAGED",
        "phase": "AFTER_APPLY" if applied else "BEFORE_APPLY",
        "status": status,
        "matched": matched,
        "issues": issues,
        "aliases": aliases,
        "entrypoint": entry,
        "native_adoption": "NOT_VERIFIED",
    }
