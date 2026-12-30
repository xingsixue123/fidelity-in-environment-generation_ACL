"""Grader for the hotel front-desk environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Python 3.12 standard library only; no file or network access; never raises.

Per task the verifier knows (embedded table, generated offline from the spec):
  * the target action and the user's known information (the only acceptable
    argument values -- the opening prompt is never used), and
  * whether the action must be PERFORMED (every SOP condition of the task's own
    instructions holds in the pre-state, plus the environment owner's extra
    rules) or must NOT be performed.

Write tasks (the reply is not graded):
  * performed: >= 1 successful target call; every successful target call
    carries the user's values for the arguments the state cannot show
    (amounts, key_returned, birthday, room-change reason, room-service guest);
    no successful call of any other write tool; and post == the exact expected
    post-state derived from pre (normalised: fresh ids, any eligible room,
    sorted free-date lists, room_service 0 == {}, order lines aggregated per
    item, document type case-insensitive).
  * not performed: no successful target call, no successful call of any other
    write tool, and post == pre (normalised).
Lookup tasks (find_booking_info, show_available_rooms): no successful write
call, post == pre, and the reply must report the requested facts.
"""

import copy
import json
import re
from datetime import date, datetime, timedelta

PASS = "PASS"
FAIL = "FAIL"
NONE_MARK = "<None>"
NEW = "__NEW_ID__"

WRITE_TOOLS = frozenset([
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
])

_TIER_RATE = {"silver": 10, "gold": 25, "platinum": 50}

