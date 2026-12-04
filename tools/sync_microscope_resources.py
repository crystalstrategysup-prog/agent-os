#!/usr/bin/env python3
"""Check or generate the portable Microscope from its one canonical engine.

Only the declared portable file and this module's catalog entry can change.
Other resources, module entries and private project state are outside this tool.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

VERSION = "1.0.0"
MAX_FILE_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
ENGINE = "microscope/engine.py"
PORTABLE = "skills/crystal-microscope/scripts/microscope.py"
MANIFEST = "contracts/agentos-modules-v1.json"
PIN_PATHS = (
    ENGINE,
    PORTABLE,
    "skills/crystal-microscope/SKILL.md",
    "skills/crystal-microscope/references/CRYSTAL_MICROSCOPE.md",
    "skills/crystal-microscope/references/CRYSTAL_MICROSCOPE_OBSERVABILITY.md",
    "skills/crystal-microscope/references/profile-contract.md",
    "skills/crystal-microscope/references/example.json",
)


def _path(resources: Path, relative: str) -> Path:
    path = resources
    if path.is_symlink() or not path.is_dir():
        raise ValueError("MICROSCOPE_DIRECTORY_REQUIRED")
    for part in Path(relative).parts[:-1]:
        path = path / part
        if path.is_symlink() or not path.is_dir():
            raise ValueError("MICROSCOPE_DIRECTORY_REQUIRED")
    path = path / Path(relative).name
    if path.is_symlink():
        raise ValueError("MICROSCOPE_SYMLINK_REFUSED")
    return path


def _read(resources: Path, relative: str, *, optional: bool = False) -> bytes | None:
    path = _path(resources, relative)
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
                     | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE_BYTES:
                raise ValueError("MICROSCOPE_FILE_BOUND")
            raw = stream.read(MAX_FILE_BYTES + 1)
        if len(raw) > MAX_FILE_BYTES:
            raise ValueError("MICROSCOPE_FILE_BOUND")
        return raw
    except FileNotFoundError:
        if optional:
            return None
        raise ValueError("MICROSCOPE_REQUIRED_FILE_MISSING") from None


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("MICROSCOPE_CATALOG_INVALID")
        result[key] = value
    return result


def _replace(resources: Path, relative: str, before: bytes | None, after: bytes) -> None:
    """Publish one owned file atomically; never recursively copy or remove data."""
    target = _path(resources, relative)
    if _read(resources, relative, optional=True) != before:
        raise ValueError("MICROSCOPE_TARGET_CHANGED")
    mode = stat.S_IMODE(target.stat().st_mode) if before is not None else 0o644
    fd, temporary = tempfile.mkstemp(prefix="." + target.name + ".sync-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(after)
            output.flush()
            os.fsync(output.fileno())
        os.chmod(temporary, mode)
        if _read(resources, relative, optional=True) != before:
            raise ValueError("MICROSCOPE_TARGET_CHANGED")
        os.replace(temporary, target)
        if _read(resources, relative) != after:
            raise ValueError("MICROSCOPE_SYNC_READBACK")
    finally:
        Path(temporary).unlink(missing_ok=True)


def synchronize(root: Path, *, apply: bool = False) -> dict:
    root = Path(root).absolute()
    if root.is_symlink() or not root.is_dir():
        raise ValueError("MICROSCOPE_SOURCE_ROOT_REQUIRED")
    resources = root / "src/agent_os/resources"
    before = {name: _read(resources, name, optional=(name == PORTABLE))
              for name in PIN_PATHS}
    if sum(len(raw) for raw in before.values() if raw is not None) > MAX_TOTAL_BYTES:
        raise ValueError("MICROSCOPE_TOTAL_BOUND")
    manifest_raw = _read(resources, MANIFEST)
    manifest = json.loads(manifest_raw, object_pairs_hook=_unique)
    if (not isinstance(manifest, dict) or manifest.get("schema") != "agentos.modules/v1"
            or not isinstance(manifest.get("modules"), dict)):
        raise ValueError("MICROSCOPE_CATALOG_INVALID")
    expected_files = {**before, PORTABLE: before[ENGINE]}
    expected_module = {
        "version": VERSION,
        "pins": [{"path": name, "sha256": hashlib.sha256(expected_files[name]).hexdigest()}
                 for name in sorted(PIN_PATHS)],
    }
    changed = [PORTABLE] if before[PORTABLE] != before[ENGINE] else []
    pins_changed = manifest["modules"].get("microscope") != expected_module
    result = {
        "status": "FAIL" if changed or pins_changed else "PASS",
        "canonical_engine": ENGINE,
        "portable_delivery": PORTABLE,
        "changed": changed,
        "pins_changed": pins_changed,
        "files": len(PIN_PATHS),
        "bytes": sum(len(raw) for raw in expected_files.values()),
        "effects": "NONE",
        "writes": [],
    }
    if not apply or not (changed or pins_changed):
        return result

    # Check the entire declared read-set before changing either delivery. This is
    # an owned source synchronization, not a filesystem-wide writer fence or a
    # multi-file transaction. A later conflict leaves explicit failed parity.
    for name, raw in before.items():
        if _read(resources, name, optional=(name == PORTABLE)) != raw:
            raise ValueError("MICROSCOPE_SOURCE_CHANGED")
    if _read(resources, MANIFEST) != manifest_raw:
        raise ValueError("MICROSCOPE_CATALOG_CHANGED")
    if changed:
        _replace(resources, PORTABLE, before[PORTABLE], before[ENGINE])
        result["writes"].append(PORTABLE)
    if pins_changed:
        for name, raw in expected_files.items():
            if _read(resources, name) != raw:
                raise ValueError("MICROSCOPE_SOURCE_CHANGED")
        manifest["modules"]["microscope"] = expected_module
        after = (json.dumps(manifest, indent=2, ensure_ascii=True) + "\n").encode()
        _replace(resources, MANIFEST, manifest_raw, after)
        result["writes"].append(MANIFEST)
    result.update(status="SYNCED", effects="EXPLICIT_MODULE_DELIVERY_ONLY")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        result = synchronize(Path(__file__).resolve().parents[1], apply=args.apply)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        result = {"status": "REFUSED", "reason": str(exc)}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] in {"PASS", "SYNCED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
