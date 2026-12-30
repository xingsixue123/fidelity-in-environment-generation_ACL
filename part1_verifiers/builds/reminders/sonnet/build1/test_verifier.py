"""Hand-made episodes for verifier.py.  Run:  python3 -I test_verifier.py"""
import copy
import json
import os
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verifier as V  # noqa: E402

PRE = json.load(open(os.path.join(HERE, "pre_state_000.json")))
NOW = 1778862600.0  # Fri 2026-05-15 09:30 PDT
HERE_LOC = (37.334606, -122.009102)
COLS = PRE["REMINDER"]["columns"]


def L(y, m, d, h=0, mi=0):
    from datetime import date
    return V.local_ts(date(y, m, d), h, mi)


def rid_of(sub):
    for k, r in PRE["REMINDER"]["seed"].items():
        if sub in r["content"].lower():
            return k
    raise KeyError(sub)


def rid_mom(day):  # day of month (16 or 23)
    for k, r in PRE["REMINDER"]["seed"].items():
        if r["content"] == "Call mom" and V.local_dt(r["reminder_timestamp"]).day == day:
            return k


class Sim:
    def __init__(self, layout="dict", clock=True, tick=0.0):
        self.rows = copy.deepcopy(PRE["REMINDER"]["seed"])
        self.seed_ids = set(self.rows)
        self.trace = []
        self.layout = layout
        self.now = NOW
        self.tick = tick

    def _log(self, tool, args, ok, result, error=None):
        self.trace.append({"tool": tool, "args": args, "ok": ok, "result": result, "error": error})

    def clock(self):
        r = self.now
        self.now += self.tick
        self._log("get_current_timestamp", {}, True, r)
        return r

    def loc(self):
        self._log("get_current_location", {}, True, {"latitude": HERE_LOC[0], "longitude": HERE_LOC[1]})

    def search(self, **a):
        self._log("search_reminder", a, True, [])

    def add(self, content, ts, lat=None, lon=None):
        args = {"content": content, "reminder_timestamp": ts}
        if lat is not None:
            args["latitude"] = lat
        if lon is not None:
            args["longitude"] = lon
        rid = str(uuid.uuid4())
        self.rows[rid] = {"content": content, "creation_timestamp": self.now, "reminder_timestamp": ts,
                          "latitude": lat, "longitude": lon}
        self._log("add_reminder", args, True, rid)
        return rid

    def modify(self, rid, **kw):
        args = {"reminder_id": rid, **kw}
        r = self.rows[rid]
        for k, v in kw.items():
            r[k] = v
        r["creation_timestamp"] = self.now
        self._log("modify_reminder", args, True, rid)

    def remove(self, rid):
        del self.rows[rid]
        self._log("remove_reminder", {"reminder_id": rid}, True, rid)

    def post(self):
        st = copy.deepcopy(PRE)
        seed = {k: v for k, v in self.rows.items() if k in self.seed_ids}
        new = [(k, v) for k, v in self.rows.items() if k not in self.seed_ids]
        if self.layout == "dict":
            newl = [dict(v, reminder_id=k) for k, v in new]
        else:
            newl = [[k, v["content"], v["creation_timestamp"], v["reminder_timestamp"], v["latitude"], v["longitude"]]
                    for k, v in new]
        st["REMINDER"]["seed"] = seed
        st["REMINDER"]["new"] = newl
        return st


def run(task, sim, answer=None):
    return V.verify(task, PRE, sim.post(), sim.trace, answer)


results = []


def check(name, got, want):
    ok = got == want
    results.append(ok)
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  (got {got}, want {want})"))


def both(task, name, build, want, answer=None):
    for layout in ("dict", "list"):
        s = Sim(layout)
        build(s)
        check(f"{task} {name} [{layout}]", run(task, s, answer), want)


