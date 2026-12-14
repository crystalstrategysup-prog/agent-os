# Install, update, rollback, and recovery

Resolve the current source/package version from `pyproject.toml` and
`src/agent_os/__init__.py`, and the selected delivery from its release manifest.
RC-labelled sections below are historical records, not current installation or
publication claims.


## Historical: Indexed handoff successor0.7.0rc1

Candidate0.7.0rc1 introduces mandatory accepted terminal handoff for new/resumed entries; old closed records and owner data remain preserved. No installation/activation follows from source implementation. See [indexed handoff](INDEXED_HANDOFF.md).

## Version and proof

Use the exact selected manifest's version, artifact name and SHA-256; this
procedure does not pin a moving "current" release. Verify the published tag or
release asset separately; a version string does not prove publication. Review the exact
source, patch, and manifest, run local checks, and read back the target runtime.
Python 3.11+ and disjoint core and user roots are required. The commands below
describe the procedure; only a current pointer and live readback prove it ran.

## Preflight and install

Verify the archive and wheel SHA-256, source provenance, Python version, free
space, and write access to two non-overlapping directories. The managed
installer is POSIX-only. Do not use sudo, replace another runtime, or use the
existing AgentOS installation as the new core home.

```sh
python3 tools/install.py install \
  --wheel /absolute/path/to/VERIFIED_RELEASE.whl \
  --sha256 ACTUAL_WHEEL_SHA256 --version EXACT_VERSION_FROM_MANIFEST \
  --core-home "$HOME/.local/share/agentos-foundation" \
  --user-home "$HOME/.agentos-user"
```

This first invocation is a plan. It reports the expected current release
(`none` on first install) and a release ID. After reviewing it, repeat the same
command with `--apply --expected-current none` or the exact observed release ID.
The installer copies and rechecks the wheel, builds the venv at its final path,
and runs pip offline with `--isolated --no-index --no-deps`. Before importing the
installed module, it compares installed `agent_os` bytes, wheel metadata, and
entrypoint scripts to the verified wheel. It then probes the installed version,
resources, and MCP tools. New releases use `agentos.install/v2` with SHA-256 for
all entrypoints. A legacy manifest v1 rollback accepts only its verified
canonical launcher. Unverified `__pycache__/*.pyc` derivatives inside installed
`agent_os` are cleared before the probe; a plan does not alter the cache.

Only after the probe passes does `current` switch. The installer leaves the user
folder unchanged, but reads `overlay.json` and `config.json` for schema
compatibility before planning and before switching. Unknown schemas, corrupt
JSON, and symlinks block install or rollback without moving `current`. Overlay
import is a separate command. Installation makes no global PATH, service,
authentication, model, or trust change.

## User overlay and profiles

Profiles are optional. Store each `profile.json` at `USER/profiles/ID/` under
`agentos.profile/v1`, then run `agentos --home USER profiles inventory` and
review conflicts. Select one with `profiles select --mode one --id ID
--inventory-digest DIGEST`. Select all only with exact ordered IDs and decisions
for conflicting keys; use JSON such as `{"field_key": "winning_profile_id"}`.
`--mode none` selects no profile. After a profile edit or deletion, inventory,
select again, and read back `profiles context`. `profiles interview` presents
verified current facts and unanswered questions; it does not write answers.

Before `init`, plan `agentos --home USER overlay import --source OVERLAY`, then
apply explicitly. A `CONFLICT` never overwrites: preserve the valid file,
compare keys, and prepare a reconciled overlay with a new manifest. Do not
regenerate a manifest just to conceal unexplained damage. `init` creates only
missing service directories and does not replace config. Do not copy auth files,
SSH keys, cookies, or Telegram sessions from an archive into public source.

For community config v1–v4, plan `overlay migrate-config`, then apply with a
backup and readback. Unknown keys are preserved. Partial private config is not
automatically treated as community config; it needs its own reviewed mapping.
Create-only import writes and fsyncs a temporary file in the same directory
before publication; a failed write leaves no target file. Existing files are
never replaced.

## Integrating with Codex

Run `integrate codex` in plan mode. Target Codex home comes from explicit
`--codex-home`, then `CODEX_HOME`, then `~/.codex`. An override file is chosen
only when it contains instructions; an empty file does not hide the owner's
AGENTS file. Integration edits only its managed block while preserving other
bytes, including CRLF. Conflicting markers block the write. Namespaced skills
are installed without overwriting another owner's modifications. A local log
supports rollback and interrupted-operation recovery; concurrent changes are
not overwritten. Backups live under `USER/backups/integration`. Client config,
auth, model, and trust stores are untouched.

The exit code and `status` cover the requested transaction only. Read
`installation_coverage` on every integration. A plan inspects the current
files before proposed writes. Apply reports the observed state after writing.
For a release check use the effective Codex and skills homes, in the user's
ordinary shell. Check `command -v agentos`, run `agentos --version` and
`agentos work identity`, then inspect the integration result for that context.
It checks the current process PATH against this installation without executing
an arbitrary PATH candidate. `MATCHED` is scoped to those files and that
process PATH. `NOT_READY` means a concrete mismatch, `UNKNOWN` means
insufficient evidence. Neither validates whole-installation readiness. Other shells, separately invoked roots and open
clients require their own evidence.

For final acceptance run `agentos --home USER integrate codex --require-coverage`
in that same launch environment with the applicable `--codex-home` and
`--skills-home`. This read-only check selects the effective AGENTS file
and inventories the existing managed set. It exits zero only for `MATCHED`.
A missing receipt, recovery pending, unknown ownership or a stale file leaves
acceptance open. Use ordinary plans and explicit apply to repair; do not
combine the check with `--apply` or `--skill`.

