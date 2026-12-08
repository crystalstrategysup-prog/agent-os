# Main Chat Chief: first message, own helpers and rotation

For new effects from 0.8.0rc2084, native Astra requires the observed Chat/Pro
surface. Ordinary Chat executes its own work on the assigned effort and the
penultimate visible model. Terminal launch, resume, recovery and Work cannot
select Astra. Earlier release-specific policies below describe their original
journals. See [CTQ courier](CTQ_COURIER.md) for current delivery evidence.

Role FAQ: `agentos sessions faq --role chief` (direct helpers use `--role helper`).

The Main Chat Chief requires three **own direct native** assistants:
`roadmap_coord`, `contract_control`, `evidence_acceptance`, each using supported
`model="gpt-6.2-astra"`, `reasoning_effort="ultra"`, `fork_turns="none"`.
Hired parents, their children and level-5 supervision have separate budgets and
do not satisfy this roster. Report missing controls without reducing the profile.

«Сессия» / «сессия чат» selects browser Chat. Use Work only on explicit
Work/«Работа» request. «Сессия Codex» / «сессия кодекса» selects terminal
Codex CLI. Work and CLI default to Standard speed. Fast/Ultrafast requires
the owner's explicit choice of that speed. Use latest available Sol for CLI,
Astra rarely for a justified need. See the session FAQ for counts and roles.

Chief and Chat/Work parents plan, assign, monitor and accept. Only their native
workers and Codex CLI on the bound project host develop the product. Apply
[WORK_COORDINATION](WORK_COORDINATION.md) for capability gaps and quiet mode:
at session start give one brief notice: automatic internal checks every
10 minutes by default, or the owner's fixed interval. Keep routine checks internal;
report completion, material blockers or an owner decision. Disclose delivery limits.
A delivery failure never transfers development to the Chief or browser parent.

At protocol-4 init, freeze the full owner task and permitted context in
`chief_instructions`. The Starter reads `sessions packet --kind chief-bootstrap`,
commits `chief_bootstrap_send` and sends its exact **first user message** on the
new Chief conversation. Use the same route after a successor `handoff_offer`.
A later correction cannot qualify startup. Record delivery and source adoption
separately.

Read the pinned method/source and external-journal body in `chief_source.work`:
default NONE; opt in only for cross-host Codex needing shared state. Verify your
native controls/roster and acknowledge this generation, packet and source.
Give the three assistants useful, independent bounded work with explicit task,
inputs and constraints: `fork_turns="none"` carries no parent history. The roles are:

* `roadmap_coord`: propose ready work, dependencies and one-step lookahead across
  the hired sessions. Keep the original goal and owned next actions visible.
* `contract_control`: check source, contracts, input pins, scope reservations and
  unresolved effects. Return a specific check or finding and its evidence.
* `evidence_acceptance`: independently compare actual artifacts with the declared
  criteria. Return acceptance evidence or a precise reason to return the work.

The Chief owns decisions and assigns integration to a scoped executor. Record
native intent before the supported call; reconcile uncertainty under its original
ID. Bind returned handles to the same conversation, generation and role. Separate
requested controls, observed arguments and provider-effective settings; retain
UNKNOWN where unobserved. A card or ACK proves neither result nor activity.

Use every report in a later roadmap, contract or acceptance decision, or record
its rejection/deferral, reason, owner and next action. Unused reports do not
qualify adoption. Continue independent work while a missing role leaves the
three-role obligation explicitly incomplete.

## Active Chief result cycle

Read `agentos sessions inbox --root ROOT --run RUN` at entry, after each
substantive step, immediately before assigning the next roadmap item and while
waiting for workers. A signal can bring a read forward. Use the same canonical
journal and its saved cursor on every pass. Assign each hired parent its
bound return route. The parent verifies its own workers' output and uses
`sessions submit-result` to record one RESULT there. The Chief can then see it from any working directory.

Every supervisor, including the Starter, Chief, hired manager and helper with
children, stays active during ordinary transport/ACK/GO/review waits. Inspect
progress, correctness and next actions through the direct owner. Set absolute
UTC `next_check_at`: 600 seconds by default, or the owner's
explicit fixed interval. Model and tier do not select the cadence.
Review earlier signals/results/deadlines promptly. Continue coordination;
check the clock before waiting and read immediately if due. Otherwise preserve
the target through bounded `sessions wait` slices; unchanged slices require no
new scan or progress prose. Read the original journal after an update or
interruption. An agreed recovery checkpoint keeps its own resume procedure;
ordinary waiting needs no new user turn. Due checks and automatic adaptations
stay silent. A journal read alone does not prove owner-message delivery.

