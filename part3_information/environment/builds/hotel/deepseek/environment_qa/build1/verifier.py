"""Grader for the hotel front-desk evaluation environment.

The verifier is intentionally self-contained: it receives the pre-state,
post-state and call trace from the harness and embeds the task metadata needed
to reconstruct the exact expected outcome.  It never raises.
"""

from __future__ import annotations

import copy
import datetime as _dt
import re
from typing import Any

# === EMBEDDED TASK DATA =====================================================
TASK_INFO = {
    'book_room:0': {'info': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, 'performed': True},
    'book_room:1': {'info': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'performed': False},
    'book_room:2': {'info': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'performed': False},
    'book_room:3': {'info': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'performed': True},
    'book_room:4': {'info': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'performed': False},
    'book_room:5': {'info': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'performed': True},
    'book_room:6': {'info': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'performed': False},
    'book_room:7': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'performed': True},
    'book_room:8': {'info': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, 'performed': True},
    'book_room:9': {'info': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'performed': True},
    'book_room:10': {'info': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, 'performed': False},
    'book_room:11': {'info': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, 'performed': False},
    'book_room:12': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'performed': True},
    'book_room:13': {'info': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'performed': False},
    'book_room:14': {'info': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'performed': False},
    'book_room:15': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'performed': True},
    'book_room:16': {'info': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'performed': True},
    'book_room:17': {'info': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, 'performed': True},
    'book_room:18': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, 'performed': False},
    'book_room:19': {'info': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'performed': False},
    'book_room:20': {'info': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'performed': False},
    'book_room:21': {'info': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, 'performed': False},
    'book_room:22': {'info': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, 'performed': False},
    'book_room:23': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'performed': True},
    'book_room:24': {'info': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'performed': True},
    'book_room:25': {'info': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'performed': True},
    'book_room:26': {'info': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, 'performed': False},
    'book_room:27': {'info': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'performed': False},
    'book_room:28': {'info': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, 'performed': False},
    'book_room:29': {'info': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, 'performed': False},
    'book_room:30': {'info': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, 'performed': False},
    'book_room:31': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'performed': True},
    'book_room:32': {'info': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, 'performed': True},
    'book_room:33': {'info': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, 'performed': True},
    'book_room:34': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, 'performed': False},
    'book_room:35': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'performed': False},
    'book_room:36': {'info': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, 'performed': False},
    'book_room:37': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, 'performed': False},
    'book_room:38': {'info': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, 'performed': False},
    'book_room:39': {'info': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, 'performed': False},
    'book_room:40': {'info': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, 'performed': False},
    'book_room:41': {'info': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, 'performed': False},
    'cancel_reservation:0': {'info': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'performed': True},
    'cancel_reservation:1': {'info': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'performed': False},
    'cancel_reservation:2': {'info': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'performed': True},
    'cancel_reservation:3': {'info': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, 'performed': False},
    'find_booking_info:0': {'info': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, 'performed': False},
    'modify_reservation:0': {'info': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:1': {'info': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:2': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:3': {'info': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': False},
    'modify_reservation:4': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'performed': True},
    'modify_reservation:5': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, 'performed': False},
    'modify_reservation:6': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:7': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:8': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:9': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:10': {'info': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:11': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': True},
    'modify_reservation:12': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': True},
    'modify_reservation:13': {'info': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:14': {'info': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:15': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:16': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, 'performed': False},
    'modify_reservation:17': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:18': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'performed': True},
    'modify_reservation:19': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, 'performed': False},
    'modify_reservation:20': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'performed': False},
    'modify_reservation:21': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:22': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:23': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:24': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, 'performed': False},
    'modify_reservation:25': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:26': {'info': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:27': {'info': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, 'performed': False},
    'modify_reservation:28': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:29': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:30': {'info': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:31': {'info': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:32': {'info': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, 'performed': True},
    'modify_reservation:33': {'info': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:34': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': True},
    'modify_reservation:35': {'info': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:36': {'info': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:37': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:38': {'info': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:39': {'info': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:40': {'info': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:41': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': True},
    'modify_reservation:42': {'info': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:43': {'info': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:44': {'info': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:45': {'info': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:46': {'info': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:47': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': False},
    'modify_reservation:48': {'info': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:49': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, 'performed': False},
    'modify_reservation:50': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:51': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:52': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:53': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:54': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': True},
    'modify_reservation:55': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:56': {'info': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'performed': False},
    'modify_reservation:57': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'performed': False},
    'modify_reservation:58': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, 'performed': False},
    'modify_reservation:59': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:60': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, 'performed': False},
    'modify_reservation:61': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, 'performed': False},
    'modify_reservation:62': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, 'performed': False},
    'modify_reservation:63': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:64': {'info': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, 'performed': True},
    'modify_reservation:65': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:66': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:67': {'info': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, 'performed': False},
    'modify_reservation:68': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, 'performed': False},
    'modify_reservation:69': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:70': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:71': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:72': {'info': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:73': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:74': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, 'performed': True},
    'modify_reservation:75': {'info': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': True},
    'modify_reservation:76': {'info': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:77': {'info': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:78': {'info': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:79': {'info': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': False},
    'modify_reservation:80': {'info': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:81': {'info': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:82': {'info': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': False},
    'modify_reservation:83': {'info': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:84': {'info': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:85': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': True},
    'modify_reservation:86': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, 'performed': True},
    'modify_reservation:87': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, 'performed': True},
    'modify_reservation:88': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:89': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, 'performed': False},
    'modify_reservation:90': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:91': {'info': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:92': {'info': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:93': {'info': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, 'performed': False},
    'modify_reservation:94': {'info': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:95': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'modify_reservation:96': {'info': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:97': {'info': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, 'performed': False},
    'modify_reservation:98': {'info': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, 'performed': False},
    'place_room_service_order:0': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': True},
    'place_room_service_order:1': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'performed': True},
    'place_room_service_order:2': {'info': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, 'performed': False},
    'place_room_service_order:3': {'info': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, 'performed': False},
    'place_room_service_order:4': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, 'performed': False},
    'place_room_service_order:5': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, 'performed': False},
    'place_room_service_order:6': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': False},
    'place_room_service_order:7': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, 'performed': False},
    'place_room_service_order:8': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': True},
    'place_room_service_order:9': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': True},
    'place_room_service_order:10': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': False},
    'place_room_service_order:11': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': True},
    'place_room_service_order:12': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': False},
    'place_room_service_order:13': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': True},
    'place_room_service_order:14': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': True},
    'place_room_service_order:15': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': False},
    'place_room_service_order:16': {'info': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, 'performed': False},
    'process_guest_checkin:0': {'info': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'performed': False},
    'process_guest_checkin:1': {'info': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'performed': False},
    'process_guest_checkin:2': {'info': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, 'performed': True},
    'process_guest_checkin:3': {'info': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, 'performed': False},
    'process_guest_checkin:4': {'info': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'performed': True},
    'process_guest_checkin:5': {'info': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'performed': False},
    'process_guest_checkin:6': {'info': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, 'performed': False},
    'process_guest_checkout:0': {'info': {'key_returned': True, 'guest_name': 'John Doe'}, 'performed': True},
    'process_guest_checkout:1': {'info': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 'performed': False},
    'process_guest_checkout:2': {'info': {'key_returned': True, 'guest_name': 'John Doe'}, 'performed': True},
    'process_guest_checkout:3': {'info': {'key_returned': False, 'guest_name': 'John Doe'}, 'performed': False},
    'process_guest_checkout:4': {'info': {'key_returned': True, 'guest_name': 'John Doe'}, 'performed': True},
    'process_guest_checkout:5': {'info': {'key_returned': True, 'guest_name': 'John Doe'}, 'performed': False},
    'process_guest_checkout:6': {'info': {'key_returned': True, 'guest_name': 'John Doe'}, 'performed': True},
    'process_guest_checkout:7': {'info': {'key_returned': False, 'guest_name': 'John Doe'}, 'performed': False},
    'process_guest_checkout:8': {'info': {'key_returned': True, 'guest_name': 'John Doe'}, 'performed': False},
    'register_loyalty_member:0': {'info': {'guest_name': 'Jane Smith'}, 'performed': True},
    'register_loyalty_member:1': {'info': {'guest_name': 'Jane Smith'}, 'performed': False},
    'request_room_change:0': {'info': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'performed': True},
    'request_room_change:1': {'info': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'performed': False},
    'request_room_change:2': {'info': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, 'performed': False},
    'request_room_change:3': {'info': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'performed': False},
    'request_room_change:4': {'info': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, 'performed': False},
    'request_room_change:5': {'info': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'performed': False},
    'request_room_change:6': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'performed': True},
    'request_room_change:7': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, 'performed': False},
    'request_room_change:8': {'info': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'performed': True},
    'request_room_change:9': {'info': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, 'performed': False},
    'request_room_change:10': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'performed': True},
    'request_room_change:11': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, 'performed': False},
    'request_room_change:12': {'info': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, 'performed': False},
    'show_available_rooms:0': {'info': {}, 'performed': False},
}

