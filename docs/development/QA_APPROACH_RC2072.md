# rc2072 stage: integrated QA and approach reconsideration

## Goal and baseline

Continue the accepted rc2071 Foundation. Integrate the existing portable Crystal
QA stand and make approach reconsideration part of actual planning/reporting.
Retain development level 3 in this stage; the temporary diagnostic pass has
identified the relevant source, mechanisms and concrete next checks.

The prior `repeat_decision` only reacts to two identical failures under one exact
input key. It was not called by QA/project execution. A new build or repeated
blockage could therefore leave the same user criterion unmet without selecting
another mechanism. The existing frozen laws already require alternatives and
useful progress. Their bytes and protection checks remain unchanged.

## Architecture and ownership

- Canonical generic QA code: `modules/qa`, checked package mirror under
  `src/agent_os/resources/qa`. No private adapters or host defaults are shipped.
- Foundation CLI/process boundary: `src/agent_os/qa_module.py`.
- Existing investigation owner: `src/agent_os/investigation.py` gains a bounded,
  read-only approach decision without changing its older APIs.
- Project source owns its matrix, scenarios and adapter; private overlay owns
  executor paths and inputs. Existing runs retain their identities and bytes.
- One coordinator integrates independently reviewed changes. Current product
  writers and uncertain external effects retain their own authority boundaries.

## Acceptance

1. Installed CLI can independently re-evaluate complete old v1 run bundles and
   reproduce their counts/blocked status without rewriting primary evidence.
2. New isolated local/distributed work follows exact plan, worker, artifact and
   input bindings; malformed or conflicting evidence cannot become PASS.
3. Light and platform-selected execution keep full declared obligations visible.
   Unavailable/deferred required targets cannot produce a complete release PASS.
4. Saved level/scope survives planning and does not become a readiness percentage.
5. Repeated lack of progress across builds and a disproved mechanism cause a
   concrete reconsideration; duplicate reads, a different criterion or useful
   new evidence do not manufacture another failed experiment.
6. Protected and unknown effects retain exact scope/identity. Reconsideration
   does not authorize replay, clear a resource lease or relabel old evidence.
7. Package pins, canonical mirrors, bounded guidance, relevant regressions and
   frozen-law verification pass on the release source and installed wheel.
8. Publication, installation and observed worker adoption have distinct evidence;
   rollout preserves private configuration, existing queues and rollback.

## Checks and limits

Use actual historical evidence as the compatibility oracle, plus isolated
counterexamples for selection, wrong worker/source, corrupt/conflicting results,
retry/UNKNOWN and source/package drift. Review the assembled implementation,
not just individual helpers. Do not run unrelated high-volume tests merely to
increase a count.

The portable core is POSIX; a qualified native Windows executor is separate work.
Android requires a real JDK/SDK and product inputs. Browser source probes,
simulators and physical-device coverage remain distinct. No result here makes
unfinished product acceptance complete or grants production mutation authority.

Rollback selects the retained Foundation and worker versions independently.
No old run, private configuration, protected evidence or UNKNOWN operation is
deleted, rewritten or reset as part of the change.
