# Portable ChatGPT orchestration binding

## Contents

- [Select Chat, Work or terminal Codex](#select-chat-work-or-terminal-codex)
- [Optional external journal for cross-host terminal Codex](#optional-external-journal-for-cross-host-terminal-codex)
- [Main-agent and leaf responsibilities](#main-agent-and-leaf-responsibilities)
- [Durable home](#durable-home)
- [Canonical journal survives temporary Linux](#canonical-journal-survives-temporary-linux)
- [Chief launch and adoption](#chief-launch-and-adoption)
- [Find who is working on a project](#find-who-is-working-on-a-project)
- [When the owner reassigns the Chief](#when-the-owner-reassigns-the-chief)
- [Keep managers active](#keep-managers-active)
- [Role questions and protective feedback](#role-questions-and-protective-feedback)
- [Read and decide on branch returns](#read-and-decide-on-branch-returns)
- [Process returns in the canonical run](#process-returns-in-the-canonical-run)
- [Entry and execution](#entry-and-execution)
- [Saving and returning](#saving-and-returning)

Read this for team launch, maximum parallel development, session rotation or
continuation. The public operator method and typed contracts are in the
installed AgentOS resources. Do not copy a private chat transcript into public
source. Use actual available controls rather than an undocumented endpoint.

## Select Chat, Work or terminal Codex

For eligible development inside the current main Chat/Pro session, use
[one Chat with native workers](single-chat-development.md). Preserve existing
multi-parent, terminal and CTQ assignments under their original owners.

«Сессия» and «сессия чат» select browser Chat. Select browser Work only for an
explicit Work/«Работа» request. «Сессия Codex» or «сессия кодекса» selects
terminal Codex on the device where the project lives and runs. Use the owner's
current choice or recover its saved host and project root. Resolve only hosts
and connections available to that owner. If the available evidence does
not identify one host, ask which machine holds the project and save the answer.
The binding survives a change of Chief. Keep a failed operation attached to
its original host and ID while checking its outcome.

Use the current authorized environment when it holds the project; otherwise
choose an existing authorized connection. Verify the device and project root.
Read the effective main host `AGENTS.override.md` when applicable, otherwise
`AGENTS.md`, and its knowledge route. A special launcher must be declared or
explicitly routed there; without an override ordinary Codex is valid.
Use the project's selected launcher
with its existing approved permissions; verify the saved binding as well as
the actual path and supported capabilities. Preserve
those settings on their owning host. Record each job, native thread or attempt
and verified result in the Chief's project journal. Use the requested terminal count, including 2, 3, 5 or 10. Resume the original terminal identity. For terminal
Codex use the newest Sol in the selected catalog and Standard speed. Scope a
Astra assignments to confirmed Chat/Pro native controls. Work also defaults to Standard.
Select Fast or Ultrafast only when the owner explicitly requests that speed for
the assignment. Check inherited settings on an existing surface before launch.
Record a scoped explicit acceleration once in `owner_instruction.speed` using
the matching speed. Keep model, effort, speed and the saved development level independent. A simple
terminal leaf can deliver its own result and evidence. A terminal manager
delegates independent work when useful.

On the bound project host, use `agentos sessions codex-start --root ROOT --run RUN --input FILE`
with one job per requested session. Use the current journal revision, approved
executor and authorized workspace. On rc2081, retain the project’s `execution_target`
with its host ID, absolute workspace, launcher and connected transport. A verified
hostname may identify a transport alias. Keep the original host operation and
thread linked to the Chief’s single journal. The example in installed `docs/SESSION_LAUNCH.md`
shows the full event envelope. For `codex-continue`, reuse the same job IDs and
workspace, supply the current revision and a new event ID, and read the original
thread/turn records in status and history. Reconcile an uncertain original
operation before retry. Read an older coordinator's help for its supported route.

## Optional external journal for cross-host terminal Codex

At the start of development, follow [external-journal.md](external-journal.md)
to record one scoped choice. Default to **NONE**: keep the existing records and
make no external-journal network request or create call. Select an external
journal only when terminal Codex runs on another host and the work needs that
shared state. Use the current owner's selected endpoint, credentials and host
launcher. Preserve the original journal ID and per-reader cursor on continuation.
Do not create one per command, chat or ordinary user request.

This is an optional transport and temporary shared record. Keep the canonical
run, task/attempt identities, durable intent, result and acceptance rules below.
Do not migrate earlier runs or rewrite their history into it. Read
`agentos journal --help` for the installed client; no deployed endpoint or
service permission is established by its presence.

## Main-agent and leaf responsibilities

In every Chat/Work session, including one outside a multi-parent run, keep its
Chief/main agent on planning, delegation, progress control, acceptance and
communication. Delegate substantive research, calculations, implementation,
document/artifact authoring, integration execution and checks to supported
subagents. Leaf executors and reviewers perform their assigned work without
a mandatory new layer. If native-child capability is unavailable, expose the
gap and assign a Codex executor on the bound project host when available. Chief and browser
parents plan, distribute and accept. Only the delegated native workers and
project-host CLI sessions develop the product. This changes no model, speed or rights.

Use quiet mode. Give one brief startup notice in the user's chat language:
«Тихий режим: работу выполняют субагенты; внутренние проверки — автоматически,
раз в 10 минут. Сообщу о завершении, существенном блокере или решении,
которое нужно от вас». Automatic internal checks are every 10 minutes by default
for every model and tier. An explicit owner interval takes priority, including
3 or 30 minutes; state its exact minutes and seconds instead of the automatic
rule. Acknowledge an owner policy change; automatic adaptation is silent.
Routine due checks produce no status chat. Report completion, material blockers
or an owner decision promptly while keeping worker returns and internal records.
Disclose real continuation/delivery limits. Generated text is not delivered
text; keep delivery UNKNOWN until observed and create no timer or scheduler.
Existing open sessions need observed pickup; an updated skill alone does not
establish adoption.

## Durable home

Resolve the current owner/project's declared coordinator and archive binding
through its selected local knowledge. Verify the available host connection,
Foundation installation, canonical run root, archive root and actual storage
identity before writes. Retain its configured retention/capacity policy and
current writer. The portable skill supplies no host, account, filesystem UUID,
mount path, archive budget or production endpoint. These bindings neither
select the optional external journal nor grant access to another owner's host.

Read the selected Foundation CLI's version and help. Use rc2074 or later for
`roadmap` and `next`. A new rc2076 run defaults to protocol 4. Read its
installed `docs/CHATGPT_CHIEF.md` and `sessions packet --help` for
`--kind chief-bootstrap` and `--generation`. Retained rc2075 protocol-3
runs use `--kind chief --chief ID` and their original events.

When the selected coordinator exposes quiet policy version 3, the existing
init, `parent` and `configure` inputs accept optional `supervision_policy`
with `version:3`, `mode:"quiet"` and optional `interval_seconds`.
Omit the interval for automatic selection; an explicit integer from 1 through
86400 seconds is a fixed owner choice that takes priority. Current ordinary
cycles use 600 seconds for every model, tier and worker state. Apply a changed
owner choice prospectively; keep historical events and inherited deadlines.
Absent parent policy inherits the run's fixed interval; an explicit parent
version-3 policy without an interval selects AUTO for that parent. Historical
version-1 inheritance remains unchanged.
A current-Chief `chief_observe`
(protocol 4) or `chief_capabilities` (protocol 3) can update that Chief's policy.
Use `supervision_set` in the same journal for a changed owner interval,
using the current owner's actual scoped value. Read the effective quiet policy from
`status`, `next` or a full `wait` response; intake/bootstrap packets retain their own frozen
initial policy and notice. Preserve earlier version-1 and version-2 policy and wait packet
bytes, explicit saved intervals, ACK/GO evidence and
actual notice history. A current instruction is not a retroactive startup notice.
An older CLI may lack these fields; use supported bounded waits and the current
source instruction without claiming unsupported commands or auto-upgrading it.

The old bare `agentos sessions` only lists Codex metadata.
Read version/help and existing run state before mutation. If the installed
version lacks this capability, preserve the task and use the verified release
installation route within current authorization; never claim the command ran.
An ordinary method lookup alone does not authorize an upgrade.

Keep unrelated application data, migration controllers, timers, quotas, fstab,
other archive folders and active project writers unchanged. Use only the
authorized coordination and archive scope. Check actual mount
identity, free bytes and current archive policy; never silently fall back to the
underlying system disk when the volume is unavailable.

## Canonical journal survives temporary Linux

Create and mutate the canonical run at the declared current owner's coordinator
root through its verified CLI. Local Linux copies are replicas, not the sole
record. Before Send or native mutation, require the durable host intent receipt
(or a verified independent durable mirror of that exact new intent). Local
fsync and a pre-launch archive cannot preserve later attempts after total scratch
loss. If the host is unavailable, hold that dependent new effect and continue
independent read-only preparation; reconcile the original ID when it returns.

## Chief launch and adoption

For protocol 4, include the full task and permitted inputs in
`chief_instructions` at init. Read `sessions packet --kind chief-bootstrap`.
Select an empty Chat/Pro composer, observe its model and zero user messages,
then commit one durable `chief_bootstrap_send` and deliver its exact returned
`message`. Read back the original attempt, permanent URL, first user turn at
index zero and a distinct subsequent assistant turn. Record
`chief_bootstrap_readback` and `chief_adopt` with the packet, profile and
source digests, actual source readback and observed native controls.

In that Chief's own conversation, inspect its roster. Use `chief_helper_intent`
to create or reuse exactly `roadmap_coord`, `contract_control` and
`evidence_acceptance`, each with `model=gpt-6.2-astra`,
`reasoning_effort=ultra` and `fork_turns=none`. Supply standalone bounded work
and permitted inputs to each. Bind its actual direct native handle, returned
controls and activity through `chief_helper_readback`. Keep unobserved
effective controls UNKNOWN. Record each actual episode result with
`chief_helper_result`. Use `chief_use` to bind it to a later material
decision or record a reasoned rejection or deferral with owner and next action.
Record a missing role or control with `chief_limit`. Continue admissible
independent work while its exact obligation stays open.

Each hired Chat or Work parent coordinates a scoped roadmap and controls its
own native workers. A hired Chat uses GPT-6.2 Astra workers with effort
selected for each task. A hired Work parent uses GPT-6.2 Sol workers, with
sufficient effort, Low for bounded work where supported, higher for justified risk. Delegate each substantive item
to its responsible native worker, record the bound `child_result`, artifact,
activity and release, then submit the **parent's** RESULT. The Chief's three
helpers monitor the hired parents and check their parent-level results. Return
questions about a native worker to its own parent. Supply that actual
`owner_id` for a `child_control` operation. The Chief controls its own three
helpers and issues new assignments to the hired parents.

At A's released RESULT, start disjoint prepared B through its own GO and
observe its first activity. In the same active loop, issue a
`chief_helper_intent` for the current `evidence_acceptance` helper with
`review_task=A`. Read back the actual work and direct evidence, then bind its
`chief_helper_result` to the current returned artifact through `chief_review`.
For an applied report, cite that review in `chief_use`. Record the Chief's
disposition. Preserve A's write scope and consumer dependencies during review.

On reopen, reuse existing same-generation handles and reconcile each UNKNOWN
operation under its original ID. At rotation, checkpoint work and preserve its
verified archive, open reports, hired work and outstanding effects. Render
`sessions packet --kind chief-bootstrap --generation N` for the offered
successor. A reference-aware coordinator can send a bounded first message
for an oversized successor with immutable journal/archive locators and
digests. Send the exact message returned by the original intent. The recipient
reads the full packet, checkpoint and actual receiver bytes. Keep the carrier
build separate from the historical source named in the packet. Confirm its
own source adoption before the handoff ACK, then establish and use the
successor's own three direct helpers.

For retained protocol 3, resume the published `chief_bootstrap`,
`chief_bootstrap_readback` and `chief_ack` route. The three duties are
`roadmap`, `contracts` and `acceptance`, bound by `chief_helper_plan` and
`child_readback`. Its acceptance follow-up uses `child_control` with the
current Chief as owner and the original `review_task`. Preserve existing
receipts and rotation identities. A quiescent v2 `upgrade` still selects v3.

## Find who is working on a project

Use the existing AgentOS project ID in `sessions project-work --root ROOT
--project PROJECT_ID [--scope TEXT]`. The project-wide view includes delegated
runs. Each retains its original identity and evidence. Narrow by scope when a
specific part is relevant, then read the named Chief, permanent URL, latest
action, time and source alongside the declared state. A missing recent update
calls for verification of that particular work. Record an optional scope and
supervising run with the project binding as the work is assigned.

## When the owner reassigns the Chief

When the owner works with the supervising Chief, the supervisor may name a
successor in the same run without the previous Chief's cooperation. Use
`sessions reassign-chief` with the owner's instruction, actual observation,
incumbent and successor identities and current journal revision. If the
incumbent is actually working, record the owner's specific disposition or
ask for it once. A journal writer change preserves prior actions, scopes,
clocks and unknown effects. Confirm successor source adoption and real
activity separately.

## Keep managers active

The outer coordinator and every supervisor of lower sessions or native
workers keep ordinary waits inside their current response. Check the original
owner's progress, correctness and next permitted action. Set an absolute
UTC check from quiet mode: 600 seconds by default, or
the owner's explicit fixed interval. Model and tier do not select it.
Act on earlier signals, results and hard
deadlines. Continue eligible coordination meanwhile. Read the clock immediately before
waiting. If already due, read the inbox/status now. With a suitable installed
CLI use `sessions wait --root ROOT --run RUN --until TIME --after-revision N`,
adding `--parent P` for a parent. Where supported, `--interval-seconds 1800`
selects a fixed 30-minute invocation override; an explicit 180-second choice
is also valid. Saved owner policy has the same 1–86400-second bounds. The retained
`--ultrafast` option is compatibility metadata with no current cadence effect;
no flag changes a provider setting.
With no `--until` on the first read, use the returned
`wait.next_check_at` on subsequent calls. A slice lasts at most 45 seconds.
With an inherited `--until`, the original cycle interval may be UNKNOWN and a
new notice absent. Preserve that deadline; the configured next-cycle interval
does not replace or cap it. Read `wait.cycle_interval_seconds` (possibly null)
separately from `wait.configured_next_cycle_interval_seconds`. Do not derive
a cadence from the remaining time; real earlier boundaries can still wake it.
Inspect actual browser, host or native-worker receipts at the scheduled check
or when a fresh signal calls for it. Prefer supported passive native wait or
push delivery. An unchanged `slice_elapsed` returns compact continuation data
without full state, policy or startup-notice prose. `actions:[]` with
`actions_omitted:true`, `terminal:false` and `continuation_required:true` means
continue, not completion or an empty queue. A due check or real event returns
the full view. Resume the exact same target
without new provider snapshots, chat prose or a deadline reset. Local file
checks within one CLI call do not constitute main-chat polling. Increasing the
interval alone does not prove fewer model resumptions or provider idle behavior.
Keep the original target through successive slices. Due internal checks and
automatic adaptations stay silent; a journal check is not message delivery.
An explicit recovery checkpoint
and its agreed resume are a separate operation.

## Role questions and protective feedback

With the current rc2077 coordinator, `sessions faq --role chief|helper|parent|native`
loads the common answers and the selected role. A native worker gives evidence
to its own manager. A manager or authorized Chief helper submits genuine
protective feedback with `sessions submit-feedback`. Record the situation,
reason, protected scope, continuing work, evidence, owner, reopening condition,
next action and attempted/required engineering levels. The Chief records its
decision through the existing inbox. After the main work, investigate each
retained case at the recorded level and record its actual disposition. Keep
ordinary progress in the existing work log.

## Read and decide on branch returns

For every outstanding branch, name the person or role who will read its return and the person or role who can decide it. The parent Chief owns follow-up by default. Put the expected result, next action and agreed deadline or next check in the current roadmap or task. Keep that duty when switching to another line of work. Use the original native handle for a native worker, or the bound exchange or available transport for a separate Chief. Each stream keeps its existing record and writers.

1. **Read at work boundaries.** Before choosing the next assignment, after a material result and before finishing the active turn, check outstanding branches for new returns. If the expected result arrives or a retained check becomes due during other work, check at the next safe boundary. A pending tool call may have to finish first. Use the existing bounded wait when there is no eligible work. Resume the check on an arrival or when it becomes due. An unchanged input retains its current decision and next check.
2. **Record what was read.** Read the actual item on its bound channel. In the existing record capture the observed read time, source event or message ID and the exact revision, artifact locator or digest. Advance the last-read cursor only through items actually read, keeping gaps open. A scheduled check, a sent message and a transport receipt each establish a different fact. Reconcile the original attempt and its effects after an uncertain outcome.
3. **Return a decision.** Link the reply to the exact input and last-read ID. Record what is accepted, needs repair, or awaits a named check. Give the next action, its owner and the condition for pickup. A read can be acknowledged while acceptance is pending. The producer reads the decision from its own bound channel and takes the permitted next step; retain evidence of the first actual effect. Reuse a recorded decision for the same return and revision. Handle a later revision separately.
4. **Leave a usable handoff.** Perform ready checks or deliveries before finishing. If one is blocked, preserve the latest observed cursor, the blocker, responsible owner, next action and resumption condition. Continue independent work within scope. A future check is a plan. Waking a closed chat requires an available transport demonstrated for that target.

## Process returns in the canonical run

For rc2077, read `sessions inbox --root ROOT --run RUN` at entry, after
material work, before the next assignment and while waiting. A notification
can prompt an earlier read. Let the hired manager record a single consolidated
RESULT through `sessions submit-result` after checking its own workers.
Verify the permanent parent URL, task, episode, source and result versions,
evidence, criteria, writer release and original outstanding operations. Use
`result_handled` to save the return's disposition, reviewer, next owner and
action. Retain the decision and independently visible open delivery, review,
blocker and original operation IDs on reopen. Handle arrivals from the next
read before choosing roadmap work they could change.

Distribute independent actions to available direct helpers. The acceptance
helper checks the exact returned artifact. The roadmap helper can prepare or
deliver the disjoint next task to the same released parent. The contracts helper
can investigate a second branch's missing input and record its owner and release
condition. A helper with confirmed access may deliver an authorized packet to
specified parent chats through their original intents. Partition recipient
ownership and read actual receipt, source ACK, GO and first observed action.
When a helper lacks a send control, it returns the exact prepared packet for
the Chief. Keep technical authors independent of acceptance for their work.

An observing Codex session, Chief or helper follows the installed
`BROWSER_SURFACES.md` recovery procedure and its general
`CHATGPT_SESSIONS_CONTRACT.md` events. Never reload a working Chat/Work page. A UI limit leaves backend work unknown.
Compare the same response, visible reasoning, tool activity and assigned
files twice more than five minutes apart. If none has progressed and recovery
is authorized, issue Stop on the original response, wait about 60 seconds,
and inspect its outcome. If still generating, Stop again and wait about
60 seconds. If the result remains absent, start a new browser Chat from the
verified checkpoint in the same project and journal. Retain the old children
and original operations; protect their conflicting writes and continue
disjoint assignments. An action-specific approval, human gate
or unknown effect needing a decision holds only its affected step. An
already-running child or external operation keeps its own lifecycle. An explicit, scoped instruction from the Chief or its authorized helper can stop, checkpoint or restart subordinate work. Record the management readback in about three minutes, protect uncertain original writes and continue independent tasks; quiet mode still governs owner-chat messages. When the installed coordinator supports it, a directly observed streaming ChatGPT content-unit key can identify the original assistant on an assignment or GO.

## Entry and execution

1. Restore the project goal, existing Atlas/task writer, exact source, current
   run and accepted work. Prefer a surviving canonical journal. If it is absent,
   search the relevant project archive and restore its latest verified checkpoint
   into a separate empty receiver. Reconcile newer live evidence before writes.
   If continuing, keep the original run, attempt IDs, nonces and clocks.
2. Read installed `CHATGPT_ORCHESTRATION.md`, `CHATGPT_SESSIONS_CONTRACT.md` and
   `SESSION_ARCHIVES.md` selectively. Use `sessions init` for a genuinely new
   run, `sessions plan` for the desired composition, `sessions roadmap` for the
   finite steps from the existing project plan, then `status`/`next`.
   Each step needs an observable result/criterion, real dependencies, allowed
   writes and required capabilities/source. Keep at least one concrete successor
   prepared per busy lane where useful work exists; missing source inputs for
   later work can be resolved while its predecessor runs.
   Put typed JSON in a private file or stdin; preserve literal newlines and use
   validated command arrays. Give each new host effect a unique operation ID;
   after uncertainty read its original operation receipt instead of rerunning it.
3. Allocate independent scopes and a read-only level-5 supervisor inside the
   requested counts. The project plan remains authoritative; this ledger tracks
   executor assignment and delivery. Material unknowns get a temporary 0 pass
   and Microscope, followed by the saved level or 1.
4. For each `poll` action, read the actual supported controls. Immediately before
   Send recheck the tab mode, model, effort, speed and task capabilities: new tabs
   can inherit another tab's preferences. Commit `dispatch`, `go`, `child_plan`
   or `child_control` intent
   through `sessions apply` BEFORE its external effect. Only a newly committed
   `external_attempt_once:true` authorizes that one attempt. Then perform it,
   read the postcondition and commit the observation. A replay or uncertain
   intent means reconcile the original operation on the same surface, not send
   again. Bind the permanent conversation URL and distinct observed user/assistant
   turns; temporary local URLs do not establish the permanent binding. Planned
   actions never count as launched sessions.
5. Require the parent's ACK to match the task identity and actual source/input
   bytes in its environment. The Linux paths of two chats may differ. Use a
   pinned Git or selected archive transfer when bytes are not shared.
   ACK does not mean running. Persist the separate bound GO intent, send that
   exact packet, read its distinct user/assistant turns on the bound conversation
   and record `go_readback`, then `started` with the first observed action.
6. Keep child identities within the parent conversation and episode. Ask the
   parent to inspect native children; a chief cannot infer their live count from
   stored ACKs. Preserve requested versus observed settings, especially speed.
7. On RESULT read its `continuation.actions` and act in the same control loop.
   After all writers/children release, the executor can take its prepared
   independent successor before review of the previous result finishes. Keep
   that result's write scope reserved and its consumers gated on acceptance.
   Reuse the bound conversation for a new task episode when context is suitable;
   a fresh tab is for a new context/generation, not every ordinary assignment.
   Continue another eligible lane when one is blocked; avoid global stop.
8. Inspect returned results and connect accepted changes to the common stand.
   If review requires edits, qualify `return` with its reason and release,
   preserve the old result/findings, and assign a new repair episode on the
   same roadmap item. Recheck its criterion before acceptance. Do not leave a
   rejected result holding its scope while waiting for an impossible correction.
   Refill the next planning slot while execution/review continue. Record the
   report, observed next start, remaining criterion and next owner. No extra
   confirmation is needed for already authorized development and review.
   Repeated failure of the same criterion requires a different mechanism,
   discriminating probe and exit condition, without bypassing real protected
   effects or replaying unknown operations.

The CLI is a durable decision engine; the active chief drives supported browser
and native tools. The ordinary active supervision cadence does not start a
background schedule. For a separate explicit request for future scheduled
checks, create a supported automation and retain its identifier and enabled
readback. Prove its first
execution separately. If scheduling is unavailable, state that limitation and
continue active work; short waits are not a created background schedule.

## Saving and returning

Archive unique current source deltas, selected evidence, task journal and a
concrete next action at substantive milestones and before rotation or releasing
scratch. Use `sessions archive pack`, then `ingest` on the durable root and read
its receipt. Store the exact digest and reference in the run. Check actual
restore into a new empty directory for a new transfer route. Published source
stays in Git; do not duplicate caches, credentials or entire Git histories.

Each ZIP has `INTRODUCTION.md` and a manifest; the store has `INDEX.md` and
project/run indexes. If the store refuses capacity or mount identity, retain the
previous checkpoint and the new prepared artifact, report the exact dependent
gap, and continue independent safe work. Never delete prior archives by age.
The owner can also receive a verified downloadable archive in this chat; a
scratch link by itself is not durable saving. Use the destination's supported
storage workflow or the owner's explicitly selected authorized backup route.

Around minute 100 checkpoint, by 120 stop new long effects and drain writers.
New messages and reconnects do not reset a running generation. Preserve all
uncertain operations and their original IDs. A successor reads the verified
archive and live ownership before taking writes; old parent/child completion
must be observed separately. If the chief turn ends, the next chief resumes
from this record; no autonomous background browser daemon is implied.

For a finite completed objective, accept its results, reconcile every native
operation, publish a current final checkpoint archive, then use `finish` and
preserve its terminal journal/receipt durably. A pre-finish ZIP cannot attest a
later finish event by itself. A completed run has no next assignment; create a
new run for a new objective. Closing a finite execution window before goal
acceptance must retain the remaining work and exact next action; completion of
all currently launched sessions is not completion of the owner's project.
A native canonical task path returned by the tool
can be its control handle, always scoped to the actual parent conversation.
Do not substitute the literal UNKNOWN for a confirmed handle or invent a UUID.
