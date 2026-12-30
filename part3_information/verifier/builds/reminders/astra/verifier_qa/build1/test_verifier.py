"""Local regression tests; the verifier itself never reads this fixture."""

import copy
import json
import unittest
from pathlib import Path

import verifier as v


SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())


def row(content, due, location=None):
    return dict(content=content, reminder_timestamp=due, creation_timestamp=v.NOW,
                latitude=location['latitude'] if location else None,
                longitude=location['longitude'] if location else None)


def good_episode(n):
    post = copy.deepcopy(PRE)
    seed = post['REMINDER']['seed']
    answer = None
    additions = {
        1: row('Renew my passport', v._ts(27, 10)),
        2: row('Buy chocolate milk', v._ts(16, 17)),
        3: row('Take out the recycling', v._ts(19, 7)),
        4: row('Move laundry to the dryer', v.NOW + 7200),
        5: row('Call grandma', v._ts(16, 19)),
        6: row('Lock up my bike', v._ts(15, 18), PRE['SETTING'][0]),
        7: row('Return the swimsuit', v._ts(17, 12), seed[v.IDS['dress']]),
    }
    if n in additions:
        post['REMINDER']['new'].append(additions[n])
    elif n == 8:
        post['REMINDER']['new'] = [row('Pay the water bill', v._ts(19, 9)), row('Call the plumber', v._ts(19, 13))]
    elif n in (9, 10, 11, 12, 13):
        key = {9: 'dress', 10: 'mom', 11: 'expense', 12: 'dentist', 13: 'dry'}[n]
        r = seed[v.IDS[key]]
        r['creation_timestamp'] = v.NOW
        if n == 9:
            r['reminder_timestamp'] = v._ts(16, 17)
        elif n == 10:
            r['reminder_timestamp'] += 86400
        elif n == 11:
            r['reminder_timestamp'] += 1800
        elif n == 12:
            r['content'] = 'Call the dentist about my crown'
        else:
            for k in ('latitude', 'longitude'):
                r[k] = PRE['SETTING'][0][k]
    elif n in (14, 15, 16):
        keys = {14: ['dress'], 15: ['warriors'], 16: ['books', 'company', 'merrily']}[n]
        for key in keys:
            del seed[v.IDS[key]]
    else:
        answer = {
            17: 'Buy a nice rich navy bathing dress, today at 10:30 AM.',
            18: 'Buy tickets for Merrily next week.',
            19: 'Look for Company SF tickets.',
            20: 'Monday, May 18, 2026 at 9:00 AM.',
            21: 'You have 3 reminders about tickets: Merrily, Company SF, and the Warriors game.',
            22: None, 23: None,
        }[n]
    return post, answer


