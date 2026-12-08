# Continuous Task Queue

A personal queue belongs to a logical role within a project run. Its entries reference the ordinary roadmap. Claiming the next admissible entry creates a normal assignment episode. The dispatcher, packet, distinct user message, ACK, GO, first observed work, result inbox, independent review and acceptance keep their existing meanings.

## Start from the project folder

Read the project packet for the authorized root, project, run, current journal writer, assigned role, allowed source, inputs, criteria and next step. Use its bound private journal directory (mode 0700) and exact run ID throughout. Read the previous checkpoint, outstanding deliveries, unresolved original operation IDs, claims and reviews before dispatch. A run without a verified journal route can still prepare independent work. The courier verifies a control assignment through all the required roles before declaring that route ready.

Use the existing `sessions init`, `sessions plan` or `parent`, `configure` and `roadmap` entry points. Each roadmap item has a stable ID, objective, acceptance criteria, dependencies, source requirements and write scope. Each role has a real, configured session. The default v4 Chief requires its usual independent adoption and review evidence. Protocols 2–4 support opt-in CTQ events. Historical run journals retain their original event sequence and methods.

## Populate and run queues

The Chief writes via `agentos sessions apply --root ROOT --run RUN --input FILE`. Use an envelope containing `event_id`, `expected_revision`, `kind` and `data`. Include `chief_id` for a new authorized Chief after transfer. The following JSON is an example. Use the revision observed in the actual run.

```json
{
  "event_id": "configure-catalog-1",
  "expected_revision": 8,
  "kind": "ctq_configure",
  "data": {"queue_id": "catalog", "parent_id": "editor", "minimum": 3, "target": 10, "maximum": 40}
}
```

| Event | Data | Effect |
|---|---|---|
| `ctq_configure` | `queue_id, parent_id[, minimum, target, maximum]` | Bind a unique logical role and configure reserve thresholds. Subsequent configuration retains the same owner until the normal handoff. |
| `ctq_enqueue` | `queue_id, items` | Append the named roadmap item IDs atomically in their supplied order. Dependencies may still be blocked. |
| `ctq_priority` | `item_id, priority` | Set priority 0–100 for an unclaimed item. Equal priorities retain FIFO order. |
| `ctq_move` | `item_id, queue_id` | Move an unclaimed item to an eligible role. It joins the destination at the end of its priority group. |
| `ctq_claim` | `queue_id, task_id[, item_id]` | Atomically select the highest-priority eligible item and reserve its ordinary assignment with a unique task/attempt ID. The optional item ID guards the caller's prior observation. |
| `ctq_cancel` | `item_id, reason` | Cancel an item that currently has no live claim. |
| `ctq_fail` | `item_id, reason` | Mark a failed item after its earlier attempt has been returned with writer release. Preserve the original attempt and findings. |
| `ctq_availability` | `queue_id, parent_id, status, evidence` | Persist the observation of the current session separately from the task lifecycle. `BLOCKED`, `UNREACHABLE`, `UNKNOWN`, and `ROTATING` hold new execution until qualified. |
| `ctq_pause`, `ctq_resume` | `reason` | Pause or resume new dispatch and GO. Keep previously authorized work, claims, evidence, deadlines and unresolved attempts visible. |
| `ctq_cursor` | `revision, event_id` | Advance the courier's read position after checking the original record. The worker and independent result cursors remain independent. |

Use `agentos sessions ctq --root ROOT --run RUN` for all personal queues or add `--queue QUEUE`. Each queue exposes the current attempt, next eligible item, ready reserve, blocked dependencies, last execution event and refill shortfall. The canonical journal remains the durable source. Use `sessions inbox` for published results, handled/review events and outstanding obligations. The overview can show a waiting queue with independent work ready even while its current worker is busy.

The dispatcher reads `sessions next` after every result or relevant change. For `claim_next_ctq_item`, call `agentos sessions ctq-claim --root ROOT --run RUN --input FILE`. The input envelope contains `event_id`, `expected_revision` and `data`, using the next queue item and a new attempt ID. This performs the ordinary reservation in one journal transaction and selects the eligible item automatically. It records no external send. Then process the normal `prepare_dispatch` action with a fresh, correctly bound observation. A competing writer that lost the revision race rereads the original receipt and current queue. Retry the same operation ID only with the identical intended content.

