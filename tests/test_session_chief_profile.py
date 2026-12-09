"""Public-store regressions for a Chief's first message and own native lineage."""

import hashlib
import tempfile
import unittest
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from agent_os.safeio import GateError
from agent_os.session_orchestration import chief_profile as chief
from agent_os.session_orchestration.lifecycle import recovery_digest, reduce_event
from agent_os.session_orchestration.store import RunStore

CONTROLS = {'model': 'gpt-6.2-astra', 'reasoning_effort': 'ultra', 'fork_turns': 'none'}
ROLES = ('roadmap_coord', 'contract_control', 'evidence_acceptance')
CAPS = {key: 'supported' for key in ('native_children', 'model', 'reasoning_effort', 'fork_turns')}


class MainChief(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.now = datetime(2030, 1, 1, tzinfo=UTC)
        self.store = self.reopen()
        self.init = {'event_id': 'init', 'chief_id': 'main', 'objective': 'Ship the verified catalog',
                     'chief_instructions': 'Use only the synthetic catalog fixture and return evidence.'}
        self.store.create(self.init)
        self.url = 'https://chatgpt.com/c/main-chief-fixture'

    @property
    def at(self):
        return self.now.isoformat()

    def reopen(self):
        return RunStore(self.root, 'chief-fixture', clock=lambda: self.now)

    def emit(self, kind, **data):
        state = self.store.status()
        return self.store.apply({'event_id': 'event-' + str(state['revision']), 'expected_revision': state['revision'],
                                 'chief_id': state['chief_id'], 'kind': kind, 'data': data})

    def sent(self, generation=1, url=None, **changes):
        if generation > 1:
            changes.setdefault('handoff_locator', {'journal_host': 'fixture', 'journal_root': str(self.root),
                                                   'archive_host': 'fixture', 'archive_root': '/fixture/archives'})
        return self.emit('chief_bootstrap_send', **{
            'generation': generation, 'surface_ref': 'chief-tab-' + str(generation), 'sender_ref': 'starter-first-message',
            'mode': 'chat_pro', 'model': '6 Pro', 'user_message_count': 0, 'checked_at': self.at,
            'evidence': 'Observed the empty selected Chat Pro composer', **({'url': url} if url else {}), **changes})

    def delivery(self, sent, generation=1, url=None):
        binding = ({k: sent[k] for k in ('packet_sha256', 'message_sha256')} if 'message_sha256' in sent
                   else {'packet_sha256': sent['packet']['packet_sha256']})
        return {'generation': generation, 'attempt_id': sent['event_id'], 'surface_ref': sent['surface_ref'],
                'url': url or self.url, 'outcome': 'delivered', **binding,
                'user_ref': 'first-user-' + str(generation), 'assistant_ref': 'first-assistant-' + str(generation),
                'user_message_index': 0, 'accepted_at': self.at, 'checked_at': self.at,
                'evidence': 'Actual first user message and distinct subsequent assistant'}

    def adoption(self, generation=1, url=None):
        p = self.store.packet(kind='chief-bootstrap', generation=generation)
        handoff = {}
        if generation > 1:
            attempt = self.store.status()['chief']['generations'][str(generation)]['attempts'][-1]
            ref = attempt['reference']
            bound_bytes = attempt['event_id'].encode() + b'\n' + chief.render_message(p).encode()
            handoff = {'handoff_readback': {
                'packet_sha256': p['packet_sha256'], 'full_message_sha256': ref['full_message_sha256'],
                'full_read_sha256': hashlib.sha256(bound_bytes).hexdigest(),
                'checkpoint_sha256': ref['checkpoint']['sha256'], 'archive_sha256': ref['archive']['sha256'],
                'checked_at': self.at, 'evidence': 'Synthetic read of the bound fixture packet and archive'}}
        return {'generation': generation, 'identity': p['identity'], 'url': url or self.url, **handoff,
                **{key: p[key] for key in ('packet_sha256', 'profile_sha256', 'source_sha256')},
                'source_readback': {**{key: p['source'][key] for key in ('implementation_sha256', 'policy_sha256')},
                                    'checked_at': self.at, 'evidence': 'Read the pinned policy and actual module inventory'},
                'assistant_ref': 'first-assistant-' + str(generation), 'capabilities': CAPS,
                'checked_at': self.at, 'evidence': 'The Chief read its current native controls'}

    def start(self, generation=1, url=None):
        sent = self.sent(generation, url)
        self.emit('chief_bootstrap_readback', **self.delivery(sent, generation, url))
        self.emit('chief_adopt', **self.adoption(generation, url))
        return sent

    def launch(self, role, action='spawn_agent', generation=1):
        return self.emit('chief_helper_intent', generation=generation, role=role, action=action,
                         instruction='Independently inspect the supplied scoped fixture and return a concrete finding.')

    def native_receipt(self, launch, role, generation=1, url=None, **extra):
        data = {'generation': generation, 'role': role, 'operation_id': launch['event_id'], 'url': url or self.url,
                'outcome': 'confirmed', 'checked_at': self.at, 'evidence': 'Returned native direct control receipt',
                'provider_id': '/root/' + role, 'native_path': '/root/' + role, 'parent_path': '/root',
                'invocation_ref': 'native-' + launch['event_id'], 'activity': 'running'}
        if launch['native_control'] == 'spawn_agent':
            data['accepted_controls'] = CONTROLS
        return {**data, **extra}

    def binding(self, role, generation=1, url=None):
        return {'generation': generation, 'role': role, 'url': url or self.url, 'provider_id': '/root/' + role,
                'native_path': '/root/' + role, 'parent_path': '/root'}

    def returned(self, role, launch, episode=1, generation=1, url=None, **extra):
        return self.emit('chief_helper_result', **{**self.binding(role, generation, url), 'episode': episode,
            'work_operation_id': launch['event_id'], 'result_ref': 'result-' + launch['event_id'],
            'summary': 'The fixture requires this concrete correction', 'evidence': 'Actual independent fixture read',
            'completed_at': self.at, **extra})

    def item(self, name):
        return {'item_id': name, 'objective': 'Correct ' + name, 'criteria': ['The fixture matches'],
                'requirements': {}, 'dependencies': [], 'write_scope': []}

    def use(self, role, returned, episode=1, **extra):
        decision = self.emit('roadmap', items=[self.item(role + '-' + str(episode))])
        return self.emit('chief_use', **{'generation': 1, 'role': role, 'episode': episode,
            'result_id': returned['event_id'], 'disposition': 'applied', 'decision_event': decision['event_id'],
            'reason': 'Added the actual missing correction to the execution roadmap',
            'evidence': 'The later roadmap event contains the corresponding work', **extra})

    def archive(self, checkpoint):
        item = self.store.status()['rotation']['checkpoint']
        return self.emit('archive', checkpoint=checkpoint, checkpoint_sha256=item['sha256'], sha256='ab'*32,
                         archive_id='catalog/chief-fixture/' + checkpoint,
                         archive_path='objects/catalog/chief-fixture/' + checkpoint + '--' + 'ab'*32 + '.zip',
                         readback='Synthetic durable archive fixture')

    def offer(self, successor='successor'):
        cp = self.emit('checkpoint', subject=self.store.status()['chief_id'], remaining='Review pending artifact',
                       next_action='Continue with the same goal', evidence='Read current work and original effects')
        self.archive(cp['event_id'])
        self.emit('drain', subject=self.store.status()['chief_id'], evidence='No further writer dispatch')
        return self.emit('handoff_offer', subject=self.store.status()['chief_id'], successor_id=successor,
                         writers_released=True, evidence='Single ledger writer is handing off')

    def test_default_first_packet_frozen_source_and_no_fake_parent(self):
        state = self.store.status()
        p = self.store.packet(kind='chief-bootstrap')
        self.assertEqual(state['protocol_version'], 4)
        self.assertEqual(p['profile']['profile_id'], 'main-chat-chief/v2')
        self.assertEqual(p['profile']['decision_owner'], 'chief')
        self.assertEqual(p['profile']['product_executor'], 'scoped_delegated_worker')
        self.assertNotIn('product_writer', p['profile'])
        self.assertIn('Assign implementation and integration to a worker with the required scope',
                      p['required_action'])
        self.assertEqual(p['profile']['count'], 3)
        self.assertEqual(set(p['profile']['roles']), set(ROLES))
        for role in ROLES:
            self.assertEqual({key: p['profile']['roles'][role][key] for key in CONTROLS}, CONTROLS)
        self.assertTrue(p['first_user_message'])
        self.assertIn('own direct native', p['source']['policy_text'])
        self.emit('roadmap', items=[self.item('later')])
        self.assertEqual(self.store.packet(kind='chief-bootstrap'), p)
        before = self.store.file.read_bytes()
        with patch.object(chief, 'default_source', return_value={'changed': 'new installed policy'}):
            retry = self.reopen().create(self.init)
        self.assertFalse(retry['committed'])
        self.assertEqual(self.store.file.read_bytes(), before)
        self.assertEqual(self.store.status()['parents'], {})
        self.assertEqual(self.store.status()['children'], {})

    def test_v4_missing_or_weakened_profile_is_refused(self):
        event = self.store.history()[0]
        current = event['data']['chief_profile']
        for profile in (None, {}, {**current, 'count': 2}, {**current, 'product_writer': 'chief'},
                        {**current, 'product_executor': 'chief'},
                        {**current, 'profile_id': 'main-chat-chief/v1'}):
            bad = deepcopy(event)
            if profile is None:
                del bad['data']['chief_profile']
            else:
                bad['data']['chief_profile'] = profile
            with self.subTest(profile=profile), self.assertRaisesRegex(GateError, 'chief_profile_required'):
                reduce_event(None, 'chief-fixture', bad)

    def test_caller_can_still_pin_the_exact_historical_profile(self):
        pinned = RunStore(self.root, 'pinned-chief', clock=lambda: self.now)
        pinned.create({**self.init, 'chief_profile': chief.profile(legacy=True)})
        packet = pinned.packet(kind='chief-bootstrap')
        self.assertEqual(packet['profile']['profile_id'], 'main-chat-chief/v1')
        self.assertEqual(packet['profile_sha256'],
                         'dbe1ebf568a8b8292c84428af528b0bf235f7a3b1a8d6498f2a334e40c1036f4')
        self.assertNotIn('You own coordination and acceptance decisions.', packet['required_action'])

    def test_first_send_is_exact_once_and_unbound_absence_cannot_attach_a_url(self):
        sent = self.sent()
        command = self.store.history()[-1]
        replay = self.reopen().apply({'event_id': command['event_id'], 'expected_revision': 1,
                                     'kind': command['kind'], 'data': command['data']})
        self.assertFalse(replay['external_attempt_once'])
        with self.assertRaisesRegex(GateError, 'chief_bootstrap_unknown'):
            self.sent()
        absent = {'generation': 1, 'attempt_id': sent['event_id'], 'surface_ref': sent['surface_ref'],
                  'outcome': 'absent', 'checked_at': self.at, 'evidence': 'Read the complete original surface history'}
        with self.assertRaisesRegex(GateError, 'chief_original_conversation_required'):
            self.emit('chief_bootstrap_readback', **absent, url=self.url)
        self.emit('chief_bootstrap_readback', **absent)
        self.assertTrue(self.sent()['external_attempt_once'])

    def test_posthoc_profile_wrong_turn_source_and_time_cannot_adopt(self):
        for changes in ({'model': None}, {'user_message_count': 1}):
            with self.subTest(changes=changes), self.assertRaises(GateError):
                self.sent(**changes)
        sent = self.sent()
        delivery = self.delivery(sent)
        with self.assertRaisesRegex(GateError, 'chief_first_message_required'):
            self.emit('chief_bootstrap_readback', **{**delivery, 'user_message_index': 1})
        self.now += timedelta(seconds=3)
        delivery.update(accepted_at=self.at, checked_at=self.at)
        self.emit('chief_bootstrap_readback', **delivery)
        adoption = self.adoption()
        for bad in ({**adoption, 'source_sha256': 'aa'*32}, {**adoption, 'assistant_ref': 'another-reply'},
                    {**adoption, 'source_readback': {**adoption['source_readback'],
                      'checked_at': (self.now-timedelta(seconds=2)).isoformat()}}):
            with self.subTest(bad=bad['assistant_ref']), self.assertRaises(GateError):
                self.emit('chief_adopt', **bad)
        self.emit('chief_adopt', **adoption)

    def test_both_surface_orders_reserve_pending_chief_and_hired_conversations(self):
        self.sent(url=self.url)
        self.emit('parent', parent_id='worker', mode='work', role='worker', owner_instruction={'work': True})
        for surface, url in [('chief-tab-1', None), ('other-tab', self.url)]:
            with self.assertRaises(GateError):
                self.emit('configure', parent_id='worker', mode='work', surface_ref=surface,
                          observed={}, evidence='Read the selected worker surface', **({'url': url} if url else {}))
        self.emit('configure', parent_id='worker', mode='work', surface_ref='hired-tab', observed={},
                  evidence='Read the selected worker surface')
        # A new Chief attempt cannot appropriate an already hired surface.
        self.emit('chief_bootstrap_readback', generation=1, attempt_id='event-1', surface_ref='chief-tab-1',
                  url=self.url, outcome='absent', checked_at=self.at, evidence='Confirmed original send was absent')
        with self.assertRaisesRegex(GateError, 'chief_surface_is_hired'):
            self.sent(surface_ref='hired-tab')

    def test_three_exact_direct_receipts_and_real_uses_qualify(self):
        self.start()
        launches = {role: self.launch(role) for role in ROLES}
        for role, launch in launches.items():
            self.assertEqual({key: launch['arguments'][key] for key in CONTROLS}, CONTROLS)
            self.assertEqual(launch['arguments']['task_name'], role)
            self.emit('chief_helper_readback', **self.native_receipt(launch, role))
            result = self.returned(role, launch)
            self.use(role, result)
        view = self.reopen().status()['chief_adoption']
        self.assertEqual((view['confirmed_count'], view['used_count'], view['status']), (3, 3, 'qualified'))
        self.assertEqual(view['current_live_count'], 'UNKNOWN')
        self.assertEqual(self.store.status()['children'], {})
        with self.assertRaisesRegex(GateError, 'chief_helper_already_exists'):
            self.launch(ROLES[0])
        with self.assertRaises(GateError):
            self.launch('fourth-role')

    def test_lower_controls_foreign_lineage_and_unknown_absence_hold_only_role(self):
        self.start()
        role = ROLES[0]
        launch = self.launch(role)
        receipt = self.native_receipt(launch, role)
        for extra in ({'accepted_controls': {**CONTROLS, 'reasoning_effort': 'medium'}},
                      {'url': 'https://chatgpt.com/c/hired-fixture'}, {'parent_path': '/root/hired'},
                      {'provider_id': 'UNKNOWN'}, {'invocation_ref': 'first-user-1'}):
            with self.subTest(extra=extra), self.assertRaises(GateError):
                self.emit('chief_helper_readback', **{**receipt, **extra})
        with self.assertRaisesRegex(GateError, 'observation_evidence_required'):
            self.emit('chief_helper_readback', generation=1, role=role, operation_id=launch['event_id'],
                      url=self.url, outcome='absent', checked_at=self.at, evidence='UNKNOWN')
        self.assertTrue(self.launch(ROLES[1])['external_attempt_once'])
        self.assertEqual(self.store.status()['chief_adoption']['confirmed_count'], 0)

    def test_actual_native_target_cannot_contradict_its_direct_role_path(self):
        self.start()
        role = ROLES[0]
        launch = self.launch(role)
        before = self.store.file.read_bytes()
        invalid = ('/root', 'root', '.', '..', '/root/contract_control',
                   '/root/other/roadmap_coord', 'other/roadmap_coord',
                   'contract_control', 'evidence_acceptance', ' /root/roadmap_coord ')
        for handle in invalid:
            with self.subTest(handle=handle), self.assertRaisesRegex(GateError, 'chief_helper_handle_mismatch'):
                self.emit('chief_helper_readback', **self.native_receipt(launch, role, provider_id=handle))
            self.assertEqual(self.store.file.read_bytes(), before)
        self.emit('chief_helper_readback', **self.native_receipt(
            launch, role, provider_id='opaque-native-8327', activity='idle'))
        reuse = self.launch(role, action='followup_task')
        self.assertEqual(reuse['arguments']['target'], 'opaque-native-8327')
        for other, handle in ((ROLES[1], ROLES[1]), (ROLES[2], '/root/' + ROLES[2])):
            called = self.launch(other)
            self.emit('chief_helper_readback', **self.native_receipt(called, other, provider_id=handle))
        self.assertEqual(self.store.status()['chief_adoption']['confirmed_count'], 3)

    def test_effective_mismatch_is_retained_without_qualifying_requested_controls(self):
        self.start()
        role = ROLES[0]
        launch = self.launch(role)
        self.emit('chief_helper_readback', **self.native_receipt(launch, role,
                  provider_effective={**CONTROLS, 'reasoning_effort': 'medium'}))
        self.assertEqual(self.store.status()['chief_adoption']['confirmed_count'], 0)
        self.assertEqual(self.store.status()['chief']['generations']['1']['helpers'][role]['provider_id'], '/root/' + role)

    def test_uses_require_actual_role_result_and_later_authoritative_decision(self):
        self.start()
        self.emit('plan', work=1, chat_pro=0, owner_instruction={'work': True})
        early = self.emit('roadmap', items=[self.item('early')])
        role = ROLES[0]
        launch = self.launch(role)
        self.emit('chief_helper_readback', **self.native_receipt(launch, role))
        result = self.returned(role, launch)
        data = {'generation': 1, 'role': role, 'episode': 1, 'result_id': result['event_id'],
                'disposition': 'applied', 'decision_event': early['event_id'],
                'reason': 'Specific recommendation', 'evidence': 'Observed resulting work decision'}
        with self.assertRaisesRegex(GateError, 'chief_later_decision_required'):
            self.emit('chief_use', **data)
        with self.assertRaises(GateError):
            self.emit('chief_use', **{**data, 'role': ROLES[1]})
        no_change = self.emit('plan', work=1, chat_pro=0, owner_instruction={'work': True})
        with self.assertRaisesRegex(GateError, 'chief_later_decision_required'):
            self.emit('chief_use', **{**data, 'decision_event': no_change['event_id']})
        self.assertEqual(self.store.status()['chief_adoption']['used_count'], 0)
        self.use(role, result)
        self.assertEqual(self.store.status()['chief_adoption']['used_count'], 1)

    def test_reopen_reuses_handle_and_stale_idle_cannot_trigger_another_turn(self):
        self.start()
        role = ROLES[0]
        launch = self.launch(role)
        self.emit('chief_helper_readback', **self.native_receipt(launch, role, activity='idle'))
        old_time = self.at
        self.now += timedelta(seconds=60)
        resumed = self.launch(role, action='followup_task')
        self.now += timedelta(seconds=60)
        self.emit('chief_helper_readback', **self.native_receipt(resumed, role))
        self.store = self.reopen()
        self.now += timedelta(seconds=60)
        with self.assertRaisesRegex(GateError, 'chief_observation_stale'):
            self.emit('chief_helper_observe', **self.binding(role), activity='idle', checked_at=old_time,
                      evidence='An older idle screenshot')
        with self.assertRaisesRegex(GateError, 'chief_helper_not_idle'):
            self.launch(role, action='followup_task')
        self.assertEqual(len(self.store.status()['chief']['generations']['1']['helpers'][role]['episodes']), 2)

    def test_partial_capacity_preserves_independent_hired_frontier(self):
        self.start()
        for role in ROLES[:2]:
            launch = self.launch(role)
            self.emit('chief_helper_readback', **self.native_receipt(launch, role))
        self.emit('chief_limit', generation=1, role=ROLES[2], control='capacity', reason='Third native slot is unavailable',
                  owner='main', next_action='Read the original provider roster when a slot is free', evidence='Actual two-slot roster')
        self.emit('parent', parent_id='worker', mode='work', role='worker', owner_instruction={'work': True})
        self.emit('configure', parent_id='worker', mode='work', surface_ref='work-tab',
                  observed={'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Standard'},
                  capabilities={'linux': 'supported'}, evidence='Selected Work controls')
        self.emit('roadmap', items=[self.item('independent')])
        actions = self.store.next()['actions']
        self.assertTrue(any(a['action'] == 'assign_roadmap_item' and a['item_id'] == 'independent' for a in actions))
        self.assertEqual(self.store.status()['chief_adoption']['status'], 'incomplete')
        self.assertEqual(self.store.status()['chief_adoption']['required_count'], 3)

    def test_late_episode_report_defer_and_exact_resolution_preserve_new_running_work(self):
        self.start()
        role = ROLES[0]
        first = self.launch(role)
        self.emit('chief_helper_readback', **self.native_receipt(first, role, activity='completed'))
        completed = self.at
        self.now += timedelta(seconds=1)
        second = self.launch(role, action='followup_task')
        self.now += timedelta(seconds=1)
        self.emit('chief_helper_readback', **self.native_receipt(second, role))
        returned = self.returned(role, first, completed_at=completed)
        helper = self.store.status()['chief']['generations']['1']['helpers'][role]
        self.assertEqual(helper['activity'], 'running')
        self.assertTrue(any(a['action'] == 'use_chief_helper_result' and a['episode'] == 1 and
                            a['result_id'] == returned['event_id'] for a in self.store.next()['actions']))
        deferred = self.emit('chief_use', generation=1, role=role, episode=1, result_id=returned['event_id'],
                             disposition='deferred', reason='The input contract needs verification', owner='main',
                             next_action='Verify the identified input before disposition', evidence='Concrete input check pending')
        decision = self.emit('roadmap', items=[self.item('repair-input')])
        use = {'generation': 1, 'role': role, 'episode': 1, 'result_id': returned['event_id'],
               'disposition': 'applied', 'decision_event': decision['event_id'], 'resolves': 'wrong-use',
               'reason': 'The finding requires an input repair', 'evidence': 'Actual repair step was added'}
        with self.assertRaisesRegex(GateError, 'chief_use_result_mismatch'):
            self.emit('chief_use', **use)
        self.emit('chief_use', **{**use, 'resolves': deferred['event_id']})
        helper = self.store.status()['chief']['generations']['1']['helpers'][role]
        self.assertEqual([row['disposition'] for row in helper['episodes'][0]['uses']], ['deferred', 'applied'])
        self.assertFalse(self.store.status()['chief_adoption']['roles'][role]['used'])
        latest = self.returned(role, second, episode=2)
        self.assertFalse(self.store.status()['chief_adoption']['roles'][role]['used'])
        self.use(role, latest, episode=2)
        self.assertTrue(self.store.status()['chief_adoption']['roles'][role]['used'])

    def test_stale_absence_cannot_replace_a_newer_unknown_observation(self):
        sent = self.sent()
        original_time = self.now
        self.now += timedelta(seconds=90)
        data = {'generation': 1, 'attempt_id': sent['event_id'], 'surface_ref': sent['surface_ref'],
                'outcome': 'unknown', 'checked_at': self.at, 'evidence': 'The current original send is still uncertain'}
        self.emit('chief_bootstrap_readback', **data)
        self.now += timedelta(seconds=5)
        with self.assertRaisesRegex(GateError, 'chief_observation_stale'):
            self.emit('chief_bootstrap_readback', **{**data, 'outcome': 'absent',
                      'checked_at': (original_time + timedelta(seconds=10)).isoformat()})
        self.emit('chief_bootstrap_readback', **{**data, 'outcome': 'absent', 'checked_at': self.at,
                  'evidence': 'Fresh authoritative absence for the original first message'})
        self.start()
        launch = self.launch(ROLES[0])
        native_time = self.now
        self.now += timedelta(seconds=90)
        data = {'generation': 1, 'role': ROLES[0], 'operation_id': launch['event_id'], 'url': self.url,
                'outcome': 'unknown', 'checked_at': self.at, 'evidence': 'The original native result is still uncertain'}
        self.emit('chief_helper_readback', **data)
        self.now += timedelta(seconds=5)
        with self.assertRaisesRegex(GateError, 'chief_observation_stale'):
            self.emit('chief_helper_readback', **{**data, 'outcome': 'absent',
                      'checked_at': (native_time + timedelta(seconds=10)).isoformat()})
        with self.assertRaisesRegex(GateError, 'chief_native_operation_unknown'):
            self.launch(ROLES[0])

    def test_rotation_requires_first_source_adoption_and_preserves_original_unknown(self):
        self.start()
        original = self.launch(ROLES[0])
        self.offer()
        state = self.store.status()
        checkpoint = state['rotation']['checkpoint']['work_sha256']
        offer = state['rotation']['offer']
        ack = {'subject': 'main', **{key: offer[key] for key in ('successor_id', 'offer_id', 'checkpoint_sha256', 'nonce')},
               'evidence': 'The successor acknowledges this archived work'}
        with self.assertRaisesRegex(GateError, 'chief_successor_adoption_required'):
            self.emit('handoff_ack', **ack)
        new_url = 'https://chatgpt.com/c/successor-fixture'
        self.start(2, new_url)
        self.assertEqual(recovery_digest(self.store.status(), 'main'), checkpoint)
        self.emit('handoff_ack', **ack)
        state = self.reopen().status()
        self.assertEqual((state['chief_id'], state['chief']['generation']), ('successor', 2))
        self.assertEqual(state['chief_adoption']['confirmed_count'], 0)
        pending = state['chief']['generations']['1']['helpers'][ROLES[0]]['operations'][0]
        self.assertEqual((pending['id'], pending['outcome']), (original['event_id'], 'unknown'))
        self.assertTrue(any(a['action'] == 'reconcile_chief_native_operation' and a['generation'] == 1
                            for a in self.store.next()['actions']))
        with self.assertRaisesRegex(GateError, 'chief_generation_not_current'):
            self.launch(ROLES[1], generation=1)
        self.emit('chief_helper_readback', **self.native_receipt(original, ROLES[0], activity='completed'))
        self.assertEqual(self.store.status()['chief_adoption']['confirmed_count'], 0)
        old_result = self.returned(ROLES[0], original)
        self.assertTrue(any(a['action'] == 'use_chief_helper_result' and a['result_id'] == old_result['event_id']
                            for a in self.store.next()['actions']))
        self.use(ROLES[0], old_result)
        old_use = self.store.status()['chief']['generations']['1']['helpers'][ROLES[0]]['episodes'][0]['use']
        self.assertEqual((old_use['used_by'], old_use['used_in_generation']), ('successor', 2))
        self.assertEqual(self.store.status()['chief_adoption']['confirmed_count'], 0)

    def test_superseded_unsent_offer_uses_only_current_packet_and_original_unknown_is_not_resent(self):
        self.start()
        self.offer()
        old = self.store.status()['rotation']['offer']
        cp = self.emit('checkpoint', subject='main', supersedes=old['offer_id'], remaining='A changed owned next step',
                       next_action='Use the updated archive', evidence='The roadmap checkpoint was updated')
        self.archive(cp['event_id'])
        self.emit('handoff_offer', subject='main', successor_id='successor', writers_released=True,
                  evidence='The current handoff offer')
        sends = [a for a in self.store.next()['actions'] if a['action'] == 'send_chief_first_message']
        self.assertEqual([a['generation'] for a in sends], [3])
        with self.assertRaisesRegex(GateError, 'chief_generation_not_current'):
            self.sent(2)
        self.start(3, 'https://chatgpt.com/c/current-successor')
        current = self.store.status()['rotation']['offer']
        self.emit('handoff_ack', subject='main', **{key: current[key] for key in
                  ('successor_id', 'offer_id', 'checkpoint_sha256', 'nonce')}, evidence='Current successor receipt')
        self.assertEqual(self.store.status()['chief']['generation'], 3)

    def test_new_turnover_contains_superseded_unknown_first_message_identity(self):
        self.start()
        self.offer('old-successor')
        unknown_url = 'https://chatgpt.com/c/uncertain-successor'
        unknown = self.sent(2, unknown_url)
        old = self.store.status()['rotation']['offer']
        cp = self.emit('checkpoint', subject='main', supersedes=old['offer_id'], remaining='Reconcile the original send',
                       next_action='Continue independent work in a different successor', evidence='Original attempt retained')
        self.archive(cp['event_id'])
        with self.assertRaisesRegex(GateError, 'chief_prior_bootstrap_not_absent'):
            self.emit('handoff_offer', subject='main', successor_id='old-successor', writers_released=True,
                      evidence='Attempted replacement cannot erase the original send')
        self.emit('handoff_offer', subject='main', successor_id='new-successor', writers_released=True,
                  evidence='Independent successor with retained original effect')
        packet = self.reopen().packet(kind='chief-bootstrap', generation=3)
        pending = packet['turnover']['unresolved_chief_effects']
        self.assertEqual([(r['attempt_id'], r['url'], r['surface_ref']) for r in pending],
                         [(unknown['event_id'], unknown_url, unknown['surface_ref'])])
        before = self.store.status()['rotation']['checkpoint']['work_sha256']
        self.emit('chief_bootstrap_readback', generation=2, attempt_id=unknown['event_id'],
                  surface_ref=unknown['surface_ref'], url=unknown_url, outcome='absent', checked_at=self.at,
                  evidence='Fresh lookup resolved the abandoned original attempt')
        self.assertNotEqual(recovery_digest(self.store.status(), 'main'), before)

    def test_incomplete_profile_cannot_be_closed_as_accepted(self):
        self.emit('roadmap', items=[self.item('result')])
        # No claim about completing unexecuted roadmap rows or the absent Chief team.
        cp = self.emit('checkpoint', subject='main', remaining='Source and helpers are still missing',
                       next_action='Deliver the initial Chief packet', evidence='Read current incomplete status')
        self.archive(cp['event_id'])
        with self.assertRaises(GateError):
            self.emit('finish', summary='A partial checkpoint', evidence='Actual current status')
        closed = self.emit('finish', summary='A partial checkpoint', evidence='Actual current status',
                           remaining='Initial Chief adoption and the catalog work', next_action='Deliver the first packet')
        self.assertNotEqual(closed['completion']['goal_status'], 'accepted')
        self.assertEqual(closed['completion']['chief_adoption']['status'], 'incomplete')

    def test_explicit_v2_is_readable_compatibility_without_chief_adoption_claim(self):
        with tempfile.TemporaryDirectory() as root:
            store = RunStore(root, 'legacy', clock=lambda: self.now)
            store.create({'event_id': 'opened', 'chief_id': 'legacy', 'objective': 'Compatibility fixture', 'protocol_version': 2})
            self.assertNotIn('chief', store.status())
            self.assertNotIn('chief_adoption', store.poll())
            with self.assertRaisesRegex(GateError, 'chief_requires_protocol_v4'):
                store.packet(kind='chief-bootstrap')


if __name__ == '__main__':
    unittest.main()
