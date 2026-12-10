# Bounded context binding

## Problem and scope

Installed files, selected profile hashes and an agent's acknowledgement describe
different facts. An installation receipt does not show the bytes available in a
particular turn. A profile entry containing a document path is not the document.
This change adds an explicit, bounded materialization step to the existing manual
integration. It is not a native hook, a sandbox, or proof of agent compliance.

## Contract

`agentos --home USER_HOME context build --request REQUEST.json` (or `-` for stdin)
reads only explicitly selected profile entries and indexed documents needed for
the declared purpose. The output contains their text and hashes, the original
goal, semantic acceptance, known answers and the session/turn binding. The caller
must consume that actual output in the current context before depending on it.
Goal fields are caller-supplied current task or handoff context; this command
preserves them verbatim but does not authenticate `source_ref` or prove that the
caller supplied the complete historical goal. Verify that provenance separately.
No recursive history scan, credentials, environment dump or automatic selection
is permitted. A reference path is resolved under the selected user home; each
index is pinned by its selected profile entry and each document by its index.

Request schema `agentos.context-request/v1`:

```json
{
  "schema": "agentos.context-request/v1",
  "session_id": "current-session",
  "turn_id": "current-turn",
  "purpose": "project-change",
  "profile_keys": ["owner.workflow"],
  "index_keys": [],
  "goal": {
    "original": "Preserve the agreed user outcome",
    "scope": "The existing approved local source scope",
    "acceptance": ["Verify the requested result against evidence"],
    "known_answers": {"comparison_unit": "the already agreed unit"},
    "authority_ref": "current owner instruction reference, not a new grant",
    "source_ref": "current task answers or accepted handoff reference",
    "development": {"level": 1, "scope": "project"}
  }
}
```

The caller chooses exact relevant profile keys. For an indexed rule, `index_keys`
contains the base profile key; `<key>_sha256` must also exist in the current
selection. The index uses `documents: [{path, sha256, required}]` and may constrain
`applies_to`. Document paths are relative to the index directory. Do not read a
rule whose scope is inapplicable. Missing, conflicting or changed dependencies
stop only the action that depends on them. Public defaults contain no private
presentation rules or personal identifiers.

Purposes are `project-change`, `continuation`, `project-report`,
`project-snapshot`, `question`, `search`, `audit` and `discovery`. The first two
require a goal. Reports may carry the current goal without opening an intake.
Ordinary reading with no requested profile dependency returns `FAST_PATH`
without touching a user home and needs no capsule command at all. Real changes
still follow PROCESS: documentation before product writes, target gates separate.

The optional `goal.development` has exactly `level` and `scope`: integer 1–5
(input alias `1D` normalizes to 1) and a nonempty scope string up to 200 characters.
Carry it with the current goal across sessions. For a registered task, bind its
saved choice instead of copying it from prose. Add this top-level request field:

```json
"development_source": {
  "root": "/absolute/current/project",
  "task_id": "current-task-id",
  "revision": 7
}
```

Use the exact current task ID and revision. For `project-change` or `continuation`,
the builder reads only that project's metadata and task, carries its saved
`answers.development` into the goal and guidance, pins the source, and rechecks it
before returning. An explicit `goal.development` must agree with the saved choice.
Persist an owner's changed project/stage/module choice through the existing task
answer mechanism first, then use the new revision. A stale revision, missing
saved choice, mismatched identity or concurrent source change is refused; no task
or chat binding is modified and no authority is granted.

A task's native `diagnostics` record also binds the current active run. The
builder derives its descriptor without copying the retained history. An explicit
`goal.diagnostic` must agree with that task or is refused; absence does not erase
an active run. The full task digest is pinned and read again, so start/finish or a
concurrent change invalidates an earlier capsule even when the main task revision
is unchanged. A validated diagnostic record captures an implicit default where
no earlier choice existed; legacy tasks without such a record still require a
saved choice for `development_source`.

For an unregistered or portable handoff, carry the current typed `goal.development`
directly. Scope names do not imply an automatically inferred hierarchy. A known
choice stored only in `known_answers.level` or `known_answers.development_level`
is not a typed selection: supply the saved-task source or the typed choice before
materializing engineering context. Legacy source-free goals with no such choice
use default level 1 with scope `task`. Invalid choices are never defaulted.