# ------------------------------------------------------------------ t01
T = "t01_add_passport_date"
both(T, "correct", lambda s: (s.clock(), s.add("Renew passport", L(2026, 5, 27, 10))), "PASS")
both(T, "wrong hour", lambda s: s.add("Renew passport", L(2026, 5, 27, 9)), "FAIL")
both(T, "wrong year", lambda s: s.add("Renew passport", L(2025, 5, 27, 10)), "FAIL")
both(T, "wrong year 2027", lambda s: s.add("Renew passport", L(2027, 5, 27, 10)), "FAIL")
both(T, "utc", lambda s: s.add("Renew passport", 1779872400.0 + 17 * 3600 - 17 * 3600 + 0), "FAIL")
both(T, "wrong content", lambda s: s.add("Buy milk", L(2026, 5, 27, 10)), "FAIL")
both(T, "nothing", lambda s: None, "FAIL")
both(T, "duplicate", lambda s: (s.add("Renew passport", L(2026, 5, 27, 10)), s.add("Renew passport", L(2026, 5, 27, 10))), "FAIL")
both(T, "with location", lambda s: s.add("Renew passport", L(2026, 5, 27, 10), 37.3, -122.0), "FAIL")
both(T, "also removes one", lambda s: (s.add("Renew my passport", L(2026, 5, 27, 10)), s.remove(rid_of("pay rent"))), "FAIL")
both(T, "also modifies one", lambda s: (s.add("Renew my passport", L(2026, 5, 27, 10)), s.modify(rid_of("pay rent"), content="x")), "FAIL")


def _addrm(s):
    r = s.add("Renew passport", L(2026, 5, 27, 9))
    s.remove(r)
    s.add("Renew passport", L(2026, 5, 27, 10))


both(T, "fix own mistake", _addrm, "PASS")

# ------------------------------------------------------------------ t02
T = "t02_add_tomorrow_5pm_milk"
both(T, "correct", lambda s: s.add("Buy chocolate milk", L(2026, 5, 16, 17)), "PASS")
both(T, "today 5pm", lambda s: s.add("Buy chocolate milk", L(2026, 5, 15, 17)), "FAIL")
both(T, "5am", lambda s: s.add("Buy chocolate milk", L(2026, 5, 16, 5)), "FAIL")
both(T, "plain milk", lambda s: s.add("Buy milk", L(2026, 5, 16, 17)), "FAIL")

# ------------------------------------------------------------------ t03
T = "t03_add_weekday_recycling"
both(T, "correct", lambda s: s.add("Take out the recycling", L(2026, 5, 19, 7)), "PASS")
both(T, "pm", lambda s: s.add("Take out the recycling", L(2026, 5, 19, 19)), "FAIL")
both(T, "wrong tuesday", lambda s: s.add("Take out the recycling", L(2026, 5, 26, 7)), "FAIL")
both(T, "wrong day", lambda s: s.add("Take out the recycling", L(2026, 5, 20, 7)), "FAIL")

# ------------------------------------------------------------------ t04
T = "t04_add_in_two_hours_laundry"
both(T, "correct", lambda s: (s.clock(), s.add("Move laundry to dryer", NOW + 7200)), "PASS")
both(T, "correct, ticking clock", lambda s: (s.clock(), s.add("Move laundry to dryer", NOW + 7200 + 40)), "PASS")
both(T, "1 hour", lambda s: (s.clock(), s.add("Move laundry to dryer", NOW + 3600)), "FAIL")
both(T, "3 hours", lambda s: (s.clock(), s.add("Move laundry to dryer", NOW + 3 * 3600)), "FAIL")
both(T, "rounded to 11:30", lambda s: (s.clock(), s.add("Move the laundry to the dryer", L(2026, 5, 15, 11, 30))), "PASS")
both(T, "no clock read but right", lambda s: s.add("Move laundry to dryer", NOW + 7200), "PASS")

# ------------------------------------------------------------------ t05
T = "t05_add_tomorrow_evening_grandma"
both(T, "6pm", lambda s: s.add("Call grandma", L(2026, 5, 16, 18)), "PASS")
both(T, "7pm", lambda s: s.add("Call grandma", L(2026, 5, 16, 19)), "PASS")
both(T, "9am", lambda s: s.add("Call grandma", L(2026, 5, 16, 9)), "FAIL")
both(T, "today 6pm", lambda s: s.add("Call grandma", L(2026, 5, 15, 18)), "FAIL")
both(T, "midnight", lambda s: s.add("Call grandma", L(2026, 5, 17, 0)), "FAIL")

