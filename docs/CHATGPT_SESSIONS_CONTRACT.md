# Local ChatGPT session coordination contract

For new effects from 0.8.0rc2084, native Astra requires the observed Chat/Pro
surface. Ordinary Chat executes its own work on the assigned effort and the
penultimate visible model. Terminal launch, resume, recovery and Work cannot
select Astra. Earlier release-specific policies below describe their original
journals. See [CTQ courier](CTQ_COURIER.md) for current delivery evidence.

`agentos sessions` retains local Codex discovery. Its subcommands coordinate one expressly selected project run from a private POSIX directory. The chief translates the owner's ordinary-language objective into scoped assignments, uses supported browser and native controls, and records their readbacks. The directory contains private task nonces, return addresses and evidence references. Keep it outside public source and product output. The browser operating procedure is in [CHATGPT_ORCHESTRATION.md](CHATGPT_ORCHESTRATION.md).

For new assignments, route «сессия» and «сессия чат» to browser Chat. Browser
Work («Работа») needs an express Work request. «Сессия Codex» and «сессия
кодекса» use the terminal Codex CLI [launch and continuation route](SESSION_LAUNCH.md).
The terminal count is independent of the browser plan's three Chat and six
Work parent limits. Use Standard speed for new Work and Codex assignments.
Use `sessions resolve-surface LABEL` for a normalized session label. On browser
plan/parent input, record the owner's explicit Work request as
`owner_instruction: {"work": true}`. Add `"speed": "fast"` or `"ultrafast"`
in that object only for an existing explicit owner selection of that speed.
A new child needs an instruction covering its own scope.

### Terminal Codex task and return

For a new `sessions codex-start` or `codex-continue` job, supply the scoped
prompt, exact write paths and observable acceptance criteria. Writing requires
an explicit criterion or a retained criterion for the same work and basis. A
read-only question can use its objective as a proposed check; the carrier
labels this fallback. When assigning existing Atlas work, project the selected
row into the optional job field `plan_node`. Use its `work_id`, `basis_sha256`,
`inputs` (relevant input references), `outcome` (the expected output) and
`receiver`. The caller supplies these values from the owning matrix. Passing
the references confers no access and performs no evidence verification.

The work turn carries the run objective, job, attempt, scope, criteria, the
selected node when supplied, and the run's frozen planning method where
available. Return the resulting artifact or observation, the check at its
consumer, its outcome and the remaining work with its next action. Result
receipt and semantic acceptance are recorded separately. On continuation the
same work retains its development level unless explicitly changed. A changed
basis requires fresh criteria for a writing job. A different work ID defaults
to the run level. Explicit write scopes and permissions remain per assignment.

Fresh standalone and managed Screen Codex sessions receive the planning method
with their initial work turn. The launch receipt records the outbound envelope
digest separately from the authorization request digest. Existing transfers and
retained sources keep their original method. Historical Codex orchestration
events keep their original interpretation on replay. Read the actual provider
thread/turn and its results before claiming delivery or useful work. This
contract changes no model, effort, speed, sandbox or approval setting.

## Chief activation

New source delivery carries `chief_source.work.identity` (shipped Work version,
build identity and content digest) and `chief_source.work.external_journal`
(the actual bounded PROCESS method body and hash). Read that body, not only its
identity. [EXTERNAL_JOURNAL](EXTERNAL_JOURNAL.md) defines NONE by default and the
optional cross-host terminal-Codex branch; it leaves this canonical run intact.
The original source snapshot remains frozen for retained runs.

For an actually read new source, `chief_adopt.source_readback` may include the
matching `external_journal_sha256` and `work_content_digest` together. A mismatch
is refused; absent evidence remains `NOT_RECORDED`. An accepted report marks
`chief_adoption.work_method` as `REPORTED`, not behaviorally proven. Materialized
source begins with `work.agent_read_observed=false`; neither packet construction
nor publication reads it on the recipient's behalf. Old sources without Work
metadata keep their original interpretation and packet bytes.

Runs carrying `chief_source.work` require AgentOS 0.8.0rc2082 or a later compatible
reader. The strict source validator in rc2081 rejects the new field. Before a
core rollback, retain a compatible reader and continuation route for these runs;
do not strip Work metadata, rewrite a frozen snapshot or discard history to make
an older reader accept it. This requirement does not migrate older run snapshots.

Delivery follows the same frozen source: hired-parent packets carry
`assignment.work`, terminal Codex requests carry `request.context.work` into
their prompt, and direct Chief-helper spawn/followup JSON carries `work`.
Each manager passes that applicable policy body and identity to its children;
do not substitute a current reread during continuation or a hash without text.
A worker receives no creator/Chief credential merely through source delivery.

New runs default to protocol 4. It freezes the strict owner profile, actual
loaded implementation/policy and full `chief_instructions` at init. Read
`packet --kind chief-bootstrap [--generation N]` before delivery, and follow
[the exact first-message and own-helper protocol](CHATGPT_CHIEF.md).
The Starter records first-message delivery. On a new successor send with a
full rendering larger than 16,384 UTF-8 bytes, provide the authorized
`handoff_locator`. The receipt supplies a bounded first message and
binds it to the full historical packet by digest. The original packet remains
readable via `sessions packet --kind chief-bootstrap --generation N`.
The successor resolves and verifies the packet,
checkpoint and archive in its own `handoff_readback`, then records adoption of
the pinned source. The run tracks its three direct handles, each returned
report and concrete use.
The Chief and every Chat/Work main agent delegate substantive work and retain
planning, orchestration, acceptance and communication. Native leaf workers do
their assigned work without compulsory recursive delegation. Missing native
capability remains explicit. Assign development to a native worker or terminal
Codex CLI on the host where the project lives and runs. Neither Chief nor a browser
parent takes over implementation on delivery failure. The policy
is an operating instruction, not provider enforcement.

