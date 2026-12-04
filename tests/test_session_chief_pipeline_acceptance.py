"""Protocol-3 acceptance over a private journal. Provider observations in these tests are synthetic."""

import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from typing import ClassVar

from test_session_pipeline_acceptance import SessionJournalFixture

import agent_os


class ChiefPipelineAcceptance(SessionJournalFixture):
    # Preserve the published protocol-3 wire when the current default advances.
    init_options: ClassVar[dict] = {'protocol_version': 3}
    duties = ('roadmap', 'contracts', 'acceptance')
    policy_source: ClassVar[dict] = {'ref': 'fixture-chief-instructions', 'sha256': sha256(b'owner-instructions').hexdigest()}
    controls: ClassVar[dict] = {'native_children': 'supported', 'child_model': 'supported', 'child_effort': 'supported'}

    def command(self, kind, event_id, data):
        command = super().command(kind, event_id, data)
        command['chief_id'] = self.store.status()['chief_id']
        return command

    def cold(self, *args):
        result = subprocess.run(
            [sys.executable, '-m', 'agent_os', 'sessions', *args, '--root', str(self.root), '--run', 'catalog'],
            cwd=self.root, env={**os.environ, 'PYTHONPATH': str(Path(agent_os.__file__).resolve().parents[1])},
            check=True, capture_output=True, text=True, timeout=15,
        )
        return json.loads(result.stdout)

    def bootstrap(self, chief='chief'):
        command = self.command('chief_bootstrap', 'boot-' + chief, {
            'chief_id': chief, 'surface_ref': 'tab-' + chief, 'source': self.policy_source,
            'url': 'https://chatgpt.com/c/fixture-' + chief,
        })
        receipt = self.store.apply(command)
        self.assertTrue(receipt['external_attempt_once'])
        self.assertFalse(self.store.apply(command)['external_attempt_once'])
        packet = receipt['packet']
        self.assertEqual(packet['chief_mode'], 'chat_pro')
        self.assertEqual(packet['requested_composer'], '6 Pro')
        self.assertEqual(self.cold('packet', '--kind', 'chief', '--chief', chief), packet)
        return packet

    def adopt(self, chief='chief', capabilities=None):
        packet = self.bootstrap(chief)
        binding = {'chief_id': chief, 'attempt_id': 'boot-' + chief, 'surface_ref': 'tab-' + chief,
                   'url': 'https://chatgpt.com/c/fixture-' + chief}
        self.apply('chief_bootstrap_readback', 'uncertain-' + chief, **binding, outcome='unknown',
                   evidence='Destination disconnected after original send')
        self.reopen()
        self.refused('chief_bootstrap', chief_id=chief, surface_ref='tab-' + chief, source=self.policy_source)
        delivered = {**binding, 'outcome': 'delivered', 'packet_sha256': packet['packet_sha256'],
                     'user_ref': 'policy-send-' + chief, 'assistant_ref': 'policy-reply-' + chief,
                     'evidence': 'Read starter message and subsequent Chief reply on this surface'}
        self.refused('chief_bootstrap_readback', **{**delivered, 'url': 'https://chatgpt.com/c/unrelated'})
        self.refused('chief_bootstrap_readback', **{**delivered, 'packet_sha256': '00' * 32})
        self.apply('chief_bootstrap_readback', 'delivered-' + chief, **delivered)
        ack = {'chief_id': chief, 'packet_sha256': packet['packet_sha256'], 'source': self.policy_source,
               'assistant_ref': delivered['assistant_ref'], 'capabilities': capabilities or self.controls,
               'mode': 'chat_pro', 'observed': {'model': '6 Pro'},
               'evidence': 'Chief read the assigned owner policy and native controls'}
        self.refused('chief_ack', **{**ack, 'mode': 'work'})
        self.refused('chief_ack', **{**ack, 'observed': {'model': 'Sol'}})
        self.refused('chief_ack', **{**ack, 'source': {**self.policy_source, 'sha256': '00' * 32}})
        self.apply('chief_ack', 'adopt-' + chief, **ack)
        return packet

    def child_read(self, op, label, *, release=False):
        data = {'child_id': op['child_id'], 'operation_id': op['event_id'], 'outcome': 'confirmed',
                'provider_id': 'native-' + label, 'activity': 'completed' if release else 'running',
                'evidence': 'Read native activity for ' + label}
        if release:
            data['release'] = True
        suffix = '-release' if release else '-bound'
        self.apply('child_readback', label + suffix, **data)

    def launch_helpers(self, chief='chief', adopted=False):
        if not adopted:
            self.adopt(chief)
        helpers = {}
        for duty in self.duties:
            label = chief + '-' + duty
            op = self.apply('chief_helper_plan', 'spawn-' + label, chief_id=chief, duty=duty)
            self.assertTrue(op['external_attempt_once'])
            self.refused('chief_helper_plan', chief_id=chief, duty=duty)
            self.child_read(op, label)
            helpers[duty] = op
        return helpers

    def observation(self, lane):
        snap = super().observation(lane)
        if lane.startswith('chat'):
            snap.update(mode='chat_pro', observed={'model': '6 Pro'})
        snap['capabilities'].update(self.controls)
        return snap

    def hire(self, lane):
        obs = self.observation(lane)
        self.apply('parent', 'hire-' + lane, parent_id=lane, mode=obs['mode'], role='worker',
                   **({'owner_instruction': {'work': True, 'speed': 'ultrafast'}} if obs['mode'] == 'work' else {}))
        obs.pop('checked_at')
        self.apply('configure', 'configure-' + lane, parent_id=lane, **obs)

    def spec(self, task, path, dependencies=()):
        return {'item_id': task, 'objective': 'Check ' + task, 'criteria': ['Fixture matches'],
                'write_scope': [path], 'dependencies': list(dependencies), 'requirements': self.requirements, **self.source}

    def bind(self, task, lane, item=None):
        self.apply('assign', 'bind-' + task, task_id=task, parent_id=lane, roadmap_item=item or task)

    def delegated_output(self, task, content, effort):
        packet = self.store.packet(task)
        order = {'identity': packet['identity'], 'path': '/root/fixture-reader',
                 'objective': 'Generate the scoped fixture output', 'write_scope': packet['write_scope']}
        chat = packet['identity']['parent_id'].startswith('chat')
        model = 'gpt-6.2-astra' if chat else 'gpt-6.2-sol'
        wrong_model = 'gpt-6.2-sol' if chat else 'gpt-6.2-astra'
        self.refused('child_plan', **order, settings={'model': wrong_model})
        settings = {'model': model, 'effort': effort, 'reason': 'Selected for this scoped fixture comparison'}
        op = self.apply('child_plan', 'delegate-' + task, **order, settings=settings)
        self.assertEqual(op['applicable_settings']['model'], model)
        self.assertEqual(op['applicable_settings']['effort'], effort)
        recorded = self.store.status()['children'][op['child_id']]
        self.assertEqual(recorded['parent_id'], packet['identity']['parent_id'])
        self.assertEqual(recorded['task_id'], task)
        self.child_read(op, task)
        self.refused('child_control', child_id=op['child_id'], owner_id='chief', action='followup_task',
                     instruction='Reject a direct Chief followup to a hired worker')
        path = self.root / packet['write_scope'][0]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        digest = sha256(path.read_bytes()).hexdigest()
        self.apply('child_result', 'artifact-' + task, child_id=op['child_id'], activity_ref='worker-output-' + task,
                   summary='Checked fixture bytes', evidence='sha256-' + digest)
        self.child_read(op, task, release=True)
        return digest

    def result_data(self, task):
        return {'identity': self.store.packet(task)['identity'], 'writers_released': True,
                'evidence': 'Fixture delivery ' + task, 'summary': 'Returned fixture output ' + task}

    def observed_review(self, reviewer, task, review_id, verdict, verification, evidence, resolves=()):
        decision = {'task_id': task, 'child_id': reviewer['child_id'], 'verdict': verdict,
                    'verification': verification, 'evidence': evidence, 'resolves': list(resolves)}
        self.refused('chief_review', **decision, operation_id=reviewer['event_id'])
        op = self.apply('child_control', 'review-op-' + task, child_id=reviewer['child_id'],
                        owner_id='chief', action='followup_task', review_task=task, instruction='Independently verify result ' + task)
        self.refused('chief_review', **decision, operation_id=op['event_id'])
        readback = {'child_id': reviewer['child_id'], 'operation_id': op['event_id'],
                    'provider_id': 'native-chief-acceptance', 'outcome': 'confirmed'}
        self.apply('child_readback', 'working-on-' + task, **readback,
                   activity='running', evidence='Reviewer is working on the assigned candidate')
        self.refused('chief_review', **decision, operation_id=op['event_id'])
        self.refused('child_control', child_id=reviewer['child_id'], owner_id='chief', action='followup_task',
                     review_task='x', instruction='Do not replace this pending review with another')
        self.apply('child_readback', 'reviewer-return-' + task, **readback,
                   activity='completed', evidence='Observed reviewer return: ' + evidence)
        self.refused('chief_review', **{**decision, 'task_id': 'x'}, operation_id=op['event_id'])
        self.apply('chief_review', review_id, **decision, operation_id=op['event_id'])
        self.refused('chief_review', **decision, operation_id=op['event_id'])

    def test_default_starter_packet_and_three_direct_native_helpers(self):
        self.assertEqual(self.store.status()['protocol_version'], 3)
        helpers = self.launch_helpers()
        packet = self.store.chief_packet('chief')
        self.assertEqual(packet['helper_count'], 3)
        self.assertEqual({row['duty'] for row in packet['native_helpers']}, set(self.duties))
        self.refused('chief_helper_plan', chief_id='chief', duty='roadmap', settings={'effort': 'medium'})
        self.assertEqual(packet['source'], self.policy_source)
        self.assertEqual(packet['objective'], self.goal)
        for row in packet['native_helpers']:
            self.assertEqual(row['requested'], {'model': 'gpt-6.2-astra', 'effort': 'ultra'})
        state = self.cold('status')
        self.assertEqual(state['parents'], {})
        children = [state['children'][op['child_id']] for op in helpers.values()]
        self.assertEqual(len({c['provider_id'] for c in children}), 3)
        self.assertEqual(state['chief_generations']['chief']['observed']['model'], '6 Pro')
        for child in children:
            self.assertEqual(child['lineage'], 'chief')
            self.assertEqual(child['session_id'], 'fixture-chief')
            self.assertEqual(child['requested']['model'], 'gpt-6.2-astra')
            self.assertEqual(child['requested']['effort'], 'ultra')
            self.assertEqual(child['observed']['model'], 'UNKNOWN')
            self.assertEqual(child['observed']['effort'], 'UNKNOWN')
        self.refused('chief_helper_plan', chief_id='chief', duty='fourth')

    def test_unavailable_chief_native_controls_cannot_masquerade_as_a_team(self):
        self.hire('work')
        self.assign('ready-work', 'work', 'prices')
        self.refused('dispatch', task_id='ready-work', observation=self.observation('work'))
        self.refused('chief_helper_plan', chief_id='chief', duty='roadmap')
        self.adopt(capabilities={**self.controls, 'native_children': 'unavailable'})
        self.refused('chief_helper_plan', chief_id='chief', duty='roadmap')
        self.assertEqual(self.cold('status')['children'], {})
        unmet = [r for r in self.store.next()['actions'] if r['action'] == 'qualify_chief_helper']
        self.assertEqual({r['duty'] for r in unmet}, set(self.duties))

    def test_two_running_chat_lanes_take_successors_before_failed_result_is_repaired(self):
        helpers = self.launch_helpers()
        for lane in ('chat-a', 'chat-x', 'work'):
            self.hire(lane)
        paths = {'a': 'catalog/labels', 'b': 'catalog/prices', 'x': 'notes/alpha', 'y': 'notes/beta'}
        items = [self.spec(task, path) for task, path in paths.items()]
        items += [self.spec('overlap', 'CATALOG/LABELS'), self.spec('consumer', 'guide', ['a'])]
        self.apply('roadmap', 'work-items', items=items)
        for current, successor, lane in [('a', 'b', 'chat-a'), ('x', 'y', 'chat-x')]:
            self.bind(current, lane)
            self.start(current, lane)
            self.bind(successor, lane)
            self.refused('result', **self.result_data(current))
        pipelines = self.store.next()['lanes']
        self.assertEqual([(pipelines[k]['current'], pipelines[k]['next']) for k in ('chat-a', 'chat-x')],
                         [('a', 'b'), ('x', 'y')])

        for current, successor, lane, value in [('a', 'b', 'chat-a', b'RED'), ('x', 'y', 'chat-x', b'12')]:
            self.delegated_output(current, value, 'medium' if current == 'a' else 'high')
            if current == 'a':
                self.refused('result', **self.result_data('x'))
            receipt = self.apply('result', 'result-' + current, **self.result_data(current))
            actions = [(row['action'], row.get('task_id')) for row in receipt['continuation']['actions']]
            self.assertIn(('prepare_dispatch', successor), actions)
            pipeline = receipt['continuation']['lanes'][lane]
            self.assertEqual(pipeline['next'], successor)
            self.assertIn(current, pipeline['awaiting_review'])
            self.start(successor, lane)
        self.apply('roadmap', 'new-step-while-running', items=[self.spec('followup', 'followup', ['consumer'])])
        chat_packets = [self.store.packet(task) for task in ('a', 'x', 'b', 'y')]
        for packet in chat_packets:
            self.assertEqual(packet['delegation'], self.store.chief_packet('chief')['chat_policy'])
        self.bind('overlap', 'work')
        self.refused('dispatch', task_id='overlap', observation=self.observation('work'))
        held = self.store.next()['lanes']['work']['held_next']
        self.assertEqual(held['overlap'], 'sessions_write_scope_reserved')
        self.refused('assign', task_id='early-consumer', parent_id='work', roadmap_item='consumer')
        self.refused('accept', identity=self.store.packet('a')['identity'], evidence='Seen a candidate',
                     verification='Unreviewed result')
        review = {'task_id': 'a', 'verdict': 'fail', 'verification': 'Expected BLUE, file contains RED',
                  'evidence': 'Independent reader observed ' + (self.root / paths['a']).read_text()}
        self.refused('chief_review', **review, child_id=helpers['contracts']['child_id'],
                     operation_id=helpers['contracts']['event_id'])
        self.observed_review(helpers['acceptance'], 'a', 'red-failed', 'fail', review['verification'], review['evidence'])
        self.apply('roadmap_unmet', 'unmet-a', item_id='a', criterion='Fixture matches', evidence='Actual RED fixture')
        self.apply('return', 'repair-a', **self.result_data('a'), reason='Repair the RED label in the same scope')
        self.bind('a2', 'work', 'a')
        self.start('a2', 'work')
        self.refused('result', **self.result_data('a2'))
        self.delegated_output('a2', b'BLUE', 'high')
        self.apply('result', 'result-a2', **self.result_data('a2'))
        self.apply('roadmap_probe', 'blue-observed', item_id='a', criterion='Fixture matches', outcome='met',
                   evidence='New reader observed ' + (self.root / paths['a']).read_text())
        self.observed_review(helpers['acceptance'], 'a2', 'blue-verified', 'pass',
                             'Compared repaired label to expected BLUE',
                             'Read repaired label in its original path', resolves=['red-failed'])
        self.apply('accept', 'accept-a2', identity=self.store.packet('a2')['identity'], verification='BLUE matches',
                   evidence='Independently verified candidate')
        self.bind('accepted-consumer', 'work', 'consumer')
        state = self.cold('status')
        self.assertEqual(state['tasks']['accepted-consumer']['dependencies'], ['a2'])
        for child in state['children'].values():
            if child.get('task_id') in ('a', 'x', 'a2'):
                self.assertEqual(child['parent_id'], state['tasks'][child['task_id']]['parent_id'])
                self.assertNotEqual(child['parent_id'], state['chief_id'])
        self.assertEqual([state['tasks'][k]['phase'] for k in ('a', 'a2', 'b', 'x', 'y')],
                         ['returned', 'accepted', 'running', 'result', 'running'])
        order = [e['event_id'] for e in self.cold('history')]
        expected = ['started-a', 'started-x', 'result-a', 'started-b', 'result-x', 'started-y',
                    'new-step-while-running', 'red-failed', 'repair-a', 'started-a2', 'blue-verified', 'accept-a2']
        self.assertEqual([event for event in order if event in expected], expected)

    def test_replacement_chief_preserves_uncertain_operation_and_obtains_own_team(self):
        helpers = self.launch_helpers()
        self.hire('work')
        self.assign('work-in-flight', 'work', 'catalog/prices')
        self.start('work-in-flight', 'work')
        self.delegated_output('work-in-flight', b'12', 'medium')
        reviewer = helpers['acceptance']
        command = self.command('child_control', 'pending-check', {
            'child_id': reviewer['child_id'], 'owner_id': 'chief', 'action': 'followup_task',
            'instruction': 'Independently check the prior fixture result',
        })
        attempt = self.store.apply(command)
        self.reopen()
        self.assertFalse(self.store.apply(command)['external_attempt_once'])
        self.assertEqual(self.store.status()['children'][reviewer['child_id']]['operation']['id'], 'pending-check')
        self.archive_checkpoint('chief', 'before-reconciliation')
        self.apply('drain', 'drain', subject='chief', evidence='Draining original generation')
        handoff = {'subject': 'chief', 'successor_id': 'incoming', 'writers_released': True,
                   'evidence': 'Original coordinator released its ownership'}
        self.refused('handoff_offer', **handoff)
        self.child_read(attempt, 'chief-acceptance', release=True)
        for duty in ('roadmap', 'contracts'):
            self.child_read(helpers[duty], 'chief-' + duty, release=True)
        self.archive_checkpoint('chief', 'after-reconciliation')
        self.apply('handoff_offer', 'handoff', **handoff)
        offer = self.store.status()['rotation']['offer']
        receipt = {'subject': 'chief', 'evidence': 'Incoming Chief read the retained checkpoint',
                   **{key: offer[key] for key in ('offer_id', 'successor_id', 'nonce', 'checkpoint_sha256')}}
        self.refused('handoff_ack', **receipt)
        packet = self.adopt('incoming')
        self.assertEqual(packet['predecessor'], 'chief')
        self.assertEqual(packet['checkpoint_sha256'], offer['checkpoint_sha256'])
        self.apply('handoff_ack', 'accept-transfer', **receipt)
        new = self.launch_helpers('incoming', adopted=True)
        status = self.cold('status')
        self.assertEqual(status['chief_id'], 'incoming')
        self.assertEqual(status['tasks']['work-in-flight']['phase'], 'running')
        old_ids = {r['child_id'] for r in helpers.values()}
        new_ids = {r['child_id'] for r in new.values()}
        self.assertTrue(old_ids.isdisjoint(new_ids))
        self.assertEqual({status['children'][i]['status'] for i in old_ids}, {'released'})
        self.assertEqual({status['children'][i]['session_id'] for i in new_ids}, {'fixture-incoming'})
        self.assertEqual([e['event_id'] for e in self.cold('history') if e['event_id'] == 'pending-check'],
                         ['pending-check'])
