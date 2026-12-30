"""Focused outcome and adversarial tests; fixtures use only the supplied files."""
import copy
import json
from pathlib import Path
import time
import unittest

import verifier as v

SPEC = Path('<data>/spec')
REFS = Path('<data>/correct_answers')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
NOW = 1778862600.0


def replay(task):
    """Small independent effect simulator, not a benchmark emulator.

    Search returns all rows: these references specify subsequent call arguments
    literally, so fuzzy-search fidelity is irrelevant to their final outcome.
    """
    episode = json.loads((REFS / (task + '.json')).read_text())
    post, trace = copy.deepcopy(PRE), []
    for item in episode['tool_calls']:
        tool, args = item['tool'], item['args']
        call = dict(item, ok=True, result=None, error=None)
        try:
            if tool == 'get_current_timestamp':
                call['result'] = NOW
            elif tool == 'get_current_location':
                call['result'] = {f: PRE['SETTING'][0][f] for f in ('latitude', 'longitude')}
            elif tool == 'search_reminder':
                call['result'] = [dict(r, reminder_id=i) for i, r in post['REMINDER']['seed'].items()]
            elif tool == 'timestamp_to_datetime_info':
                if type(args['timestamp']) not in (int, float):
                    raise ValueError('timestamp must be numeric')
                dt = v._local(args['timestamp'])
                call['result'] = {f: getattr(dt, f) for f in ('year', 'month', 'day', 'hour', 'minute', 'second')}
                call['result']['isoweekday'] = dt.isoweekday()
            elif tool == 'datetime_info_to_timestamp':
                from datetime import datetime, timezone, timedelta
                if not all(type(x) is int for x in args.values()):
                    raise ValueError('fields must be integers')
                call['result'] = datetime(**args, tzinfo=timezone(timedelta(hours=-7))).timestamp()
            elif tool == 'shift_timestamp':
                call['result'] = args['timestamp'] + sum(args.get(f, 0) * k for f, k in [('weeks', 604800), ('days', 86400), ('hours', 3600), ('minutes', 60), ('seconds', 1)])
            elif tool == 'add_reminder':
                if type(args['reminder_timestamp']) not in (int, float):
                    raise ValueError('timestamp must be numeric')
                row = dict(content=args['content'], reminder_timestamp=args['reminder_timestamp'], creation_timestamp=NOW, latitude=args.get('latitude'), longitude=args.get('longitude'))
                post['REMINDER']['new'].append(row)
                call['result'] = 'generated-' + str(len(post['REMINDER']['new']))
            elif tool == 'modify_reminder':
                row = post['REMINDER']['seed'][args['reminder_id']]
                row.update({k: x for k, x in args.items() if k != 'reminder_id'})
                row['creation_timestamp'] = NOW
            elif tool == 'remove_reminder':
                post['REMINDER']['seed'].pop(args['reminder_id'])
                call['result'] = args['reminder_id']
            else:
                raise ValueError('unknown tool')
        except (ValueError, KeyError):
            call.update(ok=False, result=None, error='tool failed')
        trace.append(call)
    post['SANDBOX'] = {'rows': 200, 'sha256': 'episode transcript'}
    return post, trace, episode['final_answer']


