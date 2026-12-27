---
name: agentos-work
description: "Use for substantive Chat/Work tasks to delegate execution from the main agent, coordinate subagents, accept results and apply quiet mode with internal checks. Use for project development, new features, patches and continuation to load the owner's current AgentOS method and scoped development level. Also use for Crystal Microscope system maps, code/runtime/resource investigation and human-readable research provenance; workspace hygiene, temporary run resources, capacity planning, ENOSPC/EDQUOT and safe cleanup planning; temporary level-0 project diagnostics, inventory/dossier refresh and goal alignment; quantitative research, calculations and result validation; causal debugging; orchestrating browser Chat, Work and terminal Codex CLI sessions, native subagents, session handoff and durable development archives; installed Crystal AgentOS and Atlas runtime checks, host tasks, restoring project bindings, uncertain-operation reconciliation and checkpoints through existing authorized tools."
---

# AgentOS Work

For substantive development in one main Chat/Pro session with supported native
workers and a writable Linux workspace, use the [single-chat development
workflow](references/single-chat-development.md) by default. Keep an existing
project binding, working method and writer. The Chief manages the queue and
assigns the next ready item to an available native worker. New parent chats
are unnecessary for this workflow. Honor an explicitly selected execution route.

When supervising an outstanding branch, use the [branch return procedure](references/session-orchestration.md#read-and-decide-on-branch-returns) to track who reads and decides its result, including while the parent works on another task.

At handoff or resume, [reconcile the result](references/single-chat-development.md#reconcile-the-result) in the existing project records. This step also applies to external journals and shared test stands without changing the execution route.

For a Continuous Task Queue project, open the exact private project folder with
`agentos sessions project-packet --root FOLDER --project ID`. Read the
journal-proven next action and pending deliveries. Consult the shipped
`docs/CONTINUOUS_TASK_QUEUE.md` and `docs/CTQ_COURIER.md`. A native Astra
assignment requires observed Chat/Pro. Ordinary Chat works directly using the
assigned effort and the penultimate visible model. Host launch, restart and
recovery cannot select Astra.

### Bound verification to the outcome

For new bounded execution with a clear acceptance criterion, prefer Low on
the latest eligible model when supported and permitted. Preserve explicit
settings, required role profiles, risk floors and the development level.
Keep architecture and independent review explicit. Never change an active
model or claim a requested setting was applied without readback.

1. Name the user-visible outcome, critical failure and mandatory checks.
   Identify which decision the next check could change. Start with the
   smallest affected path and its relevant integration boundary.
2. Reuse verified passes for unchanged inputs while valid. Recheck affected
   dependents when inputs change. Keep required fresh, release, safety and
   user-requested checks. Do not re-save unchanged artifacts to refresh proof.
3. At a failure, use Crystal Microscope depth 5 on that question only.
   Find a discriminating counterexample, repair locally and check the affected
   path. If the same criterion still fails after one repair, review the
   mechanism or get an independent review before further edits. Carry this
   history across builds. Higher effort requires a concrete unresolved reason.
4. Reconcile an unknown effect without replay. Hold blocked work and continue
   independent work. When every criterion has current evidence, stop testing,
   deliver the result and perform required closeout. Do not add optional work.

Where available, use `python -m agent_os.investigation --verification-plan PLAN.json`
for multi-criterion decisions. Otherwise use the same rules in the current
journal. No new log or planner invocation is required for each small edit.

## Hourly architecture and blocked goals

The architect reviews the current board, observed results and affected documentation
hourly without a native Goal, then assigns the next work to direct report leads.
A lead supervises dispatchers and a dispatcher supervises executors. Keep independent
work moving through the existing roles. Follow the current runtime's
`docs/WORK_COORDINATION.md#hourly-architecture-review-and-blocked-goal-recovery`
and use `python -m agent_os.investigation --succession-plan REQUEST.json` to review
supplied observations. This command creates no schedule or worker.

For a blocked subordinate Goal, verify whether authorized independent work exists.
Preserve a user pause and reconcile unknown effects or writers first. Refresh the
handover and release the former writer before allowing a successor to write.
Give the successor a fresh active Goal retaining the original objective and remainder.
Verify its receipt and observed work before archiving the former session. Preserve
role identity and unresolved attempts. Repeated replacements under the same blockage
require review by the immediate supervisor. Review guidance grants no new authority.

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

## Release identity and method source

This is the release-managed portable Work skill shipped with AgentOS. Read
`agentos work identity` for the actual version, `build_id`, file list and
`content_digest`; its release manifest lives outside this source tree. Export an
explicit portable bundle with `agentos work bundle --output work.zip`.
The archive includes generated `BUILD.json`; that file is not a source member.
The release label alone is not a verified build or proof of current-session
adoption. Preserve a prior installed skill until its separately authorized
update; this source does not install, upgrade or restart personal sessions.
For AgentOS rollouts, a selected apply covers only that operation. For each
managed Codex context, check the ordinary launch environment and require
exit zero from `agentos --home USER integrate codex --require-coverage`
with its effective homes. Verify other declared contexts separately.
Read the actual shared method through `agentos workflow guidance --method
external-journal`, or its marked PROCESS section in the selected core. Keep the
saved development level/scope. Follow [external-journal.md](references/external-journal.md)
for the optional branch; a version/hash/ACK does not replace the method body.
For a retained run, use its frozen applicable Work/method source. Do not replace
that snapshot with a current reread on continuation. Managers pass the same
policy body and identity to assigned children, without coordinator credentials.

Use the selected project and an available authorized connection to its host.
Owner Hosts MCP, Remote Desktop Commander or the owner's existing transport may serve that route. This skills-only plugin adds
procedures and a runtime probe; it does not register a new MCP server, grant
permissions, replace the ChatGPT model, or install hooks.

## Read the applicable method and resume the check

For a defect, parse the complete JSON from
`agentos workflow guidance --method causal-debugging` with the saved level
and scope. For an assigned capsule use its own `foundation_guidance`.
In either object `g`, read full sections from that same response:

```python
p = g["reading"]["starts"] + [len(g["content"])]
i = g["reading"]["selected"]
print(g["content"][p[i]:p[i + 1]])  # one unit
# g["content"][p[i]:] contains the whole selected method.
```

Use each index in order for all required sections and read the accompanying
policy bodies. On older retained responses use the complete `content` and
its headings. A prefix, digest, build identity or MATERIALIZED status cannot
show what the worker did. Restore the open question and take the next check.
If the CLI is absent, use the same verified source revision. Core manuals are
external to Work, under `docs/` in that release or its installed resources.
For a published version use the matching `v<VERSION>` tag in the
[AgentOS source repository](https://github.com/crystalstrategysup-prog/agent-os).

Keep the task and scope. Distinguish a bad call (check the schema), an
uncertain operation (inspect the original ID and actual effect), a failed
product criterion and missing evidence. Preserve accepted results. Correct a
known mechanism or choose the smallest check that separates alternatives at
the first divergence. Hold conflicting actions on UNKNOWN. Another transport
cannot expand rights. Continue independent authorized work. Reconnect and
verify the fix in the original scenario. Update the existing record with the
new fact and next action, dependency, owner and resumption condition.

## Reviewing Codex work on a host

Use `agentos codex-evidence report` on the worker’s host and selected user home. Follow the returned ID with `show ID` to inspect the private source. For Codex outside managed launch paths, retain the local result and use `record --input FILE` to identify it as a declaration. Compare scoped results and unknowns as described in `resources/docs/CODEX_WORK_REPORTS.md`.

## Plan the next verifiable result

For every request identify the outcome, a feasible next action and the check.
A simple read needs one step and no intake. For compound work use the current
`project-planning` section in PROCESS (or `workflow guidance` → `planning.content`),
the existing project tree, accepted inputs and a check at each material join.
Use `agentos atlas plan PROJECT [--work WORK_ID]` for a registered Atlas tree.
Give Codex the original goal, selected work, accepted inputs, bounded write
scope, expected artifact and criterion. Use the ordinary product entry point;
return the actual integration result, evidence, remainder and next owner.
On continuation read the retained packet, including `work.planning.content`
when present. Carry one investigation's Microscope question and evidence
depth independently of the development level and the selected instrument scale.

## Delegate substantive work in every Chat and Work session

Keep the Chief and each session's main agent on context reading, planning,
delegation, monitoring, acceptance and communication. Delegate substantive
research, calculations, coding, document/artifact authoring, integration work
and execution checks to supported native workers or Codex CLI sessions on
the device where the project lives and runs. Only those executors develop the product, including
in a single Chat or Work session. A simple terminal Codex CLI assignment may run as
a leaf. Delegate independent work within a terminal task when useful. A native
leaf executor or reviewer does its
assigned work and returns evidence to its own parent; it need not spawn another
layer. A Chief helper may be a leaf. If native-child capability is unavailable,
select a Codex worker on the bound project host or record the exact gap. A Chief or browser
parent never implements the product itself, including during a delivery failure. Preserve the ordinary
read-only path without inventing project intake or another journal.

Use **quiet mode** by default. At session start give one brief notice in the
user's chat language, for example: «Тихий режим: работу выполняют субагенты;
внутренние проверки — автоматически, раз в 10 минут. Сообщу о завершении,
существенном блокере или решении, которое нужно от вас».
Use one ordinary interval of **10 minutes (600 seconds)** for every model,
tier and worker state unless the current owner has selected another interval.
Preserve scoped choices, earlier observations and inherited absolute deadlines.
An explicit owner interval takes priority, including **3** or **30 minutes**;
state its exact minutes and seconds instead of the automatic rule. Briefly
acknowledge an owner policy change. Routine checks stay silent and change no model, effort or speed.

Perform mandatory progress checks internally without periodic status prose.
Report completion, material blockers or requests for an owner decision promptly.
Worker returns, required receipts and internal progress records remain required.
A wait or generated notice does not prove message delivery. Disclose a real
continuation/delivery limit, retain an owned resume step and never promise an
unavailable background scheduler. Use
[session-orchestration.md](references/session-orchestration.md) for supported
policy fields and waits. Source/skill delivery does not prove adoption by
already-open sessions.

## Select and coordinate the requested sessions

At development entry, choose the external-journal mode once for the current
scope. Default to **NONE** and the existing local/project records; do not contact
or create an external journal when it is unnecessary. Select one only for
terminal Codex on another host when shared state is needed. Follow
[external-journal.md](references/external-journal.md) for selection, owner access
and continuation. Reuse its original journal and each reader's cursor on resume,
not a new journal for every command or chat. This optional service does not
replace the canonical run, durable intents or acceptance.

Treat «сессия» and «сессия чат» as browser Chat. Use browser Work only for
explicit Work or «Работа». Route «сессия Codex» and «сессия кодекса» to
terminal Codex CLI on the project's host. Use the host named by the owner, or
the saved project binding. Resolve hosts and launchers within the current owner's
own connection and project; another owner's host names are not defaults. If the project target
is missing or genuinely conflicting, ask which device holds it and save the
answer with the project. Reuse it after a Chief change. Use the current authorized
environment when it holds the project; a remote connection is needed only when
the target is elsewhere. Read its effective main host `AGENTS.override.md` when
applicable, otherwise `AGENTS.md`, and the routed knowledge. A special launcher
must be declared or explicitly routed there; absent an override, ordinary Codex
is valid. Verify the configured launcher and permissions. Retain the original job, thread and result in the
Chief's journal. Carry the requested count (such as 2, 3, 5 or 10) to the
terminal route. Start independent assignments promptly and resume saved
sessions by their original identities. For terminal Codex use the latest
available Sol at Standard speed. Native Astra requires observed Chat with Pro.
Use Fast or Ultrafast only on the owner's explicit instruction for that speed
and scope. Requests for fast startup or maximum parallelism select no speed tier.
Keep reasoning effort and the saved project development level independent.

For requests to start or continue terminal Codex sessions, launch several browser
sessions, develop "at maximum capacity", or recover a team after interruption, read
[session-orchestration.md](references/session-orchestration.md), then the exact
current installed `docs/CHATGPT_ORCHESTRATION.md` and `agentos sessions --help`.
Use native Linux, the explicitly selected cloud browser and native subagents
when exposed. Start the authorized work; no separate request to "enter Linux"
is needed when execution is already available.

Normalize one natural-language instruction into a concrete scoped plan. Respect
up to three Chat parents and, on explicit request, six Work parents, explicit counts, available
capacity and non-overlapping work. Counts include the supervisor. Prefer one
Chat at development level 5 for independent review; implementation stays at its
saved level, default 1. Preserve existing project writers and the common QA
stand. Read results, direct the next useful task and continue while the chief
is active. Do not stop merely because an agent returned or a phase completed.

Bind the current project roadmap to a finite execution plan before broad
dispatch. Prepare one successor while each executor works. Use rc2074 or later
`sessions next` and RESULT `continuation.actions`: when a worker releases its
writers, start its next independent assignment and review the returned result
in the same active loop. Keep the returned write scope reserved during review.
Dependent consumers become eligible when the result is accepted. After ACK,
require the bound GO and the worker's observed first activity. Preserve original uncertain operations, continue other lanes,
and save a concrete next action when the goal remains incomplete. Do not turn
an unavailable timer or a completed worker reply into a project-wide wait.

On rc2077 or later, give hired managers their bound `sessions submit-result`
route. Read `sessions inbox` on entry, after substantive work, before assigning
another task and while waiting. Handle pending returns before roadmap work they
could affect. Record each decision, reviewer, dependent holds, next owner and
action in the original run. Reuse and distribute independent work among the
three direct helpers. A helper with observed chat controls may deliver a
Chief-authorized packet to its assigned parent. Otherwise it prepares the exact
packet for the Chief. Start disjoint work on the released parent while the
prior result is under independent review. Read again for arrivals during
handling. Restore the cursor on reopen and reconcile uncertain original attempts.
To locate current project work, use `sessions project-work --root ROOT
--project PROJECT_ID`. Add `--scope TEXT` for a particular area. Inspect the
actual Chief URL, latest evidenced action and UTC alongside the declared phase.
The supervising Chief working directly with the owner can reassign the Chief
in the same run. When the incumbent is actually working, use the owner's
specific disposition or ask for it once. Preserve the original work, clocks
and unknown effects. Confirm the successor's source and activity separately.
On current rc2077 builds, read the relevant question or role in the installed
`sessions faq --role chief|helper|parent|native`. When a protective fallback
leaves an actionable issue, give it an owner and a next action in the same
journal. Keep ordinary progress in the work log.

Keep the current response active whenever you supervise other sessions or
native workers. This applies to the outer Starter, Chief, parents and helpers
with children. Check progress and correctness through each direct owner.
Set an absolute UTC next check from quiet mode: 600 seconds by default, or the owner's explicit fixed interval. Model and tier do not
select the cadence. Act on earlier
results and hard deadlines, continue eligible coordination, then read the
clock before waiting. If already
due, read the inbox or worker status immediately. Use bounded wait slices
against the same target. Prefer supported passive native wait or push delivery.
An unchanged `slice_elapsed` does not call for a new provider snapshot,
progress message or deadline; continue the existing wait. Longer cadence alone
does not prove fewer main-model resumptions. Retain an inherited absolute
deadline; if its original interval is unknown, do not substitute the configured
next-cycle default or infer a cadence from time remaining. A planned recovery
checkpoint follows its separately agreed resume procedure.

When monitoring another ChatGPT response, use the common external-observer
procedure in installed `docs/BROWSER_SURFACES.md` and the recovery events in
`CHATGPT_SESSIONS_CONTRACT.md`. Keep prior recovery authority separate from the
owner's notification preference. Compare two substantive checks of the same
response. Never reload a working page. Confirm a stall with two inspections more than
five minutes apart showing no progress in visible reasoning, tools or assigned
files. A UI limit leaves execution unknown. With existing authority, Stop and
wait about 60 seconds; if still generating Stop again and wait about 60 more.
With no result, open a new Chat on the same project, journal and checkpoint.
Retain possible original effects and writers; continue independent work.

On rc2076 new runs, freeze the complete owner task, permitted inputs and the
installed Chief method at intake. In the selected empty Chat/Pro session send
the exact generated first message once. Verify index zero, a distinct first
reply and the Chief's source adoption. The Chief controls exactly three own
direct native helpers: `roadmap_coord`, `contract_control` and
`evidence_acceptance`. Request `gpt-6.2-astra`, `ultra` reasoning and
`fork_turns=none` for all three. Give each its inputs and useful bounded work.
Read the actual handles and reports. Tie each report to a later Chief decision
or record its reasoned disposition and next owner. Reuse bound handles after a
reopen. At rotation deliver the successor's own first packet before single-writer
handoff; establish the three helpers in its new conversation. Follow the
journal's original protocol when resuming earlier runs.

Each hired Chat or Work parent supervises its own native workers and chooses
their effort for the task. Use GPT-6.2 Astra for a hired Chat's workers and
GPT-6.2 Sol for a hired Work parent's workers, prefer Low for bounded
Work when supported. Preserve required effort for planning and risk. Assign independent substantive work to those workers, receive their
artifacts back at their own parent, then return the parent's progress or
result to the Chief. The Chief's three assistants monitor hired parents;
requests about a hired parent's workers go through that parent. When A
returns and releases its writers, start disjoint prepared B while the Chief
acceptance assistant checks A. Preserve A's protected scope and outstanding
dependencies. Use the operational events in
[session-orchestration.md](references/session-orchestration.md).
Use Standard speed for new Work assignments. Apply Fast or Ultrafast only
when the owner explicitly selects that exact speed for the assignment. Check
the visible selection before new dispatch, including when a tab inherited its
settings. Work uses its supported Sol family.
Observe model, reasoning and speed separately. A missing child-speed control
stays UNKNOWN; the parent's speed is not proof. Keep requested, configured and
runtime-observed values distinct. A Pro UI label does not prove a hidden model.
Other environments and product-model roles retain their own scoped choice.

Keep exact run/task/parent/child identities, conversation URLs and uncertain
attempts. Begin handoff around minute 100 and drain by minute 120 for this
orchestration profile; resume and steering retain the original clock. Save a
verified archive and reconcile old writers before replacement. Retain the current
owner's separately selected checkpoint policy. The skill adds no provider API, permissions
or background scheduler; the active chief uses supported tools and the durable
state lets the next chief continue.

## Read the frozen work laws and initial orientation

On first engagement, consume the current **Solution integrity** work laws in
PROCESS and the complete `docs/WORK_ENVIRONMENT.md` introduction, or their
verified installed `resources/docs` bodies. The introduction explains the work
setting, practical task types, useful steps and acceptance. Reuse its current
revision; after context loss restore the goal, accepted results, saved level
and relevant parts instead of rereading everything at every small step.

Agents must not edit, shorten, override, weaken or repin these frozen texts or
their checks for a task. Only an explicit owner decision about changing them
permits a new revision; preserve the old one and keep proposals separate.
General improvement authority is not that permission. Current project facts,
versions and results remain editable in their normal owning records.

Apply the laws at every level. Preserve verified partial results, identify any
specific violated criterion and correct it before claiming acceptance. Do not
substitute a self-rating, ACK, checksum or test count for the user result.
The introduction does not override rights or platform instructions. Source,
installation, read text and observed application remain distinct.

## Apply solution integrity at every level

Treat a solution as a justified change that removes the established cause of a
discrepancy, preserves the original task's meaning and withstands a relevant check.
A desired output alone does not establish a solution. Apply the canonical
**Solution integrity** standard to development, research, calculations and
diagnosis at levels **1–5** and temporary diagnostic **0**; a level changes depth
and coverage, never the integrity of the task or conclusion.

Preserve the agreed task, justify the expected result and trace the material
source → input → transformation → output chain. Locate the last correct and first
incorrect state; test a proposed mechanism with an independent reference and a
relevant case that could disprove it. Preserve information timing and state
history. Distinguish observation, hypothesis, established mechanism, a result on
a checked sample and untested generalization; label temporary mitigation.

For new work without an observed malfunction, justify the intended result and
its meaningful chain instead of inventing a failure. Explicit stubs, hypotheses
and mitigations remain useful intermediate progress. At level 1, continue the
connected modular stand with useful debug and its error journal; do not turn
each helper edit into deep acceptance. Reuse the existing plan/check/journal,
without adding per-command forms or full reports. Read the full current laws and
sufficiency questions through the method-loading route below.

## Select the development level

Use levels **1–5**, default **1** for an unselected task. Preserve an existing
explicit level and its project, stage or module scope; a new session or this
updated default does not replace it. Accept a scoped change in ordinary language
and retain it in the existing task/context. For new work without a choice, start
at 1 instead of asking a blocking questionnaire. Explain the five choices when
the owner asks to select a level. Patches and continuation inherit the saved
choice. Take level behavior, debug and verification depth from canonical PROCESS.

For an unresolved issue, record the attempted level, evidence gap and next
required level. The issue owner can deepen that investigation under the
existing assignment. After the main work, return to each retained issue at
its recorded level. Crystal Microscope supports every available zoom at each
level. Escalate an unresolved critical level-5 finding to its owner.

A separately assigned reviewer may use level 5 while workers keep level 1.
This changes review depth, not ownership, authority or the whole project's mode.
Use the common connected stand, useful debug and error journal at level 1; deepen
selected risks and reconnect their results. Level is not a readiness percentage.

## Run temporary level 0 — project diagnostics

Use **0** for a bounded diagnostic pass over an existing project, retaining the
saved **1–5** level and scope underneath. Start when the owner asks, before
substantial work with material unknowns, or after a significant milestone when
the project model is stale or incomplete. Reuse a current diagnostic result and
inspect the relevant changes; do not restart a full audit for each patch or
session. The five persistent choices remain unchanged; the default for unselected work is **1**.

For a registered current task, read the installed help and use
`agentos project diagnose` with `start`, `status`, `finish` or `cancel`. Its compact
record belongs to the existing task state. Resume an active pass and its saved
return choice across sessions; never replace that choice with 0 or the default.
For an unregistered audit, preserve the same state in the existing context or
work journal without inventing registration or a parallel documentation matrix.

Load the actual current **Project diagnostics** and shared **Solution integrity**
bodies with `agentos workflow guidance --method project-diagnostics
--development-level PREVIOUS --development-scope SCOPE`, or read those marked
sections in verified current `docs/PROCESS.md`. This guidance lookup is effect
free; the ordinary level argument carries the saved return choice. Use the
current source fallback below if an older runtime lacks the method or lifecycle.

Build the current scoped dossier: goal and user outcome, inventory of modules
and services, material dependencies and contracts, documentation applicability,
observed state, gaps and the next justified steps. Check implementation against
the documents, not merely their presence. Use OpenAPI for applicable HTTP
interfaces; distinguish missing, stale, unknown and not applicable. Keep source,
installed state, runtime observations and user acceptance separate. Reuse the
existing dossier, plan and journal rather than producing a new full report for
every increment.

Finish when the current map, material gaps, remaining UNKNOWN and owned next
action are clear; diagnosis does not require fixing every finding. Finish or
cancel the pass, restore the retained level and scope (or the owner's explicit
new choice), and continue the next authorized step. Preserve unfinished findings
on cancellation. A diagnostic result grants no READY, deployment or other target
authority and does not waive safety boundaries.

## Own workspace resources through their lifetime

For substantive results and close/error/cancel/handoff, apply the actual
`foundation_guidance.workspace_hygiene.content`, the project-report context's
`workspace_hygiene.content`, or the assigned packet's
retained `work.workspace_hygiene.content`. Forward that same retained method to
workers; a new installation does not update a continuing run. The portable
[owning hygiene contract](references/WORKSPACE_HYGIENE.md) is an exact generated
delivery of `docs/WORKSPACE_HYGIENE.md`, included in this bundle's identity.
Use its current-topic and raw-output policy without creating a new report or
knowledge file for an ordinary question or unchanged result. No cleanup API,
background job or hosted-conversation deletion follows from loading this text.

At every development level, including diagnostic 0, use the applicable supplied
method first. For new work with no supplied method, load **Workspace hygiene**
from `agentos workflow guidance --method workspace-hygiene` or the marked current
PROCESS section. A continuing packet retains its original method; missing
historical guidance remains explicit instead of triggering an implicit upgrade.
Use the matching `docs/WORKSPACE_HYGIENE.md` contract or its portable delivery for
its implemented versus pending capabilities. Reuse the existing work journal:
one record per owned run root, with class, owner, real volume, remaining peak,
reproduction inputs, recovery dependencies and release condition.

Before heavy writes, inspect available bytes, inode and known quota limits on
the actual volume. Account for simultaneous outputs, final publication, rollback,
parallel writers and unconsumed reservations. A different directory is not a
different volume. At ENOSPC/EDQUOT stop new heavy writes there and investigate the
actual constraint; a separate `/tmp` also needs rights, quota, lifetime and, for
tmpfs, memory headroom. Preserve the previous accepted artifact when publishing
a new result. Do not attribute an entire volume's free-space change to a deletion
without supporting measurements.

Use `agentos project resource plan --input PATH|-` for bounded observation of
explicitly selected resources. Its public output uses opaque IDs, safe reasons
and UNKNOWN; path mapping remains private. This stage neither reserves capacity
nor deletes data. It is not a qualified writer fence or a cleanup permission.
Missing native apply/reserve support must stay explicit; do not emulate it by
blind recursive deletion. On an older runtime, follow the current source method
and existing qualified host tools within the same authority.

Before closing, record each owned run resource as removed by a qualified route,
accepted by its receiver with readback, or retained with reason, owner and review
date/event. Normal cleanup belongs in finally/error handling too; a refused next
operation does not cancel responsibility for resources already created. Do not
ask again for ordinary qualified cleanup already authorized within the task.
Unknown old data, active or uncertain writers, symlinks/mount ambiguity, rollback
copies and unresolved-operation evidence remain on HOLD. A name, age, shared UID,
missing PID file or expired lease alone is insufficient. Preserve independent
work, required recovery evidence and all host protections; do not add a document
bundle or full report for each temporary file.

## Load the relevant method at entry and resume

For a registered task, bind engineering `context build` to its exact root,
task ID and current revision using `development_source` from the installed
`docs/CONTEXT_BINDING.md`. This carries the saved level/scope into the goal and
guidance. Without a registered task, carry typed `goal.development`; do not leave
a known choice only in `known_answers`. Check the returned selection. Persist
an owner's scoped change through the existing task answers before using its new
revision. On an older CLI, carry the typed choice explicitly; do not fall back to
the default for a known selection or restart the owner's work.

For standalone research, calculations or result validation, consume the actual
**Solution integrity** body returned by
`agentos workflow guidance --method solution-integrity`, or that exact marked
section in verified current `docs/PROCESS.md`. This guidance lookup needs no
project intake or invented binding. Pass the saved `--development-level` and
`--development-scope` when invoking any guidance method; omitted arguments must
not replace a known choice.

For development or continuation, consume the actual current body returned by
`agentos workflow guidance` from the selected installed CLI, or that same
`foundation_guidance` body already materialized by the current workflow/context
result. Guidance includes **Solution integrity** before **Project development**;
`docs/PROCESS.md` is their single full source. Plan the complete current level,
establish a common runnable modular stand with connected parts, then recursively
deepen the selected module
or microprocess and reconnect its result. Simple implementations and explicit
stubs are valid stage results. Do not require every lowest-level detail before
the first working whole. Match checks to the selected level and stage, then
continue when the declared result is sufficient.

Prefer the selected local runtime or source. If only the owner's remote runtime
is available, use the existing authorized host route and explicit foundation
root below. If a command or method is unsupported, or its body omits the shared
standard, read the actual marked **Solution integrity** section and the selected
method directly from current `resources/docs/PROCESS.md` or verified source.
Confirm the intended sections are present. An absent section or an old runtime
returning the former causal default is a context gap; use current verified source
when available. Do not claim an unsupported CLI supplied the new method.
Updating this skill does not establish runtime installation or adoption by an
existing worker.
Do not install, upgrade or contact an unrelated host merely to satisfy a lookup.

For a concrete malfunction needing causal investigation, explicitly select
`agentos workflow guidance --method causal-debugging`, which includes the shared
standard, or read **Solution integrity** and **Causal debugging** in the same
verified PROCESS. Restore the original scenario, existing experiment journal,
invariant conditions, configuration and next useful experiment. Return
to the project plan after the scoped correction or mitigation is sufficient.
Ordinary development needs no invented malfunction or experiment journal.
Do not replay unchanged checks or treat a path, hash, receipt or acknowledgement
as observed behavior. Neither method grants access or waives target protections.

## Trace selected chains with Crystal Microscope

Use built-in Crystal Microscope where the selected AgentOS exposes it:
`agentos microscope status|validate|render|extract`. Ordinary engineering
guidance carries its verified descriptor; no separate skill installation or
profile collection is required. The portable `$crystal-microscope` skill remains
a compatible detailed-method route when useful or when the runtime lacks the
native commands. Use the instrument for a detailed system map, an unexplained result,
latency/CPU/memory question, comparison of mechanisms, or a research result whose
source and human interpretation need to be exposed. Load
`agentos workflow guidance --method crystal-microscope` with the retained level
and scope, or the verified current PROCESS section and the skill's method
reference. Keep structure, observed execution and measured cost distinct; include
asynchronous/data/ownership/wait/state edges rather than only a function tree.

The skill applies at every level. At level 1 retain the connected modular whole
and deepen material attention points as ×N; do not make every edit a complete
audit. ×N is an unbounded-as-needed sequence of visual branch magnifications,
not the evidence depth 1–5 or development level 1–5. Show the current overview,
selected enlarged branch, current bottleneck and time-stamped speed/progress
measures in chat. Search for excess complexity and choose evidence-backed removal,
replacement or retention; do not equate simplification with deleting guarantees.
It changes no saved level, launches no collector and grants no authority. Preserve
explicit restrictions on system changes and use bounded, owned observation
resources. Do not run random commands or probes: each action needs a concrete
question or authorized correction, expected observation, bounded effect and stop
condition. Reuse evidence and the existing journal. Dispatch only independent
useful work; pause work dependent on a confirmed blocker, continue independent
work, and release agents when no useful assignment remains. Never spend agent
limits on activity without a verifiable deliverable. For analysis, trace data
vintage and information availability; provide readable event/news details,
source and timestamps. A dot or internal ID alone does not explain a human-facing
result. Source, measurement, causal explanation, installation and observed
adoption remain separate. Read the full method once, then restore relevant
portions and update the existing journal.

## Use the common QA stand and reconsider stalled approaches

For builds, debug and verification, reuse the project's adapter and agreed
platform matrix through `agentos qa` in rc2072 or newer. Read its actual help
and current `docs/QA_STAND.md` (or verified installed resources). On an older
runtime use the existing stand and current source guidance; do not claim the
new command exists or install a runtime merely for a lookup. Keep private host
inputs, queues and evidence outside the immutable module.

Give the assigned agent the light profile for the current connected increment
and the full profile for its planned acceptance. Retain every agreed platform
and deferred obligation; an offline executor or a selected subset does not
reduce the product promise. Android build tooling, OS simulators, browser
viewports and physical devices provide different evidence. Keep the saved
development level and scope; light/full is not another development scale.

Read the stand's automatic approach review before repeating an unmet criterion.
Track the same meaningful result across builds, not only identical failures or
artifact hashes. Separate the user's goal, replaceable implementation, owning
source of a STOP and exact affected effect. Use the existing scenario plan to
compare a concrete alternative mechanism, prediction and exit condition; then
perform the authorized discriminating probe and reconnect its result. A list
of alternatives or another inspection inside the same assumption is insufficient.
Keep true protected/UNKNOWN operations intact and reconcile their original IDs;
continue independent permitted work. The review grants no authority and must
not become another blanket stop or per-command form.

## Restore the authorized task

1. Keep the user's original objective, current constraints, accepted evidence,
   selected host, current writer and exact operation IDs. Installing this plugin
   is not approval to publish or deploy the user's project.
2. Discover the existing Owner Hosts tools and call `hosts_list` before host
   execution. Read the selected host's rules. Use its existing account and
   transport; preserve leases, OS permissions, credentials and active workers.
3. Read uncertain operations with `operation_get` using their original IDs.
   Preserve UNKNOWN; never replay an effect under another ID. Read terminal
   receipts instead of executing completed operations again.
4. Before same-target writes, read actual ownership/lock records and check
   conflicting activity. A dated board or this plugin does not establish
   exclusivity or production authority.

## Verify and use the installed runtime

For an installed-runtime check, read [runtime.md](references/runtime.md). Execute
`scripts/probe_runtime.py --foundation EXPLICIT_PATH --expect-version VERSION`
on the selected host. For a remote host, read the script bytes and send them
through the existing host tool, with a unique operation ID and bounded timeout.
Do not deploy a server or background worker for this probe.

The probe reads release identity, distribution metadata and entrypoint hashes;
it invokes only `agentos --version`, `agentos atlas profile --kind audit` and
`atlasctl --help`. Inspect actual exits and the selected audit profile.
Record script SHA and host receipt. Do not infer that an existing Python worker
loaded the newly selected release.

For further commands, read the installed version's help, selected project's
instructions and affected contracts. Use validated argument arrays. Do not add
an arbitrary shell gateway to this plugin.

## Continue through the existing project binding

Read the selected source's AgentOS/Atlas routing instructions and relevant
source policy. Check Atlas only in the known project root and its explicitly
declared registry/custom location; do not scan unrelated roots or accounts.

For a registered project, use its current writer, assigned leaf work and native
start/packet/progress method. Restore objective, criteria, contracts, evidence
and next action. Do not bootstrap a second matrix or reopen accepted work.
An unreadable or inconsistent binding is UNKNOWN, not absence.

Read-only questions, audits and discovery need no Atlas initialization.
For changes, follow the installed Atlas instructions for a missing binding and
the user's existing scoped choice. Never initialize Atlas or rewrite records
merely to make a check pass. Source instructions do not grant deployment,
database, credentials, production or external-send authority.

## Advance and checkpoint

Have the assigned leaf execute the next substantive authorized step; a main
agent coordinates and accepts its result. Preserve independent work and one
writer. Reuse unchanged evidence; repeat a check only for a changed input, new
defect, freshness requirement or mandatory gate. Keep source tests, synthetic
browser evidence, installed state and real user acceptance distinct.

Use the current owner's explicit checkpoint or rotation policy when supplied;
this public skill asserts no private suspension or earlier order. Save a
checkpoint at substantive milestones, before
handoff or when requested: actual results, precise paths and SHA-256,
operation IDs/outcomes, remaining UNKNOWN, current writer, permitted next
action and exact missing decision. Report only what evidence establishes.
