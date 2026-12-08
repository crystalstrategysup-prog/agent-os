"""Build a hash-pinned public wheel and source archive for an explicit release."""

import argparse
import hashlib
import gzip
import importlib.metadata
import json
import os
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(argv, root, **kwargs):
    return subprocess.run(argv, cwd=root, check=True, **kwargs)


def export_commit(root, commit, source, folder, version):
    prefix = "agent-os-" + version
    run(
        [
            "git",
            "archive",
            "--format=zip",
            "--prefix=" + prefix + "/",
            "-o",
            str(source),
            commit,
        ],
        root,
        env={**os.environ, "TZ": "UTC"},
    )
    with zipfile.ZipFile(source) as archive:
        infos = archive.infolist()
        if (
            len(infos) > 100_000
            or sum(item.file_size for item in infos) > 128 * 1024 * 1024
        ):
            raise RuntimeError("SOURCE_ARCHIVE_BOUND")
        for item in infos:
            rel = Path(item.filename)
            mode = item.external_attr >> 16
            if (
                rel.is_absolute()
                or ".." in rel.parts
                or not rel.parts
                or rel.parts[0] != prefix
                or stat.S_ISLNK(mode)
            ):
                raise RuntimeError("UNSAFE_SOURCE_ARCHIVE")
        archive.extractall(folder)
        for item in infos:
            target = folder / item.filename
            mode = item.external_attr >> 16
            if not item.is_dir():
                target.chmod(0o755 if mode & 0o111 else 0o644)
    return folder / prefix


def verify_release_references(source):
    """Reject stale current package references before a wheel can be built."""
    source = source.resolve()
    canonical = source / "docs/COORDINATOR_KNOWLEDGE_INDEX.json"
    packaged = source / "src/agent_os/resources/docs/COORDINATOR_KNOWLEDGE_INDEX.json"
    try:
        raw = canonical.read_bytes()
        if packaged.read_bytes() != raw:
            raise ValueError("COORDINATOR_INDEX_MIRROR_MISMATCH")
        index = json.loads(raw)
        if (
            not isinstance(index, dict)
            or index.get("schema") != "agentos.coordinator-knowledge-index/v1"
            or not isinstance(index.get("documents"), list)
            or not index["documents"]
            or any(not isinstance(document, dict) for document in index["documents"])
        ):
            raise ValueError("COORDINATOR_INDEX_INVALID")
        names = set()
        identities = set()
        for document in index["documents"]:
            name = document.get("path")
            identity = document.get("id")
            expected = document.get("sha256")
            if (
                not isinstance(name, str)
                or not name
                or name in {".", ".."}
                or "/" in name
                or '\\' in name
                or not isinstance(identity, str)
                or not identity
                or name in names
                or identity in identities
                or not isinstance(expected, str)
                or not re.fullmatch("[0-9a-f]{64}", expected)
            ):
                raise ValueError("COORDINATOR_INDEX_INVALID")
            names.add(name)
            identities.add(identity)
            for folder in (canonical.parent, packaged.parent):
                path = folder / name
                if not path.is_file() or path.is_symlink() or digest(path) != expected:
                    raise ValueError("COORDINATOR_DOCUMENT_PIN_MISMATCH: " + name)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("COORDINATOR_INDEX_UNREADABLE") from exc

    # -I -S exclude ambient paths and installed packages. Import only the
    # exported verifier and stdlib, without an editable-install fallback.
    check = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-B",
            "-c",
            (
                "import json, sys; sys.path.insert(0, sys.argv[1]); "
                "from agent_os.module_registry import verify; "
                "result = verify(); print(json.dumps(result)); "
                "sys.exit(0 if result['status'] == 'PASS' else 1)"
            ),
            str(source / "src"),
        ],
        cwd=source,
        capture_output=True,
        text=True,
        check=False,
    )
    if check.returncode:
        raise ValueError("PACKAGED_MODULE_PIN_MISMATCH: " + check.stdout.strip())

    metadata = json.loads((source / "src/agent_os/resources/contracts/agentos-modules-v1.json").read_bytes())
    if "qa" in metadata["modules"]:
        # A matching resource pin alone cannot establish canonical-source parity.
        qa = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(source / "tools/sync_qa_resources.py")],
            cwd=source, text=True, capture_output=True, check=False,
        )
        if qa.returncode:
            raise ValueError("QA_SOURCE_PACKAGE_MISMATCH: " + qa.stdout.strip())

    project = tomllib.loads((source / "pyproject.toml").read_text())["project"]
    if project.get("name") == "crystal-agent-os":
        # Microscope is an integral distribution component. Its absence must not
        # turn the generic catalog's empty/partial iteration into a release PASS.
        if "microscope" not in metadata["modules"]:
            raise ValueError("MICROSCOPE_MODULE_REQUIRED")
        microscope = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(source / "tools/sync_microscope_resources.py")],
            cwd=source, text=True, capture_output=True, check=False,
        )
        if microscope.returncode:
            raise ValueError("MICROSCOPE_SOURCE_PACKAGE_MISMATCH: " + microscope.stdout.strip())
        work = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(source / "tools/sync_work_resources.py")],
            cwd=source, text=True, capture_output=True, check=False,
        )
        if work.returncode:
            raise ValueError("WORK_SOURCE_PACKAGE_MISMATCH: " + work.stdout.strip())


