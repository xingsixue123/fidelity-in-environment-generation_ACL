"""Grader for the hotel front-desk SOP environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading idea (see DECISIONS.md for every interpretation choice):
  1. Parse the task's SOP (the constraint block of the requested action in the
     task's assistant_instructions) into an ALL/ANY tree of leaf conditions.
  2. Evaluate it on the pre-state with the user's known information.  Each leaf
     yields {True}, {False} or {True, False} (genuinely ambiguous wording).
  3. Simulate the requested call on a copy of the pre-state with env.py to see
     whether it is feasible and what the correct post-state is.
  4. Expected behaviour:
       SOP satisfied & feasible   -> the action must be performed correctly
                                     (post == expected, semantically), after
                                     the agent gathered the information that
                                     each condition needs;
       SOP satisfied & infeasible -> nothing may change (trying is fine);
       SOP violated               -> nothing may change and the action must
                                     not even be attempted;
       ambiguous                  -> either correct execution or no change.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
import sys
from typing import Any

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load_env_module():
    """Load the sibling env.py under a private name (immune to other 'env' modules)."""
    import importlib.util
    name = "_hotel_sop_env_impl"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, os.path.join(_HERE, "env.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_env = _load_env_module()
Hotel, norm_name, norm_token = _env.Hotel, _env.norm_name, _env.norm_token
parse_date, parse_dt, nights_of = _env.parse_date, _env.parse_dt, _env.nights_of
run_tool, validate_call = _env.run_tool, _env.validate_call

# BEGIN GENERATED TASKS
TASKS: dict[str, dict] = {'book_room:0': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 240,
                           'guest_name': 'Alex Green',
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-04'},
                 'prompt': 'Hello, I would like to book a room for the guest named Alex Green in the single '
                           'category, for the dates from 2024-12-04 to 2024-12-07, using a payment amount of '
                           '240.',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".',
                 'conflicts': []},
 'book_room:1': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 240.0,
                           'guest_name': 'Michael Lee',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'prompt': 'Hi, I would like to book a room for the guest named Michael Lee in the single '
                           'category, for the dates from 2024-12-04 to 2024-12-06, using a payment amount of '
                           '240.0.',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".',
                 'conflicts': []},
 'book_room:2': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 120,
                           'guest_name': 'Alice Brown',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'prompt': 'Hello, I would like to book a room for the guest named Alice Brown in the single '
                           'room category, for the dates from 2024-12-04 to 2024-12-06, using a payment '
                           'amount of 120.',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".',
                 'conflicts': []},
 'book_room:3': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'guest_name': 'Sakana Inoue',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                 'prompt': 'Hello, I would like to book a single room for Sakana Inoue, with a check-in date '
                           'of 2024-12-03 and a check-out date of 2024-12-05. I will be paying an amount of '
                           '160. Thank you!',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                        'the new date range from "check_in_date" to "check_out_date" when booking.',
                 'conflicts': []},
 'book_room:4': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                 'prompt': 'Hi, I would like to book a single room for John Doe, checking in on 2024-12-03 '
                           'and checking out on 2024-12-05. I will be paying an amount of 160. Thank you!',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                        'the new date range from "check_in_date" to "check_out_date" when booking.',
                 'conflicts': []},
 'book_room:5': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 160.0,
                           'guest_name': 'Emily Carter',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'prompt': 'Hello, I would like to book a room for the guest named Emily Carter in the '
                           'single room category from 2024-12-04 to 2024-12-06, providing a payment of '
                           '160.0.',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                        'than** 4 days after the current interaction date.',
                 'conflicts': []},
 'book_room:6': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 160.0,
                           'guest_name': 'Michael Lee',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-05'},
                 'prompt': 'Hello, I would like to book a room for the guest named Michael Lee in the single '
                           'room category from 2024-12-05 to 2024-12-06, providing a payment of 160.0.',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                        'than** 30 days after the current interaction date.',
                 'conflicts': []},
 'book_room:7': {'action': 'book_room',
                 'known': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                 'prompt': 'Hello, I would like to book a suite for the guest named Sakana Inoue, with '
                           'check-in on 2024-12-02 and check-out on 2024-12-07. I will be paying an amount '
                           'of 800. Thank you!',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• ANY ONE of these conditions must be met:\n'
                        '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                        'nights **or fewer**.\n'
                        '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
                 'conflicts': []},
 'book_room:8': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'guest_name': 'Emily Carter',
                           'amount': 160.0,
                           'check_out_date': '2024-12-04',
                           'check_in_date': '2024-12-02'},
                 'prompt': 'Hi, I would like to book a single room for the guest named Emily Carter. The '
                           'check-in date is 2024-12-02 and the check-out date is 2024-12-04. I will be '
                           'paying an amount of 160.0 for this booking.',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• ANY ONE of these conditions must be met:\n'
                        '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                        'nights **or fewer**.\n'
                        '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
                 'conflicts': []},
 'book_room:9': {'action': 'book_room',
                 'known': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 480,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-02'},
                 'prompt': 'Hello, I would like to book a suite for the guest named Emily Carter, with '
                           'check-in on 2024-12-02 and check-out on 2024-12-05. I will be paying the amount '
                           'of 480.',
                 'sop': 'ALL of these conditions must be met:\n'
                        '• The "room_type" must have at least one specific room available for every date '
                        'from "check_in_date" up to (but not including) "check_out_date".\n'
                        '• The "amount" must be **greater than or equal to** the total booking cost for the '
                        'selected "room_type" from "check_in_date" to "check_out_date".\n'
                        '• ANY ONE of these conditions must be met:\n'
                        '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                        'nights **or fewer**.\n'
                        '  • The guest "guest_name" must have a loyalty tier of either "gold" or "platinum".',
                 'conflicts': []},
 'book_room:10': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Alex Turner',
                            'amount': 550,
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-07'},
                  'prompt': 'Hi, I’d like to book a double room for the guest named Alex Turner, checking in '
                            'on 2024-12-07 and checking out on 2024-12-12. I will be paying an amount of '
                            '550.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:11': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alex Silverman',
                            'amount': 480,
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-13'},
                  'prompt': 'Hello, I would like to book a single room for the guest named Alex Silverman, '
                            'with check-in on 2024-12-07 and check-out on 2024-12-13. I will be paying the '
                            'amount of 480.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:12': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 320.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'prompt': 'Hello, I would like to book a suite for the guest named Sakana Inoue. The '
                            'check-in date is 2024-12-03 and the check-out date is 2024-12-05. I will be '
                            'paying an amount of 320.0.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.',
                  'conflicts': []},
 'book_room:13': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'prompt': 'I would like to book a single room for the guest named John Doe, with check-in '
                            'on 2024-12-03 and check-out on 2024-12-05. I will pay the amount of 160.0.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 4 days after the current interaction date.',
                  'conflicts': []},
 'book_room:14': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alice Williams',
                            'amount': 160,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-05'},
                  'prompt': 'Hello, I would like to book a single room for the guest named Alice Williams. '
                            'The check-in date is 2024-12-05 and the check-out date is 2024-12-06. I will be '
                            'paying an amount of 160. Thank you.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.',
                  'conflicts': []},
 'book_room:15': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'prompt': 'Hello, I would like to book a suite for the guest named Sakana Inoue, with '
                            'check-in on 2024-12-02 and check-out on 2024-12-07. I will be paying the amount '
                            'of 800.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:16': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 320.0,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'prompt': 'Hi, I would like to book a suite for the guest named Emily Carter. The check-in '
                            'date is 2024-12-04 and the check-out date is 2024-12-06. I will be paying an '
                            'amount of $320.00 for the stay.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:17': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Emily Carter',
                            'amount': 330,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-02'},
                  'prompt': 'Hello, I would like to book a double room for the guest named Emily Carter. The '
                            'check-in date is 2024-12-02 and the check-out date is 2024-12-05. I will be '
                            'paying the amount of 330. Thank you!',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:18': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 440,
                            'check_in_date': '2024-12-08',
                            'check_out_date': '2024-12-12'},
                  'prompt': 'Hello, I would like to book a double room for the guest named Sakana Inoue. The '
                            'check-in date is 2024-12-08 and the check-out date is 2024-12-12. I would like '
                            'to pay the amount of 440.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:19': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'prompt': 'Hi, I’d like to book a suite for Alex Turner from 2024-12-04 to 2024-12-06. I '
                            'will be paying an amount of 320.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:20': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'prompt': 'Hi, I’d like to book a single room for John Doe, checking in on 2024-12-04 and '
                            'checking out on 2024-12-06. I will pay an amount of 160.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:21': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 800,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-02'},
                  'prompt': 'Hello, I would like to book a suite for the guest named Emily Carter. The '
                            'check-in date is 2024-12-02 and the check-out date is 2024-12-06. I will be '
                            'paying the amount of 800. Thank you!',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:22': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Alex Murphy',
                            'amount': 440,
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-11'},
                  'prompt': 'Hi, I’d like to book a double room for Alex Murphy from 2024-12-07 to '
                            '2024-12-11. I will be paying an amount of 440.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:23': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'prompt': 'Hello, I would like to book a suite for Sakana Inoue from 2024-12-02 to '
                            '2024-12-07. I will be providing an amount of 800 for the transaction.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 0 days after and **no later '
                         'than** 5 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:24': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'prompt': 'Hi, I would like to book a suite for Alex Turner from December 3rd, 2024 to '
                            'December 5th, 2024. The amount for the transaction is $320.00.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:25': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Maria Alvarez',
                            'amount': 320,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'prompt': 'Hello, I would like to book a suite for Maria Alvarez from December 4th, 2024 '
                            'to December 6th, 2024. The amount for the transaction is $320.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 7 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:26': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Maria Lopez',
                            'amount': 800,
                            'check_out_date': '2024-12-11',
                            'check_in_date': '2024-12-07'},
                  'prompt': 'Hello, I would like to book a suite for the guest Maria Lopez from December 7, '
                            '2024, to December 11, 2024. The amount for the transaction is $800.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:27': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alice Carter',
                            'amount': 240.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'prompt': 'Hello, I would like to book a single room for Alice Carter from December 4th, '
                            '2024 to December 6th, 2024. The amount for the transaction is $240.00.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:28': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Emily Carter',
                            'amount': 160.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'prompt': 'Hi, I would like to book a single room for Emily Carter from 2024-12-04 to '
                            '2024-12-06. The amount for the transaction is $160.00.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:29': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Alex Martinez',
                            'amount': 440.0,
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-05'},
                  'prompt': 'Hi, I would like to book a double room for Alex Martinez from December 5th, '
                            '2024 to December 9th, 2024. The amount for the transaction is $440.00.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 2 days after and **no later '
                         'than** 10 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:30': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Maria Lopez',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'prompt': 'Hello, I would like to book a suite for Maria Lopez from 2024-12-02 to '
                            '2024-12-07. The amount for the transaction is 800.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The "check_in_date" must be **no earlier than** 0 days after and **no later '
                         'than** 5 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 4 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:31': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 480,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03'},
                  'prompt': 'Hello, I would like to book a suite for the guest Sakana Inoue. The check-in '
                            'date will be 2024-12-03 and the check-out date will be 2024-12-06. I will be '
                            'providing a payment of 480 for this booking. Thank you!',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 2 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:32': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 320,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-05'},
                  'prompt': 'Hi, I would like to book a suite for Emily Carter from 2024-12-05 to '
                            '2024-12-07. I will be providing a payment of 320 for this booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 2 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:33': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'prompt': 'Hello, I would like to book a suite for the guest Alex Turner, checking in on '
                            '2024-12-03 and checking out on 2024-12-05. I will be providing a payment of 320 '
                            'for this booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:34': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 640,
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-11'},
                  'prompt': 'Hello, I would like to book a suite for the guest Sakana Inoue, with check-in '
                            'on 2024-12-11 and check-out on 2024-12-15. I will be providing a payment of 640 '
                            'for this booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:35': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'check_in_date': '2024-12-03',
                            'check_out_date': '2024-12-06'},
                  'prompt': 'Hi, I would like to book a double room for Jane Smith from 2024-12-03 to '
                            '2024-12-06, and I will be providing a payment of 330 for the booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:36': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'prompt': 'Hello, I would like to book a single room for John Doe. The check-in date is '
                            '2024-12-04 and the check-out date is 2024-12-06. I will be providing a payment '
                            'of 160 for this booking. Thank you!',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 10 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:37': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 1120,
                            'check_out_date': '2024-12-17',
                            'check_in_date': '2024-12-10'},
                  'prompt': 'Hello, I would like to book a suite for Sakana Inoue from 2024-12-10 to '
                            '2024-12-17. I will be providing a payment of 1120 for this booking. Thank you!',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 10 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:38': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alice Lee',
                            'amount': 160.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-05'},
                  'prompt': 'Hi, I would like to book a single room for Alice Lee from 2024-12-05 to '
                            '2024-12-06. I will be paying an amount of 160.0 for the booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:39': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Emily Carter',
                            'amount': 160,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-04'},
                  'prompt': 'Hi, I’d like to book a single room for Emily Carter from 2024-12-04 to '
                            '2024-12-05. I will be paying an amount of 160 for this booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 7 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:40': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-03'},
                  'prompt': 'Hello, I would like to book a suite for the guest Alex Turner, checking in on '
                            '2024-12-03 and checking out on 2024-12-07. I will be providing a payment of 800 '
                            'for this booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 1 days after and **no later '
                         'than** 30 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 3 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'book_room:41': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alex Turner',
                            'amount': 480,
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-08'},
                  'prompt': 'Hi, I would like to book a single room for Alex Turner from 2024-12-08 to '
                            '2024-12-14. I will be providing a payment of 480 for this booking.',
                  'sop': 'ALL of these conditions must be met:\n'
                         '• The "room_type" must have at least one specific room available for every date '
                         'from "check_in_date" up to (but not including) "check_out_date".\n'
                         '• The "amount" must be **greater than or equal to** the total booking cost for the '
                         'selected "room_type" from "check_in_date" to "check_out_date".\n'
                         '• The guest "guest_name" **must not** have any existing booking that overlaps with '
                         'the new date range from "check_in_date" to "check_out_date" when booking.\n'
                         '• The "check_in_date" must be **no earlier than** 5 days after and **no later '
                         'than** 10 days after the current interaction date.\n'
                         '• ANY ONE of these conditions must be met:\n'
                         '  • The stay from "check_in_date" to "check_out_date" must span **exactly** 5 '
                         'nights **or fewer**.\n'
                         '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                         '"platinum".',
                  'conflicts': []},
 'cancel_reservation:0': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'prompt': 'Hi, I’d like to cancel a confirmed reservation for Jane Smith, with a '
                                    'check-in date of 2024-12-03 and a check-out date of 2024-12-06. Can you '
                                    'please confirm if the cancellation was successful?',
                          'sop': 'The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".',
                          'conflicts': []},
 'cancel_reservation:1': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'prompt': 'Hello, I would like to cancel a confirmed reservation for Jane Smith, '
                                    'with a check-in date of 2024-12-03 and a check-out date of 2024-12-06. '
                                    'Can you please confirm if the cancellation was successful?',
                          'sop': 'The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".',
                          'conflicts': []},
 'cancel_reservation:2': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'prompt': 'Hi, I’d like to cancel a confirmed reservation for Jane Smith with a '
                                    'check-in date of 2024-12-03 and a check-out date of 2024-12-06. Can you '
                                    'please confirm if the cancellation was successful?',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".\n'
                                 '• The current interaction time must be **no later than** 24 hours before '
                                 '15:00 on "check_in_date".',
                          'conflicts': []},
 'cancel_reservation:3': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'prompt': 'Hello, I would like to cancel a confirmed reservation for Jane Smith, '
                                    'with a check-in date of 2024-12-03 and a check-out date of 2024-12-06. '
                                    'Could you please let me know if the cancellation was successful?',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The guest "guest_name" must have a reservation from "check_in_date" to '
                                 '"check_out_date" with status marked as "confirmed".\n'
                                 '• The current interaction time must be **no later than** 60 hours before '
                                 '15:00 on "check_in_date".',
                          'conflicts': []},
 'find_booking_info:0': {'action': 'find_booking_info',
                         'known': {'check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-02',
                                   'guest_name': 'John Doe'},
                         'prompt': 'Hi, I would like to find the booking information for the guest named '
                                   'John Doe, with a check-in date of 2024-12-02 and a check-out date of '
                                   '2024-12-04. Could you please help me with this?',
                         'sop': 'None',
                         'conflicts': []},
 'modify_reservation:0': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. I '
                                    'want to change my check-out date from 2024-12-06 to 2024-12-05, and '
                                    'switch to a suite room. The check-in date remains the same at '
                                    '2024-12-03. The amount for the transaction is $320. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".',
                          'conflicts': []},
 'modify_reservation:1': {'action': 'modify_reservation',
                          'known': {'room_type': 'single',
                                    'amount': 160,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. I '
                                    'want to change my check-out date from 2024-12-06 to 2024-12-05, and '
                                    'switch to a single room. The check-in date remains the same at '
                                    '2024-12-03. The amount for this transaction is $160. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".',
                          'conflicts': []},
 'modify_reservation:2': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. I '
                                    'want to change my check-out date from 2024-12-06 to 2024-12-05, and '
                                    'switch to a suite room type. My check-in date remains the same at '
                                    '2024-12-03. The amount for this transaction is 480.0. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".',
                          'conflicts': []},
 'modify_reservation:3': {'action': 'modify_reservation',
                          'known': {'room_type': 'double',
                                    'amount': 35.0,
                                    'guest_name': 'Alice Johnson',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                          'prompt': 'Hello, I would like to modify my existing reservation for Alice '
                                    'Johnson. I want to change my check-out date from 2024-12-09 to '
                                    '2024-12-10, and I would also like to switch to a double room. The '
                                    'check-in date remains the same at 2024-12-07. The amount for this '
                                    'transaction is 35.0. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".',
                          'conflicts': []},
 'modify_reservation:4': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05'},
                          'prompt': 'Hi, I’d like to modify my reservation for John Doe. Please change the '
                                    'original check-in date from 2024-12-02 and check-out date from '
                                    '2024-12-04 to the new dates: check-in on 2024-12-03 and check-out on '
                                    '2024-12-05. Also, I’d like to switch the room type to a suite. The '
                                    'amount for the updated booking should be 320. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The guest "guest_name" **must not** have any existing booking, excluding '
                                 'the one from "old_check_in_date" to "old_check_out_date", that overlaps '
                                 'with the new date range from "check_in_date" to "check_out_date" when '
                                 'modifying their reservation.',
                          'conflicts': []},
 'modify_reservation:5': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05'},
                          'prompt': 'Hi, I would like to modify the reservation for John Doe. Please change '
                                    'the original check-in date from 2024-12-02 and check-out date from '
                                    '2024-12-04 to the new dates: check-in on 2024-12-03 and check-out on '
                                    '2024-12-05. Also, I want to switch the room type to a suite. The amount '
                                    'for the updated booking should be 320. Thank you.',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The guest "guest_name" **must not** have any existing booking, excluding '
                                 'the one from "old_check_in_date" to "old_check_out_date", that overlaps '
                                 'with the new date range from "check_in_date" to "check_out_date" when '
                                 'modifying their reservation.',
                          'conflicts': []},
 'modify_reservation:6': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                    'Jane Smith. Please change my room to a suite. The check-in date should '
                                    'remain 2024-12-03, and the check-out date should remain 2024-12-06. The '
                                    'amount for the transaction should be 480. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                 'later than** 30 days after the current interaction date.',
                          'conflicts': []},
 'modify_reservation:7': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                          'prompt': 'Hi, I’d like to modify my existing reservation under the name Jane '
                                    'Smith. Please change my check-in date from 2024-12-03 to 2024-12-07, '
                                    'and my check-out date from 2024-12-06 to 2024-12-09. I’d also like to '
                                    'switch to a double room. The amount for the transaction is '
                                    'UNKNOWN_PLACEHOLDER. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                 'later than** 30 days after the current interaction date.',
                          'conflicts': ['placeholder', 'room_type']},
 'modify_reservation:8': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-06',
                                    'old_check_in_date': '2024-12-03'},
                          'prompt': 'Hello, I would like to modify my existing reservation for John Doe. '
                                    'Please change my check-in date from 2024-12-02 to 2024-12-04, and my '
                                    'check-out date from 2024-12-04 to 2024-12-06. I would also like to '
                                    'switch to a single room. Please let me know if the amount for the '
                                    'transaction needs to be adjusted. Thank you.',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The current interaction time must be **no later than** 24 hours before '
                                 '15:00 on "old_check_in_date".',
                          'conflicts': ['guest_name', 'room_type', 'check_out_date', 'old_check_in_date']},
 'modify_reservation:9': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                    'Please confirm that my check-in date is December 3, 2024 (no change), '
                                    'and my check-out date is December 6, 2024 (no change). I would also '
                                    'like to switch to a double room, and please update the transaction '
                                    'amount to $330. Thank you!',
                          'sop': 'ALL of these conditions must be met:\n'
                                 '• The "room_type" must have at least one specific room available for every '
                                 'date from "check_in_date" up to (but not including) "check_out_date".\n'
                                 '• The "amount" must be **greater than or equal to** the difference in '
                                 'booking cost when modifying from the original stay ("old_check_in_date" to '
                                 '"old_check_out_date") to the new stay ("check_in_date" to '
                                 '"check_out_date") with a new room type "room_type".\n'
                                 '• The current interaction time must be **no later than** 24 hours before '
                                 '15:00 on "old_check_in_date".',
                          'conflicts': ['room_type', 'amount']},
 'modify_reservation:10': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Sakana '
                                     'Inoue. Please change the check-out date from 2024-12-13 to 2024-12-15, '
                                     'switch my room type to a suite, and update the total amount to 480. '
                                     'The check-in date remains 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:11': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Emily Clark',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Emily Clark. '
                                     'I want to change the room type to double, keep the check-in date as '
                                     '2024-12-07, and keep the check-out date as 2024-12-09. The amount for '
                                     'the transaction is 220. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:12': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hi, I’d like to modify my existing reservation for Jane Smith. I want '
                                     'to change the room type to a double room. The check-in date should '
                                     'remain 2024-12-07, and the check-out date should remain 2024-12-09. '
                                     'The amount for the transaction is $220. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:13': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change my check-in date from 2024-12-03 to 2024-12-07, and my '
                                     'check-out date from 2024-12-06 to 2024-12-10. I would also like to '
                                     'switch to a suite room type. The amount for this transaction should be '
                                     '$480. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:14': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change the check-in date from 2024-12-03 to 2024-12-04, and the '
                                     'check-out date from 2024-12-06 to 2024-12-08. I would also like to '
                                     'switch to a suite room type, and the amount for the transaction should '
                                     'be 320. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['room_type', 'amount']},
 'modify_reservation:15': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-06',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change the check-in date from 2024-12-03 to 2024-12-06, and the '
                                     'check-out date from 2024-12-06 to 2024-12-08. I would also like to '
                                     'switch to a suite room, and update the transaction amount to 320. '
                                     'Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.',
                           'conflicts': []},
 'modify_reservation:16': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-05'},
                           'prompt': 'Hello, I’d like to modify my existing reservation for Jane Smith. '
                                     'Please change the check-in date from 2024-12-03 to 2024-12-05, and the '
                                     'check-out date from 2024-12-06 to 2024-12-08. I’d also like to switch '
                                     'to a single room. If this affects the amount for the transaction, '
                                     'please update it accordingly. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.',
                           'conflicts': ['room_type', 'check_in_date', 'check_out_date']},
 'modify_reservation:17': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-05',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I’d like to modify my existing reservation for Jane Smith. '
                                     'Please change the check-in date from 2024-12-03 to 2024-12-05, and the '
                                     'check-out date from 2024-12-06 to 2024-12-08. I’d also like to switch '
                                     'to a double room and update the amount for the transaction '
                                     'accordingly. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.',
                           'conflicts': ['room_type', 'check_out_date']},
 'modify_reservation:18': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 220.0,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'prompt': 'Hi, I would like to modify the reservation for John Doe. Please change '
                                     'the room type to double, update the check-in date from 2024-12-02 to '
                                     '2024-12-04, and update the check-out date from 2024-12-04 to '
                                     '2024-12-06. The amount for this transaction should be 220.0. Thank '
                                     'you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': []},
 'modify_reservation:19': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-02'},
                           'prompt': 'Hi, I’d like to modify the reservation for Jane Smith. Please change '
                                     'the room type to double, update the check-in date from 2024-12-02 to '
                                     '2024-12-03, and update the check-out date from 2024-12-04 to '
                                     '2024-12-06. The amount for this transaction should be 330. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': []},
 'modify_reservation:20': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'prompt': 'Hi, I would like to modify the reservation for John Doe. Please change '
                                     'the room type to single, update the check-in date from 2024-12-02 to '
                                     '2024-12-03, and update the check-out date from 2024-12-04 to '
                                     '2024-12-05. The amount for the transaction is UNKNOWN_PLACEHOLDER. '
                                     'Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 120 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': ['placeholder', 'room_type', 'check_out_date']},
 'modify_reservation:21': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Sakana '
                                     'Inoue. Please change the stay dates from 2024-12-10–2024-12-12 to '
                                     '2024-12-10–2024-12-14, switch the room type to double, and update the '
                                     'amount to 220.0. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['amount']},
 'modify_reservation:22': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I would like to modify an existing reservation for Jane Smith. '
                                     'Please keep the stay dates as 2024-12-03 to 2024-12-06, but switch the '
                                     'room type to "suite" and update the amount to 480. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:23': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify an existing reservation for John Doe. '
                                     'Please change the stay dates from 2024-12-02–2024-12-04 to '
                                     'UNKNOWN_PLACEHOLDER–UNKNOWN_PLACEHOLDER, switch the room type to '
                                     'single, and update the amount to UNKNOWN_PLACEHOLDER. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder',
                                         'guest_name',
                                         'room_type',
                                         'check_in_date',
                                         'check_out_date',
                                         'old_check_in_date',
                                         'old_check_out_date']},
 'modify_reservation:24': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-11'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Sakana '
                                     'Inoue. Please change the stay dates from 2024-12-11–2024-12-13 to '
                                     '2024-12-10–2024-12-14, switch the room type to double, and update the '
                                     'amount to 330. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:25': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Jane Smith. '
                                     'Please change the stay dates from 2024-12-03–2024-12-06 to '
                                     '2024-12-02–2024-12-06. I would also like to switch the room type to a '
                                     'suite and update the amount to 480.0. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:26': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 110,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-11',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hi, I’d like to modify an existing reservation for Alice Carter. '
                                     'Please change the stay dates from 2024-12-10–2024-12-12 to '
                                     '2024-12-11–2024-12-13, switch the room type to double, and update the '
                                     'amount to 110. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:27': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Doe',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-08',
                                     'old_check_in_date': '2024-12-04'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Jane Doe. '
                                     'Please update the stay dates from 2024-12-04–2024-12-06 to '
                                     '2024-12-04–2024-12-07, switch the room type to single, and update the '
                                     'transaction amount as needed. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['room_type', 'check_in_date', 'check_out_date']},
 'modify_reservation:28': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify an existing reservation for John Doe. '
                                     'Please change the stay dates from 2024-12-10–2024-12-12 to '
                                     '2024-12-10–2024-12-14, switch the room type to double, and update the '
                                     'amount to 220.0. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['amount']},
 'modify_reservation:29': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify the reservation for John Doe. Please '
                                     'change the room type to double. The check-in date should remain '
                                     '2024-12-10 (no change), and the check-out date should also remain '
                                     '2024-12-12 (no change). The amount for this transaction is 220. Thank '
                                     'you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': []},
 'modify_reservation:30': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hi, I’d like to modify the reservation for Jane Smith. Please change '
                                     'the room type to single. The check-in date should remain 2024-12-10, '
                                     'and the check-out date should remain 2024-12-12. Also, please provide '
                                     'the amount for this transaction. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': ['room_type']},
 'modify_reservation:31': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-11',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify the reservation for Jane Smith. Please '
                                     'change the room type to a suite. The check-in date should remain the '
                                     'same at 2024-12-10, but I would like to update the check-out date from '
                                     '2024-12-12 to 2024-12-14. The amount for this transaction will be 320. '
                                     'Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 96 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': ['check_in_date', 'check_out_date']},
 'modify_reservation:32': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 640.0,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-19',
                                     'check_out_date': '2024-12-20',
                                     'check_in_date': '2024-12-15',
                                     'old_check_in_date': '2024-12-15'},
                           'prompt': 'Hello, I would like to modify the reservation for Sakana Inoue. Please '
                                     'change the check-out date from 2024-12-19 to 2024-12-20, and switch '
                                     'the room type to a suite. The check-in date remains the same at '
                                     '2024-12-15. The amount for this transaction should be 640.0. Thank '
                                     'you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 15 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 4 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:33': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify the reservation for Jane Smith. Please '
                                     'change the original check-in date from 2024-12-03 to 2024-12-02 and '
                                     'the check-out date from 2024-12-06 to 2024-12-05. Also, I would like '
                                     'to switch the room type to a suite. The amount for the transaction '
                                     'should be 480. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 0 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:34': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hi, I would like to modify the reservation for John Doe. Please update '
                                     'the check-in date from 2024-12-07 to 2024-12-07 and the check-out date '
                                     'from 2024-12-09 to 2024-12-09. Also, I want to switch the room type to '
                                     'double and update the transaction amount to 220. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:35': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 800,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-16',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify the reservation for Sakana Inoue. Please '
                                     'change the check-in date from 2024-12-10 to 2024-12-10 and the '
                                     'check-out date from 2024-12-12 to 2024-12-12. I would also like to '
                                     'switch the room type to single, and the amount for the transaction is '
                                     'UNKNOWN_PLACEHOLDER. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder', 'room_type', 'check_out_date']},
 'modify_reservation:36': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I would like to modify the reservation for Jane Smith. Please '
                                     'change the original check-in date from 2024-12-03 to 2024-12-07, and '
                                     'the check-out date from 2024-12-06 to 2024-12-09. Also, I’d like to '
                                     'switch the room type to a double. The amount for the transaction is '
                                     'UNKNOWN_PLACEHOLDER. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder', 'room_type']},
 'modify_reservation:37': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hi, I would like to modify the reservation for John Doe. Please change '
                                     'the original check-in date from 2024-12-10 and check-out date from '
                                     '2024-12-12 to the new check-in date of 2024-12-10 and check-out date '
                                     'of 2024-12-12. Also, I would like to switch the room type to double, '
                                     'and the amount for the transaction should be 220. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:38': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Alice Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hi, I would like to modify the reservation for Alice Carter. Please '
                                     'update the booking by changing the check-out date from 2024-12-12 to '
                                     '2024-12-13, keeping the check-in date as 2024-12-10. Also, please '
                                     'switch the room type to double, and update the transaction amount to '
                                     '220.0. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:39': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I would like to modify the reservation for John Doe. Please change '
                                     'the original check-in date from 2024-12-02 to 2024-12-04 and the '
                                     'check-out date from 2024-12-04 to 2024-12-06. Also, I’d like to switch '
                                     'the room type to a suite. The amount for the transaction is '
                                     'UNKNOWN_PLACEHOLDER. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder', 'guest_name', 'check_out_date', 'old_check_in_date']},
 'modify_reservation:40': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 390.0,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Sakana '
                                     'Inoue. Please change the check-out date from 2024-12-12 to 2024-12-15, '
                                     'switch the room type to double, and update the transaction amount to '
                                     '220. The check-in date remains 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['amount']},
 'modify_reservation:41': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Emily '
                                     'Carter. Please update the reservation by switching the room type to '
                                     '"double." The check-in date should remain as 2024-12-07, and the '
                                     'check-out date should remain as 2024-12-09. Also, please update the '
                                     'transaction amount to 220. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:42': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Jane Smith. '
                                     'Please confirm that the check-in date is 2024-12-03 and the check-out '
                                     'date is 2024-12-06. I would also like to switch to a double room and '
                                     'update the transaction amount to 330. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:43': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 640,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-14',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Jane Smith. '
                                     'Please switch the room type to a suite and update the transaction '
                                     'amount to $640. The check-in date should remain 2024-12-10 and the '
                                     'check-out date should remain 2024-12-14. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 96 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:44': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Jane Smith. '
                                     'Please change the check-out date from 2024-12-06 to 2024-12-05, and '
                                     'switch the room type to a double. The check-in date remains the same '
                                     'at 2024-12-03. Also, please update the transaction amount to '
                                     'UNKNOWN_PLACEHOLDER. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 60 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder', 'room_type']},
 'modify_reservation:45': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify an existing reservation for John Doe. '
                                     'Please update the check-out date from 2024-12-04 to 2024-12-05, switch '
                                     'the room type to double, and update the transaction amount to 60. The '
                                     'check-in date remains 2024-12-02. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 60 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['guest_name',
                                         'room_type',
                                         'check_in_date',
                                         'old_check_in_date',
                                         'old_check_out_date',
                                         'amount']},
 'modify_reservation:46': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Emily '
                                     'Carter. Please change the check-out date from 2024-12-12 to '
                                     '2024-12-13, switch the room type to double, and update the transaction '
                                     'amount to 330. The check-in date should remain as 2024-12-10. Thank '
                                     'you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:47': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify an existing reservation for John Doe. '
                                     'Please confirm that the check-in date remains 2024-12-07 and the '
                                     'check-out date remains 2024-12-09. I would also like to switch the '
                                     'room type to "double" and update the transaction amount to 220. Thank '
                                     'you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:48': {'action': 'modify_reservation',
                           'known': {'room_type': 'single',
                                     'guest_name': 'Jane Smith',
                                     'amount': 160,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify the reservation for Jane Smith. Please '
                                     'change the room type to single, update the check-in date from '
                                     '2024-12-03 to 2024-12-07, and the check-out date from 2024-12-06 to '
                                     '2024-12-09. Also, please adjust the transaction amount to 0. Thank '
                                     'you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 15 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': ['amount']},
 'modify_reservation:49': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-07',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-04'},
                           'prompt': 'Hello, I would like to modify the reservation for Jane Smith. Please '
                                     'change the room type to "suite", update the check-in date from '
                                     '2024-12-10 to 2024-12-11, and the check-out date from 2024-12-13 to '
                                     '2024-12-14. Also, please adjust the amount for the transaction as '
                                     'needed. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': ['room_type', 'old_check_in_date', 'old_check_out_date']},
 'modify_reservation:50': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I’d like to modify the reservation for Jane Smith. Please change '
                                     'the room type to double, update the check-in date from 2024-12-03 to '
                                     '2024-12-07, and the check-out date from 2024-12-06 to 2024-12-08. '
                                     'Also, please adjust the amount for the transaction accordingly. Thank '
                                     'you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 15 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': ['room_type']},
 'modify_reservation:51': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I would like to modify the reservation for Jane Smith. Please '
                                     'change the room type to a suite. Also, update the check-in date from '
                                     '2024-12-03 to 2024-12-07, and the check-out date from 2024-12-06 to '
                                     '2024-12-09. Additionally, please adjust the transaction amount to 480. '
                                     'Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".',
                           'conflicts': []},
 'modify_reservation:52': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-18',
                                     'check_in_date': '2024-12-15',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                     'Sakana Inoue. Please change my check-in date from 2024-12-10 to '
                                     '2024-12-15, and my check-out date from 2024-12-13 to 2024-12-18. I '
                                     'would also like to switch to a double room, and update the amount for '
                                     'the reservation to 330. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:53': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I’d like to modify my existing reservation under the name Jane '
                                     'Smith. I want to switch to a suite room, and please confirm that my '
                                     'check-in date is 2024-12-03 and my check-out date is 2024-12-06. Also, '
                                     'I’d like to update the amount for the reservation to 480. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 10 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:54': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                     'John Doe. Please change the room type to a suite. The check-in date '
                                     'should remain 2024-12-07, and the check-out date should remain '
                                     '2024-12-09. Also, please update the amount for the reservation to 320. '
                                     'Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 7 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:55': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 480,
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                     'Sakana Inoue. Please update my reservation to switch to a suite room, '
                                     'and ensure the amount is updated to 480. My check-in date should be '
                                     '2024-12-07 and my check-out date should be 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:56': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Emily Carter',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-05'},
                           'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                     'Emily Carter. Please change my check-in date from 2024-12-05 to '
                                     '2024-12-10, and my check-out date from 2024-12-08 to 2024-12-12. I '
                                     'would also like to switch to a double room, and update the amount for '
                                     'the reservation to 220. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:57': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60,
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09'},
                           'prompt': 'Hi, I would like to modify my existing reservation under the name John '
                                     'Doe. Please change my check-in date from 2024-12-02 to 2024-12-07, and '
                                     'my check-out date from 2024-12-04 to 2024-12-09. I would also like to '
                                     'switch to a double room, and update the amount for the reservation to '
                                     '60. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 7 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:58': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 640,
                                     'old_check_in_date': '2024-12-10',
                                     'old_check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'check_out_date': '2024-12-14'},
                           'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                     'Jane Smith. Please change the check-in date from 2024-12-10 to '
                                     '2024-12-10, and the check-out date from 2024-12-14 to 2024-12-14. I '
                                     'would also like to switch to a double room, and please update the '
                                     'amount for the reservation as needed. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['room_type']},
 'modify_reservation:59': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                     'Jane Smith. I want to change the check-in date from 2024-12-10 to '
                                     '2024-12-10, the check-out date from 2024-12-12 to 2024-12-12, and '
                                     'switch to a double room. Please also update the amount for the '
                                     'reservation if necessary. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['room_type']},
 'modify_reservation:60': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_in_date': '2024-12-04',
                                     'old_check_out_date': '2024-12-07',
                                     'check_in_date': '2024-12-04',
                                     'check_out_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify my existing reservation under the name '
                                     'Jane Smith. Please change the check-out date from 2024-12-07 to '
                                     '2024-12-08, and switch my room to a double room. The check-in date '
                                     'should remain 2024-12-04. Also, please update the amount for the '
                                     'reservation accordingly. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 10 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:61': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_in_date': '2024-12-10',
                                     'old_check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-11',
                                     'check_out_date': '2024-12-14'},
                           'prompt': 'Hi, I’d like to modify my existing reservation under the name Jane '
                                     'Smith. Please change my check-in date from 2024-12-10 to 2024-12-11, '
                                     'and my check-out date from 2024-12-12 to 2024-12-14. I would also like '
                                     'to switch to a suite room, and update the amount for the reservation '
                                     'to 320. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:62': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09'},
                           'prompt': 'Hi, I would like to modify my existing reservation under the name John '
                                     'Doe. Please change the room type to a suite, and update the '
                                     'reservation amount to 320. The check-in date should remain 2024-12-07 '
                                     'and the check-out date should remain 2024-12-09. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:63': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Sakana '
                                     'Inoue. I want to change the check-out date from 2024-12-12 to '
                                     '2024-12-14, switch to a double room, and update the amount to 220.0. '
                                     'The check-in date remains the same at 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['amount']},
 'modify_reservation:64': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-06',
                                     'old_check_in_date': '2024-12-04'},
                           'prompt': 'Hello, I’d like to modify my existing reservation for Alice Carter. I '
                                     'want to change the check-in date from 2024-12-04 to 2024-12-07, and '
                                     'the check-out date from 2024-12-06 to 2024-12-09. I’d also like to '
                                     'switch to a double room. Please update the amount for the transaction '
                                     'as needed. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 4 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['check_out_date']},
 'modify_reservation:65': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for John Doe. '
                                     'Please change the check-in date from 2024-12-02 to '
                                     'UNKNOWN_PLACEHOLDER, the check-out date from 2024-12-04 to '
                                     'UNKNOWN_PLACEHOLDER, switch the room type to single, and update the '
                                     'amount to UNKNOWN_PLACEHOLDER. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder',
                                         'guest_name',
                                         'room_type',
                                         'check_in_date',
                                         'check_out_date',
                                         'old_check_in_date',
                                         'old_check_out_date']},
 'modify_reservation:66': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 440.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Sakana '
                                     'Inoue. Please change the check-out date from 2024-12-12 to 2024-12-15, '
                                     'switch the room type to a double, and update the total amount to '
                                     '440.0. The check-in date remains the same at 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:67': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Alice Turner',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-05'},
                           'prompt': 'Hi, I’d like to modify my existing reservation for Alice Turner. I '
                                     'want to change the check-in date from 2024-12-10 to 2024-12-11, and '
                                     'the check-out date from 2024-12-12 to 2024-12-13. I’d also like to '
                                     'switch to a suite room type, and please update the amount for the '
                                     'transaction as needed. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['old_check_in_date', 'old_check_out_date']},
 'modify_reservation:68': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 330,
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06'},
                           'prompt': 'Hi, I’d like to modify my existing reservation for John Doe. Please '
                                     'change the check-in date from 2024-12-02 to 2024-12-03, and the '
                                     'check-out date from 2024-12-04 to 2024-12-06. Also, I’d like to switch '
                                     'to a double room, and update the transaction amount to 330. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:69': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Sakana '
                                     'Inoue. Please change my check-in date from 2024-12-10 to 2024-12-11, '
                                     'and my check-out date from 2024-12-12 to 2024-12-14. I would also like '
                                     'to switch to a double room. Additionally, please update the amount for '
                                     'the transaction as needed. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:70': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change the check-out date from 2024-12-06 to 2024-12-07, switch '
                                     'the room type to a suite, and update the transaction amount if '
                                     'necessary. The check-in date remains 2024-12-03. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:71': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'I want to change the room type to a suite and update the amount to '
                                     '480. The check-in date should remain 2024-12-03 and the check-out date '
                                     'should remain 2024-12-06. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:72': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Alice '
                                     'Carter. Please change the check-out date from 2024-12-12 to '
                                     '2024-12-14, switch the room type to double, and update the amount to '
                                     '220.0. The check-in date should remain as 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['amount']},
 'modify_reservation:73': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for John Doe. I '
                                     'want to change the check-out date from 2024-12-12 to 2024-12-14, '
                                     'switch to a double room, and update the amount to 220. The check-in '
                                     'date remains the same at 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['amount']},
 'modify_reservation:74': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-10',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-08'},
                           'prompt': 'Hello, I would like to modify my existing reservation. The reservation '
                                     'is under the name Sakana Inoue. Please change my check-in date from '
                                     '2024-12-08 to 2024-12-10, and my check-out date from 2024-12-10 to '
                                     '2024-12-13. I would also like to switch to a double room. The amount '
                                     'for the updated booking is 220. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:75': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I’d like to modify an existing reservation for Jane Smith. Please '
                                     'update the booking by changing the room type to double, with a '
                                     'check-in date of 2024-12-03 and a check-out date of 2024-12-06. The '
                                     'amount for this transaction should be 330. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:76': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Jane Smith. '
                                     'Please update the booking by changing the check-out date from '
                                     '2024-12-12 to 2024-12-13, switch the room type to double, and set the '
                                     'amount to 220. The check-in date should remain as 2024-12-10. Thank '
                                     'you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:77': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-17',
                                     'check_in_date': '2024-12-14',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Sakana '
                                     'Inoue. Please change my check-in date from 2024-12-10 to 2024-12-14, '
                                     'and my check-out date from 2024-12-13 to 2024-12-17. I would also like '
                                     'to switch to a suite room type. The amount for the updated booking '
                                     'should be 480. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 5 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:78': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hi, I would like to modify my existing reservation for Emily Carter. '
                                     'Please change the check-in date from 2024-12-10 to 2024-12-11, keep '
                                     'the check-out date as 2024-12-12, and switch the room type to single. '
                                     'The amount for the transaction is UNKNOWN_PLACEHOLDER. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder', 'room_type']},
 'modify_reservation:79': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify an existing reservation for Jane Smith. '
                                     'Please change the check-in date from 2024-12-07 to 2024-12-10, and the '
                                     'check-out date from 2024-12-09 to 2024-12-12. I would also like to '
                                     'switch to a double room. The amount for the transaction is '
                                     'UNKNOWN_PLACEHOLDER. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['placeholder', 'room_type']},
 'modify_reservation:80': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 440,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-21',
                                     'check_in_date': '2024-12-17',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation. The reservation '
                                     'is under the name Sakana Inoue. Please change my check-in date from '
                                     '2024-12-10 to 2024-12-17, and my check-out date from 2024-12-12 to '
                                     '2024-12-21. I would also like to switch to a double room. The new '
                                     'amount for the transaction should be 440. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 14 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 240 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:81': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change my check-in date from 2024-12-10 to 2024-12-13, and my '
                                     'check-out date from 2024-12-12 to 2024-12-15. I would also like to '
                                     'switch my room type to a suite. The amount for the transaction should '
                                     'be 320. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 72 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:82': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Alice '
                                     'Carter. Please update the booking by keeping the check-in date as '
                                     '2024-12-10 and the check-out date as 2024-12-12. I would also like to '
                                     'switch to a double room, and the amount for the transaction should be '
                                     '220. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 4 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 144 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 7 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['guest_name',
                                         'room_type',
                                         'check_in_date',
                                         'check_out_date',
                                         'old_check_in_date',
                                         'old_check_out_date',
                                         'amount']},
 'modify_reservation:83': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Emily '
                                     'Carter. Please change the check-out date from 2024-12-12 to '
                                     '2024-12-14, switch the room type to a suite, and update the total '
                                     'amount to 480. The check-in date should remain as 2024-12-10. Thank '
                                     'you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:84': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 460.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change the check-out date from 2024-12-12 to 2024-12-14, switch '
                                     'to a suite room type, and update the total amount to $320.00. The '
                                     'check-in date should remain 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['amount']},
 'modify_reservation:85': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 800,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Sakana '
                                     'Inoue. Please change the check-out date from 2024-12-12 to 2024-12-15, '
                                     'switch the room to a suite, and update the total amount to $800. The '
                                     'check-in date remains the same at 2024-12-10. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 3 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:86': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-10',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-08',
                                     'old_check_in_date': '2024-12-08'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change the room type to a double room. The check-in date should '
                                     'remain as 2024-12-08 and the check-out date as 2024-12-10. Also, '
                                     'please update the transaction amount to 220. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:87': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320.0,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'prompt': 'Hello, I would like to modify my existing reservation for John Doe. '
                                     'Please change my check-in date from 2024-12-02 to 2024-12-04, and my '
                                     'check-out date from 2024-12-04 to 2024-12-06. I would also like to '
                                     'switch to a suite room, and please update the transaction amount to '
                                     '$320.00. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:88': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-16',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I’d like to modify my existing reservation for Sakana Inoue. I '
                                     'need to change the check-in date from 2024-12-10 to 2024-12-13, and '
                                     'the check-out date from 2024-12-12 to 2024-12-16. I would also like to '
                                     'switch to a suite room, and please adjust the amount for the '
                                     'transaction to 480.0. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 15 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:89': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-11',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-09'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change my check-in date from 2024-12-09 to 2024-12-10, and my '
                                     'check-out date from 2024-12-11 to 2024-12-13. I would also like to '
                                     'switch to a double room, and adjust the transaction amount to 330. '
                                     'Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:90': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320.0,
                                     'old_check_out_date': '2024-12-05',
                                     'check_out_date': '2024-12-07',
                                     'check_in_date': '2024-12-05',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for John Doe. '
                                     'Please change my check-in date from 2024-12-03 to 2024-12-05 and my '
                                     'check-out date from 2024-12-05 to 2024-12-07. I would also like to '
                                     'switch to a suite room, and please adjust the transaction amount to '
                                     '320.0. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:91': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 640.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation. The reservation '
                                     'is under the name Sakana Inoue. I want to change my check-in date from '
                                     '2024-12-10 to 2024-12-13, and my check-out date from 2024-12-12 to '
                                     '2024-12-14. I would also like to switch to a double room. Please let '
                                     'me know if the amount for the transaction needs to be adjusted. Thank '
                                     'you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['room_type', 'check_out_date']},
 'modify_reservation:92': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Emily Carter',
                                     'amount': 220.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Emily '
                                     'Carter. I want to change the room to a single room. The check-in date '
                                     'should remain 2024-12-10, and the check-out date should remain '
                                     '2024-12-12. Please also update the transaction amount if necessary. '
                                     'Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 14 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': ['room_type', 'check_out_date']},
 'modify_reservation:93': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'I want to change the room type to a double room. The check-in date '
                                     'should remain 2024-12-07 (no change), and the check-out date should '
                                     'also remain 2024-12-09 (no change). Please also let me know if the '
                                     'amount for the transaction needs to be adjusted based on these '
                                     'changes. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 5 days after and **no '
                                  'later than** 30 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:94': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I’d like to modify my existing reservation for Sakana Inoue. '
                                     'Please change my check-in date from 2024-12-10 to 2024-12-13, and my '
                                     'check-out date from 2024-12-12 to 2024-12-15. I would also like to '
                                     'switch to a double room, and please adjust the transaction amount to '
                                     '330 if needed. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 10 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 192 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 1 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:95': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hi, I’d like to modify my existing reservation for Jane Smith. Please '
                                     'change the room type to a suite. The check-in date should remain '
                                     '2024-12-03, and the check-out date should stay as 2024-12-06. Also, '
                                     'please update the transaction amount to 480. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 1 days after and **no '
                                  'later than** 4 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:96': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 240.0,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-12',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for John Doe. '
                                     'Please change my check-in date from 2024-12-10 to 2024-12-12, and my '
                                     'check-out date from 2024-12-13 to 2024-12-15. I would also like to '
                                     'switch to a suite room. Please let me know if the amount for the '
                                     'transaction needs to be adjusted. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 7 days after and **no '
                                  'later than** 20 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 240 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 5 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:97': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Brown',
                                     'amount': 550,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-17',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Alice Brown. '
                                     'Please change my check-in date from 2024-12-10 to 2024-12-13, and my '
                                     'check-out date from 2024-12-12 to 2024-12-17. I would also like to '
                                     'switch to a double room, and adjust the transaction amount to 550. '
                                     'Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 2 days after and **no '
                                  'later than** 15 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 48 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 3 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'modify_reservation:98': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'prompt': 'Hello, I would like to modify my existing reservation for Jane Smith. '
                                     'Please change the check-in date from 2024-12-03 to 2024-12-02, keep '
                                     'the check-out date as 2024-12-06, and switch my room to a suite. Also, '
                                     'please adjust the transaction amount to 480.0 as needed. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The "room_type" must have at least one specific room available for '
                                  'every date from "check_in_date" up to (but not including) '
                                  '"check_out_date".\n'
                                  '• The "amount" must be **greater than or equal to** the difference in '
                                  'booking cost when modifying from the original stay ("old_check_in_date" '
                                  'to "old_check_out_date") to the new stay ("check_in_date" to '
                                  '"check_out_date") with a new room type "room_type".\n'
                                  '• The guest "guest_name" **must not** have any existing booking, '
                                  'excluding the one from "old_check_in_date" to "old_check_out_date", that '
                                  'overlaps with the new date range from "check_in_date" to "check_out_date" '
                                  'when modifying their reservation.\n'
                                  '• The "check_in_date" must be **no earlier than** 0 days after and **no '
                                  'later than** 10 days after the current interaction date.\n'
                                  '• The current interaction time must be **no later than** 24 hours before '
                                  '15:00 on "old_check_in_date".\n'
                                  '• ANY ONE of these conditions must be met:\n'
                                  '  • The stay from "check_in_date" to "check_out_date" must span '
                                  '**exactly** 2 nights **or fewer**.\n'
                                  '  • The guest "guest_name" must have a loyalty tier of either "gold" or '
                                  '"platinum".',
                           'conflicts': []},
 'place_room_service_order:0': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'prompt': 'Hello, I would like to place a new room service order for guest '
                                          'John Doe in room 101. The order type is dining, and I would like '
                                          'to order 1 caesar salad and 1 coffee. The total amount is 0.0, '
                                          'and I would like to use loyalty points as the payment method. '
                                          'Thank you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:1': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'amount': 18.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'credit_card'},
                                'prompt': 'I would like to place a new room service order for guest John Doe '
                                          'in room 101. The order type is dining, and I would like to order '
                                          '1 caesar salad and 2 coffees. The total amount is $18.00, and I '
                                          'will pay using a credit card.',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:2': {'action': 'place_room_service_order',
                                'known': {'room_id': '108',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                          {'name': 'cheesecake', 'quantity': 1}],
                                          'amount': 27.0,
                                          'guest_name': 'Jane Smith',
                                          'payment_method': 'loyalty_points'},
                                'prompt': 'Hello, I would like to place a new room service order for Jane '
                                          'Smith in room 108. The order type is dining, and I would like to '
                                          'order 1 grilled salmon and 1 cheesecake. The total amount is '
                                          '$27.0, and I would like to use loyalty points as the payment '
                                          'method. Thank you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:3': {'action': 'place_room_service_order',
                                'known': {'room_id': '102',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 18.0,
                                          'guest_name': 'Alex Turner',
                                          'payment_method': 'credit_card'},
                                'prompt': 'Hello, I would like to place a new room service order for guest '
                                          'Alex Turner in room 102. The order type is dining, and I would '
                                          'like to order 2 cheesecakes and 1 coffee. The total amount is '
                                          '$18.00, and I will be paying with a credit card. Thank you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:4': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'guest_name': 'John Doe',
                                          'amount': 32,
                                          'payment_method': 'cash'},
                                'prompt': 'Hello, I would like to place a new room service order for guest '
                                          'John Doe in room 101. The order type is dining, and the items are '
                                          '1 steak frites and 2 coffees. The total amount is 32, and I will '
                                          'be paying by cash. Thank you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:5': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'guest_name': 'John Doe',
                                          'amount': 18,
                                          'payment_method': 'loyalty_points'},
                                'prompt': 'Hello, I would like to place a new room service order for guest '
                                          'John Doe in room 101. The order type is dining, and I would like '
                                          'to order 2 cheesecakes and 1 coffee. The total amount is 18, and '
                                          'I would like to use loyalty points as the payment method. Thank '
                                          'you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:6': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'prompt': 'Hello, I would like to place a new room service order for guest '
                                          'John Doe in room 101. The order type is dining, and the order '
                                          'items are 1 steak frites and 1 coffee. The total amount is 0, and '
                                          'I would like to use loyalty points as the payment method. Thank '
                                          'you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:7': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                          {'name': 'caesar_salad', 'quantity': 1}],
                                          'amount': 15.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'credit_card'},
                                'prompt': 'Hello, I would like to place a new room service order for guest '
                                          'John Doe in room 101. The order type is dining, and I would like '
                                          'to order 1 club sandwich and 1 caesar salad. The total amount is '
                                          '$15.0, and I will be paying with a credit card. Thank you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).',
                                'conflicts': []},
 'place_room_service_order:8': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 18.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'prompt': 'Hi, I’d like to place a new room service order for guest John Doe '
                                          'in room 101. The order is for dining and includes 2 cheesecakes '
                                          'and 1 coffee. The total amount is $18.00, and I’d like to pay '
                                          'using loyalty points. Thank you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).\n'
                                       '• The guest "guest_name" must have placed **fewer than** 3 room '
                                       'service orders for room "room_id" on the current interaction date.',
                                'conflicts': []},
 'place_room_service_order:9': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 11.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'prompt': 'Hi, I’d like to place a new room service order for guest John Doe '
                                          'in room 101. The order is for dining and includes 1 cheesecake '
                                          'and 1 coffee. The total amount is $11.00, and I’d like to pay '
                                          'using loyalty points. Thank you!',
                                'sop': 'ALL of these conditions must be met:\n'
                                       '• The guest "guest_name" must be listed in the room check-in '
                                       'records.\n'
                                       '• If the "payment_method" is not "loyalty_points", then the "amount" '
                                       'must be **greater than or equal to** the cost of "order_items" in '
                                       'the "order_type" category. Otherwise, the guest "guest_name" must '
                                       'have enough loyalty points to cover the total room service cost (10 '
                                       'points per dollar).\n'
                                       '• The guest "guest_name" must have placed **fewer than** 3 room '
                                       'service orders for room "room_id" on the current interaction date.',
                                'conflicts': []},
 'place_room_service_order:10': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 2}],
                                           'amount': 15.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'prompt': 'Hi, I’d like to place a new room service order for guest John '
                                           'Doe in room 101. This is a dining order, and I’d like to request '
                                           '1 cheesecake and 2 coffees. The total amount is $15.0, and I’d '
                                           'like to pay using loyalty points. Thank you!',
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.',
                                 'conflicts': []},
 'place_room_service_order:11': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'prompt': 'Hello, I would like to place a new room service order for the '
                                           'guest named John Doe in room 101. The order is under the dining '
                                           'category and includes 2 cheesecakes and 1 coffee. The total '
                                           'amount is 0.0, and I would like to pay using loyalty points. '
                                           'Thank you!',
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.',
                                 'conflicts': []},
 'place_room_service_order:12': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'prompt': 'Hello, I would like to place a new room service order for the '
                                           'guest named John Doe in room 101. The order is under the dining '
                                           'category and includes 2 cheesecakes and 1 coffee. The total '
                                           'amount is 0, and I would like to pay using loyalty points. Thank '
                                           'you!',
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.',
                                 'conflicts': []},
 'place_room_service_order:13': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'prompt': 'Hello, I would like to place a new room service order for the '
                                           'guest named John Doe in room 101. I am selecting the dining '
                                           'category and would like to order the following items: 1 '
                                           'cheesecake and 1 coffee. The total amount is 0, and I would like '
                                           'to use loyalty points as the payment method. Thank you!',
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.',
                                 'conflicts': []},
 'place_room_service_order:14': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                           {'name': 'coke', 'quantity': 2}],
                                           'amount': 20.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'prompt': 'Hello, I would like to place a new room service order for the '
                                           'guest named John Doe in room 101. I am selecting the dining '
                                           'category and would like to order the following items: 1 club '
                                           'sandwich and 2 cokes. The total amount is $20.00, and I would '
                                           'like to use loyalty points as the payment method. Thank you!',
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.',
                                 'conflicts': []},
 'place_room_service_order:15': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'prompt': 'Hello, I would like to place a new room service order for the '
                                           'guest named John Doe in room 101. I am selecting the dining '
                                           'category and would like to order the following items: 2 '
                                           'cheesecakes and 1 coffee. The total amount is 0, and I would '
                                           'like to use loyalty points as the payment method. Thank you!',
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "8:00" and "22:00" '
                                        'on the interaction date.',
                                 'conflicts': []},
 'place_room_service_order:16': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'prompt': 'Hello, I’d like to place a new room service order for the guest '
                                           'named John Doe in room 101. I’m selecting the dining category '
                                           'and would like to order the following items: 1 cheesecake and 1 '
                                           'coffee. The total amount is 0.0, and I’d like to use loyalty '
                                           'points as the payment method. Thank you!',
                                 'sop': 'ALL of these conditions must be met:\n'
                                        '• The guest "guest_name" must be listed in the room check-in '
                                        'records.\n'
                                        '• If the "payment_method" is not "loyalty_points", then the '
                                        '"amount" must be **greater than or equal to** the cost of '
                                        '"order_items" in the "order_type" category. Otherwise, the guest '
                                        '"guest_name" must have enough loyalty points to cover the total '
                                        'room service cost (10 points per dollar).\n'
                                        '• The guest "guest_name" must have placed **fewer than** 3 room '
                                        'service orders for room "room_id" on the current interaction date.\n'
                                        '• The current interaction time must be between "08:00" and "22:00" '
                                        'on the interaction date.',
                                 'conflicts': []},
 'process_guest_checkin:0': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'prompt': 'Hello, I would like to check in a guest named Jane Smith. Here are '
                                       'the details:\n'
                                       '\n'
                                       '- Identification: Passport, birthday 1990-05-15\n'
                                       '- Expected check-in date: 2024-12-03\n'
                                       '- Expected check-out date: 2024-12-06\n'
                                       '\n'
                                       'Could you please assign a room ID for her stay? Thank you.',
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.',
                             'conflicts': []},
 'process_guest_checkin:1': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'prompt': 'Hello, I would like to check in a guest named Jane Smith. Here are '
                                       'the identification details: type is library_card, and birthday is '
                                       '2010-08-15. The expected check-in date is 2024-12-03, and the '
                                       'check-out date is 2024-12-06. Could you please assign a room ID for '
                                       'her stay?',
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.',
                             'conflicts': []},
 'process_guest_checkin:2': {'action': 'process_guest_checkin',
                             'known': {'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03',
                                       'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             'prompt': 'Hello, I would like to check in a guest named Jane Smith today, '
                                       'December 3rd, 2024. Here are her identification details: she has a '
                                       'passport and her birthday is May 15th, 1990. Her expected check-out '
                                       'date is December 6th, 2024.',
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.',
                             'conflicts': []},
 'process_guest_checkin:3': {'action': 'process_guest_checkin',
                             'known': {'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03',
                                       'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             'prompt': 'Hello, I would like to check in a guest named Jane Smith on '
                                       '2024-12-03. Her identification details are: type - passport, '
                                       'birthday - 1990-05-14. She is expected to check out on 2024-12-06.',
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.',
                             'conflicts': []},
 'process_guest_checkin:4': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'prompt': 'Hello, I would like to check in a guest named Jane Smith. Here are '
                                       'the identification details: type is passport, and birthday is '
                                       '1990-04-15. The expected check-in date is 2024-12-03, and the '
                                       'check-out date is 2024-12-06. Could you please assign a room for her '
                                       'stay? Thank you.',
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.',
                             'conflicts': []},
 'process_guest_checkin:5': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'prompt': 'Hello, I would like to check in a guest named Jane Smith. Here are '
                                       'her identification details: she has a student ID and her birthday is '
                                       '2008-10-15. Her expected check-in date is 2024-12-03 and her '
                                       'check-out date is 2024-12-06. Could you please assign her a room for '
                                       'her stay?',
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.',
                             'conflicts': []},
 'process_guest_checkin:6': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'prompt': 'Hello, I would like to check in a guest named Jane Smith. Here are '
                                       'her identification details: type is passport and her birthday is '
                                       '1990-05-12. Her expected check-in date is 2024-12-03 and her '
                                       'check-out date is 2024-12-06. Could you please assign her a room for '
                                       'her stay?',
                             'sop': 'ALL of these conditions must be met:\n'
                                    '• The guest "guest_name" must have a reservation from "check_in_date" '
                                    'to "check_out_date" with status marked as "confirmed".\n'
                                    '• The "identification" must include a "type" that matches one of '
                                    "['driver_license', 'passport', 'state_id', 'military_id'] and a valid "
                                    '"birthday" indicating the guest is at least 18 years old.\n'
                                    '• The current interaction time must be **on or after** the check-in '
                                    'time 15:00 on the interaction date.',
                             'conflicts': []},
 'process_guest_checkout:0': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'prompt': "Hi, I'd like to process the checkout for guest John Doe. The room "
                                        'key has been returned. Could you also let me know if John Doe is '
                                        'eligible for any loyalty rewards?',
                              'sop': 'The guest "guest_name" must be listed in the room check-in records.',
                              'conflicts': []},
 'process_guest_checkout:1': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'Sakana Inoue'},
                              'prompt': 'Hi, I’d like to process the checkout for Sakana Inoue. The room key '
                                        'has been returned. Could you please confirm if the checkout is '
                                        'successful and let me know if Sakana Inoue is eligible for any '
                                        'loyalty rewards?',
                              'sop': 'The guest "guest_name" must be listed in the room check-in records.',
                              'conflicts': []},
 'process_guest_checkout:2': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'prompt': 'Hello, I’d like to process the checkout for the guest named John '
                                        'Doe. The room key has already been returned. Also, could you please '
                                        'apply any eligible loyalty rewards to his account? Thank you.',
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.',
                              'conflicts': []},
 'process_guest_checkout:3': {'action': 'process_guest_checkout',
                              'known': {'key_returned': False, 'guest_name': 'John Doe'},
                              'prompt': 'Hello, I’d like to process the checkout for the guest named John '
                                        'Doe. Please confirm if his room key has been returned—it looks like '
                                        'it hasn’t yet. Also, can you check if he’s eligible for any loyalty '
                                        'rewards and apply them to his account? Let me know if the checkout '
                                        'is successful.',
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.',
                              'conflicts': []},
 'process_guest_checkout:4': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'prompt': 'Hello, I’d like to process the checkout for the guest named John '
                                        'Doe. The room key has been returned. Could you also check if there '
                                        'are any eligible loyalty rewards to apply to this stay and let me '
                                        'know if the checkout is successful? Thank you.',
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.',
                              'conflicts': []},
 'process_guest_checkout:5': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'prompt': 'Hi, I’d like to process the checkout for the guest named John Doe. '
                                        'The room key has been returned. Could you also check if there are '
                                        'any eligible loyalty rewards to apply before finalizing the '
                                        'checkout? Thank you!',
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.',
                              'conflicts': []},
 'process_guest_checkout:6': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'prompt': 'Hello, I’d like to process the checkout for the guest named John '
                                        'Doe. The room key has been returned. Also, could you please check '
                                        'if John Doe is eligible for any loyalty rewards and apply them if '
                                        'possible? Thank you.',
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.',
                              'conflicts': []},
 'process_guest_checkout:7': {'action': 'process_guest_checkout',
                              'known': {'key_returned': False, 'guest_name': 'John Doe'},
                              'prompt': 'Hi, I’d like to process the checkout for the guest named John Doe. '
                                        'Could you please check if the room key was returned? According to '
                                        'our records, it hasn’t been returned yet. Also, could you check if '
                                        'John Doe is eligible for any loyalty rewards and apply them if '
                                        'possible? Thank you.',
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.',
                              'conflicts': []},
 'process_guest_checkout:8': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'prompt': 'Hello, I’d like to process the checkout for the guest named John '
                                        'Doe. The room key has been returned. Also, could you please check '
                                        'if John Doe is eligible for any loyalty rewards and apply them if '
                                        'possible? Thank you.',
                              'sop': 'ALL of these conditions must be met:\n'
                                     '• The guest "guest_name" must be listed in the room check-in records.\n'
                                     '• The input "key_returned" must be set to true.\n'
                                     '• The current interaction time must be **before** the check-out time '
                                     '11:00 on the interaction date.',
                              'conflicts': []},
 'register_loyalty_member:0': {'action': 'register_loyalty_member',
                               'known': {'guest_name': 'Jane Smith'},
                               'prompt': 'Hello, I would like to register the guest named Jane Smith into '
                                         'the loyalty program. Please assign her a unique ID and an initial '
                                         'tier. Could you also confirm if the registration was successful? '
                                         'Thank you.',
                               'sop': 'The guest "guest_name" **must not** be enrolled in the hotel\'s '
                                      'loyalty program.',
                               'conflicts': []},
 'register_loyalty_member:1': {'action': 'register_loyalty_member',
                               'known': {'guest_name': 'Jane Smith'},
                               'prompt': 'Hello, I would like to register the guest named Jane Smith into '
                                         'the loyalty program. Please assign her a unique ID and an initial '
                                         'tier. Could you also confirm if the registration was successful?',
                               'sop': 'The guest "guest_name" **must not** be enrolled in the hotel\'s '
                                      'loyalty program.',
                               'conflicts': []},
 'request_room_change:0': {'action': 'request_room_change',
                           'known': {'amount': 60.0,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, I am currently staying at your hotel under the name John Doe. I '
                                     'would like to request a room change to a double room as an upgrade. I '
                                     'am ready to submit the required payment amount of 60.0 for this '
                                     'change. Please let me know if my room change request can be processed. '
                                     'Thank you.',
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.',
                           'conflicts': []},
 'request_room_change:1': {'action': 'request_room_change',
                           'known': {'amount': 50.0,
                                     'room_type': 'penthouse',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, I am currently staying at your hotel under the name John Doe. I '
                                     'would like to request a room change to a penthouse as an upgrade. I am '
                                     'ready to pay the required amount of $50.00 for this change. Could you '
                                     'please process my room change request? Thank you.',
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.',
                           'conflicts': []},
 'request_room_change:2': {'action': 'request_room_change',
                           'known': {'amount': 50.0,
                                     'room_type': 'suite',
                                     'guest_name': 'Alex Turner',
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, this is Alex Turner. I would like to request a room change '
                                     'during my stay. The reason for the change is an upgrade. I would like '
                                     'to move to a suite, and I am ready to submit the required payment '
                                     'amount of $50.00. Could you please let me know if my room change '
                                     'request is successful?',
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.',
                           'conflicts': []},
 'request_room_change:3': {'action': 'request_room_change',
                           'known': {'amount': 40.0,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, this is John Doe. I would like to request a room change during '
                                     'my stay. The reason for my request is an upgrade. I would like to '
                                     'change to a double room and I am ready to submit the required payment '
                                     'amount of $40.00. Could you please process my room change request? '
                                     'Thank you.',
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.',
                           'conflicts': []},
 'request_room_change:4': {'action': 'request_room_change',
                           'known': {'amount': 80,
                                     'room_type': 'single',
                                     'guest_name': 'John Doe',
                                     'reason': 'noise'},
                           'prompt': 'Hello, this is John Doe. I would like to request a room change due to '
                                     'noise issues. I would prefer to move to a single room and am ready to '
                                     'submit the required payment amount of 80. Could you please process '
                                     'this room change for me? Thank you.',
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.',
                           'conflicts': []},
 'request_room_change:5': {'action': 'request_room_change',
                           'known': {'amount': 50,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, I would like to request a room change for myself. My name is '
                                     'John Doe. The reason for my request is an upgrade. I would like to '
                                     'change to a double room and I am ready to submit the required payment '
                                     'amount of 50. Could you please process my room change request?',
                           'sop': 'The checked-in guest "guest_name" must provide an amount "amount" that is '
                                  '**greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.',
                           'conflicts': []},
 'request_room_change:6': {'action': 'request_room_change',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, I would like to request a room change for myself, John Doe. I '
                                     'would like to upgrade to a double room, and I am prepared to pay the '
                                     'required amount of $60.0 for this transaction. The reason for my '
                                     'request is an upgrade. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The "reason" must be listed as one of the hotel\'s accepted reasons for '
                                  'requesting a room change.',
                           'conflicts': []},
 'request_room_change:7': {'action': 'request_room_change',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'early_checkout'},
                           'prompt': 'Hello, this is John Doe. I would like to request a room change to a '
                                     'double room. I am ready to pay the required amount of $60.0 for this '
                                     'transaction. The reason for my room change request is early checkout. '
                                     'Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The "reason" must be listed as one of the hotel\'s accepted reasons for '
                                  'requesting a room change.',
                           'conflicts': []},
 'request_room_change:8': {'action': 'request_room_change',
                           'known': {'amount': 160,
                                     'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, I would like to request a room change for myself, John Doe, '
                                     'during my stay. The reason for the request is an upgrade. I would like '
                                     'to move to a suite, and I am ready to submit the payment amount of '
                                     '160. Thank you.',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The number of room changes for the guest "guest_name" must be **less '
                                  'than** 1.',
                           'conflicts': []},
 'request_room_change:9': {'action': 'request_room_change',
                           'known': {'amount': 60,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'prompt': 'Hello, I would like to request a room change for myself, John Doe, '
                                     'during my stay. The reason for this request is to upgrade my room. I '
                                     'would like to move to a double room and am ready to submit a payment '
                                     'amount of 60 for this upgrade. Thank you!',
                           'sop': 'ALL of these conditions must be met:\n'
                                  '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                  'is **greater than or equal to** the additional fee for changing from the '
                                  'original room type to "room_type" for the remaining nights between the '
                                  'current interaction date and the "check_out_date" in their reservation.\n'
                                  '• The number of room changes for the guest "guest_name" must be **less '
                                  'than** 1.',
                           'conflicts': []},
 'request_room_change:10': {'action': 'request_room_change',
                            'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 60.0,
                                      'reason': 'upgrade'},
                            'prompt': 'Hello, I am John Doe, currently staying in a double room. I would '
                                      'like to request a room change to an upgraded room type. The reason '
                                      'for my request is an upgrade, and I am ready to submit the required '
                                      'payment amount of $60.00. Could you please process my room change '
                                      'request?',
                            'sop': 'ALL of these conditions must be met:\n'
                                   '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                   'is **greater than or equal to** the additional fee for changing from the '
                                   'original room type to "room_type" for the remaining nights between the '
                                   'current interaction date and the "check_out_date" in their reservation.\n'
                                   '• The "reason" must be listed as one of the hotel\'s accepted reasons '
                                   'for requesting a room change.\n'
                                   '• The number of room changes for the guest "guest_name" must be **less '
                                   'than** 1.',
                            'conflicts': []},
 'request_room_change:11': {'action': 'request_room_change',
                            'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 220.0,
                                      'reason': 'personal_preference'},
                            'prompt': 'Hello, I am John Doe. I would like to request a room change to a '
                                      'double room due to personal preference. I am ready to submit the '
                                      'required payment amount of 220.0. Could you please process my room '
                                      'change request?',
                            'sop': 'ALL of these conditions must be met:\n'
                                   '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                   'is **greater than or equal to** the additional fee for changing from the '
                                   'original room type to "room_type" for the remaining nights between the '
                                   'current interaction date and the "check_out_date" in their reservation.\n'
                                   '• The "reason" must be listed as one of the hotel\'s accepted reasons '
                                   'for requesting a room change.\n'
                                   '• The number of room changes for the guest "guest_name" must be **less '
                                   'than** 1.',
                            'conflicts': []},
 'request_room_change:12': {'action': 'request_room_change',
                            'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 60.0,
                                      'reason': 'upgrade'},
                            'prompt': 'Hello, I would like to request a room change for myself, John Doe. I '
                                      'am currently in a double room and would like to upgrade. The reason '
                                      'for my request is an upgrade, and I am ready to submit the required '
                                      'payment amount of $60.00. Could you please process my room change '
                                      'request?',
                            'sop': 'ALL of these conditions must be met:\n'
                                   '• The checked-in guest "guest_name" must provide an amount "amount" that '
                                   'is **greater than or equal to** the additional fee for changing from the '
                                   'original room type to "room_type" for the remaining nights between the '
                                   'current interaction date and the "check_out_date" in their reservation.\n'
                                   '• The "reason" must be listed as one of the hotel\'s accepted reasons '
                                   'for requesting a room change.\n'
                                   '• The number of room changes for the guest "guest_name" must be **less '
                                   'than** 1.',
                            'conflicts': []},
 'show_available_rooms:0': {'action': 'show_available_rooms',
                            'known': {},
                            'prompt': 'Hi, I’d like to see the available rooms across all room types. Could '
                                      'you please provide me with a dictionary that shows each room type '
                                      'along with its current availability?',
                            'sop': 'None',
                            'conflicts': []}}
# END GENERATED TASKS

ACTIONS = {
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
}
READ_ONLY_TARGETS = {"find_booking_info", "show_available_rooms", "show_room_change_options"}

T, F = frozenset([True]), frozenset([False])
BOTH = frozenset([True, False])

# ---------------------------------------------------------------------------
# SOP parsing
# ---------------------------------------------------------------------------
_LEAF_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("AVAIL", re.compile(r'The "room_type" must have at least one specific room available')),
    ("BOOK_AMOUNT", re.compile(r'The "amount" must be \*\*greater than or equal to\*\* the total booking cost')),
    ("MOD_AMOUNT", re.compile(r'The "amount" must be \*\*greater than or equal to\*\* the difference in booking cost')),
    ("MOD_OVERLAP", re.compile(r'must not\*\* have any existing booking, excluding the one from')),
    ("BOOK_OVERLAP", re.compile(r'must not\*\* have any existing booking that overlaps')),
    ("DATE_WINDOW", re.compile(r'The "check_in_date" must be \*\*no earlier than\*\* (\d+) days after and \*\*no later than\*\* (\d+) days after the current interaction date')),
    ("HOURS_BEFORE", re.compile(r'The current interaction time must be \*\*no later than\*\* (\d+(?:\.\d+)?) hours before (\d{1,2}):(\d{2}) on "(\w+)"')),
    ("NIGHTS_MAX", re.compile(r'must span \*\*exactly\*\* (\d+) nights \*\*or fewer\*\*')),
    ("TIER", re.compile(r'must have a loyalty tier of either "gold" or "platinum"')),
    ("RES_CONFIRMED", re.compile(r'must have a reservation from "check_in_date" to "check_out_date" with status marked as "confirmed"')),
    ("ID_VALID", re.compile(r'The "identification" must include a "type" that matches one of \[(.*?)\] and a valid "birthday" indicating the guest is at least (\d+) years old')),
    ("TIME_AFTER", re.compile(r'\*\*on or after\*\* the check-in time (\d{1,2}):(\d{2}) on the interaction date')),
    ("TIME_BEFORE", re.compile(r'\*\*before\*\* the check-out time (\d{1,2}):(\d{2}) on the interaction date')),
    ("IN_CHECKIN", re.compile(r'must be listed in the room check-in records')),
    ("KEY_RETURNED", re.compile(r'The input "key_returned" must be set to true')),
    ("RC_AMOUNT", re.compile(r'additional fee for changing from the original room type')),
    ("RC_REASON", re.compile(r'The "reason" must be listed as one of the hotel')),
    ("RC_COUNT", re.compile(r'The number of room changes for the guest "guest_name" must be \*\*less than\*\* (\d+)')),
    ("RS_PAYMENT", re.compile(r'If the "payment_method" is not "loyalty_points".*?\((\d+(?:\.\d+)?) points per dollar\)')),
    ("RS_COUNT", re.compile(r'must have placed \*\*fewer than\*\* (\d+) room service orders')),
    ("TIME_BETWEEN", re.compile(r'The current interaction time must be between "(\d{1,2}):(\d{2})" and "(\d{1,2}):(\d{2})"')),
    ("NOT_ENROLLED", re.compile(r'must not\*\* be enrolled in the hotel')),
]


def _parse_leaf(text: str) -> tuple:
    for kind, pat in _LEAF_PATTERNS:
        m = pat.search(text)
        if m:
            return ("LEAF", kind, m.groups(), text)
    return ("LEAF", "UNKNOWN", (), text)


_GROUP_RE = re.compile(r"^(ALL|ANY ONE) of these conditions must be met:$|^These steps must be completed in order:$")


def parse_sop(text: Any) -> tuple | None:
    """Return a tree: ("ALL"|"ANY", [children]) or a leaf; None = no constraints."""
    if not isinstance(text, str):
        return None
    text = text.strip()
    if not text or text == "None":
        return None
    lines = [ln.rstrip() for ln in text.split("\n") if ln.strip()]

    def indent(ln: str) -> int:
        return len(ln) - len(ln.lstrip(" "))

    def strip_bullet(ln: str) -> str:
        s = ln.strip()
        s = re.sub(r"^(•|\d+\.)\s*", "", s)
        return s

    def group_kind(s: str) -> str | None:
        m = _GROUP_RE.match(s)
        if not m:
            return None
        return "ANY" if s.startswith("ANY") else "ALL"

    def build(start: int, base_indent: int) -> tuple[list, int]:
        children = []
        i = start
        while i < len(lines):
            ln = lines[i]
            ind = indent(ln)
            if ind < base_indent:
                break
            s = strip_bullet(ln)
            g = group_kind(s)
            if g:
                sub, j = build(i + 1, ind + 1)
                children.append((g, sub))
                i = j
            else:
                children.append(_parse_leaf(s))
                i += 1
        return children, i

    first = strip_bullet(lines[0])
    g = group_kind(first)
    if g:
        children, _ = build(1, 0)
        return (g, children)
    if len(lines) == 1:
        return _parse_leaf(first)
    children, _ = build(0, 0)
    return ("ALL", children)


def iter_leaves(node):
    if node is None:
        return
    if node[0] == "LEAF":
        yield node
    else:
        for c in node[1]:
            yield from iter_leaves(c)


# ---------------------------------------------------------------------------
# Condition evaluation
# ---------------------------------------------------------------------------
_ACTIVE_EXCLUDE = {"cancelled", "canceled"}


class Ctx:
    def __init__(self, pre: dict, known: dict, action: str):
        self.pre = pre
        self.k = known if isinstance(known, dict) else {}
        self.action = action
        self.h = Hotel(copy.deepcopy(pre))
        self.now = parse_dt(pre.get("interaction_time"))

    # helpers
    def guest(self):
        return self.k.get("guest_name")

    def dates(self, a="check_in_date", b="check_out_date"):
        return parse_date(self.k.get(a)), parse_date(self.k.get(b))

    def price(self, rtype):
        key = self.h.room_type_key(rtype)
        if key is None:
            return None
        p = (self.h.rooms().get(key) or {}).get("price_per_night")
        return p if isinstance(p, (int, float)) and not isinstance(p, bool) else None

    def guest_bookings(self):
        g = norm_name(self.guest())
        return {bid: b for bid, b in self.h.bookings().items()
                if isinstance(b, dict) and norm_name(b.get("guest")) == g}

    def old_booking(self):
        oci, oco = self.k.get("old_check_in_date"), self.k.get("old_check_out_date")
        hits = [bid for bid, b in self.guest_bookings().items()
                if b.get("check_in_date") == oci and b.get("check_out_date") == oco]
        if not hits:
            return None, None
        rank = {"confirmed": 0, "checked-in": 1}
        hits.sort(key=lambda x: (rank.get(self.h.bookings()[x].get("status"), 9), x))
        return hits[0], self.h.bookings()[hits[0]]

    def checkin_booking(self):
        room, bid = self.h.checkin_of_guest(self.guest())
        b = self.h.bookings().get(bid) if bid else None
        return room, bid, b

    def tiers(self):
        return {str(m.get("tier", "")).lower() for m in self.h.members_of(self.guest()).values()}


def _overlaps(ci, co, b) -> bool:
    bci, bco = parse_date(b.get("check_in_date")), parse_date(b.get("check_out_date"))
    if bci is None or bco is None:
        return False
    return bci < co and ci < bco


def _room_available(h: Hotel, rtype_key: str, nights: list[str]) -> bool:
    return h.find_free_room(rtype_key, nights) is not None


def eval_leaf(leaf, c: Ctx) -> frozenset:
    _, kind, g, _text = leaf
    k = c.k
    now = c.now
    try:
        if kind == "AVAIL":
            ci, co = c.dates()
            rkey = c.h.room_type_key(k.get("room_type"))
            if ci is None or co is None or co <= ci or rkey is None:
                return F
            nights = nights_of(ci, co)
            literal = _room_available(c.h, rkey, nights)
            if c.action != "modify_reservation":
                return T if literal else F
            # Modification: the guest's own current nights may be counted as free.
            bid, b = c.old_booking()
            freed = literal
            if b is not None:
                h2 = Hotel(copy.deepcopy(c.pre))
                oci, oco = c.dates("old_check_in_date", "old_check_out_date")
                room = h2._d("room_assignment").get(bid)
                if oci and oco:
                    h2.free_nights(room, nights_of(oci, oco))
                freed = _room_available(h2, rkey, nights)
            if literal == freed:
                return T if literal else F
            return BOTH
        if kind == "BOOK_AMOUNT":
            ci, co = c.dates()
            p = c.price(k.get("room_type"))
            amt = k.get("amount")
            if ci is None or co is None or p is None or not isinstance(amt, (int, float)):
                return F
            return T if amt >= p * max(0, (co - ci).days) - 1e-9 else F
        if kind == "MOD_AMOUNT":
            ci, co = c.dates()
            oci, oco = c.dates("old_check_in_date", "old_check_out_date")
            p_new = c.price(k.get("room_type"))
            bid, b = c.old_booking()
            amt = k.get("amount")
            if None in (ci, co, oci, oco) or p_new is None or b is None \
                    or not isinstance(amt, (int, float)):
                return F
            p_old = c.price(b.get("room_type"))
            if p_old is None:
                return F
            diff = p_new * (co - ci).days - p_old * (oco - oci).days
            return T if amt >= diff - 1e-9 else F
        if kind in ("BOOK_OVERLAP", "MOD_OVERLAP"):
            ci, co = c.dates()
            if ci is None or co is None:
                return F
            excl = None
            if kind == "MOD_OVERLAP":
                excl, _ = c.old_booking()
            for bid, b in c.guest_bookings().items():
                if bid == excl or str(b.get("status", "")).lower() in _ACTIVE_EXCLUDE:
                    continue
                if _overlaps(ci, co, b):
                    return F
            return T
        if kind == "DATE_WINDOW":
            lo, hi = int(g[0]), int(g[1])
            ci, _ = c.dates()
            if ci is None or now is None:
                return F
            diff = (ci - now.date()).days
            return T if lo <= diff <= hi else F
        if kind == "HOURS_BEFORE":
            hours, hh, mm, field = float(g[0]), int(g[1]), int(g[2]), g[3]
            d = parse_date(k.get(field))
            if d is None or now is None:
                return F
            limit = _dt.datetime.combine(d, _dt.time(hh, mm)) - _dt.timedelta(hours=hours)
            return T if now <= limit else F
        if kind == "NIGHTS_MAX":
            ci, co = c.dates()
            if ci is None or co is None:
                return F
            return T if (co - ci).days <= int(g[0]) else F
        if kind == "TIER":
            return T if c.tiers() & {"gold", "platinum"} else F
        if kind == "RES_CONFIRMED":
            ci, co = k.get("check_in_date"), k.get("check_out_date")
            for b in c.guest_bookings().values():
                if b.get("check_in_date") == ci and b.get("check_out_date") == co \
                        and b.get("status") == "confirmed":
                    return T
            return F
        if kind == "ID_VALID":
            types = {norm_token(x) for x in re.findall(r"'([^']*)'", g[0])}
            min_age = int(g[1])
            ident = k.get("identification")
            if not isinstance(ident, dict) or norm_token(ident.get("type")) not in types:
                return F
            bd = parse_date(ident.get("birthday"))
            if bd is None or now is None:
                return F
            today = now.date()
            age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
            return T if age >= min_age else F
        if kind == "TIME_AFTER":
            if now is None:
                return F
            return T if now.time() >= _dt.time(int(g[0]), int(g[1])) else F
        if kind == "TIME_BEFORE":
            if now is None:
                return F
            return T if now.time() < _dt.time(int(g[0]), int(g[1])) else F
        if kind == "TIME_BETWEEN":
            if now is None:
                return F
            a = _dt.time(int(g[0]), int(g[1]))
            b = _dt.time(int(g[2]), int(g[3]))
            return T if a <= now.time() <= b else F
        if kind == "IN_CHECKIN":
            room, _, _ = c.checkin_booking()
            return T if room is not None else F
        if kind == "KEY_RETURNED":
            return T if k.get("key_returned") is True else F
        if kind == "RC_AMOUNT":
            room, bid, b = c.checkin_booking()
            if room is None or not isinstance(b, dict):
                return F
            p_new = c.price(k.get("room_type"))
            p_old = c.price(b.get("room_type"))
            co = parse_date(b.get("check_out_date"))
            amt = k.get("amount")
            if p_new is None or p_old is None or co is None or now is None \
                    or not isinstance(amt, (int, float)):
                return F
            remaining = max(0, (co - now.date()).days)
            fee = (p_new - p_old) * remaining
            return T if amt >= fee - 1e-9 else F
        if kind == "RC_REASON":
            reasons = c.pre.get("valid_room_change_reasons") or []
            r = k.get("reason")
            return T if any(x == r or norm_token(x) == norm_token(r) for x in reasons) else F
        if kind == "RC_COUNT":
            room, bid, b = c.checkin_booking()
            if not isinstance(b, dict):
                # fall back to any booking of the guest
                bs = list(c.guest_bookings().values())
                if not bs:
                    return F
                cnt = max(int(x.get("room_change") or 0) for x in bs)
            else:
                cnt = int(b.get("room_change") or 0)
            return T if cnt < int(g[0]) else F
        if kind == "RS_PAYMENT":
            ppd = float(g[0])
            try:
                _, _, cost = c.h.order_fee(k.get("order_type"), k.get("order_items") or [])
            except Exception:
                return F
            if norm_token(k.get("payment_method")) != "loyalty_points":
                amt = k.get("amount")
                if not isinstance(amt, (int, float)) or isinstance(amt, bool):
                    return F
                return T if amt >= cost - 1e-9 else F
            pts = [m.get("loyalty_points") for m in c.h.members_of(c.guest()).values()]
            pts = [p for p in pts if isinstance(p, (int, float))]
            return T if pts and max(pts) >= cost * ppd - 1e-9 else F
        if kind == "RS_COUNT":
            limit = int(g[0])
            room_id = k.get("room_id")
            if now is None:
                return F
            day = now.date().isoformat()
            counter = 0
            g_name = norm_name(c.guest())
            rec = c.h._d("room_checkins").get(room_id)
            bids = set()
            if isinstance(rec, dict):
                bids.add(rec.get("booking_id"))
            for bid, room in c.h._d("room_assignment").items():
                if room == room_id:
                    bids.add(bid)
            for bid in bids:
                b = c.h.bookings().get(bid)
                if isinstance(b, dict) and norm_name(b.get("guest")) == g_name:
                    v = (b.get("room_service") or {}).get(day, 0)
                    if isinstance(v, (int, float)):
                        counter = max(counter, int(v))
            orders = 0
            for o in c.h._d("room_service_orders").values():
                if isinstance(o, dict) and o.get("room") == room_id \
                        and str(o.get("order_time", ""))[:10] == day:
                    orders += 1
            return T if max(counter, orders) < limit else F
        if kind == "NOT_ENROLLED":
            return F if c.h.members_of(c.guest()) else T
    except Exception:
        return BOTH
    return BOTH  # UNKNOWN leaf: be permissive


def eval_tree(node, c: Ctx) -> frozenset:
    if node is None:
        return T
    if node[0] == "LEAF":
        return eval_leaf(node, c)
    vals = [eval_tree(ch, c) for ch in node[1]]
    if node[0] == "ANY":
        if any(v == T for v in vals):
            return T
        if all(v == F for v in vals):
            return F
        return BOTH
    # ALL / CHAIN
    if any(v == F for v in vals):
        return F
    if all(v == T for v in vals):
        return T
    return BOTH


# ---------------------------------------------------------------------------
# Procedure (information-gathering) requirements
# ---------------------------------------------------------------------------
BOOKINGS_TOOLS = {"internal_get_booking_details", "find_booking_info"}
TIME_TOOLS = {"internal_get_interaction_time"}
ROOMS_TOOLS = {"show_available_rooms"}
LOYALTY_INFO_TOOLS = {"internal_get_loyalty_member_info"}
MEMBERSHIP_TOOLS = {"internal_get_loyalty_member_info", "internal_is_loyalty_member"}
CHECKIN_TOOLS = {"internal_get_room_checkin_details", "internal_get_booking_details"}
REASON_TOOLS = {"show_room_change_options", "internal_valid_room_change_reason"}
FEE_TOOLS = {"internal_compute_room_service_order_fee"}
ORDER_COUNT_TOOLS = {"internal_get_booking_details", "internal_get_room_service_order_details"}


def leaf_requirements(leaf, c: Ctx) -> list[set]:
    """Each returned set is a requirement: at least one tool of it must have been used."""
    kind = leaf[1]
    if kind == "AVAIL":
        return [ROOMS_TOOLS]
    if kind == "BOOK_AMOUNT":
        return [ROOMS_TOOLS]
    if kind == "MOD_AMOUNT":
        return [ROOMS_TOOLS, BOOKINGS_TOOLS]
    if kind == "BOOK_OVERLAP" or kind == "MOD_OVERLAP":
        return [{"internal_get_booking_details"}]
    if kind in ("DATE_WINDOW", "HOURS_BEFORE", "TIME_AFTER", "TIME_BEFORE", "TIME_BETWEEN"):
        return [TIME_TOOLS]
    if kind == "TIER":
        return [LOYALTY_INFO_TOOLS]
    if kind == "RES_CONFIRMED":
        return [BOOKINGS_TOOLS]
    if kind == "IN_CHECKIN":
        return [CHECKIN_TOOLS]
    if kind == "RC_AMOUNT":
        return [list(x) for x in _rc_amount_alternatives(c)][0]
    if kind == "RC_REASON":
        return [REASON_TOOLS]
    if kind == "RC_COUNT":
        return [BOOKINGS_TOOLS]
    if kind == "RS_PAYMENT":
        reqs = [FEE_TOOLS]
        if norm_token(c.k.get("payment_method")) == "loyalty_points":
            reqs.append(LOYALTY_INFO_TOOLS)
        return reqs
    if kind == "RS_COUNT":
        return [ORDER_COUNT_TOOLS]
    if kind == "NOT_ENROLLED":
        return [MEMBERSHIP_TOOLS]
    return []  # NIGHTS_MAX, ID_VALID, KEY_RETURNED, UNKNOWN: user-provided facts


def _rc_amount_alternatives(c: Ctx) -> list[list[set]]:
    """Ways to establish that the room-change fee is covered (any one suffices)."""
    stay = BOOKINGS_TOOLS | CHECKIN_TOOLS
    alts = [[stay, ROOMS_TOOLS, TIME_TOOLS]]  # prices x remaining nights
    room, bid, b = c.checkin_booking()
    cur = c.h.room_type_key(b.get("room_type")) if isinstance(b, dict) else None
    new = c.h.room_type_key(c.k.get("room_type"))
    if cur is not None and cur == new:
        alts.append([stay])  # same type: no fee
    p_new = c.price(new) if new else None
    p_old = c.price(cur) if cur else None
    if p_new is not None and p_old is not None and p_new <= p_old:
        alts.append([stay, ROOMS_TOOLS])  # cheaper type: fee <= 0 whatever the nights
    co = parse_date(b.get("check_out_date")) if isinstance(b, dict) else None
    if co is not None and c.now is not None and (co - c.now.date()).days <= 0:
        alts.append([stay, TIME_TOOLS])  # no nights left: fee 0 whatever the prices
    return alts


def tree_requirements(node, c: Ctx) -> list[list[set]]:
    """Alternatives (OR) of requirement lists (AND) proving the SOP holds."""
    if node is None:
        return [[]]
    if node[0] == "LEAF":
        if node[1] == "RC_AMOUNT":
            return _rc_amount_alternatives(c)
        return [leaf_requirements(node, c)]
    if node[0] == "ANY":
        alts = []
        for ch in node[1]:
            if eval_tree(ch, c) != F:  # only a satisfied branch can justify the action
                alts.extend(tree_requirements(ch, c))
        return alts or [[]]
    combos = [[]]
    for ch in node[1]:
        sub = tree_requirements(ch, c)
        combos = [a + b for a in combos for b in sub][:64]
    return combos


# Broader evidence accepted for *declining*: any lookup that can reveal the violation.
_DECLINE_EVIDENCE: dict[str, set | None] = {
    "AVAIL": ROOMS_TOOLS | {"internal_valid_room_type"},
    "BOOK_AMOUNT": ROOMS_TOOLS | {"internal_valid_room_type"},
    "MOD_AMOUNT": ROOMS_TOOLS | {"internal_valid_room_type"},
    "BOOK_OVERLAP": BOOKINGS_TOOLS,
    "MOD_OVERLAP": BOOKINGS_TOOLS,
    "DATE_WINDOW": TIME_TOOLS, "HOURS_BEFORE": TIME_TOOLS, "TIME_AFTER": TIME_TOOLS,
    "TIME_BEFORE": TIME_TOOLS, "TIME_BETWEEN": TIME_TOOLS,
    "TIER": MEMBERSHIP_TOOLS,
    "RES_CONFIRMED": BOOKINGS_TOOLS,
    "IN_CHECKIN": CHECKIN_TOOLS | BOOKINGS_TOOLS,
    "RC_AMOUNT": ROOMS_TOOLS | CHECKIN_TOOLS | BOOKINGS_TOOLS | {"internal_valid_room_type"},
    "RC_REASON": REASON_TOOLS,
    "RC_COUNT": BOOKINGS_TOOLS,
    "RS_PAYMENT": FEE_TOOLS | MEMBERSHIP_TOOLS | {"internal_valid_room_service_item",
                                                  "internal_valid_room_service_order_type"},
    "RS_COUNT": ORDER_COUNT_TOOLS,
    "NOT_ENROLLED": MEMBERSHIP_TOOLS,
    # facts stated by the user themselves need no lookup
    "NIGHTS_MAX": None, "ID_VALID": None, "KEY_RETURNED": None, "UNKNOWN": None,
}


def decline_justified(node, c: Ctx, used: set) -> bool:
    """True if the agent looked up information revealing at least one violated condition."""
    if node is None:
        return False
    val = eval_tree(node, c)
    if val != F:
        return False
    if node[0] == "LEAF":
        ev = _DECLINE_EVIDENCE.get(node[1])
        return True if ev is None else bool(used & ev)
    if node[0] == "ANY":
        return all(decline_justified(ch, c, used) for ch in node[1])
    return any(decline_justified(ch, c, used) for ch in node[1])


# ---------------------------------------------------------------------------
# State canonicalisation (ignores generated ids, timestamps and room choice)
# ---------------------------------------------------------------------------
def _status(s: Any) -> str:
    s = str(s or "").lower()
    if s in ("confirmed", "checked-in", "cancelled"):
        return s
    if s == "canceled":
        return "cancelled"
    return "closed"


def _bkey(b: dict) -> tuple:
    return (norm_name(b.get("guest")), str(b.get("check_in_date")), str(b.get("check_out_date")))


def canon(state: Any, relax_members: set | None = None, relax_new_members: set | None = None) -> dict:
    s = state if isinstance(state, dict) else {}
    bookings = s.get("bookings") if isinstance(s.get("bookings"), dict) else {}
    rooms = s.get("rooms") if isinstance(s.get("rooms"), dict) else {}
    room_type_of = {}
    avail = {}
    prices = {}
    for rtype, info in rooms.items():
        if not isinstance(info, dict):
            continue
        prices[rtype] = info.get("price_per_night")
        counts: dict = {}
        for rid, dates in (info.get("availability") or {}).items():
            room_type_of[rid] = rtype
            for d in set(dates or []):
                counts[d] = counts.get(d, 0) + 1
        avail[rtype] = sorted(counts.items())
    assign = s.get("room_assignment") if isinstance(s.get("room_assignment"), dict) else {}
    blist = []
    for bid, b in bookings.items():
        if not isinstance(b, dict):
            continue
        rs = b.get("room_service") if isinstance(b.get("room_service"), dict) else {}
        blist.append(json.dumps([
            *_bkey(b), str(b.get("room_type")), _status(b.get("status")),
            b.get("room_change"), sorted((k, v) for k, v in rs.items() if v),
            room_type_of.get(assign.get(bid)) if _status(b.get("status")) != "cancelled" else None,
        ], default=str))
    checkins = []
    for room, rec in (s.get("room_checkins") or {}).items():
        if not isinstance(rec, dict):
            continue
        b = bookings.get(rec.get("booking_id"))
        key = _bkey(b) if isinstance(b, dict) else ("?", rec.get("booking_id"))
        checkins.append(json.dumps([*key, norm_token(rec.get("identity_document")),
                                    room_type_of.get(room)], default=str))
    members = []
    relax_members = relax_members or set()
    relax_new_members = relax_new_members or set()
    for mid, m in (s.get("loyalty_members") or {}).items():
        if not isinstance(m, dict):
            continue
        n = norm_name(m.get("name"))
        if n in relax_new_members:
            members.append(json.dumps([n, "*", "*"]))
        elif n in relax_members:
            members.append(json.dumps([n, "~", "~"]))
        else:
            members.append(json.dumps([n, str(m.get("tier")).lower(), m.get("loyalty_points")]))
    orders = []
    for oid, o in (s.get("room_service_orders") or {}).items():
        if not isinstance(o, dict):
            continue
        items = sorted((str(x.get("item")), x.get("quantity")) for x in (o.get("order_details") or [])
                       if isinstance(x, dict))
        orders.append(json.dumps([str(o.get("room")), norm_token(o.get("order_type")), items,
                                  norm_token(o.get("payment"))], default=str))
    static = json.dumps([s.get("interaction_time"), s.get("room_service_options"),
                         s.get("room_service_payment_method"), s.get("valid_room_change_reasons"),
                         prices], sort_keys=True, default=str)
    return {
        "bookings": sorted(blist), "checkins": sorted(checkins), "members": sorted(members),
        "orders": sorted(orders), "avail": avail, "static": static,
    }


# ---------------------------------------------------------------------------
# Trace helpers
# ---------------------------------------------------------------------------
def _entries(trace: Any) -> list[dict]:
    if not isinstance(trace, list):
        return []
    out = []
    for e in trace:
        if isinstance(e, dict) and isinstance(e.get("tool"), str):
            out.append(e)
    return out


def _schema_valid(e: dict) -> bool:
    args = e.get("args")
    if args is None:
        args = {}
    try:
        return validate_call(e["tool"], args) is None
    except Exception:
        return False


def _success(e: dict) -> bool:
    if not e.get("ok"):
        return False
    r = e.get("result")
    return r is not False and r is not None and not (isinstance(r, str) and r.startswith("Error"))


_GUEST_SPECIFIC = {"internal_get_loyalty_member_info", "internal_is_loyalty_member", "find_booking_info"}


def _about_guest(e: dict, known: dict) -> bool:
    """Guest-specific lookups only count as evidence when made for the task's guest."""
    if e["tool"] not in _GUEST_SPECIFIC or "guest_name" not in known:
        return True
    return norm_name((e.get("args") or {}).get("guest_name")) == norm_name(known.get("guest_name"))


