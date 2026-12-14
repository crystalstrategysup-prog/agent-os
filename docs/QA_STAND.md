# QA stand and approach review

AgentOS includes the portable Crystal QA stand through `agentos qa`. Its canonical
source is `modules/qa`; the checked package delivery is `resources/qa`. Project
adapters, private host paths, credentials, queues, resource records and results
stay outside the immutable package. The worker uses Python 3.9+ on POSIX;
Foundation uses Python 3.11+. Browser engines, Android SDK, Xcode, simulators,
databases and physical devices are separately installed executor capabilities.

To check a changed connection, run
`agentos qa run --project ./qa --out ./qa-runs --profile light` with a bound
adapter and inspect the scenario evidence. An unbound template stays NOT_RUN.
At acceptance run the full agreed matrix, retaining unavailable targets and
the owner of each outstanding check. Keep the original criterion across retries.

## Start with the agreed product and platform scope

Reuse the project's existing adapter and matrix. For a new adapter, select the
platforms from the agreed product scope, never from whichever executor happens
to be online. A web product needs its agreed browsers/viewports; a native product
also needs its declared OS, architecture, version and device classes. Browser
viewport emulation, an OS simulator and a physical phone are distinct targets.
Do not infer new product promises from a generic template. Ask only when a
material target choice cannot be restored from the current project.

```
agentos qa init --project-id example --directory ./qa --platform web
agentos qa doctor --project ./qa
agentos qa plan --project ./qa --out ./qa-runs --profile light
agentos qa run --project ./qa --out ./qa-runs --profile light
agentos qa run --project ./qa --out ./qa-runs --profile full
agentos qa gate ./qa-runs/RUN_ID
```

`init` creates a new, explicit project directory and refuses an existing one.
It does not overwrite project source, install dependencies or start a service.
Configure the adapter's product paths, tools and private inputs in that project's
normal overlay. An unbound template reports NOT_RUN. Android build checks use
the project's Gradle wrapper and require actual APK/test evidence; installing
an SDK or accepting a package licence is not an implicit effect of planning.

The **light** profile selects the connected increment's fast checks. Every
excluded full-matrix obligation remains visible as deferred. A successful light
stage does not yield a complete product-release PASS. The **full** profile runs
the selected project's full matrix; an unavailable environment stays NOT_RUN.
Explicit platform filters remain recorded selections and retain deferred
obligations. Never remove required rows to obtain a green result.

Keep the current development choice through `--development-level` and
`--development-scope`, or the existing typed project goal. A QA profile is not
a new development level or a replacement for Atlas MINIMAL/FULL:

| Level | Use of the common stand |
| --- | --- |
| Diagnostic 0 | Inspect current source, executors, matrix, evidence and repeated obstacles; return to the saved 1–5 choice. |
| 1 | Connect the modular whole, explicit stubs and useful error/debug output; check the changed connection. |
| 2 | Exercise main component boundaries and shared inputs/outputs. |
| 3 | Exercise a coherent working stage and a light end-to-end scenario. |
| 4 | Add the selected contracts and material failure/recovery cases. |
| 5 | Check each meaningful step immediately within the whole plan. |

All levels keep the agreed matrix and reconsider a disproved approach. Full
acceptance belongs to its declared release/transfer milestone; it is not a new
requirement to run every platform after every helper edit.

## Plan, execute and combine workers

Plans seal project/target/case identities, required rows, adapter and fixture
hashes, expected artifact/environment, retry bounds and worker bindings before
execution. Pass `--project` explicitly; there is no private built-in project or
automatic scan of unrelated roots. `--out` identifies owned external state.

```
agentos qa plan --project ./qa --out ./qa-runs --profile full \
  --bind-worker native=BUILD_HOST
agentos qa --python /path/to/worker-python worker --project ./qa \
  --plan ./qa-runs/RUN_ID/plan.json --worker-id native --out ./worker-runs
agentos qa collect ./qa-runs/RUN_ID --from ./worker-runs/RUN_ID --worker-id native
agentos qa report ./qa-runs/RUN_ID
```

`agentos qa --help` lists Foundation options and worker commands. Use
`agentos qa run --help` for execution options or `agentos qa approach --help`
for the standalone evaluator. `plan --preview` prints the selected plan and its
active-job digest without creating a run, acquiring a resource or starting an
adapter.

