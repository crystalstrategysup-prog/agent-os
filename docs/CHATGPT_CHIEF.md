# Main Chat Chief: first message, own helpers and rotation

Role FAQ: `agentos sessions faq --role chief` (direct helpers use `--role helper`).

The selected Main Chat Chief profile requires exactly three **own direct native**
assistants: `roadmap_coord`, `contract_control`, `evidence_acceptance`. Each uses
the supported native controls `model="gpt-6.2-astra"`,
`reasoning_effort="ultra"`, `fork_turns="none"`. These assistants belong directly
to this Chief's conversation. Hired Chat/Work parents, their children and the
level-5 supervisory lane are separate participants and budgets. Their presence
does not satisfy this profile. Keep the exact requested controls and report an
unavailable or unknown control; do not silently reduce the count or effort.

The Starter creates a protocol-4 run and reads `sessions packet --kind
chief-bootstrap`. It commits `chief_bootstrap_send`, then sends the returned
message as the **first user message** in the new Chief conversation. Include the
owner's complete task and permitted project context in `chief_instructions` at
init, before this packet is frozen. Use the same packet path for a successor
after `handoff_offer`. A later corrective message does not qualify the original
startup. Record actual first-message delivery separately from source adoption.

On receiving this message the Chief reads its pinned method and source snapshot,
checks its own actual native controls and roster, and acknowledges this exact
generation, packet and source. Then it gives the three assistants useful,
independent, bounded work. Supply the task, inputs and constraints explicitly:
`fork_turns="none"` carries no parent history. The roles are:

* `roadmap_coord`: propose ready work, dependencies and one-step lookahead across
  the hired sessions. Keep the original goal and owned next actions visible.
* `contract_control`: check source, contracts, input pins, scope reservations and
  unresolved effects. Return a specific check or finding and its evidence.
* `evidence_acceptance`: independently compare actual artifacts with the declared
  criteria. Return acceptance evidence or a precise reason to return the work.

The Chief owns authoritative decisions and product integration. Record each
native intent before calling the supported control, and reconcile its original
operation ID after an uncertain outcome. Bind the actual returned handle to the
same Chief conversation, generation and role. Requested controls, observed call
arguments and provider-effective settings are different facts. Preserve UNKNOWN
when effective settings cannot be inspected. A card or an ACK alone is not a
returned result and does not establish current activity.

Use each returned result in a concrete later roadmap, contract or acceptance
decision. Record that decision and its effect, or a reasoned rejection/defer
with an owner and next action. Three unused reports do not qualify adoption.
Continue independent authorized work while a missing role is being resolved;
keep the exact three-role obligation explicitly incomplete.

## Active Chief result cycle

Read `agentos sessions inbox --root ROOT --run RUN` at entry, after each
substantive step, immediately before assigning the next roadmap item and while
waiting for workers. A signal can bring a read forward. Use the same canonical
journal and its saved cursor on every pass. Assign each hired parent its
bound return route. The parent verifies its own workers' output and uses
`sessions submit-result` to record one RESULT there. The Chief can then see it from any working directory.

Each supervisor stays in its active response during ordinary waits for
transport, ACK, GO, review or children. This includes the outer Starter,
Chief, hired managers and helpers supervising their own workers or lower
sessions. Check attributable progress, correctness and the next action through
their direct owner. Set the absolute UTC `next_check_at` to the current time
plus 180 seconds, or 60 seconds for an explicitly observed ultrafast service
tier. Ultra reasoning effort alone uses the ordinary interval. An earlier
result, signal or deadline calls for immediate review. Continue independent
work, then check the clock immediately before waiting. If the time has passed,
read the inbox/status immediately. Otherwise use bounded `sessions wait`
slices with the same deadline. On an interruption or update read the original
journal. An explicitly arranged recovery checkpoint has its own resume
procedure. Ordinary waiting needs no new user turn.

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

Distribute concurrent actions among available helpers. For example,
`evidence_acceptance` starts independent review of A, `roadmap_coord` arranges
B for A's released parent and `contract_control` investigates a second return's
missing input. Reuse those assistants for the next useful assignments. Each
can perform substantive work within its scope. A helper with confirmed access
to the selected parent chat may deliver a Chief-authorized packet there using
the original recorded intent and supported controls. Partition the recipients
so only one sender owns an attempt. When six chats need contact, two per helper
is one possible allocation. Without a delivery control, the helper prepares the
exact packet and checks the evidence it can see. The Chief then owns the send.
Return the actual recipient, permanent conversation, delivery readback and first
observed activity. Assign the independent check to someone other than the
author of the technical result.

Start B on the same parent with its own exact task and episode, source ACK,
GO and observed first action while review of A is still under way. Keep A's
scope reserved and its consumers waiting for acceptance. When one input is
blocked, continue handling independent returns and work. On reopen, read the
saved cursor, decisions and outstanding attempts before taking a new action.
Reconcile an uncertain delivery against its original operation and conversation.
A read, a signal or a reopened session authorizes no repeat send.

If another chat appears stuck, the Chief or assigned external observer uses
the shared [same-tab recovery procedure](BROWSER_SURFACES.md#recover-a-stalled-chatgpt-response)
and its journal events. Compare two substantive observations of the same
response. After about five minutes without substantive progress, notify the owner and use
existing recovery authority. An explicit approval requirement applies to its
specified action. Keep other parents active.

On reopening the same permanent conversation, read the retained source/profile,
original clocks and operations. Inspect the actual own roster, reuse matching
qualified handles and reconcile unknown calls before any new turn. A completed
helper can receive useful new work through `followup_task`; a running helper can
receive guidance through `send_message`. Do not create duplicate helpers just
because the browser tab or local process changed.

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
| `chief_observe` | Refresh the same generation/URL's capabilities with fresh `checked_at` and primary `evidence`. |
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
