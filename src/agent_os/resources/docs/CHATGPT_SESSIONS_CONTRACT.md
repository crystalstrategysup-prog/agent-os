# Local ChatGPT session coordination contract

`agentos sessions` retains local Codex discovery. Its subcommands coordinate one expressly selected project run from a private POSIX directory. The chief translates the owner's ordinary-language objective into scoped assignments, uses supported browser and native controls, and records their readbacks. The directory contains private task nonces, return addresses and evidence references. Keep it outside public source and product output. The browser operating procedure is in [CHATGPT_ORCHESTRATION.md](CHATGPT_ORCHESTRATION.md).

## Start a run and allocate work

Use one coordinator root and run ID throughout. These examples use synthetic task metadata. `--input -` reads JSON from standard input. Each mutation needs a unique event ID. Read `status` to obtain the latest revision before changing the run.

```sh
agentos sessions init --root ./private-coordination --run catalog --input - <<'JSON'
{"event_id":"start","chief_id":"chief-a","objective":"Correct catalog labels and verify the delivered result"}
JSON
agentos sessions plan --root ./private-coordination --run catalog --input - <<'JSON'
{
  "event_id":"allocate", "expected_revision":1,
  "data":{"chat_pro":1,"work":1,"lanes":[
    {"parent_id":"review","mode":"chat_pro","role":"supervisor","task":{
      "task_id":"verify","objective":"Check the resulting labels against the independent fixture",
      "write_scope":[],"dependencies":[],"criteria":["Identify the tested inputs and report discrepancies"]}},
    {"parent_id":"editor","mode":"work","role":"worker","task":{
      "task_id":"labels","objective":"Correct the catalog labels","write_scope":["src/catalog"],
      "dependencies":[],"criteria":["Read the generated labels through the product entry point"]}}
  ]}
}
JSON
agentos sessions poll --root ./private-coordination --run catalog
agentos sessions packet --root ./private-coordination --run catalog --task labels
```

`plan` accepts zero to three Chat Pro and zero to six Work parents in a nonempty team. Counts describe this run's desired total. Unspecified lanes are allocated within the requested counts. A scoped plan can reserve an independent read-only level-5 supervisor, preferentially on a requested Chat lane, or use a Work lane or an explicitly assigned native child. A missing supervisor remains visible in `poll`. Product writers default to development level 1 and inherit an explicit run level. A task may select its own level 1–5. The supervisor role stays at 5. Actual access and observed service capacity still depend on the provider. A pending lane consumes the local lane budget before dispatch.

`status` returns the exact current projection, `history` returns its chronological events, and `packet` returns the immutable assignment and its digest. `poll` computes next operator actions without running or sleeping. After a reset, reopen the existing root/run, inspect these projections, and reopen each known conversation by its private permanent URL. Preserve original native IDs, deadlines, task episodes and outstanding operation IDs. Keep canonical task packets and receipts private when moving between independent Linux environments.

## Assignment events

`apply --root DIR --run RUN --input FILE|-` takes `{"event_id":"...","expected_revision":2,"kind":"...","data":{...}}`. An optional top-level `chief_id` identifies the current chief. Omission identifies the original chief, so a successor must pass its own ID. Inputs reject unknown fields. Acknowledgments and receipts describe facts read by the operator. The ledger cannot authenticate an upstream actor, establish settings inside the provider or grant external rights.

