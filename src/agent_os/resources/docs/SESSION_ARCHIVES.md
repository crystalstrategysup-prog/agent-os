# Durable session checkpoints

The chief records each handoff under an immutable project, run and checkpoint ID. The primary archive lives in an explicitly provisioned private directory on durable storage. One ZIP carries one introduction, its manifest, and explicitly selected changed files, state or evidence. Keep externally versioned sources in their existing repository and record the URL, base commit, delta and any reconstruction dependency in the introduction. Include unique untracked changes, deletions (for example in a Git binary patch), and the accepted results needed after a workspace reset. Check external dependencies separately.

An ingested ZIP is the committed record. Readable indexes at the root, project and run are rebuildable. A receipt is issued only after the receiver verifies the sender's SHA-256, restores every member to a fresh directory, reads those files back, publishes the ZIP atomically, updates the indexes and verifies the stored object. Use a new checkpoint ID for changed content. Repeating the same identity and bytes reconciles the existing result. After an uncertain external transfer, inspect the original host operation and search for the original checkpoint before a further effect.

## Chief and receiver operations

Prepare metadata as UTF-8 JSON. The three identity fields use 1–64 lowercase ASCII letters, digits, hyphens or underscores, starting with a letter or digit. Narrative fields are readable strings. State the actual source and immutable revision, verified evidence, current owner and a concrete next action.

```json
{
  "project": "example",
  "run_id": "design-pass",
  "checkpoint": "after-review-01",
  "objective": "Continue the reviewed change after a workspace reset.",
  "status": "The first revision passed the local acceptance scenario.",
  "source": "The project repository at the exact commit recorded in base.json. Apply change.patch to that revision.",
  "evidence": "checks.json contains the scenario and its observed output.",
  "owners": "The chief integrates. The reviewer owns the outstanding platform check.",
  "next_steps": "Restore the journal, reconcile any open operation, and run the outstanding platform check."
}
```

```sh
agentos sessions archive pack --source ./selected --metadata ./checkpoint.json \
  --file base.json --file change.patch --file checks.json --file journal.json \
  --output ./after-review-01.zip
agentos sessions archive init --root "$STORE" --mount "$ATTACHED_VOLUME" --volume-uuid "$VOLUME_UUID"
agentos sessions archive ingest --root "$STORE" --archive ./after-review-01.zip --sha256 "$SHA256"
agentos sessions archive search --root "$STORE" --query 'design-pass after-review'
agentos sessions archive restore --archive "$STORE/$ARCHIVE_PATH" --destination ./resumed --sha256 "$SHA256"
```

The pack result supplies the sender digest. Supply it independently to the receiver. A pipe can deliver the same bytes with `ingest --archive - --bytes EXACT_SIZE`. Save the receiver's `archive_id`, `checkpoint`, `archive_path` and `sha256` in the chief's canonical run journal. Search matches checkpoint metadata, digest, and receiver UTC date. Search results and run indexes list the most recently received objects first. A later arrival can contain an earlier journal revision. Read the journal before acting. Restore from the exact receipt, open `INTRODUCTION.md`, then use the selected files under `files/`. Locate any newer chief journal revision before the next external action.

The organization using the store provisions its mode-0700 directory under its existing account. The optional Linux mount binding requires both the exact mount path and its filesystem UUID. Every store operation confirms the private root, inode, device or bound UUID, and nested mount boundary. A missing disk cannot redirect a write to the system disk. A portable local POSIX store can bind its root inode and device without an attached-volume UUID. Publish the verified ZIP to an authorized download, private Git destination or secondary machine through its normal transport, keeping the same digest. A public source release contains the universal code and documentation. Private session journals and data stay in the designated private receiver.

## Capacity and recovery

The managed limit is 10,000,000,000 logical file bytes across the store, including indexes, interrupted transfers and active staging. Each managed ingest serializes against other publishers, charges the incoming ZIP, expanded rehearsal and index updates, and keeps at least 256 MiB of available filesystem headroom at admission. Filesystem changes by other applications may still cause an I/O failure. No allocation of the full budget is needed. The store owner can independently write files with its OS account. This implementation enforces the application budget on archive operations and supplies no kernel quota. It does not expire or evict history.

Each ZIP carries at most 2,048 explicitly selected files, 64 MiB per member, 128 MiB expanded, and 160 MiB transferred. Use multiple named checkpoints for larger material. The receiver validates the central directory before parsing ZIP metadata, checks the exact manifest inventory and every member hash, rejects unsafe names, special modes, links, duplicates and path collisions, and checks selected bytes with the Foundation credential scanner. Extraction creates private ordinary files and never runs their content. The caller is responsible for the explicit input selection and external distribution rights.

After a crash, search for the original key and digest. The atomic rename of the immutable ZIP is the commit point. `agentos sessions archive reconcile --root "$STORE"` checks every committed ZIP and rebuilds the root, project and run indexes, deepest first. It reports abandoned staging paths for ownership review. It never publishes a staged transfer or removes an old archive. Attempting the same archive after repair returns `ALREADY_COMMITTED`. An existing key with different bytes requires a distinct meaningful checkpoint or operator review.

Restore verifies all extracted bytes in private staging before delivery. A new destination is published by directory rename. An already existing empty destination keeps its directory identity, so a shell can remain inside it and read the recovered files. In a hard interruption during final placement into an existing directory, any partly placed files stay visible for reconciliation. Use a fresh destination with the same digest to repeat the verified recovery. Credential, volume and private-directory protection apply on the receiving host. Cooperating processes share POSIX advisory locks. A hostile process using the same OS identity or privileged mount administration is outside this adapter's isolation boundary.