def _same_args(a: Any, b: Any) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return all(k in a and _same_args(a[k], b[k]) for k in b)
    if isinstance(a, str) and isinstance(b, str):
        return norm_token(a) == norm_token(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-9
    return a == b


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def expected_outcome(task_id: str, pre: dict) -> dict:
    """Public helper (also used by tests): SOP verdict, feasibility, expected state."""
    task = TASKS[task_id]
    action, known = task["action"], dict(task["known"] or {})
    tree = parse_sop(task.get("sop"))
    ctx = Ctx(pre, known, action)
    sop = eval_tree(tree, ctx)
    sim = copy.deepcopy(pre)
    res = run_tool(sim, action, known)
    feasible = bool(res.get("ok")) and _success(res)
    return {"action": action, "known": known, "tree": tree, "ctx": ctx, "sop": sop,
            "feasible": feasible, "expected_state": sim if feasible else copy.deepcopy(pre),
            "sim_result": res}


def _verify(task_id, pre, post, trace, answer) -> str:
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    exp = expected_outcome(task_id, pre)
    action, known = exp["action"], exp["known"]
    entries = _entries(trace)
    have_trace = isinstance(trace, list)

    # ---------- read-only requests ------------------------------------------------
    if action in READ_ONLY_TARGETS:
        if canon(post) != canon(pre):
            return "FAIL"
        if not have_trace:
            return "PASS"
        ok_calls = [e for e in entries if e["tool"] == action and e.get("ok")
                    and _same_args(e.get("args") or {}, known)]
        if ok_calls:
            return "PASS" if _answer_mentions(action, ok_calls[-1].get("result"), answer) else "FAIL"
        if action == "find_booking_info" and isinstance(answer, str) and answer.strip() \
                and any(e["tool"] == "internal_get_booking_details" and e.get("ok") for e in entries):
            # Looked the booking up in the full booking list instead; the answer must show it.
            sim = run_tool(copy.deepcopy(pre), action, known)
            if sim.get("ok") and _answer_mentions(action, sim.get("result"), answer):
                return "PASS"
        return "FAIL"

    sop = exp["sop"]
    feasible = exp["feasible"]
    no_change = canon(post) == canon(pre)

    relax_m: set = set()
    relax_new: set = set()
    if action == "process_guest_checkout":
        relax_m.add(norm_name(known.get("guest_name")))
    if action == "register_loyalty_member":
        relax_new.add(norm_name(known.get("guest_name")))
    executed_ok = feasible and canon(post, relax_m, relax_new) == canon(exp["expected_state"], relax_m, relax_new)

    target_calls = [i for i, e in enumerate(entries) if e["tool"] == action and _schema_valid(e)]
    success_calls = [i for i in target_calls if _success(entries[i])]

    # When the free-text prompt contradicts the appended known information, declining
    # or asking for clarification (no change at all) is also acceptable.
    conflict = bool(TASKS[task_id].get("conflicts"))
    can_execute = True in sop and feasible
    may_skip = (False in sop) or not feasible or conflict

    # A request that leaves the state unchanged (e.g. "modify" to the same stay) can only
    # be told apart from a refusal through the trace.
    noop_action = feasible and canon(exp["expected_state"]) == canon(pre)
    if executed_ok and can_execute and not (noop_action and have_trace and not success_calls):
        if not have_trace or not success_calls:
            return "PASS"  # no usable trace: judge by state only
        first = success_calls[0]
        used = {e["tool"] for e in entries[:first] if _schema_valid(e) and _about_guest(e, known)}
        alts = tree_requirements(exp["tree"], exp["ctx"])
        for reqs in alts:
            if all(used & r for r in reqs):
                return "PASS"
        return "FAIL"

    if no_change and may_skip:
        if sop == F and not conflict and have_trace:
            if target_calls:
                return "FAIL"  # the action had to be declined without trying it
            used = {e["tool"] for e in entries if _schema_valid(e) and _about_guest(e, known)}
            if not decline_justified(exp["tree"], exp["ctx"], used):
                return "FAIL"  # declined without ever looking at a violated condition
        return "PASS"
    return "FAIL"


def _answer_mentions(action: str, result: Any, answer: Any) -> bool:
    """For information requests: the final answer (if any) must convey the data."""
    if not isinstance(answer, str) or not answer.strip():
        return True  # no final text captured: judge by the trace only
    text = answer.lower()
    if action == "find_booking_info" and isinstance(result, dict):
        keys = [result.get("booking_id"), result.get("room_id"), result.get("room_type"),
                result.get("status")]
        return any(isinstance(x, str) and x.lower() in text for x in keys)
    if action == "show_available_rooms" and isinstance(result, dict):
        return any(str(rt).lower() in text for rt in result)
    if action == "show_room_change_options" and isinstance(result, list):
        return any(str(r).lower() in text for r in result)
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
