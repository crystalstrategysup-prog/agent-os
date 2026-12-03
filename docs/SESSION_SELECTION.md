# Interactive session selection

## Current stage

The 0.8.0rc2071 correction separates diagnostic session inventory from the
selection of an existing conversation for an owner message. Scope is the
metadata reader, Telegram chooser, explicit UUID resume boundary and two stale
packaged instruction pins, at retained
development level 3. The preceding bounded diagnosis is complete. The original
task is to preserve valid conversation continuation while excluding explicitly
identified internal review workers.

## Metadata and selection contract

The bounded session reader retains UUID, filesystem update time, workspace and
source path. It also reports the additive boolean `is_guardian_review` for the
selected record. A positive signal is exactly either
`session_meta.payload.thread_source == "guardian_review"` or
`session_meta.payload.source.subagent.other == "guardian"`.
Other source values, including ordinary spawned agents and agent-created
conversations, do not establish that role. Conversation text is not inspected.

The ordinary `agentos sessions` inventory keeps review records. Its
`updated_at` remains filesystem modification time, not proof of a conversation
event at that time. The Telegram chooser uses the interactive subset, applying
the review exclusion before the menu limit. For duplicate canonical UUIDs,
a positive review marker in any known copy wins for interactive selection.
UUID comparison is case insensitive. The metadata ID has precedence over UUIDs
appearing in a filename.

The same subset validates callbacks. An invalid or obsolete selection clears
the previous target instead of leaving a different conversation selected.
Immediately before an explicit UUID resume reaches the existing one-time
dispatch claim, the runner checks known copies again. A known review worker
raises `session_is_guardian_review`, without claiming or launching. The bot
clears that target from its in-memory selection.

The dispatch check is not restricted to the latest 500 files. Legacy resumes
whose metadata is absent from the configured roots retain their previous
behavior and existing dispatch prerequisites. This is a positive metadata
classification, not proof of every platform role or a new authorization grant.
Default roots still exclude archived directories unless configured. Reading is
limited to the existing bounded prefix of each file; no transcript is exported.
Unrelated non-object JSON, malformed metadata payloads and files disappearing
during discovery do not crash selection or an otherwise valid resume.


## Packaged instruction identity correction

The same release reconciles two stale entries in
`resources/contracts/agentos-modules-v1.json`: the bundled project-entry and
Atlas skills. Their current bytes were already present in reviewed commit
`862ba23b7a4f2063ff73f6a701b0909a7308d3b9` and retained in the rc2070 source.
The registry still described older bytes. As a result, the integrated Function
Extractor wrapper returned `PACKAGED_MODULE_PIN_MISMATCH` before reaching an
ordinary STRICT graph-limit check.

Only those two recorded hashes change. Skill content, all Function Extractor
file pins and the verification guard remain unchanged. The existing positive
module-registry and integrated CLI checks establish that the package now reaches
its intended behavior. The existing independent tamper test must still reject
changed module bytes. Matching pins do not prove instruction adoption by a
running agent.

## Acceptance and verification

Synthetic checks use the real chooser and runner with an in-memory Telegram API,
a recorded dispatch claim and a fake executor. They must establish:

- the original erroneous menu, callback and stale-target cases fail on rc2070;
- both positive role signals exclude a target before the menu limit;
- stale selection never consumes a dispatch claim or launches the executor;
- ordinary, legacy, agent-created and spawned conversations preserve their
  existing behavior, including previously selected targets outside the menu;
- conflicting copies, UUID letter case and unrelated malformed records preserve
  the same selection and dispatch boundary.

The release also requires the repository's tests, resource/public checks,
independent source review and pinned reproducible artifacts. Source checks and
test doubles do not prove live Telegram delivery or Codex provider acceptance.
No live message or platform review task is needed for this qualification.

## Compatibility, installation and rollback

There is no configuration or persistent-state migration. The public inventory
adds one metadata field; existing fields and CLI arguments remain. GNU Screen
admission and its separate managed continuation contract are unchanged.

Install the verified release through the existing managed installer with its
expected-current check and retain the prior release. A running bot must load the
new code through its existing lifecycle; an installed package alone does not
prove that happened. No bot is enabled or restarted by this change. Rolling back
the package restores the earlier selection behavior and the original defect.
