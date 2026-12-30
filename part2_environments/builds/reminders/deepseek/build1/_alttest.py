import datetime
from env import Env
from verifier import verify

TZ = datetime.timezone(datetime.timedelta(hours=-7))


def local(ts):
    return datetime.datetime.fromtimestamp(ts, TZ)


def ts(y, m, d, h, mi):
    return datetime.datetime(y, m, d, h, mi, tzinfo=TZ).timestamp()


def setup(task):
    e = Env(); e.reset(task)
    return e, e.state()


def add(e, text, when, lat=None, lon=None):
    args = {"content": text, "reminder_timestamp": when}
    if lat is not None:
        args["latitude"] = lat
        args["longitude"] = lon
    return e.call("add_reminder", args)


def search(e, **kwargs):
    return e.call("search_reminder", kwargs)["result"]


checks = []


def check(name, cond):
    checks.append(cond)
    print(("OK  " if cond else "BAD ") + name)


# t05 8pm
e, pre = setup("t05_add_tomorrow_evening_grandma")
t = local(e.call("get_current_timestamp", {})["result"]).date() + datetime.timedelta(days=1)
add(e, "Call grandmother", ts(t.year, t.month, t.day, 20, 0))
check("t05 8pm", verify("t05_add_tomorrow_evening_grandma", pre, e.state(), [], None) == "PASS")

# t06 bicycle
e, pre = setup("t06_add_here_bike")
today = local(e.call("get_current_timestamp", {})["result"]).date()
loc = e.call("get_current_location", {})["result"]
add(e, "Secure my bicycle", ts(today.year, today.month, today.day, 18, 0), loc["latitude"], loc["longitude"])
check("t06 bicycle", verify("t06_add_here_bike", pre, e.state(), [], None) == "PASS")

# t12 negated old wording
e, pre = setup("t12_modify_dentist_content")
den = search(e, content="dentist")[0]
e.call("modify_reminder", {"reminder_id": den["reminder_id"],
                           "content": "Call the dentist about my crown, not to reschedule the cleaning"})
check("t12 negation", verify("t12_modify_dentist_content", pre, e.state(), [], None) == "PASS")

# t09 remove + re-add equivalent
e, pre = setup("t09_modify_upcoming_tomorrow")
now = e.call("get_current_timestamp", {})["result"]
up = min([r for r in search(e, reminder_timestamp_lowerbound=now + 1)], key=lambda r: r["reminder_timestamp"])
tomorrow = local(now).date() + datetime.timedelta(days=1)
e.call("remove_reminder", {"reminder_id": up["reminder_id"]})
add(e, up["content"], ts(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0),
    up["latitude"], up["longitude"])
check("t09 replace", verify("t09_modify_upcoming_tomorrow", pre, e.state(), [], None) == "PASS")

# t10 moving the other mom should fail
e, pre = setup("t10_modify_saturday_mom_to_sunday")
now = e.call("get_current_timestamp", {})["result"]
today = local(now).date()
sat = today + datetime.timedelta(days=(6 - today.isoweekday()) % 7)
moms = search(e, content="call mom")
wrong = [r for r in moms if abs(r["reminder_timestamp"] - ts(sat.year, sat.month, sat.day, 11, 0)) > 2][0]
sun = sat + datetime.timedelta(days=1)
e.call("modify_reminder", {"reminder_id": wrong["reminder_id"],
                           "reminder_timestamp": ts(sun.year, sun.month, sun.day, 11, 0)})
check("t10 wrong mom", verify("t10_modify_saturday_mom_to_sunday", pre, e.state(), [], None) == "FAIL")

# t13 wrong place
e, pre = setup("t13_modify_drycleaning_here")
dry = search(e, content="dry cleaning")[0]
e.call("modify_reminder", {"reminder_id": dry["reminder_id"],
                           "latitude": 1.0, "longitude": 2.0})
check("t13 wrong place", verify("t13_modify_drycleaning_here", pre, e.state(), [], None) == "FAIL")

# t20 answer variants
for ans in ["May 18 at 9 AM", "Monday, 9:00 AM", "It is on 5/18 at 9 in the morning", "2026-05-18 09:00", "May 18 at 9:00am", "Monday the 18th at 9am", "May 18 at 9 a.m."]:
    e, pre = setup("t20_answer_dentist_when")
    check("t20 " + ans, verify("t20_answer_dentist_when", pre, e.state(), [], ans) == "PASS")

# t21 number variants
for ans in ["3", "Three reminders", "You have 3 relevant reminders."]:
    e, pre = setup("t21_answer_count_tickets")
    check("t21 " + ans, verify("t21_answer_count_tickets", pre, e.state(), [], ans) == "PASS")

# Answer tasks with state change should fail.
e, pre = setup("t17_answer_upcoming")
add(e, "Random", ts(2026, 5, 20, 12, 0))
check("t17 side effect", verify("t17_answer_upcoming", pre, e.state(), [], "bathing dress") == "FAIL")

print("BAD", checks.count(False))
if not all(checks):
    raise SystemExit(1)
