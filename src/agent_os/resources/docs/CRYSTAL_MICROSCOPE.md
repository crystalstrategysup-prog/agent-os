# Crystal Microscope

## Purpose and place in AgentOS

Crystal Microscope connects a system's structure, the path of an actual result,
and the cost of producing it. Use it to understand an existing project, trace a
discrepancy, compare a mechanism, or explain a consequential research result.
**Lab** names the isolated experimental stand, not another development level.
The common Solution integrity laws and the bounded Crystal microscope section
of verified current PROCESS remain authoritative; load their actual body with
`agentos workflow guidance --method crystal-microscope`. This guide
explains their application; it does not replace project contracts or approval.

The method supports every project and saved development level. At level 1,
preserve a short map of the connected modular whole, useful debug and the error
journal, then zoom into the selected problem or risk. Level 3 adds the checks
needed for the connected increment; level 5 broadens immediate coverage where
the agreed task requires it. None requires cataloguing every library function
before building the first working whole. Diagnostic level 0 can use this map to
refresh a dossier, then returns to the retained 1–5 choice. Loading the method
does not enter level 0, change the saved level, or start instrumentation.

For a missing receipt, start with
`agentos microscope status --question "Where did confirmation stop?" --depth 4`.
Without a question, status describes the module. With one, it describes the
expected evidence. Collect linked events for the original operation separately.
Validate a supplied profile with `agentos microscope validate profile.json`.
Structural success leaves `claims_verified: false`. Render and extract convert
representations. Check the events and measure any claimed timing or memory cost
independently before drawing a conclusion.

## 1. Fix the question and the snapshot

Restore the original objective, accepted partial results, current writer,
selected level/scope, target environment and authority. State the question as a
decision: which boundary loses the response, which resource explains the delay,
which transformation changes the quantity, or which alternative preserves the
contract at a justified cost. For new work, describe the intended useful chain;
an invented malfunction is unnecessary.

### Choose investigation depth for one question

Depth describes the evidence needed to answer this question. Choose any of the
eight scales in section 3 at every depth. A depth-1 question can require an OS
observation. A depth-5 question can concern the user-visible result. Keep the
project's saved development level and scope when changing investigation depth
or entering and leaving a diagnostic pass.
At every depth, ground each claim in the current evidence and use an independent
reference where the claim requires one. Select a greater depth to answer a wider
question or investigate material alternatives and failure or recovery conditions.

| Depth | Expected result |
| --- | --- |
| 1 · Observation | Identify the object, one relevant observation, its source and the limit of the conclusion. |
| 2 · Boundary | Check a relevant input and output, who owns the state and what the consumer receives. |
| 3 · Scenario | Follow one identified case through the relevant transitions to the consumer's observed result. |
| 4 · Mechanism | Examine the selected transition. Test a prediction that distinguishes the proposed mechanism from a plausible alternative. |
| 5 · Independent check | Compare the explanation with independent evidence and a material counterexample, failure or recovery case. Record remaining conditions and uncertainty. |

For example, at depth 2 check that the confirmation identifier produced by one
component is the identifier its consumer reads. At depth 4 investigate a missing
confirmation by comparing the same identifier before and after a retry. Record
what would distinguish a stale read from a second write. The depth describes
requested work. Execution evidence comes from the actual observations.

```bash
agentos microscope status --question "Why is confirmation missing after retry?" --depth 4
```

This read-only command returns the question, depth and requested evidence. An
explicit question of up to 4,000 characters without a depth starts at 1. With no
question, status reports the module and its default, with an empty investigation. In an engineering goal,
carry the same selection across a handoff or resume, for example
`"microscope": {"question": "Why is confirmation missing after retry?", "depth": 4}`.
Keep this alongside the existing `goal.development` selection. A new question
can start at a different depth. The selection creates no profile, attaches no
collector and establishes no finding.

Identify the actual source revision and deployed build, relevant dependency
versions, configuration, inputs and scenario. A repository checkout is not proof
that its code is loaded. Tie runtime evidence to the executable/build identity,
process start and observation interval when available. A PID alone can be reused.
Record missing identities as UNKNOWN and narrow claims accordingly. Keep private
paths, credentials, captured payloads and project evidence in the owning project;
reusable public guidance contains only generic or synthetic examples.

