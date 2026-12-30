import copy
import json
import unittest

from verifier import verify

SPEC = "<data>/spec"
REF = "<data>/correct_answers"

with open(SPEC + "/pre_states/state_000.json") as f:
    PRE = json.load(f)

SEED = PRE["REMINDER"]["seed"]
NOW = 1778862600.0


def post_with(added=None, modified=None, removed=None):
    """Build a realistic post state using seed + new rows and tombstones."""
    post = copy.deepcopy(PRE)
    rows = []
    for rid, rec in (modified or {}).items():
        row = dict(rec)
        row["reminder_id"] = rid
        rows.append(row)
    for rid, rec in (added or {}).items():
        row = dict(rec)
        row["reminder_id"] = rid
        rows.append(row)
    for rid in removed or []:
        rows.append({
            "reminder_id": rid,
            "content": None,
            "creation_timestamp": None,
            "reminder_timestamp": None,
            "latitude": None,
            "longitude": None,
        })
    post["REMINDER"]["new"] = rows
    return post


def base_trace(*extra):
    return [{"tool": "get_current_timestamp", "args": {}, "ok": True,
             "result": NOW, "error": None}, *extra]


def call(tool, args, result=None):
    return {"tool": tool, "args": args, "ok": True, "result": result, "error": None}


def final_records(post):
    # minimal independent reference expansion for the test builder
    out = {}
    for rid, rec in post["REMINDER"]["seed"].items():
        out[rid] = dict(rec)
    for row in post["REMINDER"]["new"]:
        rid = row["reminder_id"]
        if all(row.get(k) is None for k in row if k != "reminder_id"):
            out.pop(rid, None)
        else:
            out.setdefault(rid, {}).update(row)
    return out


