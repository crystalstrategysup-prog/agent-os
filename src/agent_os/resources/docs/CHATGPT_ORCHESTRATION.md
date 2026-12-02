# ChatGPT development orchestration

This is the operator method for a chief ChatGPT session coordinating Chat and
Work sessions through the tools actually available in that account. The typed
state machine is [CHATGPT_SESSIONS_CONTRACT](CHATGPT_SESSIONS_CONTRACT.md);
archive storage is [SESSION_ARCHIVES](SESSION_ARCHIVES.md). The acceptance
matrix is [CHATGPT_ORCHESTRATION_ACCEPTANCE](CHATGPT_ORCHESTRATION_ACCEPTANCE.md).
These are separate from the existing Codex App Server and Screen launch routes.

## Start from the owner's command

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
not five workers plus an extra reviewer. "Maximum parallelism" permits up to
three Chat and six Work parents where available and useful. It does not justify
overlapping writers, empty work, exceeding provider limits or waiting for nine
slots before beginning independent work. Keep unavailable capacity visible and
use the available authorized subset. Preserve the requested counts in the plan.

One chief owns integration and the authoritative session ledger. Prefer one
Chat Pro parent for independent level-5 supervision when Chat slots exist; in a
Work-only composition use a suitably scoped Work reviewer or native child within
the requested budget. Other implementation lanes retain their level, normally 1.
The supervisor reviews mechanisms, contracts, progress and blockers, proposes
alternatives and returns findings. It does not silently acquire product writes
or become another global approval barrier. The chief connects accepted results
to the next work and preserves unaffected execution.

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
| Chat | Select Pro in the Chat composer | Latest available Astra, currently 6.2; ultra when supported and useful; task-specific lower effort may be chosen with a reason | Preserve the Chat surface's available setting; do not invent a Work speed |
| Work | Prefer latest available Sol, currently 6.2; medium normally, high for a justified difficult task | Sol normally, medium or lower when sufficient, high ceiling | Prefer Ultrafast when available and authorized; record actual selected control |
| Exceptional Work architecture | Astra only for a justified exceptional scoped assignment | Prefer Sol children within the Work effort ceiling | Standard, without acceleration |

An exact owner request takes precedence for its scope. Model, reasoning and
speed are separate fields. Re-read after changing a family: it can reset effort.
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
   lost conversation. Never reload a live response merely to recover a handle.
2. For a new assignment or generation that needs a fresh context, create one
   tab. Save the observed browser/tab binding and requested role before sending.
   Read the selected Chat/Work state and settings after each meaningful change.
   Re-identify controls from current accessibility text or a fresh screenshot;
   no persistent numeric UI indices, click counts or coordinates are selectors.
3. Prepare the exact task packet before Send. Include run/task/parent/episode,
   nonce, source revision, task objective, allowed writes, dependencies, intended
   result, light/full QA requirements, return locations, peers, integration owner,
   time window, archive destination and unresolved effects. A newly delegated
   child with no history needs those facts explicitly.
4. Record the dispatch attempt, insert the complete multiline packet, read the
   draft and intended tab, then Send once. Read the resulting permanent URL and
   the exact visible user message plus subsequent assistant activity. A click,
   tab title or loading spinner alone is not delivery or an ACK.
5. Require a bound ACK that reads the exact source revision and an input canary
   in the worker's actual Linux environment. Shared paths, equal usernames and
   an apparent common root do not prove shared bytes. If a worktree is absent,
   use the declared Git/artifact transfer with checksums; do not create a stale
   replacement or broaden path access. Linux already exposed by native tools
   needs no extra owner request to start.
6. Open product write ownership only after the task is acknowledged and its
   prerequisites and non-overlapping scopes are established. Prefer isolated
   Git worktrees with one integrator. If children share the parent's checkout,
   partition their write sets and retain the same ownership contract.

A child is identified by parent conversation, canonical child path and assignment
episode. A path like `/root/check` can exist in several parents. Preserve the
returned launch object and timestamps; a requested child count is not an observed
live count. Use that parent's supported list, message, follow-up and interruption
methods. A queued message is not proof of another turn. A parent finishing does
not prove its children or detached processes have stopped.

## Continue the active control loop

Use `agentos sessions status`, `poll`, `packet` and `history` to recover the
canonical state. The CLI produces decisions and guarded state transitions;
the chief performs browser, collaboration and host actions through the current
supported tools and then records their observed outcomes. A private JSON event
or self-reported ACK is not authentication or proof of semantic correctness.

While active, collect each bounded result, independently inspect the exact
artifact and useful checks, record accepted/partial/held, then assign the next
independent step. Keep result review local unless the goal, critical contract,
capacity or ownership changed. Read child status through its parent rather than
inferring activity from the age of a file. Use short waits that allow progress
updates and user steering. Do not leave the user waiting through an unbounded
polling shell process.

If Send or an external action returns uncertainly, retain the original attempt
and read back the same conversation or host operation. Check actual effects
before changing state. Do not resend under a new ID, replace the writer or clear
a STOP because a timeout elapsed. Scope the hold to the affected task/resource;
continue independent permitted work. A UI Stop ends that stream only; reconcile
children, file ownership and external processes separately.

This release does not install a background browser daemon or promise that an
ended ChatGPT turn will wake itself. The active chief carries the loop; saved
state and archives allow the next chief to resume. A separately requested future
schedule uses the environment's supported automation mechanism and its own
verified scope. Do not silently create an indefinite scheduled job.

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
or rotate into unnecessary work. Preserve the terminal journal and completion
receipt durably too: an archive captured before `finish` proves its checkpoint,
not the later finish event. A new objective uses a new run with a clear binding.

## Bounded live qualification

A December 2026 candidate exercise used three actual Chat Pro conversations and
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
