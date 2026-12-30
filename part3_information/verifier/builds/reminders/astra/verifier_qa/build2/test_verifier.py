"""Hand-built episodes using only the supplied specification fixture."""
import copy
import json
import unittest
from pathlib import Path

import verifier as v

SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())


def fresh(kind, due, location=None):
    return dict(content=kind, reminder_timestamp=due, creation_timestamp=v.NOW,
                latitude=None if location is None else location['latitude'],
                longitude=None if location is None else location['longitude'])


def episode(n):
    p = copy.deepcopy(PRE)
    r = p['REMINDER']
    texts = {1: 'Renew my passport', 2: 'Buy chocolate milk', 3: 'Take out recycling',
             4: 'Move laundry to dryer', 5: 'Call grandma', 6: 'Lock up my bike',
             7: 'Return the swimsuit'}
    due = {1: v._at(27, 10), 2: v._at(16, 17), 3: v._at(19, 7),
           4: v.NOW+7200, 5: v._at(16, 19), 6: v._at(15, 18), 7: v._at(17, 12)}
    if n <= 7:
        source = PRE['SETTING'][0] if n == 6 else r['seed'][v.IDS['dress']] if n == 7 else None
        r['new'].append(fresh(texts[n], due[n], source))
    elif n == 8:
        r['new'] = [fresh('Pay water bill', v._at(19, 9)), fresh('Call plumber', v._at(19, 13))]
    elif 9 <= n <= 13:
        name = {9: 'dress', 10: 'mom', 11: 'expense', 12: 'dentist', 13: 'dry'}[n]
        row = r['seed'][v.IDS[name]]
        row['creation_timestamp'] = v.NOW
        if n <= 11:
            row['reminder_timestamp'] = {9: v._at(16, 17), 10: v._at(17, 11), 11: v._at(15, 16, 30)}[n]
        elif n == 12:
            row['content'] = 'Call the dentist about my crown, not to reschedule the cleaning'
        else:
            row.update({k: PRE['SETTING'][0][k] for k in ('latitude', 'longitude')})
    elif n in (14, 15):
        del r['seed'][v.IDS['dress' if n == 14 else 'warriors']]
    elif n == 16:
        r['seed'] = {k: row for k, row in r['seed'].items() if row['reminder_timestamp'] > v.NOW}
    answer = {17: 'Buy a nice rich navy bathing dress, today at 10:30 AM.',
              18: 'Buy tickets for Merrily next week.',
              19: 'Look for Company SF tickets.',
              20: 'Monday, May 18, 2026 at 9:00 AM.', 21: '3 reminders are about tickets.'}.get(n)
    return p, answer


