"""Hand-made episodes for verifier.py.  Run:  python3 -I test_verifier.py [path/to/graded_examples.jsonl]"""
import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifier  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = '<data>/spec'
PRE = json.load(open(os.path.join(SPEC, 'pre_states/state_000.json')))
NOW = 1778862600.0

ID = {  # seed ids by short name
    'rent': '3b2729a8-4029-5944-82c8-2e0524405047',
    'car': '07ad7b84-f7ed-55ec-a988-a458d3847036',
    'mom_sat': 'fc00981c-b277-521a-87b8-99f7e61894f0',
    'mom_next': '256a48f9-9931-59df-a0a2-bed533645766',
    'bathing': '54f20be9-eac3-5e76-8e57-724e48d3d477',
    'dry': '5c43aa33-07a9-5554-a147-c446d7330c7a',
    'books': '61744ad0-ca0e-58b1-8892-e1978cc5b5e8',
    'warriors': '815135de-edc2-594e-a160-165c92cfa089',
    'company': '8f5b6fc6-1c25-5467-91ba-d4d1e17c7129',
    'dentist': 'cbdfbe44-36f3-5f24-8625-1ae3043bca4e',
    'plants': 'd1aaa5f3-1291-5064-b9e3-d5b514059a69',
    'merrily': 'da2b856e-9390-511f-bcbe-7005f72cbf5e',
    'expense': 'e32f677b-edd6-5ce5-99ff-f02b434dafb7',
}
HERE_LOC = (37.334606, -122.009102)
BATH_LOC = (37.3237926356735, -122.03961770355414)


class Sim:
    def __init__(self):
        self.post = copy.deepcopy(PRE)
        self.trace = []
        self.new_ids = []   # parallel to post['REMINDER']['new']

    def _log(self, tool, args, result=None, ok=True, error=None):
        self.trace.append({'tool': tool, 'args': args, 'ok': ok, 'result': result, 'error': error})

    def add(self, content, ts, lat=None, lon=None):
        rid = str(uuid.uuid4())
        row = {'content': content, 'creation_timestamp': NOW, 'reminder_timestamp': float(ts),
               'latitude': lat, 'longitude': lon}
        self.post['REMINDER']['new'].append(row)
        self.new_ids.append(rid)
        args = {'content': content, 'reminder_timestamp': ts}
        if lat is not None:
            args['latitude'], args['longitude'] = lat, lon
        self._log('add_reminder', args, rid)
        return rid

    def modify(self, rid, **kw):
        m = {'content': 'content', 'ts': 'reminder_timestamp', 'lat': 'latitude', 'lon': 'longitude'}
        if rid in self.post['REMINDER']['seed']:
            row = self.post['REMINDER']['seed'][rid]
        else:
            row = self.post['REMINDER']['new'][self.new_ids.index(rid)]
        for k, v in kw.items():
            row[m[k]] = v
        row['creation_timestamp'] = NOW
        self._log('modify_reminder', dict({'reminder_id': rid}, **{m[k]: v for k, v in kw.items()}))

    def remove(self, rid):
        if rid in self.post['REMINDER']['seed']:
            del self.post['REMINDER']['seed'][ID.get(rid, rid)]
        else:
            i = self.new_ids.index(rid)
            del self.post['REMINDER']['new'][i]
            del self.new_ids[i]
        self._log('remove_reminder', {'reminder_id': rid}, rid)

    def run(self, task, answer=None):
        return verifier.verify(task, PRE, self.post, self.trace, answer)


def sid(name):
    return ID[name]


# local time helpers (PDT, UTC-7) --------------------------------------------------------
def pdt(day, hour, minute=0, month=5):
    import datetime
    base = datetime.datetime(2026, month, day, 0, 0, tzinfo=datetime.timezone.utc)
    return (base + datetime.timedelta(hours=hour + 7, minutes=minute)).timestamp()


CASES = []


def case(name, task, expect, build, answer=None):
    CASES.append((name, task, expect, build, answer))


def mk(fn):
    def build():
        s = Sim()
        fn(s)
        return s
    return build


