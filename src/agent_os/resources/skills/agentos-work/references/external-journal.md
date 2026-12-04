# Optional external journal

## Contents

- [Select once at development entry](#select-once-at-development-entry)
- [Bind the current owner's service and access](#bind-the-current-owners-service-and-access)
- [Retain a compact binding](#retain-a-compact-binding)
- [Read, append and resume](#read-append-and-resume)
- [Expiry and release](#expiry-and-release)

Read the actual shared method with `agentos workflow guidance --method
external-journal`, or the marked **Optional external journal** section of the
selected installed/source PROCESS. Retain the current development level/scope;
reuse an already read current body. For the external branch also read the
selected core's `docs/EXTERNAL_JOURNAL.md` and the actual service contract.
This reference routes Work to that common source; its identity/hash alone is
not evidence that an agent read or applied it.

## Select once at development entry

Keep **NONE** as the default. Use the existing project/task context and local or
canonical records. Do not contact a journal service, request credentials, create
a journal or start a service merely to record this choice.

Select an external journal only when both conditions hold:

- The execution plan uses terminal Codex on another host.
- The current development scope needs a shared record across that host boundary.

Record the choice and reason in the existing development context. A browser chat,
native child, research question or same-host terminal task alone does not select
an external journal. Resolve the actual host boundary from the execution plan;
do not infer it merely because ChatGPT is a cloud service.

Reuse the scoped choice for later commands and chat turns. On continuation or
handoff, recover the original journal and each reader's cursor. Reconsider only
when the host arrangement, shared-state need or owner instruction changes;
record the reason without rewriting earlier work.

## Bind the current owner's service and access

Use the current owner's selected endpoint, available credentials and authorized
environment/launcher. Other users retain their own verified host, account,
endpoint and launcher; none is a public default. Read the effective main host
`AGENTS.override.md` when applicable, otherwise `AGENTS.md`: a special launcher
must be declared or explicitly routed there. Without an override, ordinary Codex
in the current authorized environment is valid; SSH/profiles/wrappers are not
required. Keep the actual project binding; a journal authorizes no new executor.

Before using the external branch, read the actual service contract and confirm
that its endpoint and access route exist. Check `agentos journal --help` for the
bundled client. Its presence establishes no deployed URL or service permission.
If required access is missing, name
that specific missing input and continue independent work; do not invent an
endpoint or provision a service as a side effect of starting development.

Use a provisioned owner credential for creation and the journal's scoped worker
or chief credential for the permitted operations. Let the service's authorized
administrator provision owner access; do not register strangers or copy another
owner's credential. Keep cross-owner access denied. A bearer key proves possession
of its granted rights, not a particular human, model or reasoning setting.
Existing authorization for assigned agents needs no new approval per request.

Keep secrets in the available protected credential mechanism. Put only references
in source, task prose, checkpoints and the journal. Do not place keys in URLs,
shell arguments or logs. Use authenticated HTTPS for a remote API or the owner's
existing protected transport according to the service's actual contract.

The compatible client saves its create request ID, options and independent
worker/Chief keys in protected files before sending create. After uncertainty,
reuse that exact request-file; the server cannot recover a lost raw key from its
digest. Ordinary remote create uses the creator file's endpoint without
`--store`; that flag selects a local administrative store. Give the worker only
its scoped worker file and client, never creator/Chief keys or the full request
bundle. Current POSIX credentials use owned `0700` directories and `0600` files.

## Retain a compact binding

For **NONE**, retain only the scoped choice/reason in the existing context. For an
external journal, retain these non-secret fields alongside the original work:

- Development scope and original project/run/task identities, where applicable.
- Verified endpoint, journal ID and actual host/launcher/connection binding.
- Owner, worker and chief `credential_ref` values for the operations needed.
- Consumer identity and saved cursor for each reader, never one shared read head.
- Actual expiry, size limit and observed remaining capacity.
- Original request/operation IDs and receipts needed to reconcile uncertain writes.

These are context fields, not new CLI flags or a mandatory per-command form.
Do not require an unneeded global credential in a worker's package.

## Read, append and resume

Read after the consumer's acknowledged cursor, process the page and explicitly
ACK its returned position. A read's next_cursor alone is not saved acceptance.
Keep other readers' positions independent. Consumer IDs are logical positions
within a journal key's scope, not separate security principals. Reading a record
does not accept a result. Preserve technical outcomes, useful artifacts and
review decisions as distinct evidence under the existing canonical workflow.

Use the service's supported idempotency/revision controls for writes. Reconcile a
lost response by its original request and journal identity before retrying. Never
create a replacement journal merely because a create response or read was lost.
Verify the existing journal's owner scope, expiry and capacity on resume. Reads
must not be treated as renewal; use an explicit permitted renewal when needed.

Keep the canonical run, ownership, original attempts, deadlines, durable intents
and acceptance in their existing owning records. The temporary external journal
does not waive these rules, move historical runs or establish a background worker.

## Expiry and release

Use the service's actual expiry and quotas, not assumed defaults. Export required
continuation evidence to the existing approved durable destination before expiry
or deletion, and record its receipt. An expired or full journal holds only the
dependent exchange; it does not authorize deleting other data or forgetting an
uncertain operation. Record any supported replacement explicitly with its link
to the original journal rather than silently resetting history or cursors.

Let the chief manage or delete only the journal it owns under the task's existing
authority. Preserve canonical records and any evidence still needed for recovery.