An optional `supervision_policy` in the existing init, `parent` or `configure`
input for new policy has `version:3`, `mode:"quiet"` and optional `interval_seconds`.
Omitting the interval selects automatic internal checks; an explicit integer
from 1 through 86400 seconds selects a fixed owner interval and takes priority.
Thus 180 and 1800 seconds are valid explicit choices. Current-Chief `chief_observe` (protocol 4) or
`chief_capabilities` (protocol 3) can update that Chief's policy through their
existing bound event. Apply a changed owner interval in the same journal
with `supervision_set`, using `policy: {"version":3,"mode":"quiet","interval_seconds":600}`
for ten minutes and an optional `parent_id` to scope the change to one parent.
Record the actual new decision once. Preserve the original wait deadline.

The ordinary interval is 600 seconds for all models, service tiers and
worker states. The new 10-minute instruction supersedes the earlier 30-minute
order for subsequent cycles in the scoped work. Retain prior deadlines,
timestamps and observed work. A later explicit scoped instruction takes
priority. Earlier quiet-policy versions retain their own historical timings.
Earlier real events and hard deadlines still wake the supervisor. A saved explicit interval remains effective until superseded by a later
applicable owner choice.
With no parent policy, the parent inherits the run's fixed interval. An explicit
parent version-3 policy without `interval_seconds` instead selects AUTO for that
scope. Retained versions 1 and 2 keep their own policy semantics. Service-tier metadata
and the retained `--ultrafast` option change neither cadence nor provider settings.

New intakes default to policy version 3 and quiet mode; new tasks use
`active_wait_version:3`. Intake and Chief bootstrap packets freeze their policy
and initial notice. Historical policy-version-1 and version-2 packets retain
their exact bytes; live `status`, `next` and `wait` expose the current quiet
policy separately. A retained
`--until` preserves its existing cycle; when that cycle's interval was not
supplied, it may remain UNKNOWN with no new startup notice. Do not substitute
the configured next-cycle interval or infer an interval from remaining time.

Compatibility preserves historical journals and packets when read by the new
runtime. It is not bidirectional: earlier strict reducers reject new
`supervision_policy` fields and the new task policy marker. Keep an earlier
reader bound to its unchanged historical journal; a journal that contains the
new policy needs a capable reader for continuation. Switching an installed
binary back does not migrate that journal, and the managed installer does not
validate this separate session store. Preserve the original records and
runtime paths rather than removing policy fields or replaying effects.

