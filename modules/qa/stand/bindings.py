"""Portable identities for explicit, non-secret project input contracts."""
import hashlib
import os
from pathlib import Path
from .protocol import DIGEST, Invalid, encoded, identifier, sha

ANDROID_IGNORED = {".git", ".idea", ".gradle", ".kotlin", "build", ".cxx", ".externalNativeBuild"}


def android_source(root):
    digest = hashlib.sha256()
    for folder, dirs, files in os.walk(root, onerror=raise_io):
        here = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in ANDROID_IGNORED)
        for name in dirs + files:
            if (here / name).is_symlink():
                raise Invalid("Expected self-contained Android source without symlinks")
        for name in sorted(files):
            path = here / name
            if not path.is_file():
                raise Invalid("Expected regular Android source files")
            digest.update(path.relative_to(root).as_posix().encode() + b"\x00" + bytes.fromhex(sha(path)))
    return digest.hexdigest()


def raise_io(error):
    raise error


def bind(contract, options, cache=None):
    """Hash only a declared source and allowlisted nonsecret scenario parameters."""
    kind = contract["kind"]
    key = identifier(contract["input"])
    if kind not in {"file", "android_manifest", "android_tree"}:
        raise Invalid("Unsupported source binding kind")
    path = Path(options.get(key, ""))
    if not path.is_absolute():
        return None
    if kind == "android_manifest":
        module = options.get("android_module", "app")
        parts = [identifier(p) for p in module.split(":")]
        path = path.joinpath(*parts, "src", "main", "AndroidManifest.xml")
    key = (kind, path)
    if cache is not None and key in cache:
        source = cache[key]
    elif kind in {"file", "android_manifest"}:
        if not path.is_file():
            return None
        source = sha(path)
    else:
        if not path.is_dir():
            return None
        source = android_source(path.resolve())
    if cache is not None:
        cache[key] = source
    # A project owner declares only nonsecret scenario controls here.
    keys = contract.get("parameters", [])
    if not isinstance(keys, list):
        raise Invalid("Binding parameters must be a list")
    values = {identifier(k): options.get(k) for k in keys}
    record = {"source_sha256": source, "kind": kind, "parameters": values}
    return {"sha256": hashlib.sha256(encoded(record)).hexdigest(), "source_sha256": source}


def planned_binding(pair, options, cache=None):
    contract = pair.get("input_binding")
    if contract is None:
        return None
    key = pair["target_id"] + "/" + pair["case_id"]
    declared = options.get("expected_bindings", {}).get(key)
    local = bind(contract, options, cache)
    if declared is not None and (not isinstance(declared, str) or not DIGEST.fullmatch(declared)):
        raise Invalid("Invalid expected QA input binding")
    if declared and local and declared != local["sha256"]:
        raise Invalid("Observed source/scenario differs from the expected input binding")
    return declared or (local["sha256"] if local else None)


def bind_active_jobs(plan, inputs):
    cache = {}
    for job in plan["jobs"]:
        options = inputs.get(job["project_id"], {})
        job["input_binding_sha256"] = planned_binding(job["pair"], options, cache)
