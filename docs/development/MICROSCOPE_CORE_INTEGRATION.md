# Crystal Microscope core integration

## Goal and current scope

Make Crystal Microscope a built-in AgentOS module, available from the ordinary
CLI and engineering context without a separate skill installation. Retain the
portable skill, existing profile format and the distinction between structural
validation and verified observations.

Development level: **3**, scoped to this connected integration. The existing
canonical source improvement route in `AGENT_IMPROVEMENTS.md` remains the delivery
route; this change does not initialize another Atlas registry or session journal.
The isolated source baseline is `3447679946ee7078cd43ec24dd3bb6eae6982709`.
The installed rc2078 successor was reconciled against the published rc2077
package. Its only functional change is the bounded 17 KiB allowance for the
existing project-development section. This integration preserves that correction
and uses **0.8.0rc2079**, without replacing rc2078 or modifying prior releases.

## Connected implementation

1. Promote the existing portable engine into an explicitly owned packaged module.
   Keep one authored engine and mechanically checked portable delivery bytes.
2. Add `agentos microscope status|validate|render|extract` before ordinary owner
   configuration or update processing. Verify the module before loading its code.
3. Register the module and its required files in the existing module catalog;
   include source/delivery parity in the normal release checks.
4. Include a compact built-in Microscope descriptor in ordinary engineering
   guidance and context. Preserve the existing goal, scope, development level,
   diagnostic return choice and context-integrity checks.
5. Document the interfaces, explicit file effects and continued standalone use.
   Frozen Solution integrity and WORK_ENVIRONMENT bytes remain the retained law.

The instrument works on explicitly supplied profiles and existing project
records. Loading guidance neither collects runtime data nor creates another
task, map, permission record or journal. Profile truth and project readiness
remain outside structural validation.

## Acceptance

- A wheel installed into an isolated environment, without source checkout or
  separately installed skills, supports the native CLI and module integrity check.
- A profile containing explicit unknowns, zeros and extension fields survives
  native render/extract with its exact original bytes.
- The standalone skill retains its existing Python-only entry and format.
- Missing module identity, missing required pins, corrupted engine and
  source/portable drift are rejected before unverified engine execution.
- Invalid inputs and conflicting output names preserve existing files; local
  operations do not initialize user state or invoke network/update/collector paths.
- Default engineering routes carry the built-in descriptor and saved scope;
  ordinary read-only routes and current capsule verification retain their meaning.
- Source, package, installation and observed use are recorded separately, with
  concrete remaining limitations rather than an unqualified project PASS.

## Work ownership and verification

The integration coordinator owns the isolated branch, shared documentation,
release checks and final integration. Runtime implementation, context integration
and independent acceptance have disjoint file ownership. Each contribution is
reviewed against the criteria above before the source is published through a PR.

Use the existing tests and one isolated installed-package scenario. Add tests
only for the new boundaries and the identified negative cases. Retain baseline
defects separately and repair a baseline defect when it blocks the declared path.

## Resources and continuation

The owned run root contains the isolated Git checkout, bounded build/test output
and acceptance evidence. Estimated remaining peak is below 1 GiB; the initial
volume observation provided over 12 GiB and over one million available inodes.
Recheck before packaging if simultaneous work materially changes that budget.
Source is retained by Git publication. Reproducible environments may be released
after acceptance; required evidence is retained through delivery and readback.

## Source acceptance record

The connected implementation is complete. The native module is version **1.0.0**
and the distribution is **0.8.0rc2079**. Seven required module resources are
checked; the canonical engine and standalone delivery are byte-identical.
Default engineering guidance includes the verified descriptor, and the existing
context receipt covers its actual engine hash. Selected method bodies, saved
development levels and diagnostic return choices retain their existing meaning.

The final combined source regression passed 205 tests and 6 subtests, covering
the module, existing
portable engine, guidance, context, native CLI, bounds and release references.
Independent reviews covered the native module and context integration. Review
identified the global `--home=PATH` / `--user-home=PATH` dispatch case; its owning
CLI boundary is corrected and independently rechecked in all four supported
forms without owner-state discovery or update checks.

The installed-package acceptance uses a fresh virtual environment, unrelated
working directory and empty HOME, with no separately installed skill. It checks
native help/status/module inventory, exact-byte validate/render/extract,
conflicting outputs and malformed input, default and explicit method guidance,
and standalone execution without site-packages. Acceptance passed again against
the final wheel after the reviewed CLI correction, including the installed
equals-form global arguments. The unchanged official managed installer also
passes its isolated install, update, rollback and reactivation fixture with this
wheel, preserving the user sentinel. That fixture uses a synthetic predecessor;
it does not establish actual host activation or private overlay import.
Release pinning and the clean
source export establish the final artifact identity independently of this record.

Public validation, Atlas and Microscope delivery parity, coordinator document
pins and the frozen-law guard are required before publication. A stale packaged
BROWSER_SURFACES mirror is synchronized to the already accepted canonical
document; this does not introduce a new browser policy. Frozen PROCESS and
WORK_ENVIRONMENT source bytes remain unchanged.

No new profiler or collector is started. Profile structural correctness does not
verify measurements, research claims or product acceptance. This acceptance does
not certify browser interaction, automatic fleet rollout or code already loaded
by existing sessions. Source publication uses the canonical branch/PR route;
the annotated release tag and public manifest identify publication separately.
Managed installation and any observed session adoption require their own readback.

The owned checkout and reproducible build environment are retained by the
integration coordinator through publication and handoff. Release artifacts are
retained until the canonical release accepts them and downloaded hashes match.
Unrelated workspaces, installed predecessors and active journals remain outside
this run's cleanup scope.