The interpreter path is an explicit executable argument, never shell text. Its
toolchain must be qualified independently; selecting another Python does not
install it. Existing authorized transport delivers the exact plan, adapter and
receipt bundle. The stand does not create SSH permissions or arbitrary remote
shell access. The v1 `attach`/`provision` field is preserved for adapters; it is
not a universal OS/device provisioning implementation.

The gate recomputes results from sealed plans, child receipts and primary files.
A missing required result, byte mismatch, conflicting worker delivery, FLAKY
retry or unknown recovery prevents full PASS. A successful transport exit is
not a passed product matrix. `observe` and `gate` are read-only; `report` writes
JSON/HTML/Allure views into the selected run. No output is written into the
installed module. `release_authorized` remains false: QA evidence does not grant
deployment, account, network or data mutation rights.

## Reconsider the implementation before repeating the same obstacle

The user outcome is fixed; a library, journal, helper, process topology or test
method is a replaceable means unless an actual contract requires it. A STOP
must have an owning source, current reason and exact affected scope. A journal
entry is historical evidence unless it also represents an unresolved operation
or a still-applicable protection. Never clear such evidence to obtain permission.

`plan`, `run`, `gate`, `observe` and `report` attach an approach review through
the existing `agent_os.investigation.approach_decision`. It compares the same
criterion and meaningful reached boundary across builds. Re-reading one receipt
is not another experiment. A new build, checksum or test count is not progress
on an unmet user criterion. A contradiction, an implementation restriction or
repeated unchanged failure/blockage requests a new discriminating probe.

The default review inspects up to 256 directory entries in the output parent
and selects at most eight sibling plan files by recent modification time.
Repeated `--history RUN_DIR` options select up to eight explicit runs. The
review rechecks their primary receipts and files. Historical comparison uses a
run only when its plan and all observed attempt finishes have timezone-aware
timestamps strictly before the current plan's creation. Unknown or later times
are reported. A plan with no attempts and a profile deferral contribute no
experiments. A real NOT_RUN receipt can identify a missing prerequisite. The
review emits one decision per active scenario, including the final FLAKY result
after a successful retry. The history window is always partial.

At a real decision point, reuse the existing plan's alternative mechanisms,
predictions and active effect boundaries. Pass them as `--approach-context FILE`
with `scenarios` keyed by the exact `project/target/case`. This is one compact
record for the affected scenario. Declare its stable `mechanism` and optional
human-readable `goal` in the project's matrix pair so the sealed plan carries
them across builds. Historical pairs without a mechanism use
`adapter/PROJECT/TARGET/CASE` for a comparison of that scenario. The report
flags this limit and any difference between the context's proposed mechanism
and the observed plan identity. It retains the original receipt attribution.

The standalone read-only entry uses an approach record directly.

```
agentos qa approach --input approach.json
```

An approach record contains `goal`, `criterion`, `current: {mechanism, scope}`
and optional `observations`, `alternatives`, `boundaries`. Observations identify
the criterion, mechanism, outcome, meaningful `frontier` and primary `evidence`.
An alternative identifies mechanism/scope, a concrete `probe`, its predicted
result in `prediction` and `exit_when`. Compare materially different mechanisms at equivalent
useful work; three cosmetic variants are not three alternatives. A relevant
reference implementation, a smaller independent stand and a redesigned owner
or state model are possible choices, not a compulsory list for every task.

| Decision | Next action |
| --- | --- |
| CONTINUE | Take the next justified step; do not invent an architectural crisis. |
| CRITERION_OBSERVED | Preserve the scoped observation; inspect the parent/user path as required. |
| REFRAME | Restore the goal and blocker source/scope; identify another discriminating probe. |
| COMPARE | Review the proposed independent probe, execute within actual authority, then reconnect its result. |
| HOLD | Preserve the exact protected/unknown-authority scope; continue independent permitted work. |
| RECONCILE | Read the original uncertain operation and actual state; keep its identity and do not replay it. |