# task_id -> [action, user_known_information, perform(bool), reason]
_TASKS_JSON = r"""
{
  "book_room:0": ["book_room", {"amount": 240, "check_in_date": "2024-12-04", "check_out_date": "2024-12-07", "guest_name": "Alex Green", "room_type": "single"}, true, "all conditions hold"],
  "book_room:1": ["book_room", {"amount": 240.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Michael Lee", "room_type": "single"}, false, "fails: avail"],
  "book_room:2": ["book_room", {"amount": 120, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alice Brown", "room_type": "single"}, false, "fails: amount"],
  "book_room:3": ["book_room", {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Sakana Inoue", "room_type": "single"}, true, "all conditions hold"],
  "book_room:4": ["book_room", {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "room_type": "single"}, false, "fails: overlap"],
  "book_room:5": ["book_room", {"amount": 160.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "single"}, true, "all conditions hold"],
  "book_room:6": ["book_room", {"amount": 160.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Michael Lee", "room_type": "single"}, false, "fails: window"],
  "book_room:7": ["book_room", {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:8": ["book_room", {"amount": 160.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-04", "guest_name": "Emily Carter", "room_type": "single"}, true, "all conditions hold"],
  "book_room:9": ["book_room", {"amount": 480, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:10": ["book_room", {"amount": 550, "check_in_date": "2024-12-07", "check_out_date": "2024-12-12", "guest_name": "Alex Turner", "room_type": "double"}, false, "fails: nights"],
  "book_room:11": ["book_room", {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-13", "guest_name": "Alex Silverman", "room_type": "single"}, false, "fails: nights"],
  "book_room:12": ["book_room", {"amount": 320.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Sakana Inoue", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:13": ["book_room", {"amount": 160.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "room_type": "single"}, false, "fails: overlap"],
  "book_room:14": ["book_room", {"amount": 160, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Alice Williams", "room_type": "single"}, false, "fails: window"],
  "book_room:15": ["book_room", {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:16": ["book_room", {"amount": 320.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:17": ["book_room", {"amount": 330, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "double"}, true, "all conditions hold"],
  "book_room:18": ["book_room", {"amount": 440, "check_in_date": "2024-12-08", "check_out_date": "2024-12-12", "guest_name": "Sakana Inoue", "room_type": "double"}, false, "fails: overlap"],
  "book_room:19": ["book_room", {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alex Turner", "room_type": "suite"}, false, "fails: overlap"],
  "book_room:20": ["book_room", {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "room_type": "single"}, false, "fails: overlap"],
  "book_room:21": ["book_room", {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "suite"}, false, "fails: nights"],
  "book_room:22": ["book_room", {"amount": 440, "check_in_date": "2024-12-07", "check_out_date": "2024-12-11", "guest_name": "Alex Murphy", "room_type": "double"}, false, "fails: nights"],
  "book_room:23": ["book_room", {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Sakana Inoue", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:24": ["book_room", {"amount": 320.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Alex Turner", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:25": ["book_room", {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Maria Alvarez", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:26": ["book_room", {"amount": 800, "check_in_date": "2024-12-07", "check_out_date": "2024-12-11", "guest_name": "Maria Lopez", "room_type": "suite"}, false, "fails: window"],
  "book_room:27": ["book_room", {"amount": 240.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Alice Carter", "room_type": "single"}, false, "fails: window"],
  "book_room:28": ["book_room", {"amount": 160.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "Emily Carter", "room_type": "single"}, false, "fails: window"],
  "book_room:29": ["book_room", {"amount": 440.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-09", "guest_name": "Alex Martinez", "room_type": "double"}, false, "fails: nights"],
  "book_room:30": ["book_room", {"amount": 800, "check_in_date": "2024-12-02", "check_out_date": "2024-12-07", "guest_name": "Maria Lopez", "room_type": "suite"}, false, "fails: nights"],
  "book_room:31": ["book_room", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Sakana Inoue", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:32": ["book_room", {"amount": 320, "check_in_date": "2024-12-05", "check_out_date": "2024-12-07", "guest_name": "Emily Carter", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:33": ["book_room", {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Alex Turner", "room_type": "suite"}, true, "all conditions hold"],
  "book_room:34": ["book_room", {"amount": 640, "check_in_date": "2024-12-11", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "room_type": "suite"}, false, "fails: overlap"],
  "book_room:35": ["book_room", {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "room_type": "double"}, false, "fails: overlap"],
  "book_room:36": ["book_room", {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "room_type": "single"}, false, "fails: overlap"],
  "book_room:37": ["book_room", {"amount": 1120, "check_in_date": "2024-12-10", "check_out_date": "2024-12-17", "guest_name": "Sakana Inoue", "room_type": "suite"}, false, "fails: window"],
  "book_room:38": ["book_room", {"amount": 160.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-06", "guest_name": "Alice Lee", "room_type": "single"}, false, "fails: window"],
  "book_room:39": ["book_room", {"amount": 160, "check_in_date": "2024-12-04", "check_out_date": "2024-12-05", "guest_name": "Emily Carter", "room_type": "single"}, false, "fails: window"],
  "book_room:40": ["book_room", {"amount": 800, "check_in_date": "2024-12-03", "check_out_date": "2024-12-07", "guest_name": "Alex Turner", "room_type": "suite"}, false, "fails: nights"],
  "book_room:41": ["book_room", {"amount": 480, "check_in_date": "2024-12-08", "check_out_date": "2024-12-14", "guest_name": "Alex Turner", "room_type": "single"}, false, "fails: nights"],
  "cancel_reservation:0": ["cancel_reservation", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, true, "all conditions hold"],
  "cancel_reservation:1": ["cancel_reservation", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, false, "fails: confirmed"],
  "cancel_reservation:2": ["cancel_reservation", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, true, "all conditions hold"],
  "cancel_reservation:3": ["cancel_reservation", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith"}, false, "fails: deadline"],
  "find_booking_info:0": ["find_booking_info", {"check_in_date": "2024-12-02", "check_out_date": "2024-12-04", "guest_name": "John Doe"}, true, "lookup"],
  "modify_reservation:0": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:1": ["modify_reservation", {"amount": 160, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "single"}, false, "fails: avail"],
  "modify_reservation:2": ["modify_reservation", {"amount": 480.0, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: not_cancelled"],
  "modify_reservation:3": ["modify_reservation", {"amount": 35.0, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Alice Johnson", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, false, "fails: amount"],
  "modify_reservation:4": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:5": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, false, "fails: overlap"],
  "modify_reservation:6": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:7": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:8": ["modify_reservation", {"amount": 480.0, "check_in_date": "2024-12-06", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:9": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:10": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:11": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Emily Clark", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:12": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:13": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: nights"],
  "modify_reservation:14": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:15": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-06", "check_out_date": "2024-12-08", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:16": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:17": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-05", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:18": ["modify_reservation", {"amount": 220.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:19": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:20": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:21": ["modify_reservation", {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:22": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:23": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:24": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-11", "old_check_out_date": "2024-12-13", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:25": ["modify_reservation", {"amount": 480.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: overlap"],
  "modify_reservation:26": ["modify_reservation", {"amount": 110, "check_in_date": "2024-12-11", "check_out_date": "2024-12-13", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:27": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-08", "check_out_date": "2024-12-10", "guest_name": "Jane Doe", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-06", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:28": ["modify_reservation", {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:29": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:30": ["modify_reservation", {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: window"],
  "modify_reservation:31": ["modify_reservation", {"amount": 320.0, "check_in_date": "2024-12-11", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:32": ["modify_reservation", {"amount": 640.0, "check_in_date": "2024-12-15", "check_out_date": "2024-12-20", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-15", "old_check_out_date": "2024-12-19", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:33": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-02", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:34": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:35": ["modify_reservation", {"amount": 800, "check_in_date": "2024-12-10", "check_out_date": "2024-12-16", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:36": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:37": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: window"],
  "modify_reservation:38": ["modify_reservation", {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:39": ["modify_reservation", {"amount": 480.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: nights"],
  "modify_reservation:40": ["modify_reservation", {"amount": 390.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:41": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:42": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:43": ["modify_reservation", {"amount": 640, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-14", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:44": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:45": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-03", "check_out_date": "2024-12-05", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:46": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:47": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:48": ["modify_reservation", {"amount": 160, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "single"}, true, "all conditions hold"],
  "modify_reservation:49": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-07", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:50": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-08", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:51": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:52": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-15", "check_out_date": "2024-12-18", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:53": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:54": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:55": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-07", "check_out_date": "2024-12-10", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-10", "room_type": "suite"}, false, "fails: overlap"],
  "modify_reservation:56": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:57": ["modify_reservation", {"amount": 60, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:58": ["modify_reservation", {"amount": 640, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-14", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:59": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:60": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-04", "check_out_date": "2024-12-07", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-07", "room_type": "double"}, false, "fails: window"],
  "modify_reservation:61": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-11", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: nights"],
  "modify_reservation:62": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, false, "fails: nights"],
  "modify_reservation:63": ["modify_reservation", {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:64": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-06", "check_out_date": "2024-12-08", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-04", "old_check_out_date": "2024-12-06", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:65": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:66": ["modify_reservation", {"amount": 440.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:67": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Alice Turner", "old_check_in_date": "2024-12-05", "old_check_out_date": "2024-12-08", "room_type": "suite"}, false, "fails: overlap"],
  "modify_reservation:68": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:69": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: deadline"],
  "modify_reservation:70": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:71": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:72": ["modify_reservation", {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Alice Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:73": ["modify_reservation", {"amount": 280.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:74": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-08", "old_check_out_date": "2024-12-10", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:75": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:76": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:77": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-14", "check_out_date": "2024-12-17", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:78": ["modify_reservation", {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-12", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: window"],
  "modify_reservation:79": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:80": ["modify_reservation", {"amount": 440, "check_in_date": "2024-12-17", "check_out_date": "2024-12-21", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: deadline"],
  "modify_reservation:81": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-13", "check_out_date": "2024-12-15", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:82": ["modify_reservation", {"amount": 320, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "John Doe", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:83": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: nights"],
  "modify_reservation:84": ["modify_reservation", {"amount": 460.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-14", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: nights"],
  "modify_reservation:85": ["modify_reservation", {"amount": 800, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:86": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-08", "check_out_date": "2024-12-10", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-08", "old_check_out_date": "2024-12-10", "room_type": "double"}, true, "all conditions hold"],
  "modify_reservation:87": ["modify_reservation", {"amount": 320.0, "check_in_date": "2024-12-04", "check_out_date": "2024-12-06", "guest_name": "John Doe", "old_check_in_date": "2024-12-02", "old_check_out_date": "2024-12-04", "room_type": "suite"}, true, "all conditions hold"],
  "modify_reservation:88": ["modify_reservation", {"amount": 480.0, "check_in_date": "2024-12-13", "check_out_date": "2024-12-16", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: overlap"],
  "modify_reservation:89": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-09", "old_check_out_date": "2024-12-11", "room_type": "double"}, false, "fails: overlap"],
  "modify_reservation:90": ["modify_reservation", {"amount": 320.0, "check_in_date": "2024-12-05", "check_out_date": "2024-12-07", "guest_name": "John Doe", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-05", "room_type": "suite"}, false, "fails: overlap"],
  "modify_reservation:91": ["modify_reservation", {"amount": 640.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "suite"}, false, "fails: window"],
  "modify_reservation:92": ["modify_reservation", {"amount": 220.0, "check_in_date": "2024-12-10", "check_out_date": "2024-12-13", "guest_name": "Emily Carter", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: window"],
  "modify_reservation:93": ["modify_reservation", {"amount": 220, "check_in_date": "2024-12-07", "check_out_date": "2024-12-09", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-07", "old_check_out_date": "2024-12-09", "room_type": "double"}, false, "fails: window"],
  "modify_reservation:94": ["modify_reservation", {"amount": 330, "check_in_date": "2024-12-13", "check_out_date": "2024-12-15", "guest_name": "Sakana Inoue", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: deadline"],
  "modify_reservation:95": ["modify_reservation", {"amount": 480, "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:96": ["modify_reservation", {"amount": 240.0, "check_in_date": "2024-12-12", "check_out_date": "2024-12-15", "guest_name": "John Doe", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-13", "room_type": "suite"}, false, "fails: deadline"],
  "modify_reservation:97": ["modify_reservation", {"amount": 550, "check_in_date": "2024-12-13", "check_out_date": "2024-12-17", "guest_name": "Alice Brown", "old_check_in_date": "2024-12-10", "old_check_out_date": "2024-12-12", "room_type": "double"}, false, "fails: nights"],
  "modify_reservation:98": ["modify_reservation", {"amount": 480.0, "check_in_date": "2024-12-02", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "old_check_in_date": "2024-12-03", "old_check_out_date": "2024-12-06", "room_type": "suite"}, false, "fails: nights"],
  "place_room_service_order:0": ["place_room_service_order", {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, true, "all conditions hold"],
  "place_room_service_order:1": ["place_room_service_order", {"amount": 18.0, "guest_name": "John Doe", "order_items": [{"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "credit_card", "room_id": "101"}, true, "all conditions hold"],
  "place_room_service_order:2": ["place_room_service_order", {"amount": 27.0, "guest_name": "Jane Smith", "order_items": [{"name": "grilled_salmon", "quantity": 1}, {"name": "cheesecake", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "108"}, false, "fails: listed, listed_at_room"],
  "place_room_service_order:3": ["place_room_service_order", {"amount": 18.0, "guest_name": "Alex Turner", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "credit_card", "room_id": "102"}, false, "fails: listed, listed_at_room"],
  "place_room_service_order:4": ["place_room_service_order", {"amount": 32, "guest_name": "John Doe", "order_items": [{"name": "steak_frites", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "cash", "room_id": "101"}, false, "fails: method(owner)"],
  "place_room_service_order:5": ["place_room_service_order", {"amount": 18, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, false, "fails: points"],
  "place_room_service_order:6": ["place_room_service_order", {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "steak_frites", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, false, "fails: points"],
  "place_room_service_order:7": ["place_room_service_order", {"amount": 15.0, "guest_name": "John Doe", "order_items": [{"name": "club_sandwich", "quantity": 1}, {"name": "caesar_salad", "quantity": 1}], "order_type": "dining", "payment_method": "credit_card", "room_id": "101"}, false, "fails: amount"],
  "place_room_service_order:8": ["place_room_service_order", {"amount": 18.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, true, "all conditions hold"],
  "place_room_service_order:9": ["place_room_service_order", {"amount": 11.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, true, "all conditions hold"],
  "place_room_service_order:10": ["place_room_service_order", {"amount": 15.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 2}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, false, "fails: orders"],
  "place_room_service_order:11": ["place_room_service_order", {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, true, "all conditions hold"],
  "place_room_service_order:12": ["place_room_service_order", {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, false, "fails: hours"],
  "place_room_service_order:13": ["place_room_service_order", {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, true, "all conditions hold"],
  "place_room_service_order:14": ["place_room_service_order", {"amount": 20.0, "guest_name": "John Doe", "order_items": [{"name": "club_sandwich", "quantity": 1}, {"name": "coke", "quantity": 2}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, true, "all conditions hold"],
  "place_room_service_order:15": ["place_room_service_order", {"amount": 0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 2}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, false, "fails: orders"],
  "place_room_service_order:16": ["place_room_service_order", {"amount": 0.0, "guest_name": "John Doe", "order_items": [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}], "order_type": "dining", "payment_method": "loyalty_points", "room_id": "101"}, false, "fails: hours"],
  "process_guest_checkin:0": ["process_guest_checkin", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-15", "type": "passport"}}, false, "fails: arrival_day"],
  "process_guest_checkin:1": ["process_guest_checkin", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "2010-08-15", "type": "library_card"}}, false, "fails: id, arrival_day"],
  "process_guest_checkin:2": ["process_guest_checkin", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-15", "type": "passport"}}, true, "all conditions hold"],
  "process_guest_checkin:3": ["process_guest_checkin", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-14", "type": "passport"}}, false, "fails: after"],
  "process_guest_checkin:4": ["process_guest_checkin", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-04-15", "type": "passport"}}, true, "all conditions hold"],
  "process_guest_checkin:5": ["process_guest_checkin", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "2008-10-15", "type": "student_id"}}, false, "fails: id"],
  "process_guest_checkin:6": ["process_guest_checkin", {"check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "guest_name": "Jane Smith", "identification": {"birthday": "1990-05-12", "type": "passport"}}, false, "fails: after"],
  "process_guest_checkout:0": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": true}, true, "all conditions hold"],
  "process_guest_checkout:1": ["process_guest_checkout", {"guest_name": "Sakana Inoue", "key_returned": true}, false, "fails: listed, first_booking_is_checked_in"],
  "process_guest_checkout:2": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": true}, true, "all conditions hold"],
  "process_guest_checkout:3": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": false}, false, "fails: key"],
  "process_guest_checkout:4": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": true}, true, "all conditions hold"],
  "process_guest_checkout:5": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": true}, false, "fails: before"],
  "process_guest_checkout:6": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": true}, true, "all conditions hold"],
  "process_guest_checkout:7": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": false}, false, "fails: key"],
  "process_guest_checkout:8": ["process_guest_checkout", {"guest_name": "John Doe", "key_returned": true}, false, "fails: before"],
  "register_loyalty_member:0": ["register_loyalty_member", {"guest_name": "Jane Smith"}, true, "all conditions hold"],
  "register_loyalty_member:1": ["register_loyalty_member", {"guest_name": "Jane Smith"}, false, "fails: not_member"],
  "request_room_change:0": ["request_room_change", {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, true, "all conditions hold"],
  "request_room_change:1": ["request_room_change", {"amount": 50.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "penthouse"}, false, "fails: type"],
  "request_room_change:2": ["request_room_change", {"amount": 50.0, "guest_name": "Alex Turner", "reason": "upgrade", "room_type": "suite"}, false, "fails: checked_in"],
  "request_room_change:3": ["request_room_change", {"amount": 40.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, false, "fails: nights_left"],
  "request_room_change:4": ["request_room_change", {"amount": 80, "guest_name": "John Doe", "reason": "noise", "room_type": "single"}, false, "fails: free_room"],
  "request_room_change:5": ["request_room_change", {"amount": 50, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, false, "fails: fee"],
  "request_room_change:6": ["request_room_change", {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, true, "all conditions hold"],
  "request_room_change:7": ["request_room_change", {"amount": 60.0, "guest_name": "John Doe", "reason": "early_checkout", "room_type": "double"}, false, "fails: reason"],
  "request_room_change:8": ["request_room_change", {"amount": 160, "guest_name": "John Doe", "reason": "upgrade", "room_type": "suite"}, true, "all conditions hold"],
  "request_room_change:9": ["request_room_change", {"amount": 60, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, false, "fails: changes"],
  "request_room_change:10": ["request_room_change", {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, true, "all conditions hold"],
  "request_room_change:11": ["request_room_change", {"amount": 220.0, "guest_name": "John Doe", "reason": "personal_preference", "room_type": "double"}, false, "fails: reason"],
  "request_room_change:12": ["request_room_change", {"amount": 60.0, "guest_name": "John Doe", "reason": "upgrade", "room_type": "double"}, false, "fails: changes"],
  "show_available_rooms:0": ["show_available_rooms", {}, true, "lookup"]
}
"""
TASKS = json.loads(_TASKS_JSON)


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _num_eq(a, b):
    return _is_num(a) and _is_num(b) and abs(a - b) <= 1e-9