An acceptable v4 result from a CTQ role can release that worker for its next disjoint task while the original result remains unread. This requires writer release, a confirmed eligible worker, no unresolved operations in the earlier report, and all regular profile, capability, deadline and write-scope checks. A dependent item opens only when the prerequisite is accepted. The Chief retains the earlier result, protected scope and review obligations. A returned item can be claimed again in a new episode with the same roadmap item ID and retained review history. A reservation with uncertain delivery must be reconciled at the original attempt ID.

The queue defaults to a minimum of three ready items and a target of ten. Blocked items do not count as ready. A low reserve requests useful work without manufacturing tasks. The inherited per-run roadmap and task bounds still apply.

## Read a small event window

`agentos sessions ctq --root ROOT --run RUN --events --limit 10` resumes from the persisted courier cursor. Start at the beginning with `--after-revision 0`; to resume an explicitly saved position, pass both `--after-revision N --after-event EVENT_ID`. The result includes a bounded page and its exact next cursor. A read alone advances no durable position. Keep pending deliveries independently of the cursor and record their original operation when publishing the new read position. A cursor mismatch requires reading the original event again. Repeatedly consulting a snapshot after a turn has ended does not provide a background worker.

The CTQ assignment carries a digest and reader for the frozen work method when present. `agentos sessions ctq --root ROOT --run RUN --work-for-task TASK` retrieves that exact method from the same journal. Compare its digest with `work_reference.sha256`; read a changed method before working. Stable objective, identity, inputs, limits, dependencies and receipt protocol remain in the compact packet.

## Transfer, migrate and roll back

1. Before activating a candidate, quiesce the current writer under its existing authority and keep a verified, access-controlled backup of the actual journal directory and associated artifacts. Record the exact source revision, runtime, journal revision, accepted results, cursor IDs, outstanding deliveries and original operation IDs. The session archive and manifest can supply additional evidence. Keep required user and host records private.
2. Make a working copy and run `sessions status`, `sessions history` and `sessions inbox` with the exact candidate. Verify the existing projection against the predecessor on unchanged inputs. Reading an older journal performs no mutation. Opt in with an ordinary configure event and retain the same journal, IDs, operation receipts and reviewer cursor.
3. Rotate using the existing checkpoint, archive readback, drain, handoff offer and bound successor ACK. Untaken queue items follow their logical queue to the successor. A published, released CTQ result may await independent review across the transfer. Claims with an uncertain external effect or an active writer remain fenced. Reconcile the original effect and use the existing release protocol before transferring authority. Preserve a still-needed candidate release, its verified artifacts and its exact journal together.
4. The managed installer supports a version-checked binary rollback with a compatible journal. Follow `docs/INSTALL_UPDATE.md` to plan and verify the selected previous release. Before the first CTQ event the candidate has made no journal-format change through read-only inspection. Compare exact journal bytes and reopen with the predecessor.
5. Use the candidate’s `agentos sessions rollback-export --root ROOT --run RUN --output NEW_PRIVATE_FOLDER --base-revision N --base-event EVENT_ID` to export a verified historical prefix and a separately retained full journal, with their hashes and original event IDs, into a new directory. Select the last revision verified by the previous reader. Record and copy any referenced artifacts and sidecars separately. The export is a frozen cut of the journal. Compare the live final revision under the writer fence before treating that cut as final. Verify the predecessor on the historical view and the candidate on the complete retained journal.
6. After new CTQ events, rc2083 cannot replay the expanded event vocabulary. Its installer checks specific coordination and continuation stores; an arbitrary private `sessions --root` needs its own reader check. Preserve the full current journal and attachments. Test the previous binary only against a separate predecessor snapshot while retaining the candidate-capable runtime for the authoritative history. Verify the new runtime can reopen the complete retained journal with all post-upgrade decisions and uncertain effects. Continuing writes from the stale predecessor snapshot could repeat those effects. A writable downgrade of an already-used CTQ journal requires a separately verified reverse migration that preserves all post-upgrade decisions, receipts and claims.
