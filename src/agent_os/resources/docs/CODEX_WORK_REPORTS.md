# Codex work reports

To review a release, start on each registered host in the AgentOS user home used by the worker. Use the installed release's CLI and keep the host and selected user home attached to its observations.

```sh
agentos --home "$AGENTOS_USER_HOME" codex-evidence report --limit 20
agentos --home "$AGENTOS_USER_HOME" codex-evidence show REPORT_ID
agentos --home "$AGENTOS_USER_HOME" codex-evidence export --limit 20
```

`report` discovers recent work without a run ID. `show` opens one report by its returned ID. `export` produces bounded JSON for comparison. Treat output as private until reviewed for its destination. Set `AGENTOS_USER_HOME` to the overlay the worker actually used. Omit `--home` to use ordinary home selection. The discovery directory is `<user-home>/state/codex-evidence/`. The local report may show this path. The portable export omits the private path. The default page is 20 records, with an allowed range of 1–50. If `next_before` contains an ID, pass it to the next call as `--before ID` with the same home and limit. Stop at `next_before: null`. The sequence follows registration order. `page_counts` counts only the returned page. A record can acquire a terminal outcome later.

## Automatic capture and direct Codex work

For a managed team attempt, the coordinator's `<run-root>/<run>.json` remains its canonical event journal. A new managed direct or Screen launch uses its existing `<user-home>/state/session-launch/<digest>.json` receipt. A managed Screen continuation refers to its own continuation receipt and original session. Use `show` locally to resolve the source and attempt behind a report ID. Managed legacy `exec resume` can establish process return and the native thread ID. Its private locator can have a null path if no original file was retained. Legacy Screen delivery can establish delivery or an unresolved delivery without proving useful work. Read `source_stage` with the outcome on both paths. A stored checkpoint digest describes its recorded phase. `source.current_state` is `NOT_RECHECKED`. Resolve the locator and compare the current evidence before relying on an archived, moved or replaced journal. The read commands do not scan raw Codex history. When a managed attempt has started but its final state is missing, keep the result open and consult its original receipt before deciding what happened.

A Codex invocation outside the supported AgentOS launch routes does not automatically enter this directory. The person or worker responsible for that attempt can explicitly declare it, using an existing private local result or receipt as its source:

```sh
agentos --home "$AGENTOS_USER_HOME" codex-evidence record --input declaration.json
```

A declaration uses schema `agentos.codex-evidence-declaration/v1`, `agent: codex`, a stable `attempt_id`, the absolute `source_ref` of the local regular file, `started_at`, `ended_at`, and `status`. Optional result, goal, criteria, artifact and plan digests tie the declaration to known work. Record an earlier attempt only when the evidence links them. Preserve the same attempt identity on retry. Its `record_kind` remains `UNMANAGED_DECLARATION`. Add `check_status` (`passed`, `failed` or `inconclusive`) only with `check_source_sha256`. A declared rework also needs `prior_attempt_id`. These fields describe the reporter’s claim. A declaration, the existence of its source file or a digest alone does not establish a runtime observation or independent acceptance.

For example, replace the path, identifier and timestamps with the actual private evidence from one attempt. The source file must already exist on the recording host.

```json
{
  "schema": "agentos.codex-evidence-declaration/v1",
  "agent": "codex",
  "attempt_id": "checkout-smoke-01",
  "source_ref": "/absolute/path/to/private-check-result.json",
  "started_at": "2026-01-11T15:00:00Z",
  "ended_at": "2026-01-11T15:01:00Z",
  "status": "completed"
}
```

## Reading an attempt

Use an actual task as the unit of review. Locate its assignment and source identity, check the outcome against its criteria and follow the evidence for the consumer's result. A model return is a completed turn. A test with an identified observer and result is technical evidence. A review decision linked to the same revision establishes which criteria were accepted. Keep each observation on its own basis when one of them is missing.

| Review question | Fields that can answer it | Limits of the recorded evidence |
| --- | --- | --- |
| Which release and method did this attempt use? | `reporter` identifies the reader. Per-record `release` identifies the recording implementation and shipped Work manifest. A known `planning_method_sha256` or `outbound_envelope_sha256` can be matched to the original carrier. | Match `release.distribution_record_sha256`, when available, to the installed wheel’s `RECORD` and the outer release manifest. `source_commit` remains `UNKNOWN` without that separate mapping. A known `codex_cli_version` identifies the checked executable. Keep the published asset and installed-pointer verification beside these records. Delivery supports a claim about the carrier. A manual report identifies its recorder, while its unmanaged executor version remains unknown. |
| Which model, effort and speed applied? | Compare `settings.requested`, `settings.configured` and `settings.observed` field by field. A private model identifier can appear as an opaque digest. | A configuration or thread-start response describes that configuration. Per-turn inference settings require their own observation. |
| What was produced and checked? | `task` carries scoped goal and criteria digests, a criterion count when known and available plan references. Compare `result_sha256`, `artifact_sha256` and any declared check to the exact source named by `show`. | Content stays in the private source. A completed turn or self-reported passing check does not supply `acceptance.independent` or `acceptance.business`. Read the relevant separate review before making either claim. |
| What took time? | `started_at`, `ended_at`, `metrics.elapsed_ms` and `elapsed_basis` describe a managed attempt or the interval supplied by a declarant. `completed_tool_items` is available on paths that count completed tool items. | Wall time includes waits. Compare equivalent intervals and give the number with both endpoints. Tool-item counts measure events, not productivity. |
| Where was work repeated? | An available `prior_attempt_sha256` links an earlier attempt. `rework: declared` records a specific declaration. Error codes and digests can identify recorded failures. | A second turn, an error, a continuation or a similar title alone does not establish avoidable rework. |
| What do quality, token and cost figures represent? | This version exposes `metrics.tokens`, `metrics.cost` and `coverage.quality` as `UNKNOWN`. | This index has no provider billing, token accounting or automatic quality score. Totals and release-to-release quality claims require separate evidence and a defined sample. |

## Comparing hosts

Use the owner's current registered host inventory as the denominator. Run the read-only command on each host using its existing authorized connection. Record the host alias, observation time, selected overlay, release readback, and the reported coverage. Record an unreachable host, an unsupported command, an unavailable overlay and a successful empty result separately. Zero returned reports is a count for that view. Work performed outside it remains unknown.

Deduplicate exports by the original source and attempt. An observation on a coordinator can describe an executor on another host. Check the recorded execution target before attributing work to a machine. Keep the reporting endpoint separate from the executor. A page with a continuation cursor has more records. A complete read of this overlay still excludes work that never registered there. Include each release's measured sample, unknowns and workload before comparing rates; example and smoke attempts should be identified separately from production work.

## Ownership, retention and recovery

Retain work reports in the user overlay across core updates. A user who wants to reproduce the review also needs the original referenced sources. Each report identifies the evidence available to that recorder; a new binary or an old report is insufficient to establish adoption by an already-running Codex session. The selected user owns the private records and their source journals. Grant a release reviewer only the relevant host and read access. Do not upload transcripts, secrets, raw prompts, host addresses or private workspace paths to a release, issue or public repository. Exporting or removing records and changing their access are separate actions. Preserve the index and canonical sources together through an authorized recovery or rollback. The index lives outside the core release directory, and an older CLI may have no reader for it. Restoring a compatible reader is sufficient to inspect preserved records. Any deletion requires a separate retention decision.

A missing report is an evidence gap. First check the actual installed command, host, user home, run and original attempt. Link the evidence that is available and label later manual reports as declarations. Replaying a business request would create another possible effect and cannot restore missing historical evidence.
