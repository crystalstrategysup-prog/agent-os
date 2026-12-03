"""Reference checks must use the exported source and its packaged resources."""

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("reference_release_package", ROOT / "tools/release_package.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)
INDEX = "COORDINATOR_KNOWLEDGE_INDEX.json"
PACKAGE = Path("src/agent_os")
RESOURCES = PACKAGE / "resources"


def write_json(path, data):
    path.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")


@pytest.fixture
def clean_source(tmp_path):
    source = tmp_path / "exported"
    package = source / PACKAGE
    resources = source / RESOURCES
    canonical = source / "docs"
    mirror = resources / "docs"
    for folder in (canonical, mirror, resources / "contracts"):
        folder.mkdir(parents=True)
    (source / "pyproject.toml").write_text('[project]\nname="fixture"\nversion="1.0.0"\n', encoding="utf-8")
    (package / "__init__.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
    shutil.copyfile(ROOT / PACKAGE / "module_registry.py", package / "module_registry.py")

    contract_body = b"fixture module contract\n"
    contract_path = "contracts/fixture.txt"
    (resources / contract_path).write_bytes(contract_body)
    pin = {"path": contract_path, "sha256": hashlib.sha256(contract_body).hexdigest()}
    write_json(resources / "contracts/agentos-modules-v1.json", {
        "schema": "agentos.modules/v1",
        "modules": {"fixture": {"version": "1.0.0", "pins": [pin]}},
    })

    documents = []
    for doc_id in ("first", "second"):
        path = doc_id + ".md"
        body = (doc_id + " current source\n").encode()
        for folder in (canonical, mirror):
            (folder / path).write_bytes(body)
        documents.append({
            "id": doc_id, "path": path, "status": "SOURCE_CONTRACT",
            "sha256": hashlib.sha256(body).hexdigest(),
        })
    for folder in (canonical, mirror):
        write_json(folder / INDEX, {"schema": "agentos.coordinator-knowledge-index/v1", "documents": documents})
    return source


def test_current_module_and_document_references_pass(clean_source):
    BUILDER.verify_release_references(clean_source)


def test_modified_module_resource_is_rejected(clean_source):
    (clean_source / RESOURCES / "contracts/fixture.txt").write_bytes(b"fixture module changed\n")
    with pytest.raises(ValueError):
        BUILDER.verify_release_references(clean_source)


def test_agreeing_doc_copies_still_have_to_match_their_current_pin(clean_source):
    for folder in (clean_source / "docs", clean_source / RESOURCES / "docs"):
        (folder / "second.md").write_bytes(b"updated document, previous pin\n")
    with pytest.raises(ValueError):
        BUILDER.verify_release_references(clean_source)


def test_individually_coherent_divergent_indexes_are_rejected(clean_source):
    path = clean_source / RESOURCES / "docs" / INDEX
    index = json.loads(path.read_bytes())
    index["documents"].reverse()
    write_json(path, index)
    with pytest.raises(ValueError):
        BUILDER.verify_release_references(clean_source)


def test_packaged_document_is_checked_even_when_canonical_pin_matches(clean_source):
    (clean_source / RESOURCES / "docs/first.md").write_bytes(b"different packaged document\n")
    with pytest.raises(ValueError):
        BUILDER.verify_release_references(clean_source)
