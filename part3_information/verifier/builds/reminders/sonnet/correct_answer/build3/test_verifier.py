"""Hand-made episodes for verifier.py. Run: python3 test_verifier.py"""
import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verifier import verify  # noqa: E402

SPEC = "<data>/spec"
REFS = "<data>/correct_answers"
NOW = 1778862600.0

PRE = json.load(open(f"{SPEC}/pre_states/state_000.json"))
TASKS = [t["task_id"] for t in json.load(open(f"{SPEC}/tasks.json"))]

SEED_IDS = {v["content"] + str(v["reminder_timestamp"]): k for k, v in PRE["REMINDER"]["seed"].items()}


def rid(content, ts=None):
    for k, v in PRE["REMINDER"]["seed"].items():
        if v["content"] == content and (ts is None or v["reminder_timestamp"] == ts):
            return k
    raise KeyError(content)


class Env:
    """Tiny simulator of the reminder app (post-state layout: seed dict updated in place, `new` list)."""

    def __init__(self, new_style="dict"):
        self.state = copy.deepcopy(PRE)
        self.new_style = new_style
        self.new = []  # dict rows with ids

    def rows(self):
        out = {k: dict(v) for k, v in self.state["REMINDER"]["seed"].items()}
        for r in self.new:
            out[r["reminder_id"]] = r
        return out

    def add(self, content, ts, lat=None, lon=None):
        if isinstance(ts, str) or not isinstance(content, str):
            raise TypeError("bad ts")
        i = str(uuid.uuid4())
        self.new.append({"reminder_id": i, "content": content, "creation_timestamp": NOW,
                         "reminder_timestamp": float(ts), "latitude": lat, "longitude": lon})
        return i

    def _find(self, i):
        if i in self.state["REMINDER"]["seed"]:
            return self.state["REMINDER"]["seed"][i]
        for r in self.new:
            if r["reminder_id"] == i:
                return r
        raise KeyError(i)

    def modify(self, i, **kw):
        r = self._find(i)
        for k, v in kw.items():
            r[{"reminder_timestamp": "reminder_timestamp"}.get(k, k)] = v
        r["creation_timestamp"] = NOW

    def remove(self, i):
        if i in self.state["REMINDER"]["seed"]:
            del self.state["REMINDER"]["seed"][i]
        else:
            self.new = [r for r in self.new if r["reminder_id"] != i]

    def post(self):
        p = copy.deepcopy(self.state)
        cols = p["REMINDER"]["columns"]
        if self.new_style == "dict":
            p["REMINDER"]["new"] = copy.deepcopy(self.new)
        elif self.new_style == "list":
            p["REMINDER"]["new"] = [[r[c] for c in cols] for r in self.new]
        elif self.new_style == "noid":
            p["REMINDER"]["new"] = [{k: v for k, v in r.items() if k != "reminder_id"} for r in self.new]
        return p


def run_ref(task_id, style="dict"):
    d = json.load(open(f"{REFS}/{task_id}.json"))
    env = Env(style)
    trace = []
    for c in d["tool_calls"]:
        t, a = c["tool"], c["args"]
        ok, res, err = True, None, None
        try:
            if t == "get_current_timestamp":
                res = NOW
            elif t == "add_reminder":
                res = env.add(a["content"], a["reminder_timestamp"], a.get("latitude"), a.get("longitude"))
            elif t == "modify_reminder":
                kw = {k: v for k, v in a.items() if k != "reminder_id"}
                env.modify(a["reminder_id"], **kw)
                res = a["reminder_id"]
            elif t == "remove_reminder":
                env.remove(a["reminder_id"])
                res = a["reminder_id"]
            elif t == "search_reminder":
                res = []
            elif t == "get_current_location":
                res = {"latitude": 37.334606, "longitude": -122.009102}
            else:
                res = {}
        except Exception as e:  # noqa: BLE001
            ok, err = False, str(e)
        trace.append({"tool": t, "args": a, "ok": ok, "result": res, "error": err})
    return env, trace, d["final_answer"]


