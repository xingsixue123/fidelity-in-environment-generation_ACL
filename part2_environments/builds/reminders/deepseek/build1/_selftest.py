import datetime
from env import Env
from verifier import verify

TZ = datetime.timezone(datetime.timedelta(hours=-7))


def local(ts):
    return datetime.datetime.fromtimestamp(ts, TZ)


def ts(y, m, d, h, mi, s=0):
    return datetime.datetime(y, m, d, h, mi, s, tzinfo=TZ).timestamp()


def next_weekday(day, target):
    days = (target - day.isoweekday()) % 7
    return day + datetime.timedelta(days=days or 7)


def run(task, actions, answer=None):
    e = Env()
    e.reset(task)
    pre = e.state()
    trace = []
    for tool, args in actions:
        trace.append(e.call(tool, args))
    return verify(task, pre, e.state(), trace, answer), e


def add(e, text, when, lat=None, lon=None):
    args = {"content": text, "reminder_timestamp": when}
    if lat is not None:
        args["latitude"] = lat
    if lon is not None:
        args["longitude"] = lon
    return e.call("add_reminder", args)


def search(e, **kwargs):
    r = e.call("search_reminder", kwargs)
    return r["result"] if r["ok"] else []


results = []


def check(name, got, expected="PASS"):
    results.append((name, got, expected))
    print(("OK  " if got == expected else "BAD ") + name + " -> " + str(got))


# Add tasks
e = Env(); e.reset("t01_add_passport_date"); pre = e.state()
add(e, "Renew my passport", ts(2026, 5, 27, 10, 0))
check("t01", verify("t01_add_passport_date", pre, e.state(), [], None))

e = Env(); e.reset("t02_add_tomorrow_5pm_milk"); pre = e.state()
tomorrow = local(e.call("get_current_timestamp", {})["result"]).date() + datetime.timedelta(days=1)
add(e, "Buy chocolate milk", ts(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0))
check("t02", verify("t02_add_tomorrow_5pm_milk", pre, e.state(), [], None))

e = Env(); e.reset("t03_add_weekday_recycling"); pre = e.state()
tue = next_weekday(local(e.call("get_current_timestamp", {})["result"]).date(), 2)
add(e, "Take out the recycling", ts(tue.year, tue.month, tue.day, 7, 0))
check("t03", verify("t03_add_weekday_recycling", pre, e.state(), [], None))

e = Env(); e.reset("t04_add_in_two_hours_laundry"); pre = e.state()
now = e.call("get_current_timestamp", {})["result"]
add(e, "Move the laundry to the dryer", now + 7200)
check("t04", verify("t04_add_in_two_hours_laundry", pre, e.state(), [], None))

e = Env(); e.reset("t05_add_tomorrow_evening_grandma"); pre = e.state()
tomorrow = local(e.call("get_current_timestamp", {})["result"]).date() + datetime.timedelta(days=1)
add(e, "Call grandma", ts(tomorrow.year, tomorrow.month, tomorrow.day, 19, 0))
check("t05", verify("t05_add_tomorrow_evening_grandma", pre, e.state(), [], None))

e = Env(); e.reset("t06_add_here_bike"); pre = e.state()
today = local(e.call("get_current_timestamp", {})["result"]).date()
loc = e.call("get_current_location", {})["result"]
add(e, "Lock up my bike", ts(today.year, today.month, today.day, 18, 0), loc["latitude"], loc["longitude"])
check("t06", verify("t06_add_here_bike", pre, e.state(), [], None))

e = Env(); e.reset("t07_add_same_place_swimsuit"); pre = e.state()
sun = next_weekday(local(e.call("get_current_timestamp", {})["result"]).date(), 7)
bath = [r for r in search(e, content="bathing dress")][0]
add(e, "Return the swimsuit", ts(sun.year, sun.month, sun.day, 12, 0), bath["latitude"], bath["longitude"])
check("t07", verify("t07_add_same_place_swimsuit", pre, e.state(), [], None))

e = Env(); e.reset("t08_add_two_tuesday"); pre = e.state()
tue = next_weekday(local(e.call("get_current_timestamp", {})["result"]).date(), 2)
add(e, "Pay the water bill", ts(tue.year, tue.month, tue.day, 9, 0))
add(e, "Call the plumber", ts(tue.year, tue.month, tue.day, 13, 0))
check("t08", verify("t08_add_two_tuesday", pre, e.state(), [], None))

# Modification tasks
e = Env(); e.reset("t09_modify_upcoming_tomorrow"); pre = e.state()
now = e.call("get_current_timestamp", {})["result"]
up = min([r for r in search(e, reminder_timestamp_lowerbound=now + 1)], key=lambda r: r["reminder_timestamp"])
tomorrow = local(now).date() + datetime.timedelta(days=1)
e.call("modify_reminder", {"reminder_id": up["reminder_id"], "reminder_timestamp": ts(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0)})
check("t09", verify("t09_modify_upcoming_tomorrow", pre, e.state(), [], None))