| Event | Required data and effect |
| --- | --- |
| `parent` | `parent_id`, `mode` (`chat_pro` or `work`), `role` (`worker` or `supervisor`). Optional `requested`, imported `started_at`, rare Work Astra `agreement`. Records a lane ahead of browser setup. |
| `configure` | `parent_id`, `mode`, `surface_ref`, `observed`, `evidence`. Optional permanent `url`, `capabilities`. Supply the read-back mode, model, effort and speed labels. An unknown or conflicting required selection holds dispatch. A documented unavailable parent speed control can waive the preferred Ultrafast setting. |
| `assign` | `task_id`, `parent_id`, `objective`, `write_scope`, `dependencies`. Optional `development_level`, `criteria`, `base` (40/64 lowercase hex), logical relative `worktree`, `canary` (`path`, `sha256`), `instructions`, `deadline`, `continues`. The packet carries the exact run, parent, task, episode and generated nonce. A continuation references a released task. |
| `dispatch` | `task_id`. Reserves the parent and literal, non-overlapping project path prefixes, verifies accepted dependencies, and commits the exact attempt **before** Send. The initial receipt includes `external_attempt_once`, the surface and packet. A retry with the same event ID reports an existing commit and gives no additional send. |
| `readback` | `task_id`, `attempt_id`, `outcome`, `evidence`. For `delivered` supply the exact `packet_sha256`, permanent `url`, observed `user_ref` and distinct subsequent `assistant_ref`; the first permanent binding also needs the same `surface_ref`. `unknown` retains the reservation. Only authoritative `absent` on the exact surface and previously bound URL reopens dispatch. |
| `ack`, `running` | `identity` from the packet plus `evidence`. With assigned base/worktree/canary, ACK also requires `source_readback` containing every assigned value, `evidence` and `checked_at` between dispatch and receipt. The receiving worker reads its actual checkout and canary bytes. The chief verifies the report, records `running` and communicates the resulting write decision through supported controls. |
| `result`, `return` | Bound `identity`, `evidence`, `summary`, `writers_released:true`. All native child operations must be reconciled and their writers released. `return` hands back a delivered/acknowledged/running assignment with its remaining work. `result` awaits chief verification. |
| `review`, `accept` | A running independent supervisor can file a review with `task_id`, `reviewer_task`, `verdict` (`pass`, `fail`, `partial`, `unknown`), `verification`, `evidence` and optionally supervisor `child_id`. A later passing recheck can explicitly `resolves` earlier open review IDs. `accept` requires result identity, evidence, verification and resolution of open findings. Accepted work can unblock dependencies. |
| `withdraw`, `role` | Withdraw an undispatched `task_id` with `reason`. Change a released `parent_id` to a new `role` with `reason`. Existing task identities and prior receipts remain in history. |

Read-only assignments use `write_scope:[]`. Canonical file/directory prefixes are project-relative, literal and case-conservatively compared. Globs, parent traversal and absolute paths are refused. A parent's scope is its maximum delegable allocation. Once a child reserves a prefix, the parent excludes it from its own writes until the child's explicit release. Scope reservation is coordination between cooperating writers; separate checkouts, filesystem permissions and target authorization remain necessary.

## Native children and capability evidence

`configure.capabilities` optionally contains `parent_speed`, `linux`, `cloud_browser`, `native_children`, `child_model`, `child_effort`, `child_speed`. Values are `supported`, `unavailable` or `UNKNOWN`. Read the actual parent's controls. A mode or a toolkit name alone establishes none of these capabilities. Rebinding the same permanent URL to a new surface clears earlier capability observations unless new evidence accompanies the change.

| Event | Fields and interpretation |
| --- | --- |
| `child_plan` | Bound running task `identity`, native relative-to-session canonical `path` such as `/root/catalog`, `objective`, `write_scope`; optional `role`, `settings` (`model`, `effort`, `reason`). Optional `confirmed_inheritance` binds exact inherited model/effort settings to this particular parent and spawn. The event ID is the spawn attempt. The initial receipt returns `child_id`, native action and settings backed by observed controls. An unresolved spawn keeps its scope reserved. |
| `child_readback` | `child_id`, `operation_id`, `outcome` (`confirmed`, `unknown`, authoritative `absent`), `evidence`. Confirmed results require the actual provider control handle in `provider_id`. A canonical path such as `/root/canary` is sufficient when the provider returns that handle. Its scope includes the parent conversation. A literal `UNKNOWN` cannot confirm the child's identity. Optional `activity`, actual `observed` settings and `release:true` document an operator-read return and writer release. Parent/path/episode and provider ID stay bound. Historical observations carry their source/time; names, request settings and recorded children do not establish a current running count. |
| `child_control` | `child_id`, `action` (`send_message`, `followup_task`, `interrupt_agent`) and `instruction`. Precommits one distinct operation against the same native child. Sending input is separate from requesting another turn. Reconcile the original operation before any further control. |

