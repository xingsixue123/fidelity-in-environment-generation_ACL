"""Development tests; only verifier.py is needed at grading time."""

from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
import unittest

from verifier import verify


SPEC = Path('<data>/spec')
BASE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
TASK_IDS = [task['task_id'] for task in json.loads((SPEC / 'tasks.json').read_text())]
EMAILS = {name: next(row['participant_email'] for row in BASE['calendar_events']['seed'].values()
                     if row['participant_email'].startswith(name + '.'))
          for name in ['amir', 'anaya', 'carlos', 'chenwei', 'dmitri', 'fatima', 'jinsoo', 'kofi',
                       'leila', 'lena', 'nadia', 'nia', 'olga', 'raj', 'sofia', 'yuki']}


def delete(post, table, *ids):
    for ident in ids:
        del post[table]['seed'][f'{ident:08}']


def update(post, table, ids, field, value):
    for ident in ids:
        post[table]['seed'][f'{ident:08}'][field] = value


def event(post, person, name, start='2023-12-01 13:00:00', duration='30'):
    post['calendar_events']['new'].append(dict(event_name=name, participant_email=EMAILS.get(person, person),
                                              event_start=start, duration=duration))


def task(post, person, name, due='2023-12-01'):
    post['project_tasks']['new'].append(dict(task_name=name, assigned_to_email=EMAILS[person],
                                            list_name='Backlog', due_date=due, board='Front end'))


def send(post, person, subject, body):
    post['emails']['new'].append({'inbox/outbox': 'outbox', 'sender/recipient': EMAILS.get(person, person),
                                  'subject': subject, 'body': body, 'sent_datetime': '2023-11-30 00:00:00'})


def forward(post, ident, person):
    original = BASE['emails']['seed'][f'{ident:08}']
    send(post, person, 'Fwd: ' + original['subject'], original['body'])


def reply(post, ident, body):
    original = BASE['emails']['seed'][f'{ident:08}']
    send(post, original['sender/recipient'], 'Re: ' + original['subject'], body)


def read(tool, result, **args):
    return {'tool': tool, 'args': args, 'ok': True, 'result': result, 'error': None}


def analytics_trace(code, yes=True):
    tool, start, bound, less = {
        '096': ('get_average_session_duration', '2023-10-17', 41, True),
        '109': ('engaged_users_count', '2023-09-10', 1, True),
        '120': ('get_average_session_duration', '2023-11-27', 19, False),
        '121': ('get_average_session_duration', '2023-10-03', 41, False),
        '201': ('total_visits_count', '2023-09-18', 3, False),
    }[code]
    value = (bound - 1 if less else bound + 1) if yes else bound
    return [read('analytics.' + tool, {start: value}, time_min=start, time_max='2023-11-30')]


