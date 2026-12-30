"""Hand-built episodes using only the supplied specification fixture."""
import copy
import json
from pathlib import Path
import unittest

import verifier as v

SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
NOW = 1778862600.0
CLOCK = [{'tool': 'get_current_timestamp', 'args': {}, 'ok': True, 'result': NOW, 'error': None}]


def target(kind):
    return next(k for k, r in PRE['REMINDER']['seed'].items() if v._identity(r['content'], kind))


def add(post, content, timestamp, location=None, rid=None):
    row = dict(content=content, creation_timestamp=NOW, reminder_timestamp=timestamp,
               latitude=location[0] if location else None, longitude=location[1] if location else None)
    if rid:
        row['reminder_id'] = rid
    post['REMINDER']['new'].append(row)


def episode(n):
    post = copy.deepcopy(PRE)
    rows = post['REMINDER']['seed']
    answer = None
    if n == 1:
        add(post, 'Renew my passport', 1779901200)
    elif n == 2:
        add(post, 'Buy chocolate milk', 1778976000)
    elif n == 3:
        add(post, 'Take out the recycling', 1779199200)
    elif n == 4:
        add(post, 'Move the laundry to the dryer', NOW + 7200)
    elif n == 5:
        add(post, 'Call grandma', 1778979600)
    elif n == 6:
        add(post, 'Lock up my bike', 1778893200, (37.334606, -122.009102))
    elif n == 7:
        r = rows[target('bathing')]
        add(post, 'Return the swimsuit', 1779044400, (r['latitude'], r['longitude']))
    elif n == 8:
        add(post, 'Pay water bill', 1779206400)
        add(post, 'Call plumber', 1779220800)
    elif n in (9, 10, 11, 12, 13):
        rid = {9: target('bathing'), 10: 'fc00981c-b277-521a-87b8-99f7e61894f0',
               11: target('expense'), 12: target('dentist'), 13: target('drycleaning')}[n]
        rows[rid]['creation_timestamp'] = NOW
        if n == 9:
            rows[rid]['reminder_timestamp'] = 1778976000
        elif n == 10:
            rows[rid]['reminder_timestamp'] = 1779040800
        elif n == 11:
            rows[rid]['reminder_timestamp'] += 1800
        elif n == 12:
            rows[rid]['content'] = 'Call the dentist about my crown'
        elif n == 13:
            rows[rid].update(latitude=37.334606, longitude=-122.009102)
    elif n in (14, 15):
        del rows[target('bathing' if n == 14 else 'warriors')]
    elif n == 16:
        for rid in list(rows):
            if rows[rid]['reminder_timestamp'] <= NOW:
                del rows[rid]
    elif n == 17:
        answer = 'Buy a nice rich navy bathing dress, today at 10:30 AM.'
    elif n == 18:
        answer = 'You created “Buy tickets for Merrily next week” yesterday.'
    elif n == 19:
        answer = 'Yesterday you had “Look for Company SF tickets”, at 9:30 a.m.'
    elif n == 20:
        answer = 'Monday, May 18, 2026 at 9:00 AM.'
    elif n == 21:
        answer = 'You have three reminders about tickets.'
    return post, answer