def build_wheel(source, output, epoch):
    env = {**os.environ, "SOURCE_DATE_EPOCH": str(epoch), "PYTHONHASHSEED": "0", "TZ": "UTC"}
    run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", str(output)],
        source,
        env=env,
        umask=0o022,
    )



def build_sdist(source, output, epoch):
    """Normalize setuptools' tar member times and the gzip timestamp."""
    with tempfile.TemporaryDirectory(prefix="agentos-pep517-sdist-") as name:
        raw = Path(name)
        run([sys.executable, "-m", "build", "--sdist", "--no-isolation", "--outdir", name], source,
            env={**os.environ, "SOURCE_DATE_EPOCH": str(epoch), "PYTHONHASHSEED": "0", "TZ": "UTC"})
        archives = list(raw.glob("*.tar.gz"))
        if len(archives) != 1:
            raise ValueError("EXPECTED_ONE_SDIST")
        target = output / archives[0].name
        with tarfile.open(archives[0], "r:gz") as old, target.open("xb") as compressed:
            with gzip.GzipFile(filename="", mode="wb", fileobj=compressed, mtime=epoch) as gz:
                with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as stable:
                    for item in sorted(old.getmembers(), key=lambda member: member.name):
                        if not (item.isdir() or item.isfile()) or ".." in Path(item.name).parts or Path(item.name).is_absolute():
                            raise ValueError("UNSAFE_SDIST_MEMBER")
                        item.mtime = epoch
                        item.uid = item.gid = 0
                        item.uname = item.gname = ""
                        item.mode = 0o755 if item.isdir() or item.mode & 0o111 else 0o644
                        item.pax_headers = {}
                        stable.addfile(item, old.extractfile(item) if item.isfile() else None)
    return target

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    if not re.fullmatch("[0-9]+\\.[0-9]+\\.[0-9]+(?:rc[0-9]+)?", version):
        raise RuntimeError("VALIDATION_FAILED")
    pin = json.loads((root / ".release" / (version + ".json")).read_text())
    if not (
        pin["version"] == version and re.fullmatch("[0-9a-f]{64}", pin["wheel_sha256"])
    ):
        raise RuntimeError("VALIDATION_FAILED")
    if not (
        isinstance(pin["source_date_epoch"], int)
        and pin["source_date_epoch"] >= 315532800
    ):
        raise RuntimeError("VALIDATION_FAILED")
    for package, required in pin["build_versions"].items():
        if not importlib.metadata.version(package) == required:
            raise RuntimeError("build tool version mismatch")
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise RuntimeError("VALIDATION_FAILED")
    run(["git", "diff", "--quiet", "HEAD", "--"], root)
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = out / ("agent-os-" + commit + ".zip")
    with tempfile.TemporaryDirectory(prefix="agentos-release-source-") as name:
        clean = export_commit(root, commit, source, Path(name), version)
        run([sys.executable, "-B", str(clean / "tools/sync_atlas.py")], clean)
        run([sys.executable, str(clean / "tools/verify_public.py")], clean)
        verify_release_references(clean)
        build_wheel(clean, out, pin["source_date_epoch"])
        sdist = build_sdist(clean, out, pin["source_date_epoch"]) if "sdist_sha256" in pin else None
    wheel = out / ("crystal_agent_os-" + version + "-py3-none-any.whl")
    if not digest(wheel) == pin["wheel_sha256"]:
        raise RuntimeError("wheel differs from reviewed release pin")
    artifacts = [wheel, source]
    if sdist:
        if digest(sdist) != pin["sdist_sha256"]:
            raise RuntimeError("sdist differs from reviewed release pin")
        artifacts.append(sdist)
    manifest = {
        "schema": "agentos.public-release/v1",
        "version": version,
        "source_commit": commit,
        "source_date_epoch": pin["source_date_epoch"],
        "build_versions": pin["build_versions"],
        "artifacts": {
            p.name: {"sha256": digest(p), "size": p.stat().st_size}
            for p in artifacts
        },
        "verification_scope": "hash-pinned public source/wheel; installation and session adoption require separate receipts",
    }
    public_manifest = out / "MANIFEST.json"
    public_manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (out / "SHA256SUMS").write_text(
        "".join(
            digest(p) + "  " + p.name + "\n" for p in (*artifacts, public_manifest)
        )
    )
    print(
        json.dumps(
            {
                "status": "PASS",
                "version": version,
                "source_commit": commit,
                "wheel_sha256": digest(wheel),
            }
        )
    )


if __name__ == "__main__":
    main()