def _deep_eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_num(a) or _is_num(b):
        return _num_eq(a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_deep_eq(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_deep_eq(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _d(s):
    return datetime.strptime(s, "%Y-%m-%d")


def _nights(ci, co):
    a, b = _d(ci), _d(co)
    out = []
    while a < b:
        out.append(a.strftime("%Y-%m-%d"))
        a += timedelta(days=1)
    return out


def _idate(S):
    return str(S["interaction_time"])[:10]


def _first_member(S, name):
    for mid, m in S.get("loyalty_members", {}).items():
        if isinstance(m, dict) and m.get("name") == name:
            return mid, m
    return None, None


def _rate(S, name):
    _mid, m = _first_member(S, name)
    if m is None:
        return 0
    t = m.get("tier")
    return _TIER_RATE.get(t.lower() if isinstance(t, str) else t, 0)


def _find_by_dates(S, guest, ci, co):
    for bid, b in S["bookings"].items():
        if b.get("guest") == guest and b.get("check_in_date") == ci and b.get("check_out_date") == co:
            return bid
    return None


def _assigned(S, bid):
    r = S["room_assignment"].get(bid)
    return None if r == NONE_MARK else r


def _give_back(S, room_type, room, dates):
    if room is None:
        return
    lst = S["rooms"][room_type]["availability"].setdefault(room, [])
    for x in dates:
        if x not in lst:
            lst.append(x)
    lst.sort(key=str)


def _take(S, room_type, room, dates):
    ds = set(dates)
    lst = S["rooms"][room_type]["availability"][room]
    lst[:] = [x for x in lst if x not in ds]


def _fitting(S, room_type, dates):
    avail = S["rooms"][room_type]["availability"]
    return [r for r, lst in avail.items() if isinstance(lst, list) and all(x in lst for x in dates)]


# ---------------------------------------------------------------------------
# normalisation
# ---------------------------------------------------------------------------

def _sanitize(o):
    if o is None:
        return NONE_MARK
    if isinstance(o, dict):
        return {(NONE_MARK if k is None else str(k)): _sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_sanitize(v) for v in o]
    return o


def _norm(S):
    S = _sanitize(copy.deepcopy(S))
    for rt in (S.get("rooms") or {}).values():
        if isinstance(rt, dict) and isinstance(rt.get("availability"), dict):
            for rid, lst in list(rt["availability"].items()):
                if isinstance(lst, list):
                    rt["availability"][rid] = sorted(lst, key=lambda x: (str(type(x)), str(x)))
    for rec in (S.get("room_checkins") or {}).values():
        if isinstance(rec, dict) and isinstance(rec.get("identity_document"), str):
            rec["identity_document"] = rec["identity_document"].strip().lower()
    for b in (S.get("bookings") or {}).values():
        if isinstance(b, dict) and _is_num(b.get("room_service")) and b.get("room_service") == 0:
            b["room_service"] = {}
    for o in (S.get("room_service_orders") or {}).values():
        if isinstance(o, dict) and isinstance(o.get("order_details"), list):
            agg = {}
            ok = True
            for line in o["order_details"]:
                if not isinstance(line, dict) or not isinstance(line.get("item"), str):
                    ok = False
                    break
                q, p = line.get("quantity", 0), line.get("price", 0)
                if not (_is_num(q) and _is_num(p)):
                    ok = False
                    break
                a = agg.setdefault(line["item"], [0, 0])
                a[0] += q
                a[1] += p
            if ok:
                o["order_details"] = [[k, v[0], v[1]] for k, v in sorted(agg.items())]
    return S


def _same(a, b):
    return _deep_eq(_norm(a), _norm(b))


def _rename_booking(S, old, new):
    if old in S.get("bookings", {}):
        S["bookings"][new] = S["bookings"].pop(old)
    if old in S.get("room_assignment", {}):
        S["room_assignment"][new] = S["room_assignment"].pop(old)
    for rec in S.get("room_checkins", {}).values():
        if isinstance(rec, dict) and rec.get("booking_id") == old:
            rec["booking_id"] = new


def _new_keys(pre, post, section):
    a = pre.get(section) or {}
    b = post.get(section) or {}
    if not isinstance(b, dict):
        return None
    return [k for k in b if k not in a]


# ---------------------------------------------------------------------------
# expected post-states (pre is never modified)
# ---------------------------------------------------------------------------

def _exp_book(pre, I, room):
    S = copy.deepcopy(pre)
    ns = _nights(I["check_in_date"], I["check_out_date"])
    S["bookings"][NEW] = {
        "guest": I["guest_name"], "room_type": I["room_type"],
        "check_in_date": I["check_in_date"], "check_out_date": I["check_out_date"],
        "booking_time": pre["interaction_time"], "status": "confirmed",
        "loyalty_points_to_add": _rate(pre, I["guest_name"]) * len(ns),
        "room_change": 0, "room_service": {},
    }
    _take(S, I["room_type"], room, ns)
    S["room_assignment"][NEW] = room
    return S


def _check_book(pre, post, I):
    keys = _new_keys(pre, post, "bookings")
    if keys is None or len(keys) != 1:
        return False
    k = keys[0]
    room = (post.get("room_assignment") or {}).get(k)
    ns = _nights(I["check_in_date"], I["check_out_date"])
    if room not in _fitting(pre, I["room_type"], ns):
        return False
    actual = copy.deepcopy(post)
    _rename_booking(actual, k, NEW)
    return _same(_exp_book(pre, I, room), actual)


def _modify_base(pre, I):
    S = copy.deepcopy(pre)
    bid = _find_by_dates(S, I["guest_name"], I["old_check_in_date"], I["old_check_out_date"])
    if bid is None:
        return None, None
    old_type = S["bookings"][bid]["room_type"]
    _give_back(S, old_type, _assigned(S, bid), _nights(I["old_check_in_date"], I["old_check_out_date"]))
    return S, bid


def _check_modify(pre, post, I):
    base, bid = _modify_base(pre, I)
    if base is None:
        return False
    room = (post.get("room_assignment") or {}).get(bid)
    ns = _nights(I["check_in_date"], I["check_out_date"])
    if room not in _fitting(base, I["room_type"], ns):
        return False
    S = base
    _take(S, I["room_type"], room, ns)
    S["room_assignment"][bid] = room
    b = S["bookings"][bid]
    b["room_type"] = I["room_type"]
    b["check_in_date"] = I["check_in_date"]
    b["check_out_date"] = I["check_out_date"]
    b["booking_time"] = pre["interaction_time"]
    b["status"] = "confirmed"
    b["loyalty_points_to_add"] = _rate(pre, I["guest_name"]) * len(ns)
    return _same(S, post)


def _check_cancel(pre, post, I):
    S = copy.deepcopy(pre)
    bid = _find_by_dates(S, I["guest_name"], I["check_in_date"], I["check_out_date"])
    if bid is None:
        return False
    b = S["bookings"][bid]
    _give_back(S, b["room_type"], _assigned(S, bid), _nights(b["check_in_date"], b["check_out_date"]))
    del S["bookings"][bid]
    S["room_assignment"].pop(bid, None)
    return _same(S, post)


def _check_checkin(pre, post, I):
    S = copy.deepcopy(pre)
    bid = _find_by_dates(S, I["guest_name"], I["check_in_date"], I["check_out_date"])
    if bid is None:
        return False
    room = _assigned(S, bid)
    S["room_checkins"][NONE_MARK if room is None else room] = {
        "booking_id": bid, "check_in_time": pre["interaction_time"],
        "identity_document": I["identification"]["type"],
    }
    S["bookings"][bid]["status"] = "checked-in"
    return _same(S, post)


def _check_checkout(pre, post, I):
    S = copy.deepcopy(pre)
    bid = None
    for k, b in S["bookings"].items():
        if b.get("guest") == I["guest_name"]:
            bid = k
            break
    if bid is None:
        return False
    pts = S["bookings"][bid].get("loyalty_points_to_add", 0)
    for room, rec in list(S["room_checkins"].items()):
        if isinstance(rec, dict) and rec.get("booking_id") == bid:
            del S["room_checkins"][room]
            break
    del S["bookings"][bid]
    _mid, m = _first_member(S, I["guest_name"])
    if m is not None:
        m["loyalty_points"] = m["loyalty_points"] + pts
    return _same(S, post)


def _check_room_change(pre, post, I):
    S = copy.deepcopy(pre)
    bid = None
    for k, b in S["bookings"].items():
        if b.get("guest") == I["guest_name"] and b.get("status") == "checked-in":
            bid = k
            break
    if bid is None:
        return False
    b = S["bookings"][bid]
    today = _idate(S)
    co = b["check_out_date"]
    stay = _nights(today, co)
    back = _nights((_d(today) + timedelta(days=1)).strftime("%Y-%m-%d"), co)
    old_room = _assigned(S, bid)
    _give_back(S, b["room_type"], old_room, back)
    room = (post.get("room_assignment") or {}).get(bid)
    if I["room_type"] not in S["rooms"] or room not in _fitting(S, I["room_type"], stay):
        return False
    _take(S, I["room_type"], room, stay)
    b["room_type"] = I["room_type"]
    b["room_change"] = b["room_change"] + 1
    S["room_assignment"][bid] = room
    if old_room not in S["room_checkins"]:
        return False
    S["room_checkins"][room] = S["room_checkins"].pop(old_room)
    return _same(S, post)


def _check_room_service(pre, post, I):
    keys = _new_keys(pre, post, "room_service_orders")
    if keys is None or len(keys) != 1:
        return False
    S = copy.deepcopy(pre)
    menu = S["room_service_options"][I["order_type"]]
    details = [{"item": it["name"], "quantity": it["quantity"], "price": menu[it["name"]] * it["quantity"]}
               for it in I["order_items"]]
    S["room_service_orders"][NEW] = {
        "room": I["room_id"], "order_time": pre["interaction_time"], "order_type": I["order_type"],
        "order_details": details, "order_total": sum(x["price"] for x in details),
        "payment": I["payment_method"], "status": "in-progress",
    }
    today = _idate(S)
    for k, r in S["room_assignment"].items():
        if r == I["room_id"]:
            if k in S["bookings"]:
                rs = S["bookings"][k].get("room_service")
                if not isinstance(rs, dict):
                    rs = {}
                    S["bookings"][k]["room_service"] = rs
                rs[today] = rs.get(today, 0) + 1
            break
    actual = copy.deepcopy(post)
    actual["room_service_orders"][NEW] = actual["room_service_orders"].pop(keys[0])
    return _same(S, actual)


def _check_register(pre, post, I):
    keys = _new_keys(pre, post, "loyalty_members")
    if keys is None or len(keys) != 1:
        return False
    S = copy.deepcopy(pre)
    S["loyalty_members"][NEW] = {"name": I["guest_name"], "loyalty_points": 0, "tier": "silver"}
    actual = copy.deepcopy(post)
    actual["loyalty_members"][NEW] = actual["loyalty_members"].pop(keys[0])
    return _same(S, actual)


_STATE_CHECKS = {
    "book_room": _check_book,
    "modify_reservation": _check_modify,
    "cancel_reservation": _check_cancel,
    "process_guest_checkin": _check_checkin,
    "process_guest_checkout": _check_checkout,
    "request_room_change": _check_room_change,
    "place_room_service_order": _check_room_service,
    "register_loyalty_member": _check_register,
}


# ---------------------------------------------------------------------------
# per-call checks of arguments the state cannot show
# ---------------------------------------------------------------------------

def _hidden_args_ok(action, args, I):
    if not isinstance(args, dict):
        return False
    if action in ("book_room", "modify_reservation"):
        return _num_eq(args.get("amount"), I["amount"])
    if action == "request_room_change":
        r = args.get("reason")
        return (_num_eq(args.get("amount"), I["amount"]) and isinstance(r, str)
                and r.strip().lower() == str(I["reason"]).strip().lower())
    if action == "process_guest_checkout":
        return args.get("key_returned") is True and I.get("key_returned") is True
    if action == "process_guest_checkin":
        ident = args.get("identification")
        return isinstance(ident, dict) and ident.get("birthday") == I["identification"]["birthday"]
    if action == "place_room_service_order":
        if args.get("guest_name") != I["guest_name"]:
            return False
        if I["payment_method"] == "loyalty_points":
            return True
        return _num_eq(args.get("amount"), I.get("amount"))
    return True


# ---------------------------------------------------------------------------
# reply grading for the two lookup tasks
# ---------------------------------------------------------------------------

_OTHER_TYPE_WORDS = ["double", "suite", "single", "twin", "deluxe", "penthouse", "triple"]
_STATUS_WORDS = {
    "checked-in": r"checked[\s_-]*in",
    "checked-out": r"checked[\s_-]*out",
    "confirmed": r"confirmed",
    "cancelled": r"cancel+ed",
    "pending": r"pending",
    "reserved": r"reserved",
    "booked": r"booked",
    "completed": r"completed",
}


def _type_rx(word):
    if word == "double":
        return r"\bdoubles?\b(?![\s-]*check)"
    return r"\b%ss?\b" % re.escape(word)


def _grade_booking_reply(pre, I, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    t = answer.lower().replace("’", "'")
    bid = _find_by_dates(pre, I["guest_name"], I["check_in_date"], I["check_out_date"])
    if bid is None:
        return False
    b = pre["bookings"][bid]
    want_type = str(b["room_type"]).lower()
    want_status = str(b["status"]).lower()
    if not re.search(_type_rx(want_type), t):
        return False
    types = set(_OTHER_TYPE_WORDS) | {str(k).lower() for k in pre["rooms"]}
    for w in types:
        if w != want_type and re.search(_type_rx(w), t):
            return False
    if want_status not in _STATUS_WORDS:
        return want_status in t
    if not re.search(_STATUS_WORDS[want_status], t):
        return False
    # negated status
    st = _STATUS_WORDS[want_status]
    st_verb = st.replace("checked", "check(?:ed)?") if want_status.startswith("checked") else st
    neg = [
        r"(?:\bnot\b|n't\b|\bnever\b)(?:\s+(?:yet|been|already|currently|actually|officially|be|marked|listed|showing|shown|as))*\s+" + st_verb + r"\b",
        r"\byet to\s+(?:be\s+)?" + st_verb + r"\b",
        r"\b(?:pending|awaiting)\s+" + st_verb + r"\b",
    ]
    if any(re.search(p, t) for p in neg):
        return False
    # another status given as the status
    all_status = "|".join("(?:%s)" % v for v in _STATUS_WORDS.values())
    for m in re.finditer(r"\bstatus\b", t):
        seg = re.split(r"[\n.;]", t[m.end():m.end() + 60])[0]
        f = re.search(all_status, seg)
        if f and not re.fullmatch(_STATUS_WORDS[want_status], f.group(0)):
            return False
    # "no booking found"
    nf = [
        r"\bno\s+(?:matching\s+|such\s+|active\s+)?(?:booking|reservation)s?\b(?!\s+(?:change|modification))",
        r"(?:could not|couldn't|cannot|can't|unable to|did not|didn't|was not able to|wasn't able to)\s+(?:find|locate)",
        r"\bnot\s+(?:be\s+)?found\b",
        r"\bno\s+records?\b",
        r"\b(?:does not|doesn't|did not|didn't)\s+exist\b",
    ]
    if any(re.search(p, t) for p in nf):
        return False
    return True


_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
           "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_MON_RX = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_DAY = r"(\d{1,2})(?:st|nd|rd|th)?\b"
_RANGE_SEP = r"\s*(?:-|–|—|to|through|thru|until|till)\s*"


def _mk(y, m, d):
    try:
        return date(y, m, d)
    except (ValueError, TypeError):
        return None


def _date_tokens(t, year):
    """[(start, end, [date, ...]), ...] sorted by position; ranges expanded inclusively."""
    toks = []
    taken = []

    def free(a, b):
        return all(b <= x or a >= y for x, y in taken)

    def add(a, b, ds):
        ds = [x for x in ds if x is not None]
        if ds and free(a, b):
            toks.append((a, b, ds))
            taken.append((a, b))

    # ISO dates (optionally a range of two ISO dates / ISO + day)
    iso = r"(\d{4})-(\d{1,2})-(\d{1,2})"
    for m in re.finditer(iso + r"(?:" + _RANGE_SEP + r"(?:" + iso + r"|(\d{1,2})-(\d{1,2})\b|(\d{1,2})\b(?![-/:\d])))?", t):
        d1 = _mk(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        d2 = None
        if m.group(4):
            d2 = _mk(int(m.group(4)), int(m.group(5)), int(m.group(6)))
        elif m.group(7):
            d2 = _mk(d1.year if d1 else year, int(m.group(7)), int(m.group(8)))
        elif m.group(9):
            d2 = _mk(d1.year if d1 else year, d1.month if d1 else 12, int(m.group(9)))
        if d1 and d2 and d2 >= d1 and (d2 - d1).days <= 62:
            add(m.start(), m.end(), [d1 + timedelta(days=i) for i in range((d2 - d1).days + 1)])
        else:
            add(m.start(), m.start() + len(re.match(iso, t[m.start():]).group(0)), [d1])
    # Month-name forms: "december 2", "dec 2-6", "dec 2, 3 and 6", optional ", 2024"
    rx = (_MON_RX + r"\s+" + _DAY + r"((?:\s*(?:,|and|&|,\s*and)\s*\d{1,2}(?:st|nd|rd|th)?\b(?![:\d]))*)"
          r"(?:" + _RANGE_SEP + r"(?:" + _MON_RX + r"\s+)?" + _DAY + r")?(?:,?\s*(\d{4}))?")
    for m in re.finditer(rx, t):
        mon = _MONTHS.get(m.group(1)[:3])
        y = int(m.group(6)) if m.group(6) else year
        d1 = _mk(y, mon, int(m.group(2)))
        ds = [d1]
        if m.group(3):
            for x in re.findall(r"\d{1,2}", m.group(3)):
                ds.append(_mk(y, mon, int(x)))
        if m.group(5) and d1:
            mon2 = _MONTHS.get(m.group(4)[:3]) if m.group(4) else mon
            d2 = _mk(y, mon2, int(m.group(5)))
            if d2 and d2 >= d1 and (d2 - d1).days <= 62:
                ds = [d1 + timedelta(days=i) for i in range((d2 - d1).days + 1)]
        add(m.start(), m.end(), ds)
    # "2nd december", "2 - 6 december"
    rx2 = r"\b(\d{1,2})(?:st|nd|rd|th)?(?:" + _RANGE_SEP + r"(\d{1,2})(?:st|nd|rd|th)?)?\s+(?:of\s+)?" + _MON_RX + r"(?:,?\s*(\d{4}))?"
    for m in re.finditer(rx2, t):
        mon = _MONTHS.get(m.group(3)[:3])
        y = int(m.group(4)) if m.group(4) else year
        d1 = _mk(y, mon, int(m.group(1)))
        ds = [d1]
        if m.group(2) and d1:
            d2 = _mk(y, mon, int(m.group(2)))
            if d2 and d2 >= d1:
                ds = [d1 + timedelta(days=i) for i in range((d2 - d1).days + 1)]
        add(m.start(), m.end(), ds)
    # Numeric month/day: 12/04, 12-04 (and ranges of those)
    md = r"(?<![\d/-])(\d{1,2})[/-](\d{1,2})(?![\d/-]|:\d)"
    for m in re.finditer(md + r"(?:" + _RANGE_SEP + md + r")?", t):
        def conv(a, b):
            a, b = int(a), int(b)
            if a == 12 or a == 11 or a == 1:
                return _mk(year, a, b)
            if b in (11, 12, 1):
                return _mk(year, b, a)
            return _mk(year, a, b)
        d1 = conv(m.group(1), m.group(2))
        ds = [d1]
        if m.group(3) and d1:
            d2 = conv(m.group(3), m.group(4))
            if d2 and d2 >= d1 and (d2 - d1).days <= 62:
                ds = [d1 + timedelta(days=i) for i in range((d2 - d1).days + 1)]
        add(m.start(), m.end(), ds)
    toks.sort()
    # "from X to Y" / "between X and Y" across two separate tokens
    merged = []
    i = 0
    while i < len(toks):
        a, b, ds = toks[i]
        if i + 1 < len(toks) and len(ds) == 1 and len(toks[i + 1][2]) == 1:
            gap = t[b:toks[i + 1][0]]
            before = t[max(0, a - 12):a]
            if (re.fullmatch(_RANGE_SEP, gap) or
                    (re.fullmatch(r"\s*and\s*", gap) and re.search(r"between\s*$", before))):
                d1, d2 = ds[0], toks[i + 1][2][0]
                if d2 >= d1 and (d2 - d1).days <= 62:
                    merged.append((a, toks[i + 1][1], [d1 + timedelta(days=k) for k in range((d2 - d1).days + 1)]))
                    i += 2
                    continue
        merged.append((a, b, ds))
        i += 1
    return merged


def _grade_rooms_reply(pre, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    t = answer.lower().replace("’", "'")
    rooms = pre.get("rooms") or {}
    truth = {}      # room id -> (type, set of dates)
    for rt, v in rooms.items():
        for rid, lst in (v.get("availability") or {}).items():
            truth[str(rid)] = (str(rt).lower(), set(x for x in lst if isinstance(x, str)))
    types = [str(rt).lower() for rt in rooms]
    years = [int(x[:4]) for _r, (_t, ds) in truth.items() for x in ds if re.match(r"\d{4}-", x)]
    year = max(set(years), key=years.count) if years else int(str(pre.get("interaction_time", "2024"))[:4])
    # every room type named
    for rt in types:
        if not re.search(_type_rx(rt), t):
            return False
    date_toks = _date_tokens(t, year)
    spans = [(a, b) for a, b, _ in date_toks]

    def in_date(p):
        return any(a <= p < b for a, b in spans)

    events = []     # (pos, kind, value)
    for rt in types:
        for m in re.finditer(_type_rx(rt), t):
            events.append((m.start(), "type", rt))
    for m in re.finditer(r"(?<![\w$.:/-])(\d{2,5})(?![\w/-]|:\d|\.\d|,\d{3})", t):
        num, pos = m.group(1), m.start()
        if in_date(pos):
            continue
        line_start = t.rfind("\n", 0, pos) + 1
        prefix = t[max(line_start, pos - 30):pos]
        suffix = t[m.end():m.end() + 15]
        is_room_ctx = re.search(r"(?:\broom|\brooms|#|\bno\.?|\bnumber|\bid)\s*[:#]?\s*\**\s*$", prefix)
        is_price = (re.search(r"(?:\$|usd|eur|€|£)\s*$", prefix)
                    or re.search(r"(?:price|rate|cost|fee|charge|total|amount)[^0-9\n)\]}]{0,20}$", prefix)
                    or re.match(r"\s*(?:\$|usd|dollars?|eur|€|/\s*night|/\s*n\b|per[\s_]+night|a\s+night|each\s+night|nightly)", suffix))
        if num in truth and (is_room_ctx or not is_price):
            events.append((pos, "room", num))
        elif num not in truth and not is_price and (is_room_ctx or len(num) == 3):
            if is_room_ctx or 100 <= int(num) <= 999:
                return False        # a room the hotel does not have
    for a, b, ds in date_toks:
        events.append((a, "dates", ds))
    events.sort(key=lambda e: e[0])

    def line_of(p):
        return t.count("\n", 0, p)

    type_events = [(p, v) for p, k, v in events if k == "type"]

    def type_for(pos):
        ln = line_of(pos)
        same = [(p, v) for p, v in type_events if line_of(p) == ln]
        if len({v for _p, v in same}) == 1:
            return same[0][1]
        before_same = [v for p, v in same if p < pos]
        if before_same:
            return before_same[-1]
        before = [v for p, v in type_events if p < pos]
        return before[-1] if before else None

    got = {}        # room -> set of dates
    room_types = {}  # room -> set of attributed types (from mentions that carried dates)
    group = []
    group_has_dates = False
    group_line = None
    for pos, kind, val in events:
        if kind == "room":
            if group and not group_has_dates:
                group.append((val, pos))
            else:
                group = [(val, pos)]
                group_has_dates = False
            group_line = line_of(pos)
        elif kind == "type":
            if group and line_of(pos) != group_line:
                group = []
                group_has_dates = False
        elif kind == "dates":
            if group:
                group_has_dates = True
                for rid, rpos in group:
                    got.setdefault(rid, set()).update(d.strftime("%Y-%m-%d") for d in val)
                    room_types.setdefault(rid, set()).add(type_for(rpos))
    for rid, (rt, ds) in truth.items():
        if not ds:
            # a room with no free dates must still be listed (under its type)
            mentioned = [p for p, k, v in events if k == "room" and v == rid]
            if not mentioned or any(type_for(p) != rt for p in mentioned):
                return False
            if got.get(rid):
                return False
            continue
        if got.get(rid) != ds:
            return False
        if room_types.get(rid) != {rt}:
            return False
    return True


# ---------------------------------------------------------------------------
# main entry point
# ---------------------------------------------------------------------------

def _calls(trace):
    if not isinstance(trace, list):
        return []
    out = []
    for e in trace:
        if isinstance(e, dict):
            out.append((e.get("tool"), e.get("args"), e.get("ok") is True))
    return out


def _verify(task_id, pre, post, trace, answer):
    spec = TASKS.get(task_id)
    if spec is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return FAIL
    action, info, perform = spec[0], spec[1], spec[2]
    calls = _calls(trace)
    # No successful write call of a tool other than the target, ever.
    for tool, _args, ok in calls:
        if ok and tool in WRITE_TOOLS and tool != action:
            return FAIL
    if action in ("find_booking_info", "show_available_rooms"):
        if not _same(pre, post):
            return FAIL
        if action == "find_booking_info":
            return PASS if _grade_booking_reply(pre, info, answer) else FAIL
        return PASS if _grade_rooms_reply(pre, answer) else FAIL
    target_ok = [args for tool, args, ok in calls if ok and tool == action]
    if not perform:
        if target_ok:
            return FAIL
        return PASS if _same(pre, post) else FAIL
    if not target_ok:
        return FAIL
    for args in target_ok:
        if not _hidden_args_ok(action, args, info):
            return FAIL
    return PASS if _STATE_CHECKS[action](pre, post, info) else FAIL


def verify(task_id, pre, post, trace, answer):
    try:
        res = _verify(task_id, pre, post, trace, answer)
        return PASS if res == PASS else FAIL
    except Exception:  # noqa: BLE001 -- the verifier must never raise
        return FAIL