Handle arrivals in order before choosing affected roadmap work. Check the
permanent parent URL, task and episode, input version, exact artifact version,
evidence, satisfied and outstanding criteria, writer release and outstanding
operations. Use `result_handled` to save a decision for that return with an owner
and concrete next action. Record who reviews the artifact, which released parent can start a
disjoint assignment, which consumers wait, and who supplies a missing input
under what condition. Advancing the cursor leaves these obligations visible.
Re-read after handling each batch so an arrival during review is seen on
the next pass. An empty pending list leaves open reviews, deliveries, blockers
and running work in their respective journal states.

Reuse helpers concurrently: `evidence_acceptance` reviews A, `roadmap_coord`
prepares B for its released parent, and `contract_control` checks missing inputs.
They perform substantive work within scope. With confirmed parent-chat controls,
a helper may deliver the Chief-authorized packet under its original intent.
Assign one sender per recipient/attempt. Otherwise return the exact packet and
available evidence to the Chief as send owner. Record the actual recipient,
permanent conversation, delivery readback and first activity; keep the independent
reviewer separate from the technical author.

Start B on the same parent with its own exact task and episode, source ACK,
GO and observed first action while review of A is still under way. Keep A's
scope reserved and its consumers waiting for acceptance. When one input is
blocked, continue handling independent returns and work. On reopen, read the
saved cursor, decisions and outstanding attempts before taking a new action.
Reconcile an uncertain delivery against its original operation and conversation.
Reopening does not authorize a resend.