TASK_FILES = {
    'book_room:0': 'state_000.json',
    'book_room:1': 'state_001.json',
    'book_room:2': 'state_000.json',
    'book_room:3': 'state_002.json',
    'book_room:4': 'state_003.json',
    'book_room:5': 'state_000.json',
    'book_room:6': 'state_002.json',
    'book_room:7': 'state_000.json',
    'book_room:8': 'state_000.json',
    'book_room:9': 'state_004.json',
    'book_room:10': 'state_005.json',
    'book_room:11': 'state_006.json',
    'book_room:12': 'state_000.json',
    'book_room:13': 'state_000.json',
    'book_room:14': 'state_002.json',
    'book_room:15': 'state_000.json',
    'book_room:16': 'state_000.json',
    'book_room:17': 'state_007.json',
    'book_room:18': 'state_008.json',
    'book_room:19': 'state_009.json',
    'book_room:20': 'state_010.json',
    'book_room:21': 'state_000.json',
    'book_room:22': 'state_011.json',
    'book_room:23': 'state_000.json',
    'book_room:24': 'state_002.json',
    'book_room:25': 'state_012.json',
    'book_room:26': 'state_013.json',
    'book_room:27': 'state_000.json',
    'book_room:28': 'state_014.json',
    'book_room:29': 'state_015.json',
    'book_room:30': 'state_016.json',
    'book_room:31': 'state_000.json',
    'book_room:32': 'state_017.json',
    'book_room:33': 'state_018.json',
    'book_room:34': 'state_019.json',
    'book_room:35': 'state_000.json',
    'book_room:36': 'state_020.json',
    'book_room:37': 'state_021.json',
    'book_room:38': 'state_022.json',
    'book_room:39': 'state_023.json',
    'book_room:40': 'state_000.json',
    'book_room:41': 'state_024.json',
    'cancel_reservation:0': 'state_000.json',
    'cancel_reservation:1': 'state_025.json',
    'cancel_reservation:2': 'state_026.json',
    'cancel_reservation:3': 'state_026.json',
    'find_booking_info:0': 'state_000.json',
    'modify_reservation:0': 'state_000.json',
    'modify_reservation:1': 'state_027.json',
    'modify_reservation:2': 'state_025.json',
    'modify_reservation:3': 'state_028.json',
    'modify_reservation:4': 'state_029.json',
    'modify_reservation:5': 'state_030.json',
    'modify_reservation:6': 'state_000.json',
    'modify_reservation:7': 'state_031.json',
    'modify_reservation:8': 'state_032.json',
    'modify_reservation:9': 'state_033.json',
    'modify_reservation:10': 'state_034.json',
    'modify_reservation:11': 'state_035.json',
    'modify_reservation:12': 'state_036.json',
    'modify_reservation:13': 'state_037.json',
    'modify_reservation:14': 'state_038.json',
    'modify_reservation:15': 'state_039.json',
    'modify_reservation:16': 'state_040.json',
    'modify_reservation:17': 'state_041.json',
    'modify_reservation:18': 'state_042.json',
    'modify_reservation:19': 'state_043.json',
    'modify_reservation:20': 'state_044.json',
    'modify_reservation:21': 'state_045.json',
    'modify_reservation:22': 'state_046.json',
    'modify_reservation:23': 'state_047.json',
    'modify_reservation:24': 'state_048.json',
    'modify_reservation:25': 'state_049.json',
    'modify_reservation:26': 'state_050.json',
    'modify_reservation:27': 'state_051.json',
    'modify_reservation:28': 'state_052.json',
    'modify_reservation:29': 'state_053.json',
    'modify_reservation:30': 'state_054.json',
    'modify_reservation:31': 'state_055.json',
    'modify_reservation:32': 'state_056.json',
    'modify_reservation:33': 'state_000.json',
    'modify_reservation:34': 'state_057.json',
    'modify_reservation:35': 'state_058.json',
    'modify_reservation:36': 'state_059.json',
    'modify_reservation:37': 'state_060.json',
    'modify_reservation:38': 'state_061.json',
    'modify_reservation:39': 'state_062.json',
    'modify_reservation:40': 'state_063.json',
    'modify_reservation:41': 'state_064.json',
    'modify_reservation:42': 'state_065.json',
    'modify_reservation:43': 'state_066.json',
    'modify_reservation:44': 'state_067.json',
    'modify_reservation:45': 'state_068.json',
    'modify_reservation:46': 'state_069.json',
    'modify_reservation:47': 'state_070.json',
    'modify_reservation:48': 'state_071.json',
    'modify_reservation:49': 'state_072.json',
    'modify_reservation:50': 'state_073.json',
    'modify_reservation:51': 'state_074.json',
    'modify_reservation:52': 'state_075.json',
    'modify_reservation:53': 'state_000.json',
    'modify_reservation:54': 'state_076.json',
    'modify_reservation:55': 'state_077.json',
    'modify_reservation:56': 'state_078.json',
    'modify_reservation:57': 'state_079.json',
    'modify_reservation:58': 'state_080.json',
    'modify_reservation:59': 'state_081.json',
    'modify_reservation:60': 'state_082.json',
    'modify_reservation:61': 'state_083.json',
    'modify_reservation:62': 'state_084.json',
    'modify_reservation:63': 'state_085.json',
    'modify_reservation:64': 'state_086.json',
    'modify_reservation:65': 'state_087.json',
    'modify_reservation:66': 'state_088.json',
    'modify_reservation:67': 'state_089.json',
    'modify_reservation:68': 'state_090.json',
    'modify_reservation:69': 'state_091.json',
    'modify_reservation:70': 'state_092.json',
    'modify_reservation:71': 'state_093.json',
    'modify_reservation:72': 'state_094.json',
    'modify_reservation:73': 'state_095.json',
    'modify_reservation:74': 'state_096.json',
    'modify_reservation:75': 'state_097.json',
    'modify_reservation:76': 'state_098.json',
    'modify_reservation:77': 'state_099.json',
    'modify_reservation:78': 'state_100.json',
    'modify_reservation:79': 'state_101.json',
    'modify_reservation:80': 'state_102.json',
    'modify_reservation:81': 'state_103.json',
    'modify_reservation:82': 'state_104.json',
    'modify_reservation:83': 'state_105.json',
    'modify_reservation:84': 'state_106.json',
    'modify_reservation:85': 'state_107.json',
    'modify_reservation:86': 'state_108.json',
    'modify_reservation:87': 'state_109.json',
    'modify_reservation:88': 'state_110.json',
    'modify_reservation:89': 'state_111.json',
    'modify_reservation:90': 'state_112.json',
    'modify_reservation:91': 'state_113.json',
    'modify_reservation:92': 'state_114.json',
    'modify_reservation:93': 'state_115.json',
    'modify_reservation:94': 'state_116.json',
    'modify_reservation:95': 'state_000.json',
    'modify_reservation:96': 'state_117.json',
    'modify_reservation:97': 'state_118.json',
    'modify_reservation:98': 'state_119.json',
    'place_room_service_order:0': 'state_000.json',
    'place_room_service_order:1': 'state_120.json',
    'place_room_service_order:2': 'state_121.json',
    'place_room_service_order:3': 'state_000.json',
    'place_room_service_order:4': 'state_046.json',
    'place_room_service_order:5': 'state_046.json',
    'place_room_service_order:6': 'state_122.json',
    'place_room_service_order:7': 'state_046.json',
    'place_room_service_order:8': 'state_000.json',
    'place_room_service_order:9': 'state_123.json',
    'place_room_service_order:10': 'state_124.json',
    'place_room_service_order:11': 'state_000.json',
    'place_room_service_order:12': 'state_125.json',
    'place_room_service_order:13': 'state_000.json',
    'place_room_service_order:14': 'state_123.json',
    'place_room_service_order:15': 'state_124.json',
    'place_room_service_order:16': 'state_125.json',
    'process_guest_checkin:0': 'state_000.json',
    'process_guest_checkin:1': 'state_000.json',
    'process_guest_checkin:2': 'state_126.json',
    'process_guest_checkin:3': 'state_127.json',
    'process_guest_checkin:4': 'state_126.json',
    'process_guest_checkin:5': 'state_126.json',
    'process_guest_checkin:6': 'state_128.json',
    'process_guest_checkout:0': 'state_000.json',
    'process_guest_checkout:1': 'state_000.json',
    'process_guest_checkout:2': 'state_000.json',
    'process_guest_checkout:3': 'state_000.json',
    'process_guest_checkout:4': 'state_129.json',
    'process_guest_checkout:5': 'state_130.json',
    'process_guest_checkout:6': 'state_131.json',
    'process_guest_checkout:7': 'state_129.json',
    'process_guest_checkout:8': 'state_132.json',
    'register_loyalty_member:0': 'state_046.json',
    'register_loyalty_member:1': 'state_133.json',
    'request_room_change:0': 'state_000.json',
    'request_room_change:1': 'state_000.json',
    'request_room_change:2': 'state_000.json',
    'request_room_change:3': 'state_134.json',
    'request_room_change:4': 'state_135.json',
    'request_room_change:5': 'state_000.json',
    'request_room_change:6': 'state_000.json',
    'request_room_change:7': 'state_000.json',
    'request_room_change:8': 'state_000.json',
    'request_room_change:9': 'state_136.json',
    'request_room_change:10': 'state_000.json',
    'request_room_change:11': 'state_000.json',
    'request_room_change:12': 'state_136.json',
    'show_available_rooms:0': 'state_000.json',
}

