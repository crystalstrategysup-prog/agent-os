"""A bounded successor first message pointing to the existing immutable work packet."""

from pathlib import PurePosixPath

from ..safeio import identifier, sha
from . import supervision
from .validation import evidence_text, fields, hex_digest, require, string

# Engineering budget for native text, not a statement about a provider limit.
MAX_FIRST_MESSAGE = 16 * 1024


def reference(packet, locator, attempt_id, full_bytes):
    fields(locator, ('journal_host', 'journal_root', 'archive_host', 'archive_root'), ('source_runtime', 'coordinator_runtime', 'coordinator_wheel_sha256'))
    identifier(locator['journal_host'])
    identifier(locator['archive_host'])
    require(('coordinator_runtime' in locator) == ('coordinator_wheel_sha256' in locator),
            'bootstrap_coordinator_runtime_pin_required')
    if 'coordinator_wheel_sha256' in locator:
        hex_digest(locator['coordinator_wheel_sha256'])
    for key in ('journal_root', 'archive_root', 'source_runtime', 'coordinator_runtime'):
        if key in locator:
            value = string(locator[key], 1024)
            path = PurePosixPath(value)
            require(path.is_absolute() and path.anchor == '/' and '..' not in path.parts
                    and path.as_posix() == value and value.isprintable(), 'bootstrap_absolute_location_required')
    require('turnover' in packet, 'bootstrap_reference_requires_successor')
    turnover = packet['turnover']
    checkpoint = turnover['checkpoint']
    archive = next((row for row in turnover['archives'].values()
                    if row['checkpoint_sha256'] == checkpoint['sha256']), None)
    require(archive is not None, 'bootstrap_reference_archive_missing')
    result = {
        'schema': 'agentos.chief-bootstrap-ref/v1',
        'first_user_message': True,
        'identity': packet['identity'],
        'attempt_id': attempt_id,
        'offer_id': turnover['offer']['offer_id'],
        'predecessor_id': turnover['predecessor_id'],
        'locator': dict(locator),
        'packet_sha256': packet['packet_sha256'],
        'full_message_sha256': sha(full_bytes),
        'full_message_bytes': len(full_bytes),
        'instructions_sha256': sha(packet['instructions'].encode()),
        'profile': packet['profile'],
        'profile_sha256': packet['profile_sha256'],
        'source_sha256': packet['source_sha256'],
        'source_version': packet['source']['package_version'],
        'checkpoint': {k: checkpoint[k] for k in ('event_id', 'sha256', 'run_revision', 'work_sha256')},
        'archive': {k: archive[k] for k in ('archive_id', 'archive_path', 'sha256')},
        'required_action': (
            'This is the first message of your named successor generation. Use the journal_host and '
            'journal_root with the current reference-aware coordinator runtime (coordinator_runtime and its '
            'wheel pin when supplied) to read sessions packet --kind chief-bootstrap for this run and generation. '
            'If source_runtime is supplied it identifies the separate original working method for source adoption. '
            'Read the complete original packet, including its owner instructions, pinned working method, '
            'checkpoint and turnover history. Verify the packet digest over canonical JSON excluding '
            'packet_sha256. Render the entire packet with UTF-8, sorted keys, ensure_ascii=False, '
            'indent=2 and no trailing newline; verify full_message_bytes and full_message_sha256. '
            'Compute full_read_sha256 on UTF-8 attempt_id, one LF, and those original full bytes. '
            'Read and verify the specified archive bytes on archive_host under archive_root and its '
            'checkpoint binding. Record your own primary read evidence and the actual UTC checked_at. '
            'Use the original recorded source and complete owner profile. Inspect your native controls; '
            'your three own direct helpers are gpt-6.2-astra, reasoning_effort ultra, fork_turns none. '
            'Publish your own durable bound source/turnover ACK as soon as you verify those reads. Before '
            'the recorded handoff you have no planning authority. Stay in this response while waiting for '
            'that handoff. Read sessions faq --role chief using the coordinator runtime. When ordinary work waits on a helper, parent or '
            'external receipt, stay in the current response. First do independent work; otherwise set an '
            'absolute UTC next check 180 seconds from now, or 60 seconds only for explicitly selected ultrafast service. '
            'Ultra reasoning alone uses 180 seconds. Wake earlier for new results or real deadlines. Use short waits '
            'toward that same check. On wake inspect '
            'the actual external receipt or worker and the current journal. Apply this to every manager. '
            'Preserve original IDs, clocks, URLs, cursor and '
            'outstanding effects. Take up planning only after the current writer commits the handoff.'
        )
    }
    if 'supervision' in packet:
        result['supervision'] = packet['supervision']
        legacy_wait = (
            'When ordinary work waits on a helper, parent or '
            'external receipt, stay in the current response. First do independent work; otherwise set an '
            'absolute UTC next check 180 seconds from now, or 60 seconds only for explicitly selected ultrafast service. '
            'Ultra reasoning alone uses 180 seconds. Wake earlier for new results or real deadlines. Use short waits '
            'toward that same check. On wake inspect '
            'the actual external receipt or worker and the current journal. Apply this to every manager. '
        )
        instruction = supervision.packet_instruction(packet['supervision']['version'], codex_location=packet['supervision'].get('codex_location'))
        result['required_action'] = result['required_action'].replace(legacy_wait, instruction + ' ')
    return result


def check_handoff_readback(proof, attempt, full_bytes):
    fields(proof, ('packet_sha256', 'full_message_sha256', 'full_read_sha256', 'checkpoint_sha256',
                   'archive_sha256', 'checked_at', 'evidence'))
    ref = attempt['reference']
    require(proof['packet_sha256'] == ref['packet_sha256']
            and proof['full_message_sha256'] == ref['full_message_sha256']
            and proof['full_read_sha256'] == sha(attempt['event_id'].encode() + b'\n' + full_bytes)
            and proof['checkpoint_sha256'] == ref['checkpoint']['sha256']
            and proof['archive_sha256'] == ref['archive']['sha256'], 'chief_handoff_readback_mismatch')
    evidence_text(proof['evidence'])
