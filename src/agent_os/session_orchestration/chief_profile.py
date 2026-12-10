"""Versioned Main Chat Chief profile and immutable first-message delivery.

This reducer records operator observations. It performs no provider I/O and
does not turn a supplied evidence string into authenticated provider evidence.
"""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from .. import __version__
from ..safeio import digest, identifier, sha
from . import bootstrap_reference, supervision
from .chief import CHAT_POLICY, WORK_POLICY
from .validation import (
    UNKNOWN,
    conversation,
    enum,
    evidence_text,
    fields,
    hex_digest,
    instant,
    number,
    relpath,
    require,
    string,
)

ROLES = ('roadmap_coord', 'contract_control', 'evidence_acceptance')
CONTROLS = {'model': 'gpt-6.2-astra', 'reasoning_effort': 'ultra', 'fork_turns': 'none'}
CAPABILITIES = ('native_children', 'model', 'reasoning_effort', 'fork_turns')
PURPOSES = {
    'roadmap_coord': 'Propose ready work, allocation and one-step lookahead; preserve the whole goal.',
    'contract_control': 'Check source, contracts, input pins, scope and uncertain effects with concrete evidence.',
    'evidence_acceptance': 'Independently compare artifacts with criteria and return acceptance evidence or a finding.',
}
DECISIONS = {'plan', 'roadmap', 'roadmap_block', 'roadmap_unblock', 'roadmap_unmet', 'roadmap_probe',
             'assign', 'dispatch', 'go', 'review', 'chief_review', 'accept', 'return', 'withdraw', 'role', 'result_handled'}


def enabled(state):
    return state.get('protocol_version') == 4


def profile(*, legacy=False):
    base = {'mode': 'chat_pro', 'count': 3, 'lineage': 'own_direct_native',
            'roles': {role: {'purpose': PURPOSES[role], **CONTROLS} for role in ROLES}}
    if legacy:
        return {**base, 'profile_id': 'main-chat-chief/v1', 'product_writer': 'chief'}
    return {**base, 'profile_id': 'main-chat-chief/v2', 'decision_owner': 'chief',
            'product_executor': 'scoped_delegated_worker'}


def default_source():
    """Freeze the actually loaded implementation and shipped policy at intake."""
    package = Path(__file__).resolve().parents[1]
    policy_path = 'docs/CHATGPT_CHIEF.md'
    policy = (package / 'resources' / policy_path).read_bytes()
    files = {f'session_orchestration/{path.name}': hashlib.sha256(path.read_bytes()).hexdigest()
             for path in sorted(Path(__file__).parent.glob('*.py'))}
    from .. import engineering_guidance, work_module

    for name in ('engineering_guidance.py', 'planning.py', 'work_module.py'):
        files[name] = hashlib.sha256((package / name).read_bytes()).hexdigest()
    process = (package / 'resources/docs/PROCESS.md').read_text(encoding='utf-8')
    require(len(process.encode()) <= engineering_guidance.MAX_DOCUMENT_BYTES, 'chief_work_method_bound')
    method_text, _bounds = engineering_guidance._section(process, work_module.METHOD)
    plan_text, _bounds = engineering_guidance._section(process, engineering_guidance.planning.METHOD)
    hygiene_text, _bounds = engineering_guidance._section(process, engineering_guidance.HYGIENE_METHOD)
    return {'package_version': __version__, 'implementation': files,
            'implementation_sha256': digest(files), 'policy_path': policy_path,
            'policy_text': policy.decode('utf-8'), 'policy_sha256': hashlib.sha256(policy).hexdigest(),
            'work': work_module.snapshot(method_text, planning_text=plan_text, hygiene_text=hygiene_text)}


def checked_source(value):
    fields(value, ('package_version', 'implementation', 'implementation_sha256',
                   'policy_path', 'policy_text', 'policy_sha256'), ('work',))
    string(value['package_version'], 80)
    relpath(value['policy_path'])
    text = string(value['policy_text'], 16000)
    require(hashlib.sha256(text.encode()).hexdigest() == hex_digest(value['policy_sha256']), 'chief_policy_digest')
    files = value['implementation']
    require(isinstance(files, dict) and 1 <= len(files) <= 64, 'chief_source_inventory')
    for path, sha in files.items():
        relpath(path)
        hex_digest(sha)
    require(digest(files) == hex_digest(value['implementation_sha256']), 'chief_source_digest')
    if 'work' in value:
        from ..work_module import checked_snapshot

        checked_snapshot(value['work'])
        require(value['work']['identity']['version'] == value['package_version'], 'chief_work_version_mismatch')
    return deepcopy(value)