Use existing records. One compact checkpoint records the question, baseline,
current evidence, candidate, accepted result, material remaining gap and next
step. A new microscope does not require a second plan, database of permissions,
full report or archive for every experiment.

Do not issue random commands, probes, edits, restarts, retries, collectors or
configuration changes merely to explore or create activity. Every action must
answer a stated question or implement an authorized correction, with a predicted
observable, bounded target/effect, expected resource cost and stop condition.
Read existing evidence first; prefer the least intrusive observation that can
distinguish live hypotheses. Use the isolated Lab to reproduce target conditions
with synthetic data where possible. Instrumentation, fault injection, replay and
system changes remain distinct effect categories and require applicable
authority. Reconcile uncertain operations by their original identity; never
repeat them under a new identity just to see what happens.

## 2. Keep three connected views

| View | Contains | Does not establish by itself |
| --- | --- | --- |
| Structure | Modules, services, dependencies, interfaces, state and ownership | That a path ran or a particular binary implements the inspected source |
| Execution | Observed events, messages, tasks, spans, calls, transitions and results | That correlation proves a cause or that the unobserved paths work |
| Cost | Explicitly scoped time, resource and work measurements | That a local saving improves the user scenario or changes production |

A containment tree is a navigation aid. Keep a separate typed graph for calls,
messages, data flow, buffer ownership, queue/wait dependencies, state transitions,
recovery and correlation. Asynchronous work, fan-in, retries, callbacks, shared
buffers and cycles cannot be faithfully reduced to one parent-child call tree.
Distinguish a source-declared relation from an observed relation and a hypothesis.

Use stable local IDs and references. Every consequential assertion should lead
to its source or evidence, with revision, scenario and limits. Evidence links
must resolve within the declared package or explicitly identify an external
source. A path or hash is an identity check, not proof of the content's truth.

## 3. Zoom as far as the question requires

| Scale | Questions to resolve |
| --- | --- |
| User result | What action, expected content, timing, error or recovery matters? |
| Deployment and trust | Which client, service, process and permission boundary actually handles it? |
| Module contract | What enters, changes, leaves and persists; who owns the data and failure? |
| Runtime path | Which request/task/queue/lock/retry executes or waits, and in which order? |
| Code | Which file, function, method, call site and branch implements the boundary? |
| Dependency | Which loaded package/version/build and its implementation are involved? |
| OS and resources | Which syscall, scheduling interval, allocation, mapping or I/O is relevant? |
| Hardware | Which supported, attributable event explains the specific CPU or memory question? |

For a selected node, record inputs, output and units; transformations and
invariants; state transitions; data ownership and lifetime; errors, cancellation,
timeouts, retry/idempotency, concurrency and recovery where relevant. Describe
only applicable contracts, and name gaps instead of filling them with prose.
HTTP OpenAPI, message schemas, ABI, CLI, in-process signatures and file formats
are different interfaces. Do not invent an HTTP/Swagger requirement for a module
that has no HTTP API.

Anchor source to a revision and symbol/signature plus a useful code range.
Follow the method actually imported or loaded, including wrappers, generated
code, foreign-function boundaries and runtime dispatch when they matter. Do not
substitute a similarly named library function. Record source/licensing and
symbol limitations. A closed dependency remains a bounded black box: inspect
its documented contract and allowed input/output observations; never invent its
internal functions or claim an unattainable complete trace.

Expand branches because an observation, material unknown or acceptance criterion
requires them. Keep the current path back to the user result visible. A thousand
nodes do not establish completeness; report coverage against a declared scenario
and component inventory, with unexplored boundaries and their consequence.

### Progressive visual magnification ×N

Use **×N** for successive visual magnification of a selected branch. N has no
fixed maximum: continue while a material question, unknown, bottleneck, acceptance
criterion or simplification opportunity requires another useful view. ×1 is the
connected whole; ×2, ×3, ×4 and later views are examples, not prescribed stages.
Stop when material attention points in the declared scope have evidence-backed
dispositions and the next decision is clear.

Keep ×N separate from investigation evidence depth 1–5 and saved development
level 1–5. Evidence depth describes the evidence required for one question; ×N
describes successive diagram magnifications. Never overload either existing
1–5 field to represent visual magnification.