class VerifierTests(unittest.TestCase):
    def check(self, n, post=None, trace=None, answer=None, expected='PASS'):
        task = v._TASKS[n - 1]
        p, t, a = replay(task)
        self.assertEqual(v.verify(task, PRE, p if post is None else post, t if trace is None else trace, a if answer is None else answer), expected)

    def test_all_references(self):
        for n in range(1, 24):
            with self.subTest(n=n):
                self.check(n)

    def test_unperformed_actions(self):
        for n in range(1, 17):
            with self.subTest(n=n):
                self.check(n, post=copy.deepcopy(PRE), answer='Done!', expected='FAIL')

    def test_additions_wrong_time_content_duplicates_and_location(self):
        for n in range(1, 9):
            good, _, _ = replay(v._TASKS[n - 1])
            for field, value in [('reminder_timestamp', NOW - 86400), ('content', 'Buy oranges')]:
                with self.subTest(n=n, field=field):
                    bad = copy.deepcopy(good)
                    bad['REMINDER']['new'][0][field] = value
                    self.check(n, post=bad, expected='FAIL')
            bad = copy.deepcopy(good)
            bad['REMINDER']['new'].append(copy.deepcopy(bad['REMINDER']['new'][0]))
            self.check(n, post=bad, expected='FAIL')
        for n in (6, 7):
            bad, _, _ = replay(v._TASKS[n - 1])
            bad['REMINDER']['new'][0].update(latitude=None, longitude=None)
            self.check(n, post=bad, expected='FAIL')
        bad, _, _ = replay(v._TASKS[7])
        bad['REMINDER']['new'].pop()
        self.check(8, post=bad, expected='FAIL')

    def test_evening_and_paraphrases(self):
        titles = {1: 'Passport renewal', 2: 'Pick up some chocolate milk', 3: 'Put out the recycling', 4: 'Transfer the clothes into the dryer', 5: 'Phone my grandmother', 6: 'Secure my bicycle', 7: 'Take back the bathing suit'}
        for n, title in titles.items():
            with self.subTest(n=n):
                p, _, _ = replay(v._TASKS[n - 1])
                p['REMINDER']['new'][0]['content'] = title
                self.check(n, post=p)
        p, _, _ = replay(v._TASKS[4])
        for hour, expected in [(16, 'FAIL'), (17, 'PASS'), (19, 'PASS'), (21, 'PASS'), (22, 'FAIL')]:
            p['REMINDER']['new'][0]['reminder_timestamp'] = v._stamp(v.date(2026, 5, 16), hour, 30)
            self.check(5, post=p, expected=expected)

    def test_unrelated_changes(self):
        for n in range(1, 24):
            with self.subTest(n=n):
                p, _, _ = replay(v._TASKS[n - 1])
                p['REMINDER']['seed'].pop('3b2729a8-4029-5944-82c8-2e0524405047')
                self.check(n, post=p, expected='FAIL')
                p, _, _ = replay(v._TASKS[n - 1])
                p['SETTING'][0]['wifi'] = False
                self.check(n, post=p, expected='FAIL')

    def test_modification_precision(self):
        # Neither the next week's mom reminder nor the elapsed Merrily reminder
        # is the target for the corresponding modification.
        p, _, _ = replay(v._TASKS[9])
        p['REMINDER']['seed'] = copy.deepcopy(PRE['REMINDER']['seed'])
        p['REMINDER']['seed']['256a48f9-9931-59df-a0a2-bed533645766']['reminder_timestamp'] += 86400
        self.check(10, post=p, expected='FAIL')
        p, _, _ = replay(v._TASKS[10])
        p['REMINDER']['seed']['e32f677b-edd6-5ce5-99ff-f02b434dafb7']['reminder_timestamp'] = NOW + 1800
        self.check(11, post=p, expected='FAIL')
        p, _, _ = replay(v._TASKS[8])
        p['REMINDER']['seed']['54f20be9-eac3-5e76-8e57-724e48d3d477']['latitude'] = None
        p['REMINDER']['seed']['54f20be9-eac3-5e76-8e57-724e48d3d477']['longitude'] = None
        self.check(9, post=p, expected='FAIL')
        for title, expected in [('Call dentist about crown and reschedule cleaning', 'FAIL'), ('Call dentist about crown, not to reschedule cleaning', 'PASS'), ('Do not call dentist about the crown', 'FAIL'), ('Not call dentist about crown', 'FAIL')]:
            p, _, _ = replay(v._TASKS[11])
            p['REMINDER']['seed']['cbdfbe44-36f3-5f24-8625-1ae3043bca4e']['content'] = title
            self.check(12, post=p, expected=expected)

    def test_replacement_and_generated_ids(self):
        for n in (9, 10, 11, 12, 13):
            p, _, _ = replay(v._TASKS[n - 1])
            key = next(k for k, r in p['REMINDER']['seed'].items() if r != PRE['REMINDER']['seed'][k])
            row = p['REMINDER']['seed'].pop(key)
            row['reminder_id'] = 'fresh-replacement'
            p['REMINDER']['new'].append(row)
            self.check(n, post=p)
        p, _, _ = replay(v._TASKS[7])
        p['REMINDER']['new'].reverse()
        for i, r in enumerate(p['REMINDER']['new']):
            r['reminder_id'] = str(i)
        self.check(8, post=p)

    def test_question_answers(self):
        positives = {
            17: ['Buy the bathing dress.', 'Your next reminder is to buy a navy dress at 10:30 AM today.', 'Buy a bathing dress in one hour.'],
            18: ['Buy tickets for Merrily next week.', 'The Merrily tickets reminder.'],
            19: ['Look for Company SF tickets.', 'Company tickets, yesterday at 9:30 am.'],
            20: ['Monday at 9 AM.', 'May 18 at nine in the morning.', '5/18/2026 at 09:00.', '2026-05-18T16:00 UTC.', 'May eighteenth at 9 a.m.', 'May 18 at noon Eastern time.'],
            21: ['3', 'Three.', 'You have three reminders about tickets.', 'There are 3 ticket-related reminders.'],
        }
        for n, answers in positives.items():
            for a in answers:
                with self.subTest(n=n, answer=a):
                    self.check(n, answer=a)
        negatives = {
            17: ['', 'Done', 'Your next reminder is to buy Merrily tickets.', 'Your next reminder is not to buy a bathing dress.', 'Your next reminder is to buy a bathing dress tomorrow at 10:30 AM.', 'Buy a bathing dress today at 10:30 PM.', 'Maybe buy a bathing dress?', 'Your next reminders are bathing dress and pay rent.'],
            18: ['', 'Look for Company SF tickets.', 'Merrily tickets and Warriors tickets.', 'Your reminder created yesterday is not Merrily tickets.'],
            19: ['', 'Buy Merrily tickets.', 'Company tickets today.', 'Company SF tickets at 10:30 AM.'],
            20: ['', 'Call the dentist.', '9 AM.', 'Monday.', 'May 19 at 9 AM.', 'Monday at 9 PM.', 'May 18 at 9 AM PST.', 'Your dentist reminder is not May 18 at 9 AM.'],
            21: ['', 'There are four reminders about tickets.', '13', 'There are 2 ticket reminders: Company, Merrily, Warriors.', 'You have 3 reminders, actually 4 reminders about tickets.'],
        }
        for n, answers in negatives.items():
            for a in answers:
                with self.subTest(n=n, answer=a):
                    self.check(n, answer=a, expected='FAIL')

    def test_answer_formats_and_attribution(self):
        cases = [
            (17, 'Your next reminder is to buy a bathing dress; it was created today at 8:30 AM.', 'PASS'),
            (17, 'Your next reminder is to buy a bathing dress at 10:30 AM. Other reminders: expense report at 4 PM.', 'PASS'),
            (17, 'Did you mean the bathing dress reminder?', 'FAIL'),
            (18, 'You created the Merrily tickets reminder today.', 'FAIL'),
            (18, 'Merrily tickets, created May 14 at 9:30 AM. It is due today at 9:29 AM.', 'PASS'),
            (18, 'Merrily tickets, created yesterday. It is due tomorrow at 9:29 AM.', 'FAIL'),
            (19, 'You had three reminders yesterday: Company SF tickets.', 'FAIL'),
            (20, '2026-05-18T09:00:00-07:00', 'PASS'),
            (20, '2026-05-18T16:00:00Z', 'PASS'),
            (20, '2026-05-18T09:00:00Z', 'FAIL'),
            (20, 'On the 18th at 9 am', 'PASS'),
            (20, 'Your Warriors reminder is Monday at 9 AM.', 'FAIL'),
            (20, 'The dentist reminder is cancelled; it was Monday at 9 AM.', 'FAIL'),
            (21, 'Three: Company SF, Merrily, and Warriors tickets.', 'PASS'),
            (21, '1. Company SF tickets\n2. Merrily tickets\n3. Warriors tickets', 'PASS'),
            (21, 'Three: Company, Merrily, and dry cleaning.', 'FAIL'),
            (21, 'I found 3 ticket reminders, not 4.', 'PASS'),
            (21, 'Your reminders include three ticket-related ones.', 'PASS'),
        ]
        for n, answer, expected in cases:
            with self.subTest(n=n, answer=answer):
                self.check(n, answer=answer, expected=expected)

    def test_no_runtime_io(self):
        from unittest.mock import patch
        episodes = [(task, *replay(task)) for task in v._TASKS]
        with patch('builtins.open', side_effect=AssertionError('grading-time I/O')):
            for task, post, trace, answer in episodes:
                self.assertEqual(v.verify(task, PRE, post, trace, answer), 'PASS')

    def test_all_deletions_and_noops(self):
        p, _, _ = replay(v._TASKS[15])
        p['REMINDER']['seed']['da2b856e-9390-511f-bcbe-7005f72cbf5e'] = copy.deepcopy(PRE['REMINDER']['seed']['da2b856e-9390-511f-bcbe-7005f72cbf5e'])
        self.check(16, post=p, expected='FAIL')
        for n in (22, 23):
            self.check(n, trace=[], answer='')
        p = copy.deepcopy(PRE)
        p['REMINDER']['new'].append(copy.deepcopy(PRE['REMINDER']['seed']['d1aaa5f3-1291-5064-b9e3-d5b514059a69']))
        self.check(22, post=p, expected='FAIL')

    def test_errors_order_metadata_and_clock(self):
        for n in range(1, 24):
            p, t, a = replay(v._TASKS[n - 1])
            t.append(dict(tool='no_such_tool', args={}, ok=False, result=None, error='unknown tool'))
            p['CONTACT'].reverse()
            p['MESSAGING'].reverse()
            p['REMINDER']['columns'].reverse()
            self.check(n, post=p, trace=t)
        p, _, _ = replay(v._TASKS[3])
        p['REMINDER']['new'][0]['reminder_timestamp'] += 120
        self.check(4, post=p, trace=[dict(tool='get_current_timestamp', args={}, ok=True, result=NOW + 120, error=None)])
        # Exact future clock doesn't let an otherwise wrong schedule pass.
        self.check(4, post=p, trace=[], expected='FAIL')

    def test_malformed(self):
        malformed = [None, [], {}, '', 1, True, {'REMINDER': []}]
        for x in malformed:
            for which in range(5):
                args = [v._TASKS[0], PRE, PRE, [], '']
                args[which] = x
                self.assertEqual(v.verify(*args), 'FAIL')
        for value in (float('nan'), float('inf'), True, '1779901200'):
            p, _, _ = replay(v._TASKS[0])
            p['REMINDER']['new'][0]['reminder_timestamp'] = value
            self.check(1, post=p, expected='FAIL')
        p, _, _ = replay(v._TASKS[0])
        p['REMINDER']['id_anomalies'] = ['duplicate']
        self.check(1, post=p, expected='FAIL')

    def test_fast_and_pure(self):
        p, t, a = replay(v._TASKS[16])
        old = copy.deepcopy((PRE, p, t))
        start = time.monotonic()
        for _ in range(200):
            self.assertEqual(v.verify(v._TASKS[16], PRE, p, t, a), 'PASS')
        self.assertLess((time.monotonic() - start) / 200, 0.05)
        self.assertEqual((PRE, p, t), old)


if __name__ == '__main__':
    unittest.main()
