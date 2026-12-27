"""Board advice must stay visible without replacing structural evidence."""

import pytest

from agent_os import project
from agent_os.board_coherence import review_stage
from test_foundation import documents, setup, start


@pytest.mark.parametrize("body", [
    "# Board DEV2\n|item|owner|in DEV2|",
    "# Board DEV2\n|a|in DEV1|\n|b|in DEV2|",
    "# Board DEV2\nCurrent build: DEV2\n|item|in DEV1|",
    "# Board DEV2\n## History\n|item|in DEV1|",
    "# Board DEV2\n~~~md\nCurrent build: DEV1\n~~~",
    "# Board DEV2\n|item|planned in DEV3|",
    "# Board DEV2 versus DEV3\nCurrent build: DEV3",
    "# Работа\n**Сборка** DEV3, local\n**Проверено** DEV2\n|a|в DEV1|",
    "# Board DEV12\nCurrent build: DEV123456789",
    "# Example DEV1\n|item|in DEV2|",
])
def test_no_guess(body):
    assert review_stage(body) == {}


def test_rollback_is_possible_and_references_are_distinct():
    notice = review_stage("# Board RC12\n**Сборка** RC10, local")["board_review"]
    assert notice["labels"] == ["RC12", "RC10"]
    assert notice["source"] == "title_and_current"
    stable = review_stage("# Work\nBuild: dev1\nТекущая сборка — DEV2")
    assert stable["board_review"]["source"] == "current_fields"


def test_registered_stage_reports_through_existing_checks(setup, monkeypatch):
    root = setup[0]
    task = start(setup)
    register = project.register_document
    seen = []

    def add_board(root, key, rel, *args):
        if key == "stage":
            path = root / rel
            path.write_text("# Доска · DEV1\n|Участок|Кто|Статус|\n|---|---|---|\n"
                            "|private|worker|в DEV2|\n|other|lead|в DEV2|\n"
                            + path.read_text())
        result = register(root, key, rel, *args)
        if key == "stage":
            seen.append(result["board_review"])
        else:
            assert "board_review" not in result
        return result

    monkeypatch.setattr(project, "register_document", add_board)
    ready = documents(setup, task)
    assert ready["status"] == "READY"
    notice = ready["board_review"]
    assert seen == [notice]
    assert notice["labels"] == ["DEV1", "DEV2"]
    assert notice["source"] == "title_and_rows"
    assert "private" not in str(notice)
    assert "board_review" not in project.load_project(root)["documents"]["stage"]
    for result in (project.check_ready(root, task), project.run_check(root, task, "unit"),
                   project.assess(root, task)):
        assert result["status"] == "PASS"
        assert result["board_review"] == notice
    path = root / project.load_project(root)["documents"]["stage"]["path"]
    path.write_text(path.read_text().replace("DEV1", "DEV2"))
    gate = project.check_ready(root, task)
    assert gate["status"] == "BLOCKED"
    assert "unreviewed_change:stage" in gate["errors"]
    assert "board_review" not in gate
