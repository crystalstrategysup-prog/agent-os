"""The owner chooser must only route messages to conversational Codex threads."""

import json
import os

import pytest

from agent_os import dispatch_gate
from agent_os.config import AgentOSPaths, default_config
from agent_os.session_hub import CodexRunner, DispatchResult, discover_sessions
from agent_os.telegram_bot import ChatState, SessionBot

OWNER = 42
CHAT = 7
CONVERSATION = "00000000-0000-4000-8000-000000000001"
REVIEW = "00000000-0000-4000-8000-000000000002"


class RecordingAPI:
    def __init__(self):
        self.calls = []

    def call(self, method, **params):
        self.calls.append((method, params))
        return True


@pytest.fixture
def hub(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTOS_USER_HOME", str(tmp_path / "agentos-overlay"))
    root = tmp_path / "sessions"
    root.mkdir()
    config = default_config()
    config["codex"]["session_roots"] = [str(root)]
    config["telegram_session_hub"].update(owner_ids=[OWNER], max_sessions=1)
    bot = SessionBot(AgentOSPaths.discover(tmp_path / "home"), config, RecordingAPI())
    return root, config, bot


def rollout(root, identity, metadata, modified):
    path = root / f"rollout-{identity}.jsonl"
    payload = {"id": identity, "cwd": str(root.parent), **metadata}
    path.write_text(json.dumps({"type": "session_meta", "payload": payload}) + "\n", encoding="utf-8")
    os.utime(path, (modified, modified))


def owner_message(bot, text):
    bot.handle({"message": {"chat": {"id": CHAT}, "from": {"id": OWNER}, "text": text}})


def owner_select(bot, identity):
    bot.handle({"callback_query": {"id": "synthetic", "from": {"id": OWNER},
                                  "message": {"chat": {"id": CHAT}}, "data": "sess:" + identity}})


def test_menu_fills_limit_with_conversation(hub):
    root, _, bot = hub
    rollout(root, CONVERSATION, {"thread_source": "user"}, 100)
    rollout(root, REVIEW, {"thread_source": "guardian_review"}, 200)
    owner_message(bot, "/sessions")
    _, params = bot.api.calls[-1]
    callbacks = [button["callback_data"] for row in params["reply_markup"]["inline_keyboard"] for button in row]
    assert callbacks == ["sess:" + CONVERSATION]


def test_rejected_old_button_clears_previous_selection(hub):
    root, _, bot = hub
    rollout(root, CONVERSATION, {"thread_source": "user"}, 100)
    rollout(root, REVIEW, {"source": {"subagent": {"other": "guardian"}}}, 200)
    owner_select(bot, CONVERSATION)
    assert bot.states[CHAT].target == CONVERSATION
    owner_select(bot, REVIEW)
    assert bot.states.get(CHAT, ChatState()) == ChatState()


def test_previously_selected_review_does_not_claim_or_dispatch(hub, monkeypatch):
    root, _, bot = hub
    rollout(root, REVIEW, {"thread_source": "guardian_review"}, 100)
    bot.states[CHAT] = ChatState("target_session", REVIEW)
    actions = []
    monkeypatch.setattr(dispatch_gate, "claim", lambda *args, **kwargs: actions.append("claim"))

    def local_result(command, prompt):
        actions.append("run")
        return DispatchResult("synthetic", REVIEW, "fixture", 0)

    monkeypatch.setattr(bot.runner, "_run", local_result)
    owner_message(bot, "synthetic text")
    assert actions == []
    assert bot.states.get(CHAT, ChatState()) == ChatState()


@pytest.mark.parametrize(
    ("metadata", "guardian"),
    [
        ({"thread_source": "guardian_review"}, True),
        ({"source": {"subagent": {"other": "guardian"}}}, True),
        ({"thread_source": "guardian_review", "source": {"subagent": {"other": "guardian"}}}, True),
        ({"thread_source": "user", "source": "vscode"}, False),
        ({"thread_source": "agent_created_thread"}, False),
        ({"thread_source": "subagent", "source": {"subagent": {"thread_spawn": {}}}}, False),
        ({"source": {"subagent": {"other": "worker"}}}, False),
        ({"source": "cli", "notes": "guardian_review"}, False),
        ({}, False),
    ],
)
def test_inventory_and_selection_use_only_explicit_role_markers(hub, metadata, guardian):
    root, config, _ = hub
    rollout(root, CONVERSATION, metadata, 100)
    listing = discover_sessions(config)
    assert [(row.session_id, row.is_guardian_review) for row in listing] == [(CONVERSATION, guardian)]
    selectable = discover_sessions(config, interactive_only=True)
    assert [row.session_id for row in selectable] == ([] if guardian else [CONVERSATION])


def test_guard_checks_canonical_id_and_keeps_legacy_resume_routes(hub, monkeypatch):
    root, config, _ = hub
    runner = CodexRunner(config)
    claims = []
    runs = []

    def record_claim(prompt, *, destination_session):
        claims.append((destination_session, prompt))

    def record_run(command, prompt):
        runs.append((command[-2], prompt))
        return DispatchResult("synthetic", command[-2], "fixture", 0)

    monkeypatch.setattr(dispatch_gate, "claim", record_claim)
    monkeypatch.setattr(runner, "_run", record_run)
    missing = "99999999-9999-4999-8999-999999999999"
    rollout(root, REVIEW, {"source": {"subagent": {"other": "guardian"}}}, 100)
    original = root / f"rollout-{REVIEW}.jsonl"
    original.rename(root / f"rollout-{REVIEW}-{CONVERSATION}.jsonl")
    rollout(root, CONVERSATION, {}, 101)
    for index in range(501):
        identity = f"aaaaaaaa-aaaa-4aaa-8aaa-{index:012x}"
        rollout(root, identity, {"thread_source": "user"}, 200 + index)
    assert not {CONVERSATION, REVIEW}.intersection(row.session_id for row in discover_sessions(config, limit=500))

    with pytest.raises(ValueError, match="^session_is_guardian_review$"):
        runner.continue_session(REVIEW, "review guard")
    assert claims == runs == []

    runner.continue_session(CONVERSATION, "ordinary old conversation")
    runner.continue_session(missing, "legacy resume by id")
    expected = [(CONVERSATION, "ordinary old conversation"), (missing, "legacy resume by id")]
    assert claims == runs == expected


def test_inventory_duplicate_keeps_guardian_evidence_for_selection(hub):
    root, config, bot = hub
    rollout(root, REVIEW, {"thread_source": "guardian_review"}, 100)
    (root / f"rollout-{REVIEW}.jsonl").rename(root / f"old-{REVIEW}.jsonl")
    rollout(root, REVIEW, {}, 200)
    rollout(root, CONVERSATION, {"thread_source": "user"}, 90)

    assert [r.session_id for r in discover_sessions(config, interactive_only=True)] == [CONVERSATION]
    owner_select(bot, REVIEW)
    assert bot.states.get(CHAT, ChatState()) == ChatState()


def test_canonical_guard_is_case_insensitive(hub, monkeypatch):
    root, config, _ = hub
    review = "eedddddd-0000-4000-8000-000000000002"
    rollout(root, review, {"thread_source": "guardian_review"}, 100)
    runner = CodexRunner(config)
    actions = []
    monkeypatch.setattr(dispatch_gate, "claim", lambda prompt, **kw: actions.append(kw["destination_session"]))
    monkeypatch.setattr(runner, "_run", lambda cmd, prompt: DispatchResult("synthetic", cmd[-2], "", 0))

    with pytest.raises(ValueError, match="^session_is_guardian_review$"):
        runner.continue_session(review.upper(), "case-normalized review")
    assert actions == []



def test_unrelated_malformed_metadata_preserves_legacy_resume(hub, monkeypatch):
    root, config, _ = hub
    runner = CodexRunner(config)
    actions = []
    monkeypatch.setattr(dispatch_gate, "claim", lambda prompt, **kw: actions.append(kw["destination_session"]))
    monkeypatch.setattr(runner, "_run", lambda cmd, prompt: DispatchResult("synthetic", cmd[-2], "", 0))
    (root / "partial-export.jsonl").write_text('null\n{"type": "session_meta", "payload": null}\n',
                                               encoding="utf-8")
    runner.continue_session(CONVERSATION, "legacy resume")
    assert actions == [CONVERSATION]
