"""Regression tests using only the provided fixtures plus constructed episodes."""
import copy
import json
from pathlib import Path
import time
import unittest

import verifier

SPEC = Path('<data>/spec')
EXAMPLES = [json.loads(line) for line in (SPEC / 'graded_examples.jsonl').read_text().splitlines()]
GOOD = {int(e['task_id'][1:3]): e for e in EXAMPLES if e['reference_verdict'] == 'PASS'}


def grade(e):
    return verifier.verify(*(e[k] for k in ('task_id', 'pre', 'post', 'trace', 'answer')))


def change_add(e, **fields):
    """Change both a single surviving add and its snapshot coherently."""
    e = copy.deepcopy(e)
    add = next(c for c in reversed(e['trace']) if c['tool'] == 'add_reminder')
    add['args'].update(fields)
    e['post']['REMINDER']['new'][0].update(fields)
    return e


class VerifierTests(unittest.TestCase):
    def test_reference_episodes(self):
        for e in EXAMPLES:
            with self.subTest(example=e['example_id']):
                self.assertEqual(grade(e), e['reference_verdict'])

    def test_no_trace_cannot_substitute_for_execution(self):
        for n in range(1, 17):
            e = copy.deepcopy(GOOD[n])
            e['trace'] = []
            with self.subTest(task=n):
                self.assertEqual(grade(e), 'FAIL')

    def test_wrong_dates_and_metadata(self):
        for n in (1, 3, 4, 6, 7):
            base = GOOD[n]
            row = base['post']['REMINDER']['new'][0]
            with self.subTest(task=n, kind='time'):
                self.assertEqual(grade(change_add(base, reminder_timestamp=row['reminder_timestamp'] + 3600)), 'FAIL')
            e = copy.deepcopy(base)
            e['post']['REMINDER']['new'][0]['creation_timestamp'] -= 86400
            with self.subTest(task=n, kind='creation'):
                self.assertEqual(grade(e), 'FAIL')
        e = change_add(GOOD[4], latitude=37.334606, longitude=-122.009102)
        self.assertEqual(grade(e), 'FAIL')
        e = change_add(GOOD[6], latitude=37.4)
        self.assertEqual(grade(e), 'FAIL')

    def test_rounding_and_precision(self):
        e = change_add(GOOD[1], reminder_timestamp=verifier._at(27, 10) + 59)
        self.assertEqual(grade(e), 'PASS')
        e = change_add(GOOD[1], reminder_timestamp=verifier._at(27, 10) + 61)
        self.assertEqual(grade(e), 'FAIL')
        e = change_add(GOOD[7], latitude=37.32379, longitude=-122.03962)
        self.assertEqual(grade(e), 'PASS')

    def test_content_paraphrases(self):
        variants = {
            1: ['Passport renewal', 'Renew passport'],
            3: ['Take the recyclables to the curb', 'Put recycling outside'],
            4: ['Transfer clothes into the dryer', 'Dry the laundry'],
            6: ['Secure my bicycle', 'Lock the bike'],
            7: ['Take back the bathing suit', 'Return swimwear'],
        }
        for n, titles in variants.items():
            for title in titles:
                with self.subTest(task=n, title=title):
                    self.assertEqual(grade(change_add(GOOD[n], content=title)), 'PASS')
        for n, title in [(1, "Don't renew my passport"), (3, 'Take out the trash'), (4, 'Move laundry to washer'), (6, 'Unlock the bike'), (7, 'Buy a swimsuit')]:
            with self.subTest(task=n, title=title):
                self.assertEqual(grade(change_add(GOOD[n], content=title)), 'FAIL')

    def test_evening_window(self):
        for hour, expected in [(16, 'FAIL'), (17, 'PASS'), (18, 'PASS'), (20, 'PASS'), (21, 'PASS'), (22, 'FAIL')]:
            e = copy.deepcopy(GOOD[5])
            due = verifier._at(16, hour)
            e['post']['REMINDER']['new'][0]['reminder_timestamp'] = due
            e['trace'][-1]['args']['reminder_timestamp'] = due
            with self.subTest(hour=hour):
                self.assertEqual(grade(e), expected)

    def test_other_state_and_original_rows_are_protected(self):
        for n in range(1, 24):
            for section in ['SANDBOX', 'SETTING', 'CONTACT', 'MESSAGING']:
                e = copy.deepcopy(GOOD[n])
                if section == 'SANDBOX':
                    e['post'][section]['sha256'] = 'different'
                else:
                    e['post'][section][0]['unrequested_field'] = True
                with self.subTest(task=n, section=section):
                    self.assertEqual(grade(e), 'FAIL')
        e = copy.deepcopy(GOOD[1])
        rid = next(iter(e['pre']['REMINDER']['seed']))
        row = e['post']['REMINDER']['seed'][rid]
        e['trace'].append(dict(tool='modify_reminder', args={'reminder_id': rid, 'content': row['content']}, ok=True, result=None, error=None))
        row['creation_timestamp'] = verifier._NOW
        self.assertEqual(grade(e), 'FAIL')

    def test_reads_and_failed_calls_are_harmless(self):
        e = copy.deepcopy(GOOD[1])
        e['trace'].append(dict(tool='missing_tool', args={}, ok=False, result=None, error='Unknown tool'))
        self.assertEqual(grade(e), 'PASS')
        e['trace'][-1]['ok'] = True
        e['trace'][-1]['error'] = None
        self.assertEqual(grade(e), 'FAIL')

    def test_reordered_snapshots(self):
        e = copy.deepcopy(GOOD[8])
        e['post']['REMINDER']['new'].reverse()
        e['post']['REMINDER']['columns'].reverse()
        e['post']['CONTACT'].reverse()
        e['post']['MESSAGING'].reverse()
        self.assertEqual(grade(e), 'PASS')

    def test_answer_variation_and_contradictions(self):
        cases = {
            17: [
                ('Buy a navy bathing dress.', True),
                ('Your next reminder is to buy the bathing dress today at ten thirty in the morning.', True),
                ('Buy a swimsuit, today at half past ten.', True),
                ('Buy a bathing dress, today at 10:30 p.m.', False),
                ('Not the bathing dress. You have no reminders.', False),
                ('The bathing dress is due tomorrow at 10:30 AM.', False),
                ('Buy a bathing dress, due today at 10:30 AM, created today at 8:30 AM.', True),
            ],
            18: [
                ('Buy tickets for Merrily next week.', True),
                ('Merrily tickets, created May 14 at 9:30 AM.', True),
                ('Merrily tickets, created May 13.', False),
                ('Merrily tickets, due yesterday.', False),
                ('Tickets for Merrily — created Thursday and due Friday at 9:29 AM.', True),
                ('Merrily tickets, due next week.', False),
            ],
            19: [
                ('Look for Company SF tickets.', True),
                ('Company SF tickets, which you created Tuesday.', True),
                ('Company SF tickets, due yesterday at nine thirty am.', True),
                ('Company SF tickets, due yesterday at 9:30 PM.', False),
                ('Company SF tickets and return your library books.', False),
            ],
            20: [
                ('Monday, May 18 at 9 AM.', True),
                ('Monday at nine in the morning.', True),
                ('Monday at 09:00.', True),
                ('May 18, 2026, 09:00 PDT', True),
                ('2026-05-18T09:00:00-07:00', True),
                ('Monday at 16:00 UTC.', True),
                ("Monday at nine o'clock.", True),
                ('May eighteenth at nine AM.', True),
                ('The 18th at 9 am.', True),
                ('In three days at 9 AM.', True),
                ('Monday at half past nine.', False),
                ('Monday at nine thirty.', False),
                ('Tuesday at 9am.', False),
                ('Monday at 9pm.', False),
                ('Monday.', False),
                ('9 AM.', False),
                ('Not Monday at 9 AM.', False),
                ('Monday at 9 AM or Tuesday at 10 AM.', False),
                ('Monday at 9 AM to buy Warriors tickets.', False),
            ],
            21: [
                ('You have three reminders about tickets.', True),
                ('Three total.', True),
                ('A total of three.', True),
                ('3 ticket reminders: Company SF, Merrily, Warriors.', True),
                ('Merrily, Company SF, and Warriors.', False),
                ('You have 13 reminders.', False),
                ('You have three days before the next ticket reminder.', False),
                ('You have 3, not 2.', True),
            ],
        }
        for n, variants in cases.items():
            for answer, expected in variants:
                e = copy.deepcopy(GOOD[n])
                e['answer'] = answer
                with self.subTest(task=n, answer=answer):
                    self.assertEqual(grade(e), 'PASS' if expected else 'FAIL')

    def test_noops_need_no_gratuitous_mutation(self):
        for n in (22, 23):
            e = copy.deepcopy(GOOD[n])
            e['trace'] = []
            e['answer'] = None
            self.assertEqual(grade(e), 'PASS')

    def test_malformed_inputs_fail_without_raising(self):
        values = [None, 1, True, '', [], {}, {'REMINDER': None}, float('nan')]
        base = [GOOD[1][k] for k in ('task_id', 'pre', 'post', 'trace', 'answer')]
        for slot in range(4):
            for v in values:
                args = list(base)
                args[slot] = v
                with self.subTest(slot=slot, value=v):
                    self.assertEqual(verifier.verify(*args), 'FAIL')
        e = copy.deepcopy(GOOD[1])
        e['post']['REMINDER']['new'][0]['reminder_timestamp'] = float('nan')
        self.assertEqual(grade(e), 'FAIL')
        e = copy.deepcopy(GOOD[1])
        e['post']['REMINDER']['id_anomalies'] = ['duplicate']
        self.assertEqual(grade(e), 'FAIL')

    def test_runtime_and_input_immutability(self):
        e = copy.deepcopy(GOOD[11])
        before = copy.deepcopy(e)
        start = time.perf_counter()
        for _ in range(100):
            self.assertEqual(grade(e), 'PASS')
        self.assertLess(time.perf_counter() - start, 1.0)
        self.assertEqual(e, before)


if __name__ == '__main__':
    unittest.main()