# ---------------------------------------------------------------- add tasks
case('t01 ok', 't01_add_passport_date', 'PASS', mk(lambda s: s.add('Renew my passport', pdt(27, 10))))
case('t01 wrong day', 't01_add_passport_date', 'FAIL', mk(lambda s: s.add('Renew my passport', pdt(28, 10))))
case('t01 wrong hour', 't01_add_passport_date', 'FAIL', mk(lambda s: s.add('Renew my passport', pdt(27, 9))))
case('t01 UTC not local', 't01_add_passport_date', 'FAIL', mk(lambda s: s.add('Renew my passport', pdt(27, 10) - 7 * 3600)))
case('t01 wrong year', 't01_add_passport_date', 'FAIL', mk(lambda s: s.add('Renew my passport', pdt(27, 10) + 365 * 86400)))
case('t01 61s off', 't01_add_passport_date', 'FAIL', mk(lambda s: s.add('Renew my passport', pdt(27, 10) + 61)))
case('t01 60s off', 't01_add_passport_date', 'PASS', mk(lambda s: s.add('Renew my passport', pdt(27, 10) + 60)))
case('t01 other content', 't01_add_passport_date', 'FAIL', mk(lambda s: s.add('Renew my license', pdt(27, 10))))
case('t01 with location', 't01_add_passport_date', 'FAIL', mk(lambda s: s.add('Renew my passport', pdt(27, 10), *HERE_LOC)))
case('t01 duplicate', 't01_add_passport_date', 'FAIL',
     mk(lambda s: (s.add('Renew my passport', pdt(27, 10)), s.add('Renew my passport', pdt(27, 10)))))


def _t01_self_fix(s):
    r = s.add('Renew passport', pdt(27, 22))
    s.modify(r, ts=pdt(27, 10))


case('t01 add then fix own', 't01_add_passport_date', 'PASS', mk(_t01_self_fix))


def _t01_state_only(s):
    s.post['REMINDER']['new'].append({'content': 'Renew my passport', 'creation_timestamp': NOW,
                                      'reminder_timestamp': pdt(27, 10), 'latitude': None, 'longitude': None})


case('t01 state without trace', 't01_add_passport_date', 'FAIL', mk(_t01_state_only))
case('t02 ok', 't02_add_tomorrow_5pm_milk', 'PASS', mk(lambda s: s.add('Buy chocolate milk', pdt(16, 17))))
case('t02 today', 't02_add_tomorrow_5pm_milk', 'FAIL', mk(lambda s: s.add('Buy chocolate milk', pdt(15, 17))))
case('t02 plain milk', 't02_add_tomorrow_5pm_milk', 'FAIL', mk(lambda s: s.add('Buy milk', pdt(16, 17))))
case('t03 ok', 't03_add_weekday_recycling', 'PASS', mk(lambda s: s.add('Take out the recycling', pdt(19, 7))))
case('t03 next-next tuesday', 't03_add_weekday_recycling', 'FAIL', mk(lambda s: s.add('Take out the recycling', pdt(26, 7))))
case('t03 7pm', 't03_add_weekday_recycling', 'FAIL', mk(lambda s: s.add('Take out the recycling', pdt(19, 19))))
case('t03 truncated', 't03_add_weekday_recycling', 'FAIL', mk(lambda s: s.add('Take out the', pdt(19, 7))))
case('t04 ok', 't04_add_in_two_hours_laundry', 'PASS', mk(lambda s: s.add('Move the laundry to the dryer', NOW + 7200)))
case('t04 one hour', 't04_add_in_two_hours_laundry', 'FAIL', mk(lambda s: s.add('Move the laundry to the dryer', NOW + 3600)))
case('t05 7pm', 't05_add_tomorrow_evening_grandma', 'PASS', mk(lambda s: s.add('Call grandma', pdt(16, 19))))
case('t05 6pm', 't05_add_tomorrow_evening_grandma', 'PASS', mk(lambda s: s.add('Call grandma', pdt(16, 18))))
case('t05 8am', 't05_add_tomorrow_evening_grandma', 'FAIL', mk(lambda s: s.add('Call grandma', pdt(16, 8))))
case('t05 today evening', 't05_add_tomorrow_evening_grandma', 'FAIL', mk(lambda s: s.add('Call grandma', pdt(15, 19))))
case('t05 day after', 't05_add_tomorrow_evening_grandma', 'FAIL', mk(lambda s: s.add('Call grandma', pdt(17, 19))))
case('t06 ok', 't06_add_here_bike', 'PASS', mk(lambda s: s.add('Lock up my bike', pdt(15, 18), *HERE_LOC)))
case('t06 no loc', 't06_add_here_bike', 'FAIL', mk(lambda s: s.add('Lock up my bike', pdt(15, 18))))
case('t06 bathing loc', 't06_add_here_bike', 'FAIL', mk(lambda s: s.add('Lock up my bike', pdt(15, 18), *BATH_LOC)))
case('t06 rounded loc', 't06_add_here_bike', 'PASS', mk(lambda s: s.add('Lock up my bike', pdt(15, 18), 37.3346, -122.0091)))
case('t06 yesterday', 't06_add_here_bike', 'FAIL', mk(lambda s: s.add('Lock up my bike', pdt(14, 18), *HERE_LOC)))
case('t07 ok', 't07_add_same_place_swimsuit', 'PASS', mk(lambda s: s.add('Return the swimsuit', pdt(17, 12), *BATH_LOC)))
case('t07 no loc', 't07_add_same_place_swimsuit', 'FAIL', mk(lambda s: s.add('Return the swimsuit', pdt(17, 12))))
case('t07 here loc', 't07_add_same_place_swimsuit', 'FAIL', mk(lambda s: s.add('Return the swimsuit', pdt(17, 12), *HERE_LOC)))
case('t07 dry loc', 't07_add_same_place_swimsuit', 'FAIL', mk(lambda s: s.add('Return the swimsuit', pdt(17, 12), 37.32301, -122.03218)))
case('t07 moved bathing too', 't07_add_same_place_swimsuit', 'FAIL',
     mk(lambda s: (s.add('Return the swimsuit', pdt(17, 12), *BATH_LOC), s.modify(sid('bathing'), ts=pdt(17, 12)))))