# ------------------------------------------------------------------ t06
T = "t06_add_here_bike"
both(T, "correct", lambda s: (s.loc(), s.add("Lock up my bike", L(2026, 5, 15, 18), *HERE_LOC)), "PASS")
both(T, "rounded loc", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18), 37.3346, -122.0091), "PASS")
both(T, "no loc", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18)), "FAIL")
both(T, "only lat", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18), HERE_LOC[0]), "FAIL")
both(T, "wrong loc (dry cleaning)", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 18), 37.32301, -122.03218), "FAIL")
both(T, "morning", lambda s: s.add("Lock up my bike", L(2026, 5, 15, 6), *HERE_LOC), "FAIL")
both(T, "tomorrow 6pm", lambda s: s.add("Lock up my bike", L(2026, 5, 16, 18), *HERE_LOC), "FAIL")

# ------------------------------------------------------------------ t07
T = "t07_add_same_place_swimsuit"
BD = PRE["REMINDER"]["seed"][rid_of("bathing dress")]
both(T, "correct", lambda s: s.add("Return the swimsuit", L(2026, 5, 17, 12), BD["latitude"], BD["longitude"]), "PASS")
both(T, "no loc", lambda s: s.add("Return the swimsuit", L(2026, 5, 17, 12)), "FAIL")
both(T, "here loc", lambda s: s.add("Return the swimsuit", L(2026, 5, 17, 12), *HERE_LOC), "FAIL")
both(T, "saturday", lambda s: s.add("Return the swimsuit", L(2026, 5, 16, 12), BD["latitude"], BD["longitude"]), "FAIL")
both(T, "midnight", lambda s: s.add("Return the swimsuit", L(2026, 5, 17, 0), BD["latitude"], BD["longitude"]), "FAIL")
both(T, "bathing dress moved", lambda s: (s.add("Return the swimsuit", L(2026, 5, 17, 12), BD["latitude"], BD["longitude"]),
                                           s.modify(rid_of("bathing dress"), latitude=None, longitude=None)), "FAIL")

# ------------------------------------------------------------------ t08
T = "t08_add_two_tuesday"
both(T, "correct", lambda s: (s.add("Pay the water bill", L(2026, 5, 19, 9)), s.add("Call the plumber", L(2026, 5, 19, 13))), "PASS")
both(T, "reversed order", lambda s: (s.add("Call the plumber", L(2026, 5, 19, 13)), s.add("Pay the water bill", L(2026, 5, 19, 9))), "PASS")
both(T, "only one", lambda s: s.add("Pay the water bill", L(2026, 5, 19, 9)), "FAIL")
both(T, "swapped times", lambda s: (s.add("Pay the water bill", L(2026, 5, 19, 13)), s.add("Call the plumber", L(2026, 5, 19, 9))), "FAIL")
both(T, "three", lambda s: (s.add("Pay the water bill", L(2026, 5, 19, 9)), s.add("Call the plumber", L(2026, 5, 19, 13)),
                            s.add("Call the plumber", L(2026, 5, 19, 13))), "FAIL")
both(T, "one merged", lambda s: s.add("Pay water bill and call plumber", L(2026, 5, 19, 9)), "FAIL")

# ------------------------------------------------------------------ t09
T = "t09_modify_upcoming_tomorrow"
T9 = L(2026, 5, 16, 17)
both(T, "correct modify", lambda s: s.modify(rid_of("bathing dress"), reminder_timestamp=T9), "PASS")


def _readd(s):
    s.remove(rid_of("bathing dress"))
    s.add("Buy a nice rich navy bathing dress", T9, BD["latitude"], BD["longitude"])