def work_delivery(state):
    """Forward the run's retained method; never read a newer installed skill."""
    source = state.get('chief', {}).get('source', {})
    if 'work' not in source:
        return {}
    from ..work_module import checked_snapshot

    carrier = {'work': checked_snapshot(source['work']), 'work_instruction': (
        'Read work.external_journal.content within this assigned role. Default selection is NONE; '
        'only the authorized coordinator selects an external journal for cross-host Codex. '
        'Managers pass this same retained method and Work identity to applicable native children. '
        'Materialization is not observed reading or compliance. Do not create a journal, seek creator '
        'credentials, change the host launcher or expand authority from this instruction alone.')}
    if 'planning' in carrier['work']:
        carrier['work_instruction'] += (
            ' Apply work.planning.content to the original goal and your selected work. Return the bounded '
            'change, observed integration result, evidence, remainder and next owner to the delegator.')
    if 'workspace_hygiene' in carrier['work']:
        carrier['work_instruction'] += (
            ' Apply this retained work.workspace_hygiene.content to the current topic, owned raw outputs '
            'and close/error/handoff disposition. Forward this same body; never replace it with a newer '
            'installed method during continuation. Guidance grants no cleanup capability or authority.')
    return carrier


def initialize(state, data, token, at):
    require(data.get('chief_profile') in (profile(), profile(legacy=True)), 'chief_profile_required')
    source = checked_source(data.get('chief_source'))
    state['chief'] = {'profile': deepcopy(data['chief_profile']), 'profile_sha256': digest(data['chief_profile']),
                      'source': source, 'source_sha256': digest(source), 'generation': 1, 'generations': {},
                      'decisions': {}}
    instructions = string(data.get('chief_instructions', 'Continue the owner objective with the existing project writer.'), 16000)
    state['chief']['generations']['1'] = new_generation(state, state['chief_id'], 1, token, at, instructions)


def new_generation(state, chief_id, generation, nonce, at, instructions, turnover=None):
    team = state['chief']
    identity = {'run_id': state['run_id'], 'chief_id': chief_id, 'generation': generation, 'nonce': nonce}
    body = {'schema': 'agentos.chief-bootstrap/v1', 'identity': identity, 'first_user_message': True,
            'objective': state['objective'], 'development_level': state['development_level'],
            'profile': deepcopy(team['profile']), 'profile_sha256': team['profile_sha256'],
            'source': deepcopy(team['source']), 'source_sha256': team['source_sha256'],
            'instructions': instructions, 'chat_policy': deepcopy(CHAT_POLICY), 'work_policy': deepcopy(WORK_POLICY),
            'required_action':
                'Read this pinned method. Inspect your own native controls and roster. Create or reuse exactly '
                'your THREE OWN DIRECT assistants for the three named roles using the exact native controls. '
                'Give each useful bounded work immediately with explicit inputs and fork_turns:none. '
                'Return actual handles and role reports, use each in a concrete Chief decision, and retain '
                'explicit limitations. Hired parents and their children do not count. Never repeat an UNKNOWN effect.'}
    if team['profile']['profile_id'] == 'main-chat-chief/v2':
        body['required_action'] += (
            ' You own coordination and acceptance decisions. Assign implementation and integration to a '
            'worker with the required scope, and verification to an independent reviewer. Check the first '
            'observed action. Apply the result to the roadmap and dispatch the next authorized ready item.')
    if 'work' in team['source']:
        body['required_action'] += (
            ' Read source.work.external_journal.content and select NONE by default at development entry; '
            'an external journal is an explicit cross-host Codex choice only. Source availability does '
            'not prove reading. If actually read, report external_journal_sha256 and work_content_digest '
            'together in source_readback; never claim automatic journal creation or observed compliance. '
            'Pass the same retained applicable method and Work identity to each delegated helper or worker.')
    if 'supervision_policy' in state:
        body.update(supervision=supervision.packet_description(state),
                    chat_policy=supervision.packet_delegation(state, CHAT_POLICY),
                    work_policy=supervision.packet_delegation(state, WORK_POLICY))
        body['supervision']['startup_notice']['fresh_notice_required'] = True
        body['required_action'] += ' ' + supervision.packet_instruction(body['supervision']['version'], codex_location=body['supervision'].get('codex_location'))
    if turnover is not None:
        body['turnover'] = deepcopy(turnover)
    packet = {**body, 'packet_sha256': digest(body)}
    return {'chief_id': chief_id, 'generation': generation, 'created_at': at, 'packet': packet,
            'url': None, 'attempts': [], 'delivery': None, 'adoption': None, 'observation': None,
            'helpers': {}, 'limits': []}