For a portable diagnostic continuation, keep `goal.development` as the current
saved 1–5 choice and carry this exact optional four-field descriptor:

```json
"diagnostic": {
  "id": "diagnosis-before-migration",
  "scope": "project interfaces and migration path",
  "reason": "The existing and proposed service contracts are not reconciled.",
  "captured_development": {"level": 1, "scope": "project"}
}
```

The descriptor is accepted for `project-change`, `continuation`, or an explicit
standalone `audit` goal. ID follows the existing identifier contract; scope is at
most 200 characters and reason at most 2,000. `captured_development` preserves
the previous selection; an owner's later explicit choice remains in
`goal.development`. A diagnostic descriptor without the current saved choice is
refused. The capsule reports `effective_level: 0`, includes this descriptor and
materializes **Solution integrity** plus **Project diagnostics**. It does not
write or activate anything; portable lifecycle/results remain with the existing
writer and journal. On completion/cancellation, retain that result and remove the
active descriptor from the next request while keeping the saved development.
A native checkpoint with an active diagnostic embeds both current goal fields
in `continuation` inside the verified `evidence:review` asset. Copy those fields
into the recipient's existing `goal` for portable continuation. This preserves an
implicitly captured default and any later explicit return choice. A checkpoint
without an active pass omits the field. Older packets may also omit it; if an
audit may still be active, resolve the original task or its existing journal.
An interrupted older checkpoint reuses its original candidate and operation
identity on retry. Its published bytes remain historical. A subsequent checkpoint
for changed work or a new pass carries the current diagnostic fields.
An ordinary audit without a descriptor still takes the existing read-only fast
path. No project intake or user-home/profile dependency is added to either path.

For `project-change` and `continuation`, the capsule also materializes
`foundation_guidance`: the actual bounded **Solution integrity** laws followed by
**Project development** from the selected `PROCESS.md`, their ordered section
identities and hashes, combined content hash, package version and effective
`development` selection. The capsule repeats that selection beside the goal;
its hash binds both selection and method content. This has no user-home dependency.
The sections remain the single normative source, not another method copy.
Normal engineering guidance also supplies the actual bounded Workspace hygiene
method once in `foundation_guidance.workspace_hygiene`, with source, UTF-8 byte
count and digest. Explicit `workflow guidance --method workspace-hygiene` keeps
that method in the ordinary `content`/`sections` fields without a second copy.

A `project-report` without an engineering investigation supplies only the same
`workspace_hygiene` carrier at the capsule top level. Consume
`workspace_hygiene.content`; no project intake, development choice or Microscope
binding is invented, and an absent goal stays null. The current-topic/raw-output
and close/error/handoff policy remains in [WORKSPACE_HYGIENE](WORKSPACE_HYGIENE.md).
Materialization checks the body again for drift and includes it in the existing
64 KiB capsule and receipt binding. Neither route performs or authorizes cleanup.
Ordinary questions, searches and unselected audits keep their existing fast path.
Retained Work/Codex packets forward their original method rather than reading a
new installation; a historical carrier without it retains that explicit gap.

Every engineering guidance result also contains `microscope`, the description
of the built-in `microscope` module and its native `status`, `validate`, `render`
and `extract` commands. It carries the same saved development selection and a
reference to the already read PROCESS document. `method.content_loaded` is true
only when the Crystal Microscope method itself was selected; otherwise its
content hash and byte count remain null and the explicit lookup is supplied.
The instrument descriptor does not require a separate skill installation, a
full audit, a newly created profile or a collector.

An engineering capsule's `microscope_binding` uses JSON pointers to its existing
question, scope, acceptance criteria, source reference and development selection.
An actual task source or active diagnostic is linked only when present in that
capsule. No task, source claim or journal is duplicated. The profile and execution
evidence are null with explicit reasons until separately supplied by authorized
project work. Loading the context neither scans source nor fetches evidence,
starts a process, collects measurements or changes the saved level.

The descriptor verifies only its own bounded packaged module identity and
required pins; it neither executes the engine nor checks unrelated module
inventories. Its engine hash and verified-pin result identify those inspected
bytes. An unavailable or changed unpinned module gives the controlled refusal
`engineering_microscope_unavailable` with the module's integrity reason.
The capsule hash covers the descriptor and its bindings. Repeated materialization
checks the current descriptor along with the method bytes, so a changed descriptor
or repinned engine invalidates an earlier capsule receipt. Package integrity is
distinct from structural profile validation and observed use; `collection_started`
and `claims_verified` remain false. Ordinary read-only fast paths do not load this
descriptor or check the module.