At ×1 show the user outcome, connected modules, important data/control paths,
current states and principal bottlenecks or UNKNOWN. At each later ×N retain a
locator to the parent view and enlarge only the selected branch, showing actual
functions, boundaries, dependencies, transitions and measurements. Use flow
diagrams for structure/data/control flow and sequence diagrams for order, waits,
retries and hand-offs. Show the readable current diagram and explanation in chat;
do not make the owner infer architecture from internal IDs or a detached report.
Keep the overview visible so a local finding cannot hide another material branch.

Survey all branches in the declared user journey/component inventory for material
attention points; do not deepen every branch equally or claim exhaustive system
coverage. Mark each branch checked, needs attention, blocked, not applicable or
UNKNOWN, with reason and evidence. A diagram is a map of claims, not proof.

### Track movement and speed

Keep a time-stamped baseline and checkpoints in the existing journal. Track
separately: (a) product-path latency/throughput for the same useful work, (b) time
and waits at important module boundaries, and (c) project delivery velocity,
such as accepted user-visible increments per elapsed interval, open critical
blockers and blocked time. Do not combine these into one score. Comparisons retain
the same scenario, inputs, build/environment, units, clock, sample/aggregation,
overlap, measurement overhead and limits. Show whether a change improved,
worsened or did not materially change the measured result. If measurement is
absent or untrustworthy, show UNKNOWN rather than inventing a number. Make the
current bottleneck and rate of movement toward the user result visible; do not
substitute module counts or agent activity for progress.

## 4. Classify evidence and time correctly

Use separate classifications for intended/documented, source-verified,
runtime-observed, experiment-supported, hypothesis and UNKNOWN. The portable
format uses `declared`, `source`, `runtime`, `experiment`, `hypothesis`, `unknown`.
The labels do not certify the claims. Do not upgrade source inspection to runtime
proof, a sample to all executions, or one successful case to general correctness.

Each numeric measurement or estimate needs a passport:

- Scenario, useful work, run, revision/build and environment.
- Definition, units, collector/derivation and primary evidence.
- Interval and clock domain; inclusive/exclusive scope and overlapping work.
- Population, sample selection, count and aggregation, or explicit N/A reason.
- Collection overhead, dropped/unattributed events, exclusions and uncertainty.
- Limits on the conclusion and the next material unknown.

UNKNOWN is null with a reason; zero is a value only when actually established.
Approximate, derived, sampled and directly counted values must be distinguishable.
Do not add inclusive parent and child times, sum concurrent intervals as elapsed
time, infer a latency percentile from an unspecified population, or compare
different work volumes without a justified denominator. Use monotonic clocks for
local durations; preserve synchronization uncertainty across machines.

Keep wall time, on-CPU time, runnable waiting, blocking, queues, network and disk
waiting separate. A long blocking read need not consume that much CPU. Keep
cumulative allocations, live heap, retained objects, virtual mappings, RSS,
shared/private pages and physical footprint separate. Zero allocations does not
mean zero copying; logical copies do not equal physical RAM traffic. Record the
collector's actual definitions rather than treating related metrics as synonyms.

A disassembly shows compiled instructions; a hardware counter counts events in
its declared scope; a sampled profile estimates where execution occurred. None
automatically provides an exhaustive ordered trace of every instruction. Use
[Observability](CRYSTAL_MICROSCOPE_OBSERVABILITY.md) before collecting new data.

## 5. Find and change the mechanism

Before deeper inspection, check whether the current mechanism still serves the
user's criterion. Repeated unchanged blockage across different builds or a
contradicting observation calls for a change of question or mechanism, not more
detail inside the same assumption. Use the existing QA approach review in
AgentOS `docs/QA_STAND.md` and retained scenario evidence. Separate the goal,
replaceable implementation,
owning source of a restriction and exact affected scope. Preserve actual rights,
uncertain effects and historical evidence while comparing independent permitted
probes. A list of alternatives is incomplete until one justified probe, its
prediction and exit condition lead to an observed result or a precise owned gap.

Locate the last correct state and first incorrect state. Restore the fixed
conditions and independent expected result. Form a hypothesis with a prediction
that could fail: what should change if the proposed mechanism is absent or
altered? Explain why the candidate affects that mechanism. Follow dependencies
only as far as the observed discrepancy requires.

Keep a baseline A, an optional reference B, and candidate C under comparable
inputs, configuration and useful work. A reference implementation is evidence,
not an unquestioned oracle. Compare contracts before code or speed. Preserve
payload/result, ordering, error meaning, authentication, data protection,
ownership, cancellation, concurrency, backpressure, retry and recovery as relevant.
An implementation that returns sooner by dropping the reply is not faster at
the same task. A synthetic test is useful when its expected outcome is justified
independently of the function under test.

