# Develop in one main Chat with native workers

Use this workflow when the owner requests substantive development in the current main Chat/Pro session, native workers are available, and its Linux workspace is writable. This includes a request to develop with AgentOS and available Astra workers without a second browser parent. Honor an explicit different execution route. An existing project keeps its bound source, writer, roadmap and session protocol. Use an already selected CTQ or Atlas plan through that binding. A simple question needs no working directory.

## Bind the workspace and workers

Read the current project entry, owner goal, specification, roadmap and latest handoff before writing. If the project already has an active queue or log, use it at its original location. A remote project keeps its source and deployment rights on its bound host. A Linux working directory may hold a permitted source snapshot, a link to the owning revision and worker returns. It does not transfer a remote writer lease.

Inspect the main session's actual native controls and roster. Retain stable role labels and the actual handles returned by the provider. For a requested Astra, check that the observed Chat/Pro surface offers that selection and use the requested settings it supports. A “6.0” label, a folder name or a launch request alone proves neither the worker's model nor its effective settings. Record a missing capability for the affected work. Follow the authorized fallback or continue other eligible work. Preserve the owner's worker count and routing constraints.

For a fresh stream, choose one private Linux directory with a lifetime suitable for the task. Use ordinary file tools. This is a suggested layout. Existing project names and formats take precedence.

| Location | Contents and writer |
|---|---|
| `PROJECT.md` | Owner goal, acceptance criteria, project/source binding, specification and roadmap locations, integration writer. Link to existing documents. |
| `queue.json` and `WORKLOG.md` | Chief’s ordered work IDs, dependencies, owners, status and next action. Record material decisions and the evidence that changed them. A single existing work file may serve both purposes. |
| `source/` and `integration/` | Shared baseline reference or authorized checkout, and the integration area. Reuse the same checkout when it already serves both. Assign one writer per shared output and retain existing leases. |
| `agents/<role>/tasks/<id>/` | Give the worker its own task location. Save its actual return and the independent review here, or link their existing locations. Keep the task ID stable when it changes hands. |

Keep only one authoritative copy of the goal, specification and roadmap. Record the actual source version, worker handle and return location with the task. Local files suffice. The optional external journal defaults to NONE and has its own cross-host selection rule. Preserve the necessary handoff before temporary Linux storage expires. Apply the existing workspace hygiene method to temporary outputs and shared knowledge.

## Run the loop in the active parent

1. **Assign.** Select the first ready authorized item. Give a free worker the goal, current input/version, criterion, permitted files or effects, dependencies and return path in `TASK.md` or the existing task record. Reuse its confirmed idle/completed handle with the supported follow-up control. Contact a running worker on its original handle; do not start a duplicate. Spawn a worker only when the job needs an additional available role and the project permits it.
2. **Observe.** Use the actual native control, then check the first meaningful read, tool result or changed artifact in the assigned scope. For implementation, record the first observed change when it occurs. Keep local intent, delivery, acknowledgment and observed work distinct. If an attempt has an unknown outcome, reconcile its original operation and effects before resending.
3. **Integrate and review.** Sequence dependent changes and overlapping writers. Disjoint source work and independent QA may run in parallel. The worker returns its exact revision or file hashes, actual checks, limitations and release of the write scope in `RESULT.md` or its equivalent. A different reviewer checks those same bytes against the criterion and records findings in `REVIEW.md` or the existing review record. Chief integrates the decision. The scoped integration worker performs any product edits.
4. **Continue.** Accept the verified result or return one precise repair. Update the current roadmap and queue; change the specification when the requirement changes. Assign the next eligible job in the same active turn. Reuse an appropriate free handle. A released worker can start independent work while its previous result is reviewed. Keep dependent consumers waiting until their input is accepted. Continue to the owner's completion criteria or a specific blocker with a named next owner, action and resumption condition. A checkpoint preserves this state after interruption. Waking a closed chat needs an available transport.

For outstanding work, follow the [branch return procedure](session-orchestration.md#read-and-decide-on-branch-returns) on each original handle.

For example, A produces a versioned interface and B implements its consumer. Save A's assignment for its named worker. While A runs, an independent reviewer may prepare its fixture. Once A returns, record the exact artifact and check it from the reviewer's handle. After acceptance, make B ready, give its worker that specific interface version, and observe the first action. A reusable source hint belongs in the shared project knowledge; a successful intermediate test alone does not close the owner's goal.

## Check a shared example

The integrator compares the producer and consumer at the same step before an
expensive run. Use their normal inputs as soon as both are available. Rerun
when relevant inputs change. Return a failure to that same scenario. Record
which boundary is still simulated and who will check the real result.

This executable model compares an event stream with independent expectations.
It simulates both views and revocation. Substitute actual observations at the
same checkpoints for product verification. A duplicate at send 24 increases
the raw count only. Expecting 47 visible items there fails before a full run.

```python
def check_join(sent, expected):
    raw = 0
    visible = set()
    for raw, event in enumerate(sent, 1):
        visible.add(event)
        if raw in expected:
            actual = (len(visible), len(visible))
            if actual != expected[raw]:
                raise ValueError((raw, actual, expected[raw]))
    if raw != 48 or len(visible) != 47:
        raise ValueError("incomplete stream")
    return (0, len(visible))  # simulated revocation for the first view


events = [*range(1, 24), 23, *range(24, 48)]
views = {23: (23, 23), 24: (23, 23), 48: (47, 47)}
assert check_join(events, views) == (0, 47)
```

These counts leave final receipt and ordering open. Preserve the views even
if the receipt is missing. Inspect the original run and controller events.
For timing, correlate write, request and response IDs on comparable clocks.
A later server read cannot establish when the browser began the request.

## Reconcile the result

Carry forward the goal, criterion, checked revision and environment, new
evidence, UNKNOWN operation IDs, writer and next owner with a checkable action.
An ended session proves neither completion nor delivery. Retain the frozen
method until explicitly superseded for this scope. Preserve its prior revision.

Use this step at handoff, at a material change of status and on resume, with the existing project record or external journal. Keep the same writer, scope and task. No additional registry is required.

1. Compare the latest relevant journal event and its evidence with the actual claims in the roadmap and affected instructions. Match the revision, environment and user action. A newer filename alone cannot settle a disagreement.
2. In the existing record, distinguish local checks, test stand results, target installation and user acceptance. Link each supported claim to its evidence. Preserve earlier findings as history. Have the authorized writer update only affected documents and check the published text.
3. If evidence conflicts or an update needs another writer, hold only the affected claim. Record the discrepancy, remaining work, next owner and next action with its verification condition. Continue independent work. On return, check the original evidence before repeating any operation.

For a registered CLOSED task, use `agentos project verify-closeout --root ROOT --task TASK` to check its local result document. Compare any later journal events separately. An unregistered project can use the same comparison directly.

For example, a test stand displays a manually imported image. The latest scheduled run exported no image. Keep the display result, correct any claim of automatic delivery and assign the integration owner to verify the next scheduled export through the receiving client.