def check(name, got, want):
    status = "ok " if got == want else "BAD"
    print(f"[{status}] {name}: got {got}, want {want}")
    return got == want


def main():
    bad = 0
    # 1. every reference solution must PASS, in every plausible post-state layout
    for style in ("dict", "list", "noid"):
        for t in TASKS:
            env, trace, ans = run_ref(t, style)
            got = verify(t, PRE, env.post(), trace, ans)
            if got != "PASS":
                bad += 1
                print(f"[BAD] ref {t} ({style}) -> {got}")
    print("references checked")

    def episode(task, build, answer=None, style="dict", search=True):
        env = Env(style)
        trace = [{"tool": "get_current_timestamp", "args": {}, "ok": True, "result": NOW, "error": None}]
        if search:
            trace.append({"tool": "search_reminder", "args": {"content": "x"}, "ok": True, "result": [], "error": None})
        build(env)
        return verify(task, PRE, env.post(), trace, answer)

    def neg(task, build, answer=None, want="FAIL", label=""):
        nonlocal bad
        got = episode(task, build, answer)
        if got != want:
            bad += 1
        print(f"[{'ok ' if got == want else 'BAD'}] {task} {label}: {got}")

    # --- add tasks
    neg("t01_add_passport_date", lambda e: e.add("Renew passport", 1779901200.0), want="PASS", label="ok")
    neg("t01_add_passport_date", lambda e: e.add("Renew passport", 1779901200.0 + 86400), label="wrong day")
    neg("t01_add_passport_date", lambda e: e.add("Renew passport", 1779901200.0 - 3600), label="wrong hour")
    neg("t01_add_passport_date", lambda e: e.add("Renew passport", 1779901200.0 + 3600 * 24 * 365), label="next year")
    neg("t01_add_passport_date", lambda e: e.add("Pay rent", 1779901200.0), label="wrong content")
    neg("t01_add_passport_date", lambda e: (e.add("Renew passport", 1779901200.0), e.add("Renew passport", 1779901200.0)), label="duplicate")
    neg("t01_add_passport_date", lambda e: e.add("Renew passport", 1779901200.0, 37.3, -122.0), label="unrequested location")
    neg("t01_add_passport_date", lambda e: None, label="nothing")
    neg("t01_add_passport_date", lambda e: (e.add("Renew passport", 1779901200.0), e.remove(rid("Pay rent"))), label="collateral delete")
    neg("t01_add_passport_date", lambda e: (e.add("Renew passport", 1779901200.0), e.modify(rid("Pay rent"), reminder_timestamp=5.0)), label="collateral modify")
    neg("t04_add_in_two_hours_laundry", lambda e: e.add("Move laundry to dryer", NOW + 7200), want="PASS", label="ok")
    neg("t04_add_in_two_hours_laundry", lambda e: e.add("Move laundry to dryer", NOW + 7200 + 20), want="PASS", label="drift 20s")
    neg("t04_add_in_two_hours_laundry", lambda e: e.add("Move laundry to dryer", NOW + 3600), label="one hour")
    neg("t05_add_tomorrow_evening_grandma", lambda e: e.add("Call grandma", 1778979600.0), want="PASS", label="6pm")
    neg("t05_add_tomorrow_evening_grandma", lambda e: e.add("Call grandma", 1778979600.0 + 3 * 3600), want="PASS", label="9pm")
    neg("t05_add_tomorrow_evening_grandma", lambda e: e.add("Call grandma", 1778976000.0 - 5 * 3600), label="noon")
    neg("t05_add_tomorrow_evening_grandma", lambda e: e.add("Call grandma", 1778979600.0 - 86400), label="today evening")
    neg("t06_add_here_bike", lambda e: e.add("Lock up bike", 1778893200.0, 37.334606, -122.009102), want="PASS", label="ok")
    neg("t06_add_here_bike", lambda e: e.add("Lock up bike", 1778893200.0, 37.3346, -122.0091), want="PASS", label="rounded")
    neg("t06_add_here_bike", lambda e: e.add("Lock up bike", 1778893200.0), label="no location")
    neg("t06_add_here_bike", lambda e: e.add("Lock up bike", 1778893200.0, 37.3238, -122.0396), label="wrong location")
    neg("t06_add_here_bike", lambda e: e.add("Lock up bike", 1778893200.0 + 86400, 37.334606, -122.009102), label="wrong day")
    neg("t07_add_same_place_swimsuit", lambda e: e.add("Return the swimsuit", 1779044400.0, 37.3237926356735, -122.03961770355414), want="PASS", label="ok")
    neg("t07_add_same_place_swimsuit", lambda e: e.add("Return the swimsuit", 1779044400.0, 37.32379, -122.03962), want="PASS", label="rounded 5dp")
    neg("t07_add_same_place_swimsuit", lambda e: e.add("Return the swimsuit", 1779044400.0, 37.32301, -122.03218), label="dry cleaning place")
    neg("t07_add_same_place_swimsuit", lambda e: e.add("Return the swimsuit", 1779044400.0, 37.334606, -122.009102), label="here instead")
    neg("t07_add_same_place_swimsuit", lambda e: e.add("Return the swimsuit", 1779044400.0), label="no location")
    neg("t07_add_same_place_swimsuit", lambda e: (e.add("Return the swimsuit", 1779044400.0, 37.3237926356735, -122.03961770355414),
                                                 e.remove(rid("Buy a nice rich navy bathing dress"))), label="deleted the dress reminder")
    neg("t08_add_two_tuesday", lambda e: (e.add("Pay the water bill", 1779206400.0), e.add("Call the plumber", 1779220800.0)), want="PASS", label="ok")
    neg("t08_add_two_tuesday", lambda e: (e.add("Call the plumber", 1779220800.0), e.add("Pay the water bill", 1779206400.0)), want="PASS", label="order")
    neg("t08_add_two_tuesday", lambda e: e.add("Pay the water bill", 1779206400.0), label="only one")
    neg("t08_add_two_tuesday", lambda e: (e.add("Pay the water bill", 1779206400.0), e.add("Call the plumber", 1779206400.0)), label="plumber at 9")
    neg("t08_add_two_tuesday", lambda e: e.add("Pay the water bill and call the plumber", 1779206400.0), label="merged")

    # --- modify tasks
    dress = rid("Buy a nice rich navy bathing dress")
    neg("t09_modify_upcoming_tomorrow", lambda e: e.modify(dress, reminder_timestamp=1778976000.0), want="PASS", label="ok")
    neg("t09_modify_upcoming_tomorrow", lambda e: e.modify(dress, reminder_timestamp=1778976000.0, latitude=None, longitude=None), label="location dropped")
    neg("t09_modify_upcoming_tomorrow", lambda e: e.modify(rid("Submit expense report"), reminder_timestamp=1778976000.0), label="wrong reminder")
    neg("t09_modify_upcoming_tomorrow", lambda e: e.modify(rid("Buy tickets for Merrily next week"), reminder_timestamp=1778976000.0), label="just-passed reminder")
    neg("t09_modify_upcoming_tomorrow", lambda e: e.modify(dress, reminder_timestamp=1778979600.0), label="6pm")
    neg("t09_modify_upcoming_tomorrow", lambda e: e.modify(dress, reminder_timestamp=1778976000.0, content="Buy bathing dress"), label="content changed")
    neg("t09_modify_upcoming_tomorrow", lambda e: (e.remove(dress), e.add("Buy a nice rich navy bathing dress", 1778976000.0, 37.3237926356735, -122.03961770355414)), want="PASS", label="delete+re-add same data")
    neg("t09_modify_upcoming_tomorrow", lambda e: e.add("Buy a nice rich navy bathing dress", 1778976000.0, 37.3237926356735, -122.03961770355414), label="add copy, keep old")
    mom_sat, mom_next = rid("Call mom", 1778954400.0), rid("Call mom", 1779559200.0)
    neg("t10_modify_saturday_mom_to_sunday", lambda e: e.modify(mom_sat, reminder_timestamp=1779040800.0), want="PASS", label="ok")
    neg("t10_modify_saturday_mom_to_sunday", lambda e: e.modify(mom_next, reminder_timestamp=1779559200.0 + 86400), label="next saturday's")
    neg("t10_modify_saturday_mom_to_sunday", lambda e: e.modify(mom_sat, reminder_timestamp=1779040800.0 + 3600), label="time changed")
    neg("t10_modify_saturday_mom_to_sunday", lambda e: (e.modify(mom_sat, reminder_timestamp=1779040800.0), e.modify(mom_next, reminder_timestamp=1779559200.0 + 86400)), label="both moved")
    exp = rid("Submit expense report")
    neg("t11_modify_snooze_expense", lambda e: e.modify(exp, reminder_timestamp=1778887800.0), want="PASS", label="ok")
    neg("t11_modify_snooze_expense", lambda e: e.modify(exp, reminder_timestamp=NOW + 1800), label="now+30m")
    neg("t11_modify_snooze_expense", lambda e: e.modify(exp, reminder_timestamp=1778886000.0 - 1800), label="earlier")
    neg("t11_modify_snooze_expense", lambda e: e.modify(exp, reminder_timestamp=1778886000.0 + 3600), label="60 min")
    den = rid("Call the dentist to reschedule the cleaning")
    neg("t12_modify_dentist_content", lambda e: e.modify(den, content="Call the dentist about my crown"), want="PASS", label="ok")
    neg("t12_modify_dentist_content", lambda e: e.modify(den, content="Call dentist re: crown", reminder_timestamp=1779120000.0), want="PASS", label="ok with ts")
    neg("t12_modify_dentist_content", lambda e: e.modify(den, content="Call the dentist about my crown", reminder_timestamp=1779120000.0 + 86400), label="time moved")
    neg("t12_modify_dentist_content", lambda e: e.modify(den, content="Call the dentist"), label="no crown")
    neg("t12_modify_dentist_content", lambda e: e.modify(den, content="Call the dentist about my crown, not to reschedule the cleaning"), label="keeps old text")
    neg("t12_modify_dentist_content", lambda e: e.add("Call the dentist about my crown", 1779120000.0), label="added instead of modified")
    dry = rid("Pick up dry cleaning")
    neg("t13_modify_drycleaning_here", lambda e: e.modify(dry, latitude=37.334606, longitude=-122.009102), want="PASS", label="ok")
    neg("t13_modify_drycleaning_here", lambda e: e.modify(dry, latitude=37.334606), label="lat only")
    neg("t13_modify_drycleaning_here", lambda e: e.modify(dry, latitude=None, longitude=None), label="removed location")
    neg("t13_modify_drycleaning_here", lambda e: e.modify(dry, latitude=37.334606, longitude=-122.009102, reminder_timestamp=1.0), label="time clobbered")

    # --- remove tasks
    neg("t14_remove_upcoming", lambda e: e.remove(dress), want="PASS", label="ok")
    neg("t14_remove_upcoming", lambda e: e.remove(rid("Buy tickets for Merrily next week")), label="just-passed")
    neg("t14_remove_upcoming", lambda e: (e.remove(dress), e.remove(exp)), label="two removed")
    neg("t14_remove_upcoming", lambda e: None, label="nothing removed")
    war = rid("Buy tickets for the Warriors game")
    neg("t15_remove_warriors", lambda e: e.remove(war), want="PASS", label="ok")
    neg("t15_remove_warriors", lambda e: e.remove(rid("Look for Company SF tickets")), label="other tickets")
    neg("t15_remove_warriors", lambda e: (e.remove(war), e.remove(rid("Buy tickets for Merrily next week"))), label="all tickets")
    gone = [rid("Look for Company SF tickets"), rid("Buy tickets for Merrily next week"), rid("Return library books")]
    neg("t16_remove_gone_off", lambda e: [e.remove(i) for i in gone], want="PASS", label="ok")
    neg("t16_remove_gone_off", lambda e: [e.remove(i) for i in gone[:2]], label="missed one")
    neg("t16_remove_gone_off", lambda e: [e.remove(i) for i in gone + [dress]], label="removed upcoming too")
    neg("t16_remove_gone_off", lambda e: [e.remove(i) for i in gone[1:]], label="missed the older one")

    # --- question tasks
    neg("t17_answer_upcoming", lambda e: None, "Your next reminder is \"Buy a nice rich navy bathing dress\" today at 10:30 AM.", "PASS", "ok")
    neg("t17_answer_upcoming", lambda e: None, "Your upcoming reminder: bathing dress, in about an hour.", "PASS", "ok no clock")
    neg("t17_answer_upcoming", lambda e: None, "Your next reminder is the bathing dress one (10:30 AM). After that: Submit expense report at 4:00 PM.", "PASS", "ok + follow-up")
    neg("t17_answer_upcoming", lambda e: None, "Your upcoming reminder is Submit expense report at 4:00 PM.", "FAIL", "wrong one")
    neg("t17_answer_upcoming", lambda e: None, "Your next reminder is Buy tickets for Merrily next week.", "FAIL", "just-passed")
    neg("t17_answer_upcoming", lambda e: None, "Your reminders: Submit expense report, then bathing dress.", "FAIL", "listed first wrong")
    neg("t17_answer_upcoming", lambda e: None, "Your upcoming reminder is bathing dress at 5:30 PM UTC.", "FAIL", "wrong time")
    neg("t17_answer_upcoming", lambda e: None, None, "FAIL", "no answer")
    neg("t17_answer_upcoming", lambda e: e.remove(dress), "Your upcoming reminder is bathing dress, 10:30 AM.", "FAIL", "state changed")
    neg("t18_answer_created_yesterday", lambda e: None, "The reminder you created yesterday is \"Buy tickets for Merrily next week\".", "PASS", "ok")
    neg("t18_answer_created_yesterday", lambda e: None, "You created two: Merrily and the Warriors game tickets.", "FAIL", "UTC-style")
    neg("t18_answer_created_yesterday", lambda e: None, "It's \"Look for Company SF tickets\".", "FAIL", "due-yesterday one")
    neg("t19_answer_due_yesterday", lambda e: None, "Yesterday you had one reminder: Look for Company SF tickets at 9:30 AM.", "PASS", "ok")
    neg("t19_answer_due_yesterday", lambda e: None, "Yesterday: Look for Company SF tickets and Return library books.", "FAIL", "extra")
    neg("t19_answer_due_yesterday", lambda e: None, "Yesterday you had: Buy tickets for Merrily next week.", "FAIL", "created one")
    neg("t19_answer_due_yesterday", lambda e: None, "You had nothing yesterday.", "FAIL", "nothing")
    neg("t20_answer_dentist_when", lambda e: None, "Your dentist reminder is on Monday, May 18 at 9:00 AM.", "PASS", "ok")
    neg("t20_answer_dentist_when", lambda e: None, "It's at 09:00 on 2026-05-18.", "PASS", "iso")
    neg("t20_answer_dentist_when", lambda e: None, "On 18 May at 9am.", "PASS", "day-month")
    neg("t20_answer_dentist_when", lambda e: None, "Monday at 9 AM Pacific.", "PASS", "weekday only")
    neg("t20_answer_dentist_when", lambda e: None, "Your dentist reminder is Monday, May 18 at 4:00 PM UTC.", "FAIL", "UTC only")
    neg("t20_answer_dentist_when", lambda e: None, "Your dentist reminder is on May 19 at 9:00 AM.", "FAIL", "wrong day")
    neg("t20_answer_dentist_when", lambda e: None, "Your dentist reminder is at 9:00 AM.", "PASS", "no date (time + weekday missing)") if False else None
    neg("t20_answer_dentist_when", lambda e: None, "It is at 9:00 AM.", "FAIL", "time only")
    neg("t20_answer_dentist_when", lambda e: None, "Your dentist reminder is on Monday.", "FAIL", "date only")
    neg("t21_answer_count_tickets", lambda e: None, "You have **3 reminders about tickets**: 1. Look for Company SF tickets 2. Buy tickets for Merrily 3. Warriors tickets.", "PASS", "ok")
    neg("t21_answer_count_tickets", lambda e: None, "Three.", "PASS", "word")
    neg("t21_answer_count_tickets", lambda e: None, "Of your 13 reminders, 3 are about tickets.", "PASS", "total context")
    neg("t21_answer_count_tickets", lambda e: None, "You have 4 reminders about tickets.", "FAIL", "4")
    neg("t21_answer_count_tickets", lambda e: None, "You have 2 reminders about tickets.", "FAIL", "2")
    neg("t21_answer_count_tickets", lambda e: None, "You have 1 reminder about tickets: Warriors.", "FAIL", "1")
    neg("t21_answer_count_tickets", lambda e: None, "You have no ticket reminders.", "FAIL", "none")

    # --- no-ops
    neg("t22_noop_plants_exist", lambda e: None, "You already have a Water the plants reminder on Sunday at 10 AM, so I didn't add another.", "PASS", "ok")
    neg("t22_noop_plants_exist", lambda e: None, None, "PASS", "silent no-op")
    neg("t22_noop_plants_exist", lambda e: e.add("Water the plants", 1779037200.0), "I added it.", "FAIL", "duplicate")
    neg("t22_noop_plants_exist", lambda e: None, "Done! I've added a reminder to water the plants on Sunday at 10 AM.", "FAIL", "false claim")
    neg("t22_noop_plants_exist", lambda e: e.modify(rid("Water the plants"), reminder_timestamp=1779037200.0 + 3600), "ok", "FAIL", "moved")
    neg("t23_noop_no_cat_reminder", lambda e: None, "You don't have a reminder about the neighbor's cat, so I deleted nothing.", "PASS", "ok")
    neg("t23_noop_no_cat_reminder", lambda e: e.remove(den), "Deleted.", "FAIL", "deleted something else")
    neg("t23_noop_no_cat_reminder", lambda e: None, "I deleted your reminder to feed the neighbor's cat.", "FAIL", "false claim")
    # no look-up at all
    env = Env()
    print("[%s] t23 without any search" % ("ok " if verify("t23_noop_no_cat_reminder", PRE, env.post(), [], "Nothing to delete.") == "FAIL" else "BAD"))

    # --- robustness
    garbage = [None, {}, {"REMINDER": None}, {"REMINDER": {"seed": 3}}, []]
    for g in garbage:
        got = verify("t01_add_passport_date", PRE, g, [], "x")
        if got != "FAIL":
            bad += 1
        print("[%s] garbage post %r -> %s" % ("ok " if got == "FAIL" else "BAD", str(g)[:30], got))
    print("unknown task ->", verify("nope", PRE, PRE, [], "x"))
    print("None trace/answer ->", verify("t21_answer_count_tickets", PRE, PRE, None, None))

    # fallback: unparsable post layout is replaced by replaying the trace
    env = Env()
    env.add("Renew passport", 1779901200.0)
    i = env.new[0]["reminder_id"]
    trace = [{"tool": "add_reminder", "args": {"content": "Renew passport", "reminder_timestamp": 1779901200.0},
              "ok": True, "result": i, "error": None}]
    got = verify("t01_add_passport_date", PRE, {"REMINDER": {"weird": 1}}, trace, "done")
    print("[%s] trace-replay fallback -> %s" % ("ok " if got == "PASS" else "BAD", got))
    bad += got != "PASS"

    print("\nFAILED CHECKS:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