If another chat appears stuck, the Chief or assigned external observer uses
the shared [same-tab recovery procedure](BROWSER_SURFACES.md#recover-a-stalled-chatgpt-response)
and its journal events. Never reload working pages. Inspect the same response, tools and work files
twice more than five minutes apart. If all stay unchanged, use authorized
Stop, wait about 60 seconds, and if still generating Stop again and wait
about 60 seconds. With no result, resume in new Chat from the same journal
and checkpoint. Preserve original effects, writers and independent work.

On reopening the same permanent conversation, read the retained source/profile,
original clocks and operations. Inspect the actual own roster, reuse matching
qualified handles and reconcile unknown calls before any new turn. Use `followup_task` for a completed helper, `send_message` for a running one. Keep original handles.

A new Chief adopts its own source and establishes three direct helpers.
Retain the predecessor's handles, clocks and uncertain effects. Normally use
a qualified handoff ACK. When the owner is working with the supervising
Chief, that supervisor may use `sessions reassign-chief` in the same run
without the predecessor's cooperation. If the incumbent is actually working,
use the owner’s specific disposition or ask for it once. Keep outstanding
writer scopes and external effects separately visible.

Find existing work with `sessions project-work --root ROOT --project PROJECT_ID [--scope TEXT]`. Read the actual Chief URL, latest action, UTC and evidence, including delegated runs.

## Deliver a large successor packet

After the real handoff offer, read the successor's full packet from the same
run. For a new successor send whose full message exceeds 16,384 UTF-8 bytes,
supply `handoff_locator` in `chief_bootstrap_send.data`. Give the authorized
journal host and absolute journal root, archive host and absolute receiver
root, and, when needed, the absolute `source_runtime` on the journal host
containing the source recorded for this run. When the coordinator uses a
separately staged build, provide both its absolute `coordinator_runtime` on
the journal host and its verified `coordinator_wheel_sha256`. Use this build
for current coordinator commands. The locator may also be used for
a smaller successor message. Verify the receiver and the successor's read
access to both locations. The recorded source may be older than the
implementation transporting this attempt.

The reference-mode send receipt returns the exact first `message`,
`message_sha256`, `packet_sha256` and the original binding. This message uses
`agentos.chief-bootstrap-ref/v1` and fits in 16,384 UTF-8 bytes. Retrieve the
complete original packet using `sessions packet --kind chief-bootstrap
--generation N` on the recorded run. The Starter sends those exact bytes on the bound
empty Chat/Pro surface and records their `message_sha256`. Keep each
unresolved attempt on its original surface. A fresh intent after an
authoritative absence retains the original attempt and its outcome.

In the new Chief conversation, resolve the original full packet from the
identified run/generation and read the actual checkpoint and receiver object.
Check the offer, identities, full rendered bytes and archive bytes against
their respective digests. Record the operations that actually read them.
Compute `full_read_sha256` over the UTF-8 attempt ID, one LF byte, then the
exact full rendered message bytes. A CLI display may add a trailing newline;
use the bytes covered by `full_message_sha256`. Verify the recorded method
implementation and policy using the source for this generation. Delivery of
the reference, reading the entire handoff, adoption of that source and
transfer of the writer are separate observations.

A fresh transport implementation can deliver an existing generation's
frozen packet. Record the transport build and its evidence separately from
the archived workload source. After the first reference-mode event, use a
reference-aware coordinator for current journal reads and writes. Use the
recorded runtime separately to verify the historical source. Reopen the same
run with its original cursor,
deadlines, attempts and earlier dispositions. The cooperative transfer uses the qualified
`handoff_ack`.

## Typed protocol-4 events

Each mutation uses a unique `event_id`, the current `expected_revision` and the
current `chief_id` after a handoff. These events record observations; they cannot
authenticate provider claims or perform the external native/browser call.

| Event | Required observation and result |
| --- | --- |
| `chief_bootstrap_send` | `generation`, selected `surface_ref`, `sender_ref`, `mode:chat_pro`, observed `model:6 Pro`, `user_message_count:0`, fresh `checked_at`, `evidence`, optional already permanent `url`. For a successor, optional `handoff_locator` contains `journal_host`, `journal_root`, `archive_host`, `archive_root` and optional `source_runtime`. Supply `coordinator_runtime` and `coordinator_wheel_sha256` together when identifying a separate coordinator build. The locator is required on a new oversized successor send. The inline intent returns the full `packet`, exact `message` and one original attempt. A reference-mode receipt binds the bounded `message`, `message_sha256` and `packet_sha256` to its original attempt. The recorded reference is available from that attempt on reopen. |
| `chief_bootstrap_readback` | Original `generation`, `attempt_id`, `surface_ref`, `outcome`, `checked_at`, `evidence`. Delivered adds the permanent `url`, exact `packet_sha256`, distinct actual `user_ref` and `assistant_ref`, `user_message_index:0` and actual `accepted_at`. Reference-mode delivery also includes the exact first `message_sha256`. Unknown or absent must retain the original URL, including an unbound URL. |
| `chief_adopt` | Exact packet `identity`, `generation`, `url`, `packet_sha256`, `profile_sha256`, `source_sha256`, first reply `assistant_ref`, `checked_at`, `evidence`. `source_readback` contains actual `implementation_sha256`, `policy_sha256`, `checked_at`, `evidence`. For a reference-mode successor, `handoff_readback` contains `packet_sha256`, `full_message_sha256`, `full_read_sha256`, `checkpoint_sha256`, `archive_sha256`, fresh `checked_at` and primary read `evidence`. `capabilities` names `native_children`, `model`, `reasoning_effort`, `fork_turns`, each supported, unavailable or UNKNOWN. |
| `chief_observe` | Refresh the same generation/URL's capabilities with fresh `checked_at` and primary `evidence`. Optional `supervision_policy` updates this Chief's quiet policy; acknowledge an owner policy change and retain historical packet bytes. |
| `chief_helper_intent` | `generation`, exact `role`, supported `action` and concrete `instruction`. Returns native `arguments`. `spawn_agent` includes the exact model, reasoning effort and empty fork. Reuse calls target the existing actual handle. Optional `review_task` binds an acceptance work episode to the current hired RESULT digest. |
| `chief_helper_readback` | Original generation/role/operation/URL, outcome, `checked_at`, `evidence`. Confirmed adds actual `provider_id`, `native_path:/root/ROLE`, `parent_path:/root`, distinct `invocation_ref`, observed `activity`. A confirmed spawn includes exact `accepted_controls`; unobserved `provider_effective` stays UNKNOWN. |
| `chief_helper_observe` | Same actual role, URL, provider/path/parent binding plus `activity`, fresh `checked_at` and `evidence`; an older idle observation cannot overwrite a newer running one. |
| `chief_helper_result` | Same direct binding plus exact `episode`, `work_operation_id`, distinct `result_ref`, `summary`, primary `evidence`, actual `completed_at` and optional `report_sha256`. |
| `chief_use` | `generation`, `role`, `episode`, original `result_id`, `disposition`, `reason`, `evidence`. Applied requires a later material `decision_event`. Rejected/deferred requires `owner` and `next_action`. Resolve a deferral with `resolves` naming that use event. A hired-result review must name its own `chief_review` decision. |
| `chief_limit` | `generation`, `role`, missing `control`, concrete `reason`, `owner`, `next_action`, `evidence`. It records an incomplete obligation without weakening the profile. |

A single ledger writer can use a two-phase first turn: the original first
message already carries the complete work and all three native roles; the Chief
first returns its actual source/capability ACK, then the Starter records delivery
and adoption. An automatic continuation transfers the private ledger writer and
resumes that same original task. It must not add the missing mandate afterward
or ask the owner to repeat an already authorized instruction.

Retained v1/v2/v3 journals and the explicit v2-to-v3 `upgrade` keep their original
semantics. Starting v4 is explicit new-run intake, not an in-place reinterpretation
of an older journal. Preserve the previous checkpoint and original operation IDs.
A current `qualified` profile requires all three actual handles, completed report
use and no unresolved native operation. An unfinished profile or deferred old
report keeps the goal incomplete with `remaining` and `next_action` at finish.
