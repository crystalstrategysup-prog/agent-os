"""Built-in, offline Crystal Microscope and its effect-free context descriptor.

The facade checks the required module and exact engine bytes before execution.
The portable skill is a generated delivery; no installed skill or owner state is
needed by these native commands. Package integrity is not verification of data.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path, PurePosixPath
from types import ModuleType

from . import __version__
from .profile_adapter import SECRET
from .safeio import GateError

MODULE_ID = "microscope"
MODULE_VERSION = "1.0.0"
PROFILE_SCHEMA = "crystal-microscope/v1"
COMMANDS = ("status", "validate", "render", "extract")
DEFAULT_DEPTH = 1
_EVIDENCE_BY_DEPTH = {
    1: "Identify the selected object, one relevant observation, its source and its limits.",
    2: "Check one boundary: its input, output, state owner and actual consumer.",
    3: "Trace one scenario through its relevant transitions to the consumer's observed result.",
    4: "Examine the mechanism at the selected transition and test a prediction that distinguishes plausible causes.",
    5: "Check the explanation against independent evidence and a material alternative, failure or recovery case.",
}
_RESOURCES = Path(__file__).resolve().parent / "resources"
_MANIFEST = "contracts/agentos-modules-v1.json"
_ENGINE = "microscope/engine.py"
_PORTABLE = "skills/crystal-microscope/scripts/microscope.py"
_REQUIRED_PINS = frozenset((_ENGINE, _PORTABLE))
_MAX_FILE_BYTES = 1024 * 1024
_MAX_MODULE_BYTES = 2 * 1024 * 1024
_MAX_PINS = 32


class _IntegrityError(ValueError):
    """A stable code; private file contents are not included in diagnostics."""


def normalize_investigation(value: object) -> dict:
    """Keep one portable investigation question with its own evidence depth."""
    if not isinstance(value, dict) or set(value) - {"question", "depth"}:
        raise GateError("microscope_investigation_invalid")
    question = value.get("question")
    if (not isinstance(question, str) or not question.strip() or len(question) > 4000
            or "\x00" in question):
        raise GateError("microscope_question_required")
    if SECRET.search(question):
        raise GateError("microscope_secret_like_question_refused")
    depth = value.get("depth", DEFAULT_DEPTH)
    if type(depth) is not int or depth not in _EVIDENCE_BY_DEPTH:
        raise GateError("microscope_depth_must_be_1_to_5")
    return {"question": question, "depth": depth}


def _investigation_fields(investigation: dict | None) -> dict:
    selected = normalize_investigation(investigation) if investigation is not None else None
    return {
        "investigation": selected,
        "default_depth": DEFAULT_DEPTH,
        "requested_evidence": _EVIDENCE_BY_DEPTH[selected["depth"]] if selected else None,
    }


def describe_context(development: dict | None = None, *, investigation: dict | None = None) -> dict:
    """Describe the integral module after bounded read-only own-module checks.

    The caller owns the validated saved development choice. This verifies package
    bytes without executing the engine or checking unrelated module resources.
    No full audit, new profile, owner state or collection follows from lookup.
    """
    raw, checked = _checked_engine(verify_package=False)
    return {
        "schema": "agentos.microscope-context/v1",
        "module_id": MODULE_ID,
        "module_version": MODULE_VERSION,
        "profile_schema": PROFILE_SCHEMA,
        "required": True,
        "integral": True,
        "engine_path": _ENGINE,
        "portable_path": _PORTABLE,
        "engine_sha256": hashlib.sha256(raw).hexdigest(),
        "files_checked": checked,
        "development": copy.deepcopy(development),
        **_investigation_fields(investigation),
        "commands": {
            "status": {"command": "agentos microscope status", "effect": "read_only"},
            "validate": {"command": "agentos microscope validate INPUT", "effect": "read_only"},
            "render": {"command": "agentos microscope render INPUT --output NEW_HTML", "effect": "create_new_file"},
            "extract": {"command": "agentos microscope extract INPUT --output NEW_JSON", "effect": "create_new_file"},
        },
        "collection": "EXPLICIT_EXISTING_EVIDENCE_ONLY",
        "collection_started": False,
        "claims_verified": False,
        "integrity_checked": True,
        "pins_verified": True,
        "full_audit_required": False,
        "profile_creation_required": False,
        "authority_granted": False,
        "writes": [],
    }


def _relative(name: object) -> str:
    if (not isinstance(name, str) or not name or len(name) > 512
            or "\\" in name or "\x00" in name):
        raise _IntegrityError("MICROSCOPE_CATALOG_INVALID")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in name.split("/")):
        raise _IntegrityError("MICROSCOPE_CATALOG_INVALID")
    return name


def _read_resource(name: str, limit: int = _MAX_FILE_BYTES) -> bytes:
    name = _relative(name)
    path = _RESOURCES
    if path.is_symlink() or not path.is_dir():
        raise _IntegrityError("MICROSCOPE_RESOURCE_UNAVAILABLE")
    for part in PurePosixPath(name).parts[:-1]:
        path = path / part
        if path.is_symlink() or not path.is_dir():
            raise _IntegrityError("MICROSCOPE_RESOURCE_UNAVAILABLE")
    path = path / PurePosixPath(name).name
    if path.is_symlink():
        raise _IntegrityError("MICROSCOPE_RESOURCE_UNAVAILABLE")
    try:
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                raise _IntegrityError("MICROSCOPE_RESOURCE_UNAVAILABLE")
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise _IntegrityError("MICROSCOPE_RESOURCE_UNAVAILABLE")
        return raw
    except OSError as exc:
        raise _IntegrityError("MICROSCOPE_RESOURCE_UNAVAILABLE") from exc


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _IntegrityError("MICROSCOPE_CATALOG_INVALID")
        result[key] = value
    return result


def _checked_engine(*, verify_package: bool = True) -> tuple[bytes, int]:
    """Return the exact checked code bytes; loading never reopens the engine."""
    try:
        catalog = json.loads(_read_resource(_MANIFEST), object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise _IntegrityError("MICROSCOPE_CATALOG_INVALID") from exc
    if (not isinstance(catalog, dict) or catalog.get("schema") != "agentos.modules/v1"
            or not isinstance(catalog.get("modules"), dict)):
        raise _IntegrityError("MICROSCOPE_CATALOG_INVALID")
    module = catalog["modules"].get(MODULE_ID)
    if module is None:
        raise _IntegrityError("MICROSCOPE_MODULE_MISSING")
    if (not isinstance(module, dict) or module.get("version") != MODULE_VERSION
            or not isinstance(module.get("pins"), list) or len(module["pins"]) > _MAX_PINS):
        raise _IntegrityError("MICROSCOPE_CATALOG_INVALID")
    pins = {}
    for pin in module["pins"]:
        if not isinstance(pin, dict):
            raise _IntegrityError("MICROSCOPE_CATALOG_INVALID")
        name = _relative(pin.get("path"))
        if (name in pins or not name.startswith(("microscope/", "skills/crystal-microscope/"))
                or not isinstance(pin.get("sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]) is None):
            raise _IntegrityError("MICROSCOPE_CATALOG_INVALID")
        pins[name] = pin["sha256"]
    if not _REQUIRED_PINS <= pins.keys():
        raise _IntegrityError("MICROSCOPE_REQUIRED_PIN_MISSING")
    raw_files = {}
    total = 0
    for name, expected in pins.items():
        raw = _read_resource(name)
        total += len(raw)
        if total > _MAX_MODULE_BYTES:
            raise _IntegrityError("MICROSCOPE_RESOURCE_UNAVAILABLE")
        if hashlib.sha256(raw).hexdigest() != expected:
            raise _IntegrityError("MICROSCOPE_PIN_MISMATCH")
        raw_files[name] = raw
    if raw_files[_ENGINE] != raw_files[_PORTABLE]:
        raise _IntegrityError("MICROSCOPE_PORTABLE_MISMATCH")
    # Use the package's existing common inventory as well. An absent microscope
    # entry or empty own pins cannot hide behind that inventory's generic PASS.
    if verify_package:
        from .module_registry import verify

        try:
            result = verify()
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise _IntegrityError("PACKAGED_MODULE_PIN_MISMATCH") from exc
        if result.get("status") != "PASS":
            raise _IntegrityError("PACKAGED_MODULE_PIN_MISMATCH")
    return raw_files[_ENGINE], len(pins)


def _load_engine(raw: bytes) -> ModuleType:
    module = ModuleType("agent_os._microscope_engine")
    module.__file__ = str(_RESOURCES / _ENGINE)
    module.__package__ = "agent_os"
    exec(compile(raw, module.__file__, "exec", dont_inherit=True), module.__dict__)
    return module


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentos microscope", allow_abbrev=False,
        description="Validate and view explicit Crystal Microscope profiles offline.")
    actions = parser.add_subparsers(dest="command", required=True)
    status = actions.add_parser("status", help="Check the integral packaged module without loading its engine")
    status.add_argument("--question", help="Question for one read-only investigation")
    status.add_argument("--depth", type=int, help="Requested evidence depth for that question (1–5, default 1)")
    for name in ("validate", "render", "extract"):
        action = actions.add_parser(name)
        action.add_argument("input", type=Path)
        if name != "validate":
            action.add_argument("--output", required=True, type=Path,
                help="New file only; existing output is never overwritten")
    return parser


def _base_result() -> dict:
    return {
        "schema": "agentos.microscope-status/v1",
        "release": __version__,
        "module_id": MODULE_ID,
        "module_version": MODULE_VERSION,
        "profile_schema": PROFILE_SCHEMA,
        "integral": True,
        "claims_verified": False,
        "collection_started": False,
        "authority_granted": False,
        "writes": [],
    }


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = _parser().parse_args(argv)
    try:
        raw, checked = _checked_engine()
    except _IntegrityError as exc:
        print(json.dumps({**_base_result(), "status": "BLOCKED", "reason": str(exc),
                          "pins_verified": False}, ensure_ascii=True))
        return 2
    if args.command == "status":
        selection = None
        if args.question is not None or args.depth is not None:
            selection = {"question": args.question}
            if args.depth is not None:
                selection["depth"] = args.depth
        try:
            investigation = _investigation_fields(selection)
        except GateError as exc:
            print(json.dumps({**_base_result(), "status": "BLOCKED", "reason": str(exc)}))
            return 2
        print(json.dumps({**_base_result(), "status": "PASS", "engine": "PACKAGED",
                          "pins_verified": True, "files_checked": checked,
                          "engine_sha256": hashlib.sha256(raw).hexdigest(),
                          "commands": list(COMMANDS), **investigation}, ensure_ascii=True))
        return 0
    engine = _load_engine(raw)
    return engine.main(argv, prog="agentos microscope")


if __name__ == "__main__":
    raise SystemExit(main())
