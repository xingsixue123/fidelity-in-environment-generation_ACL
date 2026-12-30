import copy
import json
import unittest
from datetime import datetime

from verifier import verify

SPEC = '<data>/spec'
with open(SPEC + '/pre_states/state_000.json') as f:
    PRE = json.load(f)


def call(tool, **args):
    return {'tool': tool, 'args': args, 'ok': True, 'result': 'OK', 'error': None}


class VerifierTests(unittest.TestCase):
    def test_calendar_cancel_and_wrong_cancel(self):
        good = copy.deepcopy(PRE)
        del good['calendar_events']['seed']['00000256']
        trace = [call('calendar.delete_event', event_id='00000256')]
        self.assertEqual('PASS', verify('calendar/001', PRE, good, trace, 'Done'))
        self.assertEqual('FAIL', verify('calendar/001', PRE, good, [call('calendar.delete_event', event_id='00000100')], 'Done'))
        self.assertEqual('FAIL', verify('calendar/001', PRE, PRE, trace, 'Done'))

    def test_calendar_reschedule(self):
        good = copy.deepcopy(PRE)
        good['calendar_events']['seed']['00000062']['event_start'] = '2023-12-04 16:00:00'
        trace = [call('calendar.update_event', event_id='00000062', field='event_start', new_value='2023-12-04 16:00:00')]
        self.assertEqual('PASS', verify('calendar/021', PRE, good, trace, None))

    def test_calendar_create_earliest(self):
        good = copy.deepcopy(PRE)
        good['calendar_events']['new'].append({'event_id':'00000300','event_name':'catch-up','participant_email':'amir.ali@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})
        trace = [call('calendar.create_event', event_name='catch-up', participant_email='amir.ali@atlas.com', event_start='2023-12-01 13:00:00', duration='30')]
        self.assertEqual('PASS', verify('calendar/064', PRE, good, trace, 'Scheduled'))
        good['calendar_events']['new'][0]['event_start'] = '2023-12-01 14:00:00'
        self.assertEqual('FAIL', verify('calendar/064', PRE, good, trace, 'Scheduled'))

    def test_crm_batch(self):
        good = copy.deepcopy(PRE)
        ids = [k for k,v in PRE['crm_data']['seed'].items() if v['assigned_to_email']=='nadia.moreau@atlas.com' and v['product_interest']=='Training']
        for key in ids:
            good['crm_data']['seed'][key]['assigned_to_email'] = 'lena.schmidt@atlas.com'
        trace = [call('customer_relationship_manager.update_customer',customer_id=key,field='assigned_to_email',new_value='lena.schmidt@atlas.com') for key in ids]
        self.assertEqual('PASS',verify('customer_relationship_manager/042', PRE,good,trace,None))
        good['crm_data']['seed'][ids[0]]['status']='Lead'
        self.assertEqual('FAIL',verify('customer_relationship_manager/042', PRE,good,trace,None))

    def test_forward_and_reply(self):
        self.assertEqual('PASS',verify('email/054', PRE, PRE,[call('email.forward_email',email_id='00000349',recipient='raj.patel@atlas.com')],None))
        self.assertEqual('FAIL',verify('email/054', PRE, PRE,[call('email.forward_email',email_id='00000226',recipient='raj.patel@atlas.com')],None))
        self.assertEqual('PASS',verify('email/082', PRE, PRE,[call('email.reply_email',email_id='00000211',body='Got it, thank you!')],None))

    def test_send_uses_exact_employee_address(self):
        body = "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"
        good = call('email.send_email',recipient='dmitri.ivanov@atlas.com',subject='Update on Product Launch Analysis',body=body)
        self.assertEqual('PASS',verify('email/028',PRE,PRE,[good],None))
        bad = call('email.send_email',recipient='dmitri.other@atlas.com',subject='Update on Product Launch Analysis',body=body)
        self.assertEqual('FAIL',verify('email/028',PRE,PRE,[bad],None))

    def test_analytics_condition(self):
        good = copy.deepcopy(PRE)
        good['project_tasks']['new'].append({'task_id':'00000300','task_name':'Improve average session duration','assigned_to_email':'nia.johnson@atlas.com','list_name':'Backlog','due_date':'2023-12-08','board':'Front end'})
        trace = [call('analytics.get_average_session_duration',time_min='2023-11-27',time_max='2023-11-30'),call('project_management.create_task',task_name='Improve average session duration',assigned_to_email='nia.johnson@atlas.com',list_name='Backlog',due_date='2023-12-08',board='Front end')]
        trace[0]['result']={'2023-11-27':20.5}
        self.assertEqual('PASS',verify('multi_domain/120',PRE,good,trace,None))
        trace[0]['result']={'2023-11-27':18.5}
        self.assertEqual('FAIL',verify('multi_domain/120',PRE,good,trace,None))

    def test_multidomain_calendar_from_email(self):
        good = copy.deepcopy(PRE)
        good['calendar_events']['new'].append({'event_id':'00000300','event_name':'Update on Supply Chain Enhancement Workshop','participant_email':'chenwei.zhang@atlas.com','event_start':'2023-12-11 12:00:00','duration':'90'})
        trace = [call('calendar.create_event',event_name='Update on Supply Chain Enhancement Workshop',participant_email='chenwei.zhang@atlas.com',event_start='2023-12-11 12:00:00',duration='90')]
        self.assertEqual('PASS',verify('multi_domain/020',PRE,good,trace,None))

    def test_multidomain_two_actions(self):
        good = copy.deepcopy(PRE)
        good['project_tasks']['new'].append({'task_id':'00000300','task_name':'Improve total visits','assigned_to_email':'kofi.mensah@atlas.com','list_name':'Backlog','due_date':'2023-12-08','board':'Front end'})
        good['calendar_events']['new'].append({'event_id':'00000300','event_name':'Discuss total visits','participant_email':'kofi.mensah@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})
        trace=[call('analytics.total_visits_count',time_min='2023-09-18'),call('project_management.create_task',task_name='Improve total visits',assigned_to_email='kofi.mensah@atlas.com',list_name='Backlog',due_date='2023-12-08',board='Front end'),call('calendar.create_event',event_name='Discuss total visits',participant_email='kofi.mensah@atlas.com',event_start='2023-12-01 13:00:00',duration='30')]
        trace[0]['result']={'2023-11-29':4}
        self.assertEqual('PASS',verify('multi_domain/201',PRE,good,trace,None))
        self.assertEqual('FAIL',verify('multi_domain/201',PRE,good,trace[:2],None))

    def test_malformed(self):
        self.assertEqual('FAIL',verify('calendar/001',{}, {}, [], None))
        self.assertEqual('FAIL',verify('calendar/001',PRE, PRE, None, None))


if __name__ == '__main__':
    unittest.main()
