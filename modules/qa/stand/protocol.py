import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")
STATUSES = {"PASS", "FAIL", "NOT_RUN", "INFRA_ERROR", "UNKNOWN"}
RECOVERY = {"NOT_REQUIRED", "VERIFIED", "UNKNOWN"}


class Invalid(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise Invalid(f"Invalid ID: {str(value)[:120]}")
    return value


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def checked_dict(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Invalid(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=checked_dict,
                      parse_constant=lambda value: (_ for _ in ()).throw(Invalid(f"Invalid JSON value: {value}")))


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def write(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode() + b"\n"
    write_bytes(path, data)


def sha(path):
    with Path(path).open("rb") as src:
        digest = hashlib.sha256()
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def seal(path, value):
    digest = hashlib.sha256(encoded(value)).hexdigest()
    write(path, {"sha256": digest, "payload": value})
    return digest


def unseal(path):
    wrapper = read(path)
    if not isinstance(wrapper, dict) or set(wrapper) != {"sha256", "payload"}:
        raise Invalid("Invalid record envelope")
    digest = hashlib.sha256(encoded(wrapper["payload"])).hexdigest()
    if digest != wrapper["sha256"]:
        raise Invalid("Record digest mismatch")
    return wrapper["payload"], digest


def file_in(root, relative):
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise Invalid("Invalid relative filename")
    part = Path(relative)
    if part.is_absolute() or any(item in {"", ".", ".."} for item in relative.split("/")):
        raise Invalid("File escapes its evidence directory")
    path = root
    for item in part.parts:
        path = path / item
        if path.is_symlink():
            raise Invalid("Symlink in evidence path")
    if not path.is_file():
        raise Invalid("Evidence file is missing")
    return path


def valid_result(result, job):
    if not isinstance(result, dict) or result.get("status") not in STATUSES:
        raise Invalid("Unknown adapter status")
    if not nonempty(result.get("detail")) or result.get("recovery") not in RECOVERY:
        raise Invalid("Missing detail or recovery status")
    if result.get("domain") != job["domain"]:
        raise Invalid("Result evidence domain differs from plan")
    env, artifact = result.get("environment"), result.get("artifact")
    if not isinstance(env, dict) or not isinstance(artifact, dict):
        raise Invalid("Environment and artifact must be objects")
    if not isinstance(result.get("evidence"), list):
        raise Invalid("Evidence must be a list of relative filenames")
    if result["status"] not in {"PASS", "FAIL"}:
        return
    if not result["evidence"] or not all(nonempty(env.get(k)) for k in ("os", "arch")):
        raise Invalid("Executed case requires primary evidence, observed OS and architecture")
    if not all(nonempty(artifact.get(k)) for k in ("identity", "kind", "sha256")):
        raise Invalid("Executed case requires artifact identity, kind and SHA-256")
    if not DIGEST.fullmatch(artifact["sha256"]) or artifact.get("evidence_scope") != job["domain"]:
        raise Invalid("Invalid artifact digest or evidence scope")
    expected = job.get("expected_artifact_sha256")
    if expected and expected != artifact["sha256"]:
        raise Invalid("Observed artifact SHA-256 differs from pinned input")
    if job.get("artifact_kind") and artifact["kind"] != job["artifact_kind"]:
        raise Invalid("Observed artifact kind differs from the plan")
    for key, value in job.get("match_environment", {}).items():
        if env.get(key) != value:
            raise Invalid(f"Observed environment does not match {key}")
    if job["domain"] in {"original_signed_artifact", "physical_lab"}:
        if not job.get("resource_id") or not expected or not job.get("match_environment"):
            raise Invalid("Physical acceptance needs owning resource, pinned build and planned environment")
        if job["domain"] == "original_signed_artifact" and artifact.get("signature_verified") is not True:
            raise Invalid("Missing verified original signature")
    if job.get("resource_id"):
        proof = result.get("recovery_evidence", {})
        before, after = proof.get("baseline"), proof.get("restored")
        if result["recovery"] != "VERIFIED" or before == after or not {before,after}.issubset(result["evidence"]):
            raise Invalid("Exclusive recovery needs distinct baseline and restoration files")


def unavailable(job, status, detail, recovery="NOT_REQUIRED"):
    return dict(status=status, detail=detail, domain=job["domain"], environment={},
                artifact={}, evidence=[], recovery=recovery)