Every proposed probe still requires the executor's existing authority. For
`run`, the façade previews the actual active jobs. For a distributed `worker`,
it reads the sealed plan and selects that worker's assigned jobs. Both check
restrictions before adapter execution and pass a digest of the reviewed jobs
to the executor. In a mixed batch the independent jobs execute in the same
requested matrix. Held jobs return NOT_RUN with their original boundary
references before acquiring a lease or invoking their adapter. A required
held job keeps the full gate BLOCKED. If all selected jobs are held the façade
returns `QA_SCOPED_EFFECT_HELD` before starting an adapter or creating the run.
An available comparison probe leaves protections on the current job in force.

Each boundary records its `kind`, `scope` and owning `reference`.
`protected` and `unknown_authority` hold their applicable effects.
`unknown_effect` retains the original operation to reconcile.
`implementation` marks a revisable design decision. Scope components preserve
case. A named scope such as `device/A` overlaps its parents and children,
including other jobs explicitly bound to that effect. In one approach record,
`*` covers every route in that scenario. Inside `scenarios[X]` it covers X;
independent scenarios retain their own scopes.

For a receipt reporting recovery UNKNOWN, the operation reference is
`RUN_ID/RECEIPT_ID`. Where an exclusive resource is bound, this reference is
also its primary holder identity. A live preflight compares the original
receipt's worker hostname and sealed resource ID to the selected job's bound
host and resource. A match holds that resource, including its use by another
scenario. A different bound resource can proceed. An earlier UNKNOWN without
a verified binding stays visible under `open_recoveries` for the corresponding
scenario. A later success, a matching scenario name or a newly chosen scope
label cannot settle the original operation or establish a shared resource.

The live preflight uses readable evidence within the selected history window
even when the receipts' clock order is uncertain. That window cannot establish
that a resource is clear. Its owner and existing lease or quarantine retain
authority. The façade provides no quarantine-clear operation. Reconcile the
original holder at its owning source before resuming a covered effect. Record
the chosen alternative and observed result in the existing plan.
If no alternative is justified, record why and the observation that could
change that decision. Do not manufacture another STOP merely to require a form.

For Crystal Microscope, zoom back to the user goal and state/ownership model when
the current mechanism is disproved or makes no meaningful progress. Inspecting
more functions inside the same assumption is not automatically a useful next
experiment. Compare the selected mechanisms on the same inputs, rights, data,
recovery and parent result before claiming that one solves the problem.

## Runtime migration and rollback

First use the installed candidate to re-evaluate historical full run bundles;
a summary JSON is insufficient. Keep historical run IDs and sealed bytes intact.
Qualify the changed import/interpreter boundary and a new isolated job, including
missing dependencies, corrupt evidence, retry, UNKNOWN and resource quarantine.
Do not replay old product runs merely to demonstrate a new package installation.

Immediately before switching a live watcher/worker, read its actual source,
configuration, queue, in-flight IDs, process identity and current writer. Retain
its private adapters and Python until their replacement is qualified. Drain an
owned job or reconcile its exact uncertain state, then use the existing service
manager to switch the one executor for that project scope. Never create a second
watcher/consumer. An active process may retain old code after `current` changes.

Rollback Foundation and the separately selected worker runtime independently.
Retain the previous version, private inputs, queue, receipts and resource states.
An UNKNOWN lease cannot be freed by age or reset with a new job ID. Read back the
selected version and observe a new permitted action before claiming adoption.
Use the existing runbook for restart policy, permissions and transport; this
module does not install hooks or change TCC, signing, firewall or network rights.

## Verification and limits

Run `tools/sync_qa_resources.py` for source/package parity and `agentos modules
check` for runtime pins. Release packaging checks both. The upstream v1 protocol
and real portable implementation are retained; project evidence and private
configuration do not belong in the public module.

Missing Windows/native/device drivers remain explicit. POSIX process groups and
resource locking are not a Windows executor. Android build/unit results do not
establish installation, device UI, camera, radio, VPN routes or DNS recovery.
Those require the appropriate declared adapter and actual environment. See the
official [Android command-line build guide](https://developer.android.com/build/building-cmdline)
and [SDK manager guide](https://developer.android.com/tools/sdkmanager) for the
toolchain's own contracts. Integration acceptance and each product's remaining
coverage are separate results.
