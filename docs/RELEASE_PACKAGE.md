# Public release packaging

Resolve the current source/package version from `pyproject.toml` and
`src/agent_os/__init__.py`, then select `.release/<version>.json` and the matching
manifest. RC-labelled sections below are historical records, not current
installation or publication claims.

## Retained 0.7.1 baseline

Public-only patch successor of the published 0.7.0 baseline and reviewed curator launch/context source. Actual artifact hashes, publication and target adoption require separate receipts.
Public source contains isolated library storage/index/API/lifecycle/CLI modules,
synthetic tests, versioned schemas and mirrored normative docs. Private results,
spec transfer material, task journals and check receipts are excluded from exports.
Historical RC3 evidence and published0.5.5 are preserved. Independent exact-source review is
required; a code/test/CLI result does not prove live coordinator or fleet adoption.

Build offline from an explicit source inventory, verify resources/version/RECORD,
retain every predecessor, and use separately authorized installer/target readback.
No runtime policy enforcement, credential, hook, session deletion, public push or host activation is
authorized here. Library format/adapter/mandatory lifecycle/cleanup limitations
and universal persona preferences and target-specific overlay adoption are in INDEXED_HANDOFF.md.

## Historical main coordination candidate 0.7.0rc2

The0.7.0rc2 coordination candidate is a separate version/content identity from frozen0.7.0rc1 P1 assets. Require exact source/module/resource/contract parity, deterministic offline build and isolated-wheel ledger/recovery smoke plus independent review before delivery. Private profile/ledger/task/provider records stay outside public ZIP/wheel.


## Hash-pinned canonical tag publication

Run the canonical repository's validation and build locally, then deliver the
reviewed commit and annotated tag through the existing authenticated Git route.
Do not create or invoke GitHub Actions. Verify the tag/version and public source,
then build using the versioned `.release/<version>.json` tool versions and
SOURCE_DATE_EPOCH. The wheel SHA must equal the reviewed pin before any Release
is created. Use version-specific release notes and retain independent asset
readback; pass the reviewed UTF-8 body with `--notes-file FILE` and verify the published release text against that file. The publisher refuses a conflicting body before uploading assets.

`tools/release_package.py --output NEW_DIRECTORY` produces the exact wheel,
commit-bound source ZIP, public MANIFEST.json and SHA256SUMS. Before building the
wheel, it verifies the selected Atlas source inventory and packaged mirrors in
the clean export. It also runs that export's module registry verifier and checks
the current coordinator index against both source and packaged documents.
A stale module/document pin or index mirror stops packaging; these checks never
rewrite a pin or alter the historical provenance fields. The release publisher
reconciles an existing or unknown Release/asset result, refuses different bytes
or duplicate names, and uploads only missing assets without clobbering. This
route changes no host credentials, client security or production application.
Remote source/tag, asset download hashes, managed host installation and live
session behavior remain separate evidence layers.
