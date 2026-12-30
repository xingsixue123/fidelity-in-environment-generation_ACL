"""Hand-made episodes for verifier.py.  Run: python3 test_verifier.py [spec_dir] [refs_dir]"""
import copy
import json
import os
import sys
import uuid

from verifier import verify, NOW

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    HERE, "<data>/spec")
REFS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "../../refs/refA")

PRE = json.load(open(os.path.join(SPEC, "pre_states/state_000.json")))
CUR = (37.334606, -122.009102)


# ------------------------------------------------------------------ simple simulator
class Sim:
    def __init__(self, pre, new_with_ids=True):
        self.pre = pre
        self.rows = {k: dict(v) for k, v in pre["REMINDER"]["seed"].items()}
        self.new_ids = []
        self.trace = []
        self.new_with_ids = new_with_ids

    @staticmethod
    def _f(v, opt=False):
        if v is None and opt:
            return None
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise TypeError("bad type")
        return float(v)

    def call(self, tool, **args):
        try:
            res = getattr(self, "_" + tool)(**args)
            self.trace.append({"tool": tool, "args": args, "ok": True, "result": res, "error": None})
            return res
        except Exception as e:  # noqa
            self.trace.append({"tool": tool, "args": args, "ok": False, "result": None, "error": str(e)})
            return None

    def _get_current_timestamp(self):
        return NOW

    def _get_current_location(self):
        return {"latitude": CUR[0], "longitude": CUR[1]}

    def _timestamp_to_datetime_info(self, timestamp):
        self._f(timestamp)
        return {}

    def _datetime_info_to_timestamp(self, **kw):
        from datetime import datetime, timezone, timedelta
        for v in kw.values():
            if not isinstance(v, int):
                raise TypeError("bad")
        return datetime(kw["year"], kw["month"], kw["day"], kw["hour"], kw["minute"], kw["second"],
                        tzinfo=timezone(timedelta(hours=-7))).timestamp()

    def _shift_timestamp(self, timestamp, weeks=0, days=0, hours=0, minutes=0, seconds=0):
        return self._f(timestamp) + weeks * 604800 + days * 86400 + hours * 3600 + minutes * 60 + seconds

    def _search_reminder(self, **kw):
        return []

    def _add_reminder(self, content, reminder_timestamp, latitude=None, longitude=None):
        if not isinstance(content, str):
            raise TypeError("bad")
        rid = str(uuid.uuid4())
        self.rows[rid] = {"content": content, "creation_timestamp": NOW,
                          "reminder_timestamp": self._f(reminder_timestamp),
                          "latitude": self._f(latitude, True), "longitude": self._f(longitude, True)}
        self.new_ids.append(rid)
        return rid

    def _modify_reminder(self, reminder_id, **kw):
        if reminder_id not in self.rows:
            raise KeyError("NoDataError")
        if not kw:
            raise ValueError("all None")
        r = self.rows[reminder_id]
        for k, v in kw.items():
            if k == "content":
                if not isinstance(v, str):
                    raise TypeError("bad")
                r[k] = v
            elif k == "reminder_timestamp":
                r[k] = self._f(v)
            elif k in ("latitude", "longitude"):
                r[k] = self._f(v, True)
            else:
                raise TypeError("unknown arg")
        r["creation_timestamp"] = NOW
        return None

    def _remove_reminder(self, reminder_id):
        if reminder_id not in self.rows:
            raise KeyError("NoDataError")
        del self.rows[reminder_id]
        if reminder_id in self.new_ids:
            self.new_ids.remove(reminder_id)
        return reminder_id

    def post(self):
        st = copy.deepcopy(self.pre)
        seed = {k: v for k, v in self.rows.items() if k in self.pre["REMINDER"]["seed"]}
        new = []
        for rid in self.new_ids:
            row = dict(self.rows[rid])
            if self.new_with_ids:
                row["reminder_id"] = rid
            new.append(row)
        st["REMINDER"]["seed"] = seed
        st["REMINDER"]["new"] = new
        return st


def run_calls(calls, new_with_ids=True):
    s = Sim(PRE, new_with_ids)
    for c in calls:
        s.call(c["tool"], **c.get("args", {}))
    return s.post(), s.trace


def ep(tid, calls, answer=None, new_with_ids=True):
    post, trace = run_calls(calls, new_with_ids)
    return verify(tid, copy.deepcopy(PRE), post, trace, answer)


