# Main coordinator knowledge and execution contract

For an assigned worker or reviewer, open [the native role](SESSION_ROLE_FAQ.md#native-executor-or-reviewer) when an operating question arises. A parent collecting its children can open [the manager role](SESSION_ROLE_FAQ.md#chat-or-work-manager).

Resolve the current source version from package metadata and the selected
release manifest. Historical version records do not establish target adoption.


Contract: `agentos.work-coordination/v1`, knowledge revision `1.3.3`.
The original stable contract was introduced in **0.7.1**. Its historical source
status does not describe the current release or any live installation.
This approved universal work-management contract governs the prepared public
source. The installed predecessor retains its own version. Source
rules never change model system instructions, start a scheduler, authorize a
new writer or alter actual target gates.
Its single index is `COORDINATOR_KNOWLEDGE_INDEX.json`; private display name and
preferences belong only in the external owner overlay.

## Hourly architecture review and blocked Goal recovery

An architect can review hourly without a native Goal. Read the current board revision, actual session activity and returned evidence, then update affected documentation and the next work queue. Give bounded assignments to direct report leads. The lead does the same for dispatchers and each dispatcher for executors. Keep available independent work moving when another task is blocked. A timer or acknowledgement alone does not prove this review occurred. This contract creates no timer.

Use `python -m agent_os.investigation --succession-plan REQUEST.json` for a local decision from supplied observations. The review cannot launch a session, change a Goal, acquire a write scope or establish live adoption. Verify current observations and target authority before acting on a decision.

When a direct report has a blocked Goal, first determine whether the original obstacle still prevents useful work. Preserve a user pause. Missing observations, a busy writer or uncertain effects require reconciliation before replacement. If independent authorized work is available, the immediate supervisor refreshes the role documentation and handover, quiesces the former session and reconciles its pending effects, then releases or transfers its write ownership through the supported route before allowing a successor to write. Preserve the permanent role identity, original goal, accepted results, remaining work and original uncertain attempts.

Launch the distinct successor through the current session-launch contract with a fresh active Goal, measurable acceptance and an explicit stop condition. Require recipient receipt and observed start on the assigned scope. Archive the former session only after checked handover. Keep its evidence readable and do not delete sessions or task history. Replacing a session must not replay an unknown operation or bypass a persistent external obstacle. A failed launch leaves the supervisor responsible for the pending role and the next recovery action.

### Hourly succession example

Save this supplied observation as `REQUEST.json`, then run the review command above. The architect's last review was one hour earlier. The lead can continue an independent task while a separate task waits on an external dependency. Session names are illustrative and grant no launch authority.

```json
{
  "schema": "agentos.succession/v1",
  "now": 7200,
  "architect_last_review": 3600,
  "roles": [
    {
      "id": "architecture",
      "kind": "architect",
      "parent": null,
      "session": "architecture-session",
      "goal": "none",
      "activity": "idle",
      "effects": "clear",
      "ready": [],
      "blocked": [],
      "blockage": null
    },
    {
      "id": "development",
      "kind": "lead",
      "parent": "architecture",
      "session": "development-old",
      "goal": "blocked",
      "activity": "idle",
      "effects": "clear",
      "ready": [
        "local-dialog"
      ],
      "blocked": [
        "external-release"
      ],
      "blockage": "release-window"
    }
  ]
}
```

## Outcome delivery

Start with the user-visible result and a run that could disprove readiness.
Use the current board. At each material change record the last useful attempt,
the first failing boundary, the next safe attempt and who owns it. Inspect
independent prerequisites together, including live dependencies, rights and
rollback. Request missing decisions early. A failure stops its dependent
effects. Continue disjoint work, then try the nearest integrated path again.
Track elapsed time to that attempt separately from actual execution and waits.

Choose leadership per component. Honor owner selections, fixed settings,
available capabilities and risk floors. These are roles, never automatic
switches or permission to launch. Reassess as the cost of an error changes.

- Standard. Low can lead and execute a well-defined task alone.
- Handoff. Ultra prepares architecture, interfaces, roadmap, owners, dependencies,
  acceptance and board. After an acknowledged transfer, a Low lead controls
  staffing, integration, debugging and checks. Release the architect from the
  daily loop. Return for final review after the working result and repairs.
- Critical. Keep the selected expert in control through delivery when explicitly
  chosen or justified by impact, poor reversibility, late detection or downstream
  dependencies. Prefer eligible Low workers for bounded assignments. A risky
  core does not determine the effort of every later consumer.

Give each assignment a goal, measurable outcome and stop condition before
execution. Reuse an appropriate active goal. Use native Goal where required,
available and authorized, otherwise the existing task or assignment. Preserve
paused and unrelated goals. At reassignment compare requested effort with the
worker's own current turn, including reused workers. Flag unknown or mismatched
effort before more work. Preserve existing results and reconcile active writers
before any replacement. Never silently change settings.

For a scheduled event, try the real handler with injected time and isolated
data when safe. Include an adjacent boundary and a duplicate when material.
Keep live scheduler evidence separate. After rehearsal use the next actual
receipt or log, continuing ready work without holding the team in a sleep loop.
Keep mandatory checks. For an extra repeat identify a changed input, unresolved
risk or a bounded reliability question with a stopping rule. Reuse fresh evidence
for unaffected paths. A critical path can warrant repeated checks.

When the deliverable is a reusable method, preserve the source, adjustable
parameters with units and limits, fixed rules, dependencies and reproduction
steps. Demonstrate a second materially different use of the same recipe without
copying its implementation. Compare both outputs with their references and
record changes, effort and remaining limits. For example, drive a light trail
from two different movements by varying its anchors, timing and falloff. Check
the silhouette in motion on both. One polished example leaves reuse unproved.
A one-off task requires no second example or extra architecture.

### Optional delivery planner

Run `python -m agent_os.investigation --delivery-plan PLAN.json` in the
installed environment. This is a read-only decision aid, never a launcher.
For a minimal example use this script to write PLAN.json.

```python
import json
from pathlib import Path
ids = ["recipe", "walk", "sprint", "midnight"]
criteria = [dict(id=k, input_key=str(i)*64, last_key="0"*64 if i == 0 else None,
                 outcome="PASS" if i == 0 else "NEW", fresh=True, failed_repairs=0)
            for i, k in enumerate(ids)]
lanes = {k: dict(requires=["recipe"] if k in ("walk", "sprint") else [],
                 event="rehearsable" if k == "midnight" else "none", worker=None)
         for k in ids}
lanes["walk"]["worker"] = dict(requested="low", observed="low", goal=True)
plan = dict(schema="agentos.delivery/v1", leadership="handoff", criteria=criteria,
            lanes=lanes, reuse=dict(recipe="recipe", first="walk", variant="sprint"))
Path("PLAN.json").write_text(json.dumps(plan), encoding="utf-8")
```

Expected candidates are walk, sprint and an isolated midnight rehearsal.
The recipe stays current. Replace example keys with real verification input
keys covering upstream revisions, artifacts, environment and contract. Use the
existing verification criteria format. A PASS on a live criterion must have
actual live evidence. Mark an unobserved event rehearsable, rehearsed or
live_only. Only the first proposes simulation. A rehearsal does not update a
live criterion to PASS. Use none for ordinary checks. Worker null means no
delegation. An assigned worker needs requested effort, observed effort or
null, and goal (boolean indicating a verified assignment goal). Leadership
is standard, handoff or critical during implementation. Set reuse to null
unless assessing a shared recipe and two different input keys. The two
variant lanes must directly depend on the recipe. The caller checks the
actual recipe identity, material differences, evidence and exclusive scopes.
Review all lanes for holds, unknown effects and mismatches. Candidates are
dependency-ready, not necessarily safe to execute concurrently. No output
certifies acceptance, access, speedup or an actual model switch.

## Current board evidence

Keep a stable title and one current build field on the existing board. On
dispatch, delivery, changed verification, blockage or release, the responsible
writer updates the affected row before reporting. Show the current owner,
next action, delivered build, last verified build and pending acceptance
separately. Keep older evidence in the journal. A board can legitimately show
a newer build than the one verified. A failed archive remains a separate open
delivery issue even when the build passes.

On return compare the board with the actual artifact and decision. Resolve
conflicting labels from evidence. If unresolved, mark the disputed fact
unknown and keep the next owner visible. Follow document review rules for
changed files and retain applicable checks. Do not rerun unrelated product
scenarios to correct a label.

Record a requested worker setting separately from actual execution. Use
evidence from that worker's own task turn after dispatch. A parent's setting,
inherited initial context, startup configuration or a role name cannot prove
the child's working effort. Keep it unknown if attribution is missing.
Compare workloads only with comparable inputs and outcomes. Count a lead
performing integration separately from delegated executors.

The local CLI can attach an advisory `board_review` to stage registration,
ready, gate, check and assessment. It reads the opening Markdown section of
the task stage. Use a field like `Current build: DEV2` or `**Сборка** DEV2`.
Two different build fields, or disagreement with a single DEV/RC number in
a Board or Доска title, trigger review. Without a field, a uniform final
table column such as `in DEV2` can suggest a conflict with the title.
Mixed deliveries, comparison titles and later history sections are outside
that inference. Silence gives no assurance of freshness. The advisory grants
no authority and changes no technical acceptance criterion.

## Adaptive staffing

The Chief owns staffing throughout the job. Use the current board even for a
small team. At entry, map architecture and roadmap sections to outcomes with
one owner, inputs, acceptance, dependencies and an exclusive write scope. One
specification can support several independent jobs. Several specifications
sharing a writer may yield only one. Missing interfaces need design first.

Reassess the affected branches at assignment, return, release, review, a
changed dependency or deadline, and a stall. Read the current revision once.
Use the Chief's capacity view where available, otherwise use the same rule
with the existing board and journal. No extra polling or duplicate report.

1. Keep a qualified successor ready for each busy worker when possible.
   Hand off released, independent work immediately while its predecessor is
   reviewed. Keep dependent consumers held until acceptance. Reconcile unknown
   sends, children and writers in place. Never stop other clear branches for
   one unresolved branch.
2. Compare independent waiting work, confirmed idle workers, the oldest
   release waiting for a decision, review arrivals vs decisions, and time
   spent waiting for integration. If two returns await review, or a decision
   misses its agreed deadline, check that queue first. Route evidence to
   qualified independent reviewers, separate integration from dispatch, or
   repair a shared contract. Do not add producers to a congested stage.
3. Reuse a matching free worker. Move an unstarted job from an overloaded
   queue when ownership and limits allow. If demand still exceeds capacity
   across two distinct work transitions and review keeps up, try one extra
   permitted slot. When confirmed idle capacity persists across two such
   transitions with no ready successor, stop refilling one surplus slot.
   Drain only after release, results, remaining obligations and handoff are
   secured. A reread is not a transition. Never close a chat on this signal.
4. Start with up to three direct execution streams as a planning hypothesis
   where permitted. Prefer existing authorized native workers. If the Chief
   cannot decide returns before another batch arrives, group independent
   branches under an authorized session lead with its own queue and acceptance
   boundary. Delegate roadmap upkeep, contract checks and evidence review
   within the actual profile. Keep fixed Chief helpers and the independent
   supervisor in their assigned roles. Count them against applicable limits.
   The Chief still owns cross-branch decisions and final acceptance. No implied
   wakeup, new session permission or model change.
5. Act in the same cycle within authority. Record only changed decisions on
   the board with revision, reason, owner, next trigger and effect. Compare
   accepted outcomes per comparable interval and oldest wait after the change.
   Reverse an ineffective trial safely. Keep unmeasured intervals unknown.

### Reading the staffing assessment

From rc2094, the unfiltered sessions next and poll responses on a running
roadmap expose `capacity` (agentos.capacity/v1). Existing versioned continuation
receipts include the same assessment when the projection is available. Use
the current revision before action. The projection changes no journal entries,
reservations, priorities, authority, sessions or provider settings.

- `reuse` and `independent_waiting` form a conservative subset using the
  existing scheduler, personal queue heads and case-insensitive path conflicts.
  This is a greedy estimate. Review `blocked` and `needs_qualification`
  separately. `unassigned_slots` are board openings. Only explicit IDLE
  observations appear in `idle_observations`. Refresh them before acting.
- REUSE takes existing opportunities. REDISTRIBUTE proposes one unstarted
  personal item via `move_candidate`. Recheck the destination, its queue
  limit, ownership and the revision through the ordinary move and claim route.
  CHECK_FIT asks for qualification. UNBLOCK asks for input or scope release.
- REVIEW and RELIEVE_REVIEW flag one or multiple pending decisions.
  `oldest_review_seconds` measures elapsed time since the oldest pending result,
  including periods without access. Recent result, acceptance and return counts
  use up to six lifecycle events of those kinds. They are signals, not rates.
- HOLD, RECOVER and RECONCILE protect pause, rotation and uncertain effects.
  MAINTAIN proposes no staffing change. CONSIDER_EXPANSION and
  CONSIDER_REDUCTION give a `trial_delta` of +1 or -1. The Chief checks
  persistence, approval, fixed profiles and the actual bottleneck before a
  trial. All other deltas are zero. No automatic scaling or background timer.

Example: A and B are ready in one queue, C needs A. Another qualified queue
is empty. Move B, keep A in place and leave C held. When both results arrive,
review A first to open C. If B needs rework, only its branch returns. A new
poll of the same revision cannot justify a larger team.

## Assessment

At development entry/resume read or reuse the actual **Optional external journal**
method from `agentos workflow guidance --method external-journal` or marked
PROCESS. Its [single operational contract](EXTERNAL_JOURNAL.md) governs the
selected cross-host terminal-Codex branch. Default NONE has no journal effects;
keep that scoped decision, original attempts and cursors in the existing work
context. Temporary shared state does not replace this contract's canonical
ownership, result review, acceptance or next-action records. Endpoint, credentials
and launcher belong to the selected owner/host, not the public method.

The portable Work skill is release-managed source. `agentos work identity`
reports version/build/file digest; `agentos work bundle --output work.zip`
explicitly exports it. Neither command proves that a running agent read the
method. Deliver the current body through the supported source packet and verify
its next permitted use separately; retain historical source snapshots.

The model is suitable for bounded projects with one accountable
coordination role and independently scoped execution. It needs durable state,
verified result acceptance and explicit resource limits. Merely asking an agent
to continue cannot guarantee that a session stays alive or wakes after a result.
Current AgentOS contains useful synchronous primitives, but no demonstrated
always-running main-coordinator loop. Architecture approval authorizes source preparation; deployment and live adoption remain separate.

The recommended adjustment is **local plan review after every result** and
**full replanning only after a material change**: goal/acceptance, critical path,
shared interfaces, available capacity, authority or significant risk. Constant
global rebuilding wastes context, creates checkpoint barriers and destabilizes
otherwise valid work. Record why each reassignment is necessary.

## ChatGPT Chat and Work execution

For browser-owned Chat/Work parents, follow
[CHATGPT_ORCHESTRATION](CHATGPT_ORCHESTRATION.md). The `agentos sessions`
commands hold the durable run, exact assignment episodes, guarded transitions,
operator decisions and verified archive references. The active chief executes
those decisions through the available browser and collaboration tools; the CLI
does not create an undocumented ChatGPT API or a persistent browser daemon.
Preserve provider identity, requested versus observed settings, parent-qualified
child IDs and one writer. Default unselected development is 1; an independently
scoped supervisor can use 5. Explicit counts include that supervisor.

### Delegate substantive work by default

The Chief and the main agent of every Chat or Work session are coordinators.
They read the task context, plan and assign work, inspect actual progress,
decide acceptance from returned evidence and communicate with the owner.
Assign substantive research, calculations, implementation, document drafting,
artifact production and execution checks to supported native workers or terminal
Codex CLI sessions on the device where the project lives and runs. Only these executors
develop the product. Chief and browser Chat/Work parents never implement a
product change themselves, even as a one-time fallback. They build the roadmap,
scope and distribute work, review evidence and accept or return each result. Assign source edits,
integration execution and verification to their respective scoped workers;
the main agent retains the integration and acceptance decisions.

A native leaf executor or reviewer performs its assigned substantive work and
returns the result to its own parent. A direct Chief helper may be such a leaf.
A straightforward terminal Codex CLI assignment can also be a leaf. It runs its scoped
work directly and returns its result and evidence. A terminal assignment with independent
work can use available subagents. Leaf work does not require another delegation layer. If a helper supervises
children, it applies the same direct-owner coordination duty to those children.
Missing native-child capability is an explicit gap: select an available,
authorized executor or retain an owned blocker. The supervisor continues with
other eligible coordination work. These source rules
create neither a provider capability nor new authority.

### Run the Chief decision cycle

For a new development stream in a single main Chat/Pro session with usable
native workers and Linux storage, use the AgentOS Work guide
`references/single-chat-development.md`. It provides a local layout and a
worked handoff for the active Chief. An existing project binding, owner-selected
route or frozen session protocol takes precedence. The portable guide ships in
the standard `agentos work bundle --output work.zip`.

For an outstanding branch, use the portable Work procedure
`references/session-orchestration.md#read-and-decide-on-branch-returns`. It covers
observed reads, scoped decisions and the next responsible actor across native
handles or a separately bound Chief, including while other work proceeds.

The default protocol-4 bootstrap uses `main-chat-chief/v2`. The Chief owns coordination and acceptance decisions. A delegated worker holds the scoped implementation assignment. Existing runs retain their original profile, source and journal. Clients can still select the exact v1 profile explicitly.

1. Read the current goal, roadmap, saved result cursor and outstanding operations. Reuse the confirmed owner and handle for the next independent, authorized task. Give the worker its source, write scope, return destination and acceptance criterion.
2. Check the first relevant action in the assigned scope. Keep message delivery, acknowledgement, observed activity and the returned artifact distinct. Verify an uncertain effect under its original operation ID before any retry.
3. Have a separate reviewer check the exact returned revision. Apply the result to the existing roadmap, update the specification when a requirement changes, and dispatch the next eligible item. Disjoint work can proceed while review is open. Record an unavailable input with the person who can supply it and the condition for resuming that branch.

The foreground wait can return early to an active caller. Continuing after that caller exits requires a supported, available dispatcher for that run. The bootstrap installs no hooks and reports no live model identity, provider permissions or completed work.

### Quiet mode and internal supervision

Quiet mode is the default for every Chief and Chat/Work main agent. Perform
mandatory internal checks of workers and relevant receipts; do not send periodic
status prose to the owner. The ordinary interval is **10 minutes (600 seconds)** for every model, tier and
recorded worker state. The owner's change from 30 minutes to 10 applies to
future checks in the specified scope. Keep completed checks, original event
times and inherited absolute deadlines. A later explicit scoped interval wins.
Earlier results, signals and hard deadlines still receive prompt attention.

An explicit owner interval takes priority over automatic selection: 3 minutes
or 30 minutes are both valid fixed choices within the runtime's bounds. Do not
change a model, effort or speed to choose the cadence. At session start give one
brief notice in the user's chat language, for example: «Тихий режим: работу
выполняют субагенты; внутренние проверки — автоматически, раз в 10 минут.
Сообщу о завершении, существенном блокере или решении, которое нужно от вас».
For a fixed interval, state its actual minutes and seconds instead of the
automatic rule. Briefly acknowledge the owner’s change of interval. Never promise chat updates at the internal check cadence.
Send completion, material blockers and requests for an owner decision promptly.
Worker returns, required receipts and durable internal progress remain required.

Use the existing run policy and [session wait contract](CHATGPT_SESSIONS_CONTRACT.md#chief-activation).
Keep one absolute next-check time through bounded wait slices and inspect an
earlier result or signal promptly. Prefer passive native wait or push delivery
when the actual surface supports it. An unchanged `slice_elapsed` resumes the
same deadline without fresh provider snapshots, progress prose or a new review.
An inherited deadline retains its original cycle. If the cycle's interval is
unknown, do not infer it from time remaining or announce the configured
next-cycle default as its cadence.
Local polling inside one CLI call is not main-chat polling; longer intervals
alone do not demonstrate fewer model resumptions or provider idle behavior.
A read-only wait is not notification delivery. Deliver required owner messages
through the actual current-chat capability and retain delivery evidence
separately. Disclose a real limit on continuation or after-turn delivery and
retain an owned resume step. Loading this policy starts no timer or background
scheduler, and source text does not establish live adoption.

## Terms and ownership

- **Agent / role**: the responsibility, decision rights and acceptance duty.
  `main-coordinator` is a role, independent of a display name or model identity.
- **Session**: an actual provider-owned conversation/execution context with a
  verified session/thread identifier, lifetime and supported I/O. A CLI workflow
  label, directory or instruction is not proof of a running provider session.
- **Subagent**: a delegated execution context created through a supported
  capability inside a session. Its parent session owns its scope, evidence and
  reporting. A separate worker session is not counted as a subagent.

There is one logical plan owner per workstream. A standby may read and verify
state; it cannot take over a live or unknown operation because a heartbeat aged.
Recovery needs exact ownership reconciliation, current authority and fencing
against a former writer. The display name does not authenticate an actor.

## Required nine-step operating order

1. **Analyze actual state.** Verify selected source/runtime, current docs,
   accepted indexed results, open work, ownership and available tools. Mark
   unknown/stale facts and observation times; do not preload every transcript.
2. **Agree the final goal and acceptance.** Use the latest authorized goal and
   measurable result criteria. Separate stage completion, independent review,
   deployment and whole-project acceptance. Do not invent a missing decision.
3. **Plan steps, dependencies and critical path.** Give each work item a stable
   ID, owner, input/output contract, required predecessors, acceptance, boundary
   and next safe action. Estimates are estimates; elapsed execution is measured
   separately. Detect dependency cycles and explicitly track integration work.
4. **Distribute independent parts rationally.** Assign bounded work to separate
   supported working sessions with explicit non-conflicting write/effect sets.
   Chat/Work main agents delegate substantive work within current instructions,
   permissions, available capability and budget; leaf executors do the work.
   Keep reviewers separate from authors where
   independent review is required. No replacement writer for unknown outcomes.
5. **Notify on partial and final results.** Each session supplies work/session
   identity, result kind, exact source/task/revision, indexed handoff ref,
   verified checks, unfinished scope, blocker and next recommendation. Preserve
   a stable notification/operation identity and a durable producer checkpoint.
   Notification submission, coordinator receipt and result acceptance are three
   distinct facts. The coordinator must verify provider evidence before receipt.
6. **Review every received result and choose the next action.** Read back the
   accepted handoff and relevant evidence, compare promised acceptance and
   current scope, record accepted/held/partial with reasons, then review the plan.
   Record the next work item/owner/action or a specific dependency/decision
   waiting state. Assignment is not proof of worker start or successful delivery.
   Reassign only when ownership and actual effects can be safely transferred.
7. **Collect coordinated checkpoints when full replanning is needed.** Request
   a versioned snapshot from every affected session, including in-flight/unknown
   effects and owned paths. Preserve independent safe execution and file
   ownership. A checkpoint request is not a global stop signal. Quiesce only a
   conflicting/in-flight effect or changed shared contract before its boundary
   changes; never pretend snapshots taken at different times are an atomic cut.
8. **Ask the owner only for an unavoidable decision or permission.** First use
   verified known facts, permitted recovery and already authorized alternatives.
   Escalate the exact missing business decision, authority, credential interaction
   or irreversible loss boundary with evidence and the smallest useful choice.
   Continue independent authorized work. No profile/plan bypasses confirmation.
9. **Keep indexed handoff and notification/action accounting.** Retain exact
   result refs, receiver acknowledgement, semantic review, plan revision and
   next-action assignment separately. Reconcile a missed notification through
   the supported provider read/receipt and explicitly selected stored result;
   do not infer failure from silence or resend an unknown operation blindly.
   Keep history and retry the same stable operation only after proven non-delivery.

### Match coordination to the development level

Use [Project development](PROCESS.md#project-development) for the scoped level,
internal-step record and transfer boundary. Carry the selected `development`
object in the existing task/goal when continuing or assigning work; a different
session does not change it. Review the declared connected increment at level 1,
not every helper as a separately delivered task. Existing required result
acceptance and protected effects retain their checks.

An optional owner-facing notice is not the required result-return channel.
Once the result is preserved, record an optional delivery failure/UNKNOWN under
its original identity and continue already authorized independent work. The
coordinator can review an accessible result and choose its next assignment
without waiting for that optional notice. Required acceptance still needs its
evidence; silence never authorizes a duplicate request to a busy or unknown
worker. Do not create a new polling service or replacement sender for this rule.

Reuse the accepted available base for small deltas; use a complete transfer
package when the recipient or recovery path requires one. Attribute elapsed
time only to observed events: implementation, checks, packaging/reporting,
coordination wait and access loss remain separate, with unknown portions explicit.
For delegation, retain the useful returned contribution and any measured wait
and integration cost. Do not equate a subagent count with effective parallelism.

Shared workspace capacity also constrains delegation. Follow
[workspace hygiene](WORKSPACE_HYGIENE.md): assign an owner and bounded run root,
account for simultaneous peaks and outstanding reservations on the same volume,
and return each run resource's disposition with the existing result record.
Disjoint directories do not provide independent free space. The current resource
plan observes metadata; it does not acquire a host-wide reservation or fence a
writer. Without such coordination, reduce concurrent heavy writes or use an
already qualified coordinator. Cleanup of owned run resources remains due after
a failure or refusal; unknown ownership and unresolved effects stay on HOLD.
Do not turn each file into another report or stop unrelated authorized work.

## Architecture qualifications

| Risk | Required qualification before adoption |
|---|---|
| One coordinator becomes a bottleneck or single failure point | Bound coordinator context; retain a small versioned plan/index and immutable result refs. Recover from durable state with one fenced owner. Do not launch an active-active replacement merely on timeout. |
| Lost, repeated or out-of-order notices | At-least-once delivery with stable IDs and idempotent receive/review. Separate transport receipt from semantic acceptance. Bind exact work/result revision; stale reports stay historical. Outbox/inbox or equivalent durable provider reconciliation must be proven. |
| Registry damage or incomplete state | Atomic revision/CAS, schema/hash validation, independent backup and restore probe. The accepted Library ROOT protects library acceptance, not an unimplemented global workboard. Unknown ownership/delivery remains blocked for that effect. |
| Unbounded parallelism | Constrain real session/subagent capacity, cost, CPU/network, reviewer and integration capacity. Use backpressure and bounded work slices. More executor labels do not prove useful throughput. |
| Disjoint paths still share effects | Include Git branch/ref, generated files, lockfiles, migrations, DB/domain state, deployment target, services, credentials, ports and shared API contracts in conflict analysis. Use isolated worktrees where applicable and an integration owner. Check actual target leases; a draft write-set is not a distributed lock. |
| Frequent results force full replanning | Perform a local dependency/acceptance update each time. Rebuild the global plan only at the material-change triggers above; checkpoint only the affected consistency boundary. |
| Apparent idle time leads to unsafe duplication | Measure actual last progress/check/result/provider event, freshness and declared expected wait. An open session/heartbeat is not business progress. Inspect a stall through supported reads, distinguish dependency wait from failure, and never expire unknown effects into a new writer. |

Required measures: planned/assigned work separately from verified starts,
received notifications, reviewed results, accepted criteria, completed/remaining
work, blocked work, elapsed check/run time, critical-path wait, queue age and
last meaningful progress. Count verified sessions and subagents separately from
declared actor labels. Unknown runtime counters stay unknown; arbitrary progress
percentages and a receipt-only ACK must not become completion statistics.

## Existing supported primitives and gaps

Installed0.5.5 supports explicit documentation-first lifecycle and bounded
profiles. It lacks the candidate continuation and indexed-library modules.
The historical0.7.0rc1 source candidate supplied:

- `project.close`/`verify_closeout` and mandatory accepted Library handoff;
  `project.checkpoint` records incomplete work and leaves other project roots
  untouched. Current source/check/evidence identity must still be verified.
- `Library.resolve`/`read_evidence`/search for the selected authorized result;
  current ACL and exact refs apply. Full/partial recovery remains explicit.
- `continuation.reconcile(home, root, task_id)` or CLI equivalent for an
  explicitly selected **CLOSED** opted-in stage, including a missed final signal.
  Reconciliation is idempotent; claim/begin-delivery record exact ownership and
  unknown delivery before provider I/O. Bound receipt APIs record actual evidence.
  ACK/RECEIVED mean receipt, not review passed, worker started or project finished.

These are synchronous operations. The new opt-in `work_coordination.Coordinator` is a synchronous local durable
ledger. `create` records the original goal/criteria, typed actor/session ownership,
bounded DAG and resource/path sets. `receive` reads the exact current accepted
Library ref and required bytes, then saves receipt separately from review.
`review` checks the original goal binding and read-back evidence, records semantic
judgment/reasons/remainder and owned next actions atomically. Empty remainder or
an absent next action without an evidenced user pause/specific unavoidable blocker
is refused. A blocker cannot suppress a ready independent part.

Completed children leave the parent OPEN. Only `verify_goal` can complete it,
using an accepted, byte-verified result for the exact original goal and all
original criteria, completed required children and no unknown admitted effect.
Each required child's completion must bind its latest notice to an accepted
semantic review of the exact current Library manifest and captured evidence.
A new current report clears the prior acceptance; a formerly completed child is
held until review. Completed reports also require review. Superseded notices
remain historical with an explicit successor, without fabricated review or
acceptance; they cannot roll current work back through delayed delivery/review.
Current unreviewed notices block parent closure. Supersession or retraction in
Library blocks closure even before notification arrival. An old action receipt
cannot supply acceptance of a newer result. Exact current receive/review retries
are idempotent; calls after parent completion refuse changes. Legacy completed
rows lacking explicit notice/review binding fail closed and require fresh
reconciliation; there is no automatic state migration. These checks observe
current local Library state, not a distributed atomic cut or guarantee against
later result changes after closure.
The responsible caller still verifies the real user/business outcome; a synthetic
result, label or provider receipt cannot certify an unobserved live outcome.

The ledger uses bounded immutable SHA snapshots and one conditional HEAD under a
kernel publication lock. Owner/revision conflicts refuse; duplicate result notices
and exact repeated reviews retain the same decision/action. `recover_notice`
reads the explicitly selected registered work's current indexed result, including
active partial handoffs; it does not scan sessions or relaunch a worker. This adds
partial-result receipt accounting alongside existing CLOSED-only continuation.
`checkpoint` preserves the local plan/ownership/effects and records checkpoint
recipients; actual requests/aggregation use the real provider, not this method.

`begin_action` persists UNKNOWN before a caller performs an external effect.
`record_outcome` requires hash-verified captured provider evidence bound to exact
action/operation/generation/nonce; it consumes event identities. Running, stopped
and unknown observations remain unknown effect outcomes. Only proven non-execution
permits a bounded retry with the same operation identity and a fresh generation.
No call executes the action. Trusted adapter provenance and actual target authority
remain separate; these local same-UID records are not remote authentication.

No background monitor, automatic provider inbox/outbox, worker launcher, global
DAG scheduler, ownership-transfer service or runtime-counter collector is supplied.
The ledger plans/reserves disjoint declared effects and checks bounded capacity,
but cannot infer hidden shared effects or authenticate a live session. Continuous
operation and automatic wakeup depend on actual platform support.

## Knowledge reading and adoption boundary

The generic index pins relative document paths, versions/statuses and hashes.
Consumers read the selected index and verify only relevant referenced bytes;
they do not duplicate rules in a private profile or infer that source preparation
means live adoption. An owner profile can carry a bounded role/index pointer and preferences
through `agentos.profile/v1`; exact inventory/selection guards still apply.

For a local root session the supported path is explicit `agentos resources`,
`profiles context`/project questionnaire, followed by file read and hash checks.
Profiles transport text; they do not dereference an index, inject new system
instructions or continuously run a coordinator. The candidate managed AGENTS/skills route to the one generic index. Applying
that bootstrap to a real client is separate: preserve owner content/overrides
and read back the effective routing in a fresh session before claiming adoption.
No current client files are rewritten during source preparation.

A voice session needs an actually connected tool/app capable of reading the
selected private profile/index and required result refs, plus authenticated
receive/action support. Local filesystem availability or a configured display
name does not prove this. The candidate persona gate consumes trusted interaction
signals and returns a response plan; it does not implement microphone detection,
knowledge loading or message delivery. Root and voice live use are NOT_VERIFIED.

Independent exact-source/package acceptance, any core release, live profile/routing
adoption and a real root/voice canary remain distinct future proofs. No install/publication
or owner instruction change is performed during preparation.

## Parent goal and reconnect recovery

The parent remains open until the original checked user result, regardless of
delegation, child completion, partial report, session exit or notification receipt.
Every result follows report → original-goal check → explicit remainder → next
owned action. A temporary unreviewed notice stays visibly owned by the coordinator.
An explicit user pause or evidenced inevitable blocker is recorded with scope and
continuation; independent authorized work continues unless the user paused it.

After reconnect, recover the exact goal/plan/checkpoint/assignments and inspect
actual provider sessions (running/stopped/completed), accepted results, source
changes and unknown effects before issuing commands. A cloud session may have
continued while the Mac executor was inaccessible. Client “connected”, admission
or a session title is not executor execution evidence. A tool response lost after
action is neither success nor confirmed non-execution. Read the operation/result
through supported provider/target probes; do not assume a new executor is needed.

The implemented local failure windows are: pre-action admission loss retains
UNKNOWN until a verified non-execution receipt; action-before-receipt loss blocks
repeat while actual effect is reconciled; notice-before-review loss retains an
unreviewed record; review/assignment commit-before-response loss recovers the same
atomic decision and assignment. Registry corruption refuses progress instead of
reconstructing guessed state. Exactly-once deploy/DB/message effects still require
the actual target's idempotency or verified reconciliation; this module cannot
guarantee network availability, session survival, notification wakeups or external
transactions. Tests simulate faults in disposable fixtures, never by disabling
the user's network or VPN.

## Compact handoff and session retention

A current handoff preserves goal, boundaries, decisions with reasons, exact
evidence/source/version, remaining work/blockers, ownership and next step. Use
Library START/ROOT/ROUTES as its three bounded entry files and selected immutable
refs; restore verified required assets in a fresh process/destination without
old chat, archived commands or permissions. The coordinator ledger has its own
small HEAD and selected hash snapshot; it is not another transcript archive.

Full sessions are not presumed permanent knowledge storage. Preserve necessary
compact indexed evidence/recovery first. Logical retraction retains history and
reclaims0 bytes. Physical session deletion remains a separate exact approved
operation with loss boundary, restore proof and apparent/allocated-space
measurement; this candidate implements no session cleanup API.

## Explicit completion and recovery

Follow [the completion contract](COMPLETION.md) for bounded continuation, current target scope, confirmed handoff and safe recovery. Turn completion leaves the project open until independent current evidence satisfies the original goal. Source implementation and documentary checks do not establish host adoption or publication. The local validation chain includes `python3 tools/verify_completion.py`; GitHub Actions remain unused.

## Native session return and retained responsibility

Use existing supported native tools for the selected conversation. Bind actual
session identity, original goal, acceptance, write/effect set, delegator, current
human authority and return destination before assignment. Instructions to a new
session do not automatically change already-running chats. Their adoption needs
a supported current message/context read and observed behavior. Do not create
another executor, timer or controller merely to satisfy this contract.

Every worker preserves a compact final and returns its result or blocker to its
delegator. Include work/session and result revision, evidence, actual checks and
limits, remaining criteria, next owner/action and any unknown effects/inputs.
Preserve this packet before sending and keep the native final as well. Current
human authorization must cover the exact message route; a received agent request
alone does not authorize messaging back. A caller acts as its actual sender,
never as a fabricated human. Existing permissions are reused within their scope.

### Atlas checkpoints while coordinating

For an Atlas-bound project, the current matrix writer records actual beginning
and delegation immediately, using the existing work ID, responsible actor and
observed dispatch outcome. `agentos atlas start` only restores context. With the
explicit writer profile, the typed `agentos atlas work` method pins current inputs,
commits one prepared matrix/document delta and publishes the view once; see
[Atlas](ATLAS.md) for the command and effect contract.

Before the first wait after new start/dispatch/progress/result/blocker facts,
publish them. During waiting, integrate available worker results and maintain
affected documents from real work while continuing independent authorized work.
Workers return their actual facts and prepared artifact changes within their
existing scope; the main writer updates the shared matrix. Repeated unchanged
observations create no new event or release. Recorded DOING does not establish
worker receipt, confirmed execution or fresh activity. Preserve UNKNOWN dispatch
outcomes and reconcile the original operation. Reuse the operation ID and exact
arguments after an uncertain local outcome. This method does not send a message,
author contract semantics, create a keeper or schedule another session.

| Observed fact | Next responsibility |
| --- | --- |
| Result prepared and final saved | Worker may return it only through the currently authorized route; preserve a stable operation identity. |
| Send attempted, recipient outcome unknown | Read/reconcile that exact operation. Do not send again because of silence or timeout. |
| Recipient receipt captured | Coordinator reads the result and evidence and reviews the original criteria. Receipt alone is not review. |
| Child semantic review recorded | Coordinator records accepted/partial/held, remaining original goal and next owned action, preserves a compact review record and continues the next authorized action. Its own final is prepared at the actual return/handoff boundary. This does not accept the original business goal. |
| Worker active/busy | Use a bounded supported wait and continue independent authorized work. Do not send redundant continuation. |
| Exact worker idle/completed, result absent | After supported readback and no uncertain input, one authorized request may ask for its existing result. A completed turn does not prove completed work. |
| Child blocked | Obtain its evidence and owned checkpoint; continue independent work and escalate only the material unresolved decision/effect. |
| State, input or effect unknown | Read the exact operation/session. Do not infer non-execution, replay input, or create a replacement writer. |
| Cancellation or authority revocation | Stop only covered work/effects and preserve a checkpoint. Independently authorized reporting may still return the result/blocker. |

The delegator remains accountable after assignment and after a final: wait for
the dependent result, inspect state, request the result when permitted, review
it, and return the reviewed result upstream. Never end orchestration with a
silently lost dependent executor. When a bounded observation/request budget is
exhausted, preserve an owned waiting/blocker checkpoint with exact state, last evidence,
remaining criteria, next owner and next safe step. This keeps the goal open; it
does not create an automatic wakeup or promise progress while a client is offline.
An active worker is still an owned dependency wait, not a proven failure or
material blocker merely because a wait budget ended. An explicit, verified
responsibility transfer is a separate operation.

For Codex native surfaces, `read_thread` obtains selected evidence,
`wait_threads` provides bounded progress/completion observations, and
`send_message_to_thread` uses an explicitly authorized existing recipient.
Use actual tool schemas/availability, not these names as proof of capability.
A send tool returning a thread ID proves submission only; readback or an actual
recipient reply is needed for receipt. Keep current cursors, back off unchanged
observations, and perform independent work between waits. Finite waiting is not
a scheduler. Do not recreate a user-disabled automation; a scoped choice does
not become a universal prohibition on future separately requested automations.

### Synchronous decision helper

`native_session_next_action(NativeSessionObservation(...), checked_at=...)`
returns a frozen `NativeSessionDecision` with action, next owner, reason and
the same work/session/evidence identity. It always retains delegator
responsibility, final preservation and original goal OPEN. It never mutates the
Coordinator, sends, launches, sleeps, authenticates a sender or grants authority.
Existing receive/review/verify_goal and completion fences retain their contracts.

The caller supplies current observation time/evidence, worker activity,
independent work/message authority, cancellation, unknown inputs/effects and
result stage (`absent`, `prepared`, `send_unknown`, `received`, `reviewed`).
Each non-absent stage requires a result ref; received/reviewed require a separate
receipt, and reviewed additionally requires a review ref. Prepared results
without a final ref return `save-final`, never a fresh-send recommendation.
References must concern the same work/session and result revision; the pure
helper checks shape/coherence, not the truth or authenticity of reference bodies.
Actual source/receipt validation stays with the trusted native caller and
existing result gate. No new durable schema or global state is introduced.

Observations older than five minutes or in the future permit only bounded
readback/checkpoint. The caller retains counters per assignment across turns:
at most two wait/read attempts and one result/checkpoint request before an owned
checkpoint. Record an attempted input as UNKNOWN before I/O; never reset the
counters merely on a new turn or final. Only actual new progress/assignment with
reconciled prior operations can establish a new bounded observation cycle.
`report-review` preserves the compact semantic review, remaining goal and next
owned action in the existing record. It does not require an owner-facing full
report or terminal final after every child result. Continue already authorized
work; prepare the final at the actual return/handoff boundary. A selected owner
presentation contract governs the corresponding report format without replacing
required result-return, review or acceptance records. This recommendation is not
permission to send a message.
Unknown worker inputs/effects block worker-directed requests, but do not prohibit
a distinct currently authorized report that accurately discloses that unknown.

Offline cases test complete→report, delegated→wait→review→report, blocked child,
missing reply, busy, UNKNOWN/no duplicate, cancellation/revocation and original
goal OPEN. Native submission, recipient reply, review and final are separate
live evidence; fixtures and generated instructions cannot prove universal chat
adoption, message delivery, persistence or the user's business result.

### Pending stop has priority over a report

Cancellation/revocation and result delivery are independent responsibilities.
The decision exposes `covered_work_state`: not_applicable, stop_required,
stop_unknown or stop_confirmed. A pending covered stop is the primary action,
even when an active worker has a prepared, received or reviewed result. The
optional distinct `report_action` retains an independently permitted report or
reconciliation step; it is never evidence that covered work stopped. Execute
only currently authorized effects through the existing native caller.

`stop_stage` is not_requested, requested_unknown or confirmed. An attempted stop
must be recorded as requested_unknown before I/O with `stop_ref` and
`stop_observed_at`; it returns bounded reconcile-stop, never another stop request.
Exhaustion preserves stop_unknown in an owned checkpoint. Confirmed requires
current evidence/time bound to the same work and control event. It removes the
pending-stop action without forcing the still-active reporting chat to stop
again. Report submission, receipt, final and review cannot fill these fields.

`control_observed_at` and `control_ref` may separately bind cancellation or
revocation when result/activity observation is older; otherwise the original
observation time/evidence is the conservative control default. Fresh control
still requires stopping with stale result data. Stale/future control permits
readback only and retains the unresolved stop state. A stop before the current
control event or outside the five-minute observation bound cannot confirm that
current stop. The caller verifies reference contents and exact target; these
immutable values are advisory and introduce no new state store or controller.
