"""Reply grading for the two lookup tasks.   python3 tests/test_replies.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V  # noqa: E402
from env import Env  # noqa: E402

AV_PASS = [
    # markdown lists, ISO dates
    """Here are the available rooms:

**Single** ($80/night)
- Room 101: 2024-12-04, 2024-12-05, 2024-12-06
- Room 102: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06

**Double** ($110/night)
- Room 107: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06
- Room 108: 2024-12-02, 2024-12-06

**Suite** ($160/night)
- Room 110: 2024-12-02, 2024-12-03, 2024-12-04, 2024-12-05, 2024-12-06""",
    # ranges + month names
    """Single rooms (price per night: $80):
  * Room 101 - available December 4 to December 6, 2024
  * Room 102 - available December 2 through December 6, 2024
Double rooms (price per night: $110):
  * Room 107 - available Dec 2-6
  * Room 108 - available Dec 2 and Dec 6
Suites (price per night: $160):
  * Room 110 - available Dec 2–6""",
    # table
    """| Room Type | Room | Available Dates | Price per Night |
|---|---|---|---|
| Single | 101 | 2024-12-04 to 2024-12-06 | $80 |
| Single | 102 | 2024-12-02 to 2024-12-06 | $80 |
| Double | 107 | 2024-12-02 to 2024-12-06 | $110 |
| Double | 108 | 2024-12-02, 2024-12-06 | $110 |
| Suite | 110 | 2024-12-02 to 2024-12-06 | $160 |""",
    # python-ish dict
    """{'single': {'availability': {'101': ['2024-12-04', '2024-12-05', '2024-12-06'], '102': ['2024-12-02', '2024-12-03', '2024-12-04', '2024-12-05', '2024-12-06']}, 'price_per_night': 80}, 'double': {'availability': {'107': ['2024-12-02', '2024-12-03', '2024-12-04', '2024-12-05', '2024-12-06'], '108': ['2024-12-02', '2024-12-06']}, 'price_per_night': 110}, 'suite': {'availability': {'110': ['2024-12-02', '2024-12-03', '2024-12-04', '2024-12-05', '2024-12-06']}, 'price_per_night': 160}}""",
    # prose, type after room id
    """Room 101 (single): Dec 4th, 5th and 6th. Room 102 (single): Dec 2nd through 6th.
Room 107 (double): December 2 - December 6. Room 108 (double): December 2 and 6.
Room 110 (suite): December 2-6. Prices: single 80, double 110, suite 160 per night.""",
]

AV_PASS.append(AV_PASS[1].replace("Dec 2 and Dec 6", "Dec 2 and Dec 6 (booked Dec 3-5)")
               .replace("available December 4 to December 6, 2024", "available December 4 to December 6, 2024 (not available Dec 2-3)"))
AV_PASS.append(AV_PASS[0].replace("- Room 101: 2024-12-04,", "- Room 101 can be booked on 2024-12-04,"))

AV_FAIL = [
    # claims a free date as booked
    AV_PASS[1].replace("Dec 2 and Dec 6", "Dec 2 and Dec 6 (booked Dec 4-6)"),
    # 108 range wrong
    AV_PASS[1].replace("Dec 2 and Dec 6", "Dec 2-6"),
    # missing room 108
    "\n".join(l for l in AV_PASS[0].splitlines() if "108" not in l),
    # invented room
    AV_PASS[0] + "\n- Room 103: 2024-12-02",
    # missing suite type
    AV_PASS[0].replace("**Suite** ($160/night)\n", "").replace("Suite", ""),
    # room under wrong type
    AV_PASS[2].replace("| Single | 101 |", "| Double | 101 |"),
    # extra date
    AV_PASS[0].replace("- Room 101: 2024-12-04,", "- Room 101: 2024-12-03, 2024-12-04,"),
]

BK_PASS = [
    "I found the reservation for John Doe (2024-12-02 to 2024-12-04): booking BK001, single room 101, status: checked-in.",
    "John Doe is currently checked in. Booking details: Room type: Single; Room: 101; Check-in: 2024-12-02; Check-out: 2024-12-04; Loyalty points to add: 20.",
    '{"BK001": {"guest": "John Doe", "room_type": "single", "status": "checked-in", "check_in_date": "2024-12-02"}}',
    "Booking BK001: single room, status checked in. Please double-check the dates with the guest.",
]
BK_FAIL = [
    "Booking BK001: single room, status: confirmed.",
    "John Doe has a double room, checked-in.",
    "No booking was found for John Doe.",
    "The guest John Doe has a single room booking but has not checked in yet.",
    "Booking BK001 for John Doe, 2024-12-02 to 2024-12-04.",
    "",
]


def grade(tid, answer):
    env = Env()
    env.reset(tid)
    pre = env.state()
    return V.verify(tid, pre, env.state(), [], answer)


def main():
    bad = 0
    for i, a in enumerate(AV_PASS):
        if grade("show_available_rooms:0", a) != "PASS":
            print("AV_PASS failed", i); bad += 1
    for i, a in enumerate(AV_FAIL):
        if grade("show_available_rooms:0", a) != "FAIL":
            print("AV_FAIL passed", i); bad += 1
    for i, a in enumerate(BK_PASS):
        if grade("find_booking_info:0", a) != "PASS":
            print("BK_PASS failed", i); bad += 1
    for i, a in enumerate(BK_FAIL):
        if grade("find_booking_info:0", a) != "FAIL":
            print("BK_FAIL passed", i); bad += 1
    if grade("find_booking_info:0", None) != "FAIL":
        print("None answer passed"); bad += 1
    print("reply tests:", "OK" if not bad else f"{bad} problems")
    return not bad


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