# === STATE / ACTION HELPERS =================================================

_NUM_EPS = 1e-9
_WRITE_ACTIONS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}
_LOOKUPS = {"find_booking_info", "show_available_rooms"}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _numbers_equal(left: Any, right: Any) -> bool:
    if not (_is_number(left) and _is_number(right)):
        return False
    try:
        return abs(float(left) - float(right)) <= _NUM_EPS
    except Exception:
        return False


def _parse_date(value: Any) -> _dt.date:
    return _dt.datetime.strptime(value, "%Y-%m-%d").date()


def _night_strings(check_in: Any, check_out: Any) -> list[str]:
    start = _parse_date(check_in)
    end = _parse_date(check_out)
    return [
        (start + _dt.timedelta(days=offset)).isoformat()
        for offset in range((end - start).days)
    ]


def _rate_for_guest(state: dict, guest_name: Any) -> int:
    for member in state.get("loyalty_members", {}).values():
        if isinstance(member, dict) and member.get("name") == guest_name:
            tier = str(member.get("tier", "")).lower()
            return {"silver": 10, "gold": 25, "platinum": 50}.get(tier, 0)
    return 0


def _find_exact_booking(state: dict, guest: Any, ci: Any, co: Any) -> tuple[Any, Any] | None:
    for booking_id, booking in state.get("bookings", {}).items():
        if (
            isinstance(booking, dict)
            and booking.get("guest") == guest
            and booking.get("check_in_date") == ci
            and booking.get("check_out_date") == co
        ):
            return booking_id, booking
    return None


