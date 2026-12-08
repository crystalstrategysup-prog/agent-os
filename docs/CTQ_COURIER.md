# CTQ courier and owner report

The coordinator keeps the CTQ, addressed delivery intents, operation receipts
and review evidence in one existing private POSIX run journal. The CLI has no
built-in connection to the user's Chrome. The operator uses the supported
extension or selected cloud-browser adapter for the actual effect and records
the readback against its original operation. Journal data is private.

## Start or recover

1. In a new run bind the exact project and runtime target using the existing
   `sessions init` or `project_bind` event. Keep the run ID on continuation.
2. Apply `courier_bind` once. Supply `project_id`, the observed `profile` and
   `group`, `repository`, `source_revision`, lists of `inputs`, `authority`
   and `acceptance`, plus optional `project_url`, `decisions`,
   `courier_model` and `courier_speed`. A Mac courier's designated profile is
   GPT-6.1 Terra / Fast. Its actual selection needs an independent readback.
3. Use `agentos sessions project-packet --root DIR --project PROJECT`. More
   than one matching run requires its exact `--run ID`. The packet names the
   actual journal, current revision, objective, target, assignments, pending
   operations and next action. A missing journal/probe returns a concrete
   blocker. Keep work already issued through the existing run. The
   `--generation new` flag records the requested recovery view without
   creating external chats.

## Dispatch and reconciliation

Use `sessions apply --root DIR --run ID --input -` with a JSON object
containing `event_id`, `expected_revision`, `kind` and `data`. Preserve
the operation ID throughout reconciliation. An exact retry returns the
original receipt. Another event with the same ID and different bytes is refused.

| Event | Operator evidence and state |
|---|---|
| courier_tab | Observe logical role, number, permanent URL, mode, model, effort, time and evidence. Use the configured project URL. For ordinary Chat include the visible catalog in presentation order and assigned effort. Logical number 0 is the Chief. The expected left-to-right order ends in 0. Confirm the actual strip in the browser. |
| courier_queue | Record operation ID, assigned task ID, role, source event ID and exact text. The original source event and recipient must match. Busy destinations remain pending even when the event cursor advances. |
| courier_send | Record operation ID, exact text and method (`enter` or `button`). Act once on the true external intent receipt. Check the exact profile, tab and addressed conversation, fill the whole text and use the observed form's normal action. |
| courier_observe | Distinguish busy, rejected_size, pre_call_error, blocked, timeout and unknown. A new intent may follow confirmed absence. Following uncertain send, use its original `attempt_id`. For `message_observed` record the exact destination URL, distinct message reference, matching multiline text, evidence and optional call count. Ack, GO and observed start remain separate normal events. |
| courier_probe | Pin the assignment, saved courier cursor, observed message, ACK, worker publication and new courier cursor, in order, on the same task. Supply `step`, `source_event_id`, `source_revision`, `task_id` and evidence. The packet exposes the unfinished step until all six checks succeed. |
| courier_request_work | A free role can request fresh work once, with a reason. A new addressed delivery clears its request. |
| courier_pass | Record observed start and finish, roles checked, errors, optional skipped roles and delivery IDs. The view distinguishes unread coverage, pass interval and the last completed pass. |
| courier_pause / courier_resume | Stops or resumes courier sends. Existing worker processes, unknown sends, tasks and reviews retain their own states. |
| courier_tab_intent / courier_tab_readback | Inspect the actual owner/profile/group, select release, transfer or restore on the exact binding. For a confirmed receipt supply the same URL still open, observed binding, and evidence. A refused/unknown operation keeps its original identity. A known cause (extension loss, busy tab, stale binding, provider refusal or transient chat failure) belongs in the receipt. A new generation binds the next generation number and new permanent URL after verified release. |

`agentos sessions courier --root DIR --run RUN` exposes pending and
uncertain work separately. `courier-watch --passes N` scans the journal
in the foreground, wakes on a changed revision or after 30 seconds and returns
ready work immediately. The caller performs or reconciles the next permitted
effect and repeats while the assigned goal remains active. The process exit
stops this watcher. Its scan report is separate from a real Chrome pass.

For a result, `relay-result --task ATTEMPT` reads the published receipt
including evidence, artifact/revision, blockers and next action when supplied
by the worker. The ordinary-Chat form removes conversation URLs, including
within embedded evidence. A verified Pro role may carry its permanent URL as
an additional reference.

## Quantities and progress

Use `courier_estimate` with an item ID, points, reason and optional remaining
seconds. Preserve the first estimate. Record session observations through
`courier_usage` with role, model, effort, speed, input/cached/output tokens,
calls, duration and evidence. A separately supplied account-limit percentage
is an observed account value. Cached input is part of input.

```sh
agentos sessions summary --root DIR --run RUN --format text
agentos sessions summary --root DIR --run RUN --format json
agentos sessions summary --root DIR --run RUN --format html > summary.html
```

The report derives acceptance from the roadmap and normal task receipts. An
unestimated item makes a weighted forecast unknown. Standalone HTML uses the
same projection and requires no external resource.

```mermaid
flowchart TD
    Chief[Chief] --> Q[Per-role queues]
    Q --> FE[Frontend]
    Q --> BE[Backend]
    Q --> Data[Data]
    Q --> Infra[Infra]
    Q --> Integration[Integration]
    Q --> QA[QA]
    FE --> Results[Result journal]
    BE --> Results
    Data --> Results
    Infra --> Results
    Integration --> Results
    QA --> Results
    Results --> Review[Independent review]
    Review --> Decision{Chief decision}
    Decision -->|Accept| Summary[Owner summary]
    Decision -->|Rework| Q
```

## Binary rollback

Before migration retain the last rc2083 revision and its actual event ID. To
rehearse rollback use a **new** destination outside the live run folder.

```sh
agentos sessions rollback-export --root DIR --run RUN --base-revision N --base-event ORIGINAL_ID --output NEW_DIR
```

The export records the full canonical journal at the observed revision, a
frozen historical view, hashes, retained tail IDs and accepted task IDs. The
legacy reader can inspect the historical view. Its normal writer rejects the
non-file lock sentinel; leave that fence intact. Only the candidate reads all
new events. Resume through the original candidate journal and reconcile the
specific open effects before taking another action. New events after export
remain with the original writer. Neither historical view nor replay authorizes
delivery. The full newer journal is also retained as a recovery artifact.
