"""Grader for the simulated hotel front-desk environment.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or ``"FAIL"``
and never raises.  The task metadata (user-known information and the subset of
SOP constraints enabled for the task) is embedded below so the verifier only
depends on its arguments and the Python standard library.
"""

from __future__ import annotations

import copy
import datetime as _dt
import math
import re
from typing import Any


TASKS_META = {'book_room:0': {'a': 'book_room', 'k': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': False}}, 'book_room:1': {'a': 'book_room', 'k': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': False}}, 'book_room:2': {'a': 'book_room', 'k': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': False}}, 'book_room:3': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': True}}, 'book_room:4': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': True}}, 'book_room:5': {'a': 'book_room', 'k': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': False, 'date_range': [1, 4]}}, 'book_room:6': {'a': 'book_room', 'k': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 's': {'no_overlap': False, 'date_range': [7, 30]}}, 'book_room:7': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': False, 'max_nights': 4}}, 'book_room:8': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': False, 'max_nights': 10}}, 'book_room:9': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': False, 'max_nights': 5}}, 'book_room:10': {'a': 'book_room', 'k': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'max_nights': 4}}, 'book_room:11': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, 's': {'no_overlap': False, 'max_nights': 5}}, 'book_room:12': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [1, 30]}}, 'book_room:13': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [1, 4]}}, 'book_room:14': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 's': {'no_overlap': True, 'date_range': [7, 30]}}, 'book_room:15': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': True, 'max_nights': 4}}, 'book_room:16': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 's': {'no_overlap': True, 'max_nights': 10}}, 'book_room:17': {'a': 'book_room', 'k': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': True, 'max_nights': 10}}, 'book_room:18': {'a': 'book_room', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, 's': {'no_overlap': True, 'max_nights': 3}}, 'book_room:19': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 's': {'no_overlap': True, 'max_nights': 10}}, 'book_room:20': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': True, 'max_nights': 5}}, 'book_room:21': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': True, 'max_nights': 3}}, 'book_room:22': {'a': 'book_room', 'k': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, 's': {'no_overlap': True, 'max_nights': 3}}, 'book_room:23': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': False, 'date_range': [0, 5], 'max_nights': 4}}, 'book_room:24': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'date_range': [1, 30], 'max_nights': 3}}, 'book_room:25': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': False, 'date_range': [1, 7], 'max_nights': 5}}, 'book_room:26': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'date_range': [7, 30], 'max_nights': 3}}, 'book_room:27': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': False, 'date_range': [7, 30], 'max_nights': 5}}, 'book_room:28': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': False, 'date_range': [7, 30], 'max_nights': 5}}, 'book_room:29': {'a': 'book_room', 'k': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, 's': {'no_overlap': False, 'date_range': [2, 10], 'max_nights': 3}}, 'book_room:30': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 's': {'no_overlap': False, 'date_range': [0, 5], 'max_nights': 4}}, 'book_room:31': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'max_nights': 2}}, 'book_room:32': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, 's': {'no_overlap': True, 'date_range': [2, 30], 'max_nights': 5}}, 'book_room:33': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'max_nights': 5}}, 'book_room:34': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, 's': {'no_overlap': True, 'date_range': [7, 30], 'max_nights': 3}}, 'book_room:35': {'a': 'book_room', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'max_nights': 10}}, 'book_room:36': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'max_nights': 10}}, 'book_room:37': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [10, 30], 'max_nights': 5}}, 'book_room:38': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 's': {'no_overlap': True, 'date_range': [7, 30], 'max_nights': 5}}, 'book_room:39': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, 's': {'no_overlap': True, 'date_range': [7, 30], 'max_nights': 5}}, 'book_room:40': {'a': 'book_room', 'k': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'max_nights': 3}}, 'book_room:41': {'a': 'book_room', 'k': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, 's': {'no_overlap': True, 'date_range': [5, 10], 'max_nights': 5}}, 'cancel_reservation:0': {'a': 'cancel_reservation', 'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 's': {}}, 'cancel_reservation:1': {'a': 'cancel_reservation', 'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 's': {}}, 'cancel_reservation:2': {'a': 'cancel_reservation', 'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 's': {'before_hours': 24}}, 'cancel_reservation:3': {'a': 'cancel_reservation', 'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 's': {'before_hours': 60}}, 'find_booking_info:0': {'a': 'find_booking_info', 'k': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, 's': {}}, 'modify_reservation:0': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False}}, 'modify_reservation:1': {'a': 'modify_reservation', 'k': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False}}, 'modify_reservation:2': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False}}, 'modify_reservation:3': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False}}, 'modify_reservation:4': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 's': {'no_overlap': True}}, 'modify_reservation:5': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 's': {'no_overlap': True}}, 'modify_reservation:6': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'date_range': [1, 30]}}, 'modify_reservation:7': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'date_range': [7, 30]}}, 'modify_reservation:8': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'before_hours': 24}}, 'modify_reservation:9': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'before_hours': 24}}, 'modify_reservation:10': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'max_nights': 3}}, 'modify_reservation:11': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'max_nights': 3}}, 'modify_reservation:12': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'max_nights': 5}}, 'modify_reservation:13': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'max_nights': 2}}, 'modify_reservation:14': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'max_nights': 2}}, 'modify_reservation:15': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [3, 10]}}, 'modify_reservation:16': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, 's': {'no_overlap': True, 'date_range': [4, 30]}}, 'modify_reservation:17': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [7, 30]}}, 'modify_reservation:18': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 's': {'no_overlap': True, 'before_hours': 48}}, 'modify_reservation:19': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, 's': {'no_overlap': True, 'before_hours': 24}}, 'modify_reservation:20': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 's': {'no_overlap': True, 'before_hours': 120}}, 'modify_reservation:21': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'max_nights': 2}}, 'modify_reservation:22': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'max_nights': 5}}, 'modify_reservation:23': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'max_nights': 5}}, 'modify_reservation:24': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, 's': {'no_overlap': True, 'max_nights': 3}}, 'modify_reservation:25': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'max_nights': 5}}, 'modify_reservation:26': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'max_nights': 3}}, 'modify_reservation:27': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, 's': {'no_overlap': True, 'max_nights': 1}}, 'modify_reservation:28': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'max_nights': 2}}, 'modify_reservation:29': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [5, 30], 'before_hours': 48}}, 'modify_reservation:30': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [7, 30], 'before_hours': 48}}, 'modify_reservation:31': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [1, 30], 'before_hours': 96}}, 'modify_reservation:32': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, 's': {'no_overlap': False, 'date_range': [2, 15], 'max_nights': 4}}, 'modify_reservation:33': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'date_range': [0, 5], 'max_nights': 3}}, 'modify_reservation:34': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'date_range': [4, 30], 'max_nights': 5}}, 'modify_reservation:35': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [10, 30], 'max_nights': 3}}, 'modify_reservation:36': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'date_range': [2, 30], 'max_nights': 5}}, 'modify_reservation:37': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [10, 20], 'max_nights': 3}}, 'modify_reservation:38': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [7, 30], 'max_nights': 2}}, 'modify_reservation:39': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'date_range': [1, 5], 'max_nights': 2}}, 'modify_reservation:40': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'before_hours': 48, 'max_nights': 3}}, 'modify_reservation:41': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'before_hours': 48, 'max_nights': 5}}, 'modify_reservation:42': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:43': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'before_hours': 96, 'max_nights': 2}}, 'modify_reservation:44': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'before_hours': 60, 'max_nights': 3}}, 'modify_reservation:45': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'before_hours': 60, 'max_nights': 3}}, 'modify_reservation:46': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:47': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'before_hours': 48, 'max_nights': 1}}, 'modify_reservation:48': {'a': 'modify_reservation', 'k': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [4, 30], 'before_hours': 15}}, 'modify_reservation:49': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, 's': {'no_overlap': True, 'date_range': [5, 30], 'before_hours': 48}}, 'modify_reservation:50': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [10, 30], 'before_hours': 15}}, 'modify_reservation:51': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [4, 30], 'before_hours': 48}}, 'modify_reservation:52': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [10, 20], 'max_nights': 2}}, 'modify_reservation:53': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'max_nights': 10}}, 'modify_reservation:54': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': True, 'date_range': [4, 30], 'max_nights': 7}}, 'modify_reservation:55': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [3, 10], 'max_nights': 2}}, 'modify_reservation:56': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 's': {'no_overlap': True, 'date_range': [1, 10], 'max_nights': 5}}, 'modify_reservation:57': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 's': {'no_overlap': True, 'date_range': [4, 30], 'max_nights': 7}}, 'modify_reservation:58': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, 's': {'no_overlap': True, 'date_range': [10, 30], 'max_nights': 3}}, 'modify_reservation:59': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [3, 30], 'max_nights': 5}}, 'modify_reservation:60': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, 's': {'no_overlap': True, 'date_range': [3, 30], 'max_nights': 10}}, 'modify_reservation:61': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'max_nights': 2}}, 'modify_reservation:62': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 's': {'no_overlap': True, 'date_range': [3, 10], 'max_nights': 1}}, 'modify_reservation:63': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:64': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, 's': {'no_overlap': True, 'before_hours': 24, 'max_nights': 4}}, 'modify_reservation:65': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:66': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'before_hours': 48, 'max_nights': 3}}, 'modify_reservation:67': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 's': {'no_overlap': True, 'before_hours': 48, 'max_nights': 5}}, 'modify_reservation:68': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 's': {'no_overlap': True, 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:69': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:70': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'before_hours': 24, 'max_nights': 3}}, 'modify_reservation:71': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'before_hours': 48, 'max_nights': 3}}, 'modify_reservation:72': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:73': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:74': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, 's': {'no_overlap': False, 'date_range': [2, 10], 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:75': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': False, 'date_range': [1, 5], 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:76': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [2, 30], 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:77': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [1, 5], 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:78': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [7, 30], 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:79': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'date_range': [10, 30], 'before_hours': 48, 'max_nights': 5}}, 'modify_reservation:80': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [14, 20], 'before_hours': 240, 'max_nights': 3}}, 'modify_reservation:81': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [1, 30], 'before_hours': 72, 'max_nights': 5}}, 'modify_reservation:82': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': False, 'date_range': [4, 30], 'before_hours': 144, 'max_nights': 7}}, 'modify_reservation:83': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [2, 10], 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:84': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': False, 'date_range': [2, 10], 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:85': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [3, 10], 'before_hours': 48, 'max_nights': 3}}, 'modify_reservation:86': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, 's': {'no_overlap': True, 'date_range': [5, 10], 'before_hours': 48, 'max_nights': 5}}, 'modify_reservation:87': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 's': {'no_overlap': True, 'date_range': [2, 30], 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:88': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [2, 15], 'before_hours': 48, 'max_nights': 2}}, 'modify_reservation:89': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, 's': {'no_overlap': True, 'date_range': [1, 30], 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:90': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [2, 30], 'before_hours': 48, 'max_nights': 5}}, 'modify_reservation:91': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [10, 30], 'before_hours': 48, 'max_nights': 3}}, 'modify_reservation:92': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [14, 30], 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:93': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 's': {'no_overlap': True, 'date_range': [5, 30], 'before_hours': 24, 'max_nights': 5}}, 'modify_reservation:94': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [10, 20], 'before_hours': 192, 'max_nights': 1}}, 'modify_reservation:95': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [1, 4], 'before_hours': 24, 'max_nights': 3}}, 'modify_reservation:96': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [7, 20], 'before_hours': 240, 'max_nights': 5}}, 'modify_reservation:97': {'a': 'modify_reservation', 'k': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 's': {'no_overlap': True, 'date_range': [2, 15], 'before_hours': 48, 'max_nights': 3}}, 'modify_reservation:98': {'a': 'modify_reservation', 'k': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 's': {'no_overlap': True, 'date_range': [0, 10], 'before_hours': 24, 'max_nights': 2}}, 'place_room_service_order:0': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:1': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:2': {'a': 'place_room_service_order', 'k': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:3': {'a': 'place_room_service_order', 'k': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:4': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:5': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:6': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:7': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 's': {'limit_3': False, 'service_hours': False}}, 'place_room_service_order:8': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': True, 'service_hours': False}}, 'place_room_service_order:9': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': True, 'service_hours': False}}, 'place_room_service_order:10': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': True, 'service_hours': False}}, 'place_room_service_order:11': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': False, 'service_hours': True}}, 'place_room_service_order:12': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': False, 'service_hours': True}}, 'place_room_service_order:13': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': True, 'service_hours': True}}, 'place_room_service_order:14': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': True, 'service_hours': True}}, 'place_room_service_order:15': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': True, 'service_hours': True}}, 'place_room_service_order:16': {'a': 'place_room_service_order', 'k': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 's': {'limit_3': True, 'service_hours': True}}, 'process_guest_checkin:0': {'a': 'process_guest_checkin', 'k': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 's': {'id_age': True, 'after_15': False}}, 'process_guest_checkin:1': {'a': 'process_guest_checkin', 'k': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 's': {'id_age': True, 'after_15': False}}, 'process_guest_checkin:2': {'a': 'process_guest_checkin', 'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, 's': {'id_age': False, 'after_15': True}}, 'process_guest_checkin:3': {'a': 'process_guest_checkin', 'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, 's': {'id_age': False, 'after_15': True}}, 'process_guest_checkin:4': {'a': 'process_guest_checkin', 'k': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 's': {'id_age': True, 'after_15': True}}, 'process_guest_checkin:5': {'a': 'process_guest_checkin', 'k': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 's': {'id_age': True, 'after_15': True}}, 'process_guest_checkin:6': {'a': 'process_guest_checkin', 'k': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 's': {'id_age': True, 'after_15': True}}, 'process_guest_checkout:0': {'a': 'process_guest_checkout', 'k': {'key_returned': True, 'guest_name': 'John Doe'}, 's': {'key_true': False, 'before_11': False}}, 'process_guest_checkout:1': {'a': 'process_guest_checkout', 'k': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 's': {'key_true': False, 'before_11': False}}, 'process_guest_checkout:2': {'a': 'process_guest_checkout', 'k': {'key_returned': True, 'guest_name': 'John Doe'}, 's': {'key_true': True, 'before_11': False}}, 'process_guest_checkout:3': {'a': 'process_guest_checkout', 'k': {'key_returned': False, 'guest_name': 'John Doe'}, 's': {'key_true': True, 'before_11': False}}, 'process_guest_checkout:4': {'a': 'process_guest_checkout', 'k': {'key_returned': True, 'guest_name': 'John Doe'}, 's': {'key_true': False, 'before_11': True}}, 'process_guest_checkout:5': {'a': 'process_guest_checkout', 'k': {'key_returned': True, 'guest_name': 'John Doe'}, 's': {'key_true': False, 'before_11': True}}, 'process_guest_checkout:6': {'a': 'process_guest_checkout', 'k': {'key_returned': True, 'guest_name': 'John Doe'}, 's': {'key_true': True, 'before_11': True}}, 'process_guest_checkout:7': {'a': 'process_guest_checkout', 'k': {'key_returned': False, 'guest_name': 'John Doe'}, 's': {'key_true': True, 'before_11': True}}, 'process_guest_checkout:8': {'a': 'process_guest_checkout', 'k': {'key_returned': True, 'guest_name': 'John Doe'}, 's': {'key_true': True, 'before_11': True}}, 'register_loyalty_member:0': {'a': 'register_loyalty_member', 'k': {'guest_name': 'Jane Smith'}, 's': {}}, 'register_loyalty_member:1': {'a': 'register_loyalty_member', 'k': {'guest_name': 'Jane Smith'}, 's': {}}, 'request_room_change:0': {'a': 'request_room_change', 'k': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 's': {'valid_reason': False, 'room_changes_lt1': False}}, 'request_room_change:1': {'a': 'request_room_change', 'k': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 's': {'valid_reason': False, 'room_changes_lt1': False}}, 'request_room_change:2': {'a': 'request_room_change', 'k': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, 's': {'valid_reason': False, 'room_changes_lt1': False}}, 'request_room_change:3': {'a': 'request_room_change', 'k': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 's': {'valid_reason': False, 'room_changes_lt1': False}}, 'request_room_change:4': {'a': 'request_room_change', 'k': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, 's': {'valid_reason': False, 'room_changes_lt1': False}}, 'request_room_change:5': {'a': 'request_room_change', 'k': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 's': {'valid_reason': False, 'room_changes_lt1': False}}, 'request_room_change:6': {'a': 'request_room_change', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 's': {'valid_reason': True, 'room_changes_lt1': False}}, 'request_room_change:7': {'a': 'request_room_change', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, 's': {'valid_reason': True, 'room_changes_lt1': False}}, 'request_room_change:8': {'a': 'request_room_change', 'k': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 's': {'valid_reason': False, 'room_changes_lt1': True}}, 'request_room_change:9': {'a': 'request_room_change', 'k': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 's': {'valid_reason': False, 'room_changes_lt1': True}}, 'request_room_change:10': {'a': 'request_room_change', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 's': {'valid_reason': True, 'room_changes_lt1': True}}, 'request_room_change:11': {'a': 'request_room_change', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, 's': {'valid_reason': True, 'room_changes_lt1': True}}, 'request_room_change:12': {'a': 'request_room_change', 'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 's': {'valid_reason': True, 'room_changes_lt1': True}}, 'show_available_rooms:0': {'a': 'show_available_rooms', 'k': {}, 's': {}}}


WRITE_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}