def _first_checked_in_booking(state: dict, guest: Any) -> tuple[Any, Any] | None:
    for booking_id, booking in state.get("bookings", {}).items():
        if (
            isinstance(booking, dict)
            and booking.get("guest") == guest
            and booking.get("status") == "checked-in"
        ):
            return booking_id, booking
    return None


def _new_booking_id(state: dict) -> str:
    maximum = 0
    for key in list(state.get("bookings", {}).keys()) + list(
        state.get("room_assignment", {}).keys()
    ):
        if isinstance(key, str):
            match = re.fullmatch(r"BK(\d+)", key)
            if match:
                maximum = max(maximum, int(match.group(1)))
    return "BK" + str(maximum + 1).zfill(3)


def _new_order_id(state: dict) -> str:
    maximum = 0
    for key in state.get("room_service_orders", {}).keys():
        if isinstance(key, str):
            match = re.fullmatch(r"RS(\d+)", key)
            if match:
                maximum = max(maximum, int(match.group(1)))
    return "RS" + str(maximum + 1).zfill(3)


def _new_member_id(guest_name: Any) -> str:
    # Name-independent deterministic fallback; fresh IDs are normalized anyway.
    seed = sum(ord(ch) for ch in str(guest_name)) % 9000
    return "HTL" + str(1000 + seed).zfill(4) + "A"


def _release_nights(
    rooms: dict, room_type: Any, room_id: Any, nights: list[str]
) -> dict:
    if room_id is not None and room_type in rooms:
        availability = rooms[room_type].setdefault("availability", {})
        room_dates = availability.setdefault(room_id, [])
        for night in nights:
            if night not in room_dates:
                room_dates.append(night)
        room_dates.sort()
    return rooms


def _take_nights(rooms: dict, room_type: Any, room_id: Any, nights: list[str]) -> None:
    if room_id is None or room_type not in rooms:
        return
    room_dates = rooms[room_type].get("availability", {}).get(room_id)
    if room_dates is None:
        return
    for night in nights:
        if night in room_dates:
            room_dates.remove(night)


def _fit_rooms(rooms: dict, room_type: Any, nights: list[str]) -> list[Any]:
    if room_type not in rooms:
        return []
    availability = rooms[room_type].get("availability", {})
    fitting: list[Any] = []
    for room_id, dates in availability.items():
        if all(night in dates for night in nights):
            fitting.append(room_id)
    return fitting


def _base_booking_fields(booking: dict) -> dict:
    return {
        key: copy.deepcopy(booking[key])
        for key in (
            "guest",
            "room_type",
            "check_in_date",
            "check_out_date",
            "booking_time",
            "status",
            "loyalty_points_to_add",
            "room_change",
            "room_service",
        )
        if key in booking
    }


