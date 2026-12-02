# Local ChatGPT session coordination contract

`agentos sessions` retains local Codex discovery. Its subcommands coordinate one expressly selected project run from a private POSIX directory. The chief translates the owner's ordinary-language objective into scoped assignments, uses supported browser and native controls, and records their readbacks. The directory contains private task nonces, return addresses and evidence references. Keep it outside public source and product output. The browser operating procedure is in [CHATGPT_ORCHESTRATION.md](CHATGPT_ORCHESTRATION.md).

## Start a run and allocate work

Use one coordinator root and run ID throughout. These examples use synthetic task metadata. `--input -` reads JSON from standard input. Each mutation needs a unique event ID. Read `status` to obtain the latest revision before changing the run.

```sh
agentos sessions init --root ./private-coordination --run catalog --input - <<'JSON'
{"event_id":"start","chief_id":"chief-a","objective":"Correct catalog labels and verify the delivered result"}
JSON
agentos sessions plan --root ./private-coordination --run catalog --input - <<'JSON'
{"event_id":"allocate","expected_revision":1,"data":{"chat_pro":1,"work":1,"lanes":[
  {"parent_id":"review","mode":"chat_pro","role":"supervisor"},
  {"parent_id":"editor","mode":"work","role":"worker"}]}}
JSON
agentos sessions roadmap --root ./private-coordination --run catalog --input - <<'JSON'
{"event_id":"catalog-work","expected_revision":2,"data":{"items":[
  {"item_id":"labels","objective":"Correct catalog labels","criteria":["Catalog reader returns the expected labels"],
   "mode":"work","role":"worker","write_scope":["src/labels"],"dependencies":[],
   "base":"abababababababababababababababababababab","worktree":"trees/catalog",
   "requirements":{"capabilities":["linux"],"source":["base","worktree"]}},
  {"item_id":"prices","objective":"Check the independent prices fixture","criteria":["Price reader returns 12"],
   "mode":"work","role":"worker","write_scope":[],"dependencies":[],
   "requirements":{"capabilities":["linux"],"source":[]}},
  {"item_id":"guide","objective":"Verify the guide against the accepted labels","criteria":["Guide names match the accepted labels"],
   "mode":"chat_pro","role":"supervisor","write_scope":[],"dependencies":["labels"],
   "requirements":{"capabilities":[],"source":[]}}]}}
JSON
agentos sessions apply --root ./private-coordination --run catalog --input - <<'JSON'
{"event_id":"bind-labels","expected_revision":3,"kind":"assign",
 "data":{"task_id":"labels-a","parent_id":"editor","roadmap_item":"labels"}}
JSON
agentos sessions packet --root ./private-coordination --run catalog --task labels-a
agentos sessions next --root ./private-coordination --run catalog --parent editor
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
parent. The assignment hint `assign_roadmap_item` includes the item and parent IDs;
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
| `parent` | `parent_id`, `mode` (`chat_pro` or `work`), `role` (`worker` or `supervisor`). Optional `requested`, imported `started_at`, rare Work Astra `agreement`. Records a lane ahead of browser setup. |
| `configure` | `parent_id`, `mode`, `surface_ref`, `observed`, `evidence`. Optional permanent `url`, `capabilities`. Supply the read-back mode, model, effort and speed labels. An unknown or conflicting required selection holds dispatch. A documented unavailable parent speed control can waive the preferred Ultrafast setting. |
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

New runs use execution protocol 2. Historical unversioned journals retain their
original event and packet semantics on replay. Their legacy `running` event
records the chief's disposition. Only version 2 records separate GO and
first-activity receipts. Preserve that distinction when reporting old runs.
An activity reference identifies one observed occurrence, not a reusable path
or a checksum shared by several executions. Existing user/assistant turn
references cannot be reclassified as a later tool call.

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
| `child_control` | `child_id`, `action` (`send_message`, `followup_task`, `interrupt_agent`) and `instruction`. Precommits one distinct operation against the same native child. Sending input is separate from requesting another turn. Reconcile the original operation before any further control. |

A new spawn requires observed support for native child creation and for selection of the requested model and effort. When a native control inherits either setting, a specifically qualified spawn may supply `confirmed_inheritance` with `session_id`, the exact inherited `settings` (`model` and/or `effort`), a native contract/runtime `evidence` reference and `checked_at`. The readback must follow the task dispatch and latest parent UI observation. A parent composer label alone does not establish what its native children inherit. An unknown capability or mismatching inheritance holds that attempt before dispatch; an earlier unresolved operation remains available for reconciliation. Speed is optional and is only passed when this particular parent's recorded child control supports it. Version 2 rejects the contradictory child observation `activity:running` with `release:true` and retains the reservation.

Version 2 child absence and release require substantive evidence. A placeholder
such as `UNKNOWN` records no authoritative absence and cannot release a writer.
Unknown outcomes remain available for reconciliation under their original ID.

Chat children request the available Astra family, initially 6.2, with ultra or a justified task-specific lower effort. Work children request Sol, initially 6.2, normally medium, with high as the ceiling and preferred Ultrafast where the child control exposes it. Work parent Astra requires a scoped agreement and standard speed. A caller can specify a newer supported family version after reading its catalog. The child's effective model, effort and speed start at `UNKNOWN`. UI choices, requested settings and effective native runtime claims occupy distinct fields. No service tier is inferred from a parent's UI.

## Checkpoint, archive and handoff

Chief and parent timers have separate start times. At 100 minutes `poll` requests a checkpoint. At 120 minutes new work is held and the queue requests drain. Late results and reconciliation remain possible. A new user turn or ordinary resume preserves the existing clock. A new generation begins only after the successor's observed receipt. The ledger does not terminate a process or hand ownership to a timeout.

1. Record `checkpoint` with `subject` (current chief/parent ID), `evidence`, `remaining`, `next_action`. The checkpoint includes the current revision and work fingerprint. Capture the canonical run journal in the selected private archive alongside actual source changes and recovery inputs.
2. Use the archive receiver's verify/ingest/readback procedure. Submit `archive` with `checkpoint` (event ID), `checkpoint_sha256`, `archive_id` (`project/run/checkpoint`), receiver `archive_path`, `sha256`, and `readback` evidence reference. The verified bytes and destination belong to the archive receiver. Replaying an attestation cannot reproduce an absent archive. See [SESSION_ARCHIVES.md](SESSION_ARCHIVES.md).
3. Record `drain` with `subject` and `evidence`. Close or return the outgoing parent's tasks, including unresolved sends and child writers. A chief may preserve separately assigned worker ownership and must capture its current state. If tracked work changes, publish a fresh checkpoint and archive.
4. Record `handoff_offer` with `subject`, `successor_id`, `evidence`, `writers_released:true`. Read the offer's ID, checkpoint SHA and nonce. Obtain the successor's real ACK. Record `handoff_ack` with the matching `subject`, `successor_id`, `offer_id`, `nonce`, `checkpoint_sha256` and receiver `evidence`. A parent replacement also requires its distinct permanent `url` and `surface_ref`, with optional actual `observed` settings. If material evidence changes during handoff, publish a new checkpoint with `supersedes` naming the old offer, then obtain a new receipt.

### Close a finite run

After each assignment is accepted, returned with its documented remainder, or withdrawn before dispatch, release the native children and reconcile every outstanding attempt. Resolve any pending handoff offer. Capture a final checkpoint for the current chief after the last material task or child update, archive its private work state and read back the destination. Submit `finish` with `summary` and `evidence`. In version 2, the receipt also reports `goal_status` derived from roadmap coverage. An incomplete or unknown objective requires `remaining` and `next_action` in the finish event. An explicitly supplied pair is always preserved: even when all registered items are accepted, that remainder keeps the goal `in_progress`. Supplying only one field is refused. Closing that run preserves the outstanding objective for its next owner. The receipt binds the terminal chief, time, checkpoint and archive digests. Returned and withdrawn tasks retain their own outcomes. Terminal `poll` has no actions and keeps the current live-child count `UNKNOWN`. Read operations and exact event replays remain available. New mutations on the completed run are refused.

Run IDs and checkpoint event IDs use the archive receiver's lowercase slug form (1–64 characters, letters/digits, internal `_` or `-`). Other identifiers accept up to 80 characters. The private root must be owned by the caller with mode `0700`. Writers use the existing POSIX advisory lock and fsync/atomic replacement. A single checksummed journal stores both earlier and current events, with at most 8,192 events, 16 MiB per run and 128 KiB per input. The expected revision serializes cooperating coordinators. Matching operation replays return the committed revision without another external effect. Changed input under the same ID, corrupt bytes, symlinks and conflicting writes fail closed. These controls assume a trusted local principal and independently managed rights on every external target.


## Reproduce the active-chief scenario

From the repository root run `PYTHONPATH=src:tests python -m unittest -v test_session_pipeline_acceptance`.
The isolated journal starts A, prepares B while A is running and starts B
before acceptance of A. It checks the consumer that depends on A, a separate
blocked item, an overlapping writer, loss of GO readback, fresh input checks
and restart at an unfinished objective. The fixture supplies synthetic worker
and surface observations. A live deployment needs its own destination and
activity readbacks.
