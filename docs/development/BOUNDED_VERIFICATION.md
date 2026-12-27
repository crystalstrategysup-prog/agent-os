# Bounded verification

Use the existing result journal. Select the user outcome, affected dependencies
and all mandatory checks before choosing the next action. The command is optional,
pure and local. It can plan independent checks while a separate action is on hold.

    python -m agent_os.investigation --verification-plan plan.json

Example plan with synthetic keys:

```json
{"schema":"agentos.verification/v1","criteria":[
 {"id":"save","input_key":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","last_key":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","outcome":"FAIL","fresh":true,"failed_repairs":0},
 {"id":"read","input_key":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","last_key":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","outcome":"PASS","fresh":true,"failed_repairs":0}
]}
```

Expected: OPEN, REPAIR for save, SATISFIED for read. Depth 5 applies to the
failed mechanism only. After a change, update the input keys of save and its
affected dependents and check those. Keep the unrelated read result. A second
failure of the same criterion after repair requires REVIEW. Reconsider the
hypothesis before continuing. More reasoning cannot provide a missing external fact.

## Contract and trust

Submit 1–256 unique ASCII identifiers (letters, digits, dot, dash, underscore,
1–80 characters). Each row uses exactly the six fields shown above. The current
and last input keys are lowercase 64-digit hex digests over the relevant code,
transitive dependencies, contract, environment and fixture. Use investigation.input_key.
The last key is null exactly for NEW. failed_repairs counts unsuccessful repairs
of this same criterion across builds, a nonnegative integer, zero for NEW.
The latest outcome supersedes prior evidence. Set fresh to true only after
independently verifying evidence for this exact acceptance window. Set false
when evidence expires or a current run is required. Never infer a receipt
from an assignment, unchanged path, old PASS or model output alone.

The output schema agentos.verification-plan/v1 returns one row per id with
action and microscope_depth (5 for REPAIR or REVIEW, otherwise null).
UNKNOWN takes precedence and means RECONCILE without replay. BLOCKED means
HOLD. For other outcomes, NEW or different keys mean CHECK. Same-key FAIL
means REPAIR or REVIEW after a failed repair. Only fresh same-key PASS counts
as SATISFIED. Stale PASS means CHECK. STOP ends optional testing only when all
submitted criteria are satisfied. Other valid plans return OPEN. Invalid input
returns BLOCKED and exit 2. No implied permission, persistence, retry or approval.
The caller is responsible for complete criteria and accurate dependency keys.
Keep existing release, platform, side-effect and acceptance gates. For a defined
timing or race study retain the original bounded repeat plan.