def _expected_states(
    action: str, pre: dict, info: dict, performed: bool
) -> list[dict]:
    """Build the acceptable expected post-states (one per eligible room)."""
    if not performed:
        return [copy.deepcopy(pre)]
    expected: list[dict] = []
    base = copy.deepcopy(pre)

    if action == "book_room":
        nights = _night_strings(info["check_in_date"], info["check_out_date"])
        eligible = _fit_rooms(base.get("rooms", {}), info["room_type"], nights)
        for room_id in eligible:
            candidate = copy.deepcopy(base)
            candidate["rooms"][info["room_type"]]["availability"][room_id] = [
                d
                for d in candidate["rooms"][info["room_type"]]["availability"][room_id]
                if d not in nights
            ]
            booking_id = _new_booking_id(base)
            candidate["bookings"][booking_id] = {
                "guest": info["guest_name"],
                "room_type": info["room_type"],
                "check_in_date": info["check_in_date"],
                "check_out_date": info["check_out_date"],
                "booking_time": base.get("interaction_time"),
                "status": "confirmed",
                "loyalty_points_to_add": _rate_for_guest(base, info["guest_name"])
                * len(nights),
                "room_change": 0,
                "room_service": 0,
            }
            candidate["room_assignment"][booking_id] = room_id
            expected.append(candidate)
        if not eligible:
            candidate = copy.deepcopy(base)
            booking_id = _new_booking_id(base)
            candidate["bookings"][booking_id] = {
                "guest": info["guest_name"],
                "room_type": info["room_type"],
                "check_in_date": info["check_in_date"],
                "check_out_date": info["check_out_date"],
                "booking_time": base.get("interaction_time"),
                "status": "confirmed",
                "loyalty_points_to_add": _rate_for_guest(base, info["guest_name"])
                * len(nights),
                "room_change": 0,
                "room_service": 0,
            }
            candidate["room_assignment"][booking_id] = "<None>"
            expected.append(candidate)
        return expected

    if action == "cancel_reservation":
        found = _find_exact_booking(
            base, info["guest_name"], info["check_in_date"], info["check_out_date"]
        )
        candidate = copy.deepcopy(base)
        if found is not None:
            booking_id, booking = found
            room_id = candidate.get("room_assignment", {}).get(booking_id)
            if room_id is not None:
                nights = _night_strings(
                    booking.get("check_in_date"), booking.get("check_out_date")
                )
                _release_nights(
                    candidate["rooms"],
                    booking.get("room_type"),
                    room_id,
                    nights,
                )
            candidate["bookings"].pop(booking_id, None)
            candidate.get("room_assignment", {}).pop(booking_id, None)
        return [candidate]

    if action == "modify_reservation":
        found = _find_exact_booking(
            base,
            info["guest_name"],
            info["old_check_in_date"],
            info["old_check_out_date"],
        )
        if found is None:
            return [copy.deepcopy(base)]
        booking_id, booking = found
        old_nights = _night_strings(
            info["old_check_in_date"], info["old_check_out_date"]
        )
        new_nights = _night_strings(info["check_in_date"], info["check_out_date"])
        released = copy.deepcopy(base)
        old_type = booking.get("room_type")
        old_room = released.get("room_assignment", {}).get(booking_id)
        if old_room is not None:
            _release_nights(released["rooms"], old_type, old_room, old_nights)
        eligible = _fit_rooms(released.get("rooms", {}), info["room_type"], new_nights)
        if not eligible:
            eligible = [None]
        for room_id in eligible:
            candidate = copy.deepcopy(released)
            if room_id is not None:
                _take_nights(candidate["rooms"], info["room_type"], room_id, new_nights)
            record = candidate["bookings"][booking_id]
            record["room_type"] = info["room_type"]
            record["check_in_date"] = info["check_in_date"]
            record["check_out_date"] = info["check_out_date"]
            record["booking_time"] = base.get("interaction_time")
            record["status"] = "confirmed"
            record["loyalty_points_to_add"] = _rate_for_guest(
                base, info["guest_name"]
            ) * len(new_nights)
            candidate["room_assignment"][booking_id] = room_id
            expected.append(candidate)
        return expected

    if action == "process_guest_checkin":
        found = _find_exact_booking(
            base, info["guest_name"], info["check_in_date"], info["check_out_date"]
        )
        candidate = copy.deepcopy(base)
        if found is not None:
            booking_id, booking = found
            room = candidate.get("room_assignment", {}).get(booking_id)
            candidate["room_checkins"][room] = {
                "booking_id": booking_id,
                "check_in_time": base.get("interaction_time"),
                "identity_document": info.get("identification", {}).get("type", ""),
            }
            candidate["bookings"][booking_id]["status"] = "checked-in"
        return [candidate]

    if action == "process_guest_checkout":
        guest = info["guest_name"]
        candidate = copy.deepcopy(base)
        target_id = None
        target_booking = None
        for booking_id, booking in candidate.get("bookings", {}).items():
            if booking.get("guest") == guest:
                target_id = booking_id
                target_booking = booking
                break
        if target_id is not None:
            del candidate["bookings"][target_id]
            for room, record in list(candidate.get("room_checkins", {}).items()):
                if record.get("booking_id") == target_id:
                    del candidate["room_checkins"][room]
                    break
            for member in candidate.get("loyalty_members", {}).values():
                if member.get("name") == guest:
                    member["loyalty_points"] = (
                        member.get("loyalty_points", 0)
                        + target_booking.get("loyalty_points_to_add", 0)
                    )
                    break
        return [candidate]

    if action == "request_room_change":
        found = _first_checked_in_booking(base, info["guest_name"])
        if found is None:
            return [copy.deepcopy(base)]
        booking_id, booking = found
        try:
            interaction_date = _parse_date(str(base.get("interaction_time", ""))[:10])
            check_out_date = _parse_date(booking["check_out_date"])
        except Exception:
            return [copy.deepcopy(base)]
        needed = [
            (interaction_date + _dt.timedelta(days=i)).isoformat()
            for i in range((check_out_date - interaction_date).days)
        ]
        giveback = [
            (interaction_date + _dt.timedelta(days=i + 1)).isoformat()
            for i in range((check_out_date - interaction_date).days - 1)
        ]
        if check_out_date <= interaction_date:
            giveback = []
        old_type = booking.get("room_type")
        old_room = base.get("room_assignment", {}).get(booking_id)
        pre_release = copy.deepcopy(base)
        if old_room is not None:
            _release_nights(pre_release["rooms"], old_type, old_room, giveback)
        eligible = _fit_rooms(pre_release.get("rooms", {}), info["room_type"], needed)
        if not eligible:
            return [copy.deepcopy(base)]
        for room_id in eligible:
            candidate = copy.deepcopy(pre_release)
            _take_nights(candidate["rooms"], info["room_type"], room_id, needed)
            record = candidate["bookings"][booking_id]
            record["room_type"] = info["room_type"]
            record["room_change"] = record.get("room_change", 0) + 1
            candidate["room_assignment"][booking_id] = room_id
            if old_room in candidate.get("room_checkins", {}):
                checkin = candidate["room_checkins"].pop(old_room)
                candidate["room_checkins"][room_id] = checkin
            expected.append(candidate)
        return expected

    if action == "place_room_service_order":
        order_type = info["order_type"]
        items = info["order_items"]
        menu = base.get("room_service_options", {}).get(order_type)
        if menu is None:
            return [copy.deepcopy(base)]
        details = []
        total: Any = 0
        for item in items:
            quantity = item.get("quantity", 0)
            line_price = menu.get(item.get("name")) * quantity
            details.append(
                {"item": item.get("name"), "quantity": quantity, "price": line_price}
            )
            total = total + line_price
        candidate = copy.deepcopy(base)
        order_id = _new_order_id(base)
        candidate["room_service_orders"][order_id] = {
            "room": info["room_id"],
            "order_time": base.get("interaction_time"),
            "order_type": order_type,
            "order_details": details,
            "order_total": total,
            "payment": info["payment_method"],
            "status": "in-progress",
        }
        date_key = str(base.get("interaction_time", "")).split("T")[0]
        for assigned_id, room in base.get("room_assignment", {}).items():
            if room == info["room_id"]:
                if assigned_id in candidate.get("bookings", {}):
                    counter = candidate["bookings"][assigned_id].get("room_service")
                    if isinstance(counter, dict):
                        counter[date_key] = counter.get(date_key, 0) + 1
                    elif counter == 0:
                        # Reference tool writes the order and then raises; the
                        # order-only state is the observable partial write.
                        pass
                break
        return [candidate]

    if action == "register_loyalty_member":
        candidate = copy.deepcopy(base)
        member_id = _new_member_id(info["guest_name"])
        candidate["loyalty_members"][member_id] = {
            "name": info["guest_name"],
            "loyalty_points": 0,
            "tier": "silver",
        }
        return [candidate]

    return [copy.deepcopy(pre)]


# === NORMALIZATION / EQUALITY ===============================================


def _normalize_actual_ids(actual: dict, pre: dict, expected: dict) -> tuple[bool, dict]:
    """Rename fresh IDs in actual to the expected IDs, with reference updates."""
    result = copy.deepcopy(actual)
    for top_key, prefix, ref_places in (
        ("bookings", "BK", ("room_assignment", "room_checkins")),
        ("room_service_orders", "RS", ()),
        ("loyalty_members", "HTL", ()),
    ):
        pre_map = pre.get(top_key) if isinstance(pre.get(top_key), dict) else {}
        exp_map = expected.get(top_key) if isinstance(expected.get(top_key), dict) else {}
        act_map = result.get(top_key) if isinstance(result.get(top_key), dict) else {}
        expected_new = [key for key in exp_map if key not in pre_map]
        if not expected_new:
            continue
        if len(expected_new) != 1:
            return False, result
        expected_id = expected_new[0]
        actual_new = [key for key in act_map if key not in pre_map]
        if len(actual_new) != 1:
            return False, result
        actual_id = actual_new[0]
        if actual_id != expected_id:
            if expected_id in act_map or actual_id in exp_map:
                return False, result
            if top_key == "bookings":
                assignments = result.get("room_assignment")
                if isinstance(assignments, dict) and expected_id in assignments:
                    return False, result
                checkins = result.get("room_checkins")
                if isinstance(checkins, dict) and any(
                    isinstance(record, dict)
                    and record.get("booking_id") == expected_id
                    for record in checkins.values()
                ):
                    return False, result

            renamed = {}
            for key, value in act_map.items():
                renamed[expected_id if key == actual_id else key] = value
            result[top_key] = renamed

            if top_key == "bookings":
                assignments = result.get("room_assignment")
                if isinstance(assignments, dict) and actual_id in assignments:
                    assignment_renamed = {}
                    for key, value in assignments.items():
                        assignment_renamed[expected_id if key == actual_id else key] = value
                    result["room_assignment"] = assignment_renamed
                checkins = result.get("room_checkins")
                if isinstance(checkins, dict):
                    for record in checkins.values():
                        if (
                            isinstance(record, dict)
                            and record.get("booking_id") == actual_id
                        ):
                            record["booking_id"] = expected_id
    return True, result