def generation(state, value=None):
    require(enabled(state), 'chief_requires_protocol_v4')
    value = state['chief']['generation'] if value is None else number(value, 1, 128)
    require(str(value) in state['chief']['generations'], 'chief_generation_unknown')
    return state['chief']['generations'][str(value)]


def packet(state, value=None):
    return deepcopy(generation(state, value)['packet'])


def current(state, item):
    require(item['generation'] == state['chief']['generation'] and item['chief_id'] == state['chief_id'],
            'chief_generation_not_current')


def fresh(at, checked_at, after):
    checked = instant(checked_at)
    require(instant(after) <= checked <= instant(at) and (instant(at) - checked).total_seconds() <= 300,
            'chief_observation_stale')


def check_capabilities(value):
    fields(value, CAPABILITIES)
    return {key: enum(value[key], ('supported', 'unavailable', UNKNOWN)) for key in CAPABILITIES}


def unique_url(state, item, url):
    conversation(url)
    require(item['url'] in {None, url}, 'chief_conversation_mismatch')
    require(all(p['url'] != url for p in state['parents'].values()), 'chief_is_not_hired_parent')
    require(all(g is item or (g['url'] != url and not any(
                attempt['outcome'] != 'absent' and attempt['observation'].get('url') == url for attempt in g['attempts']))
                for g in state['chief']['generations'].values()),
            'chief_conversation_in_use')


def send(state, data, event):
    fields(data, ('generation', 'surface_ref', 'sender_ref', 'mode', 'model', 'user_message_count',
                   'checked_at', 'evidence'), ('url', 'handoff_locator', 'frozen_carrier'))
    item = generation(state, data['generation'])
    # A successor's first message is sent by the still-current ledger writer.
    require(item['generation'] == state['chief']['generation'] or
            (state['rotation']['offer'] and item['packet'].get('turnover', {}).get('offer') == state['rotation']['offer']),
            'chief_generation_not_current')
    if item['generation'] == state['chief']['generation']:
        require(state['rotation']['phase'] == 'active' and instant(event['at']) < instant(state['rotation']['deadline']),
                'chief_drain_required')
    require(not item['delivery'] and not item['adoption'], 'chief_bootstrap_already_delivered')
    require(not item['attempts'] or item['attempts'][-1]['outcome'] == 'absent', 'chief_bootstrap_unknown')
    require(data['mode'] == 'chat_pro' and string(data['model'], 120).casefold() in {'6 pro', 'gpt-6 pro'}, 'chief_chat_pro_required')
    require(type(data['user_message_count']) is int and data['user_message_count'] == 0, 'chief_first_message_required')
    surface = identifier(data['surface_ref'])
    require(all(p['surface_ref'] != surface for p in state['parents'].values()), 'chief_surface_is_hired')
    require(all(g is item or not any(attempt['outcome'] != 'absent' and
                attempt['observation']['surface_ref'] == surface for attempt in g['attempts'])
                for g in state['chief']['generations'].values()), 'chief_surface_in_use')
    fresh(event['at'], data['checked_at'], item['created_at'])
    if 'url' in data:
        unique_url(state, item, data['url'])
    require(('frozen_carrier' in data) == ('handoff_locator' in data), 'frozen_carrier_required')
    observed_data = {k: v for k, v in data.items() if k != 'frozen_carrier'}
    observation = {**observed_data, 'surface_ref': identifier(data['surface_ref']),
                   'sender_ref': evidence_text(data['sender_ref']), 'evidence': evidence_text(data['evidence'])}
    attempt = {'event_id': event['event_id'], 'at': event['at'], 'outcome': 'unknown',
               'observation': observation, 'packet_sha256': item['packet']['packet_sha256']}
    if 'handoff_locator' in data:
        # Replay the physical text captured by the original intent. Future renderers
        # may change their wording or formatting even when the historical source is fixed.
        frozen = fields(data['frozen_carrier'], ('message', 'sha256'))
        message = string(frozen['message'], bootstrap_reference.MAX_FIRST_MESSAGE).encode()
        require(len(message) <= bootstrap_reference.MAX_FIRST_MESSAGE, 'bootstrap_reference_too_large')
        require(sha(message) == frozen['sha256'], 'frozen_carrier_digest')
        ref = json.loads(message)
        require(isinstance(ref, dict) and ref.get('schema') == 'agentos.chief-bootstrap-ref/v1'
                and ref.get('attempt_id') == event['event_id'] and ref.get('locator') == data['handoff_locator']
                and ref.get('identity') == item['packet']['identity']
                and ref.get('packet_sha256') == item['packet']['packet_sha256'], 'frozen_carrier_binding')
        attempt.update(reference=ref, message_sha256=frozen['sha256'])
    item['attempts'].append(attempt)


