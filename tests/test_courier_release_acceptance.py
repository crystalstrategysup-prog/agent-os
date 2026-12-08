"""Addressing and recovery at the courier CLI. The browser turns here are controlled observations."""

import tempfile
import unittest
from datetime import UTC, datetime

from test_ctq_release_acceptance import SessionCLI


class CourierAcceptance(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.cli = SessionCLI(area.name)
        cli = self.cli
        cli.call('init', payload={'event_id': 'init', 'chief_id': 'chief', 'protocol_version': 2,
                 'project_id': 'catalog', 'objective': 'Verify catalogue release evidence',
                 'execution_target': {'host_id': 'fixture', 'workspace': '/fixture/catalog',
                                      'transport': 'local', 'launcher': 'agentos'}})
        self.project = 'https://chatgpt.com/g/g-fixture/project'
        self.base = 'https://chatgpt.com/g/g-fixture/c/'
        cli.event('courier_bind', 'bind-courier', project_id='catalog', profile='fixture', group='catalog',
                  project_url=self.project, source_revision='b5' * 20, repository='catalog-fixture',
                  inputs=['Comparison data'], authority=['Isolated journal only'], acceptance=['Data confirmed'])
        for number, role in enumerate(('chief', 'worker', 'reviewer')):
            self.tab(role, number, role)
        cli.event('parent', 'worker-lane', parent_id='worker', mode='work', role='worker',
                  owner_instruction={'work': True})
        cli.event('assign', 'assignment', task_id='sample', parent_id='worker', objective='Check sample prices',
                  write_scope=['work/sample'], dependencies=[], criteria=['Prices match'])
        self.packet = {'operation_id': 'op-one', 'role': 'worker', 'task_id': 'sample',
                       'source_event_id': 'assignment', 'text': 'Check sample prices.\nCompare every row.'}

    def tab(self, role, number, chat, **extra):
        self.cli.event('courier_tab', 'tab-' + chat, role=role, number=number, url=self.base + chat,
                       mode='chat_pro', model='6 Pro', effort='Medium', project_url=self.project,
                       observed_at=datetime.now(UTC).isoformat(), evidence='Read project tab settings', **extra)

    def test_undelivered_cursor_and_unknown_attempt_survive_reopen(self):
        cli = self.cli
        view = cli.call('project-packet', '--project', 'catalog')
        self.assertEqual((view['status'], view['objective']), ('UNCONFIRMED', 'Verify catalogue release evidence'))
        cli.event('courier_queue', 'queued', **self.packet)
        cli.event('courier_observe', 'busy', operation_id='op-one', outcome='busy', evidence='Target is generating')
        cli.event('ctq_configure', 'queue', queue_id='catalog', parent_id='worker')
        newest = cli.call('history')[-1]
        cli.event('ctq_cursor', 'advance', event_id=newest['event_id'], revision=newest['revision'])
        cli.event('courier_pause', 'courier-stop', reason='Pause only the courier')
        self.assertEqual([x['operation_id'] for x in cli.call('courier', cold=True)['pending']], ['op-one'])
        cli.event('courier_send', 'too-early', operation_id='op-one', method='enter', text=self.packet['text'], reject=True)
        cli.event('courier_resume', 'courier-continue', reason='Original addresses confirmed')
        cli.event('courier_send', 'send-one', operation_id='op-one', method='enter', text=self.packet['text'])
        cli.event('courier_observe', 'timed-out', operation_id='op-one', attempt_id='send-one',
                  outcome='timeout', evidence='Timed out waiting for the original receipt')
        self.assertEqual(cli.call('courier', cold=True)['reconcile'], ['op-one'])
        cli.event('courier_send', 'no-blind-retry', operation_id='op-one', method='button', text=self.packet['text'], reject=True)
        data = {'operation_id': 'op-one', 'outcome': 'message_observed', 'url': self.base + 'worker',
                'text': self.packet['text'], 'message_ref': 'observed-turn', 'evidence': 'Read the entire user turn'}
        cli.event('courier_observe', 'wrong-id', attempt_id='different-attempt', **data, reject=True)
        cli.event('courier_observe', 'wrong-text', attempt_id='send-one', **{**data, 'text': 'Only one line.'}, reject=True)
        cli.event('courier_observe', 'read-original', attempt_id='send-one', **data)
        final = cli.call('courier', cold=True)
        self.assertEqual((final['pending'], final['reconcile']), ([], []))
        self.assertFalse(final['journal_confirmed'])
        self.assertEqual(cli.call('status')['tasks']['sample']['phase'], 'planned')
        self.assertEqual([e['event_id'] for e in cli.call('history') if e['kind'] == 'courier_send'], ['send-one'])

    def test_assignment_cannot_be_delivered_to_another_role(self):
        cli = self.cli
        cli.event('courier_queue', 'wrong-address', **{**self.packet, 'role': 'reviewer'}, reject=True)
        cli.event('courier_queue', 'right-address', **self.packet)
        self.assertEqual([x['role'] for x in cli.call('courier')['pending']], ['worker'])

    def test_probe_cursor_must_have_actually_read_the_assignment(self):
        cli = self.cli
        cli.event('ctq_configure', 'queue', queue_id='catalog', parent_id='worker')
        originals = {e['event_id']: e for e in cli.call('history')}
        def step(name, source, event):
            return {'step': name, 'task_id': 'sample', 'source_event_id': source,
                    'source_revision': event['revision'], 'evidence': 'Independent observation from original journal'}
        cli.event('courier_probe', 'assigned', **step('assignment', 'assignment', originals['assignment']))
        cli.event('ctq_cursor', 'read-old-prefix', revision=originals['init']['revision'], event_id='init')
        old_read = cli.call('history')[-1]
        cli.event('courier_probe', 'false-read', **step('courier_read', 'read-old-prefix', old_read), reject=True)
        cli.event('ctq_cursor', 'read-assignment', revision=originals['assignment']['revision'], event_id='assignment')
        read = cli.call('history')[-1]
        cli.event('courier_probe', 'true-read', **step('courier_read', 'read-assignment', read))

    def test_releasing_and_transferring_requires_matching_binding_readback(self):
        cli = self.cli
        command = {'operation_id': 'handoff', 'role': 'worker', 'url': self.base + 'worker', 'profile': 'fixture',
                   'group': 'catalog', 'action': 'transfer', 'owner_evidence': 'Original writer released its controls',
                   'successor': 'courier-two'}
        cli.event('courier_tab_intent', 'handoff', **command)
        self.assertEqual(cli.call('courier')['tabs']['worker']['status'], 'pending')
        observed = {'operation_id': 'handoff', 'outcome': 'confirmed', 'url': self.base + 'worker',
                    'evidence': 'Read the original tab and its current owner', 'binding_readback': 'courier-two'}
        cli.event('courier_tab_readback', 'closed-tab', **observed, same_url_open=False, reject=True)
        cli.event('courier_tab_readback', 'wrong-owner', **{**observed, 'binding_readback': 'courier-three'},
                  same_url_open=True, reject=True)
        cli.event('courier_tab_readback', 'same-tab', **observed, same_url_open=True)
        tab = cli.call('courier', cold=True)['tabs']['worker']
        self.assertEqual((tab['url'], tab['status'], tab['owner']), (self.base + 'worker', 'bound', 'courier-two'))

    def test_new_generation_keeps_original_url_and_does_not_repeat_its_pending_send(self):
        cli = self.cli
        cli.event('courier_queue', 'queued', **self.packet)
        cli.event('courier_send', 'first-attempt', operation_id='op-one', method='button', text=self.packet['text'])
        self.tab('worker', 1, 'next-worker', generation=2, reject=True)
        cli.event('courier_tab_intent', 'release-original', operation_id='release-one', role='worker',
                  url=self.base + 'worker', profile='fixture', group='catalog', action='release',
                  owner_evidence='Checked the former courier is no longer controlling the tab')
        cli.event('courier_tab_readback', 'released', operation_id='release-one', url=self.base + 'worker',
                  outcome='confirmed', same_url_open=True, binding_readback='released', evidence='Read current binding and URL')
        self.tab('worker', 1, 'next-worker', generation=2)
        state = cli.call('courier', cold=True)
        self.assertEqual(state['tabs']['worker']['url'], self.base + 'next-worker')
        self.assertEqual(state['reconcile'], ['op-one'])
        self.assertEqual(state['pending'][0]['url'], self.base + 'worker')
        cli.event('courier_send', 'no-repeat', operation_id='op-one', method='button', text=self.packet['text'], reject=True)

    def controlled_start(self, task, role, *, mode='work', observed=None):
        cli = self.cli
        selection = observed or {'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Standard'}
        base = {'mode': mode, 'surface_ref': 'tab-' + role, 'url': self.base + role,
                'observed': selection, 'capabilities': {}, 'evidence': 'Read controlled destination settings'}
        cli.event('configure', 'configured-' + role, parent_id=role, **base)
        packet = cli.call('packet', '--task', task)
        def send(kind):
            return cli.event(kind, kind + '-' + task, task_id=task,
                             observation={**base, 'checked_at': datetime.now(UTC).isoformat()})
        first = send('dispatch')
        readback = {'task_id': task, 'outcome': 'delivered', 'url': base['url'], 'surface_ref': base['surface_ref'],
                    'evidence': 'Observed distinct controlled user and assistant turns'}
        cli.event('readback', 'seen-' + task, **readback, attempt_id=first['event_id'],
                  packet_sha256=packet['packet_sha256'], user_ref='assign-' + task, assistant_ref='reply-' + task)
        cli.event('ack', 'ack-' + task, identity=packet['identity'], evidence='Worker acknowledged controlled input')
        go = send('go')
        cli.event('go_readback', 'seen-go-' + task, **readback, attempt_id=go['event_id'],
                  go_sha256=go['packet']['go_sha256'], user_ref='go-user-' + task, assistant_ref='go-reply-' + task)
        cli.event('started', 'started-' + task, identity=packet['identity'], attempt_id=go['event_id'],
                  assistant_ref='go-reply-' + task, activity_ref='fixture-read-' + task, activity_kind='tool_call',
                  evidence='Controlled worker actually read the input row')
        return packet

    def deliver(self, key, role, event_id):
        cli = self.cli
        address = {'operation_id': key, 'role': role, 'task_id': 'sample', 'source_event_id': event_id,
                   'text': 'Read the evidence.\nKeep the task identity.'}
        cli.event('courier_queue', 'queued-' + key, **address)
        cli.event('courier_send', 'send-' + key, operation_id=key, method='button', text=address['text'])
        return cli.event('courier_observe', 'seen-' + key, operation_id=key, attempt_id='send-' + key,
                         outcome='message_observed', url=self.base + role, message_ref='turn-' + key,
                         text=address['text'], evidence='Read distinct turn at the bound address')

    def test_same_task_other_message_cannot_satisfy_probe_and_reviewer_returns_verdict(self):
        cli = self.cli
        cli.event('ctq_configure', 'catalog-queue', queue_id='catalog', parent_id='worker')
        def probe(name, source, *, reject=False):
            event = next(e for e in cli.call('history') if e['event_id'] == source)
            cli.event('courier_probe', 'probe-' + name + '-' + source, step=name, task_id='sample',
                      source_event_id=source, source_revision=event['revision'], evidence='Read the original journal event', reject=reject)
        def mark(source):
            event = next(e for e in cli.call('history') if e['event_id'] == source)
            cli.event('ctq_cursor', 'reader-' + source, revision=event['revision'], event_id=source)
        probe('assignment', 'assignment')
        mark('assignment')
        probe('courier_read', 'reader-assignment')
        packet = self.controlled_start('sample', 'worker')
        self.deliver('go-relay', 'worker', 'go-sample')
        probe('delivery', 'seen-go-relay', reject=True)
        self.deliver('assign-relay', 'worker', 'assignment')
        probe('delivery', 'seen-assign-relay')
        cli.event('result', 'source-result', identity=packet['identity'], writers_released=True,
                  summary='Observed correct fixture output', evidence='Result and original source are linked')
        cli.event('parent', 'reviewer-lane', parent_id='reviewer', mode='work', role='supervisor', owner_instruction={'work': True})
        cli.event('assign', 'verify-task', task_id='independent-review', parent_id='reviewer',
                  objective='Independently read the published evidence', write_scope=[], dependencies=[], criteria=['Fixture checked'])
        self.controlled_start('independent-review', 'reviewer')
        entry = cli.call('inbox')['unread'][0]
        cli.event('result_handled', 'request-review', task_id='sample', result_sha256=entry['result_sha256'],
                  reviewer='reviewer', next_owner='reviewer', next_action='Compare the original fixture to the result',
                  checks=['Bound task was released with its result'], blocked_items=[])
        self.deliver('to-reviewer', 'reviewer', 'source-result')
        cli.event('review', 'reviewer-verdict', task_id='sample', reviewer_task='independent-review', verdict='pass',
                  verification='The returned data matches the independent reference', evidence='Compared both fixture files')
        self.deliver('return-verdict', 'worker', 'reviewer-verdict')
        self.assertEqual(cli.call('status')['tasks']['sample']['phase'], 'result')
        self.assertFalse(cli.call('courier')['pending'])
        package = cli.call('project-packet', '--project', 'catalog')
        self.assertEqual(package['result_cursor'], {'revision': entry['result_revision'], 'event_id': 'source-result'})
        fresh = cli.call('project-packet', '--project', 'catalog', '--generation', 'new')
        self.assertFalse(fresh['courier']['journal_confirmed'])
        self.assertEqual(fresh['next_action']['reason'], 'new_generation_readback_required')

    def test_ordinary_origin_remains_private_when_replacement_uses_pro(self):
        cli = self.cli
        role = 'solo'
        catalog = ['First', 'Second', 'Third']
        tab = {'role': role, 'number': 3, 'url': self.base + role, 'mode': 'chat', 'model': 'Second',
               'effort': 'medium', 'assigned_effort': 'medium', 'catalog': catalog,
               'observed_at': datetime.now(UTC).isoformat(), 'project_url': self.project,
               'evidence': 'Read composer and the model list in displayed order'}
        cli.event('courier_tab', 'wrong-observed-selection', **{**tab, 'model': 'Third'}, reject=True)
        cli.event('courier_tab', 'ordinary-tab', **tab)
        cli.event('parent', 'ordinary-lane', parent_id=role, role='worker', mode='chat',
                  requested={'model': 'Second', 'effort': 'medium'})
        cli.event('assign', 'ordinary-assignment', task_id='direct', parent_id=role,
                  objective='Return the checked row', write_scope=['ordinary'], dependencies=[], criteria=['Row returned'])
        packet = self.controlled_start('direct', role, mode='chat', observed={'model': 'Second', 'effort': 'medium'})
        blocked = cli.event('child_plan', 'no-subagents', identity=packet['identity'], path='/root/forbidden',
                            objective='Check row', write_scope=['ordinary'], settings={'model': 'gpt-6.2-astra'}, reject=True)
        self.assertIn('ordinary_chat_delegation_forbidden', blocked)
        result_text = 'The row matched. Original conversation ' + tab['url']
        cli.event('result', 'ordinary-result', identity=packet['identity'], writers_released=True,
                  summary=result_text, evidence='Checked source and output')
        release = {'operation_id': 'release-solo', 'url': tab['url']}
        cli.event('courier_tab_intent', 'release-solo', **release, role=role, group='catalog', profile='fixture',
                  action='release', owner_evidence='Read old owner and absence of controlling writer')
        cli.event('courier_tab_readback', 'solo-released', **release, outcome='confirmed', same_url_open=True,
                  binding_readback='released', evidence='Read retained window and released binding')
        self.tab(role, 3, 'replacement-pro', generation=2)
        relayed = cli.call('relay-result', '--task', 'direct')
        self.assertNotIn('worker_url', relayed)
        self.assertNotIn(tab['url'], str(relayed))
        self.assertIn('The row matched.', relayed['result']['summary'])
        self.assertEqual(relayed['task_id'], 'direct')
        cli.event('courier_queue', 'cannot-deliver-old-event-to-new-pro', operation_id='fresh-op', task_id='direct',
                  source_event_id='ordinary-assignment', role=role, text='Old assignment', reject=True)

    def test_confirmed_journal_requires_the_worker_write_and_a_new_generation_repeats_its_probe(self):
        cli = self.cli
        cli.event('ctq_configure', 'assignments', parent_id='worker', queue_id='queue')
        def revision(source):
            return next(e['revision'] for e in cli.call('history') if e['event_id'] == source)
        def stamp(name, source):
            cli.event('courier_probe', 'probe-' + name, task_id='sample', step=name, source_event_id=source,
                      source_revision=revision(source), evidence='Observed event and matching original address')
        def read(source):
            cli.event('ctq_cursor', 'cursor-' + source, revision=revision(source), event_id=source)
            return 'cursor-' + source
        stamp('assignment', 'assignment')
        stamp('courier_read', read('assignment'))
        shipment = self.deliver('send-assignment', 'worker', 'assignment')
        stamp('delivery', shipment['event_id'])
        packet = self.controlled_start('sample', 'worker')
        stamp('ack', 'ack-sample')
        cli.event('result', 'worker-publication', identity=packet['identity'], writers_released=True,
                  summary='Compared published prices to the fixture', evidence='Independent reader checked the prices')
        stamp('worker_publication', 'worker-publication')
        self.assertFalse(cli.call('courier')['journal_confirmed'])
        stamp('courier_reread', read('worker-publication'))
        self.assertTrue(cli.call('courier', cold=True)['journal_confirmed'])
        self.assertEqual(cli.call('project-packet', '--project', 'catalog')['status'], 'CONFIRMED')
        fresh = cli.call('project-packet', '--project', 'catalog', '--generation', 'new')
        self.assertEqual(fresh['status'], 'UNCONFIRMED')
        self.assertEqual(fresh['next_action']['reason'], 'new_generation_readback_required')
        release = {'operation_id': 'binding-release', 'url': self.base + 'worker'}
        cli.event('courier_tab_intent', 'stop-binding', **release, action='release', role='worker',
                  profile='fixture', group='catalog', owner_evidence='Read former courier ownership')
        cli.event('courier_tab_readback', 'released-binding', **release, outcome='confirmed', same_url_open=True,
                  binding_readback='released', evidence='Read release from the original profile')
        self.tab('worker', 1, 'worker-gen-two', generation=2)
        self.assertFalse(cli.call('courier', cold=True)['journal_confirmed'])

    def test_whole_project_pause_holds_new_sends_but_reconciles_an_existing_attempt(self):
        cli = self.cli
        cli.event('ctq_configure', 'catalog-queue', parent_id='worker', queue_id='catalog')
        cli.event('courier_queue', 'pending', **self.packet)
        cli.event('ctq_pause', 'project-stop', reason='Retain all original effects during this controlled pause')
        self.assertNotIn('op-one', cli.call('courier')['ready'])
        cli.event('courier_send', 'during-project-stop', method='enter', operation_id='op-one',
                  text=self.packet['text'], reject=True)
        cli.event('ctq_resume', 'project-resume', reason='Project scope reopened with verified owner')
        cli.event('courier_send', 'allowed-send', method='enter', operation_id='op-one', text=self.packet['text'])
        cli.event('ctq_pause', 'another-stop', reason='Reconcile outstanding effects before proceeding')
        cli.event('courier_observe', 'safe-readback', operation_id='op-one', attempt_id='allowed-send',
                  outcome='message_observed', url=self.base + 'worker', text=self.packet['text'],
                  message_ref='original-turn', evidence='Read originally delivered message while project paused')
        self.assertFalse(cli.call('courier')['pending'])

    def test_owner_views_preserve_a_genuinely_ready_item_and_its_reason(self):
        cli = self.cli
        cli.event('configure', 'worker-configured', parent_id='worker', mode='work', surface_ref='tab-worker',
                  url=self.base + 'worker', observed={'model': 'GPT-6.2 Sol', 'effort': 'Medium', 'speed': 'Standard'},
                  capabilities={}, evidence='Read the configured independent worker')
        cli.event('roadmap', 'ready-plan', items=[{'item_id': 'fresh', 'objective': 'Compare the independent price',
                  'criteria': ['Price matches'], 'dependencies': [], 'requirements': {}, 'write_scope': ['independent']}])
        cli.event('ctq_configure', 'queue', queue_id='catalog', parent_id='worker')
        cli.event('ctq_enqueue', 'ready', queue_id='catalog', items=['fresh'])
        observed = cli.call('ctq')['queues']['catalog']['items'][0]
        self.assertEqual((observed['status'], observed['reason']), ('READY', None))
        self.assertEqual(cli.call('project-packet', '--project', 'catalog')['ctq']['queues']['catalog']['items'][0], observed)
        summary = next(row for row in cli.call('summary')['rows'] if row['item_id'] == 'fresh')
        self.assertEqual((summary['status'], summary['blocker']), ('ready', None))
        self.assertIn('<td>ready</td>', cli.call('summary', '--format', 'html', raw=True))
