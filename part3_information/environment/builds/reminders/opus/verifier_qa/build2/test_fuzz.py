import random, json, time, sys
sys.path.insert(0, '.')
import verifier; verifier._DEBUG = True
from verifier import verify
from env import Env
random.seed(7)
frags = ["navy bathing dress", "Merrily", "Company SF", "Warriors game", "library books", "3", "three", "13", "one",
         "10:30 AM", "8:30 AM", "9:29", "May 18", "5/18", "2026-05-18T09:00Z", "the 18th", "Monday", "today",
         "tomorrow", "in an hour", "3 days from now", "created", "already went off", "not", "no reminders",
         "(", ")", ":", "\n1. ", "\n- ", "|", "—", ",", ".", "noon", "half past ten", "at 9", "UTC", "pm",
         "hasn't", "don't forget", "Call mom", "dentist", "tickets", "and", "but", "which", "it", "ago", "¿", "é", "аб",
         "**", "_", "#", "24/7", "99:99", "13/45", "0/0", "2026-13-45", "Feb 30", "at 25", "35 PM"]
tasks = [t for t in json.load(open('<data>/pre_state_index.json'))]
t0 = time.time(); n = 0; worst = 0
for task in tasks:
    e = Env(); e.reset(task); pre = e.state()
    for _ in range(400):
        a = " ".join(random.choice(frags) for _ in range(random.randint(1, 25)))
        s = time.time(); verify(task, pre, pre, [], a); worst = max(worst, time.time() - s); n += 1
tools = list(Env.TOOLS) + ["bogus"]
vals = [None, 0, 1, -1, 1.5, 1e300, float("inf"), "", "x", "NOT_GIVEN", True, [], {}, 1778862600, 37.3, -122.0,
        "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", 10**30]
keys = ["content", "reminder_timestamp", "latitude", "longitude", "reminder_id", "timestamp", "year", "month", "day",
        "hour", "minute", "second", "weeks", "days", "hours", "minutes", "seconds", "creation_timestamp_lowerbound",
        "reminder_timestamp_upperbound", "zzz"]
for i in range(3000):
    task = random.choice(tasks); e = Env(); e.reset(task); pre = e.state(); trace = []
    for _ in range(random.randint(0, 8)):
        args = {random.choice(keys): random.choice(vals) for _ in range(random.randint(0, 5))}
        r = e.call(random.choice(tools), args)
        json.dumps(r, allow_nan=False)
        assert set(r) == {"tool", "args", "ok", "result", "error"}
        trace.append(r)
    post = e.state(); json.dumps(post, allow_nan=False)
    verify(task, pre, post, trace, random.choice([None, "", "3", "navy bathing dress"])); n += 1
print(n, "fuzz verifications, no exceptions; worst single verify %.3fs; total %.1fs" % (worst, time.time() - t0))
