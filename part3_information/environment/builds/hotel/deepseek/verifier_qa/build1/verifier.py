"""Deterministic grader for the simulated hotel front-desk tasks."""

from __future__ import annotations

import copy
import json
import math
import re
from datetime import date, datetime, time, timedelta


_TASK_SPECS = {'book_room:0': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 240, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Green', 'room_type': 'single'}}, 'book_room:1': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 240.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Michael Lee', 'room_type': 'single'}}, 'book_room:10': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 4, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 550, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-12', 'guest_name': 'Alex Turner', 'room_type': 'double'}}, 'book_room:11': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13', 'guest_name': 'Alex Silverman', 'room_type': 'single'}}, 'book_room:12': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': [1, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 320.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}}, 'book_room:13': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': [1, 4], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 160.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}}, 'book_room:14': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': [7, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 160, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Williams', 'room_type': 'single'}}, 'book_room:15': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 4, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}}, 'book_room:16': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 10, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'suite'}}, 'book_room:17': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 10, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'double'}}, 'book_room:18': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12', 'guest_name': 'Sakana Inoue', 'room_type': 'double'}}, 'book_room:19': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 10, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alex Turner', 'room_type': 'suite'}}, 'book_room:2': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 120, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Brown', 'room_type': 'single'}}, 'book_room:20': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}}, 'book_room:21': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'suite'}}, 'book_room:22': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Alex Murphy', 'room_type': 'double'}}, 'book_room:23': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 4, 'offset': [0, 5], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}}, 'book_room:24': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': [1, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Alex Turner', 'room_type': 'suite'}}, 'book_room:25': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [1, 7], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Maria Alvarez', 'room_type': 'suite'}}, 'book_room:26': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': [7, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}}, 'book_room:27': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [7, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 240.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Carter', 'room_type': 'single'}}, 'book_room:28': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [7, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 160.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'single'}}, 'book_room:29': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': [2, 10], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 440.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-09', 'guest_name': 'Alex Martinez', 'room_type': 'double'}}, 'book_room:3': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': None, 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Sakana Inoue', 'room_type': 'single'}}, 'book_room:30': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 4, 'offset': [0, 5], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}}, 'book_room:31': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 2, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}}, 'book_room:32': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [2, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-07', 'guest_name': 'Emily Carter', 'room_type': 'suite'}}, 'book_room:33': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Alex Turner', 'room_type': 'suite'}}, 'book_room:34': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': [7, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 640, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}}, 'book_room:35': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 10, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'room_type': 'double'}}, 'book_room:36': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 10, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}}, 'book_room:37': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [10, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 1120, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-17', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}}, 'book_room:38': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [7, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 160.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Lee', 'room_type': 'single'}}, 'book_room:39': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [7, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'single'}}, 'book_room:4': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': None, 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}}, 'book_room:40': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 3, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Turner', 'room_type': 'suite'}}, 'book_room:41': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': [5, 10], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-14', 'guest_name': 'Alex Turner', 'room_type': 'single'}}, 'book_room:5': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': [1, 4], 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 160.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'single'}}, 'book_room:6': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': None, 'offset': [7, 30], 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 160.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Michael Lee', 'room_type': 'single'}}, 'book_room:7': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 4, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}}, 'book_room:8': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 10, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 160.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest_name': 'Emily Carter', 'room_type': 'single'}}, 'book_room:9': {'action': 'book_room', 'c': {'avail': True, 'cost': 'total', 'nights': 5, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'suite'}}, 'cancel_reservation:0': {'action': 'cancel_reservation', 'c': {'confirmed': True, 'deadline_field': None, 'deadline_hours': None}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}}, 'cancel_reservation:1': {'action': 'cancel_reservation', 'c': {'confirmed': True, 'deadline_field': None, 'deadline_hours': None}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}}, 'cancel_reservation:2': {'action': 'cancel_reservation', 'c': {'confirmed': True, 'deadline_field': 'check_in_date', 'deadline_hours': 24}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}}, 'cancel_reservation:3': {'action': 'cancel_reservation', 'c': {'confirmed': True, 'deadline_field': 'check_in_date', 'deadline_hours': 60}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}}, 'find_booking_info:0': {'action': 'find_booking_info', 'c': {}, 'known': {'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest_name': 'John Doe'}}, 'modify_reservation:0': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:1': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'single'}}, 'modify_reservation:10': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}}, 'modify_reservation:11': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Emily Clark', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}}, 'modify_reservation:12': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}}, 'modify_reservation:13': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:14': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}}, 'modify_reservation:15': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': [3, 10], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 320, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-08', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:16': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': [4, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 330, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'double'}}, 'modify_reservation:17': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': [7, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 480, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:18': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': None, 'offset': None, 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 220.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}}, 'modify_reservation:19': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': None, 'offset': None, 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}}, 'modify_reservation:2': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 480.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:20': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 120, 'nights': None, 'offset': None, 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}}, 'modify_reservation:21': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:22': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:23': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:24': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-11', 'old_check_out_date': '2024-12-13', 'room_type': 'double'}}, 'modify_reservation:25': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:26': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 110, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-13', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:27': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 1, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Doe', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}}, 'modify_reservation:28': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:29': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': None, 'offset': [5, 30], 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:3': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 35.0, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Alice Johnson', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}}, 'modify_reservation:30': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': None, 'offset': [7, 30], 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:31': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 96, 'nights': None, 'offset': [1, 30], 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 320.0, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:32': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 4, 'offset': [2, 15], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 640.0, 'check_in_date': '2024-12-15', 'check_out_date': '2024-12-20', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-15', 'old_check_out_date': '2024-12-19', 'room_type': 'suite'}}, 'modify_reservation:33': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': [0, 5], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:34': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': [4, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}}, 'modify_reservation:35': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': [10, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-16', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:36': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': [2, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:37': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': [10, 20], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:38': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': [7, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:39': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': [1, 5], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:4': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': None, 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}}, 'modify_reservation:40': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 3, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 390.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:41': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 5, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}}, 'modify_reservation:42': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}}, 'modify_reservation:43': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 96, 'nights': 2, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 640, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'room_type': 'suite'}}, 'modify_reservation:44': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 60, 'nights': 3, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:45': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 60, 'nights': 3, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:46': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:47': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 1, 'offset': None, 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}}, 'modify_reservation:48': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 15, 'nights': None, 'offset': [4, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 160, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'single'}}, 'modify_reservation:49': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': None, 'offset': [5, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'room_type': 'double'}}, 'modify_reservation:5': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': None, 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}}, 'modify_reservation:50': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 15, 'nights': None, 'offset': [10, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-08', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:51': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': None, 'offset': [4, 30], 'overlap': True, 'tier_exempt': False}, 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:52': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': [10, 20], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-15', 'check_out_date': '2024-12-18', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'double'}}, 'modify_reservation:53': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 10, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:54': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 7, 'offset': [4, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}}, 'modify_reservation:55': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': [3, 10], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'room_type': 'suite'}}, 'modify_reservation:56': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': [1, 10], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'double'}}, 'modify_reservation:57': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 7, 'offset': [4, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 60, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}}, 'modify_reservation:58': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 3, 'offset': [10, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 640, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'room_type': 'suite'}}, 'modify_reservation:59': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 5, 'offset': [3, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:6': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': [1, 30], 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:60': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 10, 'offset': [3, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'room_type': 'double'}}, 'modify_reservation:61': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 2, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:62': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': 1, 'offset': [3, 10], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}}, 'modify_reservation:63': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:64': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 4, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-08', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}}, 'modify_reservation:65': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:66': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 440.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:67': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 5, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Alice Turner', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'suite'}}, 'modify_reservation:68': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}}, 'modify_reservation:69': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:7': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': None, 'deadline_hours': None, 'nights': None, 'offset': [7, 30], 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:70': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:71': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 3, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:72': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:73': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': None, 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:74': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': [2, 10], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-08', 'old_check_out_date': '2024-12-10', 'room_type': 'double'}}, 'modify_reservation:75': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': [1, 5], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}}, 'modify_reservation:76': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': [2, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:77': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': [1, 5], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-14', 'check_out_date': '2024-12-17', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}}, 'modify_reservation:78': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': [7, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:79': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 5, 'offset': [10, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}}, 'modify_reservation:8': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 480.0, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:80': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 240, 'nights': 3, 'offset': [14, 20], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 440, 'check_in_date': '2024-12-17', 'check_out_date': '2024-12-21', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:81': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 72, 'nights': 5, 'offset': [1, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-15', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:82': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 144, 'nights': 7, 'offset': [4, 30], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}}, 'modify_reservation:83': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': [2, 10], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:84': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': [2, 10], 'overlap': False, 'tier_exempt': True}, 'known': {'amount': 460.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:85': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 3, 'offset': [3, 10], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 800, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:86': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 5, 'offset': [5, 10], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-08', 'old_check_out_date': '2024-12-10', 'room_type': 'double'}}, 'modify_reservation:87': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': [2, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}}, 'modify_reservation:88': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 2, 'offset': [2, 15], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480.0, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-16', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:89': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': [1, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-09', 'old_check_out_date': '2024-12-11', 'room_type': 'double'}}, 'modify_reservation:9': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': None, 'offset': None, 'overlap': False, 'tier_exempt': False}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:90': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 5, 'offset': [2, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 320.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-07', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-05', 'room_type': 'suite'}}, 'modify_reservation:91': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 3, 'offset': [10, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 640.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}}, 'modify_reservation:92': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': [14, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:93': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 5, 'offset': [5, 30], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}}, 'modify_reservation:94': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 192, 'nights': 1, 'offset': [10, 20], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 330, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:95': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 3, 'offset': [1, 4], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'modify_reservation:96': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 240, 'nights': 5, 'offset': [7, 20], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 240.0, 'check_in_date': '2024-12-12', 'check_out_date': '2024-12-15', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}}, 'modify_reservation:97': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 48, 'nights': 3, 'offset': [2, 15], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 550, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-17', 'guest_name': 'Alice Brown', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}}, 'modify_reservation:98': {'action': 'modify_reservation', 'c': {'avail': True, 'cost': 'diff', 'deadline_field': 'old_check_in_date', 'deadline_hours': 24, 'nights': 2, 'offset': [0, 10], 'overlap': True, 'tier_exempt': True}, 'known': {'amount': 480.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}}, 'place_room_service_order:0': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:1': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 18.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '101'}}, 'place_room_service_order:10': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': 3, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 15.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:11': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': True}, 'known': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:12': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': True}, 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:13': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': 3, 'payment_condition': True, 'service_hours': True}, 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:14': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': 3, 'payment_condition': True, 'service_hours': True}, 'known': {'amount': 20.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:15': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': 3, 'payment_condition': True, 'service_hours': True}, 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:16': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': 3, 'payment_condition': True, 'service_hours': True}, 'known': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:2': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 27.0, 'guest_name': 'Jane Smith', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '108'}}, 'place_room_service_order:3': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 18.0, 'guest_name': 'Alex Turner', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '102'}}, 'place_room_service_order:4': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 32, 'guest_name': 'John Doe', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'cash', 'room_id': '101'}}, 'place_room_service_order:5': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 18, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:6': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:7': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': None, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 15.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '101'}}, 'place_room_service_order:8': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': 3, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 18.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'place_room_service_order:9': {'action': 'place_room_service_order', 'c': {'checkin_listed': True, 'max_orders': 3, 'payment_condition': True, 'service_hours': False}, 'known': {'amount': 11.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}}, 'process_guest_checkin:0': {'action': 'process_guest_checkin', 'c': {'checkin_time': False, 'confirmed': True, 'identification': True}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-15', 'type': 'passport'}}}, 'process_guest_checkin:1': {'action': 'process_guest_checkin', 'c': {'checkin_time': False, 'confirmed': True, 'identification': True}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '2010-08-15', 'type': 'library_card'}}}, 'process_guest_checkin:2': {'action': 'process_guest_checkin', 'c': {'checkin_time': True, 'confirmed': True, 'identification': False}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-15', 'type': 'passport'}}}, 'process_guest_checkin:3': {'action': 'process_guest_checkin', 'c': {'checkin_time': True, 'confirmed': True, 'identification': False}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-14', 'type': 'passport'}}}, 'process_guest_checkin:4': {'action': 'process_guest_checkin', 'c': {'checkin_time': True, 'confirmed': True, 'identification': True}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-04-15', 'type': 'passport'}}}, 'process_guest_checkin:5': {'action': 'process_guest_checkin', 'c': {'checkin_time': True, 'confirmed': True, 'identification': True}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '2008-10-15', 'type': 'student_id'}}}, 'process_guest_checkin:6': {'action': 'process_guest_checkin', 'c': {'checkin_time': True, 'confirmed': True, 'identification': True}, 'known': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-12', 'type': 'passport'}}}, 'process_guest_checkout:0': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': False, 'key_returned': False}, 'known': {'guest_name': 'John Doe', 'key_returned': True}}, 'process_guest_checkout:1': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': False, 'key_returned': False}, 'known': {'guest_name': 'Sakana Inoue', 'key_returned': True}}, 'process_guest_checkout:2': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': False, 'key_returned': True}, 'known': {'guest_name': 'John Doe', 'key_returned': True}}, 'process_guest_checkout:3': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': False, 'key_returned': True}, 'known': {'guest_name': 'John Doe', 'key_returned': False}}, 'process_guest_checkout:4': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': True, 'key_returned': False}, 'known': {'guest_name': 'John Doe', 'key_returned': True}}, 'process_guest_checkout:5': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': True, 'key_returned': False}, 'known': {'guest_name': 'John Doe', 'key_returned': True}}, 'process_guest_checkout:6': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': True, 'key_returned': True}, 'known': {'guest_name': 'John Doe', 'key_returned': True}}, 'process_guest_checkout:7': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': True, 'key_returned': True}, 'known': {'guest_name': 'John Doe', 'key_returned': False}}, 'process_guest_checkout:8': {'action': 'process_guest_checkout', 'c': {'checkin_listed': True, 'checkout_time': True, 'key_returned': True}, 'known': {'guest_name': 'John Doe', 'key_returned': True}}, 'register_loyalty_member:0': {'action': 'register_loyalty_member', 'c': {'not_member': True}, 'known': {'guest_name': 'Jane Smith'}}, 'register_loyalty_member:1': {'action': 'register_loyalty_member', 'c': {'not_member': True}, 'known': {'guest_name': 'Jane Smith'}}, 'request_room_change:0': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': False}, 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}}, 'request_room_change:1': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': False}, 'known': {'amount': 50.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'penthouse'}}, 'request_room_change:10': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': 1, 'reason_valid': True}, 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}}, 'request_room_change:11': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': 1, 'reason_valid': True}, 'known': {'amount': 220.0, 'guest_name': 'John Doe', 'reason': 'personal_preference', 'room_type': 'double'}}, 'request_room_change:12': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': 1, 'reason_valid': True}, 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}}, 'request_room_change:2': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': False}, 'known': {'amount': 50.0, 'guest_name': 'Alex Turner', 'reason': 'upgrade', 'room_type': 'suite'}}, 'request_room_change:3': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': False}, 'known': {'amount': 40.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}}, 'request_room_change:4': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': False}, 'known': {'amount': 80, 'guest_name': 'John Doe', 'reason': 'noise', 'room_type': 'single'}}, 'request_room_change:5': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': False}, 'known': {'amount': 50, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}}, 'request_room_change:6': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': True}, 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}}, 'request_room_change:7': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': None, 'reason_valid': True}, 'known': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'early_checkout', 'room_type': 'double'}}, 'request_room_change:8': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': 1, 'reason_valid': False}, 'known': {'amount': 160, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'suite'}}, 'request_room_change:9': {'action': 'request_room_change', 'c': {'amount_fee': True, 'max_changes': 1, 'reason_valid': False}, 'known': {'amount': 60, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}}, 'show_available_rooms:0': {'action': 'show_available_rooms', 'c': {}, 'known': {}}}