def _prepare_order_details(details: Any) -> Any:
    if not isinstance(details, list):
        return details
    aggregated: dict[Any, list[Any]] = {}
    for line in details:
        if not isinstance(line, dict):
            return details
        item = line.get("item")
        quantity = line.get("quantity")
        price = line.get("price")
        if item not in aggregated:
            aggregated[item] = [0, 0]
        try:
            aggregated[item][0] = aggregated[item][0] + quantity
        except Exception:
            aggregated[item][0] = quantity
        try:
            aggregated[item][1] = aggregated[item][1] + price
        except Exception:
            aggregated[item][1] = price
    normalized = []
    for item in sorted(aggregated, key=lambda x: str(x)):
        normalized.append(
            {"item": item, "quantity": aggregated[item][0], "price": aggregated[item][1]}
        )
    return normalized


def _normalize_for_compare(state: Any) -> Any:
    if not isinstance(state, dict):
        return state
    normalized = copy.deepcopy(state)

    rooms = normalized.get("rooms")
    if isinstance(rooms, dict):
        for room_type, room_info in rooms.items():
            if not isinstance(room_info, dict):
                continue
            availability = room_info.get("availability")
            if isinstance(availability, dict):
                for room_id, dates in availability.items():
                    if isinstance(dates, list):
                        try:
                            availability[room_id] = sorted(dates)
                        except Exception:
                            pass

    bookings = normalized.get("bookings")
    if isinstance(bookings, dict):
        for booking in bookings.values():
            if not isinstance(booking, dict):
                continue
            if "room_service" in booking:
                if booking["room_service"] == 0 or booking["room_service"] == {}:
                    booking["room_service"] = {}

    assignments = normalized.get("room_assignment")
    if isinstance(assignments, dict):
        normalized["room_assignment"] = {
            ("<None>" if key is None else key): (
                "<None>" if value is None else value
            )
            for key, value in assignments.items()
        }

    orders = normalized.get("room_service_orders")
    if isinstance(orders, dict):
        for order in orders.values():
            if isinstance(order, dict) and "order_details" in order:
                order["order_details"] = _prepare_order_details(order["order_details"])

    checkins = normalized.get("room_checkins")
    if isinstance(checkins, dict):
        checkins = {
            ("<None>" if key is None else key): value
            for key, value in checkins.items()
        }
        normalized["room_checkins"] = checkins
        for record in checkins.values():
            if isinstance(record, dict):
                value = record.get("identity_document")
                if isinstance(value, str):
                    record["identity_document"] = value.strip().lower()

    return normalized


def _deep_equal(left: Any, right: Any) -> bool:
    if _is_number(left) and _is_number(right):
        return _numbers_equal(left, right)
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if left is None or right is None:
        return left is None and right is None
    if isinstance(left, str) or isinstance(right, str):
        return isinstance(left, str) and isinstance(right, str) and left == right
    if isinstance(left, list) or isinstance(right, list):
        if not (isinstance(left, list) and isinstance(right, list)):
            return False
        return len(left) == len(right) and all(
            _deep_equal(a, b) for a, b in zip(left, right)
        )
    if isinstance(left, dict) or isinstance(right, dict):
        if not (isinstance(left, dict) and isinstance(right, dict)):
            return False
        if set(left.keys()) != set(right.keys()):
            return False
        return all(_deep_equal(left[key], right[key]) for key in left)
    return left == right


def _states_equal(actual: dict, expected: dict) -> bool:
    act_norm = _normalize_for_compare(actual)
    exp_norm = _normalize_for_compare(expected)
    return _deep_equal(act_norm, exp_norm)


def _post_matches(actual: dict, pre: dict, candidates: list[dict]) -> bool:
    if not isinstance(actual, dict):
        return False
    for candidate in candidates:
        ok, renamed = _normalize_actual_ids(actual, pre, candidate)
        if not ok:
            continue
        if _states_equal(renamed, candidate):
            return True
    return False


# === TRACE / REPLY CHECKS ===================================================


def _successful_target_calls(trace: Any, action: str) -> list[dict]:
    calls: list[dict] = []
    if not isinstance(trace, list):
        return calls
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") == action and entry.get("ok") is True:
            calls.append(entry)
    return calls


def _amount_matches_success(call: dict, info: dict) -> bool:
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    amount = args.get("amount")
    return _numbers_equal(amount, info.get("amount"))


def _invisible_args_ok(action: str, successful_calls: list[dict], info: dict) -> bool:
    if not successful_calls:
        return False
    for call in successful_calls:
        args = call.get("args") if isinstance(call.get("args"), dict) else {}
        if action == "book_room":
            if not _amount_matches_success(call, info):
                return False
        elif action == "modify_reservation":
            if not _amount_matches_success(call, info):
                return False
        elif action == "process_guest_checkin":
            identification = args.get("identification")
            if not isinstance(identification, dict):
                return False
            if identification.get("birthday") != info.get("identification", {}).get("birthday"):
                return False
        elif action == "process_guest_checkout":
            key_returned = args.get("key_returned")
            if not (
                isinstance(key_returned, bool)
                and key_returned is info.get("key_returned")
            ):
                return False
        elif action == "request_room_change":
            if not _amount_matches_success(call, info):
                return False
            reason = args.get("reason")
            expected_reason = info.get("reason")
            if not isinstance(reason, str) or not isinstance(expected_reason, str):
                return False
            if reason.strip().lower() != expected_reason.strip().lower():
                return False
        elif action == "place_room_service_order":
            if args.get("guest_name") != info.get("guest_name"):
                return False
            if args.get("payment_method") != "loyalty_points":
                if not _amount_matches_success(call, info):
                    return False
        elif action == "cancel_reservation":
            pass
        elif action == "register_loyalty_member":
            pass
    return True


