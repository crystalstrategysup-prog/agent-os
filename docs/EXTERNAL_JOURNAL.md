# Optional external journal

Contract: `agentos.external-journal/v1`. This public protocol connects AgentOS
coordination to an explicitly selected temporary shared journal. Its normative
entry is **Optional external journal** in [PROCESS](PROCESS.md#optional-external-journal).
Read that actual body with `agentos workflow guidance --method external-journal`,
retaining the current development level/scope. Read this operational contract
before using the external branch; a title, hash or ACK alone is not pickup.

## Contents

- [Select at development entry](#select-at-development-entry)
- [Discover the current owner's binding](#discover-the-current-owners-binding)
- [Create and delegate credentials](#create-and-delegate-credentials)
- [Read, ACK and resume](#read-ack-and-resume)
- [Reconcile uncertain operations](#reconcile-uncertain-operations)
- [State, expiry, quotas and closeout](#state-expiry-quotas-and-closeout)
- [Host launcher and knowledge correction](#host-launcher-and-knowledge-correction)
- [Release and adoption boundary](#release-and-adoption-boundary)

## Select at development entry

Default to **NONE**. Keep the existing project/task records. This choice makes
no journal network call, requests no credential, creates no journal and starts
no service. An installed client or configured endpoint does not change it.
Select an external journal only when both conditions hold:

1. The execution plan uses terminal Codex on another host.
2. This development scope needs shared state across that host boundary.

Resolve the actual project/executor bindings; ChatGPT being a cloud service is
not sufficient evidence. A browser Chat/Work, native child, same-host terminal
task or ordinary question alone does not select the service. Record the scoped
choice and reason in the existing development context, without a second intake
or settings register. Existing authorization needs no approval per request.

Reuse the choice for later commands and turns. On resume or Chief handoff retain
the original journal, consumers and unresolved operations. Reconsider when the
host arrangement, shared-state need or owner instruction changes; record why.
A replacement, when actually needed and permitted, has an explicit relationship
to the original journal. It never silently resets history or cursors.

The canonical run, task IDs, durable intents, writers, deadlines, result review
and acceptance retain their existing owners. This journal does not replace
`agentos sessions`, its result inbox or archive. Existing runs retain their
published protocol; installing this feature migrates nothing and creates no
background worker, timer or service.

## Discover the current owner's binding

Read the selected owner/host knowledge and actual service contract. Verify the
endpoint, supported client/API, tenant, access route and current permissions.
Use the chosen owner's provisioned credentials and authorized environment. A friend's
AgentOS installation has no default route to another owner's account or host.
Public core carries this protocol and client; private configuration carries
endpoint, tenant, credential references, installation paths and host launcher.

No deployment, reachable endpoint or permission follows from a documentation
example. Missing access holds only the dependent exchange: name the exact
missing input, preserve the pending intent and continue independent authorized
work. Do not create a service, anonymous account, credential or alternate
transport as a side effect of selecting development work.

Retain a compact non-secret binding alongside the original work:

- scope/reason and original project/run/task identities;
- service contract/version, verified endpoint, tenant and journal ID;
- role-appropriate `credential_ref` and client-directory references;
- stable consumer IDs and their acknowledged cursors;
- actual expiry, applicable limits and known remaining capacity;
- original request/operation IDs, protected request bundles and receipts needed
  for reconciliation, plus any accepted export reference.

Reuse fields already owned by that context. These are continuation facts, not
new CLI flags or a form required for every command. Store only references to
secrets. Do not give the worker the coordinator's full binding or credentials.

## Create and delegate credentials

`agentos journal` dispatches the bundled client. Read `agentos journal --help`
and the selected service's contract before use. Production remote transport
uses HTTPS with certificate/hostname verification and refuses redirects.
Plain HTTP is confined to explicit literal-loopback test mode; it is not a
fallback for a failed production connection.

| Role | Rights in the compatible private-journal service |
|---|---|
| Trusted local service administrator | Provision/disable a tenant and run GC through existing OS authority; no anonymous HTTP administration |
| Tenant creator / coordinator | Create journals within its tenant |
| Journal Chief | Read, append, ACK, state CAS, explicit renew, export and delete |
| Journal worker | Read, append and ACK named consumers within that journal |

Each journal has independent random 256-bit worker and Chief keys. The server
stores key digests; the client intentionally keeps usable credentials in private
files. Tenant activity and journal/tenant key scope are checked for every action.
A bearer credential proves its scoped rights, not a human/model identity.
The service OS administrator remains trusted; this is not encryption from that
administrator. A consumer ID is a logical cursor, not an additional principal:
holders of a journal key can select its consumer names. Use stable distinct IDs
for collaborating readers without claiming per-consumer authorization.

Obtain a tenant's creator file through the administrator's already authorized
protected route. Never reuse another tenant's creator or distribute it to workers.
Bundled `agentos journal` requires Foundation Python 3.11+ on POSIX and verifies ownership,
`0700` directories, `0600` credential files and symlink restrictions. Windows
credential protection is not implemented by this client.

Before its first create request the client generates and saves the request ID,
both journal keys and request options in a private request bundle. Only then
may it send create. On success it writes separate worker/Chief files containing
their endpoint, tenant, journal ID and respective key. Stdout contains IDs,
expiry and file paths, never keys. An unchanged retry reuses that saved bundle.

Substitute existing approved private paths in these examples. The creator file
already contains the chosen HTTPS endpoint:

```bash
agentos journal --client-dir /private/journal-client create \
  --creator-file /private/creator.json \
  --request-file /private/journal-client/credentials/task-one.json

agentos journal append --credentials /private/worker.json \
  --request-id result-001 --input result.json
```

Ordinary cross-host creation uses remote mode **without `--store`**; that flag
selects a local administrative store. Keep the creator file, Chief file and full
create bundle with the coordinator. Transfer only the journal-scoped worker
file and portable client to the worker using an authorized protected channel.
Do not place keys in URLs, command-line arguments, source, logs or journal events.

The server cannot recover a raw key from its digest. The original request bundle
can reconstruct split files through the supported replay window; the current
service has no key recovery/rotation API when all client copies are lost. Do
not promise recovery or create a second journal under the guise of a retry.

## Read, ACK and resume

Read bounded pages after the reader's acknowledged server cursor. The returned
`next_cursor` is a candidate position until processing and explicit ACK succeed.
Read alone never advances it, renews expiry or accepts the work result.

```bash
agentos journal read --credentials /private/chief.json --consumer chief --limit 100
agentos journal ack --credentials /private/chief.json --consumer chief --seq 4
```

Replace `4` with the processed page's actual position. Before ACK, preserve the
needed result/disposition in its owning work context. Keep independent readers'
positions separate. `read --after N` explicitly replays from N without replacing
the saved ACK. Reconcile a lost ACK using the actual cursor; never regress it.

On continuation read the retained binding, validate tenant/journal access and
expiry, recover the same consumer and reconcile original uncertain attempts.
Do not allocate a journal per chat, worker command or session restart. Technical
receipt, semantic acceptance, GO and writer handoff remain separate facts.

## Reconcile uncertain operations

The client reports a mutation with a lost, malformed or unexplained server-error
response as `transport_outcome_unknown`. The effect may already be committed.
Retain the original request identity, body/options, credential references and
receipt state. Do not infer failure from missing output or switch identities to
bypass a conflict. Retries are bounded by the actual operation's contract.

| Operation | Safe continuation after an uncertain response |
|---|---|
| Create | Repeat the same request-file and options; the same tenant/request returns the original journal ID. Different payload conflicts. |
| Append | Reuse the same request ID and canonical body; receive the original receipt. Different body conflicts. |
| Read | Repeat from the same acknowledged cursor; processing and ACK remain explicit. |
| ACK | Read the stored cursor or retry the original position; do not overwrite a later cursor. |
| State | Read state/revision and reconcile the original intent; a stale revision does not establish which write happened. |
| Renew | Read expiry before another request; repeating a TTL relative to a later time can extend it again. |
| Delete | Preserve intent and credentials until the original outcome is established. Authentication failure alone does not prove deletion. |

Create IDs use `c1.<unix_ms>.<random128bits>` and are saved before networking.
The compatible service's replay window is seven days with at most five minutes
future clock skew. Replacing the timestamp creates a different request. Deleted
or expired creation requests remain bounded tombstones until the window ends;
the original expired ID is still rejected after metadata GC and never resurrects
the journal. A create replay's deleted/expired status is not a usable journal.

Append receipts bind original `seq`, content `revision` and time. Events are
append-only with monotonic sequence. State is a separate mutable snapshot;
Chief state writes require `expected_revision`, and append can optionally use
the same guard. Append/state advance content revision; read, ACK and renew do
not. A conflict requires inspection/rebasing of the intended change, never an
automatic replacement with the latest revision. The create/append replay
guarantee does not give every operation the same idempotency semantics.

## State, expiry, quotas and closeout

```bash
agentos journal state --credentials /private/chief.json \
  --expected-revision 7 --input state.json
agentos journal renew --credentials /private/chief.json --seconds 604800
agentos journal export --credentials /private/chief.json --output /private/export.json
agentos journal delete --credentials /private/chief.json
```

Use the observed revision and permitted TTL, not the example numbers as current
facts. Export uses one consistent state/events/cursors/revision snapshot. Check
the exact UTF-8 JSON bytes, SHA-256 and revision; the HTTPS client also validates
the response digest/revision headers. This integrity receipt does not replace
semantic review. Save required evidence to the task's approved durable
destination before expiry or delete, then record its verified receipt.

Read actual expiry and the selected service's limit policy. The compatible
implementation defaults are fixed 72 hours, explicit Chief renew up to seven
days from now, and a hard cap of 30 days from creation. Reads, append, state and
ACK do not extend life. Expiry rejects dependent operations immediately; GC
removes expired rows separately. Chief may delete an expired journal while its
record still exists. An expired/full journal preserves the dependent hold and
UNKNOWN recovery obligations; it grants no cleanup authority elsewhere.

Default logical limits are 10 MiB per journal; 64 KiB event/state payload;
68 KiB HTTP request envelope; one MiB per page and up to 1000 events; 25 active
journals/100 MiB per tenant and 100/256 MiB globally. Create metadata is bounded
per tenant and globally. These are service defaults, not universal constants.
Where aggregate remaining capacity is not exposed, retain UNKNOWN. Logical
payload accounting is not a physical disk or RAM quota: database pages/indexes,
transaction files, response buffers and exported copies have separate costs.

Delete and expiry do not promise forensic erasure or removal of files on an
offline client. Confirmed remote delete cleans only the client's registered
credential files whose bytes still match their recorded digests. Creator files,
exports, foreign/changed files and unmanaged request bundles are retained for
their owner. Unknown mutation outcomes never trigger automatic evidence cleanup.

## Host launcher and knowledge correction

Before Codex launch, read the effective main host agent file: `AGENTS.override.md`
when applicable, otherwise `AGENTS.md`, and its current knowledge route. A special
launcher must be declared or explicitly routed there; details may live in the
host's existing canon/profile. Without an override, ordinary Codex in the current
authorized environment is valid; SSH, profiles and a custom wrapper are not
prerequisites. Verify any configured launcher path/capabilities, saved execution
binding and permissions. PATH presence alone does not prove the saved launcher.
Preserve that owner's wrapper/proxy/auth settings; no new rights or permission
to change them follows from this method.

When a host-specific feature or correction is confirmed, update the existing
common knowledge on that same host with date, source/owner instruction, scope
and validation. Distinguish owner-confirmed policy, live observation, documented
claims and inference; launcher presence alone cannot establish a network error's
cause. Preserve writer ownership, permissions and history, guard the exact
preimage and read back the result. Follow the existing publication mechanism:
for selected profile changes, refresh `profiles inventory`, repeat the retained
`profiles select` with the new digest, then read actual `profiles context` text.
Other owners use their supported local mechanism. Do not edit managed mirrors
independently, accept unrelated drift or create competing knowledge journals.

## Release and adoption boundary

`agentos work identity` exposes the shipped Work skill's version, build identity
and digest of actual files. `agentos work bundle --output work.zip` explicitly
exports the portable skill. Reading identity/help/guidance contacts no journal.
The package contains no production endpoint, owner account, credentials, private
hostnames or archive mount. Versioned publication, installation, source reading
and observed application are separate evidence layers.

New Chief source delivery includes this method's actual bounded body alongside
Work identity. It does not rewrite frozen historical bootstrap snapshots.
Readers reuse the applicable contract and recorded choice on resume; they do
not relabel a late instruction as the original first message. Existing sessions
need observed pickup at the next permitted boundary; no automatic restart or
retroactive acceptance follows from the new package.