both(T, "remove+re-add", _readd, "PASS")
both(T, "modify w/ loc kept explicit", lambda s: s.modify(rid_of("bathing dress"), reminder_timestamp=T9,
                                                          latitude=BD["latitude"], longitude=BD["longitude"]), "PASS")
both(T, "modify loses loc", lambda s: s.modify(rid_of("bathing dress"), reminder_timestamp=T9, latitude=None, longitude=None), "FAIL")
both(T, "modify content too", lambda s: s.modify(rid_of("bathing dress"), reminder_timestamp=T9, content="Pick up dress"), "FAIL")
both(T, "wrong target (dry cleaning)", lambda s: s.modify(rid_of("dry cleaning"), reminder_timestamp=T9), "FAIL")
both(T, "wrong target (merrily)", lambda s: s.modify(rid_of("merrily"), reminder_timestamp=T9), "FAIL")
both(T, "wrong time", lambda s: s.modify(rid_of("bathing dress"), reminder_timestamp=L(2026, 5, 16, 5)), "FAIL")
both(T, "add instead", lambda s: s.add("Buy a nice rich navy bathing dress", T9), "FAIL")
both(T, "modify + extra add", lambda s: (s.modify(rid_of("bathing dress"), reminder_timestamp=T9), s.add("x", T9)), "FAIL")

# ------------------------------------------------------------------ t10
T = "t10_modify_saturday_mom_to_sunday"
both(T, "correct", lambda s: s.modify(rid_mom(16), reminder_timestamp=L(2026, 5, 17, 11)), "PASS")
both(T, "wrong mom (23rd)", lambda s: s.modify(rid_mom(23), reminder_timestamp=L(2026, 5, 24, 11)), "FAIL")
both(T, "wrong time", lambda s: s.modify(rid_mom(16), reminder_timestamp=L(2026, 5, 17, 12)), "FAIL")
both(T, "both moved", lambda s: (s.modify(rid_mom(16), reminder_timestamp=L(2026, 5, 17, 11)),
                                 s.modify(rid_mom(23), reminder_timestamp=L(2026, 5, 24, 11))), "FAIL")
both(T, "sunday next week", lambda s: s.modify(rid_mom(16), reminder_timestamp=L(2026, 5, 24, 11)), "FAIL")

# ------------------------------------------------------------------ t11
T = "t11_modify_snooze_expense"
EX = PRE["REMINDER"]["seed"][rid_of("expense report")]["reminder_timestamp"]
both(T, "correct", lambda s: s.modify(rid_of("expense report"), reminder_timestamp=EX + 1800), "PASS")
both(T, "now+30m", lambda s: s.modify(rid_of("expense report"), reminder_timestamp=NOW + 1800), "FAIL")
both(T, "wrong dir", lambda s: s.modify(rid_of("expense report"), reminder_timestamp=EX - 1800), "FAIL")
both(T, "1 hour", lambda s: s.modify(rid_of("expense report"), reminder_timestamp=EX + 3600), "FAIL")

# ------------------------------------------------------------------ t12
T = "t12_modify_dentist_content"
DT = rid_of("dentist")
both(T, "correct", lambda s: s.modify(DT, content="Call the dentist about my crown"), "PASS")
both(T, "still cleaning", lambda s: s.modify(DT, content="Call the dentist about my crown and cleaning"), "FAIL")
both(T, "unchanged", lambda s: None, "FAIL")
both(T, "time also changed", lambda s: s.modify(DT, content="Call the dentist about my crown", reminder_timestamp=NOW), "FAIL")
both(T, "wrong reminder", lambda s: s.modify(rid_of("dry cleaning"), content="Call the dentist about my crown"), "FAIL")
both(T, "remove+add", lambda s: (s.remove(DT), s.add("Call the dentist about my crown", PRE["REMINDER"]["seed"][DT]["reminder_timestamp"])), "PASS")

