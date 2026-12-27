# Guarded session contracts

## Blocked goal succession

The optional `--succession-plan` input provides current role, Goal, activity, work and handover observations to the local `succession_plan` review. Invalid requests return `invalid_succession_plan`. Its decisions grant no execution authority. The architect may review hourly without a Goal. Each supervisor manages only direct reports. A blocked Goal permits replacement only after independent work and handover prerequisites are established. A verified successor has a distinct session, a fresh active Goal, receipt and observed start before archival of the former session. Preserve uncertain attempts and single-writer ownership.


## Outcome delivery · rc2096

The optional --delivery-plan reads agentos.delivery/v1. Each lane names a unique criterion in the existing verification plan. Worker settings are reported independently. A second configuration of the same recipe requires its own proof. Unknown effects and missing observations stay open.

## Current board evidence · rc2095

Optional board_review indicates a label disagreement and carries only build labels. It grants no authority. Execution settings require a worker-specific turn. Missing or copied settings remain unknown.

## Adaptive coordination · rc2094

Add advisory capacity to the active sessions next/poll view for roadmaps. Preserve existing actions and event formats. Bind each recommendation to revision, visible blockers and ownership. A repeated read is never a second sample. Keep fixed team profiles, writer exclusions, qualification, authority and delivery receipts.

## Bounded verification · rc2093

The optional --verification-plan JSON command in agent_os.investigation accepts agentos.verification/v1. Invalid records are blocked. The planner never performs a check, changes a client setting or accepts a release. Existing planning interfaces and retained runs keep their meaning.

Keep explicit schema identities and mirrored packaged resources. The existing CLI and session-discovery contracts remain compatible; a legacy launch lacking required qualification must return a clear unsupported/unknown outcome instead of dispatching work.

The new request binds exact executor/version, inherited settings, workspace, required capabilities, original goal/acceptance/answers and current authority. Only configuration reads, bounded model-list pagination, thread start without override setters and exact text turns are allowed. Match canonical model identifiers; retain an unconfigured provider as unconfigured until actual startup identifies it. Never guess defaults or silently change model, provider, auth or permissions.

Admission receipts distinguish configuration, startup, tool probes, delivery and semantic acceptance. Screen identity includes actual PID/STY/socket/workspace and current connection; continuation rechecks these facts and the retained goal. A durable user event followed by a non-user event proves message acceptance only. Missing facts remain UNKNOWN.

Sources: docs/CONTRACTS.md, schemas/cli-contract-v1.json and the reviewed public launcher/context contract. Public contracts contain no owner/host values.

### Succession observation fields

Supply a single consistent snapshot. Each ready ID belongs to exactly one role. Use distinct IDs for supervisory and subordinate work. Preserve the same blockage ID across retries. A paused supervisor holds the branch. After supervisor retirement rebind the role to the verified successor before assigning descendants.

For a blocked role the optional handover object records current verified documentation, old effects reconciled, old writer released, durable attempt history and observed successor. Example after transfer:

```json
{"docs_current":true,"reconciled":true,"old_retired":true,"attempted_blockages":["release-window"],"successor":{"session":"development-new","goal":"active","fresh_goal":true,"ack":true,"started":true}}
```

Use null for an absent successor. Record the attempt against the stable role and blockage before launching. An uncertain launch must be reconciled using that record. A fresh Goal requires a distinct verified identity and the original remaining objective. Receipt alone is insufficient. With unknown ownership or an unavailable supervisor, reconcile before dispatch. A review is a recommendation and cannot enforce a lease.