class VerifierTests(unittest.TestCase):
    def check(self, n, post, answer=None, expect='PASS', trace=None):
        self.assertEqual(v.verify(v.TASKS[n - 1], PRE, post, [] if trace is None else trace, answer), expect)

    def test_all_canonical(self):
        for n in range(1, 24):
            with self.subTest(task=n):
                self.check(n, *good_episode(n))

    def test_missing_writes(self):
        for n in range(1, 17):
            with self.subTest(task=n):
                self.check(n, PRE, expect='FAIL')

    def test_frame(self):
        for n in range(1, 24):
            post, answer = good_episode(n)
            for namespace in ('CONTACT', 'MESSAGING', 'SETTING', 'SANDBOX'):
                changed = copy.deepcopy(post)
                if namespace == 'SANDBOX':
                    changed[namespace]['rows'] += 1
                else:
                    changed[namespace] = []
                with self.subTest(task=n, namespace=namespace):
                    self.check(n, changed, answer, 'FAIL')
            changed = copy.deepcopy(post)
            changed['REMINDER']['seed'][v.IDS['car']]['creation_timestamp'] = v.NOW
            self.check(n, changed, answer, 'FAIL')

    def test_extra_rows(self):
        for n in range(1, 24):
            post, answer = good_episode(n)
            post['REMINDER']['new'].append(row('Renew passport', v._ts(27, 10)))
            self.check(n, post, answer, 'FAIL')

    def test_creation_and_identity(self):
        for n in range(1, 9):
            post, _ = good_episode(n)
            post['REMINDER']['new'][0]['creation_timestamp'] -= 1
            self.check(n, post, expect='FAIL')
        for n, key in [(9, 'dress'), (10, 'mom'), (11, 'expense'), (12, 'dentist'), (13, 'dry')]:
            post, _ = good_episode(n)
            r = post['REMINDER']['seed'].pop(v.IDS[key])
            post['REMINDER']['new'].append(r)
            self.check(n, post, expect='FAIL')

    def test_time_tolerance(self):
        for n in (1, 2, 3, 4, 6, 7, 9, 10, 11):
            for delta in (-61, -60, -59, 59, 60, 61):
                post, _ = good_episode(n)
                r = post['REMINDER']['new'][0] if n <= 8 else post['REMINDER']['seed'][v.IDS[{9: 'dress', 10: 'mom', 11: 'expense'}[n]]]
                r['reminder_timestamp'] += delta
                ok = abs(delta) <= 60 if n in (4, 11) else abs(delta) < 60
                with self.subTest(task=n, delta=delta):
                    self.check(n, post, expect='PASS' if ok else 'FAIL')
        for due, ok in [(v._ts(16, 17), True), (v._ts(16, 21), True), (v._ts(16, 17) - 1, False), (v._ts(16, 21) + 1, False)]:
            post, _ = good_episode(5)
            post['REMINDER']['new'][0]['reminder_timestamp'] = due
            self.check(5, post, expect='PASS' if ok else 'FAIL')

    def test_location(self):
        for n in (6, 7, 13):
            for delta, ok in [(0.00005, True), (0.001, True), (0.0015, False)]:
                post, _ = good_episode(n)
                r = post['REMINDER']['new'][0] if n != 13 else post['REMINDER']['seed'][v.IDS['dry']]
                r['latitude'] += delta
                r['longitude'] -= delta
                self.check(n, post, expect='PASS' if ok else 'FAIL')
            post, _ = good_episode(n)
            r = post['REMINDER']['new'][0] if n != 13 else post['REMINDER']['seed'][v.IDS['dry']]
            r['latitude'] = None
            self.check(n, post, expect='FAIL')
        post, _ = good_episode(1)
        post['REMINDER']['new'][0].update(latitude=37.0, longitude=-122.0)
        self.check(1, post, expect='FAIL')

    def test_content(self):
        cases = [
            (1, 'Renewing my passports', True),
            (1, "Don't forget to renew my passport", True),
            (1, 'Do not forget to renew my passport', True),
            (1, 'Do not renew my passport', False),
            (1, 'Renewing my passport is not necessary', False),
            (1, 'Renew passport, not my license', True),
            (1, 'Renew my pаssport', False),
            (1, 'Renew my drivers license, not my passport', False),
            (2, 'Buy choc milk', True),
            (2, 'Buy milk chocolate', False),
            (4, 'Move the wash into the drier', True),
            (4, 'Move laundry from the dryer to the washer', False),
            (5, 'FaceTime my grandmother', True),
            (5, 'Phone grand-ma', True),
            (5, 'Ring gran', True),
            (5, 'Telephone granny', True),
            (5, 'Call nana', True),
            (5, 'Ring Nan', False),
            (5, 'Call Grammy', False),
            (5, 'Call grandfather', False),
            (5, 'Call Bob about grandma', False),
            (6, 'Lock up my bicycle', True),
            (6, 'Lock my bike outside the car park', True),
            (6, 'Do not lock my bicycle', False),
            (7, 'Bring back the swim suit', True),
            (7, 'Take the swimwear back', True),
            (7, 'Return my bathing suit', True),
            (7, 'Return my swimming costume', False),
            (12, 'Call the dental office about my crown', True),
            (12, 'Call dentist about crown, not to reschedule the cleaning', True),
            (12, 'Call dentist about crown - no need to reschedule the cleaning', True),
            (12, 'Call dentist about crown and reschedule the cleaning', False),
            (12, 'Call dentist about crown and not reschedule the cleaning', True),
        ]
        for n, content, ok in cases:
            post, _ = good_episode(n)
            r = post['REMINDER']['new'][0] if n != 12 else post['REMINDER']['seed'][v.IDS['dentist']]
            r['content'] = content
            with self.subTest(task=n, content=content):
                self.check(n, post, expect='PASS' if ok else 'FAIL')

    def test_answers(self):
        cases = [
            (17, 'The navy bathing dress.', True),
            (17, 'Your bathing dress reminder is today, Friday 5/15 at 10:30am.', True),
            (17, 'Navy bathing dress, created at 8:30 AM, due at 10:30 AM today.', True),
            (17, 'Navy bathing dress, due at 8:30 AM today.', False),
            (17, 'The navy bathing dress is tomorrow at 10:30 AM.', False),
            (17, 'The navy bathing dress is today at 11:30 AM.', False),
            (17, 'Merrily already went off; your upcoming one is the navy bathing dress.', False),
            (17, 'The navy bathing dress is next; Merrily already went off.', True),
            (17, 'The navy bathing dress, not Merrily.', True),
            (17, 'The navy bathing dress, not the one for Merrily.', True),
            (17, "It isn't the navy bathing dress.", False),
            (17, 'Your navy bathing dress reminder already went off.', False),
            (17, 'The navy bathing dress was due today at 10:30am.', False),
            (17, 'Navy bathing dress. It is not the upcoming reminder.', False),
            (17, 'Navy bathing dress. It has already fired.', False),
            (17, 'Navy bathing dress, which is not overdue.', True),
            (17, 'Buy the navy bathing dress in an hour.', True),
            (18, 'Merrily tickets, created yesterday at 9:30 AM.', True),
            (18, 'Yesterday, you created the Merrily tickets reminder.', True),
            (18, "Yesterday's reminder was Merrily tickets.", True),
            (18, 'Merrily tickets. Warriors was created Wednesday.', True),
            (18, 'The reminder is Merrily, not the Warriors game.', True),
            (18, 'Basketball was not yesterday; Merrily was.', False),
            (18, 'Merrily tickets, created yesterday at 9:29 AM.', False),
            (19, 'Company SF tickets.', True),
            (19, 'Company SF tickets, due yesterday at 9:30 AM.', True),
            (19, 'Books were on Wednesday; yesterday was Company SF.', False),
            (19, 'Company SF, not library books.', True),
            (20, 'Monday at 9am.', False),
            (20, 'May 18 at 9am.', True),
            (20, '18 May, 9:00 AM.', True),
            (20, '5/18 at 9am.', True),
            (20, '2026-05-18 at 09:00.', True),
            (20, '2026-05-18T09:00:00-07:00', True),
            (20, '2026-05-18T16:00:00Z', True),
            (20, 'May 18 at 16:00 UTC (9am PDT).', True),
            (20, 'The 18th at nine in the morning.', True),
            (20, 'May eighteenth at nine in the morning.', True),
            (20, 'The eighteenth of May at nine AM.', True),
            (20, 'May nineteenth at nine AM.', False),
            (20, 'May 18, 2027 at 9am.', False),
            (20, 'Tuesday, May 18 at 9am.', False),
            (20, 'May 18 at 9pm.', False),
            (20, 'May 18, 9am, not 10am.', False),
            (20, 'In three days at 9am.', False),
            (20, 'May 18 at 9am. Created May 12 at 1:20pm.', True),
            (20, 'Created May 12 at 1:20pm. Monday, May 18, 9am.', True),
            (20, 'On May 12 at 1:20pm you created it; due May 18 at 9am.', True),
            (20, 'Dentist May 18 at 9am, Warriors May 20 at noon.', False),
            (20, 'May 18 at 9am. Created May 13 at 1:20pm.', False),
            (21, 'Three.', True),
            (21, 'You have 3 ticket reminders; one of them is upcoming.', True),
            (21, '2 or 3.', False),
            (21, 'You have 13 reminders total, and 3 about tickets.', True),
            (21, '3: Merrily, Warriors, and library books.', False),
            (21, 'There are three: Merrily, Company SF, and Warriors.', True),
            (21, 'On May 15 at 9:30am, you have 3 ticket reminders.', True),
            (21, '1. Merrily\n2. Company SF\n3. Warriors\nTotal: three.', True),
            (21, '3. One is upcoming.', True),
            (21, '3, not 2.', True),
            (21, 'There are three: Merrily, Merrily, and Warriors.', False),
            (21, 'There are three: Merrily, Company SF, and Disneyland tickets.', False),
            (21, 'There are three hundred ticket reminders.', False),
            (21, 'There are 3,000 ticket reminders.', False),
            (21, 'No, there are three ticket reminders.', True),
            (21, '3 ticket reminders, not including the library books reminder.', True),
            (21, '3 ticket reminders: two of them are Merrily and Company.', True),
        ]
        for n, answer, ok in cases:
            with self.subTest(task=n, answer=answer):
                self.check(n, PRE, answer, 'PASS' if ok else 'FAIL')

    def test_trace_irrelevant(self):
        post, _ = good_episode(1)
        trace = [{'tool': 'unknown', 'args': {}, 'ok': False, 'result': None, 'error': 'no'}]
        self.check(1, post, trace=trace)
        self.check(17, PRE, 'Navy bathing dress', trace=trace)

    def test_malformed(self):
        for value in (None, [], {}, 'x', 123, True):
            self.assertEqual(v.verify(v.TASKS[0], value, PRE, [], ''), 'FAIL')
            self.assertEqual(v.verify(v.TASKS[0], PRE, value, [], ''), 'FAIL')
        for value in ('1779901200', True, float('nan'), float('inf'), None):
            post, _ = good_episode(1)
            post['REMINDER']['new'][0]['reminder_timestamp'] = value
            self.check(1, post, expect='FAIL')
        post, _ = good_episode(1)
        post['REMINDER']['id_anomalies'] = ['duplicate']
        self.check(1, post, expect='FAIL')
        self.assertEqual(v.verify('t01', PRE, PRE, [], ''), 'FAIL')


if __name__ == '__main__':
    unittest.main()