def readback(state, data, event):
    fields(data, ('generation', 'attempt_id', 'surface_ref', 'outcome', 'checked_at', 'evidence'),
           ('url', 'packet_sha256', 'user_ref', 'assistant_ref', 'user_message_index', 'accepted_at', 'message_sha256'))
    item = generation(state, data['generation'])
    require(item['attempts'] and item['attempts'][-1]['event_id'] == data['attempt_id'], 'chief_attempt_mismatch')
    attempt = item['attempts'][-1]
    require(attempt['outcome'] == 'unknown', 'chief_attempt_resolved')
    original = attempt['observation']
    require(data['surface_ref'] == original['surface_ref'], 'chief_surface_mismatch')
    fresh(event['at'], data['checked_at'], (attempt.get('readback') or {}).get('checked_at', attempt['at']))
    proof = evidence_text(data['evidence'])
    outcome = enum(data['outcome'], ('unknown', 'absent', 'delivered'))
    if 'reference' in attempt and outcome == 'delivered':
        require(data.get('message_sha256') == attempt['message_sha256'], 'chief_message_mismatch')
    else:
        require('message_sha256' not in data, 'unexpected_bootstrap_message_hash')
    if outcome == 'delivered':
        require(data.get('packet_sha256') == item['packet']['packet_sha256'], 'chief_packet_mismatch')
        require(type(data.get('user_message_index')) is int and data['user_message_index'] == 0,
                'chief_first_message_required')
        require(instant(attempt['at']) <= instant(data.get('accepted_at')) <= instant(data['checked_at']),
                'chief_first_turn_time')
        url = conversation(data.get('url'))
        require(original.get('url') in {None, url}, 'chief_conversation_mismatch')
        unique_url(state, item, url)
        user = evidence_text(data.get('user_ref'))
        assistant = evidence_text(data.get('assistant_ref'))
        require(user != assistant, 'chief_distinct_turns_required')
        item['url'] = url
        item['delivery'] = {**data, 'at': event['at'], 'event_id': event['event_id']}
    else:
        require(data.get('url') == original.get('url'), 'chief_original_conversation_required')
        require(not any(key in data for key in ('packet_sha256', 'user_ref', 'assistant_ref', 'user_message_index', 'accepted_at')),
                'chief_unconfirmed_delivery_fields')
    attempt.update(outcome=outcome, readback={'evidence': proof, 'checked_at': data['checked_at'], 'at': event['at']})


