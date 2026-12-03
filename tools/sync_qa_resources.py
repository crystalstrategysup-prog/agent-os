#!/usr/bin/env python3
"""Check/copy the canonical QA module into its pinned package delivery."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

MAX_FILES = 100
MAX_BYTES = 2 * 1024 * 1024


def inventory(root: Path) -> dict[str, bytes]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("QA_DIRECTORY_REQUIRED")
    result = {}
    total = 0
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(x.startswith(".") or x in {"tests", "__pycache__"} for x in relative.parts):
            continue
        if path.is_symlink():
            raise ValueError("QA_SYMLINK_REFUSED")
        if not path.is_file():
            continue
        if path.suffix not in {".py", ".md", ".json"}:
            raise ValueError("QA_UNEXPECTED_FILE")
        if len(result) >= MAX_FILES or total + path.stat().st_size > MAX_BYTES:
            raise ValueError("QA_INVENTORY_BOUND")
        raw = path.read_bytes()
        total += len(raw)
        if total > MAX_BYTES:
            raise ValueError("QA_INVENTORY_BOUND")
        result[relative.as_posix()] = raw
    if "lab.py" not in result or "stand/protocol.py" not in result:
        raise ValueError("QA_MODULE_INCOMPLETE")
    return result


def synchronize(root: Path, *, apply: bool = False) -> dict:
    source = inventory(root / "modules/qa")
    resources = root / "src/agent_os/resources"
    destination = resources / "qa"
    current = inventory(destination) if destination.exists() else {}
    if destination.is_symlink():
        raise ValueError("QA_SYMLINK_REFUSED")
    changed = sorted(k for k, raw in source.items() if current.get(k) != raw)
    orphaned = sorted(set(current) - set(source))
    manifest_path = resources / "contracts/agentos-modules-v1.json"
    manifest = json.loads(manifest_path.read_bytes())
    pins = [{"path": "qa/" + key, "sha256": hashlib.sha256(raw).hexdigest()}
            for key, raw in source.items()]
    expected = {"version": "1.1.0", "pins": pins}
    pins_changed = manifest["modules"].get("qa") != expected
    result = {"status": "FAIL" if changed or orphaned or pins_changed else "PASS",
              "changed": changed, "orphaned": orphaned, "pins_changed": pins_changed,
              "files": len(source), "bytes": sum(map(len, source.values()))}
    if apply and not orphaned:
        for key in changed:
            target = destination / key
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                raise ValueError("QA_SYMLINK_REFUSED")
            target.write_bytes(source[key])
        if pins_changed:
            manifest["modules"]["qa"] = expected
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        result["status"] = "SYNCED"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        result = synchronize(Path(__file__).resolve().parents[1], apply=args.apply)
    except (OSError, ValueError, KeyError) as exc:
        result = {"status": "REFUSED", "reason": str(exc)}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] in {"PASS", "SYNCED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