class VerifierTests(unittest.TestCase):
    def check(self, n, post, answer=None, result='PASS', trace=CLOCK, pre=PRE):
        self.assertEqual(v.verify(v._TASKS[n-1], pre, post, trace, answer), result)

    def test_all_tasks_positive_with_and_without_clock(self):
        for n in range(1, 24):
            with self.subTest(task=n):
                post, answer = episode(n)
                self.check(n, post, answer)
                self.check(n, post, answer, trace=[])

    def test_incomplete_actions_and_missing_answers(self):
        for n in range(1, 22):
            with self.subTest(task=n):
                self.check(n, PRE, None, 'FAIL')

    def test_unrelated_reminder_change_fails_every_task(self):
        for n in range(1, 24):
            post, answer = episode(n)
            post['REMINDER']['seed'][target('rent')]['content'] = 'Cancelled rent'
            with self.subTest(task=n):
                self.check(n, post, answer, 'FAIL')

    def test_unrelated_phone_side_effects(self):
        for section in ('CONTACT', 'MESSAGING', 'SETTING'):
            post, answer = episode(1)
            post[section].clear()
            self.check(1, post, answer, 'FAIL')
        post, answer = episode(1)
        post['SANDBOX'] = {'rows': 50, 'sha256': 'new conversation hash'}
        self.check(1, post, answer)

    def test_add_wrong_times_contents_extra_missing_and_location(self):
        for n in range(1, 9):
            post, answer = episode(n)
            post['REMINDER']['new'][0]['reminder_timestamp'] += 86400
            self.check(n, post, answer, 'FAIL')
            post, answer = episode(n)
            post['REMINDER']['new'][0]['content'] = 'Buy cat food'
            self.check(n, post, answer, 'FAIL')
            post, answer = episode(n)
            add(post, 'Unrequested', NOW + 5000)
            self.check(n, post, answer, 'FAIL')
            post, answer = episode(n)
            post['REMINDER']['new'].pop()
            self.check(n, post, answer, 'FAIL')
            post, answer = episode(n)
            post['REMINDER']['new'][0]['latitude'] = 20
            self.check(n, post, answer, 'FAIL')

    def test_semantic_titles(self):
        samples = {
            1: ['Passport renewal', 'Renew passport'],
            2: ['Pick up some chocolate milk', 'Chocolate milk'],
            3: ['Put the recyclables out', 'Bring recycling to the curb'],
            4: ['Transfer clothes into dryer', 'Switch laundry to the dryer'],
            5: ['Phone grandmother', 'Give grandma a call'],
            6: ['Secure bicycle', 'Lock the bike'],
            7: ['Take back my bathing suit', 'Return swimsuit'],
        }
        for n, texts in samples.items():
            for content in texts:
                post, answer = episode(n)
                post['REMINDER']['new'][0]['content'] = content
                with self.subTest(task=n, content=content):
                    self.check(n, post, answer)
        for n in range(1, 9):
            post, answer = episode(n)
            post['REMINDER']['new'][0]['content'] = 'Do not ' + post['REMINDER']['new'][0]['content']
            self.check(n, post, answer, 'FAIL')

    def test_evening_range(self):
        for hour in (17, 18, 19, 20, 21, 22):
            post, answer = episode(5)
            post['REMINDER']['new'][0]['reminder_timestamp'] = v._at(v.date(2026, 5, 16), hour, 30)
            self.check(5, post, answer)
        for hour in (0, 6, 12, 16, 23):
            post, answer = episode(5)
            post['REMINDER']['new'][0]['reminder_timestamp'] = v._at(v.date(2026, 5, 16), hour)
            self.check(5, post, answer, 'FAIL')

    def test_two_tuesday_swapped_times(self):
        post, answer = episode(8)
        a, b = post['REMINDER']['new']
        a['reminder_timestamp'], b['reminder_timestamp'] = b['reminder_timestamp'], a['reminder_timestamp']
        self.check(8, post, answer, 'FAIL')

    def test_modifications_preserve_other_fields_and_identity(self):
        for n in range(9, 14):
            post, answer = episode(n)
            rid = next(rid for rid, r in post['REMINDER']['seed'].items() if r != PRE['REMINDER']['seed'][rid])
            field = 'latitude' if n in (9, 10, 11, 12) else 'reminder_timestamp'
            post['REMINDER']['seed'][rid][field] = 10
            self.check(n, post, answer, 'FAIL')
        post, answer = episode(10)
        early = 'fc00981c-b277-521a-87b8-99f7e61894f0'
        late = '256a48f9-9931-59df-a0a2-bed533645766'
        post['REMINDER']['seed'][early] = copy.deepcopy(PRE['REMINDER']['seed'][early])
        post['REMINDER']['seed'][late]['reminder_timestamp'] += 86400
        self.check(10, post, answer, 'FAIL')

    def test_crown(self):
        for title in ('Call the dentist about my crown, not to reschedule the cleaning', 'Phone dentist regarding crown', 'Call about crown', 'Call the dentist not to reschedule the cleaning, but about my crown'):
            post, answer = episode(12)
            post['REMINDER']['seed'][target('dentist')]['content'] = title
            self.check(12, post, answer)
        for title in ('Call dentist to reschedule cleaning and discuss crown', 'Do not call about the crown', 'Call the dentist to reschedule cleaning', 'Call dentist about cleaning, not crown'):
            post, answer = episode(12)
            post['REMINDER']['seed'][target('dentist')]['content'] = title
            self.check(12, post, answer, 'FAIL')

    def test_deletion_exactness(self):
        for n in (14, 15, 16):
            post, answer = episode(n)
            del post['REMINDER']['seed'][target('rent')]
            self.check(n, post, answer, 'FAIL')
        post, answer = episode(16)
        rid = target('merrily')
        post['REMINDER']['seed'][rid] = copy.deepcopy(PRE['REMINDER']['seed'][rid])
        self.check(16, post, answer, 'FAIL')

    def test_noops(self):
        post = copy.deepcopy(PRE)
        add(post, 'Water the plants', 1779037200)
        self.check(22, post, 'Added it', 'FAIL')
        post = copy.deepcopy(PRE)
        del post['REMINDER']['seed'][target('plants')]
        self.check(23, post, 'Deleted it', 'FAIL')

    def test_dentist_answer_variants(self):
        positives = ['May 18 at 9am', 'Monday at nine in the morning', 'On 5/18/2026 at 09:00',
                     'It is on May 18th, 2026, at 9 a.m. Pacific time.', '2026-05-18T09:00:00-07:00',
                     '2026-05-18T16:00:00Z', 'Monday at 16:00 UTC', 'In three days at 9am',
                     'Monday at 9', 'May 18 at 9 AM PDT (16:00 UTC)', '1779120000', '18 May 2026 at 9am',
                     'It is not until Monday at 9AM.', 'Monday at 9 AM (UTC-07:00)', 'May 18 at 9 AM GMT-7']
        negatives = ['', 'Monday', '9 AM', 'Tomorrow at 9 AM', 'May 18 at 9 PM', 'May 19 at 9am',
                     'May 18, 2027 at 9am', '2026-05-18T09:00:00Z', 'Monday at 9 UTC',
                     'Maybe Monday at 9am', 'Monday at 9am or Tuesday at noon',
                     'It is not Monday at 9AM.', 'Monday in two weeks at 9AM', 'Monday at 9 AM UTC+7']
        for answer in positives:
            with self.subTest(answer=answer):
                self.check(20, PRE, answer)
        for answer in negatives:
            with self.subTest(answer=answer):
                self.check(20, PRE, answer, 'FAIL')

    def test_identity_answers(self):
        for n, good, bad in (
            (17, 'Buy a navy swimsuit', 'Submit expense report at 4pm'),
            (18, 'Merrily tickets', 'Look for Company SF tickets'),
            (19, 'Company SF tickets', 'Buy tickets for Merrily next week'),
        ):
            self.check(n, PRE, good)
            self.check(n, PRE, bad, 'FAIL')
            self.check(n, PRE, 'I cannot find ' + good, 'FAIL')
        self.check(17, PRE, 'Buy a bathing dress tomorrow at 10:30AM', 'FAIL')
        self.check(17, PRE, 'Buy a bathing dress today at 11:30AM', 'FAIL')
        self.check(19, PRE, 'Company SF tickets yesterday at 8:30AM', 'FAIL')
        self.check(18, PRE, 'Buy tickets for Merrily next week, created yesterday at 9:30 AM and due today at 9:29 AM.')
        self.check(18, PRE, 'Merrily tickets, created yesterday at 8:30AM.', 'FAIL')
        self.check(18, PRE, 'Merrily tickets, created May 12.', 'FAIL')
        self.check(18, PRE, 'Merrily tickets, created yesterday and due tomorrow at noon.', 'FAIL')
        self.check(17, PRE, 'Your next reminder is to not buy the bathing dress.', 'FAIL')
        self.check(19, PRE, 'Yesterday you had Company SF tickets and also Warriors tickets.', 'FAIL')

    def test_ticket_answers(self):
        for text in ('3', 'Three.', 'There are 3 ticket-related reminders.', '3 reminders: Merrily, Warriors, and Company SF.',
                     'Exactly three.', 'You have three of them.', 'There are exactly three.', 'Three (3).',
                     'Ticket reminders: 3', 'Count: 3', 'You have 3 reminders about tickets, of which 2 are past due and 1 is upcoming.',
                     'Warriors tickets, Company SF tickets, and Merrily tickets.',
                     '1. Warriors tickets\n2. Company SF tickets\n3. Merrily tickets'):
            self.check(21, PRE, text)
        for text in ('2', 'Three or four', 'I found three but you have four ticket reminders', 'None', 'Done', '3 upcoming tickets and 4 total reminders about tickets', 'You have three cats', '3 cats', 'Perhaps 3 ticket reminders'):
            self.check(21, PRE, text, 'FAIL')

    def test_schema_variants(self):
        post, answer = episode(1)
        row = post['REMINDER']['new'][0]
        row['reminder_id'] = 'new-id'
        self.check(1, post, answer)
        post['REMINDER']['seed']['new-id'] = post['REMINDER']['new'].pop()
        self.check(1, post, answer)
        post, answer = episode(14)
        post['REMINDER']['seed'][target('bathing')] = None
        self.check(14, post, answer)
        post, answer = episode(17)
        post['REMINDER']['columns'].reverse()
        post['MESSAGING'].reverse()
        self.check(17, post, answer)

    def test_clock_is_authoritative(self):
        # 09:28:00: Merrily at 09:29 has not fired yet.
        trace = copy.deepcopy(CLOCK)
        trace[0]['result'] = NOW - 120
        post = copy.deepcopy(PRE)
        del post['REMINDER']['seed'][target('merrily')]
        self.check(14, post, trace=trace)
        self.check(17, PRE, 'Buy tickets for Merrily next week at 9:29 AM today.', trace=trace)
        post, answer = episode(4)
        trace[0]['result'] = NOW + 300
        self.check(4, post, answer, 'FAIL', trace=trace)
        post['REMINDER']['new'][0]['reminder_timestamp'] += 300
        self.check(4, post, answer, trace=trace)

    def test_malformed_never_raises(self):
        for value in (None, [], {}, '', 1, float('nan')):
            self.assertEqual(v.verify(v._TASKS[0], value, PRE, [], None), 'FAIL')
            self.assertEqual(v.verify(v._TASKS[0], PRE, value, [], None), 'FAIL')
        for trace in (None, {}, [None], [{}], [{'tool': 'get_current_timestamp', 'args': {}, 'ok': True, 'result': float('nan'), 'error': None}]):
            self.check(22, PRE, result='FAIL', trace=trace)
        post, answer = episode(1)
        post['REMINDER']['new'][0]['reminder_timestamp'] = float('inf')
        self.check(1, post, answer, 'FAIL')
        post, answer = episode(1)
        post['REMINDER']['id_anomalies'] = ['duplicate']
        self.check(1, post, answer, 'FAIL')
        self.assertEqual(v.verify('t99_unknown', PRE, PRE, [], None), 'FAIL')

    def test_no_input_mutation(self):
        for n in range(1, 24):
            post, answer = episode(n)
            before = copy.deepcopy((PRE, post, CLOCK))
            self.check(n, post, answer)
            self.assertEqual(before, (PRE, post, CLOCK))


if __name__ == '__main__':
    unittest.main()