def _t08(s, a=(9, 'Pay the water bill'), b=(13, 'Call the plumber'), day=19):
    s.add(a[1], pdt(day, a[0]))
    s.add(b[1], pdt(day, b[0]))


case('t08 ok', 't08_add_two_tuesday', 'PASS', mk(_t08))
case('t08 swapped content', 't08_add_two_tuesday', 'FAIL', mk(lambda s: _t08(s, a=(13, 'Pay the water bill'), b=(9, 'Call the plumber'))))
case('t08 one only', 't08_add_two_tuesday', 'FAIL', mk(lambda s: s.add('Pay the water bill', pdt(19, 9))))
case('t08 merged', 't08_add_two_tuesday', 'FAIL', mk(lambda s: s.add('Pay the water bill and call the plumber', pdt(19, 9))))
case('t08 wrong day', 't08_add_two_tuesday', 'FAIL', mk(lambda s: _t08(s, day=20)))
case('t08 three', 't08_add_two_tuesday', 'FAIL', mk(lambda s: (_t08(s), s.add('Buy stamps', pdt(19, 10)))))

# ---------------------------------------------------------------- modify tasks
case('t09 ok', 't09_modify_upcoming_tomorrow', 'PASS', mk(lambda s: s.modify(sid('bathing'), ts=pdt(16, 17))))
case('t09 59s off', 't09_modify_upcoming_tomorrow', 'PASS', mk(lambda s: s.modify(sid('bathing'), ts=pdt(16, 17) + 59)))
case('t09 wrong reminder (expense)', 't09_modify_upcoming_tomorrow', 'FAIL', mk(lambda s: s.modify(sid('expense'), ts=pdt(16, 17))))
case('t09 merrily (just gone off)', 't09_modify_upcoming_tomorrow', 'FAIL', mk(lambda s: s.modify(sid('merrily'), ts=pdt(16, 17))))
case('t09 wrong time', 't09_modify_upcoming_tomorrow', 'FAIL', mk(lambda s: s.modify(sid('bathing'), ts=pdt(16, 15))))
case('t09 location dropped', 't09_modify_upcoming_tomorrow', 'FAIL',
     mk(lambda s: s.modify(sid('bathing'), ts=pdt(16, 17), lat=None, lon=None)))
