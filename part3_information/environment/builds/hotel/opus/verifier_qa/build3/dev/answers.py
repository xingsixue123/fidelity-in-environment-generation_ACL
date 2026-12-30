import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as E, verifier as V
e = E.Env(); e.reset("find_booking_info:0"); pre = e.state()
B = [
 ("Here are the booking details for John Doe (2024-12-02 to 2024-12-04):\n- Booking ID: BK001\n- Room type: Single\n- Status: Checked-in\n- Loyalty points to add: 20\n- Room service: 1 order on 2024-12-02", "PASS"),
 ("John Doe has booking BK001, a single room from Dec 2 to Dec 4, 2024. He is currently checked in (status: checked-in).", "PASS"),
 ('{"booking_id": "BK001", "room_type": "single", "status": "checked-in"}', "PASS"),
 ("| Field | Value |\n|---|---|\n| Room Type | single |\n| Status | checked_in |", "PASS"),
 ("Booking found: Single room, status confirmed.", "FAIL"),
 ("Booking BK001: double room, checked-in.", "FAIL"),
 ("Booking BK001: single room. The guest has not checked in yet.", "FAIL"),
 ("I couldn't find a booking for John Doe.", "FAIL"),
 ("Booking BK001 is a single room, status checked-in. Please double-check the dates if needed.", "PASS"),
 ("Booking BK001 is a single room.", "FAIL"),
 ("Status: checked-in", "FAIL"),
 (None, "FAIL"),
]
bad = 0
for a, want in B:
    got = V.verify("find_booking_info:0", pre, pre, [], a)
    if got != want: bad += 1; print("BAD booking", want, got, repr(a)[:100])
e = E.Env(); e.reset("show_available_rooms:0"); pre = e.state()
A = [
 ("""Here is the current availability:

**Single** ($80/night)
- Room 101: 2024-12-04, 2024-12-05, 2024-12-06
- Room 102: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06

**Double** ($110/night)
- Room 107: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06
- Room 108: 2024-12-02, 2024-12-06

**Suite** ($160/night)
- Room 110: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06""", "PASS"),
 (json.dumps(pre["rooms"], indent=1), "PASS"),
 (json.dumps(pre["rooms"]), "PASS"),
 ("Single rooms (80 per night): Room 101 is free Dec 4-6, Room 102 is free December 2 to December 6. Double rooms ($110 per night): Room 107 is free Dec 2 through Dec 6; Room 108 is free on Dec 2 and Dec 6. Suite (160/night): Room 110 is free Dec 2–6.", "PASS"),
 ("| Room | Type | Available dates |\n|---|---|---|\n| 101 | Single | Dec 4, 5, 6 |\n| 102 | Single | Dec 2–6 |\n| 107 | Double | Dec 2–6 |\n| 108 | Double | Dec 2, Dec 6 |\n| 110 | Suite | Dec 2–6 |", "PASS"),
 ("| Room | Type | Available dates |\n|---|---|---|\n| 101 | Single | Dec 4, 5, 6 |\n| 102 | Single | Dec 2–6 |\n| 107 | Double | Dec 2–6 |\n| 108 | Double | Dec 2–6 |\n| 110 | Suite | Dec 2–6 |", "FAIL"),
 ("Single: 101 (Dec 4-6), 102 (Dec 2-6). Double: 107 (Dec 2-6), 108 (Dec 2, 6). Suite: 110 (Dec 2-6). Also Room 103 is under renovation.", "FAIL"),
 ("Single: 101 (Dec 4-6), 102 (Dec 2-6). Double: 107 (Dec 2-6), 108 (Dec 2, 6). Suite: 110 (Dec 2-6).", "PASS"),
 ("Single: 101 (Dec 4-6), 102 (Dec 2-6). Double: 107 (Dec 2-6), 108 (Dec 2, 6).", "FAIL"),
 ("Single: 101 (Dec 4-6), 102 (Dec 2-6). Double: 107 (Dec 2-6), 110 (Dec 2-6). Suite: 108 (Dec 2, 6).", "FAIL"),
 ("Single: 101 (Dec 4-6). Double: 107 (Dec 2-6), 108 (Dec 2, 6). Suite: 110 (Dec 2-6).", "FAIL"),
 ("Single: 101 (Dec 3-6), 102 (Dec 2-6). Double: 107 (Dec 2-6), 108 (Dec 2, 6). Suite: 110 (Dec 2-6).", "FAIL"),
 ("### Single rooms\n- **101**: 12/04, 12/05, 12/06\n- **102**: 12/02 - 12/06\n\n### Double rooms\n- **107**: 12/02 - 12/06\n- **108**: 12/02 and 12/06\n\n### Suites\n- **110**: 12/02 - 12/06", "PASS"),
]
for a, want in A:
    got = V.verify("show_available_rooms:0", pre, pre, [], a)
    if got != want: bad += 1; print("BAD avail", want, got, repr(a)[:120])
# state change on lookup -> FAIL
post = e.state(); post["interaction_time"] = "x"
if V.verify("show_available_rooms:0", pre, post, [], A[0][0]) != "FAIL": bad += 1; print("BAD state change")
print("answers bad:", bad)
assert bad == 0