The inventory covers selected paths and all previously managed skills,
including new files in those skills. Optional skills without management
history stay outside this scope. A missing or stale managed skill can be
refreshed with an explicit `--skill NAME` after reviewing its plan.
Reconcile conflicts, unknown paths and ownership separately. Never overwrite
private links, add global aliases for separate contexts, or treat an
incomplete inventory as whole-installation acceptance. A historical AGENTS
alias is counted once only when it names the same effective instruction file.
The same skill registered in both homes is an alias if the directory identity
matches. Independent copies report `DUPLICATE_REGISTRATION` even with equal
content. Resolve ownership before changing registrations.

Even `--skill NAME` includes the shared file in `agents_selected`. Compare the
proposed hash in `managed_files` with the current hash for that path, or record
that the file will be created. Absolute resource paths in the generated block
can change the hash between releases even when the selected skill is identical.
Before applying a change to a shared input, qualify its declared consumers
using their effective configuration and any existing reviewed pins. Follow
[update verification](UPDATE_VERIFICATION.md#shared-instruction-consumers)
for compatibility before the change and a useful request after it.

Native hooks are excluded. Integration does not create, enable, change, or
restore AgentOS hooks, including in `hooks.json` or `config.toml`. It also does
not prove that an old callback elsewhere has been disabled. Read back the
actual client configuration separately; if an AgentOS hook is active, stop and
resolve that exact conflict without trusting it again. Preserve unrelated
client security controls.

In a fresh client session, check effective AGENTS and skills. Test direct
read-only answering without a project task, then project docs/READY/check/close
for an actual change. Existing owner and project overrides remain; conflicting
old intake rules require a separate owner-overlay change. After checkpoint or
close in an explicit CLI workflow, use `project next-turn` with exact session,
turns, and task, then enter. A pre-entry failure has no task to close.

## Update

Select verification scope before expensive work using
[dependency-scoped update verification](UPDATE_VERIFICATION.md). An unchanged
isolated regression or rollback rehearsal may reuse verified evidence for its
complete source/test/contract/runtime scope. A new package version alone does
not require repeating every suite. Artifact integrity, actual compatibility,
the exact installer plan/apply boundary and installed readback remain fresh.
If a declared consumer follows the core's `current` pointer directly, qualify
its candidate inputs before switching that pointer.

Old releases remain immutable. Install a new verified wheel offline with the
observed expected current release. The installer does not migrate user data
implicitly. After switching, refresh only changed managed AGENTS and skills
through the new interpreter. Test new CLI processes; use a fresh native session
when client integration changed or when making a native-adoption claim. Do not
rewrite unchanged instructions or retry a conflicting integration as an update
ritual. Do not enable hooks or install
simply because advisory metadata reports a tag. Record docs, compatibility, and
health evidence against the exact source SHA. Reuse matching isolated rollback
proof when the complete installer/runtime/schema/fixture scope is unchanged;
otherwise rehearse in a temporary contour. Never reuse a real activation or
unknown external outcome as an offline result.

## Rollback

`core/PREVIOUS.json` records the preceding release ID; `none` means there was
no previous managed release. Plan first, then apply against the observed current:

```sh
python3 tools/install.py rollback --release-id PREVIOUS_ID \
  --core-home CORE --user-home USER
# Repeat with --apply --expected-current CURRENT_ID after reviewing the plan.
```

Rollback verifies the manifest, wheel, installed payload, probe, and overlay
schema compatibility before switching `current`. It does not change user data.
Do not run beta.4-or-earlier integration generators or restore hook backups;
preserve no-hook AGENTS and skills or perform a separately reviewed manual
rollback. If user data is incompatible with an older core, stop rather than
guessing a downgrade. Restore a separate backup to a new user folder for
inspection. A first managed install cannot roll back another runtime.

## Recovery

An incomplete release is never activated. Preserve logs, diagnose the cause,
and do not delete a marker to bypass verification. Remove an inactive incomplete
release only after exact current-state review and a separate decision, then
repeat installation. Do not remove `.install.lock` or `.agentos/write.lock` by
age alone: verify the owning process has ended and inspect the log and integrity.
A foreign or unmanaged `current` blocks automatic changes. Restore config from
backup only after comparing it with the current file and reading back the result.
Neither installer nor migration automatically deletes history.

## Continuation queue compatibility

For this candidate, the verified wheel declares supported queue-reader schemas.
Install/rollback checks bounded user queue metadata before switching and holds
on unknown/incompatible schemas. A temporary existing-state continuation lock
serializes compliant writers during the final check/switch; user payloads remain
unchanged. Quiesce the real parent under its target lease before activation.
Read `CONTINUATION_RELEASE.md` before migrating legacy items or downgrading.
Unsupported rollback never resets unknown/ACK; retain the capable reader and
use HOLD or a separately reviewed forward repair.

## Explicit completion and recovery

Follow [the completion contract](COMPLETION.md) for bounded continuation, current target scope, confirmed handoff and safe recovery. Turn completion leaves the project open until independent current evidence satisfies the original goal. Source implementation and documentary checks do not establish host adoption or publication. The local validation chain includes `python3 tools/verify_completion.py`; GitHub Actions remain unused.

The exact wheel completion declaration controls readable Coordinator schemas. A legacy wheel without that declaration grants only v1. Install and rollback verify bounded actual HEAD/snapshot bytes and refuse activated v2 data when the selected core cannot read it, before switching `current`. Final activation holds existing Coordinator publisher locks; an active writer blocks the switch. These locks do not replace verified host quiescence or prevent creation of new streams: the selecting adapter must retain the current target lease and stop new work. No data is downgraded implicitly; restore an independently verified predecessor backup into a new authorized user root for incompatible rollback.