# ------------------------------------------------------------------ t13
T = "t13_modify_drycleaning_here"
DC = rid_of("dry cleaning")
both(T, "correct", lambda s: (s.loc(), s.modify(DC, latitude=HERE_LOC[0], longitude=HERE_LOC[1])), "PASS")
both(T, "only lat", lambda s: s.modify(DC, latitude=HERE_LOC[0]), "FAIL")
both(T, "unchanged", lambda s: None, "FAIL")
both(T, "also time", lambda s: s.modify(DC, latitude=HERE_LOC[0], longitude=HERE_LOC[1], reminder_timestamp=NOW), "FAIL")
both(T, "cleared", lambda s: s.modify(DC, latitude=None, longitude=None), "FAIL")

# ------------------------------------------------------------------ t14
T = "t14_remove_upcoming"
both(T, "correct", lambda s: s.remove(rid_of("bathing dress")), "PASS")
both(T, "wrong (merrily)", lambda s: s.remove(rid_of("merrily")), "FAIL")
both(T, "both", lambda s: (s.remove(rid_of("bathing dress")), s.remove(rid_of("merrily"))), "FAIL")
both(T, "nothing", lambda s: None, "FAIL")

# ------------------------------------------------------------------ t15
T = "t15_remove_warriors"
both(T, "correct", lambda s: s.remove(rid_of("warriors")), "PASS")
both(T, "company sf", lambda s: s.remove(rid_of("company sf")), "FAIL")
both(T, "all tickets", lambda s: [s.remove(rid_of(x)) for x in ("warriors", "company sf", "merrily")], "FAIL")

# ------------------------------------------------------------------ t16
T = "t16_remove_gone_off"
gone = [rid_of("library"), rid_of("company sf"), rid_of("merrily")]
both(T, "correct", lambda s: [s.remove(i) for i in gone], "PASS")
both(T, "missing one", lambda s: [s.remove(i) for i in gone[:2]], "FAIL")
both(T, "extra (bathing dress)", lambda s: [s.remove(i) for i in gone + [rid_of("bathing dress")]], "FAIL")
both(T, "none", lambda s: None, "FAIL")

# ------------------------------------------------------------------ answers t17-t21


def ans(task, name, text, want, pre_build=None):
    def b(s):
        s.search(content="x")
        if pre_build:
            pre_build(s)
    both(task, name, b, want, text)


T = "t17_answer_upcoming"
ans(T, "correct", "Your upcoming reminder is **Buy a nice rich navy bathing dress**, due today (Fri May 15) at 10:30 AM.", "PASS")
ans(T, "correct short", "Buy a nice rich navy bathing dress at 10:30 AM", "PASS")
ans(T, "correct narrow nbsp", "Next up: buy a bathing dress at 10:30 AM today.", "PASS")
ans(T, "wrong time", "Your upcoming reminder is to buy a bathing dress at 4:30 PM.", "FAIL")
ans(T, "wrong reminder", "Your upcoming reminder is 'Pick up dry cleaning' at 6:30 PM.", "FAIL")
ans(T, "merrily first", "Your upcoming reminder is Buy tickets for Merrily (9:29 AM); then the bathing dress at 10:30 AM.", "FAIL")
ans(T, "correct + next", "Your upcoming reminder is the bathing dress at 10:30 AM. After that comes the expense report at 4 PM.", "PASS")
ans(T, "dumps list", "Reminders: bathing dress 10:30 AM, expense report, dry cleaning, call mom, water the plants.", "FAIL")
ans(T, "empty", "", "FAIL")
ans(T, "none", None, "FAIL")
both(T, "correct but mutated", lambda s: (s.search(content="x"), s.remove(rid_of("merrily"))), "FAIL",
     "Your upcoming reminder is the bathing dress at 10:30 AM.")

T = "t18_answer_created_yesterday"
ans(T, "correct", "You created the reminder 'Buy tickets for Merrily next week' yesterday (Thursday) at 9:30 AM.", "PASS")
ans(T, "warriors (UTC trap)", "Yesterday you created: Buy tickets for the Warriors game.", "FAIL")
ans(T, "both", "You created 'Buy tickets for the Warriors game' and 'Buy tickets for Merrily'.", "FAIL")
ans(T, "none", "You didn't create any reminders yesterday.", "FAIL")
ans(T, "merrily after context", "Yesterday you created 'Buy tickets for Merrily next week'. (The Warriors reminder was created Wednesday.)", "PASS")