A new spawn requires observed support for native child creation and for selection of the requested model and effort. When a native control inherits either setting, a specifically qualified spawn may supply `confirmed_inheritance` with `session_id`, the exact inherited `settings` (`model` and/or `effort`), a native contract/runtime `evidence` reference and `checked_at`. The readback must follow the task dispatch and latest parent UI observation. A parent composer label alone does not establish what its native children inherit. An unknown capability or mismatching inheritance holds that attempt before dispatch; an earlier unresolved operation remains available for reconciliation. Speed is optional and is only passed when this particular parent's recorded child control supports it.

Chat children request the available Astra family, initially 6.2, with ultra or a justified task-specific lower effort. Work children request Sol, initially 6.2, normally medium, with high as the ceiling and preferred Ultrafast where the child control exposes it. Work parent Astra requires a scoped agreement and standard speed. A caller can specify a newer supported family version after reading its catalog. The child's effective model, effort and speed start at `UNKNOWN`. UI choices, requested settings and effective native runtime claims occupy distinct fields. No service tier is inferred from a parent's UI.

## Checkpoint, archive and handoff

Chief and parent timers have separate start times. At 100 minutes `poll` requests a checkpoint. At 120 minutes new work is held and the queue requests drain. Late results and reconciliation remain possible. A new user turn or ordinary resume preserves the existing clock. A new generation begins only after the successor's observed receipt. The ledger does not terminate a process or hand ownership to a timeout.

1. Record `checkpoint` with `subject` (current chief/parent ID), `evidence`, `remaining`, `next_action`. The checkpoint includes the current revision and work fingerprint. Capture the canonical run journal in the selected private archive alongside actual source changes and recovery inputs.
2. Use the archive receiver's verify/ingest/readback procedure. Submit `archive` with `checkpoint` (event ID), `checkpoint_sha256`, `archive_id` (`project/run/checkpoint`), receiver `archive_path`, `sha256`, and `readback` evidence reference. The verified bytes and destination belong to the archive receiver. Replaying an attestation cannot reproduce an absent archive. See [SESSION_ARCHIVES.md](SESSION_ARCHIVES.md).
3. Record `drain` with `subject` and `evidence`. Close or return the outgoing parent's tasks, including unresolved sends and child writers. A chief may preserve separately assigned worker ownership and must capture its current state. If tracked work changes, publish a fresh checkpoint and archive.
4. Record `handoff_offer` with `subject`, `successor_id`, `evidence`, `writers_released:true`. Read the offer's ID, checkpoint SHA and nonce. Obtain the successor's real ACK. Record `handoff_ack` with the matching `subject`, `successor_id`, `offer_id`, `nonce`, `checkpoint_sha256` and receiver `evidence`. A parent replacement also requires its distinct permanent `url` and `surface_ref`, with optional actual `observed` settings. If material evidence changes during handoff, publish a new checkpoint with `supersedes` naming the old offer, then obtain a new receipt.

### Close a finite run

After each assignment is accepted, returned with its documented remainder, or withdrawn before dispatch, release the native children and reconcile every outstanding attempt. Resolve any pending handoff offer. Capture a final checkpoint for the current chief after the last material task or child update, archive its private work state and read back the destination. Submit `finish` with `summary` and `evidence`. The receipt binds the terminal chief, time, checkpoint and archive digests. Returned and withdrawn tasks retain their own outcomes. Terminal `poll` has no actions and keeps the current live-child count `UNKNOWN`. Read operations and exact event replays remain available. New mutations on the completed run are refused.

Run IDs and checkpoint event IDs use the archive receiver's lowercase slug form (1–64 characters, letters/digits, internal `_` or `-`). Other identifiers accept up to 80 characters. The private root must be owned by the caller with mode `0700`. Writers use the existing POSIX advisory lock and fsync/atomic replacement. A single checksummed journal stores both earlier and current events, with at most 8,192 events, 16 MiB per run and 128 KiB per input. The expected revision serializes cooperating coordinators. Matching operation replays return the committed revision without another external effect. Changed input under the same ID, corrupt bytes, symlinks and conflicting writes fail closed. These controls assume a trusted local principal and independently managed rights on every external target.
