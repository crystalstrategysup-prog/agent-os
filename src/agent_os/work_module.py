"""Verified release-managed AgentOS Work identity and explicit portable export.

Reading identity or materializing instructions does not contact a journal, create
state, grant authority or establish that an agent understood those instructions.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import stat
import zipfile
from copy import deepcopy
from pathlib import Path, PurePosixPath

from . import __version__
from .safeio import GateError, create_only_bytes, digest, sha

RESOURCES = Path(__file__).resolve().parent / "resources"
SKILL = RESOURCES / "skills/agentos-work"
MANIFEST = RESOURCES / "contracts/agentos-work-v1.json"
MAX_FILES = 64
MAX_BYTES = 512 * 1024
MAX_METHOD_BYTES = 16 * 1024
METHOD = "external-journal"


def _require(condition, code):
    if not condition:
        raise GateError(code)


def _read(path: Path, limit: int) -> bytes:
    _require(all(not item.is_symlink() for item in (path, *path.parents)), "work_symlink_refused")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        _require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "work_regular_file_required")
        raw = stream.read(limit + 1)
    _require(len(raw) <= limit, "work_content_bound")
    return raw


def _tree(root: Path) -> dict[str, bytes]:
    _require(all(not item.is_symlink() for item in (root, *root.parents)) and root.is_dir(),
             "work_skill_required")
    result, total, directories = {}, 0, 0
    for directory, names, filenames in os.walk(root, followlinks=False):
        directories += 1
        _require(directories <= MAX_FILES, "work_file_bound")
        names.sort()
        filenames.sort()
        for name in list(names):
            path = Path(directory) / name
            _require(not path.is_symlink(), "work_symlink_refused")
            if name == "__pycache__":
                names.remove(name)
        for name in filenames:
            path = Path(directory) / name
            _require(not path.is_symlink(), "work_symlink_refused")
            if name.endswith(".pyc"):
                continue
            _require(len(result) < MAX_FILES, "work_file_bound")
            data = _read(path, MAX_BYTES - total)
            total += len(data)
            result[path.relative_to(root).as_posix()] = data
    _require("SKILL.md" in result, "work_skill_required")
    _require("BUILD.json" not in result, "work_reserved_bundle_metadata")
    return dict(sorted(result.items()))


def build_manifest(root: Path = SKILL, version: str = __version__) -> dict:
    """Compute a candidate pin from canonical tracked skill bytes; no writes."""
    files = _tree(root)
    pins = {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in files.items()}
    content_digest = digest(pins)
    return {
        "schema": "agentos.work-build/v1", "skill_id": "agentos-work", "version": version,
        "build_id": f"agentos-work-{version}-{content_digest[:16]}",
        "content_digest": content_digest, "files": pins,
    }


def checked_manifest(value: dict) -> dict:
    """Validate retained identity without comparing it to a newer installation."""
    _require(isinstance(value, dict) and set(value) == {
        "schema", "skill_id", "version", "build_id", "content_digest", "files"}, "work_manifest_invalid")
    _require(value["schema"] == "agentos.work-build/v1" and value["skill_id"] == "agentos-work",
             "work_manifest_invalid")
    version = value["version"]
    _require(isinstance(version, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:rc[0-9]+)?", version),
             "work_version_invalid")
    files = value["files"]
    _require(isinstance(files, dict) and 1 <= len(files) <= MAX_FILES and "SKILL.md" in files,
             "work_manifest_invalid")
    _require("BUILD.json" not in files, "work_reserved_bundle_metadata")
    total = 0
    for name, pin in files.items():
        _require(isinstance(name, str) and 0 < len(name) <= 240, "work_path_invalid")
        path = PurePosixPath(name)
        _require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == name
                 and "\\" not in name and all(part and not part.startswith(".") for part in path.parts),
                 "work_path_invalid")
        _require(isinstance(pin, dict) and set(pin) == {"bytes", "sha256"}
                 and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= MAX_BYTES
                 and isinstance(pin["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]),
                 "work_manifest_invalid")
        total += pin["bytes"]
    _require(total <= MAX_BYTES, "work_content_bound")
    expected = digest(files)
    _require(value["content_digest"] == expected
             and value["build_id"] == f"agentos-work-{version}-{expected[:16]}", "work_manifest_digest")
    return deepcopy(value)


def verified() -> tuple[dict, dict[str, bytes]]:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, "work_manifest_invalid")
            result[key] = value
        return result
    try:
        manifest = checked_manifest(json.loads(_read(MANIFEST, 65536), object_pairs_hook=unique))
    except (OSError, ValueError, UnicodeError) as exc:
        raise GateError("work_manifest_unavailable") from exc
    files = _tree(SKILL)
    pins = {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in files.items()}
    _require(manifest["version"] == __version__, "work_package_version_mismatch")
    _require(manifest["files"] == pins, "work_content_mismatch")
    return manifest, files


def identity() -> dict:
    manifest, _files = verified()
    return {**manifest, "status": "VERIFIED", "package_version": __version__,
            "availability": "SHIPPED", "skill_content_materialized": False,
            "agent_read_observed": False, "behavior_compliance": "NOT_PROVEN", "writes": []}


def snapshot(method_text: str, *, planning_text: str | None = None,
             hygiene_text: str | None = None) -> dict:
    """Freeze identity and the policy actually supplied in this new packet."""
    _require(hygiene_text is None or planning_text is not None, "work_hygiene_planning_required")
    manifest, _files = verified()
    raw = method_text.encode("utf-8")
    _require(0 < len(raw) <= MAX_METHOD_BYTES, "work_method_bound")
    result = {"identity": manifest, "availability": "SHIPPED",
            "skill_content_materialized": False, "agent_read_observed": False,
            "external_journal": {"id": METHOD, "source": "docs/PROCESS.md#" + METHOD,
                                 "content": method_text, "content_bytes": len(raw),
                                 "content_sha256": sha(raw), "content_materialized": True,
                                 "default_selection": "NONE"},
            "behavior_compliance": "NOT_PROVEN"}

    if planning_text is not None:
        raw = planning_text.encode("utf-8")
        _require(0 < len(raw) <= MAX_METHOD_BYTES, "work_planning_bound")
        result["planning"] = {"source": "docs/PROCESS.md#project-planning", "content": planning_text,
                              "content_bytes": len(raw), "content_sha256": sha(raw)}
    if hygiene_text is not None:
        raw = hygiene_text.encode("utf-8")
        _require(0 < len(raw) <= MAX_METHOD_BYTES, "work_hygiene_bound")
        result["workspace_hygiene"] = {
            "source": "docs/PROCESS.md#workspace-hygiene", "content": hygiene_text,
            "content_bytes": len(raw), "content_sha256": sha(raw),
        }
    return result


def checked_snapshot(value: dict) -> dict:
    _require(isinstance(value, dict) and set(value) - {"planning", "workspace_hygiene"} == {
        "identity", "availability", "skill_content_materialized", "agent_read_observed",
        "external_journal", "behavior_compliance"}, "work_snapshot_invalid")
    if "planning" in value:
        plan = value["planning"]
        _require(isinstance(plan, dict) and set(plan) == {"source", "content", "content_bytes", "content_sha256"}
                 and plan["source"] == "docs/PROCESS.md#project-planning" and isinstance(plan["content"], str),
                 "work_planning_invalid")
        raw = plan["content"].encode("utf-8")
        _require(0 < len(raw) <= MAX_METHOD_BYTES and type(plan["content_bytes"]) is int
                 and plan["content_bytes"] == len(raw) and plan["content_sha256"] == sha(raw),
                 "work_planning_digest")
    if "workspace_hygiene" in value:
        _require("planning" in value, "work_hygiene_planning_required")
        hygiene = value["workspace_hygiene"]
        _require(isinstance(hygiene, dict) and set(hygiene) == {
            "source", "content", "content_bytes", "content_sha256"}
            and hygiene["source"] == "docs/PROCESS.md#workspace-hygiene"
            and isinstance(hygiene["content"], str), "work_hygiene_invalid")
        raw = hygiene["content"].encode("utf-8")
        _require(0 < len(raw) <= MAX_METHOD_BYTES and type(hygiene["content_bytes"]) is int
                 and hygiene["content_bytes"] == len(raw)
                 and hygiene["content_sha256"] == sha(raw), "work_hygiene_digest")
    checked_manifest(value["identity"])
    _require(value["availability"] == "SHIPPED" and value["skill_content_materialized"] is False
             and value["agent_read_observed"] is False and value["behavior_compliance"] == "NOT_PROVEN",
             "work_snapshot_invalid")
    method = value["external_journal"]
    _require(isinstance(method, dict) and set(method) == {
        "id", "source", "content", "content_bytes", "content_sha256", "content_materialized",
        "default_selection"}, "work_snapshot_invalid")
    _require(method["id"] == METHOD and method["source"] == "docs/PROCESS.md#" + METHOD
             and isinstance(method["content"], str) and method["content_materialized"] is True
             and method["default_selection"] == "NONE", "work_snapshot_invalid")
    raw = method["content"].encode("utf-8")
    _require(0 < len(raw) <= MAX_METHOD_BYTES and type(method["content_bytes"]) is int
             and method["content_bytes"] == len(raw) and method["content_sha256"] == sha(raw),
             "work_method_digest")
    return deepcopy(value)


def bundle(output: Path) -> dict:
    manifest, files = verified()
    target = output.expanduser().absolute()
    _require(target.suffix == ".zip", "work_zip_required")
    _require(all(not path.is_symlink() for path in (target, *target.parents)), "work_symlink_refused")
    _require(not target.exists(), "work_bundle_target_exists")
    payload = {**files, "BUILD.json": (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in sorted(payload.items()):
            entry = zipfile.ZipInfo("agentos-work/" + name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, raw)
    data = out.getvalue()
    create_only_bytes(target, data)
    _require(_read(target, MAX_BYTES + 65536) == data, "work_bundle_readback_mismatch")
    return {"status": "EXPORTED", "identity": manifest, "path": str(target),
            "sha256": sha(data), "bytes": len(data), "writes": [str(target)],
            "installation": "NOT_PERFORMED", "agent_read_observed": False}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="agentos work", description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("identity", help="Verify the installed Work version, build and content digest")
    export = commands.add_parser("bundle", help="Export the verified portable skill; never overwrite")
    export.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = identity() if args.command == "identity" else bundle(args.output)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    except (GateError, OSError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, GateError) else "work_content_unavailable"
        failure = {"status": "BLOCKED", "reason": reason}
        if args.command == "identity":
            failure["writes"] = []
        else:
            # A failed fsync/readback does not establish that no file exists.
            failure.update(effect_status="INSPECT_REQUESTED_OUTPUT", requested_output=str(args.output))
        print(json.dumps(failure))
        return 2