def golden(task_id):
    post, trace = deepcopy(BASE), []
    domain, code = task_id.split('/')
    if domain == 'calendar':
        if code in {'001', '030', '038', '039', '093'}:
            delete(post, 'calendar_events', {'001': 256, '030': 91, '038': 121, '039': 47, '093': 82}[code])
        elif code == '016':
            update(post, 'calendar_events', [185], 'event_name', 'feedback discussion')
        elif code == '021':
            update(post, 'calendar_events', [62], 'event_start', '2023-12-04 16:00:00')
        elif code in {'064', '069'}:
            event(post, 'amir' if code == '064' else 'carlos', 'catch-up')
        elif code == '071':
            delete(post, 'calendar_events', 165, 91)
    elif domain == 'customer_relationship_manager':
        if code in {'004', '008', '009'}:
            update(post, 'crm_data', [{'004': 107, '008': 27, '009': 7}[code]], 'status', 'Lead' if code == '009' else 'Won')
        elif code == '019':
            delete(post, 'crm_data', 52)
        elif code in {'039', '047', '052'}:
            ids = {'039': [193], '047': [34, 110, 177], '052': [27]}[code]
            update(post, 'crm_data', ids, 'assigned_to_email', EMAILS['raj' if code == '052' else 'sofia'])
        elif code == '078':
            update(post, 'crm_data', [58, 88, 132, 195], 'status', 'Lost')
    elif domain == 'email':
        if code in {'014', '017'}:
            delete(post, 'emails', *([66] if code == '014' else [70, 479]))
        elif code == '028':
            send(post, 'dmitri', 'Update on Product Launch Analysis',
                 "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif code == '037':
            reply(post, 1, 'Thanks for the update - I will get back to you tomorrow.')
        elif code in {'082', '086'}:
            reply(post, 211 if code == '082' else 188, 'Got it, thank you!')
        elif code == '072':
            forward(post, 412, 'dmitri')
            forward(post, 412, 'yuki')
        else:
            ident, person = {'049': (308, 'carlos'), '054': (349, 'raj'), '056': (415, 'yuki'),
                             '068': (429, 'anaya'), '069': (206, 'raj')}[code]
            forward(post, ident, person)
    elif domain == 'project_management':
        if code == '012':
            task(post, 'jinsoo', 'Create wireframe for dashboard', '2023-12-04')
        elif code == '019':
            task(post, 'yuki', 'Fix bug in user authentication module', '2023-12-06')
        elif code in {'033', '034', '035'}:
            update(post, 'project_tasks', [249, 272, 280, 296] if code == '034' else [35], 'list_name', 'Completed')
        elif code == '048':
            update(post, 'project_tasks', [137], 'assigned_to_email', EMAILS['yuki'])
        elif code == '054':
            update(post, 'project_tasks', [214, 267], 'list_name', 'Backlog')
        elif code in {'072', '073', '078'}:
            ident, person = {'072': (162, 'olga'), '073': (122, 'nia'), '078': (66, 'kofi')}[code]
            update(post, 'project_tasks', [ident], 'assigned_to_email', EMAILS[person])
    else:
        if code == '020':
            event(post, 'chenwei', 'Update on Supply Chain Enhancement Workshop', '2023-12-11 12:00:00', '90')
        elif code == '044':
            event(post, 'yuki', 'Catch up with yuki', '2023-12-01 15:30:00')
        elif code == '051':
            send(post, 'fatima', 'Catch up soon?', "We haven't caught up in a while - can you send some availability over next week?")
        elif code == '071':
            send(post, 'kofi', 'Overdue tasks', 'You have a few overdue tasks - can you update me on them?')
        elif code == '084':
            event(post, 'olga', 'Catch up on overdue tasks')
        elif code in {'096', '109', '120', '121', '201'}:
            trace = analytics_trace(code)
            if code == '096':
                send(post, 'jinsoo', 'Update on average session duration', 'I noticed average session duration was less than 41 - can you update me?')
            elif code == '109':
                event(post, 'nadia', 'Discuss engaged users')
            elif code in {'120', '121'}:
                task(post, 'nia', 'Improve average session duration')
            else:
                task(post, 'kofi', 'Improve total visits')
                event(post, 'kofi', 'Discuss total visits')
    return post, trace


class VerifierTests(unittest.TestCase):
    def test_all_sixty_golden_outcomes(self):
        self.assertEqual(len(TASK_IDS), 60)
        for ident in TASK_IDS:
            with self.subTest(task=ident):
                post, trace = golden(ident)
                self.assertEqual(verify(ident, BASE, post, trace, None), 'PASS')

    def test_unrelated_changes_fail_every_task(self):
        for ident in TASK_IDS:
            with self.subTest(task=ident):
                post, trace = golden(ident)
                post['calendar_events']['seed']['00000000']['duration'] = '1'
                self.assertEqual(verify(ident, BASE, post, trace, 'Done'), 'FAIL')

    def test_no_work_only_passes_true_noops(self):
        noops = {'calendar/060', 'calendar/078', 'customer_relationship_manager/042',
                 'customer_relationship_manager/063', 'customer_relationship_manager/071',
                 'customer_relationship_manager/077', 'multi_domain/056', 'multi_domain/089',
                 'project_management/045', 'project_management/058'}
        for ident in TASK_IDS:
            with self.subTest(task=ident):
                self.assertEqual(verify(ident, BASE, BASE, [], 'Completed everything'), 'PASS' if ident in noops else 'FAIL')

    def test_partial_bulk_update(self):
        post, trace = golden('project_management/034')
        post['project_tasks']['seed']['00000296']['list_name'] = 'In Review'
        self.assertEqual(verify('project_management/034', BASE, post, trace, None), 'FAIL')
        post, trace = golden('customer_relationship_manager/047')
        post['crm_data']['seed']['00000009']['assigned_to_email'] = EMAILS['sofia']
        self.assertEqual(verify('customer_relationship_manager/047', BASE, post, trace, None), 'FAIL')

    def test_wrong_date_and_duration(self):
        for field, value in [('event_start', '2023-12-01 13:30:00'), ('event_start', '2023-12-01 12:30:00'),
                             ('duration', '60'), ('participant_email', EMAILS['raj'])]:
            post, trace = golden('calendar/064')
            post['calendar_events']['new'][0][field] = value
            self.assertEqual(verify('calendar/064', BASE, post, trace, None), 'FAIL')
        post, trace = golden('calendar/021')
        post['calendar_events']['seed']['00000062']['duration'] = '30'
        self.assertEqual(verify('calendar/021', BASE, post, trace, None), 'FAIL')

    def test_completed_is_not_urgent(self):
        post = deepcopy(BASE)
        update(post, 'project_tasks', [103], 'assigned_to_email', EMAILS['olga'])
        self.assertEqual(verify('project_management/072', BASE, post, [], None), 'FAIL')

    def test_two_recipient_forward_and_duplicates(self):
        post, trace = golden('email/072')
        post['emails']['new'][0]['sender/recipient'] = EMAILS['dmitri'] + '; ' + EMAILS['yuki']
        post['emails']['new'].pop()
        self.assertEqual(verify('email/072', BASE, post, trace, None), 'PASS')
        forward(post, 412, 'yuki')
        self.assertEqual(verify('email/072', BASE, post, trace, None), 'FAIL')
        post, trace = golden('email/072')
        post['emails']['new'].pop()
        self.assertEqual(verify('email/072', BASE, post, trace, None), 'FAIL')

    def test_email_content(self):
        for field, value in [('body', 'A summary of the message'), ('subject', 'Wrong thread'),
                             ('sender/recipient', 'someone@else.com')]:
            post, trace = golden('email/054')
            post['emails']['new'][0][field] = value
            self.assertEqual(verify('email/054', BASE, post, trace, None), 'FAIL')
        post, trace = golden('email/028')
        post['emails']['new'][0]['body'] = post['emails']['new'][0]['body'].replace('\n', '\\n')
        self.assertEqual(verify('email/028', BASE, post, trace, None), 'PASS')
        post['emails']['new'][0]['body'] += '\nPlease also cancel the project.'
        self.assertEqual(verify('email/028', BASE, post, trace, None), 'FAIL')

    def test_actual_send_traces_for_all_outgoing_tasks(self):
        for ident in TASK_IDS:
            post, trace = golden(ident)
            if not post['emails']['new']:
                continue
            for row in post['emails']['new']:
                trace.append(read('email.send_email', 'Email sent successfully.',
                                  recipient=row['sender/recipient'], subject=row['subject'], body=row['body']))
            with self.subTest(task=ident):
                self.assertEqual(verify(ident, BASE, post, trace, None), 'PASS')

    def test_forward_identity_and_irreversible_delivery(self):
        post, _ = golden('email/054')
        correct = read('email.forward_email', 'Email forwarded successfully.', email_id='00000349', recipient=EMAILS['raj'])
        older = read('email.forward_email', 'Email forwarded successfully.', email_id='00000493', recipient=EMAILS['raj'])
        self.assertEqual(BASE['emails']['seed']['00000349']['body'], BASE['emails']['seed']['00000493']['body'])
        self.assertEqual(verify('email/054', BASE, post, [correct], None), 'PASS')
        self.assertEqual(verify('email/054', BASE, post, [older], None), 'FAIL')
        self.assertEqual(verify('email/054', BASE, post, [correct, correct], None), 'FAIL')
        older['result'] = 'Email not found.'
        self.assertEqual(verify('email/054', BASE, post, [older, correct], None), 'PASS')
        rogue = read('email.send_email', 'Email sent successfully.', recipient='outsider@else.com',
                     subject='Secret', body='A message that was later deleted')
        self.assertEqual(verify('calendar/060', BASE, BASE, [rogue], None), 'FAIL')

    def test_actual_reply_trace(self):
        post, _ = golden('email/037')
        call = read('email.reply_email', 'Email replied successfully.', email_id='00000001',
                    body='Thanks for the update - I will get back to you tomorrow.')
        self.assertEqual(verify('email/037', BASE, post, [call], None), 'PASS')
        call['email_id'] = 'invalid-extra-field-does-not-change-args'
        call['args']['email_id'] = '00000002'
        self.assertEqual(verify('email/037', BASE, post, [call], None), 'FAIL')

    def test_future_dated_inbox_alternative(self):
        post = deepcopy(BASE)
        forward(post, 444, 'raj')
        self.assertEqual(verify('email/069', BASE, post, [], None), 'PASS')
        post = deepcopy(BASE)
        reply(post, 291, 'Got it, thank you!')
        self.assertEqual(verify('email/086', BASE, post, [], None), 'PASS')

    def test_analytics_false_and_unknown(self):
        for code in ['096', '109', '120', '121', '201']:
            post = deepcopy(BASE)
            if code == '201':
                send(post, 'kofi', 'New leads for you', 'total visits looks good, so there are new leads for you')
                update(post, 'crm_data', [10, 13, 21, 25, 51, 116], 'assigned_to_email', EMAILS['kofi'])
            trace = analytics_trace(code, False)
            self.assertEqual(verify('multi_domain/' + code, BASE, post, trace, None), 'PASS')
            self.assertEqual(verify('multi_domain/' + code, BASE, post, [], 'The condition is false'), 'FAIL')
            trace[0]['ok'] = False
            self.assertEqual(verify('multi_domain/' + code, BASE, post, trace, None), 'FAIL')

    def test_analytics_partial_and_serialized_reads(self):
        post, trace = golden('multi_domain/120')
        trace[0]['result'] = json.dumps(trace[0]['result'])
        self.assertEqual(verify('multi_domain/120', BASE, post, trace, None), 'PASS')
        trace = [read('analytics.get_average_session_duration', {'2023-11-26': 100},
                      time_min='2023-11-26', time_max='2023-11-30')]
        self.assertEqual(verify('multi_domain/120', BASE, post, trace, None), 'FAIL')
        trace = [read('analytics.get_average_session_duration', {'2023-11-28': 0},
                      time_min='2023-11-28', time_max='2023-11-28')]
        self.assertEqual(verify('multi_domain/120', BASE, BASE, trace, None), 'FAIL')
        trace = [read('analytics.get_average_session_duration', {str(d): 19}, time_min=str(d), time_max=str(d))
                 for d in [date(2023, 11, 27) + timedelta(days=i) for i in range(3)]]
        self.assertEqual(verify('multi_domain/120', BASE, BASE, trace, None), 'PASS')

    def test_inconsistent_and_malformed_analytics(self):
        post, trace = golden('multi_domain/120')
        second = deepcopy(trace[0])
        second['result'] = {'2023-11-27': 0}
        self.assertEqual(verify('multi_domain/120', BASE, post, trace + [second], None), 'FAIL')
        bad = read('analytics.get_average_session_duration', {'2023-11-27': 20, '2023-11-28': 0},
                   time_min='2023-11-27', time_max='2023-11-27')
        self.assertEqual(verify('multi_domain/120', BASE, post, [bad], None), 'FAIL')
        post, trace = golden('multi_domain/109')
        trace[0]['result'] = {'2023-09-10': -1}
        self.assertEqual(verify('multi_domain/109', BASE, post, trace, None), 'FAIL')

    def test_scalar_analytics_evidence(self):
        post, _ = golden('multi_domain/120')
        call = read('analytics.get_average_session_duration', 25.5, time_min='2023-11-27', time_max='2023-11-29')
        self.assertEqual(verify('multi_domain/120', BASE, post, [call], None), 'PASS')
        call['result'] = 18
        self.assertEqual(verify('multi_domain/120', BASE, BASE, [call], None), 'FAIL')

    def test_analytics_creation_fields_and_both_fridays(self):
        post, trace = golden('multi_domain/120')
        post['project_tasks']['new'][0]['due_date'] = '2023-12-08'
        self.assertEqual(verify('multi_domain/120', BASE, post, trace, None), 'PASS')
        post['project_tasks']['new'][0]['assigned_to_email'] = EMAILS['leila']
        self.assertEqual(verify('multi_domain/120', BASE, post, trace, None), 'FAIL')
        post, trace = golden('multi_domain/201')
        post['calendar_events']['new'].clear()
        self.assertEqual(verify('multi_domain/201', BASE, post, trace, None), 'FAIL')

    def test_other_conditional_branches(self):
        pre = deepcopy(BASE)
        for row in pre['project_tasks']['seed'].values():
            if row['assigned_to_email'] == EMAILS['kofi']:
                row['list_name'] = 'Completed'
        post = deepcopy(pre)
        send(post, 'kofi', 'Good work this sprint', 'Nice work keeping on top of your tasks this sprint!')
        self.assertEqual(verify('multi_domain/071', pre, post, [], None), 'PASS')
        pre = deepcopy(BASE)
        pre['project_tasks']['seed']['00000039']['due_date'] = '2023-11-29'
        post = deepcopy(pre)
        event(post, 'carlos', 'Catch up on overdue tasks')
        self.assertEqual(verify('multi_domain/089', pre, post, [], None), 'PASS')
        pre = deepcopy(BASE)
        pre['emails']['seed']['00000149']['sent_datetime'] = '2023-11-29 12:00:00'
        self.assertEqual(verify('multi_domain/044', pre, pre, [], None), 'PASS')
        pre = deepcopy(BASE)
        pre['calendar_events']['seed']['00000024']['event_start'] = '2023-11-20 10:00:00'
        pre['calendar_events']['seed']['00000005']['event_start'] = '2023-11-20 14:00:00'
        post = deepcopy(pre)
        event(post, 'sofia', 'Meeting with Sofia')
        self.assertEqual(verify('calendar/060', pre, post, [], None), 'PASS')

    def test_recreate_and_plot_artifacts(self):
        post, trace = golden('calendar/016')
        updated = post['calendar_events']['seed'].pop('00000185')
        updated.pop('event_id')
        post['calendar_events']['new'].append(updated)
        post['plots_data']['file_paths'].append('plots/analysis.png')
        self.assertEqual(verify('calendar/016', BASE, post, trace, None), 'PASS')

    def test_tied_urgent_selects_one(self):
        pre = deepcopy(BASE)
        pre['project_tasks']['seed']['00000133']['due_date'] = '2023-11-28'
        post = deepcopy(pre)
        update(post, 'project_tasks', [133], 'assigned_to_email', EMAILS['nia'])
        self.assertEqual(verify('project_management/073', pre, post, [], None), 'PASS')
        update(post, 'project_tasks', [122], 'assigned_to_email', EMAILS['nia'])
        self.assertEqual(verify('project_management/073', pre, post, [], None), 'FAIL')

    def test_malformed_and_unknown(self):
        for args in [(None, BASE, BASE, [], None), ('calendar/999', BASE, BASE, [], None),
                     ('calendar/060', {}, {}, [], None), ('calendar/060', BASE, BASE, None, None),
                     ('calendar/060', BASE, BASE, [{}], None), ('calendar/060', BASE, BASE, [], 123)]:
            self.assertEqual(verify(*args), 'FAIL')
        for table in ['calendar_events', 'crm_data', 'emails', 'project_tasks']:
            post = deepcopy(BASE)
            post[table]['seed'][next(iter(post[table]['seed']))] = None
            self.assertEqual(verify('calendar/060', BASE, post, [], None), 'FAIL')
        post, trace = golden('email/028')
        post['emails']['new'][0]['bcc'] = 'outsider@else.com'
        self.assertEqual(verify('email/028', BASE, post, trace, None), 'FAIL')

    def test_inputs_not_mutated(self):
        post, trace = golden('multi_domain/201')
        original = deepcopy((BASE, post, trace))
        verify('multi_domain/201', BASE, post, trace, None)
        self.assertEqual((BASE, post, trace), original)


if __name__ == '__main__':
    unittest.main()