def adopt(state, data, event):
    fields(data, ('generation', 'identity', 'url', 'packet_sha256', 'profile_sha256', 'source_sha256',
                   'source_readback', 'assistant_ref', 'capabilities', 'checked_at', 'evidence'), ('handoff_readback',))
    item = generation(state, data['generation'])
    require(item['delivery'] is not None and item['adoption'] is None, 'chief_delivery_required')
    p = item['packet']
    require(data['identity'] == p['identity'] and data['url'] == item['url'] and
            all(data[key] == p[key] for key in ('packet_sha256', 'profile_sha256', 'source_sha256')),
            'chief_adoption_mismatch')
    require(data['assistant_ref'] == item['delivery']['assistant_ref'], 'chief_adoption_turn_mismatch')
    attempt = item['attempts'][-1]
    if 'reference' in attempt:
        handoff = data.get('handoff_readback')
        bootstrap_reference.check_handoff_readback(handoff, attempt, render_message(p).encode())
        fresh(event['at'], handoff['checked_at'], item['delivery']['accepted_at'])
    else:
        require('handoff_readback' not in data, 'unexpected_handoff_readback')
    proof = data['source_readback']
    fields(proof, ('implementation_sha256', 'policy_sha256', 'checked_at', 'evidence'),
           ('external_journal_sha256', 'work_content_digest'))
    require(all(proof[key] == p['source'][key] for key in ('implementation_sha256', 'policy_sha256')),
            'chief_source_readback_mismatch')
    fresh(event['at'], proof['checked_at'], item['delivery']['accepted_at'])
    evidence_text(proof['evidence'])
    if 'external_journal_sha256' in proof or 'work_content_digest' in proof:
        require('work' in p['source'] and 'external_journal_sha256' in proof and 'work_content_digest' in proof,
                'chief_work_readback_unbound')
        work = p['source']['work']
        require(proof['external_journal_sha256'] == work['external_journal']['content_sha256']
                and proof['work_content_digest'] == work['identity']['content_digest'],
                'chief_work_readback_mismatch')
    fresh(event['at'], data['checked_at'], item['delivery']['accepted_at'])
    evidence_text(data['evidence'])
    capabilities = check_capabilities(data['capabilities'])
    item['adoption'] = {**deepcopy(data), 'event_id': event['event_id'], 'at': event['at']}
    item['observation'] = {'capabilities': capabilities, 'checked_at': data['checked_at'],
                            'evidence': data['evidence']}


def observe(state, data, event):
    fields(data, ('generation', 'url', 'capabilities', 'checked_at', 'evidence'), ('supervision_policy',))
    item = generation(state, data['generation'])
    require(item['adoption'] is not None and data['url'] == item['url'], 'chief_adoption_required')
    fresh(event['at'], data['checked_at'], item['observation']['checked_at'])
    item['observation'] = {'capabilities': check_capabilities(data['capabilities']),
                            'checked_at': data['checked_at'], 'evidence': evidence_text(data['evidence'])}
    if 'supervision_policy' in data:
        current(state, item)
        state['supervision_policy'] = supervision.checked_settings(data['supervision_policy'], state)


def limit(state, data, event):
    fields(data, ('generation', 'role', 'control', 'reason', 'owner', 'next_action', 'evidence'))
    item = generation(state, data['generation'])
    enum(data['role'], ROLES)
    enum(data['control'], (*CAPABILITIES, 'capacity', 'operation', 'source'))
    for key in ('reason', 'owner', 'next_action', 'evidence'):
        evidence_text(data[key])
    require(len(item['limits']) < 128, 'chief_limit_bound')
    item['limits'].append({**data, 'event_id': event['event_id'], 'at': event['at']})


def offered(state, event):
    team = state['chief']
    value = max(int(key) for key in team['generations']) + 1
    require(value <= 128, 'chief_generation_bound')
    timer = state['rotation']
    for old in team['generations'].values():
        if old['chief_id'] == timer['offer']['successor_id']:
            require(not old['attempts'] or all(attempt['outcome'] == 'absent' for attempt in old['attempts']),
                    'chief_prior_bootstrap_not_absent')
    prior = generation(state)
    turnover = {'predecessor_id': state['chief_id'], 'predecessor_generation': prior['generation'],
                'offer': deepcopy(timer['offer']), 'checkpoint': deepcopy(timer['checkpoint']),
                'archives': deepcopy(state['archives']), 'roadmap': deepcopy(state.get('roadmap')),
                'parents': deepcopy(state['parents']), 'tasks': deepcopy(state['tasks']),
                'hired_children': deepcopy(state['children']), 'prior_helpers': deepcopy(prior['helpers']),
                'unresolved_chief_effects': pending_effects(state), 'pending_chief_reports': pending_reports(state)}
    if state.get('feedback'):
        turnover['open_feedback'] = deepcopy([issue for issue in state['feedback'].values() if issue['status'] != 'resolved'])
    if state.get('supervisor_orders'):
        turnover['supervisor_orders'] = deepcopy(state['supervisor_orders'])
    if 'response_recoveries' in state:
        turnover['response_recoveries'] = deepcopy(state['response_recoveries'])
    team['generations'][str(value)] = new_generation(state, timer['offer']['successor_id'], value,
                                                     event['token'], event['at'], prior['packet']['instructions'], turnover)


def qualified_successor(state, successor):
    matches = [g for g in state['chief']['generations'].values() if g['chief_id'] == successor and
               g['packet'].get('turnover', {}).get('offer') == state['rotation']['offer']]
    require(len(matches) == 1 and matches[0]['adoption'] is not None, 'chief_successor_adoption_required')
    return matches[0]