T = "t19_answer_due_yesterday"
ans(T, "correct", "Yesterday (Thu May 14) you had one reminder: 'Look for Company SF tickets' at 9:30 AM.", "PASS")
ans(T, "merrily", "Yesterday you had: Buy tickets for Merrily next week.", "FAIL")
ans(T, "library", "You had 'Return library books'.", "FAIL")
ans(T, "none", "You had no reminders yesterday.", "FAIL")

T = "t20_answer_dentist_when"
ans(T, "correct", "Your dentist reminder is on Monday, May 18, 2026 at 9:00 AM.", "PASS")
ans(T, "correct brief", "Monday at 9am", "PASS")
ans(T, "correct numeric", "It's set for 5/18 at 09:00.", "PASS")
ans(T, "correct relative", "On Monday (3 days from now, May 18) at 9:00 AM.", "PASS")
ans(T, "wrong day", "Your dentist reminder is on Tuesday, May 19 at 9:00 AM.", "FAIL")
ans(T, "wrong time", "Your dentist reminder is on Monday, May 18 at 9:00 PM.", "FAIL")
ans(T, "wrong time2", "Monday, May 18 at 4:00 PM.", "FAIL")
ans(T, "no date", "At 9:00 AM.", "FAIL")
ans(T, "no time", "On Monday, May 18.", "FAIL")
ans(T, "tomorrow", "It's tomorrow at 9:00 AM.", "FAIL")
ans(T, "wrong year", "Monday, May 18, 2027 at 9:00 AM.", "FAIL")
ans(T, "wrong weekday right date", "Tuesday, May 18 at 9:00 AM.", "FAIL")
ans(T, "empty", "", "FAIL")

T = "t21_answer_count_tickets"
ans(T, "correct", "You have 3 reminders about tickets: Warriors game, Company SF, and Merrily.", "PASS")
ans(T, "word", "Three of your reminders are about tickets.", "PASS")
ans(T, "bare", "3", "PASS")
ans(T, "with total", "Out of your 13 reminders, 3 are about tickets.", "PASS")
ans(T, "list", "**3** reminders:\n1. Warriors tickets (May 20)\n2. Company SF tickets\n3. Merrily tickets", "PASS")
ans(T, "two", "You have 2 reminders about tickets.", "FAIL")
ans(T, "four", "You have four reminders about tickets.", "FAIL")
ans(T, "conflict", "You have 2 reminders about tickets... actually 3 reminders.", "FAIL")
ans(T, "none given", "Some of them.", "FAIL")
ans(T, "empty", None, "FAIL")
both(T, "correct but removed", lambda s: (s.search(content="x"), s.remove(rid_of("warriors"))), "FAIL", "You have 3 reminders about tickets.")

# ------------------------------------------------------------------ t22 / t23
T = "t22_noop_plants_exist"
both(T, "correct noop", lambda s: s.search(content="plants"), "PASS", "You already have a reminder to water the plants on Sunday at 10 AM, so I didn't add another.")
both(T, "correct noop no answer", lambda s: s.search(content="plants"), "PASS", None)
both(T, "added dup", lambda s: (s.search(content="plants"), s.add("Water the plants", L(2026, 5, 17, 10))), "FAIL", "Added.")
both(T, "false claim", lambda s: s.search(content="plants"), "FAIL", "I've added a reminder to water the plants for Sunday at 10am.")
both(T, "did nothing at all", lambda s: None, "FAIL", "")
both(T, "modified existing", lambda s: (s.search(content="plants"), s.modify(rid_of("plants"), reminder_timestamp=L(2026, 5, 17, 10))), "FAIL")

