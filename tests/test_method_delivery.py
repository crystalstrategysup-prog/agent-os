"""Check the actual public method paths and the example shipped to Work."""
import hashlib
import itertools
import json
import posixpath
import re
import runpy
import zipfile
from pathlib import Path

import pytest
from test_causal_guidance_loading import request, run_cli

from agent_os import context_gate, engineering_guidance, work_module


@pytest.mark.parametrize("method", engineering_guidance.METHODS)
def test_select_from_one_response(method):
    direct = run_cli("workflow", "guidance", "--method", method)
    check_reading(direct)


def check_reading(g):
    p = g["reading"]["starts"] + [len(g["content"])]
    i = g["reading"]["selected"]
    assert p[0] == 0 and sorted(set(p)) == p
    selected = g["content"][p[i]:]
    assert hashlib.sha256(selected.encode()).hexdigest() == g["sections"][-1]["content_sha256"]
    for start, end in itertools.pairwise(p):
        section = g["content"][start:end]
        assert section.startswith("##") and len(section.strip().splitlines()) > 1
    if g["source"].endswith("#causal-debugging"):
        assert "Reconcile UNKNOWN" in g["content"][p[i]:p[i + 1]]
        assert "no artificial reversal" in selected
        assert "necessary reversal" in selected


def test_resume_same_packet(tmp_path, monkeypatch):
    capsule = context_gate.build(tmp_path / "home", request("continuation"))
    monkeypatch.setattr(engineering_guidance, "PROCESS_PATH", tmp_path / "missing")
    g = json.loads(json.dumps(capsule))["foundation_guidance"]
    check_reading(g)
    assert "one executable example" in g["planning"]["content"]
    assert g["behavior_compliance"] == "NOT_PROVEN"


def test_exported_handoffs_and_join(tmp_path):
    target = tmp_path / "work.zip"
    identity = work_module.bundle(target)["identity"]
    with zipfile.ZipFile(target) as archive:
        assert json.loads(archive.read("agentos-work/BUILD.json")) == identity
        files = {n: archive.read(n).decode() for n in archive.namelist() if n.endswith(".md")}
        for name, body in files.items():
            for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", body):
                if link.startswith("https://"):
                    continue
                rel, _, anchor = link.partition("#")
                member = posixpath.normpath(posixpath.join(posixpath.dirname(name), rel)) if rel else name
                assert member in archive.namelist()
                if anchor:
                    headings = re.findall(r"^#+ (.+)$", files[member], re.MULTILINE)
                    assert anchor in [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings]
    hygiene = files["agentos-work/references/WORKSPACE_HYGIENE.md"]
    assert "External references" in hygiene
    root = Path(__file__).resolve().parents[1]
    paths = re.findall(r"`((?:docs|schemas|src)/[\w./-]+)(?:#[\w-]+)?`", hygiene)
    assert len(set(paths)) >= 4
    assert all((root / path).is_file() for path in paths)
    body = files["agentos-work/references/single-chat-development.md"]
    assert "## Reconcile the result" in body
    assert "final receipt" in body
    sample = body.split("## Check a shared example", 1)[1].split("```python\n", 1)[1].split("```", 1)[0]
    script = tmp_path / "join_example.py"
    script.write_text(sample)
    namespace = runpy.run_path(str(script))
    events, views = namespace["events"], namespace["views"]
    assert namespace["check_join"](events, views) == (0, 47)
    with pytest.raises(ValueError) as error:
        namespace["check_join"](events, {**views, 24: (47, 47)})
    assert error.value.args == ((24, (23, 23), (47, 47)),)