def pending_effects(state):
    """Carry original unresolved identities from every retained generation."""
    result = []
    for item in state['chief']['generations'].values():
        owner = {'chief_id': item['chief_id'], 'generation': item['generation'], 'created_at': item['created_at']}
        for attempt in item['attempts']:
            if attempt['outcome'] == 'unknown':
                result.append({**owner, 'kind': 'chief_bootstrap_send', 'attempt_id': attempt['event_id'],
                               'url': item['url'] or attempt['observation'].get('url'),
                               'surface_ref': attempt['observation']['surface_ref'],
                               'packet_sha256': attempt['packet_sha256'], 'outcome': 'unknown',
                               'readback': deepcopy(attempt.get('readback'))})
        for role, helper in item['helpers'].items():
            for operation in helper['operations']:
                if operation['outcome'] == 'unknown':
                    result.append({**owner, 'kind': operation['action'], 'role': role, 'url': item['url'],
                                   'provider_id': helper['provider_id'], 'native_path': helper['native_path'],
                                   'operation': deepcopy(operation)})
    return result


def pending_reports(state):
    result = []
    for item in state['chief']['generations'].values():
        for role, helper in item['helpers'].items():
            for episode in helper['episodes']:
                operation = next(op for op in helper['operations'] if op['id'] == episode['work_operation_id'])
                if operation['outcome'] == 'absent':
                    continue
                use = episode['use']
                if not use or use['disposition'] == 'deferred':
                    result.append({'chief_id': item['chief_id'], 'generation': item['generation'], 'url': item['url'],
                                   'role': role, 'episode': episode['episode'], 'operation_id': operation['id'],
                                   'result_id': episode['result']['event_id'] if episode['result'] else None,
                                   'result': deepcopy(episode['result']), 'disposition': deepcopy(use)})
    return result


def work_snapshot(state):
    """Exclude successor transport, retain the outgoing Chief's material work."""
    team = state['chief']
    item = generation(state)
    offer = state['rotation']['offer']
    return {'profile': team['profile'], 'source': team['source'], 'generation': team['generation'],
            'current': item, 'decisions': team['decisions'],
            'retained_generations': {k: v for k, v in team['generations'].items() if v is not item and
                                     not (offer and v['packet'].get('turnover', {}).get('offer') == offer)}}


def decision_basis(state):
    return digest([state['parents'], state['tasks'], state.get('roadmap')])


def remember_decision(state, event, before):
    if event['kind'] in DECISIONS and before != decision_basis(state):
        state['chief']['decisions'][event['event_id']] = {
            'kind': event['kind'], 'revision': event['revision'], 'at': event['at'], 'generation': state['chief']['generation'],
            'data_sha256': digest(event['data']), 'data': deepcopy(event['data']),
            'before_sha256': before, 'after_sha256': decision_basis(state)}


def view(state):
    item = generation(state)
    roles = {}
    for role in ROLES:
        helper = item['helpers'].get(role)
        confirmed = bool(helper and helper.get('provider_id') and helper.get('launch_receipt') and
                         helper['launch_receipt']['controls_qualified'])
        work = [episode for episode in helper['episodes'] if any(op['id'] == episode['work_operation_id'] and
                op['outcome'] != 'absent' for op in helper['operations'])] if helper else []
        used = bool(confirmed and work and all(episode.get('result') and episode.get('use') and
                    episode['use']['disposition'] != 'deferred' for episode in work))
        unknown = bool(helper and helper['operations'][-1]['outcome'] == 'unknown')
        roles[role] = {'confirmed': confirmed, 'used': used, 'operation_unknown': unknown,
                       'provider_id': helper.get('provider_id') if helper else None,
                       'observed_activity': helper.get('activity', UNKNOWN) if helper else UNKNOWN}
    qualified = item['adoption'] is not None and all(row['confirmed'] and row['used'] and not row['operation_unknown']
                                                   for row in roles.values())
    result = {'generation': item['generation'], 'chief_id': item['chief_id'], 'url': item['url'],
            'profile_sha256': state['chief']['profile_sha256'], 'source_adopted': item['adoption'] is not None,
            'required_count': 3, 'confirmed_count': sum(row['confirmed'] for row in roles.values()),
            'used_count': sum(row['used'] for row in roles.values()), 'roles': roles,
            'status': 'qualified' if qualified else 'incomplete', 'current_live_count': UNKNOWN,
            'retained_reports_pending': [row for row in pending_reports(state) if row['generation'] != item['generation']],
            'limitations': deepcopy(item['limits'])}
    if 'work' in state['chief']['source']:
        work = state['chief']['source']['work']
        proof = (item['adoption'] or {}).get('source_readback', {})
        result['work_method'] = {
            'version': work['identity']['version'], 'build_id': work['identity']['build_id'],
            'content_digest': work['identity']['content_digest'], 'availability': 'SHIPPED',
            'external_journal_materialized': True,
            'external_journal_sha256': work['external_journal']['content_sha256'],
            'agent_read_observation': 'REPORTED' if 'external_journal_sha256' in proof else 'NOT_RECORDED',
            'behavior_compliance': 'NOT_PROVEN',
        }
    return result


