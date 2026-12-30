"""Reply grading for the two lookup tasks."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as envmod, verifier

e = envmod.Env(); e.reset("show_available_rooms:0"); pre = e.state()
ok_answers = [
"""Here is the current availability:

**Single** ($80/night)
- Room 101: December 4, 5, and 6
- Room 102: December 2–6

**Double** ($110/night)
- Room 107: Dec 2 - Dec 6
- Room 108: Dec 2 and Dec 6

**Suite** ($160/night)
- Room 110: 2024-12-02 to 2024-12-06""",
json.dumps(pre["rooms"]),
json.dumps(pre["rooms"], indent=4),
"""| Room type | Room | Free dates |
|---|---|---|
| single | 101 | 2024-12-04, 2024-12-05, 2024-12-06 |
| single | 102 | 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06 |
| double | 107 | 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06 |
| double | 108 | 2024-12-02, 2024-12-06 |
| suite | 110 | 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06 |""",
"""Single rooms (price per night: 80):
  101:
    - 2024-12-04
    - 2024-12-05
    - 2024-12-06
  102:
    - 2024-12-02
    - 2024-12-03
    - 2024-12-04
    - 2024-12-05
    - 2024-12-06
Double rooms (price per night: 110):
  107: 2024-12-02 through 2024-12-06
  108: 2024-12-02, 2024-12-06
Suites (price per night: 160):
  110: 12/02 - 12/06""",
"""1. Single room 101 is available on December 4th, 5th and 6th; single room 102 from December 2nd to December 6th.
2. Double room 107 is free December 2-6, while double room 108 is free only on December 2 and December 6.
3. Suite room 110 is open from 2024-12-02 through 2024-12-06.""",
]
bad_answers = [
    "There are single, double and suite rooms available.",
    ok_answers[0].replace("- Room 108: Dec 2 and Dec 6", "- Room 108: Dec 2 to Dec 6"),
    ok_answers[0].replace("- Room 101: December 4, 5, and 6\n", ""),
    ok_answers[0] + "\n- Room 109: Dec 3",
    ok_answers[0].replace("**Suite** ($160/night)\n", ""),
    ok_answers[0].replace("**Double** ($110/night)\n- Room 107: Dec 2 - Dec 6\n", "- Room 107: Dec 2 - Dec 6\n**Double** ($110/night)\n"),
    None, "",
]
fails = []
for i, a in enumerate(ok_answers):
    r = verifier.verify("show_available_rooms:0", pre, pre, [], a)
    if r != "PASS": fails.append(("ok", i, r))
for i, a in enumerate(bad_answers):
    r = verifier.verify("show_available_rooms:0", pre, pre, [], a)
    if r != "FAIL": fails.append(("bad", i, r))

e.reset("find_booking_info:0"); pre = e.state()
ok_b = [
    "Booking found for John Doe: **Room type:** Single | **Status:** Checked-in | Check-in 2024-12-02, check-out 2024-12-04.",
    json.dumps(pre["bookings"]["BK001"]),
    "John Doe's reservation (2024-12-02 to 2024-12-04) is for a single room, and he is already checked in. It was booked on 2024-11-20.",
    "The reservation status is checked-in; it was booked on 2024-11-20. Room type: single.",
]
bad_b = [
    "John Doe has a double room, checked in.",
    "Room type: single. Status: confirmed.",
    "Single room; the guest has not checked in yet.",
    "No booking was found for John Doe.",
    "John Doe has a booking for a single room.",
    None,
]
for i, a in enumerate(ok_b):
    r = verifier.verify("find_booking_info:0", pre, pre, [], a)
    if r != "PASS": fails.append(("ok_b", i, r))
for i, a in enumerate(bad_b):
    r = verifier.verify("find_booking_info:0", pre, pre, [], a)
    if r != "FAIL": fails.append(("bad_b", i, r))
for f in fails: print("FAIL:", f)
print("OK" if not fails else f"{len(fails)} failures")