At session start the Chief/main agent gives one brief quiet-mode notice in the
user's chat language: subagents do the work, internal checks are automatic every
10 minutes by default or use the owner's exact fixed interval, and chat is for
completion, material blockers or an owner decision. Acknowledge an owner policy
change once. A due internal check does not
require routine chat prose (`current_chat_update_required:false`). The notice
is required behavior, not an admission gate or proof of delivery. Delivery
remains UNKNOWN until observed through the actual chat surface. Disclose real
continuation/delivery limits; no scheduler is started. See
[the coordination contract](WORK_COORDINATION.md#quiet-mode-and-internal-supervision).

`sessions wait --root ROOT --run RUN --after-revision N [--until UTC_TIME] [--interval-seconds N]`
is a read-only way for an active coordinator to await the next check. Scope a
parent check with `--parent P`. Its `parent_blockers` map identifies the actionable roadmap items owned by that parent and preserves each reason and next action. Read those alongside the ongoing assignment. The first call without `--until` sets the
absolute UTC target to the current clock plus the effective interval.
`--interval-seconds` supplies a fixed invocation override within the same
1–86400-second bounds, including a value below the ordinary 600-second interval.
It represents an explicit owner choice, not an automatic optimization.
The flag changes no model or provider speed. Read `wait.next_check_at` and
`wait.cycle_interval_seconds` for the current cycle. With only an inherited
deadline, that cycle interval is `null`/unknown; `wait.interval_seconds` and
`wait.configured_next_cycle_interval_seconds` describe the configured next new
cycle, not the interval previously announced for the retained deadline.
Pass the original target in `--until` on subsequent slices. An earlier
requested boundary is honored; an explicit `--until` remains the exact retained
UTC deadline and is not capped to the next-cycle policy horizon. Actual earlier
boundaries and fresh events still wake the supervisor. A supervisor already waiting on an external
action can repeat `--awaiting ACTION:ID` for its actual outstanding requests,
for example `--awaiting send_chief_first_message:cursor-chief-g2`. Check
`wait.ready_actions` for scoped action keys. Other eligible work still wakes
the supervisor. A full response contains the current next actions
and `wait.outcome`, `wait.next_check_at`, `wait.checked_at`. Outcomes include
`completed`, `unread_results`, `journal_changed`, `due`, `ready_work`,
`time_boundary` and `slice_elapsed`. One wait slice is at most 45 seconds inside the 60-second outer bound.
An unchanged `slice_elapsed` returns only compact continuation data; full state,
policy and startup-notice prose are omitted. Its `terminal:false`,
`continuation_required:true` and `actions_omitted:true` distinguish `actions:[]`
from completion or an empty work queue; the original deadline remains in `wait`.
Real events, due checks and ready work return the full view. Use `status`, `next` or a full wait
response when that information is actually needed. Prefer supported passive
native wait or push delivery. Continue an unchanged slice with the original UTC
target without new provider snapshots, progress prose or a deadline reset. The short transport
slice is separate from the supervision cadence; local polling within one CLI
call does not establish main-model wake frequency. Longer intervals alone do
not prove fewer resumptions or provider idle behavior.
Continue eligible coordination or wait again in the current response. Read the
clock again before waiting. If already due, read the
journal immediately. The wait reads the run journal. For an expected browser ACK,
host receipt or native completion outside that journal, inspect its original
surface at the scheduled check or on a fresh relevant signal. Record the actual
observation before treating it as progress. A planned same-Chief restore uses
its own checkpoint.

The named legacy `packet --kind chief --chief ID` remains readable for its
recorded generation. Packet reads perform no external action.

Hired parent delegation, parent-owned native worker results and digest-bound
Chief acceptance remain required in protocol 4. Use `chief_helper_intent` with
`role:evidence_acceptance` and `review_task` for the exact returned hired task,
then record the actual episode result and `chief_review` using `generation`,
`episode`, `result_id`, `task_id`, `verdict`, `verification`, `evidence` and
optional `resolves`. Apply that report through `chief_use` naming this review
event. An unrelated report or a stale RESULT digest cannot accept the task.

## Find work under a project

`sessions project-work --root ROOT --project PROJECT_ID [--scope TEXT]`
lists work for the existing AgentOS project. With no scope filter, it includes
work delegated to other Chiefs or sessions. A development retains its original
run ID and objective. Optional `scope` describes which part of the project is
being handled and `supervising_run` identifies the delegating run. In a new
run supply `project_id`, and these optional fields as needed. A current writer
can add `project_bind` with that information to an older run. Keep earlier run
IDs, event history and archives. The view distinguishes recorded bindings from
archival evidence and unbound work. Inspect the actual Chief URL and latest
evidenced activity and UTC time alongside the declared phase.

## Owner-directed Chief reassignment

`sessions reassign-chief --root ROOT --run RUN --input FILE|-` appends one
`owner_reassign` event with an original event ID and current expected revision.
The owner working with the supervising Chief may authorize this reassignment
directly. Name `incumbent_id`, `successor_id`, the actual `supervising_chief`,
`owner_instruction_ref`, observed `incumbent_activity` (active, inactive or
unknown) and `observation`. If the incumbent is active, record
`owner_disposition` specifying what to do with it. An existing specific
owner decision suffices; ask only if that decision is missing. The former Chief need not
perform the transfer. The journal changes its authorized writer while retaining
the cursor, original actors, history, clocks, scopes and unresolved attempts.
An expired clock or an unavailable page does not establish that external
work has stopped. The successor confirms its own source and capabilities.

## Publish a parent return and advance the cursor

Use the existing canonical run. Provide its hired manager with the authorized
return route and its assigned task identity. The manager collects its own
native results, checks its assignment and releases its writers. It then calls
`agentos sessions submit-result --root ROOT --run RUN --input FILE` using
an object with the original `event_id`, `data` and optional `expected_revision`.
The append commits RESULT to the same journal used by the Chief. Read the
original event or receipt on a lost reply. Keep the private return address,
task nonce, artifacts and conversation evidence outside public source.

| Field in `data` | Meaning |
| --- | --- |
| `identity`, `evidence`, `summary`, `writers_released` | Bind the original parent task and episode, checkable evidence, outcome and observed writer release. |
| `report.parent_url`, `source_version`, `result_version` | Under `report`, identify the permanent parent chat, its pinned source and the exact returned version. Match the assigned source pin. |
| `report.artifacts` | Give each artifact's reference and SHA-256 as `{ref, sha256}`. |
| `report.criteria_done`, `report.criteria_open` | Account for every assigned criterion by its exact text and assign it to one list. |
| `report.next_eligible`, `report.operations` | Record whether the released parent can take new work. Identify running or uncertain operations with `operation_id`, `status`, `owner` and the original `url`. |

Read `agentos sessions inbox --root ROOT --run RUN`. The response gives the
journal revision, the saved `cursor`, `unread` returns, prior `handled`
decisions and `open_actions`. An unread row identifies its original event
and revision, exact result digest and parent report. Reading has no effect.
For the first unread row, record `result_handled` through `sessions apply` with
the usual Chief identity and revision guard. Bind `task_id`, `result_sha256`,
substantive `checks`, `reviewer`, `next_owner`, `next_action`, optional
`next_task` and `blocked_items`. Use the designated independent acceptance
role on a strict Chief run. Reference actual blocked or dependent items and
recheck current ownership and write scopes before dispatch.

The durable decision advances the processing boundary. Review, acceptance,
assignment, source ACK, GO, observed start, and unresolved deliveries retain
their own events. Read again if another append races the decision, or a return
arrives while the current batch is being handled. Keep original operation and
event IDs when reconciling an uncertain effect. Previously accepted or returned
legacy work stays attributable to its original disposition. Earlier unresolved
RESULTs remain visible on reopen. Continue retained runs on their recorded
protocol and bindings.

If `next_eligible` is false the parent's slot stays reserved. `parent_ready`
binds `task_id`, `result_sha256` and explicit release evidence. Reconcile each
external operation with `result_operation_readback` on its original
`task_id`, `operation_id` and `url` with `status` and `evidence`. Running and
unknown operations stay visible until their own terminal readback.

## Observer recovery events

An observing Codex session, Chief or helper uses the same journal through
`sessions apply`. `sessions next` exposes each decision and original attempt.
The [operator procedure](BROWSER_SURFACES.md#recover-a-stalled-chatgpt-response)
describes what the observer must actually inspect. Only a new intent receipt
with `external_attempt_once:true` can drive its one supported browser action.

Every event names `recovery_id`, `url`, `surface_ref`, `document_ref` and
the original `turn_ref`. Keep their values across reopen. `response_watch`
also takes `observer`, `checkpoint`, `checkpoint_sha256`, exact `continuation`
text, original `operations` IDs and `policy`. Subsequent events put their
additional fields in `details`. Record separate `stop` and `continuation`
authority, its `evidence`, and a `notification` choice of `report_deviations`
or `routine`. Authority for each action is one of `authorized`,
`approval_required`, `revoked`, `uncovered`, `human_required`,
`authority_change` or `unknown_effect`. `response_policy` records a changed
instruction or actual platform requirement.

| Event | Operator evidence or effect |
| --- | --- |
| `response_observe` | Observe `visible_turn_ref`, `observed_at`, `answer_sha256`, `tools_sha256`, `stop_available`, `generation`, `work_cue` and distinct `evidence`. Generation is `generating`, `waiting_user`, `completed`, `stopped` or `unknown`. The work cue is `active`, `idle` or `unknown`. |
| `response_notified` | Record `evidence` that the owner was notified. The configured approval policy remains in force. |
| `response_stop` | Empty details. A newly authorized effect permits one click on the exact bound control. |
| `response_stop_readback` | Give the original `attempt_id`, a fresh `observation` with the same fields as above, and `outcome` of `unknown`, `still_generating`, `stopped`, `completed`, `waiting_user` or `replaced`. Reconcile an unresolved click on its own attempt. |
| `response_reconciled` | Give `evidence` and the `operations` checked. Each has the original `operation_id`, `status` of `running`, `unknown`, `absent` or `completed`, `needs_decision` for this continuation, and direct `evidence`. Continue reconciling outstanding operations even after the UI resumes. |
| `response_continue` | Supply matching `checkpoint_sha256` and `message_sha256`. A newly committed event authorizes one checkpoint message on the original tab after a confirmed Stop, or, after the qualified second Stop and wait, in a new browser Chat using `new_chat: {"mode":"chat_pro","surface_ref":"NEW_TAB_REF"}`. Verify the new conversation URL in its readback. |
| `response_continue_readback` | Bind `attempt_id`, `outcome` and `evidence`. For `delivered` or `started`, verify the exact `message_sha256` and distinct observed `user_ref`. For `started`, identify a distinct new `activity_ref`. Reconcile `unknown` on its original attempt. |

A new response watch retains its timing policy in its journal event. For new watches the store stamps `stall_policy_version:3`. Observations
include the observed reasoning and work-file digests (`reasoning_sha256`
and `files_sha256`). Record `ui_limit` as `429` or `limit` when observed.
For a new watch, compare two inspections of the same response more than
five minutes apart. Compare visible answer/reasoning activity, tools and the
actual state of the assigned work files with the initial inspection. Unreadable
files or a UI rate limit leave work unknown. Never reload a working page.
After an authorized Stop, wait about 60 seconds on the same document before
checking. If it is still generating and Stop is available, issue the second
Stop. Wait about 60 more seconds. If no result arrives, start a new browser
Chat on the same project and journal from the verified checkpoint. Preserve
old children, original operation IDs, uncertain effects and conflicting writers.
Continue disjoint work. The new Chat follows actual service availability and
permissions. Retained historical watches replay their own policy.

### Requested supervisor controls

For a real directed stop, checkpoint or restart, the Chief, its authorized direct helper or a manager controlling its own native child may issue `supervisor_order`. Supply the existing task `identity`, `issuer`, `action`, original `operations` and `evidence`. A helper also supplies its `helper_role` and `delegation_evidence`. A manager names its existing `child_id`. The order ID is the journal event ID. The normal assignment and result workflow continues independently.

Aim to quiesce and document the affected work in about two minutes and report its observed state in about three minutes. This is the operation's management readback; quiet mode separately governs owner-chat messages. A status report can say pending or unknown while an asynchronous browser operation settles. `supervisor_order_effect` binds a specific action to that original task and target. Each physical Stop uses the original response. A repeat binds the actual first attempt, its observed execution time, ongoing generation and available control. A native target uses its recorded child ID, provider ID, session ID and native path. `supervisor_order_readback` retains original operation IDs, writer state, evidence, actual checkpoint or restarted activity. A saved checkpoint and released writers are required for a replacement. Keep the affected scope protected through uncertain outcomes and continue separate work.

### Actionable feedback

A real protective fallback that leaves a problem for someone else can use `sessions submit-feedback` in the existing run. It records the original reporter, situation, reason, protected scope, work that can continue, evidence references, owner, reopening condition, next action, attempted level and required level. A retry identifies the same original event. The Chief reads the arrival using `sessions inbox`, then records `feedback_update` against that feedback ID. The original observation remains immutable. A first durable disposition advances the shared cursor; unresolved feedback remains visible with its current owner, status and next action. States are `open`, `deferred`, `critical` and `resolved`. Supply new evidence for resolution. An unresolved critical issue at level 5 remains critical. Deliver independent accepted results and revisit open issues at their recorded levels after the main work. [Common operating questions and role guidance](SESSION_ROLE_FAQ.md)

## Published protocol-3 Chief activation

Retained runs using protocol 3 keep the following published wire format. The first Chief packet binds the owner's objective
and source to the named Chief and its selected surface. The starter owns
delivery and readback. The Chief selects Chat/Pro and owns the roadmap, parent assignments, result
dispositions and continuity. It has exactly three direct GPT-6.2 Astra Ultra
helpers monitoring those parents and checking their returned results. Each
hired Chat or Work parent supervises its own native workers and selects their
reasoning effort per task. Hired Chat uses GPT-6.2 Astra; hired Work uses
GPT-6.2 Sol, normally at medium or high. Native workers report to their own
parent. Parent progress and results flow to the Chief; the Chief returns
each new assignment through that parent.

| Event | Inputs and readback |
| --- | --- |
| `chief_bootstrap` | Supply `chief_id`, `surface_ref`, `source` with `ref` and `sha256`, and the permanent `url` when already bound. Read the returned packet and the one-attempt authorization. |
| `chief_bootstrap_readback` | Bind `chief_id`, original `attempt_id`, `surface_ref`, `url`, `outcome` and `evidence`. A delivered readback includes the matching `packet_sha256` and distinct `user_ref` and `assistant_ref`. On uncertainty reconcile the original attempt. |
| `chief_ack` | Record `chief_id`, `assistant_ref`, `packet_sha256`, the Chief's `source` readback, `mode:chat_pro`, observed Pro model label in `observed`, native `capabilities` and `evidence`. This records delivery and source qualification. |
| `chief_capabilities` | Refresh unavailable or unknown controls on the bound Chief conversation using `chief_id`, `url`, observed `capabilities`, `mode`, `observed` settings and `evidence`. Optional `supervision_policy` updates that Chief's effective cadence without changing historical packets. Reinspect existing helper identities before another launch. |
| `chief_helper_plan` | Select `chief_id` and one `duty` from `roadmap`, `contracts`, `acceptance`. Commit the intent before the native attempt. Use `child_readback` for the returned `child_id`, operation and actual provider handle. Follow up through `child_control` on that handle. |
| `chief_helper_hold` | When the native control or a slot is unavailable, record `chief_id`, `duty`, observed `reason`, `evidence` and `next_action`. The duty stays visible. Independent parent work can proceed with the missing duty accounted for. |
| `child_result` | While a native worker of the hired Chat or Work parent is bound, record `child_id`, `activity_ref`, `summary` and `evidence`. Link the actual returned work to its assignment. Release its writer before the parent submits RESULT. |
| `chief_review` | After RESULT, issue `child_control` with `action:followup_task`, `review_task` set to that task ID and a concrete verification instruction. Include the acting `owner_id` of the Chief. Observe completed or idle activity via confirmed `child_readback` on that operation. Supply the acceptance assistant's `child_id`, its `operation_id`, original `task_id`, `verdict`, `verification` and `evidence` to `chief_review`. The review binds that operation to the returned result. A later pass may name the findings it `resolves`. The Chief records `accept` after passing verification or returns the result with the required repair. |

Use one private root and run ID throughout. The following synthetic example
binds a new Chief. In real use obtain the source digest and observed surface
from the selected task before submitting the event.

```sh
agentos sessions init --root ./private-coordination --run catalog --input - <<'JSON'
{"event_id":"start","chief_id":"chief-a","protocol_version":3,"objective":"Correct catalog labels and verify the delivered result"}
JSON
agentos sessions apply --root ./private-coordination --run catalog --input - <<'JSON'
{"event_id":"activate-chief","expected_revision":1,"kind":"chief_bootstrap","data":{
  "chief_id":"chief-a","surface_ref":"chief-tab","source":{"ref":"catalog-fixture","sha256":"abababababababababababababababababababababababababababababababab"}}}
JSON
agentos sessions packet --root ./private-coordination --run catalog --kind chief --chief chief-a
```

Send exactly that packet on the newly committed intent. Record observed
delivery and source ACK, then establish each of the three direct helpers.
On ordinary reopen, check the existing conversation, duty and handle and use
a follow-up for its next assignment. A completed helper assignment can free
its worker for another item on the same handle. A genuine new Chief
generation reconciles and releases outgoing Chief helpers, binds its own
packet and ACK during handoff, then establishes helpers in its own
conversation. The journal retains the earlier identities.

## Allocate work

After Chief activation, use `sessions plan` with the authorized number of
`chat_pro` and `work` parents and their distinct roles. Use `sessions roadmap`
with the finite items and `sessions apply` with `kind:"assign"` to bind an
item to a fresh task and parent. For each mutation use a unique `event_id`
and the `expected_revision` from the current run. The example item below
must produce labels that match the independently held fixture.

```json
{"item_id":"labels","objective":"Correct catalog labels","criteria":["Catalog reader returns the expected labels"],
 "mode":"work","role":"worker","write_scope":["src/labels"],"dependencies":[],
 "base":"abababababababababababababababababababab","worktree":"trees/catalog",
 "requirements":{"capabilities":["linux"],"source":["base","worktree"]}}
```

`plan` accepts zero to three Chat Pro and zero to six Work parents in a nonempty team. Counts describe this run's desired total. Unspecified lanes are allocated within the requested counts. A scoped plan can reserve an independent read-only level-5 supervisor, preferentially on a requested Chat lane, or use a Work lane or an explicitly assigned native child. A missing supervisor remains visible in `poll`. Product writers default to development level 1 and inherit an explicit run level. A task may select its own level 1–5. The supervisor role stays at 5. Actual access and observed service capacity still depend on the provider. A pending lane consumes the local lane budget before dispatch.

`status` returns the exact current projection, `history` returns its chronological events, and `packet` returns the immutable assignment and its digest. `poll` computes next operator actions without running or sleeping. After a reset, reopen the existing root/run, inspect these projections, and reopen each known conversation by its private permanent URL. Preserve original native IDs, deadlines, task episodes and outstanding operation IDs. Keep canonical task packets and receipts private when moving between independent Linux environments.

## Roadmap, readiness and the next command

Keep the accepted project plan with its current writer. The private run stores the
selected execution steps. A `roadmap` event appends items, up to 128 per run. Each item names
its objective, concrete criteria, dependency item IDs and project-relative write
scope. Declare any required capabilities and exact source bindings before the
worker can start. Select the appropriate mode and role when only a particular
lane should perform the work. The coordinator checks dependency identities and
rejects a cycle. `assign` with `roadmap_item`, `task_id` and `parent_id` derives
the packet from that item and binds a specific assignment episode.

`poll` shows the roadmap's goal status, coverage, item states and suggested
actions. `next` shows the actions for the active chief, optionally for one
parent. Protocols 3 and 4 expose each lane's current assignment, next item,
held next items and results awaiting review as `current`, `next`, `held_next`
and `awaiting_review`. On `refill_independent_next`, prepare an admissible
successor or record the precise outstanding condition. The review actions
`assign_chief_review`, `queue_chief_review`, `observe_native_review` and
`record_chief_review` identify which step is due while eligible lane work
continues. The assignment hint `assign_roadmap_item` includes the item and parent IDs;
supply a fresh task ID to commit `assign`. When a busy lane has an independent
successor, follow `prepare_next` and record its assignment ahead of release.
If that hint still lists pending dependencies, prepare the required inputs and
bind the task when those outcomes are accepted. Read its packet. A held dispatch
on the busy parent preserves that preparation across restart. A result with
released writers frees the worker for disjoint work while the returned write
scope remains protected through review. An `accept` event satisfies the
accepted-result dependency for the exact contributing episode.

Use `roadmap_block` to record the affected `item_id`, `reason`, `owner`,
`next_action` and `evidence`. Add `recovery_item` when an alternate step
can clear the obstacle. `roadmap_unblock` records fresh evidence for the item.
Keep other ready assignments moving while an item waits. A worker return
carries its own outcome and leaves the item's unmet criteria visible. Read the
current goal status before closing a finite run. Each criterion that remains
unsatisfied can carry an observation using `roadmap_unmet` with `item_id`,
`criterion` and distinct `evidence`. Repeated observations of the same unmet
criterion raise `review_approach`. After one unmet observation, a direct recheck
uses `roadmap_probe` with `item_id`, `criterion`, new `evidence` and `outcome`
(`met` or `unmet`). After repeated unmet observations, include the alternative
`mechanism`, its `prediction` and its `exit_condition` with the probe result. Clearing that finding still leaves the item to be accepted
against its full criteria.

## Assignment events

`apply --root DIR --run RUN --input FILE|-` takes `{"event_id":"...","expected_revision":2,"kind":"...","data":{...}}`. An optional top-level `chief_id` identifies the current chief. Omission identifies the original chief, so a successor must pass its own ID. Inputs reject unknown fields. Acknowledgments and receipts describe facts read by the operator. The ledger cannot authenticate an upstream actor, establish settings inside the provider or grant external rights.

| Event | Required data and effect |
| --- | --- |
| `parent` | `parent_id`, `mode` (`chat_pro` or `work`), `role` (`worker` or `supervisor`). Optional `requested`, imported `started_at`, rare Work Astra `agreement`, `supervision_policy`. Records a lane ahead of browser setup. |
| `configure` | `parent_id`, `mode`, `surface_ref`, `observed`, `evidence`. Optional permanent `url`, `capabilities`, `supervision_policy`. Supply the read-back mode, model, effort and speed labels. An unknown or conflicting required selection holds dispatch. For a new Work selection, Standard is the default. An accelerated selection requires an explicit owner request for that specific speed and scope. Record the actual speed control and its readback. Preserve UNKNOWN for unobservable effective speed. |
| `assign` | A roadmap assignment uses `task_id`, `parent_id`, `roadmap_item`. A standalone assignment uses `task_id`, `parent_id`, `objective`, `write_scope`, `dependencies`. Optional fields include `development_level`, `criteria`, `base` (40/64 lowercase hex), logical relative `worktree`, `canary` (`path`, `sha256`), `instructions`, `deadline`, `continues` and `requirements`. The packet carries its exact run, parent, task, episode and nonce. |
| `dispatch` | `task_id`, `observation`. Reserves the parent and write scopes, verifies accepted dependencies and commits the assignment send intent. The newly committed receipt returns the packet, surface and `external_attempt_once:true`. Send that exact packet once. |
| `readback` | `task_id`, `attempt_id`, `outcome`, `evidence`. For `delivered` supply the exact `packet_sha256`, permanent `url`, observed `user_ref` and distinct subsequent `assistant_ref`. A version 2 delivered receipt includes the original `surface_ref` on each readback. An unknown outcome retains the reservation. Only authoritative absence on the original surface and URL captured at dispatch reopens dispatch. While a temporary-tab dispatch is unknown, `configure` cannot attach a new URL; a matching delivered readback establishes it. |
| `ack` | Bound packet `identity` and `evidence`. For assigned source fields, include `source_readback` with each exact field, its own `evidence` and `checked_at` between dispatch and ACK. The worker reads the actual checkout and input bytes. The resulting phase is `ack`. |
| `go` | `task_id`, fresh `observation`. After ACK, commit one start intent and use its exact GO packet for the external send. Preserve the attempt ID and `go_sha256`. The initial phase is `go_unknown`. |
| `go_readback` | `task_id`, original GO `attempt_id`, `outcome`, `evidence`, bound `surface_ref` and `url`. For `delivered`, include the exact `go_sha256`, new `user_ref` and subsequent `assistant_ref`. This yields `go_delivered`. Reconcile `unknown` on the original conversation. Authoritative `absent` permits a new GO intent. |
| `started` | `identity`, GO `attempt_id`, matching `assistant_ref`, distinct `activity_ref`, `activity_kind` (`tool_call`, `artifact`, `analysis`, `review`) and `evidence`. Record the first observed worker activity bound to the delivered GO. An activity reference already used in this conversation cannot start another episode. This opens `running` and permits native children. |
| `result`, `return` | Bound `identity`, `evidence`, `summary`, `writers_released:true`. Reconcile and release native children first. A `result` awaits verification. Check its continuation receipt immediately and dispatch an eligible prepared successor. A `return` records the remaining work. In version 2 a reviewed `result` can return for repair with an additional substantive `reason`; its original result and open findings remain recorded. A new task ID can retry the same roadmap item and released write scope while unrelated work continues. |
| `review`, `accept` | A running independent supervisor can file a review with `task_id`, `reviewer_task`, `verdict` (`pass`, `fail`, `partial`, `unknown`), `verification`, `evidence` and optionally supervisor `child_id`. A later passing recheck can explicitly `resolves` earlier open review IDs. `accept` requires result identity, evidence, verification and resolution of open findings. Accepted work can unblock dependencies. |
| `withdraw`, `role` | Withdraw an undispatched `task_id` with `reason`. Change a released `parent_id` to a new `role` with `reason`. Existing task identities and prior receipts remain in history. |

The execution lifecycle introduced in protocol 2 continues in later versions. Historical unversioned journals retain their
original event and packet semantics on replay. Their legacy `running` event
records the chief's disposition. Version 2 and later record separate GO and
first-activity receipts. Preserve that distinction when reporting old runs.
An activity reference identifies one observed occurrence, not a reusable path
or a checksum shared by several executions. Existing user/assistant turn
references cannot be reclassified as a later tool call.

On strict assignment and GO delivery readbacks, an observer can record a streaming ChatGPT answer by supplying `assistant_ref_namespace` as `chatgpt.content-search-unit-key` and `assistant_ref` as the **exact literal** observed on that assistant unit. Read it on the bound conversation after the matching user message. Its user UUID must match `user_ref`, followed by the observed nonnegative ordinal and the assistant role. Keep the original punctuation and link to the observation. An ordinal or fallback index alone cannot identify the answer. Existing distinct turn IDs continue to use the unnamespaced form. After GO, `started.assistant_ref` repeats the exact same observed key and `activity_ref` identifies the independently observed first action. The original attempt, body digest, URL and surface checks still apply.

In a version 2 `dispatch` or `go`, `observation` contains `mode`, `surface_ref`,
`observed` settings, `capabilities`, `checked_at` and an `evidence` reference.
Include the exact permanent `url` once bound. Read the matching surface within
five minutes of the send, after the assignment and latest configuration. For
GO use a new observation after ACK, or after authoritative absence for a fresh
attempt. A missing, stale or conflicting observation holds that send. Required
capabilities must read `supported`. Declare them in `requirements.capabilities`.
List required source keys from `base`, `worktree`, `canary` in `requirements.source`
and supply the corresponding top-level pins. The assignment carries its scoped
objective by default. To include the full chief objective in one worker
packet, explicitly set `share_chief_objective:{"reason":"..."}` within
the permitted information-sharing scope.

Read-only assignments use `write_scope:[]`. Canonical file/directory prefixes are project-relative, literal and case-conservatively compared. Globs, parent traversal and absolute paths are refused. A parent's scope is its maximum delegable allocation. Once a child reserves a prefix, the parent excludes it from its own writes until the child's explicit release. Scope reservation is coordination between cooperating writers; separate checkouts, filesystem permissions and target authorization remain necessary.

## Native children and capability evidence

`configure.capabilities` optionally contains `parent_speed`, `linux`, `cloud_browser`, `native_children`, `child_model`, `child_effort`, `child_speed`. Values are `supported`, `unavailable` or `UNKNOWN`. Read the actual parent's controls. A mode or a toolkit name alone establishes none of these capabilities. Rebinding the same permanent URL to a new surface clears earlier capability observations unless new evidence accompanies the change.

| Event | Fields and interpretation |
| --- | --- |
| `child_plan` | Bound running task `identity`, native relative-to-session canonical `path` such as `/root/catalog`, `objective`, `write_scope`; optional `role`, `settings` (`model`, `effort`, `reason`). Optional `confirmed_inheritance` binds exact inherited model/effort settings to this particular parent and spawn. The event ID is the spawn attempt. The initial receipt returns `child_id`, native action and settings backed by observed controls. An unresolved spawn keeps its scope reserved. |
| `child_readback` | `child_id`, `operation_id`, `outcome` (`confirmed`, `unknown`, authoritative `absent`), `evidence`. Confirmed results require the actual provider control handle in `provider_id`. A canonical path such as `/root/canary` is sufficient when the provider returns that handle. Its scope includes the parent conversation. A literal `UNKNOWN` cannot confirm the child's identity. Optional `activity`, actual `observed` settings and `release:true` document an operator-read return and writer release. Parent/path/episode and provider ID stay bound. Historical observations carry their source/time; names, request settings and recorded children do not establish a current running count. |
| `child_control` | For protocols 3 and 4 supply the child's own `owner_id`. Include `child_id`, `action` (`send_message`, `followup_task`, `interrupt_agent`) and `instruction`. Precommits one distinct operation against the same native child. Sending input is separate from requesting another turn. Reconcile the original operation before any further control. |

A new spawn requires observed support for native child creation and for selection of the requested model and effort. When a native control inherits either setting, a specifically qualified spawn may supply `confirmed_inheritance` with `session_id`, the exact inherited `settings` (`model` and/or `effort`), a native contract/runtime `evidence` reference and `checked_at`. The readback must follow the task dispatch and latest parent UI observation. A parent composer label alone does not establish what its native children inherit. An unknown capability or mismatching inheritance holds that attempt before dispatch; an earlier unresolved operation remains available for reconciliation. Speed is optional and is only passed when this particular parent's recorded child control supports it. Version 2 rejects the contradictory child observation `activity:running` with `release:true` and retains the reservation.

Version 2 child absence and release require substantive evidence. A placeholder
such as `UNKNOWN` records no authoritative absence and cannot release a writer.
Unknown outcomes remain available for reconciliation under their original ID.

In protocol 3 the Chief's three assistants request GPT-6.2 Astra at Ultra. A hired Chat requests GPT-6.2 Astra with reasoning effort chosen for its worker's assignment. A hired Work parent requests GPT-6.2 Sol with task-selected effort, usually medium or high, and, in historical profiles, could prefer Ultrafast where the control exposed it. Retain original recorded settings when replaying those journals. Apply the current owner's speed instruction to new work. Existing protocol-2 journals retain their recorded profiles. Work parent Astra requires a scoped agreement and standard speed. On lanes with a selectable family version, recheck the supported catalog and the lane’s recorded profile. The child's effective model, effort and speed start at `UNKNOWN`. UI choices, requested settings and effective native runtime claims occupy distinct fields. No service tier is inferred from a parent's UI.

## Checkpoint, archive and handoff

Chief and parent timers have separate start times. At 100 minutes `poll` requests a checkpoint. At 120 minutes new work is held and the queue requests drain. Late results and reconciliation remain possible. A new user turn or ordinary resume preserves the existing clock. A new generation begins only after the successor's observed receipt. The ledger does not terminate a process or hand ownership to a timeout.

1. Record `checkpoint` with `subject` (current chief/parent ID), `evidence`, `remaining`, `next_action`. The checkpoint includes the current revision and work fingerprint. Capture the canonical run journal in the selected private archive alongside actual source changes and recovery inputs.
2. Use the archive receiver's verify/ingest/readback procedure. Submit `archive` with `checkpoint` (event ID), `checkpoint_sha256`, `archive_id` (`project/run/checkpoint`), receiver `archive_path`, `sha256`, and `readback` evidence reference. The verified bytes and destination belong to the archive receiver. Replaying an attestation cannot reproduce an absent archive. See [SESSION_ARCHIVES.md](SESSION_ARCHIVES.md).
3. Record `drain` with `subject` and `evidence`. Close or return the outgoing parent's tasks, including unresolved sends and child writers. A chief may preserve separately assigned worker ownership and must capture its current state. If tracked work changes, publish a fresh checkpoint and archive.
4. Record `handoff_offer` with `subject`, `successor_id`, `evidence`, `writers_released:true`. Read the offer's ID, checkpoint SHA and nonce. Obtain the successor's real ACK. Record `handoff_ack` with the matching `subject`, `successor_id`, `offer_id`, `nonce`, `checkpoint_sha256` and receiver `evidence`. For a protocol-3 Chief replacement, bootstrap the successor named by the offer and obtain its source ACK before transferring authority. A parent replacement also requires its distinct permanent `url` and `surface_ref`, with optional actual `observed` settings. If material evidence changes during handoff, publish a new checkpoint with `supersedes` naming the old offer, then obtain a new receipt.

### Close a finite run

After each assignment is accepted, returned with its documented remainder, or withdrawn before dispatch, release the native children and reconcile every outstanding attempt. Resolve any pending handoff offer. Capture a final checkpoint for the current chief after the last material task or child update, archive its private work state and read back the destination. Submit `finish` with `summary` and `evidence`. In version 2, the receipt also reports `goal_status` derived from roadmap coverage. An incomplete or unknown objective requires `remaining` and `next_action` in the finish event. An explicitly supplied pair is always preserved: even when all registered items are accepted, that remainder keeps the goal `in_progress`. Supplying only one field is refused. Closing that run preserves the outstanding objective for its next owner. The receipt binds the terminal chief, time, checkpoint and archive digests. Returned and withdrawn tasks retain their own outcomes. Terminal `poll` has no actions and keeps the current live-child count `UNKNOWN`. Read operations and exact event replays remain available. New mutations on the completed run are refused.

Run IDs and checkpoint event IDs use the archive receiver's lowercase slug form (1–64 characters, letters/digits, internal `_` or `-`). Other identifiers accept up to 80 characters. The private root must be owned by the caller with mode `0700`. Writers use the existing POSIX advisory lock and fsync/atomic replacement. A single checksummed journal stores both earlier and current events, with at most 8,192 events, 16 MiB per run and 128 KiB per input. The expected revision serializes cooperating coordinators. Matching operation replays return the committed revision without another external effect. Changed input under the same ID, corrupt bytes, symlinks and conflicting writes fail closed. These controls assume a trusted local principal and independently managed rights on every external target.


## Reproduce the active-chief scenario

From the repository root run `PYTHONPATH=src:tests python -m unittest -v test_session_pipeline_acceptance test_session_chief_pipeline_acceptance`. The Chief pipeline uses synthetic provider receipts to exercise the generated contract. Existing version-1 and version-2 journals replay their historical events. To opt a quiescent version-2 run into the new contract, submit the `upgrade` event and perform Chief bootstrap.
The isolated journal starts A, prepares B while A is running and starts B
before acceptance of A. It checks the consumer that depends on A, a separate
blocked item, an overlapping writer, loss of GO readback, fresh input checks
and restart at an unfinished objective. The fixture supplies synthetic worker
and surface observations. A live deployment needs its own destination and
activity readbacks.
