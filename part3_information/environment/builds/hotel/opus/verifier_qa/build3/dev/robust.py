import json, os, sys, time, copy, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as E, verifier as V
T = V._tasks()
e = E.Env(); e.reset("show_available_rooms:0"); pre = e.state()
extra = [
 ("Single:\n- Room 101: Dec 4–6 (booked Dec 2–3)\n- Room 102: Dec 2–6\nDouble:\n- Room 107: Dec 2–6\n- Room 108: Dec 2 and Dec 6 (not available Dec 3–5)\nSuite:\n- Room 110: December 2nd, 3rd, 4th, 5th, and 6th", "PASS"),
 ("1. Single room ($80 per night)\n   - 101: December 4, 5 and 6\n   - 102: December 2 through December 6\n2. Double room (110 per night)\n   - 107: 2024-12-02 to 2024-12-06\n   - 108: 2024-12-02, 2024-12-06\n3. Suite (160 per night)\n   - 110: 2024-12-02 – 2024-12-06", "PASS"),
 ("Single rooms: 101, 102. Double rooms: 107, 108. Suite: 110.", "FAIL"),
]
bad = 0
for a, want in extra:
    got = V.verify("show_available_rooms:0", pre, pre, [], a)
    if got != want: bad += 1; print("BAD", want, got, a[:80])
# garbage never raises
junk = [None, 1, "x", [], {}, {"bookings": None}, {"interaction_time": "bad"}]
for tid in list(T)[:50] + ["nope"]:
    for p in junk:
        for tr in (None, "x", [None, 1, {"tool": "book_room", "ok": True, "result": True, "args": "{bad"}]):
            r = V.verify(tid, p, p, tr, 5)
            assert r in ("PASS", "FAIL")
# env never crashes on junk
for tid in list(T)[:20]:
    e = E.Env(); e.reset(tid)
    for tool in list(E.SCHEMAS) + ["zzz", None, 3]:
        for args in (None, {}, [], "s", {"guest_name": None}, {"guest_name": "John Doe", "x": 1},
                     {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": 1.5}]},
                     {"order_type": "dining", "order_items": [{"name": "coffee", "quantity": -1}]}):
            r = e.call(tool, args)
            json.dumps(r)
            assert set(r) == {"tool", "args", "ok", "result", "error"}
# timing
t0 = time.time(); n = 0
for tid, t in T.items():
    e = E.Env(); e.reset(tid); p = e.state()
    calls = [] if t["action"] in ("find_booking_info", "show_available_rooms") else [(t["action"], t["known"])]
    tr = [e.call(a, b) for a, b in calls]
    V.verify(tid, p, e.state(), tr, "ok"); n += 1
assert bad == 0
print("bad", bad, "avg ms per verify+episode: %.2f" % ((time.time() - t0) * 1000 / n))