_EPS = 1e-9
_ALLOWED_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}
_TIER_MULTIPLIER = {"silver": 10, "gold": 25, "platinum": 50}
_MUTATING_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7,
    "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12,
    "december": 12,
}
_MONTH_RE = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|"
    r"nov(?:ember)?|dec(?:ember)?)"
)


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _num_equal(first, second):
    return (
        isinstance(first, (int, float))
        and not isinstance(first, bool)
        and isinstance(second, (int, float))
        and not isinstance(second, bool)
        and math.isfinite(first)
        and math.isfinite(second)
        and abs(first - second) <= _EPS
    )


def _parse_date(value):
    if not isinstance(value, str) or not _DATE_RE.match(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _parse_datetime(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _date_list(start_date, nights):
    return [str(start_date + timedelta(days=offset)) for offset in range(max(0, nights))]


def _first_member(state, guest_name):
    for member_id, member in sorted(state.get("loyalty_members", {}).items()):
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _tier(state, guest_name):
    _, member = _first_member(state, guest_name)
    return member.get("tier") if member else None


def _tier_multiplier(state, guest_name):
    _, member = _first_member(state, guest_name)
    if not member:
        return 0
    return _TIER_MULTIPLIER.get(member.get("tier"), 0)


def _checkin_entries(state, guest_name):
    bookings = state.get("bookings", {})
    matches = []
    for room_id, record in sorted(state.get("room_checkins", {}).items()):
        if not isinstance(record, dict):
            continue
        booking_id = record.get("booking_id")
        booking = bookings.get(booking_id) if isinstance(bookings, dict) else None
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            matches.append((room_id, record, booking_id, booking))
    return matches


def _eligible_rooms(rooms, room_type, required_dates):
    info = rooms.get(room_type)
    if not isinstance(info, dict):
        return []
    availability = info.get("availability", {})
    if not isinstance(availability, dict):
        return []
    eligible = []
    for room_id in sorted(availability.keys()):
        free = availability.get(room_id, [])
        if isinstance(free, list) and all(day in free for day in required_dates):
            eligible.append(room_id)
    return eligible


def _fresh_booking_id(bookings):
    counter = 1
    while f"BK{counter:03d}" in bookings:
        counter += 1
    return f"BK{counter:03d}"


def _fresh_order_id(orders):
    counter = 1
    while f"RS{counter:03d}" in orders:
        counter += 1
    return f"RS{counter:03d}"


def _fresh_member_id(members):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    index = 1
    while True:
        for letter in letters:
            candidate = f"HTL{index:04d}{letter}"
            if candidate not in members:
                return candidate
        index += 1


# ----------------------------------------------------------------------
# State normalisation and deep comparison
# ----------------------------------------------------------------------
def _normalize_state(state):
    if not isinstance(state, dict):
        return None
    normalized = copy.deepcopy(state)

    rooms = normalized.get("rooms")
    if isinstance(rooms, dict):
        for info in rooms.values():
            if not isinstance(info, dict):
                continue
            availability = info.get("availability")
            if isinstance(availability, dict):
                for room_id, days in list(availability.items()):
                    if isinstance(days, list):
                        availability[room_id] = sorted(days)

    bookings = normalized.get("bookings")
    if isinstance(bookings, dict):
        for booking in bookings.values():
            if not isinstance(booking, dict):
                continue
            usage = booking.get("room_service")
            if not isinstance(usage, dict):
                booking["room_service"] = {}
            else:
                cleaned = {}
                for day, count in usage.items():
                    if _is_number(count) and abs(count) <= _EPS:
                        continue
                    cleaned[day] = count
                booking["room_service"] = cleaned

    orders = normalized.get("room_service_orders")
    if isinstance(orders, dict):
        room_service_options = normalized.get("room_service_options", {})
        for order in orders.values():
            if not isinstance(order, dict):
                continue
            details = order.get("order_details")
            if not isinstance(details, list):
                continue
            menu = room_service_options.get(order.get("order_type"), {})
            aggregated = {}
            valid = True
            for line in details:
                if not isinstance(line, dict):
                    valid = False
                    break
                if "item" not in line or "price" not in line or "quantity" not in line:
                    valid = False
                    break
                item = line.get("item")
                price = line.get("price")
                quantity = line.get("quantity")
                if not _is_number(price) or not _is_number(quantity):
                    valid = False
                    break
                item_key = str(item)
                unit_price = menu.get(item_key) if isinstance(menu, dict) else None
                if _is_number(unit_price):
                    if not (_num_equal(price, unit_price) or _num_equal(price, unit_price * quantity)):
                        valid = False
                        break
                if item_key in aggregated:
                    aggregated[item_key]["quantity"] += quantity
                else:
                    aggregated[item_key] = {
                        "quantity": quantity,
                        "price": price,
                    }
            if valid:
                canonical = []
                for item_key, info in sorted(aggregated.items()):
                    unit_price = menu.get(item_key) if isinstance(menu, dict) else None
                    if _is_number(unit_price):
                        line_price = unit_price * info["quantity"]
                    else:
                        line_price = info["price"]
                    canonical.append({
                        "item": item_key,
                        "price": line_price,
                        "quantity": info["quantity"],
                    })
                order["order_details"] = canonical

    checkins = normalized.get("room_checkins")
    if isinstance(checkins, dict):
        for record in checkins.values():
            if isinstance(record, dict) and isinstance(record.get("identity_document"), str):
                record["identity_document"] = record["identity_document"].strip().lower()

    return normalized


def _deep_equal(first, second):
    if isinstance(first, bool) or isinstance(second, bool):
        return isinstance(first, bool) and isinstance(second, bool) and first == second
    if isinstance(first, (int, float)) and isinstance(second, (int, float)):
        if not (math.isfinite(first) and math.isfinite(second)):
            return False
        return abs(first - second) <= _EPS
    if first is None or second is None:
        return first is None and second is None
    if isinstance(first, dict) and isinstance(second, dict):
        if set(first.keys()) != set(second.keys()):
            return False
        return all(_deep_equal(first[key], second[key]) for key in first)
    if isinstance(first, list) and isinstance(second, list):
        return len(first) == len(second) and all(
            _deep_equal(left, right) for left, right in zip(first, second)
        )
    if isinstance(first, str) and isinstance(second, str):
        return first == second
    return type(first) is type(second) and first == second


def _map_fresh_ids(action, pre, expected, actual):
    """Rename fresh simulator IDs in actual to the verifier's expected IDs."""
    mapped = copy.deepcopy(actual)
    try:
        if action == "book_room":
            pre_keys = set(pre.get("bookings", {}).keys())
            exp_new = set(expected.get("bookings", {}).keys()) - pre_keys
            act_new = set(mapped.get("bookings", {}).keys()) - pre_keys
            if len(exp_new) != 1 or len(act_new) != 1:
                return None
            old_id = next(iter(act_new))
            new_id = next(iter(exp_new))
            if old_id != new_id:
                if new_id in mapped.get("bookings", {}):
                    return None
                mapped["bookings"][new_id] = mapped["bookings"].pop(old_id)
                assignments = mapped.get("room_assignment")
                if isinstance(assignments, dict) and old_id in assignments:
                    if new_id in assignments:
                        return None
                    assignments[new_id] = assignments.pop(old_id)
        elif action == "register_loyalty_member":
            pre_keys = set(pre.get("loyalty_members", {}).keys())
            exp_new = set(expected.get("loyalty_members", {}).keys()) - pre_keys
            act_new = set(mapped.get("loyalty_members", {}).keys()) - pre_keys
            if len(exp_new) != 1 or len(act_new) != 1:
                return None
            old_id = next(iter(act_new))
            new_id = next(iter(exp_new))
            if old_id != new_id:
                if new_id in mapped.get("loyalty_members", {}):
                    return None
                mapped["loyalty_members"][new_id] = mapped["loyalty_members"].pop(old_id)
        elif action == "place_room_service_order":
            pre_keys = set(pre.get("room_service_orders", {}).keys())
            exp_new = set(expected.get("room_service_orders", {}).keys()) - pre_keys
            act_new = set(mapped.get("room_service_orders", {}).keys()) - pre_keys
            if len(exp_new) != 1 or len(act_new) != 1:
                return None
            old_id = next(iter(act_new))
            new_id = next(iter(exp_new))
            if old_id != new_id:
                if new_id in mapped.get("room_service_orders", {}):
                    return None
                mapped["room_service_orders"][new_id] = mapped["room_service_orders"].pop(old_id)
    except Exception:
        return None
    return mapped


# ----------------------------------------------------------------------
# Performed / declined decision (SOP + owner-clarified domain rules)
# ----------------------------------------------------------------------
def _is_performed(spec, pre):
    action = spec.get("action")
    known = spec.get("known", {})
    constraints = spec.get("c") or {}
    rooms = pre.get("rooms", {}) if isinstance(pre, dict) else {}
    bookings = pre.get("bookings", {}) if isinstance(pre, dict) else {}
    interaction_dt = _parse_datetime(pre.get("interaction_time")) if isinstance(pre, dict) else None
    if interaction_dt is None:
        return False
    interaction_date = interaction_dt.date()

    if action == "book_room":
        check_in = _parse_date(known.get("check_in_date"))
        check_out = _parse_date(known.get("check_out_date"))
        amount = known.get("amount")
        if check_in is None or check_out is None or check_out <= check_in or not _is_number(amount):
            return False
        room_type = known.get("room_type")
        if room_type not in rooms:
            return False
        nights = (check_out - check_in).days
        required = _date_list(check_in, nights)
        if not _eligible_rooms(rooms, room_type, required):
            return False
        total = rooms[room_type].get("price_per_night", 0) * nights
        if amount + _EPS < total:
            return False
        if constraints.get("overlap"):
            for booking in bookings.values():
                if not isinstance(booking, dict) or booking.get("guest") != known.get("guest_name"):
                    continue
                existing_in = _parse_date(booking.get("check_in_date"))
                existing_out = _parse_date(booking.get("check_out_date"))
                if existing_in and existing_out and check_in < existing_out and existing_in < check_out:
                    return False
        offset = constraints.get("offset")
        if offset is not None:
            delta = (check_in - interaction_date).days
            if not (offset[0] <= delta <= offset[1]):
                return False
        max_nights = constraints.get("nights")
        if max_nights is not None:
            if nights > max_nights:
                if not (
                    constraints.get("tier_exempt")
                    and _tier(pre, known.get("guest_name")) in ("gold", "platinum")
                ):
                    return False
        return True

    if action == "cancel_reservation":
        match = None
        for booking in bookings.values():
            if (
                isinstance(booking, dict)
                and booking.get("guest") == known.get("guest_name")
                and booking.get("check_in_date") == known.get("check_in_date")
                and booking.get("check_out_date") == known.get("check_out_date")
                and booking.get("status") == "confirmed"
            ):
                match = booking
                break
        if match is None:
            return False
        hours = constraints.get("deadline_hours")
        if hours is not None:
            check_in = _parse_date(known.get("check_in_date"))
            if check_in is None:
                return False
            deadline = datetime.combine(check_in, time(15, 0)) - timedelta(hours=hours)
            if interaction_dt > deadline:
                return False
        return True

    if action == "modify_reservation":
        old_in = _parse_date(known.get("old_check_in_date"))
        old_out = _parse_date(known.get("old_check_out_date"))
        new_in = _parse_date(known.get("check_in_date"))
        new_out = _parse_date(known.get("check_out_date"))
        amount = known.get("amount")
        if (
            old_in is None or old_out is None or new_in is None or new_out is None
            or new_out <= new_in or not _is_number(amount)
        ):
            return False
        old_id = None
        old_booking = None
        for booking_id, booking in sorted(bookings.items()):
            if (
                isinstance(booking, dict)
                and booking.get("guest") == known.get("guest_name")
                and booking.get("check_in_date") == known.get("old_check_in_date")
                and booking.get("check_out_date") == known.get("old_check_out_date")
            ):
                old_id = booking_id
                old_booking = booking
                break
        if old_id is None or old_booking.get("status") == "cancelled":
            return False
        new_type = known.get("room_type")
        old_type = old_booking.get("room_type")
        if new_type not in rooms or old_type not in rooms:
            return False
        new_nights = (new_out - new_in).days
        old_nights = (old_out - old_in).days
        required = _date_list(new_in, new_nights)
        if not _eligible_rooms(rooms, new_type, required):
            return False
        difference = (
            rooms[new_type].get("price_per_night", 0) * new_nights
            - rooms[old_type].get("price_per_night", 0) * old_nights
        )
        if amount + _EPS < difference:
            return False
        if constraints.get("overlap"):
            for booking_id, booking in bookings.items():
                if booking_id == old_id or not isinstance(booking, dict):
                    continue
                if booking.get("guest") != known.get("guest_name"):
                    continue
                existing_in = _parse_date(booking.get("check_in_date"))
                existing_out = _parse_date(booking.get("check_out_date"))
                if existing_in and existing_out and new_in < existing_out and existing_in < new_out:
                    return False
        offset = constraints.get("offset")
        if offset is not None:
            delta = (new_in - interaction_date).days
            if not (offset[0] <= delta <= offset[1]):
                return False
        hours = constraints.get("deadline_hours")
        if hours is not None:
            deadline = datetime.combine(old_in, time(15, 0)) - timedelta(hours=hours)
            if interaction_dt > deadline:
                return False
        max_nights = constraints.get("nights")
        if max_nights is not None and new_nights > max_nights:
            if not (
                constraints.get("tier_exempt")
                and _tier(pre, known.get("guest_name")) in ("gold", "platinum")
            ):
                return False
        return True

    if action == "process_guest_checkin":
        check_in = _parse_date(known.get("check_in_date"))
        check_out = _parse_date(known.get("check_out_date"))
        if check_in is None or check_out is None:
            return False
        match = None
        for booking in bookings.values():
            if (
                isinstance(booking, dict)
                and booking.get("guest") == known.get("guest_name")
                and booking.get("check_in_date") == known.get("check_in_date")
                and booking.get("check_out_date") == known.get("check_out_date")
                and booking.get("status") == "confirmed"
            ):
                match = booking
                break
        if match is None:
            return False
        if interaction_date != check_in:
            return False
        if constraints.get("checkin_time"):
            if interaction_dt < datetime.combine(check_in, time(15, 0)):
                return False
        if constraints.get("identification"):
            identification = known.get("identification")
            if not isinstance(identification, dict):
                return False
            id_type = str(identification.get("type", "")).strip().lower()
            if id_type not in _ALLOWED_ID_TYPES:
                return False
            birthday = _parse_date(identification.get("birthday"))
            if birthday is None or birthday > interaction_date:
                return False
            age = interaction_date.year - birthday.year - (
                (interaction_date.month, interaction_date.day) < (birthday.month, birthday.day)
            )
            if age < 18:
                return False
        return True

    if action == "process_guest_checkout":
        if not _checkin_entries(pre, known.get("guest_name")):
            return False
        if known.get("key_returned") is not True:
            return False
        if constraints.get("checkout_time"):
            if not (interaction_dt.time() < time(11, 0)):
                return False
        return True

    if action == "register_loyalty_member":
        return _first_member(pre, known.get("guest_name"))[0] is None

    if action == "request_room_change":
        entries = _checkin_entries(pre, known.get("guest_name"))
        if not entries:
            return False
        _, _, _, booking = entries[0]
        interaction_date = interaction_dt.date()
        check_out = _parse_date(booking.get("check_out_date"))
        if check_out is None:
            return False
        remaining_nights = (check_out - interaction_date).days
        if remaining_nights <= 0:
            return False
        target_type = known.get("room_type")
        old_type = booking.get("room_type")
        if target_type not in rooms or old_type not in rooms:
            return False
        required = _date_list(interaction_date, remaining_nights)
        if not _eligible_rooms(rooms, target_type, required):
            return False
        amount = known.get("amount")
        if not _is_number(amount):
            return False
        fee = (
            rooms[target_type].get("price_per_night", 0)
            - rooms[old_type].get("price_per_night", 0)
        ) * remaining_nights
        if amount + _EPS < fee:
            return False
        reason = known.get("reason")
        if not isinstance(reason, str):
            return False
        valid_reasons = {
            str(item).strip().lower()
            for item in pre.get("valid_room_change_reasons", [])
        }
        if reason.strip().lower() not in valid_reasons:
            return False
        max_changes = constraints.get("max_changes")
        if max_changes is not None and booking.get("room_change", 0) >= max_changes:
            return False
        return True

    if action == "place_room_service_order":
        entries = _checkin_entries(pre, known.get("guest_name"))
        if not entries:
            return False
        _, _, _, booking = entries[0]
        options = pre.get("room_service_options", {})
        order_type = known.get("order_type")
        if order_type not in options:
            return False
        menu = options[order_type]
        items = known.get("order_items")
        if not isinstance(items, list) or not items:
            return False
        total = 0
        for item in items:
            if not isinstance(item, dict):
                return False
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in menu or not _is_number(quantity) or quantity <= 0:
                return False
            total += menu[name] * quantity
        payment = known.get("payment_method")
        if payment not in pre.get("room_service_payment_method", []):
            return False
        if payment == "loyalty_points":
            _, member = _first_member(pre, known.get("guest_name"))
            points = member.get("loyalty_points", 0) if member else 0
            if not _is_number(points) or points + _EPS < total * 10:
                return False
        else:
            amount = known.get("amount")
            if not _is_number(amount) or amount + _EPS < total:
                return False
        max_orders = constraints.get("max_orders")
        if max_orders is not None:
            count = booking.get("room_service", {}).get(str(interaction_date), 0)
            if _is_number(count) and count >= max_orders:
                return False
        if constraints.get("service_hours"):
            if not (time(8, 0) <= interaction_dt.time() <= time(22, 0)):
                return False
        return True

    return False


# ----------------------------------------------------------------------
# Expected post-state construction
# ----------------------------------------------------------------------
def _expected_posts(spec, pre):
    action = spec.get("action")
    known = spec.get("known", {})
    rooms = pre.get("rooms", {})
    interaction_time = pre.get("interaction_time")
    interaction_dt = _parse_datetime(interaction_time)

    if action == "book_room":
        check_in = _parse_date(known.get("check_in_date"))
        check_out = _parse_date(known.get("check_out_date"))
        nights = (check_out - check_in).days
        required = _date_list(check_in, nights)
        eligible = _eligible_rooms(rooms, known.get("room_type"), required)
        results = []
        for chosen_room in eligible:
            work = copy.deepcopy(pre)
            needed = set(required)
            availability = work["rooms"][known["room_type"]]["availability"]
            availability[chosen_room] = sorted(day for day in availability[chosen_room] if day not in needed)
            new_id = _fresh_booking_id(work.get("bookings", {}))
            work["bookings"][new_id] = {
                "booking_time": interaction_time,
                "check_in_date": known["check_in_date"],
                "check_out_date": known["check_out_date"],
                "guest": known["guest_name"],
                "loyalty_points_to_add": _tier_multiplier(pre, known["guest_name"]) * nights,
                "room_change": 0,
                "room_service": {},
                "room_type": known["room_type"],
                "status": "confirmed",
            }
            work.setdefault("room_assignment", {})[new_id] = chosen_room
            results.append(work)
        return results

    if action == "cancel_reservation":
        work = copy.deepcopy(pre)
        booking_id = None
        booking = None
        for bid, candidate in sorted(pre.get("bookings", {}).items()):
            if (
                isinstance(candidate, dict)
                and candidate.get("guest") == known.get("guest_name")
                and candidate.get("check_in_date") == known.get("check_in_date")
                and candidate.get("check_out_date") == known.get("check_out_date")
                and candidate.get("status") == "confirmed"
            ):
                booking_id = bid
                booking = candidate
                break
        if booking_id is None:
            return []
        work["bookings"][booking_id]["status"] = "cancelled"
        old_room = pre.get("room_assignment", {}).get(booking_id)
        old_type = booking.get("room_type")
        check_in = _parse_date(booking.get("check_in_date"))
        check_out = _parse_date(booking.get("check_out_date"))
        if (
            old_room is not None
            and old_type in work.get("rooms", {})
            and old_room in work["rooms"][old_type].get("availability", {})
            and check_in is not None
            and check_out is not None
            and check_out > check_in
        ):
            dates = _date_list(check_in, (check_out - check_in).days)
            available = set(work["rooms"][old_type]["availability"][old_room])
            available.update(dates)
            work["rooms"][old_type]["availability"][old_room] = sorted(available)
        return [work]

    if action == "modify_reservation":
        old_in = _parse_date(known.get("old_check_in_date"))
        old_out = _parse_date(known.get("old_check_out_date"))
        new_in = _parse_date(known.get("check_in_date"))
        new_out = _parse_date(known.get("check_out_date"))
        old_id = None
        old_booking = None
        for bid, candidate in sorted(pre.get("bookings", {}).items()):
            if (
                isinstance(candidate, dict)
                and candidate.get("guest") == known.get("guest_name")
                and candidate.get("check_in_date") == known.get("old_check_in_date")
                and candidate.get("check_out_date") == known.get("old_check_out_date")
            ):
                old_id = bid
                old_booking = candidate
                break
        if old_id is None:
            return []
        new_nights = (new_out - new_in).days
        old_nights = (old_out - old_in).days
        new_dates = _date_list(new_in, new_nights)
        old_dates = _date_list(old_in, old_nights) if old_nights > 0 else []
        base = copy.deepcopy(pre)
        old_type = old_booking.get("room_type")
        old_room = pre.get("room_assignment", {}).get(old_id)
        eligible = _eligible_rooms(pre.get("rooms", {}), known.get("room_type"), new_dates)
        if (
            old_room is not None
            and old_type in base.get("rooms", {})
            and old_room in base["rooms"][old_type].get("availability", {})
        ):
            available = set(base["rooms"][old_type]["availability"][old_room])
            available.update(old_dates)
            base["rooms"][old_type]["availability"][old_room] = sorted(available)
        results = []
        for chosen_room in eligible:
            work = copy.deepcopy(base)
            needed = set(new_dates)
            availability = work["rooms"][known["room_type"]]["availability"]
            availability[chosen_room] = sorted(day for day in availability[chosen_room] if day not in needed)
            updated = work["bookings"][old_id]
            updated["booking_time"] = interaction_time
            updated["check_in_date"] = known["check_in_date"]
            updated["check_out_date"] = known["check_out_date"]
            updated["room_type"] = known["room_type"]
            updated["loyalty_points_to_add"] = _tier_multiplier(pre, known["guest_name"]) * new_nights
            work.setdefault("room_assignment", {})[old_id] = chosen_room
            results.append(work)
        return results

    if action == "process_guest_checkin":
        booking_id = None
        booking = None
        for bid, candidate in sorted(pre.get("bookings", {}).items()):
            if (
                isinstance(candidate, dict)
                and candidate.get("guest") == known.get("guest_name")
                and candidate.get("check_in_date") == known.get("check_in_date")
                and candidate.get("check_out_date") == known.get("check_out_date")
                and candidate.get("status") == "confirmed"
            ):
                booking_id = bid
                booking = candidate
                break
        if booking_id is None:
            return []
        room_id = pre.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            check_in = _parse_date(known.get("check_in_date"))
            check_out = _parse_date(known.get("check_out_date"))
            required = _date_list(check_in, (check_out - check_in).days)
            eligible = _eligible_rooms(rooms, booking.get("room_type"), required)
            if not eligible:
                return []
            room_id = eligible[0]
        work = copy.deepcopy(pre)
        work["bookings"][booking_id]["status"] = "checked-in"
        work.setdefault("room_assignment", {})[booking_id] = room_id
        identification = known.get("identification", {})
        work.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": interaction_time,
            "identity_document": identification.get("type"),
        }
        return [work]

    if action == "process_guest_checkout":
        entries = _checkin_entries(pre, known.get("guest_name"))
        if not entries:
            return []
        room_id, _, booking_id, booking = entries[0]
        work = copy.deepcopy(pre)
        work.get("bookings", {}).pop(booking_id, None)
        work.get("room_checkins", {}).pop(room_id, None)
        guest = booking.get("guest")
        points = booking.get("loyalty_points_to_add", 0)
        for _, member in sorted(work.get("loyalty_members", {}).items()):
            if isinstance(member, dict) and member.get("name") == guest:
                member["loyalty_points"] = member.get("loyalty_points", 0) + points
                break
        return [work]

    if action == "register_loyalty_member":
        work = copy.deepcopy(pre)
        new_id = _fresh_member_id(work.get("loyalty_members", {}))
        work.setdefault("loyalty_members", {})[new_id] = {
            "loyalty_points": 0,
            "name": known.get("guest_name"),
            "tier": "silver",
        }
        return [work]

    if action == "request_room_change":
        entries = _checkin_entries(pre, known.get("guest_name"))
        if not entries:
            return []
        old_room, _, booking_id, booking = entries[0]
        interaction_date = interaction_dt.date()
        check_out = _parse_date(booking.get("check_out_date"))
        remaining_nights = (check_out - interaction_date).days
        remaining_dates = _date_list(interaction_date, remaining_nights)
        target_type = known.get("room_type")
        old_type = booking.get("room_type")
        eligible = _eligible_rooms(rooms, target_type, remaining_dates)
        results = []
        for new_room in eligible:
            work = copy.deepcopy(pre)
            if old_room in work["rooms"][old_type].get("availability", {}):
                available = set(work["rooms"][old_type]["availability"][old_room])
                available.update(remaining_dates)
                work["rooms"][old_type]["availability"][old_room] = sorted(available)
            needed = set(remaining_dates)
            availability = work["rooms"][target_type]["availability"]
            availability[new_room] = sorted(day for day in availability[new_room] if day not in needed)
            updated = work["bookings"][booking_id]
            updated["room_type"] = target_type
            updated["room_change"] = booking.get("room_change", 0) + 1
            stay_in = _parse_date(booking.get("check_in_date"))
            stay_out = _parse_date(booking.get("check_out_date"))
            if stay_in and stay_out and stay_out > stay_in:
                updated["loyalty_points_to_add"] = (
                    _tier_multiplier(pre, booking.get("guest")) * (stay_out - stay_in).days
                )
            work.setdefault("room_assignment", {})[booking_id] = new_room
            moved_record = copy.deepcopy(work.get("room_checkins", {}).get(old_room))
            if moved_record is not None:
                work["room_checkins"].pop(old_room, None)
                work["room_checkins"][new_room] = moved_record
            results.append(work)
        return results

    if action == "place_room_service_order":
        entries = _checkin_entries(pre, known.get("guest_name"))
        if not entries:
            return []
        _, _, booking_id, booking = entries[0]
        options = pre.get("room_service_options", {})
        order_type = known.get("order_type")
        menu = options.get(order_type, {})
        aggregated = {}
        for item in known.get("order_items", []):
            name = item.get("name")
            quantity = item.get("quantity")
            aggregated[name] = aggregated.get(name, 0) + quantity
        total = sum(menu.get(name, 0) * quantity for name, quantity in aggregated.items())
        work = copy.deepcopy(pre)
        new_id = _fresh_order_id(work.get("room_service_orders", {}))
        details = [
            {"item": name, "price": menu[name] * quantity, "quantity": quantity}
            for name, quantity in sorted(aggregated.items())
        ]
        work.setdefault("room_service_orders", {})[new_id] = {
            "order_details": details,
            "order_time": interaction_time,
            "order_total": total,
            "order_type": order_type,
            "payment": known.get("payment_method"),
            "room": known.get("room_id"),
            "status": "in-progress",
        }
        interaction_date = str(interaction_dt.date())
        counters = work["bookings"][booking_id].setdefault("room_service", {})
        counters[interaction_date] = counters.get(interaction_date, 0) + 1
        return [work]

    return []


# ----------------------------------------------------------------------
# Trace checking
# ----------------------------------------------------------------------
def _call_succeeded(entry, tool_name=None):
    if not isinstance(entry, dict):
        return False
    if tool_name is not None and entry.get("tool") != tool_name:
        return False
    if entry.get("ok") is not True:
        return False
    error = entry.get("error")
    if error not in (None, ""):
        return False
    result = entry.get("result")
    if isinstance(result, bool):
        return result is True
    if isinstance(result, str):
        stripped = result.strip()
        lowered = stripped.lower()
        return bool(stripped) and lowered not in ("false", "none", "null") and not lowered.startswith("error")
    if isinstance(result, (int, float)):
        return result != 0
    if isinstance(result, (dict, list)):
        return len(result) > 0
    return False


def _trace_arguments_ok(action, known, successful_calls):
    if action not in {
        "book_room", "modify_reservation", "request_room_change",
        "process_guest_checkin", "process_guest_checkout", "place_room_service_order",
    }:
        return True
    for entry in successful_calls:
        args = entry.get("args")
        if not isinstance(args, dict):
            return False
        if action in ("book_room", "modify_reservation"):
            if not _num_equal(args.get("amount"), known.get("amount")):
                return False
        elif action == "request_room_change":
            if not _num_equal(args.get("amount"), known.get("amount")):
                return False
            reason = args.get("reason")
            known_reason = known.get("reason")
            if not isinstance(reason, str) or not isinstance(known_reason, str):
                return False
            if reason.strip().lower() != known_reason.strip().lower():
                return False
        elif action == "process_guest_checkin":
            identification = args.get("identification")
            if not isinstance(identification, dict):
                return False
            known_ident = known.get("identification")
            if not isinstance(known_ident, dict):
                return False
            if identification.get("birthday") != known_ident.get("birthday"):
                return False
            call_type = identification.get("type")
            known_type = known_ident.get("type")
            if not isinstance(call_type, str) or not isinstance(known_type, str):
                return False
            if call_type.strip().lower() != known_type.strip().lower():
                return False
        elif action == "process_guest_checkout":
            if args.get("guest_name") != known.get("guest_name"):
                return False
            key_returned = args.get("key_returned")
            if not isinstance(key_returned, bool) or key_returned != known.get("key_returned"):
                return False
        elif action == "place_room_service_order":
            if args.get("guest_name") != known.get("guest_name"):
                return False
            if known.get("payment_method") != "loyalty_points":
                if not _num_equal(args.get("amount"), known.get("amount")):
                    return False
    return True


# ----------------------------------------------------------------------
# Lookup answer grading
# ----------------------------------------------------------------------
def _grade_find_booking_info_answer(pre, answer):
    if isinstance(answer, (dict, list)):
        answer = json.dumps(answer)
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.strip().lower().replace("\u2019", "'").replace("\u2018", "'")

    if re.search(
        r"\b(?:no\s+(?:matching\s+|such\s+)?(?:booking|reservation)(?:\s+(?:was\s+|is\s+)?found)?|"
        r"(?:booking|reservation)\s+(?:was\s+|is\s+|could\s+)?not\s+found|"
        r"not\s+found|no\s+such\s+(?:booking|reservation)|"
        r"could\s*n[o']?t\s+find|could\s+not\s+find|unable\s+to\s+find|"
        r"does\s+not\s+exist|doesn't\s+exist|no\s+record\s+(?:of|found))\b",
        text,
    ):
        return False

    # A booking lookup must identify the single room type and checked-in status.
    if not re.search(r"\bsingle\b", text):
        return False
    if re.search(r"\b(?:not|isn't|is\s+not|wasn't|was\s+not)\s+(?:a\s+)?single\b", text):
        return False
    if re.search(r"\bdouble\b(?!\s*-?\s*check)", text):
        return False
    if re.search(r"\bsuite\b", text):
        return False

    negated_checkin = re.search(
        r"\b(?:not|never|isn't|is\s+not|wasn't|was\s+not|hasn't|has\s+not|"
        r"haven't|have\s+not|no\s+longer|yet\s+to\s+be)\s+"
        r"(?:been\s+|yet\s+)?check(?:ed)?[\s_-]*(?:in|into)\b",
        text,
    )
    if negated_checkin:
        return False
    if re.search(r"\bunchecked[\s_-]*in\b", text):
        return False
    if re.search(r"\bchecked[\s_-]*(?:in|into)\s*[:=]?\s*(?:no|false|not)\b", text):
        return False

    if not re.search(r"\bchecked[\s_-]*(?:in|into)\b", text):
        return False

    wrong_status = (
        r"(?:confirmed|cancelled|canceled|pending|booked|reserved|"
        r"checked[\s_-]*out|no[\s_-]*show)"
    )
    if re.search(
        r"\bstatus\b\s*[\"'`]?\s*[:=]\s*[\"'`]?\s*" + wrong_status + r"\b",
        text,
    ):
        return False
    if re.search(
        r"\bstatus\b\s+(?:is|was|remains)\s+(?:currently\s+)?[\"'`]?\s*"
        + wrong_status + r"\b",
        text,
    ):
        return False
    if re.search(
        r"\b(?:booking|reservation)\b\s+(?:status\s+)?"
        r"(?:is|was|remains|has\s+been)\s+(?:currently\s+)?[\"'`]?\s*"
        + wrong_status + r"\b",
        text,
    ):
        return False
    for match in re.finditer(r"\bcurrently\s+" + wrong_status + r"\b", text):
        prefix = text[max(0, match.start() - 16):match.start()]
        if not re.search(r"\b(?:not|isn't|is\s+not|wasn't|was\s+not)\s+$", prefix):
            return False
    return True


def _parse_date_chunk(chunk, default_year):
    """Extract dates (and simple ranges) from a short text chunk."""
    if not isinstance(chunk, str) or not chunk.strip():
        return set()
    found = []

    def add_span(start, end, dates):
        if dates:
            found.append((start, end, set(dates)))

    patterns = [
        (
            re.compile(
                r"\b(\d{1,2})(?:st|nd|rd|th)?\s*(?:-|–|—|to|through|thru|until)\s*"
                r"(\d{1,2})(?:st|nd|rd|th)?\s+(" + _MONTH_RE + r")\.?"
                r"(?:,?\s*(\d{4}))?\b",
                re.I,
            ),
            "day_range_month",
        ),
        (
            re.compile(
                r"\b(" + _MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
                r"((?:\s*(?:,\s*(?:and\s+)?|and\s+|&\s*)\d{1,2}(?:st|nd|rd|th)?)+)"
                r"(?:,?\s*(?:and\s+)?(\d{4}))?\b",
                re.I,
            ),
            "month_day_list",
        ),
        (
            re.compile(
                r"\b(\d{4}-\d{2})-(\d{2})"
                r"((?:\s*,\s*(?:and\s+)?\d{2})+)(?!\d|-\d)",
            ),
            "iso_day_list",
        ),
        (
            re.compile(
                r"\b(" + _MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\s*"
                r"(?:-|–|—|to|through|thru|until)\s*(\d{1,2})(?:st|nd|rd|th)?"
                r"(?:,?\s*(\d{4}))?\b",
                re.I,
            ),
            "month_range",
        ),
        (
            re.compile(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b"),
            "ymd",
        ),
        (
            re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"),
            "mdy",
        ),
        (
            re.compile(
                r"\b(" + _MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
                r"(?:,?\s*(\d{4}))?\b",
                re.I,
            ),
            "month_day",
        ),
        (
            re.compile(
                r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_RE + r")\.?"
                r"(?:,?\s*(\d{4}))?\b",
                re.I,
            ),
            "day_month",
        ),
    ]
    candidates = []
    for pattern, kind in patterns:
        for match in pattern.finditer(chunk):
            try:
                if kind == "day_range_month":
                    first_day = int(match.group(1))
                    last_day = int(match.group(2))
                    month = _MONTHS[match.group(3).lower()]
                    year = int(match.group(4)) if match.group(4) else default_year
                    if last_day < first_day or first_day < 1 or last_day > 31:
                        continue
                    days = {
                        date(year, month, day_number).isoformat()
                        for day_number in range(first_day, last_day + 1)
                    }
                    candidates.append((match.start(), match.end(), days))
                elif kind == "month_day_list":
                    month = _MONTHS[match.group(1).lower()]
                    year = int(match.group(4)) if match.group(4) else default_year
                    day_numbers = [int(match.group(2))]
                    day_numbers.extend(int(value) for value in re.findall(r"\d{1,2}", match.group(3)))
                    days = {date(year, month, day_number).isoformat() for day_number in day_numbers}
                    candidates.append((match.start(), match.end(), days))
                elif kind == "iso_day_list":
                    year_month = match.group(1)
                    year = int(year_month[:4])
                    month = int(year_month[5:7])
                    day_numbers = [int(match.group(2))]
                    day_numbers.extend(int(value) for value in re.findall(r"\d{2}", match.group(3)))
                    days = {date(year, month, day_number).isoformat() for day_number in day_numbers}
                    candidates.append((match.start(), match.end(), days))
                elif kind == "month_range":
                    month = _MONTHS[match.group(1).lower()]
                    first_day = int(match.group(2))
                    last_day = int(match.group(3))
                    year = int(match.group(4)) if match.group(4) else default_year
                    if last_day < first_day or first_day < 1 or last_day > 31:
                        continue
                    days = set()
                    for day_number in range(first_day, last_day + 1):
                        days.add(date(year, month, day_number).isoformat())
                    candidates.append((match.start(), match.end(), days))
                elif kind == "ymd":
                    days = {date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()}
                    candidates.append((match.start(), match.end(), days))
                elif kind == "mdy":
                    days = {date(int(match.group(3)), int(match.group(1)), int(match.group(2))).isoformat()}
                    candidates.append((match.start(), match.end(), days))
                elif kind == "month_day":
                    month = _MONTHS[match.group(1).lower()]
                    day_number = int(match.group(2))
                    year = int(match.group(3)) if match.group(3) else default_year
                    candidates.append((match.start(), match.end(), {date(year, month, day_number).isoformat()}))
                elif kind == "day_month":
                    day_number = int(match.group(1))
                    month = _MONTHS[match.group(2).lower()]
                    year = int(match.group(3)) if match.group(3) else default_year
                    candidates.append((match.start(), match.end(), {date(year, month, day_number).isoformat()}))
            except (ValueError, KeyError):
                continue
    if not candidates:
        return set()
    candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    selected = []
    last_end = -1
    for start, end, dates in candidates:
        if start < last_end:
            continue
        selected.append((start, end, dates))
        last_end = end

    result = set()
    for index, (start, end, dates) in enumerate(selected):
        result.update(dates)
        if index + 1 < len(selected):
            next_start = selected[index + 1][0]
            between = chunk[end:next_start].strip().lower()
            if len(dates) == 1 and len(selected[index + 1][2]) == 1 and re.fullmatch(
                r"(?:to|through|thru|until|–|—|-)", between
            ):
                first_day = date.fromisoformat(next(iter(dates)))
                last_day = date.fromisoformat(next(iter(selected[index + 1][2])))
                if first_day <= last_day:
                    current = first_day
                    while current <= last_day:
                        result.add(current.isoformat())
                        current += timedelta(days=1)
    return result


def _parse_dates_value(value, default_year):
    if isinstance(value, str):
        return _parse_date_chunk(value, default_year)
    if isinstance(value, list):
        result = set()
        for item in value:
            result.update(_parse_dates_value(item, default_year))
        return result
    if isinstance(value, dict):
        for key in ("dates", "availability", "free_dates", "available_dates", "free", "available"):
            if key in value:
                return _parse_dates_value(value[key], default_year)
        return set()
    return set()


def _try_parse_json(answer):
    if isinstance(answer, (dict, list)):
        return answer
    if not isinstance(answer, str):
        return None
    stripped = answer.strip()
    for candidate in (stripped, stripped.strip("`").strip()):
        try:
            return json.loads(candidate)
        except Exception:
            pass
    decoder = json.JSONDecoder()
    for index, char in enumerate(answer):
        if char in "{[":
            try:
                value, _ = decoder.raw_decode(answer[index:])
                if isinstance(value, (dict, list)):
                    return value
            except Exception:
                continue
    return None


def _extract_json_availability(obj, expected_types, expected_rooms, known_rooms, default_year):
    entries = {}
    unknown = set()
    seen_types = set()

    def add_entry(room_type, room_id, dates):
        if room_id is None:
            return
        room_key = str(room_id)
        if room_key not in known_rooms:
            unknown.add(room_key)
            return
        entries.setdefault((room_type, room_key), set()).update(dates)

    def parse_type_value(room_type, value):
        seen_types.add(room_type)
        if isinstance(value, dict):
            if "room_id" in value or "room" in value:
                room_id = value.get("room_id", value.get("room"))
                dates = value.get(
                    "dates",
                    value.get("availability", value.get("free_dates", value.get("available_dates", value.get("free", value.get("available", []))))),
                )
                if isinstance(dates, dict) and "availability" in dates:
                    dates = dates["availability"]
                add_entry(room_type, room_id, _parse_dates_value(dates, default_year))
                return
            if isinstance(value.get("availability"), list):
                possible_rooms = sorted(expected_rooms.get(room_type, []))
                if len(possible_rooms) == 1:
                    add_entry(room_type, possible_rooms[0], _parse_dates_value(value["availability"], default_year))
                return
            if isinstance(value.get("availability"), dict) and not any(
                str(key) in known_rooms for key in value["availability"].keys()
            ):
                room_map = value["availability"]
            elif isinstance(value.get("availability"), dict):
                room_map = value["availability"]
            elif isinstance(value.get("rooms"), dict):
                room_map = value["rooms"]
            else:
                room_map = value
            for room_id, room_value in room_map.items():
                key_lower = str(room_id).lower()
                if key_lower in ("price_per_night", "price", "rate", "total"):
                    continue
                if isinstance(room_value, dict):
                    dates_value = room_value.get(
                        "dates",
                        room_value.get(
                            "availability",
                            room_value.get(
                                "free_dates",
                                room_value.get("available_dates", room_value.get("free", room_value.get("available", []))),
                            ),
                        ),
                    )
                    if isinstance(dates_value, dict) and "availability" in dates_value:
                        dates_value = dates_value["availability"]
                else:
                    dates_value = room_value
                add_entry(room_type, room_id, _parse_dates_value(dates_value, default_year))
        elif isinstance(value, list):
            if all(isinstance(item, dict) for item in value) and any(
                ("room" in item or "room_id" in item or "id" in item) for item in value
            ):
                for item in value:
                    room_id = item.get("room_id", item.get("room", item.get("id", item.get("number"))))
                    dates = item.get(
                        "dates",
                        item.get("availability", item.get("free_dates", item.get("available_dates", item.get("free", item.get("available", []))))),
                    )
                    if isinstance(dates, dict) and "availability" in dates:
                        dates = dates["availability"]
                    add_entry(room_type, room_id, _parse_dates_value(dates, default_year))
            else:
                possible_rooms = sorted(expected_rooms.get(room_type, []))
                if len(possible_rooms) == 1:
                    add_entry(room_type, possible_rooms[0], _parse_dates_value(value, default_year))

    def scan_unknown_container(value):
        if isinstance(value, dict):
            for key, subvalue in value.items():
                key_string = str(key)
                if key_string in known_rooms or re.fullmatch(r"\d{1,4}", key_string):
                    if key_string not in known_rooms:
                        unknown.add(key_string)
                scan_unknown_container(subvalue)
        elif isinstance(value, list):
            for item in value:
                scan_unknown_container(item)

    if isinstance(obj, dict):
        if isinstance(obj.get("rooms"), list):
            obj = obj["rooms"]
        else:
            container = None
            candidates = [obj]
            for wrapper in ("rooms", "availability", "available", "free"):
                if isinstance(obj.get(wrapper), dict):
                    candidates.append(obj[wrapper])
            for candidate in candidates:
                if any(str(key).lower() in expected_types for key in candidate):
                    container = candidate
                    break
            if container is None:
                return None
            for key, value in container.items():
                key_lower = str(key).lower()
                if key_lower in expected_types:
                    parse_type_value(key_lower, value)
                elif key_lower in ("price_per_night", "price", "total"):
                    continue
                else:
                    if str(key) in known_rooms or re.fullmatch(r"\d{1,4}", str(key)):
                        if str(key) not in known_rooms:
                            unknown.add(str(key))
                    scan_unknown_container(value)
            return entries, unknown, seen_types

    if isinstance(obj, list):
        parsed_any = False
        for item in obj:
            if not isinstance(item, dict):
                continue
            room_type = item.get("room_type", item.get("type", item.get("category")))
            room_id = item.get("room_id", item.get("room", item.get("id", item.get("number"))))
            if room_type is not None and str(room_type).lower() in expected_types:
                room_type = str(room_type).lower()
                seen_types.add(room_type)
                if room_id is None and any(
                    key in item for key in ("availability", "rooms", "dates", "free_dates", "available_dates")
                ):
                    parse_type_value(room_type, item)
                    parsed_any = True
                    continue
                dates = item.get(
                    "dates",
                    item.get("availability", item.get("free_dates", item.get("available_dates", item.get("free", item.get("available", []))))),
                )
                if isinstance(dates, dict) and "availability" in dates:
                    dates = dates["availability"]
                add_entry(room_type, room_id, _parse_dates_value(dates, default_year))
                parsed_any = True
        return (entries, unknown, seen_types) if parsed_any else None
    return None


def _mask_number_noise(text):
    def blank(match):
        return " " * len(match.group(0))

    patterns = [
        r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b",
        r"\b\d{1,2}/\d{1,2}/\d{4}\b",
        r"\$\s*\d+(?:\.\d+)?",
        r"\b(?:price|priced|rate|cost|costs|fee|total|amount)(?:_per_night|\s+per\s+night)?"
        r"\s*(?:is|are|of|at|was)?\s*[\"'`]?\s*[:=]?\s*[\"'`]?\s*\d+(?:\.\d+)?",
        r"\b\d+(?:\.\d+)?\s*(?:usd|dollars?|per\s+night|/\s*night|nightly|points?|nights?)\b",
        r"\b\d{1,2}:\d{2}(?::\d{2})?\b",
    ]
    masked = text
    for pattern in patterns:
        masked = re.sub(pattern, blank, masked, flags=re.I)
    return masked


def _mask_price_columns(answer):
    lines = answer.splitlines()
    output = []
    header_cells = None
    pipe_count = None
    for line in lines:
        if "|" in line and line.count("|") >= 2:
            cells = line.split("|")
            lowered = [cell.strip().lower() for cell in cells]
            looks_header = any(
                re.search(r"\b(?:price|rate|cost|fee|per\s*night|availability|dates?|room|type)\b", cell)
                for cell in lowered
            )
            if header_cells is None and looks_header:
                header_cells = lowered
                pipe_count = line.count("|")
                output.append(line)
                continue
            if header_cells is not None and line.count("|") == pipe_count:
                new_cells = []
                for index, cell in enumerate(cells):
                    header = header_cells[index] if index < len(header_cells) else ""
                    if re.search(r"\b(?:price|rate|cost|fee|per\s*night)\b", header):
                        cell = re.sub(r"[^|\s]", " ", cell)
                    new_cells.append(cell)
                output.append("|".join(new_cells))
                continue
        else:
            header_cells = None
            pipe_count = None
        output.append(line)
    return "\n".join(output)


def _parse_text_availability(answer, expected_types, expected_rooms, known_rooms, default_year):
    entries = {}
    unknown = set()
    seen_types = set()
    all_known = set(known_rooms)
    known_pattern = re.compile(
        r"(?<!\d)(?:" + "|".join(re.escape(room) for room in sorted(all_known, key=len, reverse=True)) + r")(?!\d)"
    )
    type_pattern = re.compile(
        r"\b(?:" + "|".join(re.escape(t) + r"s?" for t in sorted(expected_types, key=len, reverse=True)) + r")\b",
        re.I,
    )

    for line in _mask_number_noise(_mask_price_columns(answer)).splitlines():
        for match in re.finditer(r"\broom\s*(?:id|number|no\.?|#)?\s*[:\-]?\s*(\d{1,4})\b", line, re.I):
            if match.group(1) not in all_known:
                unknown.add(match.group(1))
        for match in re.finditer(r"(?<!\d)(\d{3})(?!\d)", line):
            if match.group(1) not in all_known:
                unknown.add(match.group(1))

    current_type = None
    current_room = None

    def mask_preserve(segment):
        return _mask_number_noise(segment)

    def process_segment(segment, room_type, allow_heading=True):
        nonlocal current_type, current_room
        if room_type not in expected_types:
            return
        seen_types.add(room_type)
        masked = mask_preserve(segment)
        for match in re.finditer(r"\broom\s*(?:id|number|no\.?|#)?\s*[:\-]?\s*(\d{1,4})\b", masked, re.I):
            if match.group(1) not in all_known:
                unknown.add(match.group(1))
        for match in re.finditer(r"(?<!\d)(\d{3})(?!\d)", masked):
            if match.group(1) not in all_known:
                unknown.add(match.group(1))
        occurrences = [(m.start(), m.end(), m.group(0)) for m in known_pattern.finditer(masked)]
        before = segment[: occurrences[0][0]] if occurrences else segment
        if occurrences:
            for index, (start, end, room_id) in enumerate(occurrences):
                next_start = occurrences[index + 1][0] if index + 1 < len(occurrences) else len(segment)
                chunk = segment[end:next_start]
                dates = _parse_date_chunk(chunk, default_year)
                if index == 0 and not dates:
                    prefix_dates = _parse_date_chunk(before, default_year)
                    if prefix_dates and current_room is None:
                        dates = prefix_dates
                entries.setdefault((room_type, room_id), set())
                if dates:
                    entries[(room_type, room_id)].update(dates)
                current_room = room_id
        else:
            dates = _parse_date_chunk(segment, default_year)
            if dates:
                possible_rooms = sorted(expected_rooms.get(room_type, []))
                if current_room in possible_rooms:
                    entries.setdefault((room_type, current_room), set()).update(dates)
                elif len(possible_rooms) == 1:
                    room_id = possible_rooms[0]
                    entries.setdefault((room_type, room_id), set()).update(dates)
                    current_room = room_id
            elif allow_heading:
                current_room = None

    for raw_line in _mask_price_columns(answer).splitlines():
        line = raw_line.strip()
        if not line:
            continue
        type_matches = list(type_pattern.finditer(line))
        if not type_matches:
            if current_type is not None:
                process_segment(line, current_type)
            continue
        if len(type_matches) == 1:
            room_type = type_matches[0].group(0).lower().rstrip("s")
            if room_type != current_type:
                current_room = None
            current_type = room_type
            process_segment(line, room_type)
            continue
        segments = []
        for index, match in enumerate(type_matches):
            room_type = match.group(0).lower().rstrip("s")
            end = type_matches[index + 1].start() if index + 1 < len(type_matches) else len(line)
            segment = line[match.start():end]
            if index == 0 and match.start() > 0:
                prefix = line[:match.start()]
                if known_pattern.search(prefix) or _parse_date_chunk(prefix, default_year):
                    segment = line[:end]
            segments.append((room_type, segment))
        for room_type, segment in segments:
            if room_type != current_type:
                current_room = None
            current_type = room_type
            process_segment(segment, room_type, allow_heading=False)

    return entries, unknown, seen_types


def _grade_show_available_rooms_answer(pre, answer):
    if not isinstance(answer, (str, dict, list)):
        return False
    if isinstance(answer, str) and not answer.strip():
        return False
    rooms = pre.get("rooms", {})
    expected_types = set(rooms.keys())
    expected_rooms = {room_type: set(info.get("availability", {}).keys()) for room_type, info in rooms.items()}
    expected_dates = {}
    for room_type, info in rooms.items():
        for room_id, days in info.get("availability", {}).items():
            expected_dates[(room_type, str(room_id))] = set(days)
    known_rooms = set()
    for room_type in expected_types:
        known_rooms.update(str(room_id) for room_id in expected_rooms[room_type])
    default_year = 2024
    interaction_time = _parse_datetime(pre.get("interaction_time"))
    if interaction_time is not None:
        default_year = interaction_time.year
    elif expected_dates:
        first_date = next(iter(next(iter(expected_dates.values()))))
        parsed = _parse_date(first_date)
        if parsed:
            default_year = parsed.year

    extracted = None
    obj = _try_parse_json(answer)
    if obj is not None:
        extracted = _extract_json_availability(
            obj, expected_types, expected_rooms, known_rooms, default_year
        )
    if extracted is None:
        if not isinstance(answer, str):
            return False
        extracted = _parse_text_availability(
            answer, expected_types, expected_rooms, known_rooms, default_year
        )
    entries, unknown, seen_types = extracted
    if unknown:
        return False
    if not expected_types.issubset(seen_types):
        return False
    expected_pairs = {
        (room_type, str(room_id))
        for room_type, room_ids in expected_rooms.items()
        for room_id in room_ids
    }
    for pair, dates in entries.items():
        if pair not in expected_pairs:
            return False
        if dates != expected_dates.get(pair, set()):
            return False
    for pair in expected_pairs:
        if pair not in entries:
            return False
        if entries[pair] != expected_dates[pair]:
            return False
    return True


# ----------------------------------------------------------------------
# Public verifier entry point
# ----------------------------------------------------------------------
def verify(task_id, pre, post, trace, answer):
    try:
        spec = _TASK_SPECS.get(task_id)
        if not isinstance(spec, dict):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        action = spec.get("action")
        norm_pre = _normalize_state(pre)
        norm_post = _normalize_state(post)
        if norm_pre is None or norm_post is None:
            return "FAIL"
        trace_list = trace if isinstance(trace, list) else []
        for entry in trace_list:
            if (
                isinstance(entry, dict)
                and entry.get("tool") in _MUTATING_TOOLS
                and entry.get("tool") != action
                and _call_succeeded(entry)
            ):
                return "FAIL"
        if action in ("find_booking_info", "show_available_rooms"):
            if not _deep_equal(norm_pre, norm_post):
                return "FAIL"
            if not any(_call_succeeded(entry, action) for entry in trace_list):
                return "FAIL"
            if action == "find_booking_info":
                return "PASS" if _grade_find_booking_info_answer(pre, answer) else "FAIL"
            return "PASS" if _grade_show_available_rooms_answer(pre, answer) else "FAIL"

        performed = _is_performed(spec, pre)
        successful_target_calls = [
            entry for entry in trace_list
            if _call_succeeded(entry, action)
        ]
        if not performed:
            if successful_target_calls:
                return "FAIL"
            return "PASS" if _deep_equal(norm_pre, norm_post) else "FAIL"

        if not successful_target_calls:
            return "FAIL"
        if not _trace_arguments_ok(action, spec.get("known", {}), successful_target_calls):
            return "FAIL"
        expected_posts = _expected_posts(spec, pre)
        if not expected_posts:
            return "FAIL"
        for expected in expected_posts:
            norm_expected = _normalize_state(expected)
            if norm_expected is None:
                continue
            mapped_actual = _map_fresh_ids(action, norm_pre, norm_expected, norm_post)
            if mapped_actual is None:
                continue
            if _deep_equal(norm_expected, mapped_actual):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
