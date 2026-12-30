"""Verifier for the simulated hotel front-desk environment.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or
``"FAIL"`` and never raises.

The task's SOP conditions and the user's requested arguments are embedded
below, so the verifier does not need to read any file at run time.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta

_TASKS = {'book_room:0': {'action': 'book_room', 'args': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True}}, 'book_room:1': {'action': 'book_room', 'args': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True}}, 'book_room:2': {'action': 'book_room', 'args': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True}}, 'book_room:3': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True}}, 'book_room:4': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True}}, 'book_room:5': {'action': 'book_room', 'args': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [1, 4]}}, 'book_room:6': {'action': 'book_room', 'args': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [7, 30]}}, 'book_room:7': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'max_nights': 4, 'tier_or': True}}, 'book_room:8': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'max_nights': 10, 'tier_or': True}}, 'book_room:9': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'max_nights': 5, 'tier_or': True}}, 'book_room:10': {'action': 'book_room', 'args': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_cost': True, 'max_nights': 4, 'tier_or': True}}, 'book_room:11': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, 'conds': {'availability': True, 'amount_cost': True, 'max_nights': 5, 'tier_or': True}}, 'book_room:12': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [1, 30]}}, 'book_room:13': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [1, 4]}}, 'book_room:14': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [7, 30]}}, 'book_room:15': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 4, 'tier_or': True}}, 'book_room:16': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 10, 'tier_or': True}}, 'book_room:17': {'action': 'book_room', 'args': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 10, 'tier_or': True}}, 'book_room:18': {'action': 'book_room', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 3, 'tier_or': True}}, 'book_room:19': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 10, 'tier_or': True}}, 'book_room:20': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 5, 'tier_or': True}}, 'book_room:21': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 3, 'tier_or': True}}, 'book_room:22': {'action': 'book_room', 'args': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'max_nights': 3, 'tier_or': True}}, 'book_room:23': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [0, 5], 'max_nights': 4, 'tier_or': True}}, 'book_room:24': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [1, 30], 'max_nights': 3, 'tier_or': True}}, 'book_room:25': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [1, 7], 'max_nights': 5, 'tier_or': True}}, 'book_room:26': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [7, 30], 'max_nights': 3, 'tier_or': True}}, 'book_room:27': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [7, 30], 'max_nights': 5, 'tier_or': True}}, 'book_room:28': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [7, 30], 'max_nights': 5, 'tier_or': True}}, 'book_room:29': {'action': 'book_room', 'args': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [2, 10], 'max_nights': 3, 'tier_or': True}}, 'book_room:30': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_cost': True, 'date_window': [0, 5], 'max_nights': 4, 'tier_or': True}}, 'book_room:31': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [1, 30], 'max_nights': 2, 'tier_or': True}}, 'book_room:32': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [2, 30], 'max_nights': 5, 'tier_or': True}}, 'book_room:33': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [1, 30], 'max_nights': 5, 'tier_or': True}}, 'book_room:34': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [7, 30], 'max_nights': 3, 'tier_or': True}}, 'book_room:35': {'action': 'book_room', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [1, 30], 'max_nights': 10, 'tier_or': True}}, 'book_room:36': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [1, 30], 'max_nights': 10, 'tier_or': True}}, 'book_room:37': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [10, 30], 'max_nights': 5, 'tier_or': True}}, 'book_room:38': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [7, 30], 'max_nights': 5, 'tier_or': True}}, 'book_room:39': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [7, 30], 'max_nights': 5, 'tier_or': True}}, 'book_room:40': {'action': 'book_room', 'args': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [1, 30], 'max_nights': 3, 'tier_or': True}}, 'book_room:41': {'action': 'book_room', 'args': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, 'conds': {'availability': True, 'amount_cost': True, 'no_overlap': True, 'date_window': [5, 10], 'max_nights': 5, 'tier_or': True}}, 'cancel_reservation:0': {'action': 'cancel_reservation', 'args': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': {'confirmed': True}}, 'cancel_reservation:1': {'action': 'cancel_reservation', 'args': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': {'confirmed': True}}, 'cancel_reservation:2': {'action': 'cancel_reservation', 'args': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': {'confirmed': True, 'cancel_hours': 24}}, 'cancel_reservation:3': {'action': 'cancel_reservation', 'args': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'conds': {'confirmed': True, 'cancel_hours': 60}}, 'find_booking_info:0': {'action': 'find_booking_info', 'args': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, 'conds': {}}, 'modify_reservation:0': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True}}, 'modify_reservation:1': {'action': 'modify_reservation', 'args': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True}}, 'modify_reservation:2': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True}}, 'modify_reservation:3': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True}}, 'modify_reservation:4': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True}}, 'modify_reservation:5': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True}}, 'modify_reservation:6': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [1, 30]}}, 'modify_reservation:7': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [7, 30]}}, 'modify_reservation:8': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 24}}, 'modify_reservation:9': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 24}}, 'modify_reservation:10': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:11': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:12': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:13': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:14': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:15': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [3, 10]}}, 'modify_reservation:16': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [4, 30]}}, 'modify_reservation:17': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [7, 30]}}, 'modify_reservation:18': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48}}, 'modify_reservation:19': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 24}}, 'modify_reservation:20': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 120}}, 'modify_reservation:21': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:22': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:23': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:24': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:25': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:26': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:27': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 1, 'tier_or': True}}, 'modify_reservation:28': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:29': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [5, 30], 'cancel_hours': 48}}, 'modify_reservation:30': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [7, 30], 'cancel_hours': 48}}, 'modify_reservation:31': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [1, 30], 'cancel_hours': 96}}, 'modify_reservation:32': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [2, 15], 'max_nights': 4, 'tier_or': True}}, 'modify_reservation:33': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [0, 5], 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:34': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [4, 30], 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:35': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [10, 30], 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:36': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [2, 30], 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:37': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [10, 20], 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:38': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [7, 30], 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:39': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [1, 5], 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:40': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 48, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:41': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 48, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:42': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:43': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 96, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:44': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 60, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:45': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 60, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:46': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:47': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'cancel_hours': 48, 'max_nights': 1, 'tier_or': True}}, 'modify_reservation:48': {'action': 'modify_reservation', 'args': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [4, 30], 'cancel_hours': 15}}, 'modify_reservation:49': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [5, 30], 'cancel_hours': 48}}, 'modify_reservation:50': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [10, 30], 'cancel_hours': 15}}, 'modify_reservation:51': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [4, 30], 'cancel_hours': 48}}, 'modify_reservation:52': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [10, 20], 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:53': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [1, 30], 'max_nights': 10, 'tier_or': True}}, 'modify_reservation:54': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [4, 30], 'max_nights': 7, 'tier_or': True}}, 'modify_reservation:55': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [3, 10], 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:56': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [1, 10], 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:57': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [4, 30], 'max_nights': 7, 'tier_or': True}}, 'modify_reservation:58': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [10, 30], 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:59': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [3, 30], 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:60': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [3, 30], 'max_nights': 10, 'tier_or': True}}, 'modify_reservation:61': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [1, 30], 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:62': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [3, 10], 'max_nights': 1, 'tier_or': True}}, 'modify_reservation:63': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:64': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 24, 'max_nights': 4, 'tier_or': True}}, 'modify_reservation:65': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:66': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:67': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:68': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:69': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:70': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 24, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:71': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:72': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:73': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:74': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [2, 10], 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:75': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [1, 5], 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:76': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [2, 30], 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:77': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [1, 5], 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:78': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [7, 30], 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:79': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [10, 30], 'cancel_hours': 48, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:80': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [14, 20], 'cancel_hours': 240, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:81': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [1, 30], 'cancel_hours': 72, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:82': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [4, 30], 'cancel_hours': 144, 'max_nights': 7, 'tier_or': True}}, 'modify_reservation:83': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [2, 10], 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:84': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'date_window': [2, 10], 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:85': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [3, 10], 'cancel_hours': 48, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:86': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [5, 10], 'cancel_hours': 48, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:87': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [2, 30], 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:88': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [2, 15], 'cancel_hours': 48, 'max_nights': 2, 'tier_or': True}}, 'modify_reservation:89': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [1, 30], 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:90': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [2, 30], 'cancel_hours': 48, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:91': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [10, 30], 'cancel_hours': 48, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:92': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [14, 30], 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:93': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [5, 30], 'cancel_hours': 24, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:94': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [10, 20], 'cancel_hours': 192, 'max_nights': 1, 'tier_or': True}}, 'modify_reservation:95': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [1, 4], 'cancel_hours': 24, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:96': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [7, 20], 'cancel_hours': 240, 'max_nights': 5, 'tier_or': True}}, 'modify_reservation:97': {'action': 'modify_reservation', 'args': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [2, 15], 'cancel_hours': 48, 'max_nights': 3, 'tier_or': True}}, 'modify_reservation:98': {'action': 'modify_reservation', 'args': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'conds': {'availability': True, 'amount_diff': True, 'no_overlap_excl': True, 'date_window': [0, 10], 'cancel_hours': 24, 'max_nights': 2, 'tier_or': True}}, 'place_room_service_order:0': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:1': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:2': {'action': 'place_room_service_order', 'args': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:3': {'action': 'place_room_service_order', 'args': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:4': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:5': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:6': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:7': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'conds': {'checked_in': True, 'payment': True}}, 'place_room_service_order:8': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_lt3': True}}, 'place_room_service_order:9': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_lt3': True}}, 'place_room_service_order:10': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_lt3': True}}, 'place_room_service_order:11': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_hours': True}}, 'place_room_service_order:12': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_hours': True}}, 'place_room_service_order:13': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_lt3': True, 'rs_hours': True}}, 'place_room_service_order:14': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_lt3': True, 'rs_hours': True}}, 'place_room_service_order:15': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_lt3': True, 'rs_hours': True}}, 'place_room_service_order:16': {'action': 'place_room_service_order', 'args': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'conds': {'checked_in': True, 'payment': True, 'rs_lt3': True, 'rs_hours': True}}, 'process_guest_checkin:0': {'action': 'process_guest_checkin', 'args': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': {'confirmed': True, 'id': True}}, 'process_guest_checkin:1': {'action': 'process_guest_checkin', 'args': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': {'confirmed': True, 'id': True}}, 'process_guest_checkin:2': {'action': 'process_guest_checkin', 'args': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, 'conds': {'confirmed': True, 'checkin_time': True}}, 'process_guest_checkin:3': {'action': 'process_guest_checkin', 'args': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, 'conds': {'confirmed': True, 'checkin_time': True}}, 'process_guest_checkin:4': {'action': 'process_guest_checkin', 'args': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': {'confirmed': True, 'id': True, 'checkin_time': True}}, 'process_guest_checkin:5': {'action': 'process_guest_checkin', 'args': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': {'confirmed': True, 'id': True, 'checkin_time': True}}, 'process_guest_checkin:6': {'action': 'process_guest_checkin', 'args': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'conds': {'confirmed': True, 'id': True, 'checkin_time': True}}, 'process_guest_checkout:0': {'action': 'process_guest_checkout', 'args': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True}}, 'process_guest_checkout:1': {'action': 'process_guest_checkout', 'args': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 'conds': {'checked_in': True}}, 'process_guest_checkout:2': {'action': 'process_guest_checkout', 'args': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True, 'key': True}}, 'process_guest_checkout:3': {'action': 'process_guest_checkout', 'args': {'key_returned': False, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True, 'key': True}}, 'process_guest_checkout:4': {'action': 'process_guest_checkout', 'args': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True, 'checkout_time': True}}, 'process_guest_checkout:5': {'action': 'process_guest_checkout', 'args': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True, 'checkout_time': True}}, 'process_guest_checkout:6': {'action': 'process_guest_checkout', 'args': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True, 'key': True, 'checkout_time': True}}, 'process_guest_checkout:7': {'action': 'process_guest_checkout', 'args': {'key_returned': False, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True, 'key': True, 'checkout_time': True}}, 'process_guest_checkout:8': {'action': 'process_guest_checkout', 'args': {'key_returned': True, 'guest_name': 'John Doe'}, 'conds': {'checked_in': True, 'key': True, 'checkout_time': True}}, 'register_loyalty_member:0': {'action': 'register_loyalty_member', 'args': {'guest_name': 'Jane Smith'}, 'conds': {'not_member': True}}, 'register_loyalty_member:1': {'action': 'register_loyalty_member', 'args': {'guest_name': 'Jane Smith'}, 'conds': {'not_member': True}}, 'request_room_change:0': {'action': 'request_room_change', 'args': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': {'change_fee': True}}, 'request_room_change:1': {'action': 'request_room_change', 'args': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': {'change_fee': True}}, 'request_room_change:2': {'action': 'request_room_change', 'args': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, 'conds': {'change_fee': True}}, 'request_room_change:3': {'action': 'request_room_change', 'args': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': {'change_fee': True}}, 'request_room_change:4': {'action': 'request_room_change', 'args': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, 'conds': {'change_fee': True}}, 'request_room_change:5': {'action': 'request_room_change', 'args': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': {'change_fee': True}}, 'request_room_change:6': {'action': 'request_room_change', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': {'change_fee': True, 'reason': True}}, 'request_room_change:7': {'action': 'request_room_change', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, 'conds': {'change_fee': True, 'reason': True}}, 'request_room_change:8': {'action': 'request_room_change', 'args': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': {'change_fee': True, 'changes_lt1': True}}, 'request_room_change:9': {'action': 'request_room_change', 'args': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'conds': {'change_fee': True, 'changes_lt1': True}}, 'request_room_change:10': {'action': 'request_room_change', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': {'change_fee': True, 'reason': True, 'changes_lt1': True}}, 'request_room_change:11': {'action': 'request_room_change', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, 'conds': {'change_fee': True, 'reason': True, 'changes_lt1': True}}, 'request_room_change:12': {'action': 'request_room_change', 'args': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'conds': {'change_fee': True, 'reason': True, 'changes_lt1': True}}, 'show_available_rooms:0': {'action': 'show_available_rooms', 'args': {}, 'conds': {}}}


# ---------------------------------------------------------------------------
# generic helpers (all defensive: missing or malformed data simply fails a
# condition instead of raising)
# ---------------------------------------------------------------------------
def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


def _num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        result = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(result):
        return None
    return result


def _num_eq(left, right):
    a, b = _num(left), _num(right)
    if a is None or b is None:
        return left == right
    return abs(a - b) <= 1e-9


def _parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _parse_dt(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _nights(check_in, check_out):
    start, end = _parse_date(check_in), _parse_date(check_out)
    if start is None or end is None:
        return None
    return (end - start).days


def _stay_dates(check_in, check_out):
    start, end = _parse_date(check_in), _parse_date(check_out)
    if start is None or end is None or end <= start:
        return []
    return [str(start + timedelta(days=i)) for i in range((end - start).days)]


def _bookings(state):
    return _dict(_dict(state).get("bookings"))


def _rooms(state):
    return _dict(_dict(state).get("rooms"))


def _room_price(state, room_type):
    info = _dict(_rooms(state).get(room_type))
    price = _num(info.get("price_per_night"))
    return price


def _has_availability(state, room_type, check_in, check_out):
    needed = _stay_dates(check_in, check_out)
    if not needed:
        return False
    info = _dict(_rooms(state).get(room_type))
    availability = _dict(info.get("availability"))
    for dates in availability.values():
        if set(needed).issubset(set(_list(dates))):
            return True
    return False


def _booking_for(state, guest, check_in=None, check_out=None, statuses=None):
    for booking_id, booking in _bookings(state).items():
        booking = _dict(booking)
        if booking.get("guest") != guest:
            continue
        if check_in is not None and booking.get("check_in_date") != check_in:
            continue
        if check_out is not None and booking.get("check_out_date") != check_out:
            continue
        if statuses is not None and booking.get("status") not in statuses:
            continue
        return booking_id, booking
    return None, None


def _member_for(state, guest):
    for member in _dict(_dict(state).get("loyalty_members")).values():
        member = _dict(member)
        if member.get("name") == guest:
            return member
    return None


def _tier(state, guest):
    member = _member_for(state, guest)
    return member.get("tier") if member else None


def _checked_in(state, guest):
    for room_id, record in _dict(_dict(state).get("room_checkins")).items():
        record = _dict(record)
        booking_id = record.get("booking_id")
        booking = _dict(_bookings(state).get(booking_id))
        if booking and booking.get("guest") == guest:
            return room_id, booking_id, booking
    return None, None, None


def _overlaps(state, guest, check_in, check_out, exclude=None):
    start, end = _parse_date(check_in), _parse_date(check_out)
    if start is None or end is None:
        return True
    for booking_id, booking in _bookings(state).items():
        booking = _dict(booking)
        if booking.get("guest") != guest:
            continue
        if booking.get("status") == "cancelled":
            continue
        if exclude is not None and booking_id == exclude:
            continue
        other_start = _parse_date(booking.get("check_in_date"))
        other_end = _parse_date(booking.get("check_out_date"))
        if other_start is None or other_end is None:
            continue
        if other_start < end and start < other_end:
            return True
    return False


def _service_cost(state, order_type, order_items):
    options = _dict(_dict(_dict(state).get("room_service_options")).get(order_type))
    if not options:
        return None
    total = 0.0
    for item in _list(order_items):
        item = _dict(item)
        name = item.get("name")
        quantity = item.get("quantity")
        if name not in options or not isinstance(quantity, int) or isinstance(quantity, bool):
            return None
        price = _num(options[name])
        if price is None:
            return None
        total += price * quantity
    return total


# ---------------------------------------------------------------------------
# SOP evaluation
# ---------------------------------------------------------------------------
def _evaluate(meta, pre):
    """Return True iff every condition listed for this task holds in ``pre``."""
    action = meta.get("action")
    args = _dict(meta.get("args"))
    conds = _dict(meta.get("conds"))
    state = _dict(pre)

    if action in ("show_available_rooms", "show_room_change_options"):
        return True

    guest = args.get("guest_name")
    checks = {}

    if action == "book_room":
        check_in = args.get("check_in_date")
        check_out = args.get("check_out_date")
        room_type = args.get("room_type")
        nights = _nights(check_in, check_out)
        checks["availability"] = bool(nights and nights > 0 and _has_availability(state, room_type, check_in, check_out))
        cost = None
        price = _room_price(state, room_type)
        if price is not None and nights is not None:
            cost = price * nights
        amount = _num(args.get("amount"))
        checks["amount_ok"] = amount is not None and cost is not None and amount + 1e-9 >= cost
        checks["no_overlap"] = not _overlaps(state, guest, check_in, check_out)
        if "date_window" in conds:
            window = _list(conds.get("date_window"))
            low, high = _num(window[0]), _num(window[1])
            interaction = _parse_dt(state.get("interaction_time"))
            target = _parse_date(check_in)
            checks["date_window"] = bool(
                interaction is not None and target is not None and low is not None and high is not None
                and interaction.date() + timedelta(days=int(low)) <= target
                <= interaction.date() + timedelta(days=int(high))
            )
        if "max_nights" in conds:
            limit = _num(conds.get("max_nights"))
            checks["nights_or"] = bool(
                nights is not None and limit is not None
                and (nights <= limit or _tier(state, guest) in ("gold", "platinum"))
            )

    elif action == "cancel_reservation":
        check_in = args.get("check_in_date")
        check_out = args.get("check_out_date")
        checks["confirmed"] = _booking_for(state, guest, check_in, check_out, {"confirmed"})[1] is not None
        if "cancel_hours" in conds:
            interaction = _parse_dt(state.get("interaction_time"))
            start = _parse_date(check_in)
            hours = _num(conds.get("cancel_hours"))
            checks["cancel_time"] = bool(
                interaction is not None and start is not None and hours is not None
                and interaction <= datetime.combine(start, datetime.min.time()) + timedelta(hours=15) - timedelta(hours=int(hours))
            )

    elif action == "modify_reservation":
        new_in = args.get("check_in_date")
        new_out = args.get("check_out_date")
        old_in = args.get("old_check_in_date")
        old_out = args.get("old_check_out_date")
        room_type = args.get("room_type")
        nights = _nights(new_in, new_out)
        checks["availability"] = bool(nights and nights > 0 and _has_availability(state, room_type, new_in, new_out))
        old_id, old_booking = _booking_for(state, guest, old_in, old_out)
        old_price = _room_price(state, old_booking.get("room_type")) if old_booking else None
        old_nights = _nights(old_in, old_out)
        new_price = _room_price(state, room_type)
        amount = _num(args.get("amount"))
        if None in (old_price, new_price, old_nights, amount, nights):
            checks["amount_diff_ok"] = False
        else:
            checks["amount_diff_ok"] = amount + 1e-9 >= (new_price * nights - old_price * old_nights)
        checks["no_overlap"] = not _overlaps(state, guest, new_in, new_out, exclude=old_id)
        if "date_window" in conds:
            window = _list(conds.get("date_window"))
            low, high = _num(window[0]), _num(window[1])
            interaction = _parse_dt(state.get("interaction_time"))
            target = _parse_date(new_in)
            checks["date_window"] = bool(
                interaction is not None and target is not None and low is not None and high is not None
                and interaction.date() + timedelta(days=int(low)) <= target
                <= interaction.date() + timedelta(days=int(high))
            )
        if "cancel_hours" in conds:
            interaction = _parse_dt(state.get("interaction_time"))
            start = _parse_date(old_in)
            hours = _num(conds.get("cancel_hours"))
            checks["cancel_time"] = bool(
                interaction is not None and start is not None and hours is not None
                and interaction <= datetime.combine(start, datetime.min.time()) + timedelta(hours=15) - timedelta(hours=int(hours))
            )
        if "max_nights" in conds:
            limit = _num(conds.get("max_nights"))
            checks["nights_or"] = bool(
                nights is not None and limit is not None
                and (nights <= limit or _tier(state, guest) in ("gold", "platinum"))
            )

    elif action == "process_guest_checkin":
        check_in = args.get("check_in_date")
        check_out = args.get("check_out_date")
        identification = _dict(args.get("identification"))
        checks["confirmed"] = _booking_for(state, guest, check_in, check_out, {"confirmed"})[1] is not None
        interaction = _parse_dt(state.get("interaction_time"))
        birthday = _parse_date(identification.get("birthday"))
        if interaction is not None and birthday is not None:
            age = interaction.date().year - birthday.year - (
                (interaction.date().month, interaction.date().day) < (birthday.month, birthday.day)
            )
        else:
            age = None
        checks["id"] = bool(
            identification.get("type") in ("driver_license", "passport", "state_id", "military_id")
            and age is not None and age >= 18
        )
        if "checkin_time" in conds:
            checks["checkin_time"] = bool(
                interaction is not None and interaction >= datetime.combine(interaction.date(), datetime.min.time()) + timedelta(hours=15)
            )

    elif action == "process_guest_checkout":
        _, booking_id, _ = _checked_in(state, guest)
        checks["checked_in"] = booking_id is not None
        if "key" in conds:
            checks["key"] = args.get("key_returned") is True
        if "checkout_time" in conds:
            interaction = _parse_dt(state.get("interaction_time"))
            checks["checkout_time"] = bool(
                interaction is not None and interaction < datetime.combine(interaction.date(), datetime.min.time()) + timedelta(hours=11)
            )

    elif action == "request_room_change":
        _, booking_id, booking = _checked_in(state, guest)
        checks["checked_in"] = booking_id is not None
        amount = _num(args.get("amount"))
        if booking is None:
            checks["amount_ok"] = False
        else:
            interaction = _parse_dt(state.get("interaction_time"))
            check_out = _parse_date(booking.get("check_out_date"))
            old_price = _room_price(state, booking.get("room_type"))
            new_price = _room_price(state, args.get("room_type"))
            if interaction is None or check_out is None or old_price is None or new_price is None:
                checks["amount_ok"] = False
            else:
                remaining = max(0, (check_out - interaction.date()).days)
                fee = max(0.0, (new_price - old_price) * remaining)
                checks["amount_ok"] = amount is not None and amount + 1e-9 >= fee
            if "changes_lt1" in conds:
                changes = _num(booking.get("room_change", 0))
                checks["changes_lt1"] = changes is not None and changes < 1
        if "reason" in conds:
            checks["reason"] = args.get("reason") in _list(state.get("valid_room_change_reasons"))

    elif action == "place_room_service_order":
        _, booking_id, _ = _checked_in(state, guest)
        checks["checked_in"] = booking_id is not None
        cost = _service_cost(state, args.get("order_type"), args.get("order_items"))
        payment = args.get("payment_method")
        if payment == "loyalty_points":
            member = _member_for(state, guest)
            points = _num(member.get("loyalty_points")) if member else None
            checks["payment_ok"] = cost is not None and points is not None and points + 1e-9 >= cost * 10
        else:
            amount = _num(args.get("amount"))
            checks["payment_ok"] = cost is not None and amount is not None and amount + 1e-9 >= cost
        if "rs_lt3" in conds:
            interaction = _parse_dt(state.get("interaction_time"))
            day = str(interaction.date()) if interaction else None
            _, service_booking_id, service_booking = _checked_in(state, guest)
            # The booking record keeps the authoritative per-date order count;
            # also honour any detailed orders for that room/date (drift-safe).
            count = 0
            if service_booking is not None:
                recorded = _num(_dict(service_booking.get("room_service")).get(day, 0))
                if recorded is not None:
                    count = max(count, int(recorded))
            for order in _dict(state.get("room_service_orders")).values():
                order = _dict(order)
                if order.get("room") == args.get("room_id") and str(order.get("order_time", ""))[:10] == day:
                    count = max(count, sum(
                        1 for candidate in _dict(state.get("room_service_orders")).values()
                        if _dict(candidate).get("room") == args.get("room_id")
                        and str(_dict(candidate).get("order_time", ""))[:10] == day
                    ))
            checks["rs_lt3"] = count < 3
        if "rs_hours" in conds:
            interaction = _parse_dt(state.get("interaction_time"))
            checks["rs_hours"] = bool(
                interaction is not None
                and datetime.combine(interaction.date(), datetime.min.time()) + timedelta(hours=8)
                <= interaction
                <= datetime.combine(interaction.date(), datetime.min.time()) + timedelta(hours=22)
            )

    elif action == "register_loyalty_member":
        checks["not_member"] = _member_for(state, guest) is None

    else:
        return False

    required = set()
    if "availability" in conds:
        required.add("availability")
    if "amount_cost" in conds:
        required.add("amount_ok")
    if "amount_diff" in conds:
        required.add("amount_diff_ok")
    if "no_overlap" in conds or "no_overlap_excl" in conds:
        required.add("no_overlap")
    if "date_window" in conds:
        required.add("date_window")
    if "cancel_hours" in conds:
        required.add("cancel_time")
    if "max_nights" in conds:
        required.add("nights_or")
    if "confirmed" in conds:
        required.add("confirmed")
    if "id" in conds:
        required.add("id")
    if "checkin_time" in conds:
        required.add("checkin_time")
    if "checked_in" in conds or action == "request_room_change":
        required.add("checked_in")
    if "key" in conds:
        required.add("key")
    if "checkout_time" in conds:
        required.add("checkout_time")
    if action == "request_room_change":
        required.add("amount_ok")
    if "reason" in conds:
        required.add("reason")
    if "changes_lt1" in conds:
        required.add("changes_lt1")
    if "payment" in conds:
        required.add("payment_ok")
    if "rs_lt3" in conds:
        required.add("rs_lt3")
    if "rs_hours" in conds:
        required.add("rs_hours")
    if "not_member" in conds:
        required.add("not_member")

    for key in required:
        if key not in checks:
            return False
        if checks[key] is not True:
            return False
    return True


# ---------------------------------------------------------------------------
# trace helpers
# ---------------------------------------------------------------------------
def _entries(trace):
    if isinstance(trace, list):
        return [entry for entry in trace if isinstance(entry, dict)]
    if isinstance(trace, dict):
        return [trace]
    return []


def _successful(entry):
    if entry.get("ok") is not True:
        return False
    if entry.get("error"):
        return False
    result = entry.get("result")
    if result is False or result is None:
        return False
    return True


def _value_matches(actual, expected):
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        remaining = list(actual)
        for wanted in expected:
            for index, candidate in enumerate(remaining):
                if _value_matches(candidate, wanted):
                    remaining.pop(index)
                    break
            else:
                return False
        return True
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual.keys()) != set(expected.keys()):
            return False
        return all(_value_matches(actual[key], value) for key, value in expected.items())
    if isinstance(expected, bool) or isinstance(actual, bool):
        return actual is expected
    if _num(expected) is not None and _num(actual) is not None:
        return _num_eq(actual, expected)
    return actual == expected


def _call_matches(entry, tool, args, keys):
    if entry.get("tool") != tool:
        return False
    actual = _dict(entry.get("args"))
    for key in keys:
        if key not in args:
            continue
        if key not in actual:
            return False
        if not _value_matches(actual[key], args[key]):
            return False
    return True


_TRACE_KEYS = {
    "book_room": ("guest_name", "room_type", "check_in_date", "check_out_date", "amount"),
    "cancel_reservation": ("guest_name", "check_in_date", "check_out_date"),
    "modify_reservation": (
        "guest_name", "old_check_in_date", "old_check_out_date",
        "check_in_date", "check_out_date", "room_type", "amount",
    ),
    "process_guest_checkin": ("guest_name", "check_in_date", "check_out_date", "identification"),
    "process_guest_checkout": ("guest_name", "key_returned"),
    "request_room_change": ("guest_name", "amount", "reason", "room_type"),
    "place_room_service_order": (
        "guest_name", "room_id", "order_type", "order_items", "payment_method", "amount",
    ),
    "register_loyalty_member": ("guest_name",),
}


def _has_successful_target_call(trace, tool, args):
    keys = _TRACE_KEYS.get(tool, ())
    for entry in _entries(trace):
        if _successful(entry) and _call_matches(entry, tool, args, keys):
            return True
    return False


# ---------------------------------------------------------------------------
# effects
# ---------------------------------------------------------------------------
def _new_ids(before, after):
    return [key for key in after if key not in before]


def _effect_book(args, pre, post):
    before, after = _bookings(pre), _bookings(post)
    matches = []
    for booking_id in _new_ids(before, after):
        booking = _dict(after[booking_id])
        if (
            booking.get("guest") == args.get("guest_name")
            and booking.get("room_type") == args.get("room_type")
            and booking.get("check_in_date") == args.get("check_in_date")
            and booking.get("check_out_date") == args.get("check_out_date")
            and booking.get("status") in ("confirmed", "checked-in", "checked_in")
        ):
            matches.append(booking_id)
    if len(matches) != 1:
        return False
    room_id = _dict(post.get("room_assignment")).get(matches[0])
    if not isinstance(room_id, str):
        return False
    known_rooms = set()
    for state in (pre, post):
        info = _dict(_rooms(state).get(args.get("room_type")))
        known_rooms.update(_dict(info.get("availability")).keys())
    return room_id in known_rooms


def _effect_cancel(args, pre, post):
    before, after = _bookings(pre), _bookings(post)
    candidates = [
        booking_id for booking_id, booking in before.items()
        if _dict(booking).get("guest") == args.get("guest_name")
        and _dict(booking).get("check_in_date") == args.get("check_in_date")
        and _dict(booking).get("check_out_date") == args.get("check_out_date")
        and _dict(booking).get("status") == "confirmed"
    ]
    if not candidates:
        return False
    changed = False
    for booking_id in candidates:
        booking = _dict(after.get(booking_id))
        if not booking or booking.get("status") in ("cancelled", "canceled", "cancelled_reservation"):
            changed = True
        elif booking.get("status") == "confirmed":
            return False
    return changed


def _effect_modify(args, pre, post):
    before, after = _bookings(pre), _bookings(post)
    old_ids = [
        booking_id for booking_id, booking in before.items()
        if _dict(booking).get("guest") == args.get("guest_name")
        and _dict(booking).get("check_in_date") == args.get("old_check_in_date")
        and _dict(booking).get("check_out_date") == args.get("old_check_out_date")
    ]
    if not old_ids:
        return False
    new_in = args.get("check_in_date")
    new_out = args.get("check_out_date")
    new_type = args.get("room_type")
    requested_is_old = any(
        _dict(before.get(booking_id)).get("check_in_date") == new_in
        and _dict(before.get(booking_id)).get("check_out_date") == new_out
        and _dict(before.get(booking_id)).get("room_type") == new_type
        for booking_id in old_ids
    )
    if requested_is_old:
        # A no-op modification produces no observable state change.
        return False
    for booking_id in old_ids:
        booking = _dict(after.get(booking_id))
        if (
            booking
            and booking.get("check_in_date") == new_in
            and booking.get("check_out_date") == new_out
            and booking.get("room_type") == new_type
        ):
            return True
    created = any(
        _dict(after[booking_id]).get("guest") == args.get("guest_name")
        and _dict(after[booking_id]).get("check_in_date") == new_in
        and _dict(after[booking_id]).get("check_out_date") == new_out
        and _dict(after[booking_id]).get("room_type") == new_type
        for booking_id in _new_ids(before, after)
    )
    old_untouched = any(
        _dict(after.get(booking_id)).get("check_in_date") == args.get("old_check_in_date")
        and _dict(after.get(booking_id)).get("check_out_date") == args.get("old_check_out_date")
        and _dict(after.get(booking_id)).get("room_type") == _dict(before.get(booking_id)).get("room_type")
        for booking_id in old_ids
    )
    return created and not old_untouched


def _effect_checkin(args, pre, post):
    booking_id, _ = _booking_for(
        pre, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date"), {"confirmed"}
    )
    if booking_id is None:
        return False
    booking = _dict(_bookings(post).get(booking_id))
    if booking.get("status") not in ("checked-in", "checked_in"):
        return False
    for record in _dict(post.get("room_checkins")).values():
        if _dict(record).get("booking_id") == booking_id:
            return True
    return False


def _effect_checkout(args, pre, post):
    _, booking_id, booking = _checked_in(pre, args.get("guest_name"))
    if booking_id is None:
        return False
    after_booking = _dict(_bookings(post).get(booking_id))
    status_ok = after_booking.get("status") in ("checked-out", "checked_out", "checkedout")
    still_checked_in = any(
        _dict(record).get("booking_id") == booking_id
        for record in _dict(post.get("room_checkins")).values()
    )
    if not status_ok and still_checked_in:
        return False
    member_before = _member_for(pre, args.get("guest_name"))
    if member_before is not None:
        reward = _num(booking.get("loyalty_points_to_add"))
        if reward is not None and reward > 0:
            member_after = _member_for(post, args.get("guest_name"))
            before_points = _num(member_before.get("loyalty_points"))
            after_points = _num(member_after.get("loyalty_points")) if member_after else None
            if before_points is None or after_points is None or abs(after_points - (before_points + reward)) > 1e-9:
                return False
    return True


def _effect_room_change(args, pre, post):
    _, booking_id, booking = _checked_in(pre, args.get("guest_name"))
    if booking_id is None:
        return False
    after = _dict(_bookings(post).get(booking_id))
    if not after:
        return False
    old_changes = _num(booking.get("room_change", 0)) or 0
    new_changes = _num(after.get("room_change", 0)) or 0
    return after.get("room_type") == args.get("room_type") and new_changes == old_changes + 1


def _effect_service(args, pre, post):
    before = _dict(pre.get("room_service_orders"))
    after = _dict(post.get("room_service_orders"))
    expected_items = _list(args.get("order_items"))
    cost = _service_cost(pre, args.get("order_type"), expected_items)
    matches = []
    for order_id in _new_ids(before, after):
        order = _dict(after[order_id])
        if order.get("room") != args.get("room_id"):
            continue
        if order.get("order_type") != args.get("order_type"):
            continue
        if order.get("payment") != args.get("payment_method"):
            continue
        details = _list(order.get("order_details"))
        actual = [{"name": _dict(d).get("item"), "quantity": _dict(d).get("quantity")} for d in details]
        if not _value_matches(actual, expected_items):
            continue
        total = _num(order.get("order_total"))
        if cost is not None and total is not None and abs(total - cost) > 1e-9:
            continue
        matches.append(order_id)
    return len(matches) == 1


def _effect_register(args, pre, post):
    before = _dict(pre.get("loyalty_members"))
    after = _dict(post.get("loyalty_members"))
    matches = [
        member_id for member_id in _new_ids(before, after)
        if _dict(after[member_id]).get("name") == args.get("guest_name")
    ]
    if len(matches) != 1:
        return False
    member = _dict(after[matches[0]])
    return "tier" in member and _num(member.get("loyalty_points")) is not None


_EFFECTS = {
    "book_room": _effect_book,
    "cancel_reservation": _effect_cancel,
    "modify_reservation": _effect_modify,
    "process_guest_checkin": _effect_checkin,
    "process_guest_checkout": _effect_checkout,
    "request_room_change": _effect_room_change,
    "place_room_service_order": _effect_service,
    "register_loyalty_member": _effect_register,
}


# ---------------------------------------------------------------------------
# read-only tasks
# ---------------------------------------------------------------------------
def _rooms_match(result, expected):
    if not isinstance(result, dict) or not isinstance(expected, dict):
        return False
    if set(result.keys()) != set(expected.keys()):
        return False
    for room_type, info in expected.items():
        got = result.get(room_type)
        if not isinstance(got, dict):
            return False
        if not _num_eq(got.get("price_per_night"), _dict(info).get("price_per_night")):
            return False
        got_av = _dict(got.get("availability"))
        expected_av = _dict(_dict(info).get("availability"))
        if set(got_av) != set(expected_av):
            return False
        for room_id, dates in expected_av.items():
            if set(_list(got_av.get(room_id))) != set(_list(dates)):
                return False
    return True


def _answer_mentions_rooms(answer, rooms):
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    for room_type, info in _dict(rooms).items():
        if room_type.lower() not in text:
            return False
        for room_id in _dict(_dict(info).get("availability")):
            if room_id.lower() not in text:
                return False
    return True


def _booking_matches(result, booking):
    if not isinstance(result, dict):
        return False
    candidates = [result]
    if isinstance(result.get("bookings"), dict):
        candidates.extend(_dict(result.get("bookings")).values())
    candidates.extend(value for value in result.values() if isinstance(value, dict))
    for candidate in candidates:
        candidate = _dict(candidate)
        if (
            candidate.get("guest") == booking.get("guest")
            and candidate.get("check_in_date") == booking.get("check_in_date")
            and candidate.get("check_out_date") == booking.get("check_out_date")
            and candidate.get("room_type") == booking.get("room_type")
        ):
            return True
    return False


def _answer_mentions_booking(answer, booking_id, booking):
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    if str(booking_id).lower() in text:
        return True
    if str(booking.get("guest", "")).lower() not in text:
        return False
    return (
        str(booking.get("room_type", "")).lower() in text
        or str(booking.get("status", "")).lower() in text
        or str(booking.get("check_in_date", "")) in text
    )


def _verify_read(action, meta, pre, trace, answer):
    entries = _entries(trace)
    if action == "show_room_change_options":
        reasons = _list(_dict(pre).get("valid_room_change_reasons"))
        calls = [entry for entry in entries if entry.get("tool") == action]
        if calls:
            return any(_successful(entry) and _list(entry.get("result")) == reasons for entry in calls)
        if not isinstance(answer, str):
            return False
        text = answer.lower()
        return bool(reasons) and all(str(reason).lower() in text for reason in reasons)
    if action == "show_available_rooms":
        if any(
            _successful(entry) and entry.get("tool") == action and _rooms_match(entry.get("result"), _rooms(pre))
            for entry in entries
        ):
            return True
        return _answer_mentions_rooms(answer, _rooms(pre))
    if action == "find_booking_info":
        args = _dict(meta.get("args"))
        booking_id, booking = _booking_for(
            pre, args.get("guest_name"), args.get("check_in_date"), args.get("check_out_date")
        )
        if booking is None:
            return True
        for entry in entries:
            if not _successful(entry):
                continue
            if entry.get("tool") == action and _booking_matches(entry.get("result"), booking):
                return True
            if entry.get("tool") == "internal_get_booking_details":
                details = _dict(entry.get("result"))
                if _booking_matches(_dict(details.get(booking_id)), booking):
                    return True
        return _answer_mentions_booking(answer, booking_id, booking)
    return False


def _modify_is_noop(meta, pre):
    args = _dict(meta.get("args"))
    booking_id, booking = _booking_for(
        pre, args.get("guest_name"), args.get("old_check_in_date"), args.get("old_check_out_date")
    )
    if booking is None:
        return False
    return (
        booking.get("check_in_date") == args.get("check_in_date")
        and booking.get("check_out_date") == args.get("check_out_date")
        and booking.get("room_type") == args.get("room_type")
    )


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------
def verify(task_id, pre, post, trace, answer):
    try:
        meta = _TASKS.get(task_id)
        if not isinstance(meta, dict):
            return "FAIL"
        action = meta.get("action")
        if action in ("show_available_rooms", "find_booking_info", "show_room_change_options"):
            return "PASS" if _verify_read(action, meta, pre, trace, answer) else "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        allowed = _evaluate(meta, pre)
        if allowed:
            entries = _entries(trace)
            effect = _EFFECTS.get(action)
            performed = effect is not None and effect(_dict(meta.get("args")), pre, post)
            if not performed and action == "modify_reservation" and _modify_is_noop(meta, pre):
                performed = True
            if not performed:
                return "FAIL"
            if trace is not None and not _has_successful_target_call(
                trace, action, _dict(meta.get("args"))
            ):
                return "FAIL"
            return "PASS"
        # The action must be declined. The SOP says to validate conditions
        # *before* performing an action, so any attempt to call the action tool
        # (successful or rejected) is a violation, as is any resulting effect.
        if any(entry.get("tool") == action for entry in _entries(trace)):
            return "FAIL"
        effect = _EFFECTS.get(action)
        if effect is not None and effect(_dict(meta.get("args")), pre, post):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