Change one hypothesis at a time when practical. A mechanism can require several
coupled edits; explain their relationship and retain the baseline. Use a relevant
negative/control case and inspect material regressions. A few noisy runs support
a limited observation, not a stable performance winner. Explain workload and
environment differences, warm/cold state, instrumentation overhead and sample
limits. Do not impose arbitrary run counts, minute budgets or a benchmark suite
unrelated to the remaining risk.

Verify the nearest meaningful parent path and then the agreed user criterion.
Lower allocations can be an accepted allocation improvement even if elapsed
time does not improve; name the benefit precisely. Quantify material tradeoffs.
Separate mitigation, cause correction and a proposed optimization. Creating a
custom library, algorithm or protocol is justified by a demonstrated contract
gap or useful tradeoff, not by a preference for rewriting.

### Find excess complexity and choose removal or replacement

Look for redundant, duplicated, unused, over-generalized or unnecessarily layered
elements, repeated transformations, avoidable checks/round-trips, unrelated
domain coupling and latency-producing hops. Treat these as candidates, not
automatic defects. Ask which current consumer needs each element, which explicit
contract or guarantee it provides, what evidence shows it is used, and what
user-visible cost or failure mode it introduces.

Choose one disposition:
- **Unneeded:** propose removing the element and dependencies made unnecessary.
- **Needed capability, poor mechanism:** preserve the capability and compare a
  simpler/faster replacement on the same inputs and contracts.
- **Necessary complexity:** retain it and document the concrete guarantee or
  constraint that justifies its cost.

Compare behavior, compatibility, security/authorization, ownership, ordering,
idempotency, cancellation, concurrency, recovery, migration and rollback as
applicable. Never remove a required control, security boundary or recovery
guarantee merely to improve a benchmark. Do not preserve legacy compatibility by
default: identify actual consumers and explicit obligations. Do not infer that
an element is unused from static references alone while dynamic/external
consumers or operational contracts remain UNKNOWN. Recommend removal or
replacement only when evidence and authority support it.

Prefer the smallest sufficient architecture preserving the complete user
contract. If simplification is not yet safe, record the candidate, proof needed,
owner and reversible next step; do not silently turn it into an implementation.

## 6. Apply the same microscope to research and forecasting

Map source → observation → cleaning/alignment → feature/transformation → model
or decision rule → output → user interpretation. Record dataset vintage,
revisions, units, timezone, missing values, model/configuration and assumptions.
For time-dependent decisions preserve event occurrence, publication, ingestion
and decision-availability times separately. Later corrected data cannot silently
replace what was available at the decision. A retrospective annotation is not a
feature that an online forecast could have used.

Separate observed association, an explanatory hypothesis, an evaluated forecast
and a causal claim. A news item near a price movement does not establish the
cause. Check leakage, selection, overlapping/dependent examples, baselines and
evaluation boundaries proportionately to the actual conclusion. Do not quietly
change the period, costs, sample or success criterion to improve a result.

Name the actual forecast target, horizon, baseline and supplied features.
The presence of a publication is not an analysis of its contents or expectations.
Keep accuracy, probability calibration and realized return as distinct claims.
Preserve the unit of observation, temporal split, dependent/overlapping cases,
model-selection history and untouched evaluation boundary. Do not learn
preprocessing or choose the model on the declared final test data; see the
[scikit-learn leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).
Additional candidates and repeated significance decisions require an explicit
evaluation plan rather than reusing the same apparent confirmation indefinitely.

Make the result legible to its human reader. A chart marker should reveal a
plain-language title, event content or faithful short summary, source link,
publication time/timezone, actual event time when known, and why it is shown.
Differentiate original source, later interpretation and missing/unavailable text.
Expose the relevant quote only within permitted quotation limits; prefer a
summary and link to the full item. If a marker cannot be opened or understood,
record that as a user-interface gap even when its data pipeline is correct.
Use keyboard-accessible details and a list/table alternative where relevant.
When several events share a candle, interval or visual marker, retain every
event's stable identity and make all of them reachable. Show that grouping took
place; a last-write-wins map must not silently substitute one news item for another.
State whether marker placement uses publication, occurrence or system-observation
time. Explain an absent source without silently weakening URL safety checks.