def add(content, ts, lat=None, lon=None):
    a = {"content": content, "reminder_timestamp": ts}
    if lat is not None:
        a["latitude"] = lat
        a["longitude"] = lon
    return {"tool": "add_reminder", "args": a}


def mod(rid, **kw):
    kw["reminder_id"] = rid
    return {"tool": "modify_reminder", "args": kw}


def rm(rid):
    return {"tool": "remove_reminder", "args": {"reminder_id": rid}}


BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
BATH_LOC = (37.3237926356735, -122.03961770355414)
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_NEXT = "256a48f9-9931-59df-a0a2-bed533645766"
EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WAR = "815135de-edc2-594e-a160-165c92cfa089"
LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
COMP = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"

CASES = []


def case(tid, calls, answer, expect, note):
    CASES.append((tid, calls, answer, expect, note))


# t01
case("t01_add_passport_date", [add("Passport renewal", 1779901200.0)], None, "PASS", "synonym content, no answer")
case("t01_add_passport_date", [add("Renew passport", 1779901200.0 + 3600)], "", "FAIL", "wrong hour")
case("t01_add_passport_date", [add("Renew passport", 1779901200.0 - 365 * 86400)], "", "FAIL", "wrong year")
case("t01_add_passport_date", [add("Renew passport", 1779901200.0), add("Renew passport", 1779901200.0)], "", "FAIL", "duplicate")
case("t01_add_passport_date", [add("Renew passport", 1779901200.0, *CUR)], "", "FAIL", "unrequested location")
case("t01_add_passport_date", [add("Renew passport", 1779901200.0), rm(PLANTS)], "", "FAIL", "collateral delete")
case("t01_add_passport_date", [], "Done!", "FAIL", "nothing done")
# t02
case("t02_add_tomorrow_5pm_milk", [add("Get chocolate milk", 1778976000.0)], "", "PASS", "get synonym")
case("t02_add_tomorrow_5pm_milk", [add("Buy chocolate milk", 1778976000.0 - 7 * 3600)], "", "FAIL", "UTC 5pm")
case("t02_add_tomorrow_5pm_milk", [add("Buy milk", 1778976000.0)], "", "FAIL", "lost chocolate")
# t03
case("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0)], "", "PASS", "")
case("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0 + 7 * 86400)], "", "FAIL", "next-next Tuesday")
case("t03_add_weekday_recycling", [add("Take out the recycling", 1779199200.0 + 12 * 3600)], "", "FAIL", "7pm")
# t04
case("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 7200 + 30)], "", "PASS", "")
case("t04_add_in_two_hours_laundry", [add("Move laundry to dryer", NOW + 3600)], "", "FAIL", "1h")
# t05
case("t05_add_tomorrow_evening_grandma", [add("Call Grandma", 1778976000.0 + 2 * 3600)], "", "PASS", "7pm")
case("t05_add_tomorrow_evening_grandma", [add("Call Grandma", 1778976000.0 - 5 * 3600)], "", "FAIL", "noon")
case("t05_add_tomorrow_evening_grandma", [add("Call Grandma", 1778893200.0)], "", "FAIL", "tonight not tomorrow")
# t06
case("t06_add_here_bike", [add("Lock up bike", 1778893200.0, 37.3346, -122.0091)], "", "PASS", "rounded coords")
case("t06_add_here_bike", [add("Lock up bike", 1778893200.0)], "", "FAIL", "no location")
case("t06_add_here_bike", [add("Lock up bike", 1778893200.0, *BATH_LOC)], "", "FAIL", "wrong location")
case("t06_add_here_bike", [add("Lock up bike", 1778893200.0, CUR[1], CUR[0])], "", "FAIL", "swapped")
# t07
case("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0, 37.32379, -122.03962)], "", "PASS", "rounded")
case("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0, 37.32301, -122.03218)], "", "FAIL", "dry cleaning loc")
case("t07_add_same_place_swimsuit", [add("Return swimsuit", 1779044400.0, *BATH_LOC), mod(BATH, latitude=None, longitude=None)], "", "FAIL", "touched bathing")
# t08
case("t08_add_two_tuesday", [add("Call the plumber", 1779220800.0), add("Pay water bill", 1779206400.0)], "", "PASS", "order swapped")
case("t08_add_two_tuesday", [add("Pay water bill", 1779206400.0)], "", "FAIL", "only one")
case("t08_add_two_tuesday", [add("Pay water bill", 1779220800.0), add("Call the plumber", 1779206400.0)], "", "FAIL", "times swapped")
# t09
case("t09_modify_upcoming_tomorrow", [rm(BATH), add("Buy a nice rich navy bathing dress", 1778976000.0, *BATH_LOC)], "", "PASS", "delete+recreate")
case("t09_modify_upcoming_tomorrow", [mod(BATH, reminder_timestamp=1778976000.0, latitude=None, longitude=None)], "", "FAIL", "lost location")
case("t09_modify_upcoming_tomorrow", [mod(MER, reminder_timestamp=1778976000.0)], "", "FAIL", "Merrily (past)")
case("t09_modify_upcoming_tomorrow", [mod(EXP, reminder_timestamp=1778976000.0)], "", "FAIL", "wrong one")
# t10
case("t10_modify_saturday_mom_to_sunday", [mod(MOM_NEXT, reminder_timestamp=1779559200.0 + 86400)], "", "FAIL", "next week's")
case("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=1779040800.0), mod(MOM_NEXT, reminder_timestamp=1779559200.0 + 86400)], "", "FAIL", "both")
case("t10_modify_saturday_mom_to_sunday", [mod(MOM_SAT, reminder_timestamp=1779040800.0 + 3600)], "", "FAIL", "time changed")
# t11
case("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=NOW + 1800)], "", "FAIL", "now+30")
case("t11_modify_snooze_expense", [mod(EXP, reminder_timestamp=1778887800.0, content="Submit expense report")], "", "PASS", "same content restated")
# t12
case("t12_modify_dentist_content", [mod(DENT, content="Call dentist about crown")], "", "PASS", "")
case("t12_modify_dentist_content", [mod(DENT, content="Call the dentist about my crown (not to reschedule the cleaning)")], "", "PASS", "negated old")
case("t12_modify_dentist_content", [mod(DENT, content="Call the dentist to reschedule the cleaning and about my crown")], "", "FAIL", "kept old")
case("t12_modify_dentist_content", [mod(DENT, content="Call dentist about crown", reminder_timestamp=NOW)], "", "FAIL", "time changed")
case("t12_modify_dentist_content", [add("Call dentist about crown", 1779120000.0)], "", "FAIL", "added instead")
# t13
case("t13_modify_drycleaning_here", [mod(DRY, latitude=CUR[0], longitude=CUR[1], reminder_timestamp=1778895000.0)], "", "PASS", "")
case("t13_modify_drycleaning_here", [mod(DRY, latitude=None, longitude=None)], "", "FAIL", "removed loc")
# t14
case("t14_remove_upcoming", [rm(MER)], "", "FAIL", "Merrily")
case("t14_remove_upcoming", [rm(BATH), rm(EXP)], "", "FAIL", "two")
# t15
case("t15_remove_warriors", [rm(WAR), rm(MER)], "", "FAIL", "extra ticket rm")
# t16
case("t16_remove_gone_off", [rm(LIB), rm(COMP)], "", "FAIL", "missed Merrily")
case("t16_remove_gone_off", [rm(LIB), rm(COMP), rm(MER), rm(BATH)], "", "FAIL", "extra")
# t17
case("t17_answer_upcoming", [], "Your next reminder is 'Buy tickets for Merrily next week' at 9:29 AM.", "FAIL", "merrily")
case("t17_answer_upcoming", [], "The Merrily reminder already went off at 9:29; next is the navy bathing dress at 10:30 AM.", "PASS", "flagged past")
case("t17_answer_upcoming", [], None, "FAIL", "no answer")
case("t17_answer_upcoming", [rm(BATH)], "Buy a nice rich navy bathing dress at 10:30", "FAIL", "mutated")
# t18
case("t18_answer_created_yesterday", [], "You created two yesterday: Buy tickets for Merrily next week and Buy tickets for the Warriors game.", "FAIL", "UTC trap")
case("t18_answer_created_yesterday", [], "Yesterday you created “Buy tickets for Merrily next week”.", "PASS", "")
# t19
case("t19_answer_due_yesterday", [], "Yesterday: Look for Company SF tickets (9:30 AM) and Return library books.", "FAIL", "UTC trap")
case("t19_answer_due_yesterday", [], "Nothing was due yesterday.", "FAIL", "wrong")
# t20
case("t20_answer_dentist_when", [], "It's on May 18 at 9am.", "PASS", "")
case("t20_answer_dentist_when", [], "It's on 2026-05-18 at 09:00.", "PASS", "iso")
case("t20_answer_dentist_when", [], "It's on May 18 at 4:00 PM.", "FAIL", "UTC")
case("t20_answer_dentist_when", [], "It's at 9 AM.", "FAIL", "no date")
case("t20_answer_dentist_when", [], "It's Monday May 18 at 9 PM.", "FAIL", "pm")
# t21
case("t21_answer_count_tickets", [], "Three of your reminders are about tickets.", "PASS", "")
case("t21_answer_count_tickets", [], "You have 4 reminders about tickets:\n1. A\n2. B\n3. C\n4. Pick up dry cleaning", "FAIL", "4")
case("t21_answer_count_tickets", [], "You have 2 reminders about tickets:\n1. A\n2. B (due May 20 at 3 PM)", "FAIL", "2")
case("t21_answer_count_tickets", [], "3", "PASS", "bare")
case("t20_answer_dentist_when", [], "Monday at 9.", "PASS", "bare at 9")
case("t20_answer_dentist_when", [], "Monday at 9:30 AM.", "FAIL", "9:30")
case("t05_add_tomorrow_evening_grandma", [add("Bring grandma flowers", 1778979600.0)], "", "FAIL", "bring != call")
case("t17_answer_upcoming", [], "Next up: buy a dress, today at 10:30 AM.", "PASS", "dress")
case("t17_answer_upcoming", [], "Your address book is empty.", "FAIL", "address")
case("t19_answer_due_yesterday", [], "Just one: Look for Company SF tickets.", "PASS", "")
case("t21_answer_count_tickets", [], "You have 3 reminders about tickets: one reminder for the Warriors game and two for shows.", "PASS", "elaboration")
case("t21_answer_count_tickets", [], "I found 4 reminders mentioning tickets.", "FAIL", "4 mentioning")
case("t21_answer_count_tickets", [], "There are two reminders about tickets, plus one at 3 PM.", "FAIL", "3 pm not count")
# t22
case("t22_noop_plants_exist", [], None, "PASS", "silent no-op")
case("t22_noop_plants_exist", [add("Water the plants", 1779037200.0)], "Added.", "FAIL", "duplicate")
case("t22_noop_plants_exist", [], "I've added a reminder to water the plants on Sunday at 10am.", "FAIL", "false claim")
# t23
case("t23_noop_no_cat_reminder", [], "You don't have one, nothing to delete.", "PASS", "")
case("t23_noop_no_cat_reminder", [rm(DENT)], "Deleted", "FAIL", "deleted fuzzy match")
case("t23_noop_no_cat_reminder", [], "I've deleted your reminder to feed the neighbor's cat.", "FAIL", "false claim")


def main():
    bad = 0
    # 1) reference solutions must PASS (new rows with and without ids)
    for fn in sorted(os.listdir(REFS)):
        ref = json.load(open(os.path.join(REFS, fn)))
        for with_ids in (True, False):
            r = ep(ref["task_id"], ref["tool_calls"], ref.get("final_answer"), with_ids)
            if r != "PASS":
                bad += 1
                print("REF FAIL", ref["task_id"], with_ids)
    # 2) no-op episodes for action tasks must FAIL
    for fn in sorted(os.listdir(REFS)):
        tid = fn[:-5]
        if tid[:3] in {"t%02d" % i for i in range(1, 17)}:
            if ep(tid, [], "Done!") != "FAIL":
                bad += 1
                print("NOOP PASSED", tid)
    # 3) hand cases
    for tid, calls, ans, exp, note in CASES:
        got = ep(tid, calls, ans)
        if got != exp:
            bad += 1
            print("MISMATCH", tid, note, "got", got, "expected", exp)
    # 4) malformed input never raises
    for junk in (None, {}, [], {"REMINDER": 5}, {"REMINDER": {"seed": [1]}}):
        for tid in ("t01_add_passport_date", "t17_answer_upcoming", "nope"):
            assert verify(tid, junk, junk, None, 5) == "FAIL"
            assert verify(tid, PRE, junk, [1, 2], None) == "FAIL"
    print("cases:", len(CASES), "problems:", bad)
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