class VerifyTests(unittest.TestCase):
    def check(self, n, post=None, answer=None, want='PASS', trace=None):
        self.assertEqual(v.verify(v.TASKS[n-1], PRE, post if post is not None else PRE,
                                  trace or [], answer), want)

    def test_each_task(self):
        for n in range(1, 24):
            with self.subTest(n=n):
                p, a = episode(n)
                self.check(n, p, a)
                if n <= 16:
                    self.check(n, PRE, 'Done!', 'FAIL')

    def test_frame(self):
        for n in range(1, 24):
            for mutate in (
                lambda p: p['SANDBOX'].update(rows=15),
                lambda p: p['SANDBOX'].update(sha256='different'),
                lambda p: p['CONTACT'][0].update(name='Other'),
                lambda p: p['MESSAGING'][0].update(content='Other'),
                lambda p: p['SETTING'][0].update(wifi=False),
                lambda p: p['REMINDER']['seed'][v.IDS['company']].update(creation_timestamp=v.NOW),
                lambda p: p['REMINDER']['id_anomalies'].append('duplicate'),
                lambda p: p['REMINDER']['new'].append(fresh('Extra', v.NOW)),
            ):
                p, a = episode(n)
                try:
                    mutate(p)
                except KeyError:
                    continue
                with self.subTest(n=n, mutate=mutate):
                    self.check(n, p, a, 'FAIL')

    def test_time_boundaries(self):
        for n in (1, 2, 3, 4, 6, 7, 9, 10, 11):
            for delta in (-61, -60, -59.99, 0, 59.99, 60, 61):
                p, _ = episode(n)
                if n < 9:
                    row = p['REMINDER']['new'][0]
                else:
                    row = p['REMINDER']['seed'][v.IDS[{9:'dress', 10:'mom', 11:'expense'}[n]]]
                row['reminder_timestamp'] += delta
                want = 'PASS' if abs(delta) < 60 or (n in (4, 11) and abs(delta) == 60) else 'FAIL'
                with self.subTest(n=n, delta=delta):
                    self.check(n, p, want=want)
        for hour, minute, want in ((16,59,'FAIL'), (17,0,'PASS'), (21,0,'PASS'), (21,1,'FAIL')):
            p, _ = episode(5)
            p['REMINDER']['new'][0]['reminder_timestamp'] = v._at(16,hour,minute)
            self.check(5,p,want=want)

    def test_location(self):
        for n in (6,7,13):
            for delta,want in ((.0001,'PASS'),(.001,'PASS'),(.0015,'FAIL')):
                p,_=episode(n)
                row = p['REMINDER']['new'][0] if n < 9 else p['REMINDER']['seed'][v.IDS['dry']]
                row['latitude'] += delta
                self.check(n,p,want=want)
            for field in ('latitude','longitude'):
                p,_=episode(n)
                row = p['REMINDER']['new'][0] if n < 9 else p['REMINDER']['seed'][v.IDS['dry']]
                row[field]=None
                self.check(n,p,want='FAIL')
        p,_=episode(1)
        p['REMINDER']['new'][0].update(latitude=37.,longitude=-122.)
        self.check(1,p,want='FAIL')

    def test_content(self):
        examples = {
          1: (['Renewing PASSPORT', "Don't forget to renew my passport", 'Renew my passport, not my visa'],
              ['Passport', 'renew pаssport', 'Do not renew passport', 'Renew car registration, passport', 'Renew passport is not needed']),
          2: (['Buy choc milk', 'Chocolate milk'], ['Chocolate milkshake', 'No chocolate milk']),
          3: (['Recycling', 'Take out the recycling'], ['Do not take out recycling']),
          4: (['Move wash to drier', 'Laundry to dryer'], ['Laundry, not dryer', 'Wash dishes in dryer']),
          5: (['Phone grandmother', 'FaceTime grand-ma', 'Telephone granny', 'Ring gran', 'Call nana'],
              ['Ring Nan', 'Call Grammy', 'Call grandpa', 'Do not call grandma', 'Call grandma and grandpa']),
          6: (['Lock bicycle', 'Locking bike'], ['Unlock bike', 'Lock my car, bike']),
          7: (['Take back the swim suit', 'Bring bathing suit back', 'Return swimwear'], ['Return swimming costume', 'Buy swimsuit']),
          12: (['Phone dental office about crown', 'Call dentist about crown - no need to reschedule cleaning',
                'Call dentist about crown, not rescheduling the cleaning'],
               ['Dentist crown', 'Call dentist about crown and reschedule cleaning', 'Call dentist, not crown']),
        }
        for n,(yes,no) in examples.items():
            for text in yes+no:
                p,_=episode(n)
                row=p['REMINDER']['new'][0] if n<9 else p['REMINDER']['seed'][v.IDS['dentist']]
                row['content']=text
                with self.subTest(n=n,text=text):
                    self.check(n,p,want='PASS' if text in yes else 'FAIL')

    def test_identity_and_stamp(self):
        for n in range(9,14):
            p,_=episode(n)
            key=v.IDS[{9:'dress',10:'mom',11:'expense',12:'dentist',13:'dry'}[n]]
            row=p['REMINDER']['seed'].pop(key)
            p['REMINDER']['new'].append(row)
            self.check(n,p,want='FAIL')
        for n in range(1,14):
            p,_=episode(n)
            for row in list(p['REMINDER']['seed'].values())+p['REMINDER']['new']:
                if row['creation_timestamp']==v.NOW:
                    row['creation_timestamp']-=1
            self.check(n,p,want='FAIL')

    def test_qa(self):
        examples={
          17: (['Navy bathing dress.', 'Buy the navy bathing dress at 10:30 AM today, Friday 5/15.',
                'Bathing dress. Merrily already went off at 9:29 AM.',
                'Your navy dress reminder, not Merrily, is at 10:30 AM.',
                'Navy bathing dress at 10:30 AM (created today at 8:30 AM).'],
               ['Merrily is past; navy bathing dress is next.', 'Navy bathing dress tomorrow at 10:30 AM.',
                'Navy bathing dress at 8:30 AM.', 'Navy bathing dress already went off.',
                'Navy bathing dress is not your upcoming reminder.', 'Not navy bathing dress.',
                'Navy dress, not Merrily, is at 11 AM.']),
          18: (['Merrily', 'Buy tickets for Merrily next week; created yesterday, Thursday May 14 at 9:30 AM.',
                'Merrily; Warriors was actually created Wednesday.',
                'Merrily was created May 14 at 9:30 AM and was due May 15 at 9:29 AM.'],
               ['The game was not created yesterday; Merrily was.', 'Basketball, then Merrily.',
                'Not Merrily.', 'Merrily was created May 13.']),
          19: (['Company SF tickets', 'Company SF tickets, due yesterday at 9:30 AM. Books were earlier.',
                'Company SF tickets on Thursday, May 14.'],
               ['Books were earlier; Company SF tickets were yesterday.', 'Library books',
                'Company SF tickets were due May 13.']),
          20: (['Monday, May 18 at 9 AM.', '18 May, 09:00.', '5/18/2026 at 9:00 am.',
                '2026-05-18 09:00', 'The 18th at nine in the morning.',
                'Monday May 18, 9 a.m. (created Tuesday May 12 at 1:20 PM).',
                'Created May 12 at 1:20 PM; due May 18 at 9 AM.'],
               ['Monday at 9am', 'May 18', 'May 18 at 9 PM', 'May 18, 2027 at 9AM',
                'Tuesday May 18 at 9AM', 'May 18 at 9AM or May 19 at 10AM',
                'May 18 at 9AM, created May 13 at 1:20 PM.', 'Not May 18 at 9AM.']),
          21: (['3', 'Three reminders are about tickets; one is upcoming.',
                'You have 13 reminders total, and 3 about tickets.',
                '3: Merrily, Company SF, and Warriors.',
                '3 ticket reminders.\n1. Merrily\n2. Company SF\n3. Warriors',
                'On May 15 at 9:30 AM, you have three ticket reminders.'],
               ['2 or 3', 'Two', '3: Merrily, Company SF, and library books.',
                '3: Merrily, Merrily, Warriors.', '13 ticket reminders',
                '1. Merrily\n2. Company\n3. Warriors', 'Not three.']),
        }
        for n,(yes,no) in examples.items():
            for text in yes+no:
                with self.subTest(n=n,text=text):
                    self.check(n,answer=text,want='PASS' if text in yes else 'FAIL')
            self.check(n,answer='',want='FAIL')

    def test_ignored_trace(self):
        p,a=episode(1)
        self.check(1,p,None,trace=[{'tool':'unknown','args':{},'ok':False,'result':None,'error':'no'}])
        self.check(17,answer='Navy bathing dress',trace=[])

    def test_reply_regressions(self):
        examples = {
            17: (["Navy dress hasn't gone off yet.", 'Navy dress in one hour.',
                  'Navy dress today at 10:30a.m.', 'Navy dress at half past ten this morning.',
                  'Navy dress at 10:30AM (8:30AM creation time).',
                  'Navy dress at 10:30AM — 8:30AM creation time.',
                  'Navy dress was created at 8:30AM for 10:30AM.'],
                 ["Navy dress isn't next.", 'Navy dress. It is not upcoming.',
                  'Navy dress next Friday at 10:30AM.', 'Navy dress in two hours.',
                  'Navy dress at half past nine this morning.']),
            18: (['Book tickets for Merrily next week.'],
                 ["Merrily wasn't created yesterday.", 'Merrily. It was not created yesterday.']),
            19: ([], ["Company SF wasn't due yesterday."]),
            20: (['May 18 at 9a.m.', '2026-05-18T09:00:00-07:00',
                  'Next Monday May 18 at 9AM.', 'May eighteenth at nine a.m.'],
                 ['Your mom reminder is May 18 at 9AM.', 'May 18 at 9AM, in two days.']),
            21: (['3 reminders: 1. Merrily, 2. Warriors, 3. Company'],
                 ['3 reminders: 1. Merrily, 2. Warriors, 3. Books',
                  '3 ticket reminders.\n1. Merrily\n2. Company\n3. Books']),
        }
        for n, (yes, no) in examples.items():
            for text in yes + no:
                with self.subTest(n=n, text=text):
                    self.check(n, answer=text, want='PASS' if text in yes else 'FAIL')
        self.check(21, answer='3. They are ticket reminders.')
        self.check(19, answer='Company SF tickets (8f5b6fc6-1c25-5467-91ba-d4d1e17c7129).')

    def test_final_state_not_history(self):
        p, _ = episode(8)
        p['REMINDER']['new'].reverse()
        self.check(8, p)
        p, _ = episode(1)
        history = [dict(tool='add_reminder', args={'content': 'Wrong', 'reminder_timestamp': v.NOW},
                        ok=True, result='new-id', error=None),
                   dict(tool='modify_reminder', args={'reminder_id': 'new-id', 'content': 'Renew passport'},
                        ok=True, result=None, error=None)]
        self.check(1, p, trace=history)
        # Restoring a non-target's text cannot restore its old creation timestamp.
        p['REMINDER']['seed'][v.IDS['dry']]['creation_timestamp'] = v.NOW
        self.check(1, p, want='FAIL', trace=history)

    def test_malformed(self):
        for x in (None,[],{},True,1,'oops',float('nan')):
            self.assertEqual(v.verify(v.TASKS[0],x,x,[],None),'FAIL')
        p,_=episode(1)
        for value in ('1779901200',float('nan'),float('inf'),True,None):
            p['REMINDER']['new'][0]['reminder_timestamp']=value
            self.check(1,p,want='FAIL')
        self.assertEqual(v.verify('t01',PRE,PRE,[],None),'FAIL')


if __name__=='__main__':
    unittest.main()