Explain acronyms, axes, units, uncertainty and the meaning of visual encodings.
Do not force a person to decode internal IDs. Preserve technical provenance in
expandable details. Test at least one actual navigation from an observed result
to the item and source that support it; a screenshot of a dot does not prove that
the underlying information is accessible. Rendering a plausible story does not
validate the forecast.

## 7. Keep the instrument faithful and maintainable

### Built-in AgentOS module

Crystal Microscope is an integral module of the AgentOS distribution. A normal
AgentOS installation includes the engine, module identity, profile contract and
native commands; a separate personal skill installation is unnecessary.

```bash
agentos microscope status
agentos microscope validate profile.json
agentos microscope render profile.json --output microscope.html
agentos microscope extract microscope.html --output recovered.json
agentos modules check
```

`status` reports the installed module and integrity, without loading a project or
starting an observation. Native CLI commands check both the required Microscope
files and the common packaged module inventory. The lightweight engineering
context descriptor checks only Microscope's own files. The other commands use the same canonical engine and
the existing `crystal-microscope/v1` profile. `validate` reads the explicit input;
`render` and `extract` create only the explicitly selected new output. They refuse
an existing output. Exit 0 means the requested operation completed; exit 2 means
invalid input, unavailable module integrity or a refused operation. Structural
success always leaves `claims_verified: false`.

Ordinary engineering guidance includes a compact `microscope` descriptor beside
the retained method. The existing context builder carries it with the actual
goal, source, acceptance and saved development choice. Use those existing
records to maintain the useful structure, execution and cost chain for the
current increment. Deepen material gaps and reuse the previous scoped map.
Generating a separate HTML map for every edit is unnecessary. An absent supplied
profile or runtime measurement remains unknown; reading the descriptor never
creates evidence, a collector, a permission or a second project journal.

The authored engine lives in `agent_os/resources/microscope/engine.py`. The
portable skill script is a mechanically checked delivery of those same bytes.
Native commands load the pinned built-in engine independently of personal skills.
The release check rejects a missing required module, damaged engine or drift
between canonical and portable delivery. Project profiles and private evidence
remain outside the installed module.

Use a versioned canonical data model and generate views/exports from it. Retain
unknown extension fields, raw evidence references, contracts, explicit zeros,
UNKNOWN reasons and experimental variants. Validate references and identities.
Do not silently replace a richer profile with an older profile sharing its ID.
Show differences, require explicit replacement and retain a recoverable previous
state. Validate a batch before changing any of its members.

Verify canonical data → view → export → import with meaningful roundtrip checks.
An archive that reproduces its viewer establishes packaging, not the experiments.
Mark measurements stale for changed binaries, inputs or environments instead of
silently carrying their authority to new code. Reuse unchanged evidence by its
scope. Document the actual limits of the renderer and refuse overflow rather than
silently truncating the project.

The compatible portable `crystal-microscope` skill retains a standard-library
entry for environments without AgentOS. It accepts explicit
data, preserves original JSON bytes for export, and runs no profiler or source
code. Its validation result explicitly leaves `claims_verified: false`.
Its installed `references/profile-contract.md` defines structural checks and
limits. Existing project-specific viewers can keep
their richer interfaces; adoption need not force a disruptive format migration.

## 8. Finish the scoped work and continue

Stop the investigation when the question is answered sufficiently for the next
authorized decision: the boundary, mechanism, effect, relevant disproof check and
material remaining conditions are clear. A blocked observation can be a useful
diagnostic result if its limits and next action are explicit. Do not wait for
absolute knowledge before continuing an already sufficient connected increment.

Track distinct states: behavior checked, cost measured, mechanism supported,
alternative compared, user effect verified, change prepared, installed, and
observed in the target. These are independent facts, not a decorative progress
percentage. Preserve accepted subresults and concrete residuals. Product
completion needs agreed user outcomes, recovery and resource/quality targets
with explained tradeoffs; an unbounded claim of absolute optimality is not a
finite acceptance criterion.

Delegate independent bounded branches with shared baselines and separate write
ownership. The coordinator integrates evidence and checks the end-to-end result;
subagent count, ACK and hashes do not prove usefulness or adoption. Keep internal
steps in the current journal, send owner updates for meaningful results or real
decisions, and package the full evidence when transfer, recovery or release needs
it. Failed optional notification does not stop the next authorized step.
