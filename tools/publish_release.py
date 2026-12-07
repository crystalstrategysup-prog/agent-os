"""Publish exact pinned assets, reconciling unknown outcomes before any retry."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

CANONICAL_REPO = "crystalstrategysup-prog/agent-os"


def gh(*args):
    return subprocess.run(
        ["gh", *args], capture_output=True, text=True, timeout=120, check=False
    )


def api(path, missing=False):
    result = gh("api", path)
    if result.returncode:
        if missing and "HTTP 404" in result.stderr:
            return None
        raise RuntimeError("GITHUB_READ_FAILED")
    return json.loads(result.stdout)


def validate_release(release, tag, commit, notes=None):
    # The bounded remote tag dereference is authoritative; target_commitish may be a branch.
    if not (release["tag_name"] == tag and re.fullmatch(r"[0-9a-f]{40}", commit)):
        raise RuntimeError("VALIDATION_FAILED")
    if not (not release["draft"] and release["prerelease"]):
        raise RuntimeError("VALIDATION_FAILED")
    if notes is not None and release.get("body", "").replace("\r\n", "\n").rstrip("\n") != notes:
        raise RuntimeError("release notes differ from reviewed text")


def verify_asset(repo, tag, name, expected):
    with tempfile.TemporaryDirectory(prefix="agentos-release-readback-") as folder:
        result = gh(
            "release",
            "download",
            tag,
            "--repo",
            repo,
            "--pattern",
            name,
            "--dir",
            folder,
        )
        if result.returncode:
            raise RuntimeError("RELEASE_ASSET_READBACK_FAILED")
        data = (Path(folder) / name).read_bytes()
        if not hashlib.sha256(data).hexdigest() == expected:
            raise RuntimeError("published asset differs")


def verify_tag(repo, tag, commit):
    obj = api("repos/" + repo + "/git/ref/tags/" + tag)["object"]
    if obj["type"] != "tag":
        raise RuntimeError("annotated release tag required")
    for _ in range(4):
        if obj["type"] != "tag":
            break
        obj = api("repos/" + repo + "/git/tags/" + obj["sha"])["object"]
    if not (obj["type"] == "commit" and obj["sha"] == commit):
        raise RuntimeError("VALIDATION_FAILED")


def publish(repo, tag, folder, notes_file=None):
    if not repo == CANONICAL_REPO:
        raise RuntimeError("VALIDATION_FAILED")
    notes = None
    if notes_file is not None:
        with Path(notes_file).open("rb") as stream:
            raw_notes = stream.read(65537)
        if len(raw_notes) > 65536:
            raise RuntimeError("release notes exceed 64 KiB")
        notes = raw_notes.decode("utf-8").replace("\r\n", "\n").rstrip("\n")
        if not notes.strip() or "\x00" in notes:
            raise RuntimeError("nonempty UTF-8 release notes required")
    manifest = json.loads((folder / "MANIFEST.json").read_text())
    commit = manifest["source_commit"]
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise RuntimeError("VALIDATION_FAILED")
    if not (
        tag == "v" + manifest["version"]
        and re.fullmatch("v[0-9]+\\.[0-9]+\\.[0-9]+rc[0-9]+", tag)
    ):
        raise RuntimeError("VALIDATION_FAILED")
    hashes = {}
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if not (Path(name).name == name and re.fullmatch("[A-Za-z0-9_.-]+", name)):
            raise RuntimeError("VALIDATION_FAILED")
        if not (name not in hashes and re.fullmatch("[0-9a-f]{64}", digest)):
            raise RuntimeError("VALIDATION_FAILED")
        if not hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest:
            raise RuntimeError("VALIDATION_FAILED")
        hashes[name] = digest
    if not set(hashes) == set(manifest["artifacts"]) | {"MANIFEST.json"}:
        raise RuntimeError("VALIDATION_FAILED")
    for name, item in manifest["artifacts"].items():
        if not (
            item["sha256"] == hashes[name]
            and (folder / name).stat().st_size == item["size"]
        ):
            raise RuntimeError("VALIDATION_FAILED")
    hashes["SHA256SUMS"] = hashlib.sha256(
        (folder / "SHA256SUMS").read_bytes()
    ).hexdigest()
    verify_tag(repo, tag, commit)
    route = "repos/" + repo + "/releases/tags/" + tag
    release = api(route, missing=True)
    if release is None:
        gh(
            "release",
            "create",
            tag,
            "--repo",
            repo,
            "--verify-tag",
            "--target",
            commit,
            "--prerelease",
            "--latest=false",
            "--title",
            "AgentOS " + manifest["version"],
            "--notes",
            notes if notes is not None else f"AgentOS {manifest['version']} public release candidate. See the versioned CHANGELOG and hashed assets.",
        )
        release = api(route)
    validate_release(release, tag, commit, notes)
    names = [item["name"] for item in release["assets"]]
    if not (len(names) == len(set(names)) and set(names) <= set(hashes)):
        raise RuntimeError("unexpected or duplicate assets")
    for name in names:
        verify_asset(repo, tag, name, hashes[name])
    missing = sorted(set(hashes) - set(names))
    if missing:
        gh(
            "release",
            "upload",
            tag,
            "--repo",
            repo,
            *(str(folder / name) for name in missing),
        )
        release = api(route)
        validate_release(release, tag, commit, notes)
    names = [item["name"] for item in release["assets"]]
    if not (len(names) == len(set(names)) and set(names) == set(hashes)):
        raise RuntimeError("incomplete release after reconciliation")
    for name in names:
        verify_asset(repo, tag, name, hashes[name])
    verify_tag(repo, tag, commit)
    return {
        "status": "PASS",
        "tag": tag,
        "source_commit": commit,
        "assets_verified": hashes,
        "url": release["html_url"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--assets", required=True)
    parser.add_argument("--notes-file", type=Path, help="Reviewed UTF-8 notes, checked against the published release body")
    args = parser.parse_args()
    print(
        json.dumps(
            publish(args.repo, args.tag, Path(args.assets).resolve(), args.notes_file), sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