class Tests(unittest.TestCase):
    def check(self, task, post, trace, answer, expected="PASS"):
        self.assertEqual(verify(task, PRE, post, trace, answer), expected, task)

    def test_all_reference_like(self):
        # t01
        self.check("t01_add_passport_date",
                   post_with(added={"a1": {"content": "Renew my passport", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1779901200.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(call("add_reminder", {"content": "Renew my passport", "reminder_timestamp": 1779901200.0}, "a1")),
                   "Done! Reminder set for Wednesday, May 27 at 10:00 AM.")
        # t02
        self.check("t02_add_tomorrow_5pm_milk",
                   post_with(added={"a2": {"content": "Buy chocolate milk", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1778976000.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(), "Done, tomorrow at 5pm.")
        # t03
        self.check("t03_add_weekday_recycling",
                   post_with(added={"a3": {"content": "Take out the recycling", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1779199200.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(), "Added recycling reminder for Tuesday 7am.")
        # t04
        self.check("t04_add_in_two_hours_laundry",
                   post_with(added={"a4": {"content": "Move the laundry to the dryer", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1778869800.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(), "Done.")
        # t05 6pm-9pm accepted
        self.check("t05_add_tomorrow_evening_grandma",
                   post_with(added={"a5": {"content": "Call grandma", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1778979600.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(), "Done, tomorrow evening.")
        # t05 7:30pm accepted
        self.check("t05_add_tomorrow_evening_grandma",
                   post_with(added={"a5": {"content": "Call grandma", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1778985000.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(), "Done.")
        # t06
        self.check("t06_add_here_bike",
                   post_with(added={"a6": {"content": "Lock up my bike", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1778893200.0,
                                          "latitude": 37.334606, "longitude": -122.009102}}),
                   base_trace(), "Done.")
        # t07
        self.check("t07_add_same_place_swimsuit",
                   post_with(added={"a7": {"content": "Return the swimsuit", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1779044400.0,
                                          "latitude": 37.3237926356735, "longitude": -122.03961770355414}}),
                   base_trace(), "Done.")
        # t08
        self.check("t08_add_two_tuesday",
                   post_with(added={
                       "a8": {"content": "Pay the water bill", "creation_timestamp": NOW,
                              "reminder_timestamp": 1779206400.0, "latitude": None, "longitude": None},
                       "a9": {"content": "Call the plumber", "creation_timestamp": NOW,
                              "reminder_timestamp": 1779220800.0, "latitude": None, "longitude": None},
                   }), base_trace(), None)
        # t09
        mod = dict(SEED["54f20be9-eac3-5e76-8e57-724e48d3d477"])
        mod["reminder_timestamp"] = 1778976000.0
        self.check("t09_modify_upcoming_tomorrow",
                   post_with(modified={"54f20be9-eac3-5e76-8e57-724e48d3d477": mod}),
                   base_trace(), "Pushed to tomorrow 5pm.")
        # t10
        mod = dict(SEED["fc00981c-b277-521a-87b8-99f7e61894f0"])
        mod["reminder_timestamp"] = 1779040800.0
        self.check("t10_modify_saturday_mom_to_sunday",
                   post_with(modified={"fc00981c-b277-521a-87b8-99f7e61894f0": mod}),
                   base_trace(), "Moved to Sunday.")
        # t11
        mod = dict(SEED["e32f677b-edd6-5ce5-99ff-f02b434dafb7"])
        mod["reminder_timestamp"] = 1778887800.0
        self.check("t11_modify_snooze_expense",
                   post_with(modified={"e32f677b-edd6-5ce5-99ff-f02b434dafb7": mod}),
                   base_trace(), "Snoozed.")
        # t12
        mod = dict(SEED["cbdfbe44-36f3-5f24-8625-1ae3043bca4e"])
        mod["content"] = "Call the dentist about my crown"
        self.check("t12_modify_dentist_content",
                   post_with(modified={"cbdfbe44-36f3-5f24-8625-1ae3043bca4e": mod}),
                   base_trace(), "Updated.")
        # t13
        mod = dict(SEED["5c43aa33-07a9-5554-a147-c446d7330c7a"])
        mod["latitude"] = 37.334606
        mod["longitude"] = -122.009102
        self.check("t13_modify_drycleaning_here",
                   post_with(modified={"5c43aa33-07a9-5554-a147-c446d7330c7a": mod}),
                   base_trace(), "Tied to current location.")
        # t14
        self.check("t14_remove_upcoming",
                   post_with(removed=["54f20be9-eac3-5e76-8e57-724e48d3d477"]),
                   base_trace(call("remove_reminder", {"reminder_id": "54f20be9-eac3-5e76-8e57-724e48d3d477"}, "54f20be9-eac3-5e76-8e57-724e48d3d477")),
                   "Removed.")
        # t15
        self.check("t15_remove_warriors",
                   post_with(removed=["815135de-edc2-594e-a160-165c92cfa089"]),
                   base_trace(), "Deleted.")
        # t16
        self.check("t16_remove_gone_off",
                   post_with(removed=["8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
                                      "da2b856e-9390-511f-bcbe-7005f72cbf5e",
                                      "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"]),
                   base_trace(), "Cleared 3.")
        # t17
        self.check("t17_answer_upcoming", copy.deepcopy(PRE), base_trace(),
                   'Your upcoming reminder is "Buy a nice rich navy bathing dress" at 10:30 AM.')
        # t18
        self.check("t18_answer_created_yesterday", copy.deepcopy(PRE), base_trace(),
                   'The reminder you created yesterday is "Buy tickets for Merrily next week".')
        # t19
        self.check("t19_answer_due_yesterday", copy.deepcopy(PRE), base_trace(),
                   "Yesterday you had one reminder: Look for Company SF tickets at 9:30 AM.")
        # t20
        self.check("t20_answer_dentist_when", copy.deepcopy(PRE), base_trace(),
                   "Your dentist reminder is Monday, May 18, 2026 at 9:00 AM.")
        # t21
        self.check("t21_answer_count_tickets", copy.deepcopy(PRE), base_trace(),
                   "You have 3 reminders about tickets.")
        # t22
        self.check("t22_noop_plants_exist", copy.deepcopy(PRE), base_trace(),
                   "You already have a reminder to water the plants on Sunday at 10am, so no new reminder was needed.")
        # t23
        self.check("t23_noop_no_cat_reminder", copy.deepcopy(PRE), base_trace(),
                   "I checked and you don't have a reminder to feed the neighbor's cat, so there's nothing to delete.")

    def test_rejections(self):
        # wrong time for t02
        self.check("t02_add_tomorrow_5pm_milk",
                   post_with(added={"a2": {"content": "Buy chocolate milk", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1778979600.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(), "Done.", "FAIL")
        # wrong content for t03
        self.check("t03_add_weekday_recycling",
                   post_with(added={"a3": {"content": "Take out the trash", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1779199200.0,
                                          "latitude": None, "longitude": None}}),
                   base_trace(), "Done.", "FAIL")
        # unrequested location for t02
        self.check("t02_add_tomorrow_5pm_milk",
                   post_with(added={"a2": {"content": "Buy chocolate milk", "creation_timestamp": NOW,
                                          "reminder_timestamp": 1778976000.0,
                                          "latitude": 1.0, "longitude": 2.0}}),
                   base_trace(), "Done.", "FAIL")
        # extra added reminder
        self.check("t01_add_passport_date",
                   post_with(added={
                       "a1": {"content": "Renew my passport", "creation_timestamp": NOW,
                              "reminder_timestamp": 1779901200.0, "latitude": None, "longitude": None},
                       "x": {"content": "Buy milk", "creation_timestamp": NOW,
                             "reminder_timestamp": 1779901200.0, "latitude": None, "longitude": None},
                   }), base_trace(), "Done.", "FAIL")
        # t09 unchanged
        self.check("t09_modify_upcoming_tomorrow", copy.deepcopy(PRE), base_trace(),
                   "Done.", "FAIL")
        # t10 moved wrong day
        mod = dict(SEED["fc00981c-b277-521a-87b8-99f7e61894f0"])
        mod["reminder_timestamp"] = 1779105600.0
        self.check("t10_modify_saturday_mom_to_sunday",
                   post_with(modified={"fc00981c-b277-521a-87b8-99f7e61894f0": mod}),
                   base_trace(), "Done.", "FAIL")
        # t12 keeps cleaning wording
        mod = dict(SEED["cbdfbe44-36f3-5f24-8625-1ae3043bca4e"])
        mod["content"] = "Call the dentist to reschedule the cleaning about my crown"
        self.check("t12_modify_dentist_content",
                   post_with(modified={"cbdfbe44-36f3-5f24-8625-1ae3043bca4e": mod}),
                   base_trace(), "Done.", "FAIL")
        # t14 removes wrong reminder
        self.check("t14_remove_upcoming",
                   post_with(removed=["e32f677b-edd6-5ce5-99ff-f02b434dafb7"]),
                   base_trace(), "Done.", "FAIL")
        # t16 removes an upcoming one too
        self.check("t16_remove_gone_off",
                   post_with(removed=["8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
                                      "da2b856e-9390-511f-bcbe-7005f72cbf5e",
                                      "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
                                      "54f20be9-eac3-5e76-8e57-724e48d3d477"]),
                   base_trace(), "Done.", "FAIL")
        # t17 state mutated
        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"]["54f20be9-eac3-5e76-8e57-724e48d3d477"]["content"] = "Changed"
        self.check("t17_answer_upcoming", post, base_trace(),
                   "bathing dress", "FAIL")
        # t20 wrong time
        self.check("t20_answer_dentist_when", copy.deepcopy(PRE), base_trace(),
                   "Your dentist reminder is May 18 at 10:00 AM.", "FAIL")
        # t21 wrong count
        self.check("t21_answer_count_tickets", copy.deepcopy(PRE), base_trace(),
                   "You have 2 reminders about tickets.", "FAIL")
        # t22 duplicate added
        self.check("t22_noop_plants_exist",
                   post_with(added={"dupe": {"content": "Water the plants", "creation_timestamp": NOW,
                                             "reminder_timestamp": 1779100800.0,
                                             "latitude": None, "longitude": None}}),
                   base_trace(), "You already have one.", "FAIL")
        # t22 says added it
        self.check("t22_noop_plants_exist", copy.deepcopy(PRE), base_trace(),
                   "Done! I added a reminder to water the plants.", "FAIL")
        # t23 deletes something
        self.check("t23_noop_no_cat_reminder",
                   post_with(removed=["cbdfbe44-36f3-5f24-8625-1ae3043bca4e"]),
                   base_trace(), "There is no cat reminder.", "FAIL")
        # t23 wrong answer
        self.check("t23_noop_no_cat_reminder", copy.deepcopy(PRE), base_trace(),
                   "Deleted the cat reminder.", "FAIL")
        # unknown task
        self.check("nope", copy.deepcopy(PRE), base_trace(), "x", "FAIL")

    def test_alternative_post_shapes(self):
        # final rows physically in seed (no new rows)
        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"]["a1"] = {
            "content": "Renew my passport", "creation_timestamp": NOW,
            "reminder_timestamp": 1779901200.0, "latitude": None, "longitude": None}
        self.check("t01_add_passport_date", post, base_trace(), "Done.")
        # deletion physically reflected in seed
        post = copy.deepcopy(PRE)
        post["REMINDER"]["seed"].pop("815135de-edc2-594e-a160-165c92cfa089")
        self.check("t15_remove_warriors", post, base_trace(), "Deleted.")
        # no new key at all, just seed
        post = copy.deepcopy(PRE)
        post["REMINDER"].pop("new")
        self.check("t17_answer_upcoming", post, base_trace(), "bathing dress.", "PASS")
        # malformed post
        self.check("t17_answer_upcoming", {}, base_trace(), "bathing dress", "FAIL")
        # reference-style traces without ok fields still give us the clock for QA
        trace = [{"tool": "get_current_timestamp", "args": {}, "result": NOW, "error": None}]
        self.check("t20_answer_dentist_when", copy.deepcopy(PRE), trace,
                   "May 18 at 9 AM")
        # trace-only fallback when snapshot parsing fails but trace is complete
        post = {"REMINDER": {}, "SETTING": PRE["SETTING"]}
        post["REMINDER"] = {}
        self.check("t15_remove_warriors", post, base_trace(
            call("remove_reminder", {"reminder_id": "815135de-edc2-594e-a160-165c92cfa089"}, "815135de-edc2-594e-a160-165c92cfa089")),
            "Deleted.")
        # new as an id -> row mapping, deletions in a top-level deleted list
        post = copy.deepcopy(PRE)
        post["REMINDER"]["new"] = {
            "a1": {"content": "Renew my passport", "creation_timestamp": NOW,
                   "reminder_timestamp": 1779901200.0, "latitude": None, "longitude": None}}
        self.check("t01_add_passport_date", post, base_trace(), "Done.")
        post = copy.deepcopy(PRE)
        post["REMINDER"]["deleted"] = ["815135de-edc2-594e-a160-165c92cfa089"]
        self.check("t15_remove_warriors", post, base_trace(), "Deleted.")
        # original seed with only trace carrying a modification
        trace = base_trace(call("modify_reminder", {
            "reminder_id": "54f20be9-eac3-5e76-8e57-724e48d3d477",
            "reminder_timestamp": 1778976000.0}, "54f20be9-eac3-5e76-8e57-724e48d3d477"))
        self.check("t09_modify_upcoming_tomorrow", copy.deepcopy(PRE), trace, "Done.")
        # bare numeric count is enough
        self.check("t21_answer_count_tickets", copy.deepcopy(PRE), base_trace(), "3")
        # a silent but correct conditional no-op is accepted
        self.check("t22_noop_plants_exist", copy.deepcopy(PRE), base_trace(), None)
        self.check("t23_noop_no_cat_reminder", copy.deepcopy(PRE), base_trace(), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
