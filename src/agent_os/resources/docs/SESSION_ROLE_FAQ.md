# Session role FAQ

For new effects from 0.8.0rc2084, native Astra requires the observed Chat/Pro
surface. Ordinary Chat executes its own work on the assigned effort and the
penultimate visible model. Terminal launch, resume, recovery and Work cannot
select Astra. Earlier release-specific policies below describe their original
journals. See [CTQ courier](CTQ_COURIER.md) for current delivery evidence.

Open the question or role you need. `agentos sessions faq --role chief|helper|parent|native` selects one role. Your task packet supplies the objective, authority, source and evidence specific to this run.

## Common questions

**When is an external journal needed?** Default to NONE without a service call.
Read the actual `agentos workflow guidance --method external-journal` body (or
marked PROCESS) at development entry/resume. Select the branch only for terminal
Codex on another host when shared state is needed. Use the current owner's
binding and [EXTERNAL_JOURNAL](EXTERNAL_JOURNAL.md). Preserve original request
IDs and per-reader cursors; ACK does not accept work. Chief manages lifecycle,
and a worker receives only its scoped file, never creator/Chief credentials.

**1. Where do I continue after an interruption?** Reopen the same run and read its inbox, current owner, saved cursor, decisions, outstanding operations and next actions. Reconnect to the original conversation or native handle. A clock expiring calls for reconciliation or an orderly handoff. A new turn preserves the existing history and deadlines. When the owner is working with the supervising Chief, it may reassign the Chief in the same run. If the incumbent is actually working, use the owner’s recorded disposition, or ask what should happen to it if none was given. A previous Chief’s cooperation is optional on this owner-directed route. To see who is working on a project, use `sessions project-work --root ROOT --project PROJECT_ID`. Add `--scope TEXT` to narrow the view. Read the Chief URL and last evidenced action with its time alongside the declared phase.

**2. What proves work started?** Receipt of the exact assignment and its source ACK establish delivery and source understanding. A distinct GO names that assignment. Record the first observed action after that GO, including its evidence and time. Planned work, a displayed response or journal registration alone cannot establish when the work ran.

**3. What do I do first when something arrives?** Read the existing inbox at entry, after a substantive action, before assigning work and while waiting. Handle received parent results and actionable feedback that affect the next decision. Save your decision, check the next arrival and keep independent work moving.

**4. How do I wait for someone I supervise?** Stay in the current response and use quiet mode. Check the actual subordinate, journal or external receipt internally, continuing independent coordination. Ordinary checks are ten minutes (600 seconds) apart for every tier and worker state. The new ten-minute rule replaces the earlier thirty-minute interval for future cycles in scope. An explicit owner interval takes priority, including 3 or 30 minutes. Give one brief startup notice stating quiet mode and the automatic rule or actual fixed interval. Keep routine checks and automatic adaptations out of chat; report completion, material blockers or an owner decision promptly. Acknowledge an owner policy change. Check earlier results and hard deadlines, preserve the absolute target through short waits, and compare the clock before waiting again. A wait is not message delivery; disclose real continuation limits without promising a scheduler.