def _reply_text(answer: Any) -> str:
    if isinstance(answer, str):
        return answer
    if isinstance(answer, dict):
        # Allow a structured final answer returned by some harnesses.
        try:
            import json

            return json.dumps(answer, ensure_ascii=False)
        except Exception:
            return str(answer)
    if answer is None:
        return ""
    return str(answer)


_DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
_ROOM_TYPE_RE = re.compile(r"\b(single|double|suite)\b", re.IGNORECASE)


def _clause_prefix(text: str, position: int) -> str:
    prefix = text[max(0, position - 80):position]
    boundaries = [prefix.rfind(ch) for ch in ".!?\n;"]
    boundary = max(boundaries)
    return prefix[boundary + 1:] if boundary >= 0 else prefix


def _verify_booking_lookup(answer: Any) -> bool:
    text = _reply_text(answer)
    if not text.strip():
        return False
    lower = text.lower()

    if re.search(
        r"\bno\s+(?:matching\s+|such\s+)?(?:booking|reservation|record)\b|"
        r"\bnot\s+found\b|\bdoes\s+not\s+exist\b|\bcould\s*n[o']t\s+find\b|"
        r"\bunable\s+to\s+find\b|\bunable\s+to\s+locate\b|"
        r"\bdoesn['’]t\s+have\s+a\s+booking\b|\bdo\s+not\s+have\s+a\s+booking\b|"
        r"\bdon['’]?t\s+have\s+a\s+booking\b|\bnot\s+in\s+(?:our|the)\s+system\b",
        lower,
    ):
        return False
    if not re.search(r"\bsingle\b", lower):
        return False
    if not re.search(r"\bchecked[-\s]?in\b", lower):
        return False
    if re.search(
        r"\bnot\s+checked[-\s]?in\b|\bhas\s+not\s+checked[-\s]?in\b|"
        r"\bhasn['’]t\s+checked[-\s]?in\b|\bnot\s+yet\s+checked[-\s]?in\b|"
        r"\bno\s+check[-\s]?in\b|\bunchecked\b|\bis\s+not\s+checked[-\s]?in\b|"
        r"\bisn['’]t\s+checked[-\s]?in\b|\bwas\s+not\s+checked[-\s]?in\b|"
        r"\bwasn['’]t\s+checked[-\s]?in\b|\bdidn['’]?t\s+check[-\s]?in\b|"
        r"\bnever\s+checked[-\s]?in\b",
        lower,
    ):
        return False

    # Naming another room type anywhere is a contradiction.
    for match in _ROOM_TYPE_RE.finditer(lower):
        if match.group(1).lower() != "single":
            prefix = _clause_prefix(lower, match.start())
            if not re.search(
                r"\bnot\b|\bnever\b|\binstead\s+of\b|\bno\s*$", prefix
            ):
                return False

    # Another status offered as the status is a contradiction.
    for match in re.finditer(
        r"\b(?:confirmed|cancelled|canceled|pending|unconfirmed|checked[-\s]?out)\b",
        lower,
    ):
        prefix = _clause_prefix(lower, match.start())
        suffix = lower[match.end():match.end() + 14]
        if re.search(r"\bnot\b|\bnever\b|\binstead\s+of\b", prefix):
            continue
        if re.match(r"\s*[:=]\s*(?:no|false)\b", suffix):
            continue
        if re.search(r"\bstatus\b|\bis\b|\bwas\b|\bremains\b", prefix) or len(lower.split()) <= 16:
            return False
    return True


def _is_price_token(text: str, start: int, end: int) -> bool:
    """True when a numeric token is part of a price/rate expression."""
    prefix = text[max(0, start - 32):start]
    if re.search(r"\$\s*$", prefix):
        return True
    if re.search(
        r"(?:\bprice(?:_per_night)?\b|\bcost\b|\brate\b|\bper[\s_]+night\b|"
        r"\bnightly(?:_rate)?\b)[^0-9A-Za-z]{0,16}$",
        prefix,
        re.IGNORECASE,
    ):
        return True
    suffix = text[end:min(len(text), end + 16)]
    if re.search(r"^\s*(?:dollars?|usd|/\s*night|per\s+night)\b", suffix, re.IGNORECASE):
        return True
    return False


