# ChatGPT development orchestration

At dispatch, release, review and stalls, the Chief applies [adaptive staffing](WORK_COORDINATION.md#adaptive-staffing) to the current board. Preserve fixed roles and execution limits.

For new effects from 0.8.0rc2084, native Astra requires the observed Chat/Pro
surface. Ordinary Chat executes its own work on the assigned effort and the
penultimate visible model. Terminal launch, resume, recovery and Work cannot
select Astra. Earlier release-specific policies below describe their original
journals. See [CTQ courier](CTQ_COURIER.md) for current delivery evidence.

This is the operator method for a chief ChatGPT session coordinating Chat and
Work sessions through the tools actually available in that account. The typed
state machine is [CHATGPT_SESSIONS_CONTRACT](CHATGPT_SESSIONS_CONTRACT.md);
archive storage is [SESSION_ARCHIVES](SESSION_ARCHIVES.md). The acceptance
matrix is [CHATGPT_ORCHESTRATION_ACCEPTANCE](CHATGPT_ORCHESTRATION_ACCEPTANCE.md).
Resolve the requested surface before creating a session. «Сессия» and «сессия чат»
mean browser Chat. Use browser Work only for an explicit request for Work or
«Работа». «Сессия Codex» and «сессия кодекса» mean a terminal Codex CLI session.
A project development or coding task alone supplies no Work selection.

For a question during work, open the relevant role in the [session FAQ](SESSION_ROLE_FAQ.md). The role lookup `agentos sessions faq --role parent` covers a hired Chat or Work session. A native worker or reviewer uses `--role native`; a Chief uses `--role chief`, and its direct helper uses `--role helper`.

## Start from the owner's command

Read the actual **Optional external journal** body through
`agentos workflow guidance --method external-journal` or its marked PROCESS
section, retaining the development level/scope. Default **NONE** contacts no
service. Select it only for terminal Codex on another host when the scope needs
shared state; read [the operational contract](EXTERNAL_JOURNAL.md) and current
owner binding before use. Reuse that choice, original journal and each reader's
cursor on handoff; the canonical run and semantic acceptance remain unchanged.

A request such as "Continue the runtime with three Chat sessions and two Work
sessions; use one Chat for supervision" is enough to start authorized project
work. Resolve the existing project, source, assigned writer, accepted work and
actual available environments. Reuse the current plan and diagnostics. With
material unknowns, use temporary diagnostic 0 and Crystal Microscope to map the
connected project, critical contracts, current bottleneck and next discriminating
step. Return to the saved development level, or 1 when no choice exists.

Normalize the request once into the existing run's objective, exact counts,
roles, dependencies, write scopes, acceptance and retention destination. Use
`agentos sessions plan` for the bounded desired composition. Explicit counts
include the supervisor; three Chat plus two Work means five parent sessions,
not five workers plus an extra reviewer. Apply “maximum parallelism” within
the selected surfaces and available capacity. A Chat-only request stays within
the three-Chat limit. Work's separate six-parent limit applies only when the
owner expressly requests Work. For terminal Codex, carry the specified count
(for example 2, 3, 5 or 10) to the terminal route and retain separate
session identities and disjoint assignments. Continue a saved session on
its original identity. See [terminal launch and continuation](SESSION_LAUNCH.md).
Start eligible independent work and report any unfilled part of the request.

One chief owns integration and the authoritative session ledger. Prefer one
Chat Pro parent for independent level-5 supervision when Chat slots exist; in a
Work-only composition use a suitably scoped Work reviewer or native child within
the requested budget. Other implementation lanes retain their level, normally 1.
The supervisor reviews mechanisms, contracts, progress and blockers, proposes
alternatives and returns findings. It does not silently acquire product writes
or become another global approval barrier. The chief connects accepted results
to the next work and preserves unaffected execution.

Use [the coordination role boundary](WORK_COORDINATION.md#delegate-substantive-work-by-default)
in every Chat/Work session, including a session outside a multi-parent run.
The Chief and each session's main agent plan, delegate, monitor, accept results
and communicate. Only delegated native workers and Codex CLI on the bound
project host perform development, substantive research, artifact authoring and
execution checks. A leaf executor or reviewer does its
assigned work without a compulsory further layer. If native delegation is
unavailable, expose that capability gap and select a supported authorized
Codex CLI worker on the project host. If neither executor is reachable, retain the
assignment and continue available coordination. Chief and browser managers
cannot take a one-time implementation exception.

Use [quiet mode](WORK_COORDINATION.md#quiet-mode-and-internal-supervision).
At session start briefly state automatic internal checks every 10 minutes
by default, or the owner's exact fixed interval. Automatic selection is independent
of service tier; an explicit owner interval takes priority. Keep routine checks
internal and chat for completion, material blockers or owner decisions. State
actual delivery limits without promising a background message service.

## Activate the chief and its native assistants

New runs use protocol 4. Read [CHATGPT_CHIEF](CHATGPT_CHIEF.md), including its
typed event fields. At init freeze the complete owner objective, permitted
inputs and instructions together with the installed method and source bytes.
The starter reads `sessions packet --kind chief-bootstrap`, records one durable
`chief_bootstrap_send`, and sends that exact returned message as the **first**
user message of the selected Chief Chat. Confirm index zero, the original
attempt, permanent conversation and subsequent source ACK separately. A later
corrective message does not qualify that first startup.

The MAIN Chief uses Chat in Pro mode and exactly three own direct native roles:
`roadmap_coord`, `contract_control`, `evidence_acceptance`. Each uses the exact
supported call controls `model="gpt-6.2-astra"`, `reasoning_effort="ultra"`,
`fork_turns="none"`. Supply useful independent work, complete task inputs and
constraints to each, because no history is inherited. Keep unavailable controls
or slots explicit without reducing the promised profile. Hired parents and
their children do not satisfy these three roles. Keep actual returned handles,
launch arguments and provider-effective observations distinct.

Read each report and use it in a concrete later roadmap, contract or acceptance
decision, with the event and evidence in `chief_use`. A deferred report retains
its owner and next action. Three cards or unused reports do not qualify adoption.

| Chief duty | Work on the hired parent | Return to the Chief |
| --- | --- | --- |
| `roadmap_coord` | Read the parent's progress, current writer and available inputs. Prepare the next independent parent assignment while the current one runs. | Eligible assignment, scope, owner, criterion and outstanding dependencies. |
| `contract_control` | Check the parent's source/capability readback, release and original operation IDs. Route an unresolved question to that parent. | Verified inputs or the affected scope, its owner and next permitted read. |
| `evidence_acceptance` | Compare the artifact returned by the parent against the stated criterion, with an independent check. | Verdict, artifact revision and verification evidence, or the repair and write scope still required. |

Each hired Chat or Work session owns its scoped roadmap. That parent assigns,
monitors and receives from its own native workers. Chat delegates substantive
work to GPT-6.2 Astra and chooses reasoning effort for each assignment. Work
delegates it to GPT-6.2 Sol and chooses sufficient effort, Low for bounded execution
when supported, higher for justified risk. A worker reports its activity, result artifact and release to that same
parent. The parent verifies its scope and reports its own progress/RESULT to
the Chief. Direct native control always runs through the owning session.
Route instructions downward through the hired parent and return its results
upward through the same lineage. The Chief's direct helpers never command a
hired parent's native workers.

Use parallel assignments where current capabilities, inputs and scopes permit.
Give each worker a criterion, source and return location. For missing controls,
record the specific gap and continue the other eligible lanes. Keep requested
settings, values accepted by the control, and observed provider-effective
settings separate.

On an ordinary reopen, inspect the same Chief conversation and helper handles
before issuing another instruction. On a new Chief generation, retain the old helpers and any unresolved
operations under their original owner. For a large successor packet, bind the
reference to the canonical journal and verified receiver in the original send
intent. Send its exact returned first message. The successor reads the entire
packet, checkpoint, archive and recorded source before the qualified writer
transfer. Record the new transport build and original source pins separately.
Establish the successor's three helpers in its own conversation
and retain the earlier identities in history. Hired parents keep their existing
work and bindings.

To find who is working on the project or a particular area, use `sessions project-work --root ROOT --project PROJECT_ID [--scope TEXT]`. Compare the named Chief and actual activity with its evidence and time. Follow delegated runs when another Chief owns that area.

An owner working with the supervising Chief authorizes that supervisor to
reassign the Chief in the existing run. Use `sessions reassign-chief` and
record the direct instruction, latest observation and the actual supervising
Chief. When the incumbent is working, use the owner’s specific disposition for that incumbent. Ask only when it is missing. An unavailable surface may leave its
activity unknown. Preserve the cursor, writers and outstanding effects under
their original identities. The new Chief adopts its source and establishes
its own roster through the existing method.

## Handle parent returns from the journal

Give each hired manager the return route for its own assignment in the
canonical run. It receives and checks its workers' outputs and publishes one
parent RESULT with `sessions submit-result`. Include the permanent conversation, task and episode, pinned
source and exact result version, evidence, completed and outstanding criteria,
writer release and unresolved operations. Keep files and archives as referenced
artifacts. The committed event is the point at which the return becomes visible.

Follow the [active Chief result cycle](CHATGPT_CHIEF.md#active-chief-result-cycle).
Read `sessions inbox` at entry, after material work, before allocating the next
task and while waiting. Deal with pending arrivals before roadmap choices they
could change. Save each result's disposition, owner and next action. Keep
working parents active, hold dependent consumers until acceptance and retain
unfinished deliveries and reviews after the cursor moves. A new arrival during
handling is picked up at the next read. Once the pending list is empty, resume
integration and prepare more work.

During an ordinary wait each supervisor keeps its current response active.
The outer Starter monitors the Chief, the Chief monitors its managers, and
each manager or helper monitors its own workers or lower sessions. Inspect
real progress, check the work against its criteria and assign the next
permitted action through the direct owner. After a journal read, hold its revision and set the next absolute
UTC check from the effective quiet policy: 600 seconds per ordinary cycle, or a later explicit owner interval.
Apply the new 10-minute choice to future cycles where it supersedes the
earlier 30-minute order. A check set at 12:00 is due at 12:10. If work lasts
until 12:11, read the inbox immediately. If it ends before 12:10, use a
bounded `sessions wait --root ROOT --run RUN --until TIME --after-revision N`
and preserve the target through successive slices. A parent can add
`--parent P`; `--interval-seconds 1800` selects a 30-minute invocation interval
within the contract bounds. New work, an earlier clock boundary or a fresh signal may bring
the check forward. Re-read after each substantive step. The manager remains
available to its existing workers without asking the owner to resume.
Prefer supported passive native wait or push. An unchanged `slice_elapsed`
continues the same deadline without new provider snapshots or progress prose;
the short tool slice is not a new periodic review or proof of provider idling.

Do not turn a due check or automatic cadence change into routine chat prose.
Briefly acknowledge an owner policy change. Report completion, material blockers
or an owner decision promptly. Keep unobserved delivery UNKNOWN and preserve
the next action if the active response cannot continue.

Assign available helpers independent actions in parallel and use their returned
evidence. A helper with observed parent-chat access may contact its assigned
recipients using the original Chief-authorized packet and durable send intent.
Allocate each recipient to one sender. Where that control is unavailable, the
helper prepares the packet for the Chief and checks available evidence. Require
the destination, observed receiver and first actual action for any claimed start.

## Prepare one step ahead

Use the current project roadmap as the source of the work. Give each selected
step a named result, an observable acceptance criterion, an owner, the inputs
available to that owner and an exact write scope. Specify a dependency only
when the next step consumes a result that must be accepted. Choose the next
eligible task for each busy lane while its current task is running. A prepared
assignment has a task identity and packet. Execution still requires its own
dispatch, source and capability checks, and bound start instruction (GO).

For example, the catalog editor works on A, correcting labels, and has B,
checking an independent prices fixture, ready next. C generates documentation
from the accepted labels and depends on A. D requires access to a separate
browser that is currently unavailable. When the editor returns A and releases
its writers, the chief starts B on that lane and gives A to the reviewer in
the same control loop. Acceptance of A makes C eligible for its own checks.
D waits for its browser. While B runs, the chief prepares the next useful
assignment, or records the specific reason the lane has reached the end of
its authorized work.

## Resolve capabilities, then select settings

Read the selected environment's tool descriptions and current UI. A skill
cannot add a tool, change the root model or create an API absent from that
surface. Open the explicitly selected cloud browser using its documented API.
Use an existing native top-level session connector if one is genuinely exposed;
otherwise perform ChatGPT session creation and settings through its normal UI.
Never call undocumented website endpoints or inspect private application state.

The following is the owner's scoped operating preference, not a claim about
provider-wide defaults, pricing, concurrency or guaranteed runtime identity.

| Surface | Parent preference | Native children | Speed |
| --- | --- | --- | --- |
| Main Chief | Chat, Pro selection read back | Three direct GPT-6.2 Astra assistants at Ultra for roadmap, controls and independent acceptance of parent results | Record only exposed child controls |
| Hired Chat | Select Pro in its composer | Its own GPT-6.2 Astra workers; select reasoning effort for the task | Preserve the observed Chat setting |
| Explicitly requested Work | Latest available Sol, Low for bounded execution if supported, medium for planning, high for justified risk | Own GPT-6.2 Sol workers, Low for bounded work when permitted | Standard by default. Fast or Ultrafast requires the owner's explicit choice of that speed for this scope |
| Terminal Codex CLI | Latest available Sol from the selected terminal's catalog, Astra only for a rare justified need | A bounded leaf can execute directly. A manager delegates independent substantive work where useful | Standard by default. Select Fast or Ultrafast only on the owner's explicit instruction |
| Exceptional Work architecture | Astra only for a justified exceptional scoped assignment | Prefer Sol children within the Work effort ceiling | Standard, without acceleration |

Retained protocol-1, protocol-2 and protocol-3 runs keep their original packet identities and settings rules. Use the current owner's instruction for a new selection or dispatch. An earlier
record of an accelerated setting is evidence of that selection only. Read back
the current control before new work. Keep model, reasoning effort, service
speed and the saved development level separate. «Быстро подними сессии» requests
prompt startup. It selects no accelerated service tier. Re-read after changing a family: it can reset effort.
Do not silently substitute an unavailable model or effort. Record requested,
assigned, UI-observed and runtime-observed settings separately with source and
time. A UI label such as "6 Pro" does not identify an internal Astra version.
A parent speed does not prove child speed. When the native delegation tool has
no speed parameter, retain that limitation and do not fabricate one.

The official [speed guide](https://learn.chatgpt.com/docs/agent-configuration/speed)
and [subagent guide](https://learn.chatgpt.com/docs/agent-configuration/subagents)
describe supported product surfaces; current account controls and tool schemas
remain the source for what can actually be selected here. Speed and parallel
work use the account's available allowance. No unlimited/free execution is
promised by this method.

## Bind each parent and its real working environment

1. Inspect the known run before creating tabs. Reopen a saved conversation by
   its permanent URL in the same browser. A stale local browser handle is not a
   lost conversation. Never reload a working Chat/Work page. A loading limit leaves execution unknown.
2. For the next assignment on the same parent, keep its bound permanent
   conversation and issue a new task episode. Open a fresh tab for a new
   parent or a new generation that needs its own context. Save the observed
   browser/tab binding and requested role before sending.
   Read the selected Chat/Work state and settings after each meaningful change.
   Re-identify controls from current accessibility text or a fresh screenshot;
   no persistent numeric UI indices, click counts or coordinates are selectors.
3. Prepare the exact task packet before Send. Include run, task, parent,
   episode, nonce, objective, allowed writes, dependencies and acceptance
   criteria. Supply the source pins, QA profile, return location, peers and
   relevant unresolved effects the worker needs for this assignment. A new
   child needs those facts explicitly. Keep broader project context with the chief
   unless a scoped assignment calls for sharing it.
4. Record the dispatch attempt, insert the complete multiline packet, read the
   draft and intended tab, then Send once. Read the resulting permanent URL and
   the exact visible user message plus subsequent assistant activity. A click,
   tab title or loading spinner alone is not delivery or an ACK.
5. Require an ACK for the exact task. For source-bound assignments the worker
   reads its assigned revision, worktree or input canary in the actual execution
   environment and returns the pins with evidence. Shared paths, equal usernames and
   an apparent common root do not prove shared bytes. If a worktree is absent,
   use the declared Git/artifact transfer with checksums; do not create a stale
   replacement or broaden path access. Linux already exposed by native tools
   needs no extra owner request to start.
6. After a valid ACK, recheck the parent and prerequisites, commit the exact GO
   intent, then send its bound instruction through the supported control. Verify
   the GO and the worker's subsequent start on that conversation before reporting
   the task running. The worker reads the episode and starts only its authorized
   scope. Prefer isolated Git worktrees with one integrator. Partition the write
   sets of workers using a shared checkout.

A child is identified by parent conversation, canonical child path and assignment
episode. A path like `/root/check` can exist in several parents. Preserve the
returned launch object and timestamps; a requested child count is not an observed
live count. Use that parent's supported list, message, follow-up and interruption
methods. A queued message is not proof of another turn. A parent finishing does
not prove its children or detached processes have stopped.

## Continue the active control loop

Use `agentos sessions status`, `next`, `packet` and `history` to recover the
canonical state. The CLI produces decisions and guarded state transitions;
the chief performs browser, collaboration and host actions through the current
supported tools and then records their observed outcomes. A private JSON event
or self-reported ACK is not authentication or proof of semantic correctness.

1. Read the current roadmap and action queue. Reconcile an uncertain external
   operation through its original ID. In the same pass, dispatch eligible work
   on other lanes. Read the packet and current settings at the destination before
   each send. Keep at least the next independent assignment prepared wherever
   the roadmap supplies one.
2. A worker reports the completed task and episode, artifact revision or digest,
   check and outcome, remaining criterion and release of its writers and children.
   For example, “I corrected three labels in commit X for A, episode 1. The
   product reader returned the three expected labels. The independent comparison
   is pending. I released the catalog scope and all child writers.” Record the
   result and act on the `continuation.actions` in its receipt. The active chief dispatches the
   eligible prepared successor through its normal protocol without waiting for
   the review of A. Give the worker its next concrete action and packet. A
   worker receiving a valid GO carries out that assignment at once.
3. As soon as A returns, send its artifact and criterion to the chief’s independent acceptance assistant through a task-bound follow-up. While that assistant works, start eligible B and prepare the next item. Read the review operation's completion and verdict, then record evidence
   for accepted work, open findings and any remaining work. A dependent task
   becomes eligible once its prerequisite is accepted. Independently reconcile
   any remaining hold. If a returned result needs edits, record a qualified
   `return` with its reason and writer/child release, then assign a new repair
   episode for the same roadmap item. Preserve the original result and unmet
   criteria; review the correction before accepting it. Other lanes continue.
   If nothing is runnable, identify the observed blocker,
   its owner, the evidence needed to clear it and the next supported read.
4. Refill each freed planning slot while execution and review continue. Report
   which task returned, which task actually started, which result awaits review
   and which dependency still blocks its consumer. Obtain any worker status through its own parent and return the parent’s progress to the Chief. Use short waits that allow progress updates and steering.

For the catalog example, the editor's next command after reporting A is read
from the current lane. Use the actual root and IDs for the run.

```sh
agentos sessions next --root ./private-coordination --run catalog --parent editor
agentos sessions packet --root ./private-coordination --run catalog --task prices-b
```

When the next action is `prepare_dispatch`, read the current editor controls,
submit the `dispatch` event for `prices-b` and send once on its newly committed
receipt. After ACK, perform GO and record the worker's first activity. If the
previous GO is uncertain, `reconcile_original_go` identifies the original
attempt. Recover its exact packet with `packet --task prices-b --kind go`
on the same root and run.

If Send or an external action returns uncertainly, retain the original attempt
and read back the same conversation or host operation. Check actual effects
before changing state. Do not resend under a new ID, replace the writer or clear
a STOP because a timeout elapsed. Scope the hold to the affected task/resource;
continue independent permitted work. A UI Stop ends that stream only; reconcile
children, file ownership and external processes separately.

The active chief performs the loop through the available browser or native
controls. With no supported background scheduler, work after the chief's turn
ends requires another active chief to reopen the saved run and use its next
action. A separately requested future schedule requires an available automation
mechanism and a verified scope. Report the last observed task state and exact
resume action when handing off.

## Checkpoint and rotate a generation

For this session-orchestration profile, begin checkpoint/handoff around minute
100 and admit no new long work by the 120-minute boundary. Keep absolute aware
UTC start/checkpoint/drain times; display the owner's timezone when reporting.
This is an explicit orchestration lifecycle preference, not the suspended
59-minute rule and not a universal timeout for all AgentOS development.

A follow-up message, reconnect or context compaction does not reset the original
clock. At the boundary, stop issuing new effects, collect current source/diffs,
results, children, operation receipts and unresolved effects. Request drain from
only the affected writers. Preserve incomplete operations as UNKNOWN and use
their original reconciliation route. Never assume an expired timer stopped a
process, close a tab as a substitute for drain, or kill an unrelated service.

Publish a verified checkpoint archive, record its destination readback, and
obtain release of conflicting writes before a successor starts that work. The
new generation gets new assignment identities and a new clock; the old run,
URL, deadlines, results and unknown effects remain linked. If the predecessor
cannot be reconciled, transfer review and independent work while keeping its
write scope held. Reopen the same conversation for a resume; use a new tab for
an explicitly new execution context after handoff. Do not accumulate duplicate
conversations merely because the chief's local handle reset.

## Keep recoverable results

The private deployment binds the archive to an actual persistent volume and a
10 GB application budget. The public code does not embed a host or mount path.
Every archive carries an introduction, typed metadata and content hashes. The
store has a readable root index and project/date partitions for fast discovery.
Use [SESSION_ARCHIVES](SESSION_ARCHIVES.md) for exact commands and limits.

Archive substantive accepted increments, before rotation and before releasing
scratch resources. Preserve source commit and dirty/untracked deltas, task and
peer identities, remaining work, evidence, active/unknown operations, exact
restore prerequisites and the next safe action. Keep secrets and private product
data outside public Git. Use existing Git for published source and preserve
only unique necessary bytes; do not copy caches or entire histories by default.

Verify destination bytes and restore an archive into a new empty directory as
part of qualification. A local scratch path or a download link alone is not a
durable receipt. A full disk holds new archive admission without deleting old
checkpoints or stopping unrelated permitted work. Retain the previous accepted
checkpoint until its successor is verified. The application budget is not an
OS quota and cannot fence unrelated writers on a shared volume.

A new chief reads the index, selects the exact run/checkpoint, verifies it,
restores state, checks live ownership and unresolved operations, then continues
the owned next step. It must not infer inactivity from an old archive. A useful
owner report states actual parents/children, accepted results, remaining work,
settings evidence and the exact recovery location.

## Browser preference and delivery readback

A fresh tab may inherit another tab's Chat/Work and model preferences. Re-read
its mode, model, effort and speed immediately before its committed Send. A
successful click is not sufficient evidence of the selected value. After Send,
wait for the actual permanent conversation URL and distinct observed user and
assistant turns; a temporary local URL is not a durable conversation binding.
If browser control times out, inspect the existing tabs and conversation before
creating a replacement or retrying the original operation.

## Finish a finite objective

After the chief has accepted the required results, reconcile and release native
operations, publish the final current checkpoint archive and record `finish`.
A completed run has an empty action queue; it does not ask for another assignment
or rotate into unnecessary work. If this run must close with an outstanding or
unknown objective, capture the actual remaining criterion and next action in
`finish`. Recover them from the terminal receipt. Preserve the terminal journal
and completion receipt durably too: an archive captured before `finish` proves its checkpoint,
not the later finish event. A new objective uses a new run with a clear binding.

## Bounded live qualification

A December 2026 exercise on the earlier candidate used three actual Chat Pro conversations and
two Work conversations, each with an independently hashed synthetic input and
one native child. The Work parent controls read Sol 6.2 Medium/High and Ultrafast;
Chat children requested Astra 6.2 Ultra, and Work children requested Sol 6.2
Medium/High. All five finite child results matched independent calculations,
including UTF-8 text. The actual native control handle was a canonical task path
scoped to its parent conversation; no separate opaque ID was exposed.

Requested child settings and the available model menu do not prove hidden
provider runtime settings. Those effective fields remained UNKNOWN. One Work
parent reported a tier control and another did not; capability observations are
per parent, and the child's effective tier was not inferred from either parent
UI. The exercise also reattached existing tabs after an actual browser timeout
without duplicating the original Send. It establishes this bounded five-parent
composition; it does not establish every account's nine-parent capacity or a
persistent chief after its turn ends. Independent synthetic checks cover CAS
races, uncertain effects, stale source/nonce, archive currency, cold restoration,
rotation and terminal completion. Real 120-minute elapsed rotation was not part
of this live exercise.

## Surviving loss of an execution environment

Atomic local files protect against an interrupted process; they cannot survive
removal of the entire temporary Linux environment. For a durable project run,
keep the canonical coordinator journal on independently retained storage, or
obtain a verified durable mirror receipt for the new intent before its external
effect. A local scratch path and a pre-launch ZIP alone do not preserve later
Send or spawn attempts. Keep local replicas subordinate to the canonical run
and its revision. If that destination is unavailable, hold the dependent new
effect while preparing recoverable work or continuing independent read-only
checks. Reconcile live receipts newer than any restored checkpoint before writes.