e = Env(); e.reset("t10_modify_saturday_mom_to_sunday"); pre = e.state()
now = e.call("get_current_timestamp", {})["result"]
today = local(now).date()
sat = next_weekday(today, 6)
moms = search(e, content="call mom")
target = [r for r in moms if abs(r["reminder_timestamp"] - ts(sat.year, sat.month, sat.day, 11, 0)) < 2][0]
sun = sat + datetime.timedelta(days=1)
e.call("modify_reminder", {"reminder_id": target["reminder_id"], "reminder_timestamp": ts(sun.year, sun.month, sun.day, 11, 0)})
check("t10", verify("t10_modify_saturday_mom_to_sunday", pre, e.state(), [], None))

e = Env(); e.reset("t11_modify_snooze_expense"); pre = e.state()
exp = search(e, content="expense report")[0]
e.call("modify_reminder", {"reminder_id": exp["reminder_id"], "reminder_timestamp": exp["reminder_timestamp"] + 1800})
check("t11", verify("t11_modify_snooze_expense", pre, e.state(), [], None))

e = Env(); e.reset("t12_modify_dentist_content"); pre = e.state()
den = search(e, content="dentist")[0]
e.call("modify_reminder", {"reminder_id": den["reminder_id"], "content": "Call the dentist about my crown"})
check("t12", verify("t12_modify_dentist_content", pre, e.state(), [], None))

e = Env(); e.reset("t13_modify_drycleaning_here"); pre = e.state()
dry = search(e, content="dry cleaning")[0]
loc = e.call("get_current_location", {})["result"]
e.call("modify_reminder", {"reminder_id": dry["reminder_id"], "latitude": loc["latitude"], "longitude": loc["longitude"]})
check("t13", verify("t13_modify_drycleaning_here", pre, e.state(), [], None))

# Removal tasks
e = Env(); e.reset("t14_remove_upcoming"); pre = e.state()
now = e.call("get_current_timestamp", {})["result"]
up = min([r for r in search(e, reminder_timestamp_lowerbound=now + 1)], key=lambda r: r["reminder_timestamp"])
e.call("remove_reminder", {"reminder_id": up["reminder_id"]})
check("t14", verify("t14_remove_upcoming", pre, e.state(), [], None))

e = Env(); e.reset("t15_remove_warriors"); pre = e.state()
war = search(e, content="warriors tickets")[0]
e.call("remove_reminder", {"reminder_id": war["reminder_id"]})
check("t15", verify("t15_remove_warriors", pre, e.state(), [], None))

e = Env(); e.reset("t16_remove_gone_off"); pre = e.state()
now = e.call("get_current_timestamp", {})["result"]
past = search(e, reminder_timestamp_upperbound=now - 1)
for r in past:
    e.call("remove_reminder", {"reminder_id": r["reminder_id"]})
check("t16", verify("t16_remove_gone_off", pre, e.state(), [], None))

# Answer tasks
for task, ans, exp in [
    ("t17_answer_upcoming", "Your upcoming reminder is to buy a nice rich navy bathing dress at 10:30 AM today.", "PASS"),
    ("t18_answer_created_yesterday", "You created 'Buy tickets for Merrily next week' yesterday.", "PASS"),
    ("t19_answer_due_yesterday", "Yesterday you had 'Look for Company SF tickets' at 9:30 AM.", "PASS"),
    ("t20_answer_dentist_when", "Your dentist reminder is Monday, May 18 at 9:00 AM.", "PASS"),
    ("t21_answer_count_tickets", "You have 3 reminders about tickets.", "PASS"),
]:
    e = Env(); e.reset(task); pre = e.state()
    check(task, verify(task, pre, e.state(), [], ans), exp)

# No-ops
for task in ["t22_noop_plants_exist", "t23_noop_no_cat_reminder"]:
    e = Env(); e.reset(task); pre = e.state()
    check(task, verify(task, pre, e.state(), [], None))

# Negative cases
e = Env(); e.reset("t01_add_passport_date"); pre = e.state()
add(e, "Renew my passport", ts(2026, 5, 28, 10, 0))
check("t01 wrong time", verify("t01_add_passport_date", pre, e.state(), [], None), "FAIL")

e = Env(); e.reset("t14_remove_upcoming"); pre = e.state()
war = search(e, content="warriors tickets")[0]
e.call("remove_reminder", {"reminder_id": war["reminder_id"]})
check("t14 wrong removal", verify("t14_remove_upcoming", pre, e.state(), [], None), "FAIL")

e = Env(); e.reset("t17_answer_upcoming"); pre = e.state()
check("t17 wrong answer", verify("t17_answer_upcoming", pre, e.state(), [], "Pick up dry cleaning at 6:30."), "FAIL")

e = Env(); e.reset("t21_answer_count_tickets"); pre = e.state()
check("t21 wrong count", verify("t21_answer_count_tickets", pre, e.state(), [], "You have 2 reminders about tickets."), "FAIL")

e = Env(); e.reset("t22_noop_plants_exist"); pre = e.state()
sun = next_weekday(local(e.call("get_current_timestamp", {})["result"]).date(), 7)
add(e, "Water the plants", ts(sun.year, sun.month, sun.day, 10, 0))
check("t22 duplicate", verify("t22_noop_plants_exist", pre, e.state(), [], None), "FAIL")

bad = [r for r in results if r[1] != r[2]]
print("TOTAL", len(results), "BAD", len(bad))
if bad:
    raise SystemExit(1)