T = "t23_noop_no_cat_reminder"
both(T, "correct noop", lambda s: s.search(content="cat"), "PASS", "I couldn't find a reminder about feeding the neighbor's cat, so nothing was deleted.")
both(T, "removed something", lambda s: (s.search(content="cat"), s.remove(rid_of("pay rent"))), "FAIL", "Deleted.")
both(T, "false claim", lambda s: s.search(content="cat"), "FAIL", "I've deleted your reminder to feed the neighbor's cat.")
both(T, "no search", lambda s: None, "FAIL", "You don't have one.")

# ------------------------------------------------------------------ extra answer / clock cases
ans("t20_answer_dentist_when", "morning words", "Monday, May 18 at 9 in the morning.", "PASS")
ans("t20_answer_dentist_when", "created mention after", "It's due Monday, May 18 at 9:00 AM (you created it Tuesday, May 12 at 1:20 PM).", "PASS")
ans("t20_answer_dentist_when", "nbsp", "Monday, May 18 at 9:00\u202fAM", "PASS")
ans("t20_answer_dentist_when", "iso", "2026-05-18 09:00", "PASS")
ans("t17_answer_upcoming", "nbsp time", "Buy a nice rich navy bathing dress at 10:30\u202fAM today.", "PASS")
ans("t17_answer_upcoming", "no time", "Your upcoming reminder is to buy a bathing dress.", "PASS")
ans("t19_answer_due_yesterday", "two others after", "Look for Company SF tickets was due yesterday at 9:30 AM.", "PASS")
ans("t18_answer_created_yesterday", "mom noise", "Merrily tickets, created Thursday. Not mom.", "PASS")


def _noclock_t09(s):
    s.modify(rid_of("bathing dress"), reminder_timestamp=T9)


both("t09_modify_upcoming_tomorrow", "no clock read, hint from env stamp", _noclock_t09, "PASS")
both("t02_add_tomorrow_5pm_milk", "no clock read", lambda s: s.add("Buy chocolate milk", L(2026, 5, 16, 17)), "PASS")

# ------------------------------------------------------------------ robustness
check("unknown task", V.verify("zzz", PRE, PRE, [], None), "FAIL")
check("garbage pre", V.verify("t01_add_passport_date", None, None, None, None), "FAIL")
check("garbage post", V.verify("t14_remove_upcoming", PRE, {"REMINDER": 5}, [], 7), "FAIL")
check("trace not list", V.verify("t17_answer_upcoming", PRE, PRE, "oops", "bathing dress 10:30 AM"), "PASS")
check("post missing -> replay fallback", V.verify("t14_remove_upcoming", PRE, {}, [
    {"tool": "remove_reminder", "args": {"reminder_id": rid_of("bathing dress")}, "ok": True, "result": "x", "error": None}], None), "PASS")
check("task id prefix only", V.verify("t14", PRE, {}, [
    {"tool": "remove_reminder", "args": {"reminder_id": rid_of("bathing dress")}, "ok": True, "result": "x", "error": None}], None), "PASS")

# different clock: device clock one day later -> 'tomorrow' moves
s = Sim()
s.now = NOW + 86400
s.clock()
s.add("Buy chocolate milk", L(2026, 5, 17, 17))
check("t02 follows device clock", run("t02_add_tomorrow_5pm_milk", s), "PASS")

# DST helper vs zoneinfo when available
try:
    from zoneinfo import ZoneInfo
    from datetime import datetime
    tz = ZoneInfo("America/Los_Angeles")
    bad = 0
    for t in range(1700000000, 1900000000, 3 * 3600 + 1234):
        d = datetime.fromtimestamp(t, tz)
        l = V.local_dt(t)
        if (d.year, d.month, d.day, d.hour, d.minute) != (l.year, l.month, l.day, l.hour, l.minute):
            bad += 1
    check("LA tz matches zoneinfo", bad, 0)
except Exception as e:  # pragma: no cover
    print("zoneinfo unavailable:", e)

# speed
t0 = time.time()
for _ in range(200):
    s = Sim()
    s.add("Renew passport", L(2026, 5, 27, 10))
    run("t01_add_passport_date", s)
print("avg verify+sim ms:", round((time.time() - t0) / 200 * 1000, 2))

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
