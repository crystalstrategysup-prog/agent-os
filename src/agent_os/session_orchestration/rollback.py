"""Create a frozen legacy recovery view without modifying the live journal."""

from pathlib import Path

from ..handoff_store import durable, encoded, sync_directory
from ..safeio import digest, sha
from .ctq import verify_cursor
from .model import SCHEMA
from .validation import require


def export(store, output, revision, event_id):
    from .store import RunStore
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink() and
            all(not p.is_symlink() for p in output.parents), 'rollback_new_destination_required')
    require(store.root != output and store.root not in output.parents, 'rollback_separate_destination_required')
    # The atomic journal read establishes one consistent cut. A concurrent later
    # append remains in the authoritative source and is not part of this export.
    state, events = store._read()
    verify_cursor(events, revision, event_id)
    require(revision >= 1, 'rollback_baseline_required')
    prefix, tail = events[:revision], events[revision:]
    require(all(not e['kind'].startswith(('ctq_', 'courier_')) for e in prefix), 'rollback_prefix_contains_ctq')
    def ledger(rows):
        return {'schema': SCHEMA, 'run_id': store.run_id, 'events': rows,
                'sha256': digest([SCHEMA, store.run_id, rows])}
    full = encoded(ledger(events))
    historical = encoded(ledger(prefix))
    marker = store.run_id + '.lock'
    manifest = {'schema': 'agentos.ctq-rollback/v1', 'run_id': store.run_id,
                'status': 'FROZEN_HISTORICAL_VIEW', 'base_revision': revision, 'base_event_id': event_id,
                'full_revision': len(events), 'full_event_id': events[-1]['event_id'],
                'full_file': store.run_id + '.full-journal', 'full_sha256': sha(full),
                'historical_file': store.file.name, 'historical_sha256': sha(historical),
                'tail': [{k: e[k] for k in ('revision', 'event_id', 'kind')} for e in tail],
                'accepted_task_ids': sorted(k for k, t in state['tasks'].items() if t['phase'] == 'accepted'),
                'unknown_delivery_ids': sorted(k for k,v in state.get('courier', {}).get('deliveries', {}).items()
                                               if v['status'] in ('unknown', 'timeout')),
                'authority': 'Original candidate journal remains authoritative. This historical view cannot resume work.'}
    # Build only inside an exclusive empty directory. Create the non-file writer
    # fence first; both supported CLIs reject this lock type before a mutation.
    output.mkdir(mode=0o700)
    (output / marker).mkdir(mode=0o500)
    durable(output / manifest['full_file'], full, immutable=True)
    durable(output / store.file.name, historical, immutable=True)
    historical_state, historical_events = RunStore(output, store.run_id)._read()
    require(historical_state['revision'] == revision and historical_events == prefix, 'rollback_prefix_readback')
    require((output / manifest['full_file']).read_bytes() == full, 'rollback_full_readback')
    durable(output / 'ROLLBACK-RECEIPT.json', encoded(manifest), immutable=True)
    sync_directory(output)
    sync_directory(output.parent)
    return manifest