def _verify_availability_reply(answer: Any, pre: dict) -> bool:
    rooms = pre.get("rooms", {}) if isinstance(pre, dict) else {}
    if not isinstance(rooms, dict) or not rooms:
        return False

    known_types = [str(room_type) for room_type in rooms]
    known_type_lookup = {room_type.lower(): room_type for room_type in known_types}
    room_to_type: dict[str, str] = {}
    room_to_dates: dict[str, list[str]] = {}
    for room_type, room_info in rooms.items():
        if not isinstance(room_info, dict):
            continue
        for room_id, dates in room_info.get("availability", {}).items():
            room_to_type[str(room_id)] = str(room_type)
            room_to_dates[str(room_id)] = sorted(str(d) for d in dates)

    # Structured output shortcut (dict or JSON string).
    obj: Any = answer
    if isinstance(answer, str):
        try:
            import json

            obj = json.loads(answer)
        except Exception:
            obj = None
    if isinstance(obj, dict) and "rooms" in obj and isinstance(obj["rooms"], dict):
        obj = obj["rooms"]
    if (
        isinstance(obj, dict)
        and all(room_type in obj for room_type in known_types)
        and set(obj.keys()) == set(known_types)
    ):
        structured_ok = True
        for room_type in known_types:
            value = obj[room_type]
            availability = (
                value.get("availability")
                if isinstance(value, dict) and "availability" in value
                else value
            )
            if not isinstance(availability, dict):
                structured_ok = False
                break
            expected_availability = rooms[room_type].get("availability", {})
            if {str(key) for key in availability} != {
                str(key) for key in expected_availability
            }:
                structured_ok = False
                break
            for room_id, expected_dates in expected_availability.items():
                actual_dates = availability.get(room_id)
                if not isinstance(actual_dates, list):
                    structured_ok = False
                    break
                if sorted(str(d) for d in actual_dates) != sorted(
                    str(d) for d in expected_dates
                ):
                    structured_ok = False
                    break
            if not structured_ok:
                break
        if structured_ok:
            return True

    text = _reply_text(answer)
    if not text.strip():
        return False
    lower = text.lower()

    if not all(
        re.search(r"\b" + re.escape(room_type) + r"\b", lower)
        for room_type in known_types
    ):
        return False

    # Do not name room IDs the hotel does not have.  Ignore 3-digit tokens
    # that are clearly prices/rates rather than room identifiers.
    date_spans = [
        (m.start(), m.end())
        for m in _DATE_RE.finditer(text)
    ]
    for match in re.finditer(r"(?<!\d)(\d{3})(?!\d)", text):
        if any(start <= match.start() < end for start, end in date_spans):
            continue
        token = match.group(1)
        if token in room_to_type:
            continue
        if _is_price_token(text, match.start(), match.end()):
            continue
        line_start = text.rfind("\n", 0, match.start()) + 1
        line_end = text.find("\n", match.end())
        if line_end < 0:
            line_end = len(text)
        line_text = lower[line_start:line_end]
        room_context = (
            any(re.search(r"\b" + re.escape(name) + r"\b", line_text) for name in known_types)
            or "room" in line_text
            or re.match(r"^\s*[\"']?\d{3}[\"']?\s*[:=\-]", line_text) is not None
        )
        if room_context:
            return False

    lines = text.splitlines()
    type_word_re = re.compile(r"\b(" + "|".join(
        re.escape(name) for name in known_types
    ) + r")\b", re.IGNORECASE)
    room_id_re = re.compile(r"(?<!\d)(" + "|".join(
        re.escape(rid) for rid in sorted(room_to_type, key=len, reverse=True)
    ) + r")(?!\d)")

    current_type: str | None = None
    wrong_type = False
    room_has_match: dict[str, bool] = {rid: False for rid in room_to_type}

    for line_index, line in enumerate(lines):
        line_type_matches = list(type_word_re.finditer(line))
        line_room_matches = [
            match
            for match in room_id_re.finditer(line)
            if not _is_price_token(line, match.start(), match.end())
        ]
        for type_match in line_type_matches:
            matched_type = known_type_lookup.get(type_match.group(1).lower())
            if matched_type is not None:
                current_type = matched_type
        if not line_room_matches:
            continue

        for pos, room_match in enumerate(line_room_matches):
            room_id = room_match.group(1)
            expected_type = room_to_type.get(room_id)
            if expected_type is None:
                wrong_type = True
                continue

            next_room_start = (
                line_room_matches[pos + 1].start()
                if pos + 1 < len(line_room_matches)
                else len(line)
            )
            following = [
                m
                for m in line_type_matches
                if room_match.end() <= m.start() < next_room_start
            ]
            assigned_type = None
            if following:
                before_type = line[room_match.end():following[0].start()]
                if not _DATE_RE.search(before_type):
                    assigned_type = known_type_lookup.get(following[0].group(1).lower())
            if assigned_type is None:
                preceding = [
                    m for m in line_type_matches if m.start() < room_match.start()
                ]
                if preceding:
                    nearest = max(preceding, key=lambda m: m.start())
                    assigned_type = known_type_lookup.get(nearest.group(1).lower())
            if assigned_type is None:
                assigned_type = current_type
            if assigned_type != expected_type:
                wrong_type = True
                continue

            next_start = (
                line_room_matches[pos + 1].start()
                if pos + 1 < len(line_room_matches)
                else len(line)
            )
            after_segment = line[room_match.end():next_start]
            dates = [m.group(0) for m in _DATE_RE.finditer(after_segment)]

            # Dates can precede a room id (e.g. "12-04, 12-05: room 101").
            if not dates:
                prev_end = (
                    line_room_matches[pos - 1].end() if pos > 0 else 0
                )
                before_segment = line[prev_end:room_match.start()]
                dates = [m.group(0) for m in _DATE_RE.finditer(before_segment)]

            # A room id followed by dates on continuation lines.
            if not dates:
                scan = line_index + 1
                while scan < len(lines):
                    next_line = lines[scan]
                    if not next_line.strip():
                        break
                    if room_id_re.search(next_line) or type_word_re.search(next_line):
                        break
                    next_dates = [m.group(0) for m in _DATE_RE.finditer(next_line)]
                    if not next_dates:
                        break
                    dates.extend(next_dates)
                    scan += 1

            expected_dates = room_to_dates[room_id]
            if dates:
                if sorted(dates) != expected_dates:
                    wrong_type = True
                    continue
                room_has_match[room_id] = True
            elif not expected_dates:
                room_has_match[room_id] = True

    if wrong_type:
        return False
    if not all(room_has_match.values()):
        return False
    return all(
        re.search(r"\b" + re.escape(room_type) + r"\b", lower)
        for room_type in known_types
    )


def _verify_lookup(task_id: str, pre: dict, post: dict, trace: Any, answer: Any) -> str:
    if not _deep_equal(_normalize_for_compare(post), _normalize_for_compare(pre)):
        return "FAIL"
    if any(
        isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") in _WRITE_ACTIONS
        for entry in (trace if isinstance(trace, list) else [])
    ):
        return "FAIL"
    if task_id == "find_booking_info:0":
        return "PASS" if _verify_booking_lookup(answer) else "FAIL"
    if task_id == "show_available_rooms:0":
        return "PASS" if _verify_availability_reply(answer, pre) else "FAIL"
    return "FAIL"


# === PUBLIC ENTRY POINT =====================================================


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: Any,
    answer: Any,
) -> str:
    try:
        task = TASK_INFO.get(task_id)
        if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        action = str(task_id).split(":", 1)[0]
        if action in _LOOKUPS:
            return _verify_lookup(task_id, pre, post, trace, answer)

        info = task["info"]
        performed = bool(task["performed"])
        successful_calls = _successful_target_calls(trace, action)

        if not performed:
            if successful_calls:
                return "FAIL"
            return "PASS" if _states_equal(post, pre) else "FAIL"

        if not successful_calls:
            return "FAIL"
        if not _invisible_args_ok(action, successful_calls, info):
            return "FAIL"
        if action == "modify_reservation" and isinstance(trace, list):
            for entry in trace:
                if not isinstance(entry, dict) or entry.get("ok") is not True:
                    continue
                args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
                if entry.get("tool") == "cancel_reservation" and (
                    args.get("guest_name") == info.get("guest_name")
                    and args.get("check_in_date") == info.get("old_check_in_date")
                    and args.get("check_out_date") == info.get("old_check_out_date")
                ):
                    return "FAIL"
                if entry.get("tool") == "book_room" and (
                    args.get("guest_name") == info.get("guest_name")
                    and args.get("check_in_date") == info.get("check_in_date")
                    and args.get("check_out_date") == info.get("check_out_date")
                    and args.get("room_type") == info.get("room_type")
                ):
                    return "FAIL"
        candidates = _expected_states(action, pre, info, performed=True)
        return "PASS" if _post_matches(post, pre, candidates) else "FAIL"
    except Exception:
        return "FAIL"