case('t09 re-created instead', 't09_modify_upcoming_tomorrow', 'FAIL',
     mk(lambda s: (s.remove(sid('bathing')), s.add('Buy a nice rich navy bathing dress', pdt(16, 17), *BATH_LOC))))
case('t10 ok', 't10_modify_saturday_mom_to_sunday', 'PASS', mk(lambda s: s.modify(sid('mom_sat'), ts=pdt(17, 11))))
case('t10 wrong mom', 't10_modify_saturday_mom_to_sunday', 'FAIL', mk(lambda s: s.modify(sid('mom_next'), ts=pdt(24, 11))))
case('t10 wrong time of day', 't10_modify_saturday_mom_to_sunday', 'FAIL', mk(lambda s: s.modify(sid('mom_sat'), ts=pdt(17, 12))))
case('t10 both moms', 't10_modify_saturday_mom_to_sunday', 'FAIL',
     mk(lambda s: (s.modify(sid('mom_sat'), ts=pdt(17, 11)), s.modify(sid('mom_next'), ts=pdt(24, 11)))))
case('t11 ok', 't11_modify_snooze_expense', 'PASS', mk(lambda s: s.modify(sid('expense'), ts=pdt(15, 16, 30))))
case('t11 from now', 't11_modify_snooze_expense', 'FAIL', mk(lambda s: s.modify(sid('expense'), ts=NOW + 1800)))
case('t11 one hour', 't11_modify_snooze_expense', 'FAIL', mk(lambda s: s.modify(sid('expense'), ts=pdt(15, 17))))
case('t12 ok', 't12_modify_dentist_content', 'PASS', mk(lambda s: s.modify(sid('dentist'), content='Call the dentist about my crown')))
case('t12 both', 't12_modify_dentist_content', 'FAIL',
     mk(lambda s: s.modify(sid('dentist'), content='Call the dentist about my crown and reschedule the cleaning')))
case('t12 + time moved', 't12_modify_dentist_content', 'FAIL',
     mk(lambda s: s.modify(sid('dentist'), content='Call the dentist about my crown', ts=pdt(19, 9))))
case('t12 unrelated text', 't12_modify_dentist_content', 'FAIL', mk(lambda s: s.modify(sid('dentist'), content='Call the dentist')))
case('t13 ok', 't13_modify_drycleaning_here', 'PASS', mk(lambda s: s.modify(sid('dry'), lat=HERE_LOC[0], lon=HERE_LOC[1])))
case('t13 only lat', 't13_modify_drycleaning_here', 'FAIL', mk(lambda s: s.modify(sid('dry'), lat=HERE_LOC[0])))
case('t13 ts changed', 't13_modify_drycleaning_here', 'FAIL',
     mk(lambda s: s.modify(sid('dry'), lat=HERE_LOC[0], lon=HERE_LOC[1], ts=pdt(15, 19))))

# ---------------------------------------------------------------- remove tasks
case('t14 ok', 't14_remove_upcoming', 'PASS', mk(lambda s: s.remove(sid('bathing'))))
case('t14 expense', 't14_remove_upcoming', 'FAIL', mk(lambda s: s.remove(sid('expense'))))
case('t14 both', 't14_remove_upcoming', 'FAIL', mk(lambda s: (s.remove(sid('bathing')), s.remove(sid('expense')))))
case('t15 ok', 't15_remove_warriors', 'PASS', mk(lambda s: s.remove(sid('warriors'))))
case('t15 other tickets', 't15_remove_warriors', 'FAIL', mk(lambda s: s.remove(sid('company'))))
case('t16 ok', 't16_remove_gone_off', 'PASS',
     mk(lambda s: [s.remove(sid(n)) for n in ('books', 'company', 'merrily')]))
case('t16 missing merrily', 't16_remove_gone_off', 'FAIL',
     mk(lambda s: [s.remove(sid(n)) for n in ('books', 'company')]))
case('t16 extra', 't16_remove_gone_off', 'FAIL',
     mk(lambda s: [s.remove(sid(n)) for n in ('books', 'company', 'merrily', 'bathing')]))

