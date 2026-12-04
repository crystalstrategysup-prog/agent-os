#!/usr/bin/env python3
"""Verify or explicitly pin the canonical shipped Work skill; no host adoption."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from agent_os import work_module
from agent_os.safeio import GateError, atomic_bytes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        manifest = work_module.build_manifest()
        work_module.checked_manifest(manifest)
        data = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
        path = work_module.MANIFEST
        before = work_module._read(path, 65536) if path.exists() else None
        changed = before != data
        if changed and args.apply:
            if work_module.build_manifest() != manifest:
                raise GateError("work_source_changed")
            current = work_module._read(path, 65536) if path.exists() else None
            if current != before:
                raise GateError("work_manifest_changed")
            atomic_bytes(path, data, mode=0o644)
            work_module.verified()
        print(json.dumps({"status": "SYNCED" if changed and args.apply else "FAIL" if changed else "PASS",
                          "build_id": manifest["build_id"], "content_digest": manifest["content_digest"],
                          "writes": [str(path.relative_to(ROOT))] if changed and args.apply else []}))
        return 1 if changed and not args.apply else 0
    except (GateError, OSError, ValueError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc) if isinstance(exc, GateError) else "work_source_unavailable"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