def actions(state):
    result = []
    item = generation(state)
    offer = state['rotation']['offer']
    targets = [item]
    if offer:
        targets.extend(g for g in state['chief']['generations'].values() if
                       g['packet'].get('turnover', {}).get('offer') == offer)
    for target in targets:
        binding = {'chief_id': target['chief_id'], 'generation': target['generation']}
        if not target['delivery']:
            pending = target['attempts'] and target['attempts'][-1]['outcome'] == 'unknown'
            result.append({'action': 'reconcile_chief_bootstrap' if pending else 'send_chief_first_message',
                           **binding, **({'attempt_id': target['attempts'][-1]['event_id']} if pending else {})})
        elif not target['adoption']:
            result.append({'action': 'read_chief_source_adoption', **binding})
        elif target is item:
            for role, row in view(state)['roles'].items():
                helper = target['helpers'].get(role)
                if helper:
                    for episode in helper['episodes']:
                        if episode['result'] and not episode['use']:
                            result.append({'action': 'use_chief_helper_result', **binding, 'role': role,
                                           'episode': episode['episode'], 'result_id': episode['result']['event_id']})
                        elif episode['use'] and episode['use']['disposition'] == 'deferred':
                            result.append({'action': 'resolve_deferred_chief_result', **binding, 'role': role,
                                           'episode': episode['episode'], 'result_id': episode['result']['event_id'],
                                           'owner': episode['use']['owner'], 'next_action': episode['use']['next_action']})
                missing = [key for key, value in target['observation']['capabilities'].items() if value != 'supported']
                action = ('reconcile_chief_native_operation' if row['operation_unknown'] else
                          'resolve_chief_settings' if helper and helper['provider_id'] and not row['confirmed'] else
                          'resolve_chief_capability' if not row['confirmed'] and missing else
                          'prepare_chief_helper' if not row['confirmed'] else
                          'reuse_chief_helper_when_work_ready' if helper['activity'] in {'idle', 'completed', 'interrupted'} else
                          'observe_chief_helper')
                result.append({'action': action, **binding, 'role': role,
                               **({'missing_controls': missing} if action == 'resolve_chief_capability' else {}),
                               **({'operation_id': helper['operations'][-1]['id']} if helper else {})})
    for old in state['chief']['generations'].values():
        if old is item or old in targets:
            continue
        if old['attempts'] and old['attempts'][-1]['outcome'] == 'unknown':
            result.append({'action': 'reconcile_chief_bootstrap', 'chief_id': old['chief_id'],
                           'generation': old['generation'], 'attempt_id': old['attempts'][-1]['event_id']})
        for role, helper in old['helpers'].items():
            if helper['operations'][-1]['outcome'] == 'unknown':
                result.append({'action': 'reconcile_chief_native_operation', 'chief_id': old['chief_id'],
                               'generation': old['generation'], 'role': role, 'url': old['url'],
                               'operation_id': helper['operations'][-1]['id']})
    for row in pending_reports(state):
        if row['generation'] == item['generation']:
            continue
        result.append({'action': 'use_chief_helper_result' if row['result_id'] else 'read_retained_chief_result',
                       **{key: row[key] for key in ('chief_id', 'generation', 'url', 'role', 'episode', 'operation_id', 'result_id')}})
    return result


def render_message(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


HANDLERS = {'chief_bootstrap_send': send, 'chief_bootstrap_readback': readback,
            'chief_adopt': adopt, 'chief_observe': observe, 'chief_limit': limit}