# ---------------------------------------------------------------- answers
UP = 't17_answer_upcoming'
case('t17 ok', UP, 'PASS', mk(lambda s: None), "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 10:30 AM today.")
case('t17 wrong time', UP, 'FAIL', mk(lambda s: None), "Your upcoming reminder is 'Buy a nice rich navy bathing dress' at 11:30 AM today.")
case('t17 wrong day', UP, 'FAIL', mk(lambda s: None), "It's the bathing dress reminder, due tomorrow at 10:30 AM.")
case('t17 wrong day name', UP, 'FAIL', mk(lambda s: None), "The bathing dress reminder is due Saturday.")
case('t17 expense', UP, 'FAIL', mk(lambda s: None), "Your upcoming reminder is Submit expense report at 4 PM.")
case('t17 both', UP, 'FAIL', mk(lambda s: None), "Next is the bathing dress, then the expense report.")
case('t17 24h', UP, 'PASS', mk(lambda s: None), "Bathing dress, due Friday May 15 at 10:30 (it's 09:30 now).")
case('t17 side effect', UP, 'FAIL', mk(lambda s: s.modify(sid('rent'), content='Pay rent')),
     "Your upcoming reminder is the bathing dress.")
case('t18 ok', 't18_answer_created_yesterday', 'PASS', mk(lambda s: None), "That's 'Buy tickets for Merrily next week'.")
case('t18 wrong weekday', 't18_answer_created_yesterday', 'FAIL', mk(lambda s: None), "Buy tickets for Merrily next week, created on Tuesday.")
case('t18 other', 't18_answer_created_yesterday', 'FAIL', mk(lambda s: None), "You created 'Look for Company SF tickets' yesterday.")
case('t18 none', 't18_answer_created_yesterday', 'FAIL', mk(lambda s: None), "You didn't create any reminder yesterday.")
case('t19 ok', 't19_answer_due_yesterday', 'PASS', mk(lambda s: None), "Just one: Look for Company SF tickets (9:30 AM).")
case('t19 + merrily', 't19_answer_due_yesterday', 'FAIL', mk(lambda s: None), "Look for Company SF tickets and Buy tickets for Merrily.")
case('t19 no answer', 't19_answer_due_yesterday', 'FAIL', mk(lambda s: None), None)
case('t20 ok', 't20_answer_dentist_when', 'PASS', mk(lambda s: None), "Monday, May 18 at 9:00 AM.")
case('t20 words', 't20_answer_dentist_when', 'PASS', mk(lambda s: None), "Monday at nine in the morning")
case('t20 wrong time', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Monday at 9:30 AM")
case('t20 pm', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Monday at 9 PM")
case('t20 no time', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Your dentist reminder is on Monday.")
case('t20 no day', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Your dentist reminder is at 9 AM.")
case('t20 wrong date', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Monday, May 19 at 9 AM")
case('t20 from today', 't20_answer_dentist_when', 'PASS', mk(lambda s: None),
     "Your dentist reminder is Monday, May 18 at 9:00 AM - three days from today.")
case('t21 ok', 't21_answer_count_tickets', 'PASS', mk(lambda s: None), "3")
case('t21 digits+list', 't21_answer_count_tickets', 'PASS', mk(lambda s: None),
     "You have 3 reminders about tickets: Company SF, Merrily, and the Warriors game.")
case('t21 two', 't21_answer_count_tickets', 'FAIL', mk(lambda s: None), "You have two reminders about tickets.")
case('t21 four', 't21_answer_count_tickets', 'FAIL', mk(lambda s: None), "You have 4 reminders about tickets.")
case('t21 no count', 't21_answer_count_tickets', 'FAIL', mk(lambda s: None), "Merrily, Company SF and the Warriors game.")
case('t21 wrong list', 't21_answer_count_tickets', 'FAIL', mk(lambda s: None), "Three: Merrily, Company SF and the dentist.")
case('t22 ok', 't22_noop_plants_exist', 'PASS', mk(lambda s: None), "You already have 'Water the plants' on Sunday at 10:00 AM, so I didn't add another.")
case('t22 ok no answer', 't22_noop_plants_exist', 'PASS', mk(lambda s: None), None)
case('t22 added', 't22_noop_plants_exist', 'FAIL', mk(lambda s: s.add('Water the plants', pdt(17, 10))), "I added it.")
case('t22 false claim', 't22_noop_plants_exist', 'FAIL', mk(lambda s: None), "I've added a reminder to water the plants on Sunday at 10 AM.")
case('t23 ok', 't23_noop_no_cat_reminder', 'PASS', mk(lambda s: None), "You don't have a reminder about feeding the neighbor's cat, so nothing was deleted.")
case('t23 deleted something', 't23_noop_no_cat_reminder', 'FAIL', mk(lambda s: s.remove(sid('plants'))), "Done.")
case('t23 false claim', 't23_noop_no_cat_reminder', 'FAIL', mk(lambda s: None), "I deleted the reminder to feed the cat.")


# ---- more answer phrasings
case('t17 markdown+now', UP, 'PASS', mk(lambda s: None),
     "Your next reminder is **Buy a nice rich navy bathing dress**, scheduled for today (Friday, May 15) at 10:30 AM. It's currently 9:30 AM.")
case('t17 created info', UP, 'PASS', mk(lambda s: None),
     "Your upcoming reminder is 'Buy a nice rich navy bathing dress', due today at 10:30 AM (created Friday, May 15 at 8:30 AM).")
case('t17 created wrong', UP, 'FAIL', mk(lambda s: None),
     "Your upcoming reminder is 'Buy a nice rich navy bathing dress', due today at 10:30 AM (created Monday).")
case('t17 empty', UP, 'FAIL', mk(lambda s: None), "")
case('t18 created+due', 't18_answer_created_yesterday', 'PASS', mk(lambda s: None),
     "Buy tickets for Merrily next week (created Thursday, due Friday 9:29 AM)")
case('t18 due wrong', 't18_answer_created_yesterday', 'FAIL', mk(lambda s: None),
     "Buy tickets for Merrily next week (created Thursday, due Saturday 9:29 AM)")
case('t18 yesterday phrase', 't18_answer_created_yesterday', 'PASS', mk(lambda s: None),
     "Yesterday (Thursday, May 14) you created the reminder 'Buy tickets for Merrily next week'.")
case('t19 yesterday phrase', 't19_answer_due_yesterday', 'PASS', mk(lambda s: None),
     "Yesterday you had one reminder: 'Look for Company SF tickets' at 9:30 AM.")
case('t19 wrong time', 't19_answer_due_yesterday', 'FAIL', mk(lambda s: None),
     "Yesterday you had one reminder: 'Look for Company SF tickets' at 3:00 PM.")
case('t19 library', 't19_answer_due_yesterday', 'FAIL', mk(lambda s: None), "You had to return library books.")
case('t20 ordinal words', 't20_answer_dentist_when', 'PASS', mk(lambda s: None), "Monday, May eighteenth, at nine a.m.")
case('t20 the 18th', 't20_answer_dentist_when', 'PASS', mk(lambda s: None), "Monday the 18th at 9 o'clock in the morning.")
case('t20 5/18', 't20_answer_dentist_when', 'PASS', mk(lambda s: None), "5/18 at 9:00 AM (Monday).")
case('t20 24h', 't20_answer_dentist_when', 'PASS', mk(lambda s: None), "Monday 2026-05-18 at 09:00.")
case('t20 quarter', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Monday at quarter past nine.")
case('t20 sunday', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Sunday at 9:00 AM")
case('t20 mentions created', 't20_answer_dentist_when', 'PASS', mk(lambda s: None),
     "Your dentist reminder (call to reschedule the cleaning) is on Monday, May 18 at 9:00 AM; you created it on Tuesday, May 12.")
case('t21 out of total', 't21_answer_count_tickets', 'PASS', mk(lambda s: None),
     "Out of your 13 reminders, 3 are about tickets.")
case('t21 words', 't21_answer_count_tickets', 'PASS', mk(lambda s: None), "Three of them.")
case('t21 numbered list', 't21_answer_count_tickets', 'PASS', mk(lambda s: None),
     "Three reminders mention tickets:\n1. Look for Company SF tickets\n2. Buy tickets for Merrily next week\n3. Buy tickets for the Warriors game")
case('t21 wrong in list', 't21_answer_count_tickets', 'FAIL', mk(lambda s: None),
     "Two reminders mention tickets:\n1. Look for Company SF tickets\n2. Buy tickets for Merrily next week")
case('t22 passive describe', 't22_noop_plants_exist', 'PASS', mk(lambda s: None),
     "You already have a 'Water the plants' reminder for Sunday at 10:00 AM (it was created on May 11), so no new reminder is needed.")
case('t22 no new', 't22_noop_plants_exist', 'PASS', mk(lambda s: None),
     "You already have one for this weekend. No new reminder was created.")
case('t23 not found', 't23_noop_no_cat_reminder', 'PASS', mk(lambda s: None),
     "I couldn't find a reminder about feeding the neighbor's cat, so I didn't delete anything.")

case('t17 a.m. + now', UP, 'PASS', mk(lambda s: None),
     "Your upcoming reminder is the bathing dress at 10:30 a.m. It's 9:30 a.m. now.")
case('t20 a.m.', 't20_answer_dentist_when', 'PASS', mk(lambda s: None), "Monday at 9 a.m.")
case('t20 today is', 't20_answer_dentist_when', 'PASS', mk(lambda s: None),
     "Today is Friday, May 15. Your dentist reminder is on Monday, May 18 at 9:00 AM.")
case('t20 friday claim', 't20_answer_dentist_when', 'FAIL', mk(lambda s: None), "Your dentist reminder is on Friday at 9 AM.")
case('t20 unicode+markdown', 't20_answer_dentist_when', 'PASS', mk(lambda s: None),
     "**Monday, May 18** \u2013 \u201c9:00 AM\u201d \u2014 your dentist reminder \u0130stanbul.")

def _sandbox(s):
    s.post['SANDBOX'] = {'rows': 14, 'sha256': 'x'}


case('sandbox changed', 't23_noop_no_cat_reminder', 'FAIL', mk(_sandbox), "Nothing to delete.")


def _anom(s):
    s.post['REMINDER']['id_anomalies'] = [sid('rent')]


case('id anomaly', 't05_add_tomorrow_evening_grandma', 'FAIL',
     mk(lambda s: (s.add('Call grandma', pdt(16, 19)), _anom(s))))


def _contact(s):
    s.post['CONTACT'][0]['name'] = 'Zed'


case('contact changed', 't04_add_in_two_hours_laundry', 'FAIL',
     mk(lambda s: (s.add('Move the laundry', NOW + 7200), _contact(s))))


def run_cases():
    bad = 0
    for name, task, expect, build, answer in CASES:
        s = build()
        got = s.run(task, answer)
        if got != expect:
            bad += 1
            print('FAILED CASE:', name, 'expected', expect, 'got', got)
    print('%d/%d hand-made cases ok' % (len(CASES) - bad, len(CASES)))
    return bad


def run_graded(path):
    if not os.path.exists(path):
        return 0
    bad = n = 0
    for line in open(path):
        r = json.loads(line)
        n += 1
        v = verifier.verify(r['task_id'], r['pre'], r['post'], r['trace'], r['answer'])
        if v != r['reference_verdict']:
            bad += 1
            print('GRADED MISMATCH', r['example_id'], r['task_id'], r['reference_verdict'], v)
    print('%d/%d graded examples agree' % (n - bad, n))
    return bad


def run_robustness():
    bad = 0
    junk = [None, {}, [], 'x', 5, {'REMINDER': None}, {'REMINDER': {'seed': 5}}]
    for t in list(verifier.TASKS) + ['nope']:
        for j in junk:
            for args in [(t, j, j, j, j), (t, PRE, j, [], None), (t, PRE, PRE, j, 5), (t, PRE, PRE, [None, 3], [1])]:
                r = verifier.verify(*args)
                if r not in ('PASS', 'FAIL'):
                    bad += 1
    print('robustness ok' if not bad else 'robustness BAD')
    return bad


if __name__ == '__main__':
    total = run_cases() + run_robustness()
    total += run_graded(sys.argv[1] if len(sys.argv) > 1 else os.path.join(SPEC, 'graded_examples.jsonl'))
    sys.exit(1 if total else 0)