For a concrete malfunction, explicitly load `workflow guidance --method
causal-debugging` and restore its existing experiment journal. Ordinary feature
work requires no artificial failure. Standalone research/calculations may read
`workflow guidance --method solution-integrity` without creating a task or
requiring a project context. Direct read-only fast paths remain independent.
The complete capsule, including guidance, must fit the existing 64 KiB bound;
oversize output is refused, never silently truncated. A guidance change invalidates
an old capsule receipt. Delivery and byte binding still leave behavior unproven.

## Verification and continuation

`context verify --request REQUEST.json --receipt RECEIPT.json` re-materializes
the current dependencies and compares the capsule hash, session and turn with
a caller-supplied observed tool-result reference. Receipt fields are `session_id`,
`turn_id`, `capsule_sha256`, `event_kind: "tool_result"`, and `event_ref`.
An acknowledgement is insufficient. Success is named `CURRENT_BINDING_MATCH`:
it verifies the byte binding and the shape of the supplied reference, not the
authenticity of that event or whether the agent applied the rules. Collect the
actual provider event independently for live acceptance. A matching receipt has
`behavior_compliance: "NOT_PROVEN"` and grants no authority.

At a handoff, retain the original goal, scope, semantic criteria, known answers,
development choice, any active diagnostic descriptor, and source references.
Revalidate the current authority at the target; copying
`authority_ref` does not renew or widen it. Reconcile an old writer and enforce
the target lease under SESSION_LAUNCH before any target write. If an answer is
already known for unchanged scope, reuse it; ask only a material unresolved
question. A snapshot should name the verified result, the remainder and its next
owner using the existing coordination ledger, rather than close the parent goal
because a child stopped.

## Acceptance and limits

Targeted tests cover actual selected/index/document bytes, stale selection,
changed document/index, path escape/symlink, bounds, purpose mismatch, carried
goal/answers, cross-session receipt and ACK rejection, and independent fast reads.
The integration bootstrap routes through this command for dependent work.
Existing open chats require a fresh output read and observed behavior review.
No code here can prove a hidden prompt was loaded or that a human-readable
instruction was followed. No live installation or adoption is implied.


## Planning and per-question evidence depth

Every workflow route describes the required proportional plan. Direct reading keeps
the fast path without registration, a user home, or a separate command. If no
actual goal was supplied, `planning.status` is `REQUIRED`. With a typed goal and
criteria it is `ACTION_REQUIRED` until the caller supplies the optional nonempty
`goal.next_action`; a supplied outcome, action and check form a `PROPOSED`
step. Intake can use the existing outcome, operation and acceptance answers.
A registered Atlas project uses `agentos atlas plan PROJECT [--work WORK_ID]`
to inspect its existing tree, accepted inputs and available work; this syntax
never dispatches a worker. A proposed step grants no rights or semantic acceptance.

The normal project guidance includes the actual marked `project-planning` text
and hash in `planning`, separately from the selected development method. The
complete context capsule binds both and preserves the established byte limit.
`workflow guidance --method project-planning` selects the method explicitly.
For a new Codex assignment use the original goal, selected work and inputs,
expected artifact and acceptance, bounded implementation, consumer integration
check and a factual result with remaining work. A resumed run uses retained
instructions and source identity. Historical packets retain the fields they had.

`goal.microscope` optionally carries `question` and integer `depth` 1–5.
An explicit question defaults to depth 1. Registered task answers may carry
the same selection and retain it through same-scope continuation; a conflicting
explicit goal must be reconciled with the bound task. An explicit investigation
may select the instrument on an ordinary read without a project or collection.
When the question is answered, use `project enter --resume-task TASK --clear-microscope` with current authority and full answers or `--reuse-answers`. The next bound revision has no active question and retains its development choice. An explicit replacement question without a depth starts at 1.

Use `workflow guidance --method crystal-microscope --microscope-question QUESTION
--microscope-depth 5` to request evidence depth for one question. Depth changes
neither diagnostic 0 nor the saved development selection or available scales.
