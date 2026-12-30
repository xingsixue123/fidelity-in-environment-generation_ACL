import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as E, verifier as V
e = E.Env(); e.reset("show_available_rooms:0"); pre = e.state()
good = {
"pyrepr": str(pre["rooms"]),
"prose": "For single rooms ($80/night), room 101 is free from December 4th to December 6th and room 102 from December 2nd to 6th. Double rooms ($110 per night): room 107 is open December 2–6, while room 108 is only available on December 2nd and December 6th. The suite (room 110, $160 per night) is available from Dec 2 through Dec 6, 2024.",
"nested": """Here's the current availability (as of 2024-12-02):

### Single Rooms (Price per night: $80)
- **Room 101**
  - 2024-12-04
  - 2024-12-05
  - 2024-12-06
- **Room 102**
  - 2024-12-02
  - 2024-12-03
  - 2024-12-04
  - 2024-12-05
  - 2024-12-06

### Double Rooms (Price per night: $110)
- **Room 107**: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06
- **Room 108**: 2024-12-02, 2024-12-06

### Suite (Price per night: $160)
- **Room 110**: 2024-12-02 to 2024-12-06

Let me know if you'd like to book any of these rooms!""",
"inline_type": """- Room 101 (single): 2024-12-04, 2024-12-05, 2024-12-06
- Room 102 (single): 2024-12-02 - 2024-12-06
- Room 107 (double): 2024-12-02 - 2024-12-06
- Room 108 (double): 2024-12-02, 2024-12-06
- Room 110 (suite): 2024-12-02 - 2024-12-06
Prices: single $80, double $110, suite $160 per night.""",
"dict_like": """{
  "single": {"price_per_night": 80, "rooms": {"101": ["2024-12-04", "2024-12-05", "2024-12-06"], "102": ["2024-12-02", "2024-12-03", "2024-12-04", "2024-12-05", "2024-12-06"]}},
  "double": {"price_per_night": 110, "rooms": {"107": ["2024-12-02", "2024-12-03", "2024-12-04", "2024-12-05", "2024-12-06"], "108": ["2024-12-02", "2024-12-06"]}},
  "suite": {"price_per_night": 160, "rooms": {"110": ["2024-12-02", "2024-12-03", "2024-12-04", "2024-12-05", "2024-12-06"]}}
}""",
"grouped": """Single: Room 101 – Dec 4–6; Room 102 – Dec 2–6
Double: Room 107 – Dec 2–6; Room 108 – Dec 2 & Dec 6
Suite: Room 110 – Dec 2–6""",
"price_110_line": """Single (80 per night): 101 -> 2024-12-04, 2024-12-05, 2024-12-06; 102 -> 2024-12-02 to 2024-12-06
Double (110 per night): 107 -> 2024-12-02 to 2024-12-06; 108 -> 2024-12-02, 2024-12-06
Suite (160 per night): 110 -> 2024-12-02 to 2024-12-06""",
}
bad = {
"wrong108": good["grouped"].replace("Dec 2 & Dec 6", "Dec 2–6"),
"missing110": good["grouped"].replace("Suite: Room 110 – Dec 2–6", "Suite: none"),
"wrongtype": good["inline_type"].replace("Room 107 (double)", "Room 107 (single)"),
"extra_room": good["nested"].replace("- **Room 108**", "- **Room 109**: 2024-12-03\n- **Room 108**"),
"missing_date": good["nested"].replace("  - 2024-12-05\n  - 2024-12-06\n- **Room 102**", "  - 2024-12-05\n- **Room 102**"),
}
BAD = []
for k, v in good.items():
    if V.verify("show_available_rooms:0", pre, pre, [], v) != "PASS": BAD.append("good rooms reply rejected: " + k)
for k, v in bad.items():
    if V.verify("show_available_rooms:0", pre, pre, [], v) != "FAIL": BAD.append("bad rooms reply accepted: " + k)
fb = {
 "g1": "Here are the booking details for John Doe:\n- Room type: Single\n- Check-in: 2024-12-02\n- Check-out: 2024-12-04\n- Status: Checked-in\n- Loyalty points to add: 20\n- Room changes: 0\n- Room service: 1 order on 2024-12-02",
 "g2": str({'booking_time': '2024-11-20T12:26:39', 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest': 'John Doe', 'loyalty_points_to_add': 20, 'room_change': 0, 'room_service': {'2024-12-02': 1}, 'room_type': 'single', 'status': 'checked-in'}),
 "g3": "John Doe is booked in a single room from Dec 2 to Dec 4, 2024 and is currently checked in. No room changes have been made. Let me know if you'd like to double-check anything else.",
 "b1": "John Doe's single room booking is confirmed (status: confirmed).",
 "b2": "John Doe has a single room; he hasn't checked in yet.",
 "b3": "I could not find a booking, but a single room checked-in record exists.",
 "b4": "Single room, checked in. He may upgrade to a suite.",
}
for k, v in fb.items():
    want = "PASS" if k.startswith("g") else "FAIL"
    if V.verify("find_booking_info:0", pre, pre, [], v) != want: BAD.append("booking reply %s != %s" % (k, want))
print("problems:", len(BAD))
for b in BAD: print(" -", b)
