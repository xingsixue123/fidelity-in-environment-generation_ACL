import copy
import json
import unittest
from pathlib import Path

import verifier as v

PRE = json.loads(Path('<data>/state_000.json').read_text())


def clone():
    return copy.deepcopy(PRE)


class VerifierTests(unittest.TestCase):
    def test_calendar_delete_and_wrong_target(self):
        post = clone()
        post['calendar_events']['seed'].pop('00000256')
        self.assertEqual(v.verify('calendar/001', PRE, post, [], 'Cancelled.'), 'PASS')
        post['calendar_events']['seed'].pop('00000100')
        self.assertEqual(v.verify('calendar/001', PRE, post, [], 'Cancelled.'), 'FAIL')

    def test_calendar_update(self):
        post = clone()
        post['calendar_events']['seed']['00000185']['event_name'] = 'feedback discussion'
        self.assertEqual(v.verify('calendar/016', PRE, post, [], 'Done.'), 'PASS')

    def test_conditional_meeting(self):
        post = clone()
        post['calendar_events']['new'].append({'event_id':'00000300','event_name':'catch-up','participant_email':v.email_of('amir'),'event_start':'2023-12-01 13:00:00','duration':'30'})
        self.assertEqual(v.verify('calendar/064', PRE, post, [], 'Scheduled.'), 'PASS')
        post['calendar_events']['new'][0]['event_start'] = '2023-12-01 13:30:00'
        self.assertEqual(v.verify('calendar/064', PRE, post, [], 'Scheduled.'), 'FAIL')

    def test_crm_leads_only(self):
        post = clone()
        for row in post['crm_data']['seed'].values():
            if row['assigned_to_email'] == v.email_of('lena') and row['product_interest'] == 'Services' and row['status'] == 'Lead':
                row['assigned_to_email'] = v.email_of('sofia')
        self.assertEqual(v.verify('customer_relationship_manager/047', PRE, post, [], 'Done.'), 'PASS')
        self.assertEqual(v.verify('customer_relationship_manager/042', PRE, PRE, [], 'No matching Nadia training leads.'), 'PASS')

    def test_email_forward_needs_right_source(self):
        call = {'tool':'email.forward_email','args':{'email_id':'00000349','recipient':v.email_of('raj')},'ok':True,'result':'Email forwarded successfully.','error':None}
        self.assertEqual(v.verify('email/054', PRE, PRE, [call], 'Forwarded.'), 'PASS')
        call['args']['email_id'] = '00000226'
        self.assertEqual(v.verify('email/054', PRE, PRE, [call], 'Forwarded.'), 'FAIL')

    def test_analytics_branch(self):
        call = {'tool':'analytics.get_average_session_duration','args':{'time_min':'2023-10-17','time_max':'2023-11-30'},'ok':True,'result':{'2023-10-18':40.0},'error':None}
        send = {'tool':'email.send_email','args':{'recipient':v.email_of('jinsoo'),'subject':'Update on average session duration','body':'I noticed average session duration was less than 41 - can you update me?'},'ok':True,'result':'Email sent successfully.','error':None}
        self.assertEqual(v.verify('multi_domain/096', PRE, PRE, [call,send], 'Sent.'), 'PASS')
        self.assertEqual(v.verify('multi_domain/096', PRE, PRE, [call], 'Sent.'), 'FAIL')

    def test_multi_domain_joint_outcome(self):
        post = clone()
        post['project_tasks']['new'].append({'task_id':'00000300','task_name':'Improve total visits','assigned_to_email':v.email_of('kofi'),'list_name':'Backlog','due_date':'2023-12-08','board':'Front end'})
        post['calendar_events']['new'].append({'event_id':'00000300','event_name':'Discuss total visits','participant_email':v.email_of('kofi'),'event_start':'2023-12-01 13:00:00','duration':'30'})
        call = {'tool':'analytics.total_visits_count','args':{'time_min':'2023-09-18','time_max':'2023-11-30'},'ok':True,'result':{'2023-10-01':4},'error':None}
        self.assertEqual(v.verify('multi_domain/201', PRE, post, [call], 'Done.'), 'PASS')
        post['calendar_events']['new'].clear()
        self.assertEqual(v.verify('multi_domain/201', PRE, post, [call], 'Done.'), 'FAIL')

    def test_urgent_task_excludes_completed(self):
        post = clone()
        post['project_tasks']['seed']['00000162']['assigned_to_email'] = v.email_of('olga')
        self.assertEqual(v.verify('project_management/072', PRE, post, [], 'Done.'), 'PASS')
        post['project_tasks']['seed']['00000103']['assigned_to_email'] = v.email_of('olga')
        self.assertEqual(v.verify('project_management/072', PRE, post, [], 'Done.'), 'FAIL')

    def test_malformed(self):
        self.assertEqual(v.verify('calendar/001', {}, {}, None, None), 'FAIL')


if __name__ == '__main__':
    unittest.main()