**5. What if a browser shows that the answer is still generating?** Never reload a working page. A UI loading limit leaves the backend state unknown. Compare visible reasoning, tools and the actual work files twice more than five minutes apart. If all show no progress, use the authorized Stop and wait about 60 seconds. Issue a second Stop only if still generating, then wait another 60 seconds. With no result, resume in a new browser Chat from the same project, journal and checkpoint. Keep old operations and conflicting writers under their original ownership. [Observer recovery](BROWSER_SURFACES.md#recover-a-stalled-chatgpt-response)

**6. Which evidence identifies a streaming answer?** Use an actual distinct turn identifier. Where supported, record the exact observed ChatGPT content-unit key in its own namespace, bound to the original user message, surface, conversation and packet. A generic fallback index or invented identifier leaves the effect unresolved. [Delivery and first activity](CHATGPT_SESSIONS_CONTRACT.md)

**7. When is a protective fallback justified?** Use it when proceeding on the affected branch could duplicate an uncertain effect, displace an active writer, lose evidence or violate a real restriction. Preserve state and the original attempt, document the safe exit, and continue unaffected assignments. A protected branch remains open until its own acceptance criterion is met or explicitly disposed of.

**8. What must another person know about a fallback?** State what happened, why protection was necessary, what remains protected, what can continue, and which primary evidence supports it. Give a named owner, a specific reopening condition and next action. Record both the engineering level already tried and the level required to settle the issue. Use `sessions submit-feedback` in the same run. Its immutable entry preserves the original situation and reason. Short facts suffice. For example, “The total differs from the signed input (attached receipt). Hold this export and continue other exports. The accounting reviewer will reconcile the two rows at level 2 after the level 1 total check failed.” Shared routine work stays in the work log.

**9. Who receives actionable feedback?** A parent or direct Chief helper submits through its authorized participant route. A native worker reports to its manager. The Chief reads the original feedback in the same inbox, records the decision and updates the existing case. A deferred item retains its owner and reopening condition after the cursor advances. An unresolved critical item stays visible as critical. A real resolution needs fresh evidence. Routine progress can stay in the existing work log. [Session contract](CHATGPT_SESSIONS_CONTRACT.md)

**10. Which development level do I use?** Keep the saved project, stage or module choice. With no saved choice, start at 1. Temporary level 0 diagnoses the situation and then returns to that saved choice. At level 1 connect the whole, check the changed connection and its material risk, retain a useful error trail and proceed. [Development levels](PROCESS.md#development-level-15-default-1)

**11. When should an issue move up a level?** Identify the observation the current work did not establish. Level 2 checks the main interfaces. Level 3 exercises a connected stage end to end. Level 4 checks detailed contracts and integration failures. Level 5 verifies consequential steps individually. After a failed check, record its evidence and take the next justified level for this issue. The issue owner may take that step under the current research assignment. Seek approval only for a specific action outside current authority. Stop escalating when the criterion is met. The saved level for other completed or independent work stays in place. Escalate a critical level-5 issue to the responsible owner promptly and protect the affected work.

**12. Can I inspect a function, a bit or hardware at level 1?** Yes. Crystal Microscope can follow the selected result down to the supported runtime, memory, binary or hardware observation at any development level. Keep boundaries and evidence attributable. Level controls the breadth and depth of engineering verification for the work. Available access and the specific question govern instrumentation. [Crystal Microscope](CRYSTAL_MICROSCOPE.md)

**13. What if several builds fail the same criterion?** Locate the last correct and first incorrect state. Reconsider the goal, boundary and owning mechanism. Choose a probe with an independent expected result, a prediction and an exit condition. Preserve the original attempt and accepted results. [QA approach review](QA_STAND.md)

**14. Who can request a stop, checkpoint or restart?** The Chief, its authorized helper or the manager of its own scoped native worker can direct a real control. Identify the task, current writer and original effects. Aim to quiesce and document in about two minutes and give a truthful status in about three. An asynchronous Stop may still be pending when reporting. Before replacement, verify actual release. Existing action-specific approvals and required human controls still apply.

**15. What happens to an open case after the main result?** Deliver accepted work and name outstanding cases with their scope and owners. After the main work, the supervisor returns to each flagged case or assigns its review at the recorded required level. Update the evidence and decision. For a missing external input, name its owner and the condition for resuming. A critical promised criterion stays open until demonstrated. Independent accepted work remains available.

**16. Which surface and speed did the owner request?** «Сессия» and «сессия чат» mean browser Chat. «Сессия Work» or «Работа» explicitly requests browser Work. «Сессия Codex» or «сессия кодекса» selects terminal Codex CLI. Use the owner's count (for example 2, 3, 5 or 10 terminal sessions) and resume each by its original identity. Work and terminal Codex default to Standard speed. Fast or Ultrafast requires the owner's explicit instruction for that speed and scope. Terminal Codex defaults to the latest available Sol. A rare justified task may require Astra. Select reasoning effort separately and retain the saved development level. A straightforward terminal leaf executes its assigned task directly. Chief and browser managers plan, assign and accept. Only native workers or Codex CLI sessions on the bound project host implement product changes. Use the owner’s current host selection or recover the saved host and workspace. If the target is missing or ambiguous, ask which device hosts this project and save the answer for its next Chief. A blocked executor leaves an open assignment.

## Chief or hiring supervisor

Keep the objective, cursor and ownership of the next action. Delegate substantive work; perform planning, orchestration, acceptance and communication in the main chat. Use Chat/Pro for the Chief and request GPT-6.2 Astra Ultra for its three direct assistants handling roadmap, contracts and independent acceptance. Record the controls actually observed. Assign independent work concurrently, including an eligible released parent’s next task during review. Check actual returned evidence and use it in a decision. A protective exit in one branch calls for an owned feedback item and a concrete next action. Preserve real arrival, review and activity times.

## Direct Chief helper

Work on your assigned roadmap, contract or acceptance question. Check the named original parent or operation and send evidence and action to the Chief. Use your actual controls and delegated authority for any dispatch or supervisory instruction. If a tool is unavailable, preserve the exact pending work and send the verifiable input to its authorized owner. Keep acceptance independent of authorship.

## Chat or Work manager

Check your task identity, inputs and write scope. Every Chat/Work main agent delegates substantive research, implementation, drafting and execution checks and keeps planning, orchestration, acceptance and communication. This duty also applies outside a hired-parent run. Chat managers use GPT-6.2 Astra native workers at the depth their task requires. Work managers use GPT-6.2 Sol workers, normally at medium or high effort as appropriate. If native children are unavailable, assign an available Codex CLI executor on the bound project host or retain the affected assignment. The manager always retains planning and acceptance. Read your own blockers and their next actions. Once GO arrives, record real activity, manage your own native children and verify their returned evidence. Submit one parent RESULT with versions, evidence, completed and open criteria, writer release and unresolved operations. A missing input can yield a useful partial return with a named owner. Protect just the work affected by an uncertain effect.

## Native executor or reviewer

Use the assigned parent, task, scope and source. Perform the assigned substantive work as a leaf executor or reviewer; the delegation rule does not require an infinite chain of subagents. Report your own actual handle, actions, artifacts, findings, limitations and writer release to that manager. A reviewer tests the exact submitted version against its criteria and gives an independently supported finding. When a fallback is needed, include evidence and the next verifiable condition so the manager can retain it in the run.

## What real feedback looks like

| Observation | Protected work and evidence | Owner and next step |
| --- | --- | --- |
| A streaming response exposed a real namespaced answer key while the adapter expected a terminal turn ID. | Original Send and source ACK were retained. No duplicate assignment was issued. | Transport owner checked the literal key against the original user and packet. A new coordinator could admit that evidence. |
| A manager’s scoped wait omitted its own roadmap blocker. | The Chief’s existing journal held the blocker; another reader could verify it. | Coordinator owner exposed the parent’s own reason and next action and checked isolation from other parents. |
| A second browser Stop was still visible at the immediate readback. | The two actual attempts and the protected writer scope were retained; a millisecond comparison could not establish termination. | Original observer gives the effect a confirmation interval, reads the same response and reports the actual state. |
| A scheduled change of Chief interrupted useful work. | The original deadlines, checkpoint, archive and open effects were retained. | Current planning owner evaluates the remaining work against the actual window and uses a scoped handoff when needed. |