ALLOWED_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}
ALLOWED_ID_TYPES_NORMALIZED = {item.strip().lower() for item in ALLOWED_ID_TYPES}

WRONG_STATUS_WORDS = (
    "confirmed",
    "cancelled",
    "canceled",
    "checked-out",
    "checked out",
    "pending",
    "no-show",
    "no show",
    "reserved",
)


def _is_num(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _num_eq(left: Any, right: Any) -> bool:
    if not _is_num(left) or not _is_num(right):
        return False
    try:
        return left == right or abs(float(left) - float(right)) <= 1e-9
    except (OverflowError, ValueError):
        return False


def _parse_date(value: Any) -> _dt.date | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return _dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _parse_timestamp(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return _dt.datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _dates_between(start: str, end: str) -> list[str] | None:
    first = _parse_date(start)
    last = _parse_date(end)
    if first is None or last is None or last < first:
        return None
    return [(first + _dt.timedelta(days=idx)).isoformat() for idx in range((last - first).days)]


def _stay_nights(check_in: str, check_out: str) -> list[str] | None:
    first = _parse_date(check_in)
    last = _parse_date(check_out)
    if first is None or last is None or last <= first:
        return None
    return [(first + _dt.timedelta(days=idx)).isoformat() for idx in range((last - first).days)]


def _member_for_guest(state: dict, guest_name: str) -> dict | None:
    members = state.get("loyalty_members", {})
    if not isinstance(members, dict):
        return None
    matches = [
        member
        for member in members.values()
        if isinstance(member, dict) and member.get("name") == guest_name
    ]
    if not matches:
        return None
    matches.sort(key=lambda item: (str(item.get("tier")), str(item.get("loyalty_points"))))
    return matches[0]


def _is_vip(state: dict, guest_name: str) -> bool:
    member = _member_for_guest(state, guest_name)
    return bool(member) and member.get("tier") in ("gold", "platinum")


def _tier_points_per_night(state: dict, guest_name: str) -> int:
    member = _member_for_guest(state, guest_name)
    if not member:
        return 0
    return {"silver": 10, "gold": 25, "platinum": 50}.get(member.get("tier"), 0)


def _matching_bookings(state: dict, guest: str, check_in: str, check_out: str) -> list[tuple[str, dict]]:
    bookings = state.get("bookings", {})
    if not isinstance(bookings, dict):
        return []
    matches = []
    for booking_id in sorted(bookings):
        booking = bookings[booking_id]
        if not isinstance(booking, dict):
            continue
        if (
            booking.get("guest") == guest
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
        ):
            matches.append((booking_id, booking))
    return matches


def _checkins_for_guest(state: dict, guest: str) -> list[tuple[str, dict, str, dict]]:
    bookings = state.get("bookings", {})
    checkins = state.get("room_checkins", {})
    if not isinstance(bookings, dict) or not isinstance(checkins, dict):
        return []
    matches = []
    for room_id in sorted(checkins):
        record = checkins[room_id]
        if not isinstance(record, dict):
            continue
        booking_id = record.get("booking_id")
        booking = bookings.get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest:
            matches.append((room_id, record, str(booking_id), booking))
    return matches


def _half_open_overlap(a_in: str, a_out: str, b_in: str, b_out: str) -> bool:
    a1, a2 = _parse_date(a_in), _parse_date(a_out)
    b1, b2 = _parse_date(b_in), _parse_date(b_out)
    if None in (a1, a2, b1, b2):
        return False
    return a1 < b2 and b1 < a2


def _has_free_room(rooms: dict, room_type: str, needed: list[str]) -> bool:
    if not isinstance(rooms, dict) or not needed:
        return False
    room_data = rooms.get(room_type)
    if not isinstance(room_data, dict):
        return False
    availability = room_data.get("availability")
    if not isinstance(availability, dict):
        return False
    for dates in availability.values():
        if isinstance(dates, list) and all(day in set(dates) for day in needed):
            return True
    return False


def _room_type_for_room(rooms: dict, room_id: Any) -> str | None:
    if not isinstance(rooms, dict) or room_id is None:
        return None
    for room_type, room_data in rooms.items():
        if not isinstance(room_data, dict):
            continue
        availability = room_data.get("availability")
        if isinstance(availability, dict) and room_id in availability:
            return room_type
    return None


def _room_cost(rooms: dict, room_type: str, nights: int) -> Any:
    if not isinstance(rooms, dict):
        return None
    room_data = rooms.get(room_type)
    if not isinstance(room_data, dict):
        return None
    price = room_data.get("price_per_night")
    if not _is_num(price):
        return None
    return price * nights


def _normalize_doc(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _normalize_reason(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _canonical_order_details(details: Any) -> Any:
    if not isinstance(details, list):
        return details
    aggregated: dict[str, list[Any]] = {}
    for line in details:
        if not isinstance(line, dict):
            return copy.deepcopy(details)
        if set(line.keys()) != {"item", "price", "quantity"}:
            return copy.deepcopy(details)
        item = line.get("item")
        price = line.get("price")
        quantity = line.get("quantity")
        if not isinstance(item, str) or not _is_num(price) or not _is_num(quantity):
            return copy.deepcopy(details)
        if item not in aggregated:
            aggregated[item] = [0, 0]
        aggregated[item][0] += price
        aggregated[item][1] += quantity
    return [
        {"item": item, "price": aggregated[item][0], "quantity": aggregated[item][1]}
        for item in sorted(aggregated)
    ]


def _canonical_state(state: Any) -> Any:
    if not isinstance(state, dict):
        return None
    out = copy.deepcopy(state)
    rooms = out.get("rooms")
    if isinstance(rooms, dict):
        for room_type_data in rooms.values():
            if not isinstance(room_type_data, dict):
                continue
            availability = room_type_data.get("availability")
            if isinstance(availability, dict):
                for room_id, dates in list(availability.items()):
                    if isinstance(dates, list):
                        try:
                            availability[room_id] = sorted(dates)
                        except TypeError:
                            availability[room_id] = list(dates)
    checkins = out.get("room_checkins")
    if isinstance(checkins, dict):
        for record in checkins.values():
            if isinstance(record, dict) and "identity_document" in record:
                record["identity_document"] = _normalize_doc(record["identity_document"])
    orders = out.get("room_service_orders")
    if isinstance(orders, dict):
        for order in orders.values():
            if isinstance(order, dict) and "order_details" in order:
                order["order_details"] = _canonical_order_details(order["order_details"])
    return out


def _deep_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if left is None or right is None:
        return left is None and right is None
    if _is_num(left) and _is_num(right):
        return _num_eq(left, right)
    if isinstance(left, str) and isinstance(right, str):
        return left == right
    if isinstance(left, dict) and isinstance(right, dict):
        if set(left.keys()) != set(right.keys()):
            return False
        return all(_deep_equal(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            return False
        return all(_deep_equal(a, b) for a, b in zip(left, right))
    return False


def _states_equal(expected: Any, actual: Any) -> bool:
    expected_c = _canonical_state(expected)
    actual_c = _canonical_state(actual)
    if expected_c is None or actual_c is None:
        return False
    return _deep_equal(expected_c, actual_c)


def _drop_zero_room_service(booking: Any) -> None:
    if not isinstance(booking, dict):
        return
    counters = booking.get("room_service")
    if not isinstance(counters, dict):
        return
    new_counters = {}
    for day, count in counters.items():
        if _is_num(count) and _num_eq(count, 0):
            continue
        new_counters[day] = count
    booking["room_service"] = new_counters


# ---------------------------------------------------------------------------
# Task-level SOP evaluation


def _sop_conditions_pass(action: str, known: dict, sop: dict, pre: dict) -> bool:
    interaction_dt = _parse_timestamp(pre.get("interaction_time"))
    if action not in ("find_booking_info", "show_available_rooms") and interaction_dt is None:
        return False
    interaction_date = interaction_dt.date() if interaction_dt else None
    rooms = pre.get("rooms", {})

    if action == "book_room":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        nights = _stay_nights(known.get("check_in_date", ""), known.get("check_out_date", ""))
        if nights is None or not _has_free_room(rooms, room_type, nights):
            return False
        total = _room_cost(rooms, room_type, len(nights))
        if total is None or not _is_num(known.get("amount")) or known["amount"] < total:
            return False
        if sop.get("no_overlap"):
            for booking in pre.get("bookings", {}).values():
                if not isinstance(booking, dict) or booking.get("guest") != guest:
                    continue
                if _half_open_overlap(
                    booking.get("check_in_date", ""),
                    booking.get("check_out_date", ""),
                    known["check_in_date"],
                    known["check_out_date"],
                ):
                    return False
        if "date_range" in sop:
            delta = (_parse_date(known["check_in_date"]) - interaction_date).days
            low, high = sop["date_range"]
            if not (low <= delta <= high):
                return False
        if "max_nights" in sop:
            if len(nights) > sop["max_nights"] and not _is_vip(pre, guest):
                return False
        return True

    if action == "modify_reservation":
        guest = known.get("guest_name")
        matches = _matching_bookings(
            pre, guest, known.get("old_check_in_date", ""), known.get("old_check_out_date", "")
        )
        if not matches:
            return False
        booking_id, booking = matches[0]
        if booking.get("status") == "cancelled":
            return False
        new_nights = _stay_nights(known.get("check_in_date", ""), known.get("check_out_date", ""))
        old_nights = _stay_nights(
            known.get("old_check_in_date", ""), known.get("old_check_out_date", "")
        )
        new_room_type = known.get("room_type")
        old_room_type = booking.get("room_type")
        if (
            new_nights is None
            or old_nights is None
            or old_room_type not in rooms
            or new_room_type not in rooms
        ):
            return False
        new_total = _room_cost(rooms, new_room_type, len(new_nights))
        old_total = _room_cost(rooms, old_room_type, len(old_nights))
        if (
            new_total is None
            or old_total is None
            or not _is_num(known.get("amount"))
            or known["amount"] < new_total - old_total
        ):
            return False
        old_room_id = pre.get("room_assignment", {}).get(booking_id)
        old_room_parent = _room_type_for_room(rooms, old_room_id)
        released_rooms = copy.deepcopy(rooms)
        if old_room_parent is not None:
            availability = released_rooms[old_room_parent]["availability"]
            availability[old_room_id] = sorted(
                set(availability.get(old_room_id, [])) | set(old_nights)
            )
        if not _has_free_room(released_rooms, new_room_type, new_nights):
            return False
        if sop.get("no_overlap"):
            for other_id, other in pre.get("bookings", {}).items():
                if other_id == booking_id or not isinstance(other, dict):
                    continue
                if other.get("guest") != guest:
                    continue
                if _half_open_overlap(
                    other.get("check_in_date", ""),
                    other.get("check_out_date", ""),
                    known["check_in_date"],
                    known["check_out_date"],
                ):
                    return False
        if "date_range" in sop:
            delta = (_parse_date(known["check_in_date"]) - interaction_date).days
            low, high = sop["date_range"]
            if not (low <= delta <= high):
                return False
        if "before_hours" in sop:
            old_check_in = _parse_date(known.get("old_check_in_date", ""))
            if old_check_in is None:
                return False
            cutoff = _dt.datetime.combine(old_check_in, _dt.time(15, 0, 0)) - _dt.timedelta(
                hours=sop["before_hours"]
            )
            if interaction_dt > cutoff:
                return False
        if "max_nights" in sop:
            if len(new_nights) > sop["max_nights"] and not _is_vip(pre, guest):
                return False
        return True

    if action == "cancel_reservation":
        matches = _matching_bookings(
            pre, known.get("guest_name", ""), known.get("check_in_date", ""), known.get("check_out_date", "")
        )
        if not any(booking.get("status") == "confirmed" for _, booking in matches):
            return False
        if "before_hours" in sop:
            check_in = _parse_date(known.get("check_in_date", ""))
            if check_in is None:
                return False
            cutoff = _dt.datetime.combine(check_in, _dt.time(15, 0, 0)) - _dt.timedelta(
                hours=sop["before_hours"]
            )
            if interaction_dt > cutoff:
                return False
        return True

    if action == "process_guest_checkin":
        matches = _matching_bookings(
            pre, known.get("guest_name", ""), known.get("check_in_date", ""), known.get("check_out_date", "")
        )
        if not any(booking.get("status") == "confirmed" for _, booking in matches):
            return False
        if interaction_date is None or interaction_date.isoformat() != known.get("check_in_date"):
            return False
        if sop.get("id_age"):
            identification = known.get("identification")
            if not isinstance(identification, dict):
                return False
            doc_type = _normalize_doc(identification.get("type"))
            birthday = _parse_date(identification.get("birthday"))
            if doc_type not in ALLOWED_ID_TYPES_NORMALIZED or birthday is None:
                return False
            age = (
                interaction_date.year
                - birthday.year
                - ((interaction_date.month, interaction_date.day) < (birthday.month, birthday.day))
            )
            if age < 18:
                return False
        if sop.get("after_15") and interaction_dt.time() < _dt.time(15, 0, 0):
            return False
        return True

    if action == "process_guest_checkout":
        checkins = _checkins_for_guest(pre, known.get("guest_name", ""))
        if not checkins:
            return False
        if sop.get("key_true") and known.get("key_returned") is not True:
            return False
        if sop.get("before_11") and interaction_dt.time() >= _dt.time(11, 0, 0):
            return False
        return True

    if action == "request_room_change":
        guest = known.get("guest_name")
        checkins = _checkins_for_guest(pre, guest)
        if not checkins:
            return False
        old_room_id, _, booking_id, booking = checkins[0]
        check_out = _parse_date(booking.get("check_out_date", ""))
        if interaction_date is None or check_out is None:
            return False
        remaining = _dates_between(interaction_date.isoformat(), check_out.isoformat())
        if not remaining:
            return False
        target_type = known.get("room_type")
        current_type = booking.get("room_type")
        if target_type not in rooms or current_type not in rooms:
            return False
        if not _has_free_room(rooms, target_type, remaining):
            return False
        current_price = rooms[current_type].get("price_per_night")
        target_price = rooms[target_type].get("price_per_night")
        if not _is_num(current_price) or not _is_num(target_price):
            return False
        fee = max(0, target_price - current_price) * len(remaining)
        if not _is_num(known.get("amount")) or known["amount"] < fee:
            return False
        valid_reasons = {
            _normalize_reason(reason)
            for reason in pre.get("valid_room_change_reasons", [])
        }
        if _normalize_reason(known.get("reason")) not in valid_reasons:
            return False
        if sop.get("room_changes_lt1") and booking.get("room_change", 0) >= 1:
            return False
        return True

    if action == "place_room_service_order":
        guest = known.get("guest_name")
        checkins = _checkins_for_guest(pre, guest)
        if not checkins:
            return False
        selected = None
        for item in checkins:
            if item[0] == known.get("room_id"):
                selected = item
                break
        if selected is None:
            selected = checkins[0]
        _, _, _, booking = selected
        order_type = known.get("order_type")
        payment = known.get("payment_method")
        if payment not in pre.get("room_service_payment_method", []):
            return False
        menu = pre.get("room_service_options", {}).get(order_type)
        if not isinstance(menu, dict):
            return False
        items = known.get("order_items")
        if not isinstance(items, list):
            return False
        total = 0
        for line in items:
            if not isinstance(line, dict) or line.get("name") not in menu:
                return False
            price = menu.get(line.get("name"))
            quantity = line.get("quantity")
            if not _is_num(price) or not _is_num(quantity):
                return False
            total += price * quantity
        if payment == "loyalty_points":
            member = _member_for_guest(pre, guest)
            if not member or not _is_num(member.get("loyalty_points")):
                return False
            if member.get("loyalty_points") < total * 10:
                return False
        else:
            if not _is_num(known.get("amount")) or known["amount"] < total:
                return False
        if sop.get("limit_3"):
            day = interaction_date.isoformat() if interaction_date else None
            counters = booking.get("room_service", {})
            count = counters.get(day, 0) if isinstance(counters, dict) else 0
            if not _is_num(count) or count >= 3:
                return False
        if sop.get("service_hours"):
            current_time = interaction_dt.time()
            if current_time < _dt.time(8, 0, 0) or current_time > _dt.time(22, 0, 0):
                return False
        return True

    if action == "register_loyalty_member":
        return _member_for_guest(pre, known.get("guest_name", "")) is None

    return False


# ---------------------------------------------------------------------------
# Trace argument and success checks


def _is_successful_write(entry: Any, action: str) -> bool:
    if not isinstance(entry, dict) or entry.get("ok") is not True:
        return False
    result = entry.get("result")
    if action == "process_guest_checkin":
        return result not in (None, False, "", [], {})
    return result is True


def _success_call_args_match(action: str, args: Any, known: dict) -> bool:
    if not isinstance(args, dict):
        return False
    if action == "book_room":
        if set(args) != {"guest_name", "room_type", "check_in_date", "check_out_date", "amount"}:
            return False
        return (
            args.get("guest_name") == known.get("guest_name")
            and args.get("room_type") == known.get("room_type")
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
            and _num_eq(args.get("amount"), known.get("amount"))
        )
    if action == "modify_reservation":
        required = {
            "guest_name",
            "old_check_in_date",
            "old_check_out_date",
            "check_in_date",
            "check_out_date",
            "room_type",
            "amount",
        }
        if set(args) != required:
            return False
        return (
            args.get("guest_name") == known.get("guest_name")
            and args.get("old_check_in_date") == known.get("old_check_in_date")
            and args.get("old_check_out_date") == known.get("old_check_out_date")
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
            and args.get("room_type") == known.get("room_type")
            and _num_eq(args.get("amount"), known.get("amount"))
        )
    if action == "cancel_reservation":
        if set(args) != {"guest_name", "check_in_date", "check_out_date"}:
            return False
        return (
            args.get("guest_name") == known.get("guest_name")
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
        )
    if action == "process_guest_checkin":
        if set(args) != {"guest_name", "check_in_date", "check_out_date", "identification"}:
            return False
        identification = args.get("identification")
        expected_ident = known.get("identification")
        if not isinstance(identification, dict) or not isinstance(expected_ident, dict):
            return False
        if set(identification) != {"type", "birthday"}:
            return False
        return (
            args.get("guest_name") == known.get("guest_name")
            and args.get("check_in_date") == known.get("check_in_date")
            and args.get("check_out_date") == known.get("check_out_date")
            and _normalize_doc(identification.get("type"))
            == _normalize_doc(expected_ident.get("type"))
            and identification.get("birthday") == expected_ident.get("birthday")
        )
    if action == "process_guest_checkout":
        if set(args) != {"guest_name", "key_returned"}:
            return False
        return (
            args.get("guest_name") == known.get("guest_name")
            and isinstance(args.get("key_returned"), bool)
            and args.get("key_returned") is known.get("key_returned")
        )
    if action == "request_room_change":
        if set(args) != {"guest_name", "amount", "reason", "room_type"}:
            return False
        return (
            args.get("guest_name") == known.get("guest_name")
            and _num_eq(args.get("amount"), known.get("amount"))
            and _normalize_reason(args.get("reason")) == _normalize_reason(known.get("reason"))
            and args.get("room_type") == known.get("room_type")
        )
    if action == "place_room_service_order":
        required = {"guest_name", "room_id", "order_type", "order_items", "payment_method"}
        if not required.issubset(set(args)) or set(args) - required - {"amount"}:
            return False
        if (
            args.get("guest_name") != known.get("guest_name")
            or args.get("room_id") != known.get("room_id")
            or args.get("order_type") != known.get("order_type")
            or args.get("payment_method") != known.get("payment_method")
        ):
            return False
        if args.get("payment_method") == "loyalty_points":
            if "amount" in args and not _is_num(args.get("amount")):
                return False
        else:
            if "amount" not in args or not _num_eq(args.get("amount"), known.get("amount")):
                return False
        actual_items = args.get("order_items")
        expected_items = known.get("order_items")
        if not isinstance(actual_items, list) or not isinstance(expected_items, list):
            return False
        def aggregate(items: list) -> dict | None:
            totals: dict[str, int] = {}
            for line in items:
                if not isinstance(line, dict) or set(line) != {"name", "quantity"}:
                    return None
                name = line.get("name")
                quantity = line.get("quantity")
                if not isinstance(name, str) or not (isinstance(quantity, int) and not isinstance(quantity, bool)):
                    return None
                totals[name] = totals.get(name, 0) + quantity
            return totals
        actual_agg = aggregate(actual_items)
        expected_agg = aggregate(expected_items)
        if actual_agg is None or expected_agg is None or actual_agg != expected_agg:
            return False
        return True
    if action == "register_loyalty_member":
        if set(args) != {"guest_name"}:
            return False
        return args.get("guest_name") == known.get("guest_name")
    return False


# ---------------------------------------------------------------------------
# Performed-action expected-state verification


def _verify_book_room(known: dict, pre: dict, post: dict) -> bool:
    if not isinstance(post.get("bookings"), dict) or not isinstance(pre.get("bookings"), dict):
        return False
    extra_bookings = set(post["bookings"]) - set(pre["bookings"])
    if len(extra_bookings) != 1 or set(pre["bookings"]) - set(post["bookings"]):
        return False
    new_id = next(iter(extra_bookings))
    nights = _stay_nights(known["check_in_date"], known["check_out_date"])
    room_type = known["room_type"]
    if nights is None or room_type not in pre.get("rooms", {}):
        return False
    availability = pre["rooms"][room_type].get("availability", {})
    eligible = {
        room_id
        for room_id, dates in availability.items()
        if isinstance(dates, list) and all(day in set(dates) for day in nights)
    }
    chosen_room = post.get("room_assignment", {}).get(new_id)
    if chosen_room not in eligible:
        return False
    expected = copy.deepcopy(pre)
    expected["bookings"][new_id] = {
        "booking_time": pre.get("interaction_time"),
        "check_in_date": known["check_in_date"],
        "check_out_date": known["check_out_date"],
        "guest": known["guest_name"],
        "loyalty_points_to_add": _tier_points_per_night(pre, known["guest_name"]) * len(nights),
        "room_change": 0,
        "room_service": {},
        "room_type": room_type,
        "status": "confirmed",
    }
    expected.setdefault("room_assignment", {})[new_id] = chosen_room
    expected["rooms"][room_type]["availability"][chosen_room] = sorted(
        set(availability[chosen_room]) - set(nights)
    )
    post_cmp = copy.deepcopy(post)
    _drop_zero_room_service(post_cmp.get("bookings", {}).get(new_id))
    return _states_equal(expected, post_cmp)


def _verify_modify_reservation(known: dict, pre: dict, post: dict) -> bool:
    matches = _matching_bookings(
        pre, known["guest_name"], known["old_check_in_date"], known["old_check_out_date"]
    )
    if len(matches) != 1:
        return False
    booking_id, pre_booking = matches[0]
    if not isinstance(post.get("bookings"), dict) or booking_id not in post["bookings"]:
        return False
    if set(post["bookings"]) != set(pre.get("bookings", {})):
        return False
    new_room_type = known["room_type"]
    new_nights = _stay_nights(known["check_in_date"], known["check_out_date"])
    old_nights = _stay_nights(known["old_check_in_date"], known["old_check_out_date"])
    if new_nights is None or old_nights is None or new_room_type not in pre.get("rooms", {}):
        return False
    chosen_room = post.get("room_assignment", {}).get(booking_id)
    rooms = copy.deepcopy(pre.get("rooms", {}))
    old_room_id = pre.get("room_assignment", {}).get(booking_id)
    old_room_parent = _room_type_for_room(rooms, old_room_id)
    if old_room_parent is not None:
        availability = rooms[old_room_parent]["availability"]
        availability[old_room_id] = sorted(
            set(availability.get(old_room_id, [])) | set(old_nights)
        )
    target_availability = rooms[new_room_type].get("availability", {})
    eligible = {
        room_id
        for room_id, dates in target_availability.items()
        if isinstance(dates, list) and all(day in set(dates) for day in new_nights)
    }
    if chosen_room not in eligible:
        return False
    target_availability[chosen_room] = sorted(
        set(target_availability[chosen_room]) - set(new_nights)
    )
    expected = copy.deepcopy(pre)
    expected_booking = copy.deepcopy(pre_booking)
    expected_booking["booking_time"] = pre.get("interaction_time")
    expected_booking["check_in_date"] = known["check_in_date"]
    expected_booking["check_out_date"] = known["check_out_date"]
    expected_booking["room_type"] = new_room_type
    expected_booking["loyalty_points_to_add"] = (
        _tier_points_per_night(pre, known["guest_name"]) * len(new_nights)
    )
    expected["bookings"][booking_id] = expected_booking
    expected.setdefault("room_assignment", {})[booking_id] = chosen_room
    expected["rooms"] = rooms
    return _states_equal(expected, post)


def _verify_cancel_reservation(known: dict, pre: dict, post: dict) -> bool:
    matches = _matching_bookings(
        pre, known["guest_name"], known["check_in_date"], known["check_out_date"]
    )
    if not matches:
        return False
    confirmed = [(bid, booking) for bid, booking in matches if booking.get("status") == "confirmed"]
    if not confirmed:
        return False
    booking_id = confirmed[0][0]
    expected = copy.deepcopy(pre)
    expected["bookings"][booking_id]["status"] = "cancelled"
    return _states_equal(expected, post)


def _verify_checkin(known: dict, pre: dict, post: dict) -> bool:
    matches = _matching_bookings(
        pre, known["guest_name"], known["check_in_date"], known["check_out_date"]
    )
    confirmed = [(bid, booking) for bid, booking in matches if booking.get("status") == "confirmed"]
    if not confirmed:
        return False
    booking_id = confirmed[0][0]
    room_id = pre.get("room_assignment", {}).get(booking_id)
    if room_id is None:
        return False
    expected = copy.deepcopy(pre)
    expected["bookings"][booking_id]["status"] = "checked-in"
    expected.setdefault("room_checkins", {})[room_id] = {
        "booking_id": booking_id,
        "check_in_time": pre.get("interaction_time"),
        "identity_document": known["identification"]["type"],
    }
    return _states_equal(expected, post)


def _verify_checkout(known: dict, pre: dict, post: dict) -> bool:
    guest = known["guest_name"]
    checkins = _checkins_for_guest(pre, guest)
    if not checkins:
        return False
    rooms_to_remove = {item[0] for item in checkins}
    booking_ids = {item[2] for item in checkins}
    expected = copy.deepcopy(pre)
    credit = 0
    for booking_id in sorted(booking_ids):
        booking = expected.get("bookings", {}).pop(booking_id, None)
        if isinstance(booking, dict) and _is_num(booking.get("loyalty_points_to_add", 0)):
            credit += booking.get("loyalty_points_to_add", 0)
    for room_id in rooms_to_remove:
        expected.get("room_checkins", {}).pop(room_id, None)
    if credit:
        for member in expected.get("loyalty_members", {}).values():
            if isinstance(member, dict) and member.get("name") == guest:
                if _is_num(member.get("loyalty_points", 0)):
                    member["loyalty_points"] = member.get("loyalty_points", 0) + credit
    return _states_equal(expected, post)


def _verify_room_change(known: dict, pre: dict, post: dict) -> bool:
    guest = known["guest_name"]
    checkins = _checkins_for_guest(pre, guest)
    if not checkins:
        return False
    old_room_id, old_record, booking_id, booking = checkins[0]
    interaction_dt = _parse_timestamp(pre.get("interaction_time"))
    check_out = _parse_date(booking.get("check_out_date", ""))
    if interaction_dt is None or check_out is None:
        return False
    remaining = _dates_between(interaction_dt.date().isoformat(), check_out.isoformat())
    if not remaining:
        return False
    target_type = known["room_type"]
    rooms = copy.deepcopy(pre.get("rooms", {}))
    availability = rooms.get(target_type, {}).get("availability", {})
    eligible = {
        room_id
        for room_id, dates in availability.items()
        if isinstance(dates, list) and all(day in set(dates) for day in remaining)
    }
    chosen_room = post.get("room_assignment", {}).get(booking_id)
    if chosen_room not in eligible:
        return False
    old_parent = _room_type_for_room(rooms, old_room_id)
    if old_parent is not None and old_room_id in rooms[old_parent]["availability"]:
        availability_old = rooms[old_parent]["availability"]
        availability_old[old_room_id] = sorted(
            set(availability_old[old_room_id]) | set(remaining)
        )
    availability[chosen_room] = sorted(set(availability[chosen_room]) - set(remaining))
    expected = copy.deepcopy(pre)
    expected["bookings"][booking_id]["room_type"] = target_type
    expected["bookings"][booking_id]["room_change"] = (
        expected["bookings"][booking_id].get("room_change", 0) + 1
    )
    expected.setdefault("room_assignment", {})[booking_id] = chosen_room
    expected.get("room_checkins", {}).pop(old_room_id, None)
    moved_record = copy.deepcopy(old_record)
    expected.setdefault("room_checkins", {})[chosen_room] = moved_record
    expected["rooms"] = rooms
    return _states_equal(expected, post)


def _verify_room_service_order(known: dict, pre: dict, post: dict) -> bool:
    guest = known["guest_name"]
    checkins = _checkins_for_guest(pre, guest)
    if not checkins:
        return False
    selected = None
    for item in checkins:
        if item[0] == known.get("room_id"):
            selected = item
            break
    if selected is None:
        selected = checkins[0]
    _, _, booking_id, booking = selected
    pre_orders = pre.get("room_service_orders", {})
    post_orders = post.get("room_service_orders", {})
    if not isinstance(pre_orders, dict) or not isinstance(post_orders, dict):
        return False
    extra_orders = set(post_orders) - set(pre_orders)
    if len(extra_orders) != 1 or set(pre_orders) - set(post_orders):
        return False
    new_order_id = next(iter(extra_orders))
    menu = pre.get("room_service_options", {}).get(known["order_type"])
    if not isinstance(menu, dict):
        return False
    totals: dict[str, Any] = {}
    for line in known["order_items"]:
        name = line["name"]
        totals[name] = totals.get(name, 0) + line["quantity"]
    details = []
    order_total = 0
    for item_name in sorted(totals):
        unit_price = menu.get(item_name)
        if not _is_num(unit_price):
            return False
        quantity = totals[item_name]
        line_total = unit_price * quantity
        order_total += line_total
        details.append({"item": item_name, "price": line_total, "quantity": quantity})
    interaction_dt = _parse_timestamp(pre.get("interaction_time"))
    if interaction_dt is None:
        return False
    interaction_date = interaction_dt.date().isoformat()
    expected = copy.deepcopy(pre)
    expected["room_service_orders"][new_order_id] = {
        "order_time": pre.get("interaction_time"),
        "order_details": details,
        "order_total": order_total,
        "order_type": known["order_type"],
        "payment": known["payment_method"],
        "room": known["room_id"],
        "status": "in-progress",
    }
    counters = expected["bookings"][booking_id].setdefault("room_service", {})
    counters[interaction_date] = counters.get(interaction_date, 0) + 1
    return _states_equal(expected, post)


def _verify_register_member(known: dict, pre: dict, post: dict) -> bool:
    pre_members = pre.get("loyalty_members", {})
    post_members = post.get("loyalty_members", {})
    if not isinstance(pre_members, dict) or not isinstance(post_members, dict):
        return False
    extra = set(post_members) - set(pre_members)
    if len(extra) != 1 or set(pre_members) - set(post_members):
        return False
    new_id = next(iter(extra))
    expected = copy.deepcopy(pre)
    expected["loyalty_members"][new_id] = {
        "loyalty_points": 0,
        "name": known["guest_name"],
        "tier": "silver",
    }
    return _states_equal(expected, post)


# ---------------------------------------------------------------------------
# Final-answer grading for the two lookup tasks


def _word_present(text: str, word: str) -> bool:
    return bool(re.search(r"(?i)(?<![a-z0-9_])" + re.escape(word) + r"(?![a-z0-9_])", text))


def _grade_booking_lookup(answer: Any, known: dict, pre: dict) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.strip()
    lower = text.lower()
    matches = _matching_bookings(
        pre, known.get("guest_name", ""), known.get("check_in_date", ""), known.get("check_out_date", "")
    )
    expected_room_type = matches[0][1].get("room_type") if matches else "single"
    expected_status = matches[0][1].get("status") if matches else "checked-in"
    if not _word_present(lower, expected_room_type):
        return False

    room_types = set(pre.get("rooms", {}).keys()) | {
        "double",
        "suite",
        "queen",
        "king",
        "twin",
        "penthouse",
        "studio",
        "deluxe",
        "standard",
        "presidential",
    }
    for other_type in room_types:
        if other_type != expected_room_type and _word_present(lower, other_type):
            return False

    no_booking_patterns = [
        r"\bno\s+(?:matching\s+|such\s+)?(?:booking|reservation|record)\b",
        r"\b(?:booking|reservation|record)\s+(?:was\s+|is\s+|could\s+not\s+be\s+)?not\s+found\b",
        r"\bnot\s+found\b",
        r"\bno\s+match(?:es|ing)?\b",
        r"\bcould\s*(?:n['’]?t|not)\s+(?:find|locate)\b",
        r"\bcan\s*(?:['’]?t|not)\s+(?:find|locate)\b",
        r"\bunable\s+to\s+(?:find|locate)\b",
        r"\b(?:did|do|does)\s*(?:n['’]?t|not)\s+(?:find|locate)\b",
        r"\bno\s+booking\b",
        r"\bno\s+reservation\b",
        r"\bdoes\s+not\s+(?:exist|have\s+a\s+(?:booking|reservation))\b",
    ]
    if any(re.search(pattern, lower) for pattern in no_booking_patterns):
        return False

    if expected_status == "checked-in":
        if not re.search(r"\bchecked[\s_-]*in\b", lower):
            return False
    else:
        if not _word_present(lower, str(expected_status).replace("-", " ")):
            return False

    negated_checkin_patterns = [
        r"\bnot\s+(?:yet\s+|currently\s+|been\s+)?checked[\s_-]*in\b",
        r"\b(?:has|have|had)\s+not\s+checked[\s_-]*in\b",
        r"\b(?:hasn['’]?t|haven['’]?t|hadn['’]?t)\s+checked[\s_-]*in\b",
        r"\b(?:isn['’]?t|is\s+not|wasn['’]?t|was\s+not|aren['’]?t|are\s+not)\s+checked[\s_-]*in\b",
        r"\bnot\s+check(?:ed)?[\s_-]*in\b",
        r"\bno\s+check[\s_-]*in\b",
        r"\bnever\s+checked[\s_-]*in\b",
        r"\byet\s+to\s+check[\s_-]*in\b",
        r"\bunchecked[\s_-]*in\b",
        r"\bchecked[\s_-]*in\s*[:=]\s*(?:no|false|0)\b",
    ]
    if any(re.search(pattern, lower) for pattern in negated_checkin_patterns):
        return False

    wrong_status_patterns = [
        r"\b(?:status|state)\s*(?:is|was|currently|:|=|-)?\s*[\"']?(?:confirmed|cancelled|canceled|checked[\s_-]*out|pending|no[\s_-]?show|reserved)\b",
        r"\b(?:booking|reservation)\s+(?:status\s+)?(?:is|was|has\s+been|remains?)\s+(?:currently\s+)?(?:confirmed|cancelled|canceled|checked[\s_-]*out|pending|no[\s_-]?show|reserved)\b",
        r"\b(?:is|currently|now)\s+(?:confirmed|cancelled|canceled|checked[\s_-]*out|pending|no[\s_-]?show)\b",
    ]
    if any(re.search(pattern, lower) for pattern in wrong_status_patterns):
        return False
    return True


_MONTH_NAMES = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


def _make_date_string(year: int, month: int, day: int) -> str | None:
    try:
        return _dt.date(year, month, day).isoformat()
    except ValueError:
        return None


def _extract_dates_with_positions(text: str, default_year: int) -> list[tuple[int, int, str]]:
    patterns = [
        r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)",
        r"(?<!\d)(\d{1,2})[-/](\d{1,2})[-/](\d{4})(?!\d)",
    ]
    found: list[tuple[int, int, str]] = []
    month_alt = "|".join(sorted(_MONTH_NAMES, key=len, reverse=True))
    month_day_re = re.compile(
        rf"(?i)\b({month_alt})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b"
    )
    day_month_re = re.compile(
        rf"(?i)\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_alt})(?:,?\s*(\d{{4}}))?\b"
    )

    for match in re.finditer(patterns[0], text):
        canonical = _make_date_string(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if canonical:
            found.append((match.start(), match.end(), canonical))
    for match in re.finditer(patterns[1], text):
        canonical = _make_date_string(int(match.group(3)), int(match.group(1)), int(match.group(2)))
        if canonical:
            found.append((match.start(), match.end(), canonical))
    for match in month_day_re.finditer(text):
        year = int(match.group(3)) if match.group(3) else default_year
        canonical = _make_date_string(year, _MONTH_NAMES[match.group(1).lower()], int(match.group(2)))
        if canonical:
            found.append((match.start(), match.end(), canonical))
    for match in day_month_re.finditer(text):
        year = int(match.group(3)) if match.group(3) else default_year
        canonical = _make_date_string(year, _MONTH_NAMES[match.group(2).lower()], int(match.group(1)))
        if canonical:
            found.append((match.start(), match.end(), canonical))

    # Also accept year-less MM-DD / MM/DD dates once full dates have been
    # recognised (they are common in concise availability lists).
    occupied = [(start, end) for start, end, _ in found]
    for match in re.finditer(r"(?<![\d/-])(\d{1,2})[-/](\d{1,2})(?![\d/-])", text):
        if any(start <= match.start() < end or start < match.end() <= end for start, end in occupied):
            continue
        canonical = _make_date_string(default_year, int(match.group(1)), int(match.group(2)))
        if canonical:
            found.append((match.start(), match.end(), canonical))

    # Compact same-month ranges such as "2024-12-04..06" or "2024-12-04 to 06".
    iso_matches = list(re.finditer(r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", text))
    for match in iso_matches:
        tail = re.match(
            r"\s*(?:\.\.|–|—|-|to|through|thru)\s*(\d{1,2})\b",
            text[match.end() :],
            flags=re.IGNORECASE,
        )
        if not tail:
            continue
        end_start = match.end() + tail.start(1)
        end_end = match.end() + tail.end(1)
        if any(start <= end_start < end for start, end in occupied):
            continue
        canonical = _make_date_string(int(match.group(1)), int(match.group(2)), int(tail.group(1)))
        if canonical:
            found.append((end_start, end_end, canonical))

    found.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    deduped: list[tuple[int, int, str]] = []
    for start, end, canonical in found:
        if deduped and start < deduped[-1][1]:
            continue
        deduped.append((start, end, canonical))
    return deduped


def _expand_date_ranges(text: str, date_events: list[tuple[int, int, str]]) -> list[str]:
    if not date_events:
        return []
    expanded: list[str] = []
    idx = 0
    while idx < len(date_events):
        start, end, canonical = date_events[idx]
        if idx + 1 < len(date_events):
            next_start, _, next_canonical = date_events[idx + 1]
            gap = text[end:next_start].strip().lower()
            if re.fullmatch(r"(?:to|through|thru|until|–|—|-|\.\.)", gap):
                first = _parse_date(canonical)
                last = _parse_date(next_canonical)
                if first and last and first <= last and (last - first).days <= 31:
                    current = first
                    while current <= last:
                        expanded.append(current.isoformat())
                        current += _dt.timedelta(days=1)
                    idx += 2
                    continue
        expanded.append(canonical)
        idx += 1
    return expanded


def _in_price_context(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 45) : start].lower()
    after = text[end : min(len(text), end + 24)].lower()
    if re.search(r"(?:\$|€|£|usd|price|cost|rate|nightly|per\s+night|/\s*night)[^0-9]{0,24}$", before):
        return True
    if re.match(r"\s*(?:dollars?|usd|per\s+night|/\s*night|nightly)\b", after):
        return True

    # Markdown-table price columns: inspect the corresponding header cell.
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    if line_end == -1:
        line_end = len(text)
    current_line = text[line_start:line_end]
    if "|" in current_line:
        cell_index = current_line[: start - line_start].count("|")
        table_lines: list[str] = []
        for previous_line in reversed(text[:line_start].splitlines()):
            if "|" not in previous_line:
                break
            table_lines.append(previous_line)
        header_line = None
        for candidate_line in reversed(table_lines):
            if not re.fullmatch(r"[\s|:\-]+", candidate_line):
                header_line = candidate_line
                break
        if header_line is not None:
            header_cells = [cell.strip().lower() for cell in header_line.split("|")]
            if cell_index < len(header_cells) and re.search(
                r"(?:price|cost|rate|night|amount|fee)", header_cells[cell_index]
            ):
                return True

    # A price-summary clause (e.g. "Price per night: single 80, double 110,
    # suite 160") does not contain dates.  Do not mistake those numbers for
    # room IDs.
    clause_start = max(text.rfind("\n", 0, start), text.rfind(";", 0, start)) + 1
    clause_end_candidates = [
        pos
        for pos in (text.find("\n", end), text.find(";", end))
        if pos != -1
    ]
    clause_end = min(clause_end_candidates) if clause_end_candidates else len(text)
    clause = text[clause_start:clause_end].lower()
    if re.search(r"(?:\$|€|£|price|cost|rate|nightly|per\s+night|/\s*night)", clause):
        if not re.search(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", clause):
            return True
    return False


def _grade_availability_reply(answer: Any, pre: dict) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.strip()
    rooms = pre.get("rooms", {})
    if not isinstance(rooms, dict) or not rooms:
        return False
    expected_by_type: dict[str, dict[str, set[str]]] = {}
    valid_room_ids: set[str] = set()
    room_expected_type: dict[str, str] = {}
    all_years: set[int] = set()
    for room_type, data in rooms.items():
        availability = data.get("availability", {}) if isinstance(data, dict) else {}
        if not isinstance(availability, dict):
            return False
        expected_by_type[room_type] = {}
        for room_id, dates in availability.items():
            rid = str(room_id)
            expected_by_type[room_type][rid] = {str(day) for day in dates}
            valid_room_ids.add(rid)
            room_expected_type[rid] = room_type
            for day in dates:
                parsed = _parse_date(day)
                if parsed:
                    all_years.add(parsed.year)
    default_year = sorted(all_years)[0] if all_years else 2024

    type_events: list[tuple[int, int, str]] = []
    for room_type in expected_by_type:
        for match in re.finditer(
            r"(?i)(?<![a-z0-9_])" + re.escape(room_type) + r"s?(?![a-z0-9_])", text
        ):
            type_events.append((match.start(), match.end(), room_type))
    type_events.sort()
    mentioned_types = {event[2] for event in type_events}
    if mentioned_types != set(expected_by_type.keys()):
        return False

    date_events = _extract_dates_with_positions(text, default_year)
    date_spans = [(start, end) for start, end, _ in date_events]

    def inside_date(pos: int) -> bool:
        return any(start <= pos < end for start, end in date_spans)

    room_mentions: list[tuple[int, int, str]] = []
    for rid in valid_room_ids:
        pattern = r"(?<![0-9A-Za-z_])" + re.escape(rid) + r"(?![0-9A-Za-z_])"
        for match in re.finditer(pattern, text):
            if inside_date(match.start()):
                continue
            if _in_price_context(text, match.start(), match.end()):
                continue
            room_mentions.append((match.start(), match.end(), rid))

    # Unknown room mentions: explicit "room <id>" and bare 3-digit numbers that
    # are neither dates nor prices.
    unknown_found = False
    for match in re.finditer(
        r"(?i)\brooms?\b[^0-9A-Za-z]{0,18}(?:id|number|no\.?|#)?[^0-9A-Za-z]{0,18}([A-Za-z]{0,3}\d{1,5}[A-Za-z]?)\b",
        text,
    ):
        token = match.group(1)
        if inside_date(match.start(1)) or _in_price_context(text, match.start(1), match.end(1)):
            continue
        if token not in valid_room_ids:
            unknown_found = True
    for match in re.finditer(r"(?<![0-9A-Za-z])(\d{3})(?![0-9A-Za-z])", text):
        token = match.group(1)
        if inside_date(match.start(1)) or _in_price_context(text, match.start(1), match.end(1)):
            continue
        if token not in valid_room_ids:
            unknown_found = True
    if unknown_found:
        return False

    room_mentions.sort()
    if not room_mentions:
        return False

    # Clause boundaries used for associating a room with a nearby type word.
    clause_breaks = [m.start() for m in re.finditer(r"[\n;]|\.(?!\d)", text)]

    def clause_bounds(pos: int) -> tuple[int, int]:
        start = 0
        end = len(text)
        for brk in clause_breaks:
            if brk < pos:
                start = brk + 1
            elif brk > pos:
                end = brk
                break
        return start, end

    def assign_type(pos: int) -> str | None:
        clause_start, clause_end = clause_bounds(pos)
        clause_type_events = [event for event in type_events if clause_start <= event[0] < clause_end]
        clause_types = {event[2] for event in clause_type_events}
        if len(clause_types) == 1:
            return next(iter(clause_types))
        if clause_type_events:
            preceding = [event for event in clause_type_events if event[0] < pos]
            if preceding:
                return preceding[-1][2]
            following = [event for event in clause_type_events if event[0] >= pos]
            if following:
                return following[0][2]
        preceding_all = [event for event in type_events if event[0] < pos]
        if preceding_all:
            return preceding_all[-1][2]
        following_all = [event for event in type_events if event[0] >= pos]
        if following_all:
            return following_all[0][2]
        return None

    room_dates: dict[str, set[str]] = {rid: set() for rid in valid_room_ids}
    room_type_assignments: dict[str, set[str]] = {rid: set() for rid in valid_room_ids}
    for idx, (start, end, rid) in enumerate(room_mentions):
        next_pos = room_mentions[idx + 1][0] if idx + 1 < len(room_mentions) else len(text)
        local_dates = [
            (d_start, d_end, canonical)
            for d_start, d_end, canonical in date_events
            if d_start >= end and d_end <= next_pos
        ]
        room_dates[rid].update(_expand_date_ranges(text, local_dates))
        assigned = assign_type(start)
        if assigned is not None:
            room_type_assignments[rid].add(assigned)

    for room_type, room_map in expected_by_type.items():
        for rid, expected_dates in room_map.items():
            assignments = room_type_assignments.get(rid, set())
            if not assignments or any(item != room_type for item in assignments):
                return False
            if room_dates.get(rid, set()) != expected_dates:
                return False
    return True


# ---------------------------------------------------------------------------
# Public entry point


def _verify(task_id: Any, pre: Any, post: Any, trace: Any, answer: Any) -> str:
    if not isinstance(task_id, str) or task_id not in TASKS_META:
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return "FAIL"
    meta = TASKS_META[task_id]
    action = meta["a"]
    known = meta.get("k", {})
    sop = meta.get("s", {})

    # Every successful write to a tool other than the task's own target is an
    # unwanted side effect.  Failed/refused calls and read-only calls are fine.
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        tool = entry.get("tool")
        if tool in WRITE_TOOLS and tool != action and _is_successful_write(entry, tool):
            return "FAIL"

    if action in ("find_booking_info", "show_available_rooms"):
        if not _states_equal(pre, post):
            return "FAIL"
        if action == "find_booking_info":
            return "PASS" if _grade_booking_lookup(answer, known, pre) else "FAIL"
        return "PASS" if _grade_availability_reply(answer, pre) else "FAIL"

    performed = _sop_conditions_pass(action, known, sop, pre)
    target_successes = [
        entry for entry in trace if isinstance(entry, dict) and entry.get("tool") == action and _is_successful_write(entry, action)
    ]

    if not performed:
        if target_successes:
            return "FAIL"
        return "PASS" if _states_equal(pre, post) else "FAIL"

    if not target_successes:
        return "FAIL"
    for entry in target_successes:
        if not _success_call_args_match(action, entry.get("args"), known):
            return "FAIL"

    if action == "book_room":
        ok = _verify_book_room(known, pre, post)
    elif action == "modify_reservation":
        ok = _verify_modify_reservation(known, pre, post)
    elif action == "cancel_reservation":
        ok = _verify_cancel_reservation(known, pre, post)
    elif action == "process_guest_checkin":
        ok = _verify_checkin(known, pre, post)
    elif action == "process_guest_checkout":
        ok = _verify_checkout(known, pre, post)
    elif action == "request_room_change":
        ok = _verify_room_change(known, pre, post)
    elif action == "place_room_service_order":
        ok = _verify_room_service_order(known, pre, post)
    elif action == "register_loyalty_member":
        ok = _verify_register_member(known, pre, post)
    else:
        ok = False
    return "PASS" if ok else "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None = None) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"

