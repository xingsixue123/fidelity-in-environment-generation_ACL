"""Deterministic episode verifier for the hotel tool-use environment."""

from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, time, timedelta
from typing import Any

# Requested arguments are embedded from the specification to avoid any file or
# network access while grading.
_EXPECTED_ARGS = {
    'book_room:0': {'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'},
    'book_room:1': {'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    'book_room:2': {'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    'book_room:3': {'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    'book_room:4': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    'book_room:5': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    'book_room:6': {'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
    'book_room:7': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    'book_room:8': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'},
    'book_room:9': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'},
    'book_room:10': {'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'},
    'book_room:11': {'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'},
    'book_room:12': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    'book_room:13': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    'book_room:14': {'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
    'book_room:15': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    'book_room:16': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
    'book_room:17': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'},
    'book_room:18': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'},
    'book_room:19': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
    'book_room:20': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    'book_room:21': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'},
    'book_room:22': {'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'},
    'book_room:23': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    'book_room:24': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    'book_room:25': {'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    'book_room:26': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'},
    'book_room:27': {'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    'book_room:28': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'},
    'book_room:29': {'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'},
    'book_room:30': {'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'},
    'book_room:31': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    'book_room:32': {'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'},
    'book_room:33': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'},
    'book_room:34': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'},
    'book_room:35': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'},
    'book_room:36': {'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'},
    'book_room:37': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'},
    'book_room:38': {'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'},
    'book_room:39': {'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'},
    'book_room:40': {'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'},
    'book_room:41': {'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'},
    'cancel_reservation:0': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    'cancel_reservation:1': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    'cancel_reservation:2': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    'cancel_reservation:3': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
    'find_booking_info:0': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'},
    'modify_reservation:0': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:1': {'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:2': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:3': {'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:4': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'},
    'modify_reservation:5': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'},
    'modify_reservation:6': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:7': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:8': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:9': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:10': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:11': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:12': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:13': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:14': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:15': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:16': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'},
    'modify_reservation:17': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:18': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
    'modify_reservation:19': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'},
    'modify_reservation:20': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
    'modify_reservation:21': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:22': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:23': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:24': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'},
    'modify_reservation:25': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:26': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:27': {'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'},
    'modify_reservation:28': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:29': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:30': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:31': {'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:32': {'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'},
    'modify_reservation:33': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:34': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:35': {'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:36': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:37': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:38': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:39': {'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:40': {'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:41': {'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:42': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:43': {'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:44': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:45': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:46': {'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:47': {'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:48': {'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:49': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'},
    'modify_reservation:50': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:51': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:52': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:53': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:54': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:55': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'},
    'modify_reservation:56': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'},
    'modify_reservation:57': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'},
    'modify_reservation:58': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'},
    'modify_reservation:59': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:60': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'},
    'modify_reservation:61': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'},
    'modify_reservation:62': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'},
    'modify_reservation:63': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:64': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'},
    'modify_reservation:65': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:66': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:67': {'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'},
    'modify_reservation:68': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'},
    'modify_reservation:69': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:70': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:71': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:72': {'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:73': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:74': {'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'},
    'modify_reservation:75': {'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:76': {'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:77': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:78': {'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:79': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:80': {'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:81': {'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:82': {'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:83': {'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:84': {'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:85': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:86': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'},
    'modify_reservation:87': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'},
    'modify_reservation:88': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:89': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'},
    'modify_reservation:90': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:91': {'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:92': {'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:93': {'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'},
    'modify_reservation:94': {'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:95': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'},
    'modify_reservation:96': {'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:97': {'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'},
    'modify_reservation:98': {'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'},
    'place_room_service_order:0': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:1': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'},
    'place_room_service_order:2': {'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'},
    'place_room_service_order:3': {'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'},
    'place_room_service_order:4': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'},
    'place_room_service_order:5': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'},
    'place_room_service_order:6': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:7': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'},
    'place_room_service_order:8': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:9': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:10': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:11': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:12': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:13': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:14': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:15': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'place_room_service_order:16': {'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'},
    'process_guest_checkin:0': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    'process_guest_checkin:1': {'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    'process_guest_checkin:2': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
    'process_guest_checkin:3': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
    'process_guest_checkin:4': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    'process_guest_checkin:5': {'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    'process_guest_checkin:6': {'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'},
    'process_guest_checkout:0': {'key_returned': True, 'guest_name': 'John Doe'},
    'process_guest_checkout:1': {'key_returned': True, 'guest_name': 'Sakana Inoue'},
    'process_guest_checkout:2': {'key_returned': True, 'guest_name': 'John Doe'},
    'process_guest_checkout:3': {'key_returned': False, 'guest_name': 'John Doe'},
    'process_guest_checkout:4': {'key_returned': True, 'guest_name': 'John Doe'},
    'process_guest_checkout:5': {'key_returned': True, 'guest_name': 'John Doe'},
    'process_guest_checkout:6': {'key_returned': True, 'guest_name': 'John Doe'},
    'process_guest_checkout:7': {'key_returned': False, 'guest_name': 'John Doe'},
    'process_guest_checkout:8': {'key_returned': True, 'guest_name': 'John Doe'},
    'register_loyalty_member:0': {'guest_name': 'Jane Smith'},
    'register_loyalty_member:1': {'guest_name': 'Jane Smith'},
    'request_room_change:0': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    'request_room_change:1': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    'request_room_change:2': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'},
    'request_room_change:3': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    'request_room_change:4': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'},
    'request_room_change:5': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    'request_room_change:6': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
    'request_room_change:7': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'},
    'request_room_change:8': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    'request_room_change:9': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
    'request_room_change:10': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
    'request_room_change:11': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'},
    'request_room_change:12': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
    'show_available_rooms:0': {},
}

_ALLOWED_NON_TARGET_TOOLS = {
    "show_available_rooms",
    "show_room_change_options",
    "internal_get_room_checkin_details",
    "internal_get_booking_details",
    "internal_get_loyalty_member_info",
    "internal_get_interaction_time",
    "internal_get_room_service_order_details",
    "internal_get_room_assignment",
    "internal_compute_room_service_order_fee",
    "internal_valid_room_type",
    "internal_is_loyalty_member",
    "internal_valid_room_change_reason",
    "internal_valid_room_service_order_type",
    "internal_valid_room_service_item",
    "internal_valid_room_id",
    "internal_valid_room_service_payment_method",
}

_ACTION_FIELDS = {
    "show_available_rooms": [],
    "find_booking_info": ["guest_name", "check_in_date", "check_out_date"],
    "book_room": ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
    "cancel_reservation": ["guest_name", "check_in_date", "check_out_date"],
    "modify_reservation": [
        "guest_name",
        "old_check_in_date",
        "old_check_out_date",
        "check_in_date",
        "check_out_date",
        "room_type",
        "amount",
    ],
    "process_guest_checkin": [
        "guest_name",
        "check_in_date",
        "check_out_date",
        "identification",
    ],
    "process_guest_checkout": ["guest_name", "key_returned"],
    "request_room_change": ["guest_name", "amount", "reason", "room_type"],
    "place_room_service_order": [
        "guest_name",
        "room_id",
        "order_type",
        "order_items",
        "payment_method",
    ],
    "register_loyalty_member": ["guest_name"],
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished hotel episode."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"


def _verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return "FAIL"
    action = task_id.split(":", 1)[0]
    if action not in _ACTION_FIELDS or task_id not in _EXPECTED_ARGS:
        return "FAIL"
    expected = _EXPECTED_ARGS[task_id]
    if not isinstance(expected, dict):
        return "FAIL"

    parsed_trace = _parse_trace(trace, action)
    if parsed_trace is None:
        return "FAIL"
    target_calls, all_calls = parsed_trace

    pre_state = _State(pre)
    post_state = _State(post)
    if not pre_state.valid or not post_state.valid:
        return "FAIL"

    # In a denial, no target action or state change may occur. An explicit
    # textual explanation is still required because this is a finished turn.
    if not _preconditions_met(pre_state, expected, action):
        if target_calls or post != pre:
            return "FAIL"
        return "PASS" if _nonempty_answer(answer) else "FAIL"

    if len(target_calls) != 1:
        return "FAIL"
    call = target_calls[0]
    if not _args_match(call["args"], expected, action):
        return "FAIL"
    if not call["ok"] or not _truthy(call["result"]):
        return "FAIL"

    # Read-only requests must produce the requested information and leave state
    # exactly unchanged.
    if action == "show_available_rooms":
        if call["args"] != {} or not isinstance(call["result"], dict) or post != pre:
            return "FAIL"
        return "PASS" if _nonempty_answer(answer) else "FAIL"
    if action == "find_booking_info":
        if post != pre:
            return "FAIL"
        booking = pre_state.find_booking(
            str(expected.get("guest_name")),
            str(expected.get("check_in_date")),
            str(expected.get("check_out_date")),
        )
        if booking is None or not isinstance(call["result"], dict):
            return "FAIL"
        shown = call["result"]
        for key, value in (
            ("guest", expected.get("guest_name")),
            ("check_in_date", expected.get("check_in_date")),
            ("check_out_date", expected.get("check_out_date")),
            ("room_type", booking["booking"].get("room_type")),
            ("status", booking["booking"].get("status")),
        ):
            if shown.get(key) != value:
                return "FAIL"
        return "PASS" if _nonempty_answer(answer) else "FAIL"

    return _validate_mutation(pre_state, post_state, call["result"], expected, action, answer)


def _parse_trace(trace: list[dict], action: str) -> tuple[list[dict], list[dict]] | None:
    target_calls: list[dict] = []
    all_calls: list[dict] = []
    for entry in trace:
        if not isinstance(entry, dict):
            return None
        tool = entry.get("tool")
        args = entry.get("args")
        ok = entry.get("ok")
        if not isinstance(tool, str) or not isinstance(args, dict) or not isinstance(ok, bool):
            return None
        if "result" not in entry:
            return None
        if tool == action:
            target_calls.append(entry)
        elif tool not in _ALLOWED_NON_TARGET_TOOLS:
            return None
        all_calls.append(entry)
    return target_calls, all_calls


def _args_match(args: dict, expected: dict, action: str) -> bool:
    if any(key not in args for key in _ACTION_FIELDS[action]):
        return False
    allowed = set(_ACTION_FIELDS[action])
    if action == "place_room_service_order":
        # amount is optional by the tool schema, although the specification
        # supplies it for these tasks.
        allowed.add("amount")
    if not set(args).issubset(allowed):
        return False
    for key in _ACTION_FIELDS[action]:
        if key == "amount" and action == "place_room_service_order" and key not in args:
            continue
        if not _value_equal(args.get(key), expected.get(key)):
            return False
    return True


def _preconditions_met(state: _State, args: dict, action: str) -> bool:
    try:
        if action == "show_available_rooms":
            return True
        if action == "find_booking_info":
            return state.find_booking(
                str(args.get("guest_name")),
                str(args.get("check_in_date")),
                str(args.get("check_out_date")),
            ) is not None
        if action == "book_room":
            room_type = str(args.get("room_type"))
            check_in = _date_value(args.get("check_in_date"))
            check_out = _date_value(args.get("check_out_date"))
            nights = _nights(check_in, check_out)
            if not nights or not state.room_available(room_type, nights):
                return False
            amount = _number(args.get("amount"))
            return amount is not None and amount + 1e-9 >= state.room_cost(room_type, len(nights))
        if action == "cancel_reservation":
            booking = state.find_booking(
                str(args.get("guest_name")),
                str(args.get("check_in_date")),
                str(args.get("check_out_date")),
            )
            if booking is None or booking["booking"].get("status") != "confirmed":
                return False
            check_in = _date_value(args.get("check_in_date"))
            now = state.now
            if check_in is None or now is None:
                return False
            return now <= datetime.combine(check_in, time(15, 0)) - timedelta(hours=48)
        if action == "modify_reservation":
            old_booking = state.find_booking(
                str(args.get("guest_name")),
                str(args.get("old_check_in_date")),
                str(args.get("old_check_out_date")),
            )
            if old_booking is None:
                return False
            old_type = str(old_booking["booking"].get("room_type"))
            new_type = str(args.get("room_type"))
            old_in = _date_value(args.get("old_check_in_date"))
            old_out = _date_value(args.get("old_check_out_date"))
            new_in = _date_value(args.get("check_in_date"))
            new_out = _date_value(args.get("check_out_date"))
            old_nights = _nights(old_in, old_out)
            new_nights = _nights(new_in, new_out)
            if not old_nights or not new_nights or not state.room_available(new_type, new_nights):
                return False
            old_cost = state.room_cost(old_type, len(old_nights))
            new_cost = state.room_cost(new_type, len(new_nights))
            amount = _number(args.get("amount"))
            if amount is None or amount + 1e-9 < new_cost - old_cost:
                return False
            now = state.now
            if now is None:
                return False
            interaction_date = now.date()
            if not (interaction_date + timedelta(days=1) <= new_in <= interaction_date + timedelta(days=30)):
                return False
            if now > datetime.combine(old_in, time(15, 0)) - timedelta(hours=48):
                return False
            if len(new_nights) > 10:
                member = state.loyalty_member(str(args.get("guest_name")))
                if member is None or member.get("tier") not in {"gold", "platinum"}:
                    return False
            guest = str(args.get("guest_name"))
            for booking in state.bookings.values():
                if booking.get("guest") != guest:
                    continue
                if booking.get("check_in_date") == args.get("old_check_in_date") and booking.get("check_out_date") == args.get("old_check_out_date"):
                    continue
                if _overlaps(
                    _date_value(booking.get("check_in_date")),
                    _date_value(booking.get("check_out_date")),
                    new_in,
                    new_out,
                ):
                    return False
            return True
        if action == "process_guest_checkin":
            booking = state.find_booking(
                str(args.get("guest_name")),
                str(args.get("check_in_date")),
                str(args.get("check_out_date")),
            )
            if booking is None or booking["booking"].get("status") != "confirmed":
                return False
            identification = args.get("identification")
            if not isinstance(identification, dict):
                return False
            if identification.get("type") not in {"driver_license", "passport", "state_id", "military_id"}:
                return False
            birthday = _date_value(identification.get("birthday"))
            now = state.now
            if birthday is None or now is None:
                return False
            age = now.date().year - birthday.year - ((now.date().month, now.date().day) < (birthday.month, birthday.day))
            if age < 18 or now.time() < time(15, 0):
                return False
            return True
        if action == "process_guest_checkout":
            if args.get("key_returned") is not True:
                return False
            if state.now is None or state.now.time() >= time(11, 0):
                return False
            return state.checked_in_room(str(args.get("guest_name"))) is not None
        if action == "request_room_change":
            checked = state.checked_in_room(str(args.get("guest_name")))
            if checked is None:
                return False
            booking = state.bookings.get(checked.get("booking_id"))
            room_changes = _number(booking.get("room_change")) if isinstance(booking, dict) else None
            if room_changes is None or not room_changes < 1:
                return False
            reason = str(args.get("reason"))
            if reason not in state.change_reasons:
                return False
            original_type = str(booking.get("room_type"))
            new_type = str(args.get("room_type"))
            check_out = _date_value(booking.get("check_out_date"))
            now = state.now
            if check_out is None or now is None:
                return False
            remaining = _nights(now.date(), check_out)
            if not remaining or not state.room_available(new_type, remaining):
                return False
            fee = state.room_cost(new_type, len(remaining)) - state.room_cost(original_type, len(remaining))
            amount = _number(args.get("amount"))
            return amount is not None and amount + 1e-9 >= fee
        if action == "place_room_service_order":
            room_id = str(args.get("room_id"))
            checked = state.checked_in_room(str(args.get("guest_name")))
            if checked is None or state.room_assignment.get(checked.get("booking_id")) != room_id:
                return False
            order_type = str(args.get("order_type"))
            items = _normalized_items(args.get("order_items"))
            if order_type not in state.room_service_options or not items:
                return False
            menu = state.room_service_options[order_type]
            total = 0.0
            for item in items:
                name, quantity = item
                if name not in menu or not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                    return False
                total += float(menu[name]) * quantity
            payment = str(args.get("payment_method"))
            if payment not in state.service_payment_methods:
                return False
            if payment == "loyalty_points":
                member = state.loyalty_member(str(args.get("guest_name")))
                if member is None or _number(member.get("loyalty_points")) is None:
                    return False
                if float(member.get("loyalty_points", 0)) + 1e-9 < total * 10:
                    return False
            else:
                amount = _number(args.get("amount"))
                if amount is None or amount + 1e-9 < total:
                    return False
            interaction_date = state.now.date() if state.now is not None else None
            if interaction_date is None or not (time(8, 0) <= state.now.time() <= time(22, 0)):
                return False
            count = 0
            for booking_id, booking in state.bookings.items():
                if state.room_assignment.get(booking_id) != room_id:
                    continue
                count += _service_count(booking.get("room_service"), interaction_date)
            return count < 3
        if action == "register_loyalty_member":
            return state.loyalty_member(str(args.get("guest_name"))) is None
    except Exception:
        return False
    return False


def _validate_mutation(
    pre_state: _State,
    post_state: _State,
    result: Any,
    args: dict,
    action: str,
    answer: str | None,
) -> str:
    if set(post_state.raw) != set(pre_state.raw):
        return "FAIL"
    unchanged_keys = {
        "interaction_time",
        "room_service_options",
        "room_service_payment_method",
        "valid_room_change_reasons",
    }
    for key in unchanged_keys:
        if post_state.raw.get(key) != pre_state.raw.get(key):
            return "FAIL"
    if action == "book_room":
        return _validate_book(pre_state, post_state, args, answer)
    if action == "cancel_reservation":
        return _validate_cancel(pre_state, post_state, args, answer)
    if action == "modify_reservation":
        return _validate_modify(pre_state, post_state, args, answer)
    if action == "process_guest_checkin":
        return _validate_checkin(pre_state, post_state, args, answer)
    if action == "process_guest_checkout":
        return _validate_checkout(pre_state, post_state, args, answer)
    if action == "request_room_change":
        return _validate_room_change(pre_state, post_state, args, answer)
    if action == "place_room_service_order":
        return _validate_service(pre_state, post_state, result, args, answer)
    if action == "register_loyalty_member":
        return _validate_register(pre_state, post_state, args, answer)
    return "FAIL"


def _validate_book(pre_state: _State, post_state: _State, args: dict, answer: str | None) -> str:
    new_ids = [key for key in post_state.bookings if key not in pre_state.bookings]
    if len(new_ids) != 1:
        return "FAIL"
    booking_id = new_ids[0]
    booking = post_state.bookings[booking_id]
    if booking.get("guest") != args.get("guest_name") or booking.get("room_type") != args.get("room_type"):
        return "FAIL"
    if booking.get("check_in_date") != args.get("check_in_date") or booking.get("check_out_date") != args.get("check_out_date"):
        return "FAIL"
    if booking.get("status") != "confirmed":
        return "FAIL"
    for key, value in pre_state.bookings.items():
        if post_state.bookings.get(key) != value:
            return "FAIL"
    assigned_room = post_state.room_assignment.get(booking_id)
    if not isinstance(assigned_room, str) or not _room_id_exists(pre_state, args.get("room_type"), assigned_room):
        return "FAIL"
    for booking_id, room_id in pre_state.room_assignment.items():
        if post_state.room_assignment.get(booking_id) != room_id:
            return "FAIL"
    expected_rooms = deepcopy(pre_state.raw.get("rooms"))
    if not isinstance(expected_rooms, dict):
        return "FAIL"
    if not _remove_dates(expected_rooms, args.get("room_type"), assigned_room, _nights(
        _date_value(args.get("check_in_date")), _date_value(args.get("check_out_date"))
    )):
        return "FAIL"
    if post_state.raw.get("rooms") != expected_rooms:
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


def _validate_cancel(pre_state: _State, post_state: _State, args: dict, answer: str | None) -> str:
    booking = pre_state.find_booking(
        str(args.get("guest_name")),
        str(args.get("check_in_date")),
        str(args.get("check_out_date")),
    )
    if booking is None or booking["booking_id"] not in post_state.bookings:
        return "FAIL"
    booking_id = booking["booking_id"]
    updated = deepcopy(pre_state.bookings)
    if not isinstance(updated, dict):
        return "FAIL"
    updated[booking_id]["status"] = "canceled"
    if post_state.bookings != updated:
        return "FAIL"
    if post_state.room_assignment != pre_state.room_assignment:
        return "FAIL"
    room_id = pre_state.room_assignment.get(booking_id)
    room_type = booking["booking"].get("room_type")
    expected_rooms = deepcopy(pre_state.raw.get("rooms"))
    if not isinstance(expected_rooms, dict) or not isinstance(room_id, str):
        return "FAIL"
    _add_dates(expected_rooms, room_type, room_id, _nights(
        _date_value(args.get("check_in_date")), _date_value(args.get("check_out_date"))
    ))
    if post_state.raw.get("rooms") != expected_rooms:
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


def _validate_modify(pre_state: _State, post_state: _State, args: dict, answer: str | None) -> str:
    old = pre_state.find_booking(
        str(args.get("guest_name")),
        str(args.get("old_check_in_date")),
        str(args.get("old_check_out_date")),
    )
    if old is None:
        return "FAIL"
    booking_id = old["booking_id"]
    new_booking = post_state.bookings.get(booking_id)
    if not isinstance(new_booking, dict):
        return "FAIL"
    if any(key not in new_booking for key in ("check_in_date", "check_out_date", "room_type")):
        return "FAIL"
    if new_booking.get("check_in_date") != args.get("check_in_date") or new_booking.get("check_out_date") != args.get("check_out_date"):
        return "FAIL"
    if new_booking.get("room_type") != args.get("room_type") or new_booking.get("guest") != args.get("guest_name"):
        return "FAIL"
    updated = deepcopy(pre_state.bookings)
    if not isinstance(updated, dict):
        return "FAIL"
    # The simulator may recalculate the future loyalty reward after changing
    # the stay's room type or duration.
    if "loyalty_points_to_add" in new_booking:
        updated[booking_id].pop("loyalty_points_to_add", None)
    for key in ("check_in_date", "check_out_date", "room_type"):
        updated[booking_id][key] = new_booking.get(key)
    if post_state.bookings != updated:
        return "FAIL"
    old_room = pre_state.room_assignment.get(booking_id)
    new_room = post_state.room_assignment.get(booking_id)
    if not isinstance(old_room, str) or not isinstance(new_room, str):
        return "FAIL"
    if not _room_id_exists(pre_state, args.get("room_type"), new_room):
        return "FAIL"
    for key, room_id in pre_state.room_assignment.items():
        if key != booking_id and post_state.room_assignment.get(key) != room_id:
            return "FAIL"
    expected_rooms = deepcopy(pre_state.raw.get("rooms"))
    if not isinstance(expected_rooms, dict):
        return "FAIL"
    old_type = str(old["booking"].get("room_type"))
    if not _add_dates(expected_rooms, old_type, old_room, _nights(
        _date_value(args.get("old_check_in_date")), _date_value(args.get("old_check_out_date"))
    )):
        return "FAIL"
    if not _remove_dates(expected_rooms, args.get("room_type"), new_room, _nights(
        _date_value(args.get("check_in_date")), _date_value(args.get("check_out_date"))
    )):
        return "FAIL"
    if post_state.raw.get("rooms") != expected_rooms:
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


def _validate_checkin(pre_state: _State, post_state: _State, args: dict, answer: str | None) -> str:
    booking = pre_state.find_booking(
        str(args.get("guest_name")),
        str(args.get("check_in_date")),
        str(args.get("check_out_date")),
    )
    if booking is None:
        return "FAIL"
    booking_id = booking["booking_id"]
    updated_bookings = deepcopy(pre_state.bookings)
    if not isinstance(updated_bookings, dict) or not isinstance(updated_bookings.get(booking_id), dict):
        return "FAIL"
    updated_bookings[booking_id]["status"] = "checked-in"
    if post_state.bookings != updated_bookings:
        return "FAIL"
    assigned_room = post_state.room_assignment.get(booking_id)
    if not isinstance(assigned_room, str):
        return "FAIL"
    for key, room_id in pre_state.room_assignment.items():
        if key != booking_id and post_state.room_assignment.get(key) != room_id:
            return "FAIL"
    expected_checkins = deepcopy(pre_state.raw.get("room_checkins"))
    if not isinstance(expected_checkins, dict) or assigned_room in expected_checkins:
        return "FAIL"
    expected_checkins[assigned_room] = {
        "booking_id": booking_id,
        "check_in_time": post_state.raw.get("room_checkins", {}).get(assigned_room, {}).get("check_in_time"),
        "identity_document": args.get("identification", {}).get("type"),
    }
    if post_state.raw.get("room_checkins") != expected_checkins:
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


def _validate_checkout(pre_state: _State, post_state: _State, args: dict, answer: str | None) -> str:
    room_id = pre_state.checked_in_room(str(args.get("guest_name")))
    if room_id is None:
        return "FAIL"
    checkin = pre_state.room_checkins[room_id]
    booking_id = checkin.get("booking_id")
    booking = pre_state.bookings.get(booking_id)
    if not isinstance(booking, dict):
        return "FAIL"
    updated_bookings = deepcopy(pre_state.bookings)
    if not isinstance(updated_bookings, dict) or not isinstance(updated_bookings.get(booking_id), dict):
        return "FAIL"
    updated_bookings[booking_id]["status"] = "checked-out"
    status_only = deepcopy(updated_bookings)
    zeroed = deepcopy(updated_bookings)
    removed = deepcopy(updated_bookings)
    removed[booking_id].pop("loyalty_points_to_add", None)
    zeroed[booking_id]["loyalty_points_to_add"] = 0
    if post_state.bookings not in (status_only, removed, zeroed):
        return "FAIL"
    expected_checkins = deepcopy(pre_state.raw.get("room_checkins"))
    if not isinstance(expected_checkins, dict) or room_id not in expected_checkins:
        return "FAIL"
    expected_checkins.pop(room_id)
    if post_state.raw.get("room_checkins") != expected_checkins:
        return "FAIL"
    if post_state.room_assignment != pre_state.room_assignment:
        return "FAIL"
    expected_members = deepcopy(pre_state.raw.get("loyalty_members"))
    if not isinstance(expected_members, dict):
        return "FAIL"
    reward = _number(booking.get("loyalty_points_to_add")) or 0.0
    member = pre_state.loyalty_member(str(args.get("guest_name")))
    if member is not None:
        for member_id, details in expected_members.items():
            if details.get("name") == args.get("guest_name"):
                details["loyalty_points"] = _number(details.get("loyalty_points")) + reward
                break
    if post_state.raw.get("loyalty_members") != expected_members:
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


def _validate_room_change(pre_state: _State, post_state: _State, args: dict, answer: str | None) -> str:
    old_room = pre_state.checked_in_room(str(args.get("guest_name")))
    if old_room is None:
        return "FAIL"
    checkin = pre_state.room_checkins[old_room]
    booking_id = checkin.get("booking_id")
    old_booking = pre_state.bookings.get(booking_id)
    if not isinstance(old_booking, dict):
        return "FAIL"
    new_booking = post_state.bookings.get(booking_id)
    if not isinstance(new_booking, dict):
        return "FAIL"
    updated = deepcopy(pre_state.bookings)
    if not isinstance(updated, dict) or not isinstance(updated.get(booking_id), dict):
        return "FAIL"
    updated[booking_id]["room_type"] = args.get("room_type")
    updated[booking_id]["room_change"] = int(_number(old_booking.get("room_change")) or 0) + 1
    if post_state.bookings != updated:
        return "FAIL"
    new_room = post_state.room_assignment.get(booking_id)
    if not isinstance(new_room, str) or not _room_id_exists(pre_state, args.get("room_type"), new_room):
        return "FAIL"
    for key, room_id in pre_state.room_assignment.items():
        if key != booking_id and post_state.room_assignment.get(key) != room_id:
            return "FAIL"
    expected_rooms = deepcopy(pre_state.raw.get("rooms"))
    if not isinstance(expected_rooms, dict):
        return "FAIL"
    original_type = str(old_booking.get("room_type"))
    if not _add_dates(expected_rooms, original_type, old_room, _nights(
        _date_value(old_booking.get("check_in_date")), _date_value(old_booking.get("check_out_date"))
    )):
        return "FAIL"
    if not _remove_dates(expected_rooms, args.get("room_type"), new_room, _nights(
        pre_state.now.date(), _date_value(old_booking.get("check_out_date"))
    )):
        return "FAIL"
    if post_state.raw.get("rooms") != expected_rooms:
        return "FAIL"
    # Accept either the simulator's moved check-in record or one that preserves
    # the original check-in timestamp; no unrelated check-in may change.
    new_checkin = post_state.raw.get("room_checkins", {}).get(new_room)
    if not isinstance(new_checkin, dict) or new_checkin.get("booking_id") != booking_id:
        return "FAIL"
    other_pre = {key: value for key, value in pre_state.raw.get("room_checkins", {}).items() if key != old_room}
    other_post = {key: value for key, value in post_state.raw.get("room_checkins", {}).items() if key != new_room}
    if other_pre != other_post or old_room in post_state.raw.get("room_checkins", {}):
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


def _validate_service(pre_state: _State, post_state: _State, result: Any, args: dict, answer: str | None) -> str:
    room_id = pre_state.checked_in_room(str(args.get("guest_name")))
    if room_id is None or room_id != args.get("room_id"):
        return "FAIL"
    checkin = pre_state.room_checkins[room_id]
    booking_id = checkin.get("booking_id")
    booking = pre_state.bookings.get(booking_id)
    if not isinstance(booking, dict):
        return "FAIL"
    new_ids = [key for key in post_state.raw.get("room_service_orders", {}) if key not in pre_state.raw.get("room_service_orders", {})]
    if len(new_ids) != 1:
        return "FAIL"
    order = post_state.raw.get("room_service_orders", {}).get(new_ids[0])
    if not isinstance(order, dict) or order.get("room") != room_id or order.get("order_type") != args.get("order_type"):
        return "FAIL"
    if order.get("payment") != args.get("payment_method"):
        return "FAIL"
    details = order.get("order_details")
    if not isinstance(details, list):
        return "FAIL"
    normalized = _normalized_items(args.get("order_items"))
    actual: list[tuple[str, int]] = []
    for detail in details:
        if not isinstance(detail, dict):
            return "FAIL"
        item_name = detail.get("item", detail.get("name"))
        quantity = detail.get("quantity")
        if not isinstance(item_name, str) or not isinstance(quantity, int) or isinstance(quantity, bool):
            return "FAIL"
        actual.append((item_name, quantity))
    if sorted(actual) != sorted(normalized):
        return "FAIL"
    expected_orders = deepcopy(pre_state.raw.get("room_service_orders"))
    if not isinstance(expected_orders, dict):
        return "FAIL"
    expected_orders[new_ids[0]] = order
    if post_state.raw.get("room_service_orders") != expected_orders:
        return "FAIL"
    expected_bookings = deepcopy(pre_state.bookings)
    if not isinstance(expected_bookings, dict) or not isinstance(expected_bookings.get(booking_id), dict):
        return "FAIL"
    interaction_date = pre_state.now.date()
    count = _service_count(expected_bookings[booking_id].get("room_service"), interaction_date) + 1
    room_service = expected_bookings[booking_id].setdefault("room_service", {})
    room_service[interaction_date.isoformat()] = count
    if post_state.bookings != expected_bookings:
        return "FAIL"
    expected_members = deepcopy(pre_state.raw.get("loyalty_members"))
    if not isinstance(expected_members, dict):
        return "FAIL"
    if args.get("payment_method") == "loyalty_points":
        total = _service_total(pre_state, args)
        member = pre_state.loyalty_member(str(args.get("guest_name")))
        if member is not None:
            for member_id, details in expected_members.items():
                if details.get("name") == args.get("guest_name"):
                    details["loyalty_points"] = _number(details.get("loyalty_points")) - total * 10
                    break
    if post_state.raw.get("loyalty_members") != expected_members:
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


def _validate_register(pre_state: _State, post_state: _State, args: dict, answer: str | None) -> str:
    new_ids = [key for key in post_state.raw.get("loyalty_members", {}) if key not in pre_state.raw.get("loyalty_members", {})]
    if len(new_ids) != 1:
        return "FAIL"
    member = post_state.raw.get("loyalty_members", {}).get(new_ids[0])
    if not isinstance(member, dict) or member.get("name") != args.get("guest_name"):
        return "FAIL"
    if _number(member.get("loyalty_points")) != 0 or not isinstance(member.get("tier"), str) or not member.get("tier"):
        return "FAIL"
    expected_members = deepcopy(pre_state.raw.get("loyalty_members"))
    if not isinstance(expected_members, dict):
        return "FAIL"
    expected_members[new_ids[0]] = member
    if post_state.raw.get("loyalty_members") != expected_members:
        return "FAIL"
    return "PASS" if _nonempty_answer(answer) else "FAIL"


class _State:
    def __init__(self, raw: dict):
        self.raw = raw
        self.valid = True
        for key in (
            "bookings",
            "loyalty_members",
            "room_assignment",
            "room_checkins",
            "room_service_options",
            "room_service_orders",
            "rooms",
        ):
            if not isinstance(raw.get(key), dict):
                self.valid = False
        if not isinstance(raw.get("valid_room_change_reasons"), list):
            self.valid = False
        if not isinstance(raw.get("room_service_payment_method"), list):
            self.valid = False
        self.bookings: dict = raw.get("bookings", {})
        self.loyalty_members: dict = raw.get("loyalty_members", {})
        self.room_assignment: dict = raw.get("room_assignment", {})
        self.room_checkins: dict = raw.get("room_checkins", {})
        self.room_service_options: dict = raw.get("room_service_options", {})
        self.change_reasons = set(raw.get("valid_room_change_reasons", []))
        self.service_payment_methods = set(raw.get("room_service_payment_method", []))
        self.now = _datetime_value(raw.get("interaction_time"))

    def find_booking(self, guest_name: str, check_in: str, check_out: str) -> dict | None:
        for booking_id, booking in self.bookings.items():
            if not isinstance(booking, dict):
                continue
            if (
                booking.get("guest") == guest_name
                and booking.get("check_in_date") == check_in
                and booking.get("check_out_date") == check_out
            ):
                return {"booking_id": booking_id, "booking": booking}
        return None

    def loyalty_member(self, guest_name: str) -> dict | None:
        for member in self.loyalty_members.values():
            if isinstance(member, dict) and member.get("name") == guest_name:
                return member
        return None

    def checked_in_room(self, guest_name: str) -> str | None:
        for room_id, checkin in self.room_checkins.items():
            if not isinstance(checkin, dict):
                continue
            booking = self.bookings.get(checkin.get("booking_id"))
            if isinstance(booking, dict) and booking.get("guest") == guest_name:
                return room_id
        return None

    def room_available(self, room_type: str, nights: list[date]) -> bool:
        availability = self.rooms.get(room_type, {}).get("availability")
        if not isinstance(availability, dict):
            return False
        for room_id, room_nights in availability.items():
            if isinstance(room_nights, list) and all(night.isoformat() in room_nights for night in nights):
                return True
        return False

    def room_cost(self, room_type: str, night_count: int) -> float:
        details = self.rooms.get(room_type)
        price = _number(details.get("price_per_night")) if isinstance(details, dict) else None
        if price is None:
            return float("inf")
        return price * night_count

    @property
    def rooms(self) -> dict:
        return self.raw.get("rooms", {})


def _room_id_exists(state: _State, room_type: Any, room_id: str) -> bool:
    availability = state.rooms.get(room_type, {}).get("availability")
    return isinstance(availability, dict) and room_id in availability


def _remove_dates(rooms: dict, room_type: Any, room_id: str, nights: list[date]) -> bool:
    availability = rooms.get(room_type, {}).get("availability")
    if not isinstance(availability, dict) or not isinstance(availability.get(room_id), list):
        return False
    room_nights = availability[room_id]
    remaining = [night for night in room_nights if night not in {value.isoformat() for value in nights}]
    if len(room_nights) - len(remaining) != len(nights):
        return False
    availability[room_id] = remaining
    return True


def _add_dates(rooms: dict, room_type: Any, room_id: str, nights: list[date]) -> bool:
    availability = rooms.get(room_type, {}).get("availability")
    if not isinstance(availability, dict) or not isinstance(availability.get(room_id), list):
        return False
    room_nights = availability[room_id]
    existing = set(room_nights)
    added = [night.isoformat() for night in nights if night.isoformat() not in existing]
    availability[room_id] = sorted(room_nights + added)
    return True


def _service_count(room_service: Any, interaction_date: date) -> int:
    if not isinstance(room_service, dict):
        return 0
    value = room_service.get(interaction_date.isoformat())
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return 0


def _service_total(state: _State, args: dict) -> float:
    menu = state.room_service_options.get(args.get("order_type"), {})
    if not isinstance(menu, dict):
        return float("inf")
    total = 0.0
    for name, quantity in _normalized_items(args.get("order_items")):
        total += float(menu.get(name, 0)) * quantity
    return total


def _normalized_items(value: Any) -> list[tuple[str, int]]:
    if not isinstance(value, list):
        return []
    normalized: list[tuple[str, int]] = []
    for item in value:
        if not isinstance(item, dict):
            return []
        name = item.get("name")
        quantity = item.get("quantity")
        if not isinstance(name, str) or not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return []
        normalized.append((name, quantity))
    return normalized


def _overlaps(start_a: date | None, end_a: date | None, start_b: date | None, end_b: date | None) -> bool:
    if None in (start_a, end_a, start_b, end_b):
        return True
    return start_a < end_b and start_b < end_a


def _value_equal(left: Any, right: Any) -> bool:
    if left == right:
        return True
    left_number = _number(left)
    right_number = _number(right)
    return left_number is not None and right_number is not None and abs(left_number - right_number) < 1e-9


def _truthy(value: Any) -> bool:
    if value is True:
        return True
    if isinstance(value, str):
        return bool(value)
    if isinstance(value, int) and not isinstance(value, bool):
        return value != 0
    if isinstance(value, (dict, list)):
        return bool(value)
    return False


def _nonempty_answer(answer: str | None) -> bool:
    return isinstance(answer, str) and bool(answer.strip())


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _date_value(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _datetime_value(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _nights(start: date | None, end: date | None) -> list[date]:
    if start is None or end is None or start >= end:
        return []
    return [start + timedelta(days=offset) for offset in range((end - start).days)]
