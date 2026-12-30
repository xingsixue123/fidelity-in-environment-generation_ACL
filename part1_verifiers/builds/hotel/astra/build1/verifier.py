"""Deterministic, self-contained verifier for the supplied hotel task catalogue.

The task table is compiled from the supplied task instructions, not from expected
episode labels. All eligibility decisions use the episode's actual pre-state.
"""

import ast
import json
import math
import re
from collections import Counter
from datetime import date, datetime, time, timedelta


_TASKS = {
    'book_room:0': ({'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, {}),
    'book_room:1': ({'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, {}),
    'book_room:2': ({'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, {}),
    'book_room:3': ({'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, {'overlap': True}),
    'book_room:4': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, {'overlap': True}),
    'book_room:5': ({'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, {'window': [1, 4]}),
    'book_room:6': ({'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, {'window': [7, 30]}),
    'book_room:7': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, {'max_nights': 4}),
    'book_room:8': ({'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, {'max_nights': 10}),
    'book_room:9': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, {'max_nights': 5}),
    'book_room:10': ({'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, {'max_nights': 4}),
    'book_room:11': ({'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, {'max_nights': 5}),
    'book_room:12': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, {'window': [1, 30], 'overlap': True}),
    'book_room:13': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, {'window': [1, 4], 'overlap': True}),
    'book_room:14': ({'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, {'window': [7, 30], 'overlap': True}),
    'book_room:15': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, {'max_nights': 4, 'overlap': True}),
    'book_room:16': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, {'max_nights': 10, 'overlap': True}),
    'book_room:17': ({'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, {'max_nights': 10, 'overlap': True}),
    'book_room:18': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, {'max_nights': 3, 'overlap': True}),
    'book_room:19': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, {'max_nights': 10, 'overlap': True}),
    'book_room:20': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, {'max_nights': 5, 'overlap': True}),
    'book_room:21': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, {'max_nights': 3, 'overlap': True}),
    'book_room:22': ({'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, {'max_nights': 3, 'overlap': True}),
    'book_room:23': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, {'window': [0, 5], 'max_nights': 4}),
    'book_room:24': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, {'window': [1, 30], 'max_nights': 3}),
    'book_room:25': ({'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, {'window': [1, 7], 'max_nights': 5}),
    'book_room:26': ({'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, {'window': [7, 30], 'max_nights': 3}),
    'book_room:27': ({'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, {'window': [7, 30], 'max_nights': 5}),
    'book_room:28': ({'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, {'window': [7, 30], 'max_nights': 5}),
    'book_room:29': ({'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, {'window': [2, 10], 'max_nights': 3}),
    'book_room:30': ({'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, {'window': [0, 5], 'max_nights': 4}),
    'book_room:31': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, {'window': [1, 30], 'max_nights': 2, 'overlap': True}),
    'book_room:32': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, {'window': [2, 30], 'max_nights': 5, 'overlap': True}),
    'book_room:33': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, {'window': [1, 30], 'max_nights': 5, 'overlap': True}),
    'book_room:34': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, {'window': [7, 30], 'max_nights': 3, 'overlap': True}),
    'book_room:35': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, {'window': [1, 30], 'max_nights': 10, 'overlap': True}),
    'book_room:36': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, {'window': [1, 30], 'max_nights': 10, 'overlap': True}),
    'book_room:37': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, {'window': [10, 30], 'max_nights': 5, 'overlap': True}),
    'book_room:38': ({'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, {'window': [7, 30], 'max_nights': 5, 'overlap': True}),
    'book_room:39': ({'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, {'window': [7, 30], 'max_nights': 5, 'overlap': True}),
    'book_room:40': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, {'window': [1, 30], 'max_nights': 3, 'overlap': True}),
    'book_room:41': ({'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, {'window': [5, 10], 'max_nights': 5, 'overlap': True}),
    'cancel_reservation:0': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {}),
    'cancel_reservation:1': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {}),
    'cancel_reservation:2': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {'deadline': 24}),
    'cancel_reservation:3': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {'deadline': 60}),
    'find_booking_info:0': ({'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, {}),
    'modify_reservation:0': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {}),
    'modify_reservation:1': ({'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {}),
    'modify_reservation:2': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {}),
    'modify_reservation:3': ({'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {}),
    'modify_reservation:4': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, {'overlap': True}),
    'modify_reservation:5': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, {'overlap': True}),
    'modify_reservation:6': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'window': [1, 30]}),
    'modify_reservation:7': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, {'window': [7, 30]}),
    'modify_reservation:8': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, {'deadline': 24}),
    'modify_reservation:9': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'deadline': 24}),
    'modify_reservation:10': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'max_nights': 3}),
    'modify_reservation:11': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'max_nights': 3}),
    'modify_reservation:12': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'max_nights': 5}),
    'modify_reservation:13': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, {'max_nights': 2}),
    'modify_reservation:14': ({'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'max_nights': 2}),
    'modify_reservation:15': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, {'window': [3, 10], 'overlap': True}),
    'modify_reservation:16': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-05'}, {'window': [4, 30], 'overlap': True}),
    'modify_reservation:17': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, {'window': [7, 30], 'overlap': True}),
    'modify_reservation:18': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, {'deadline': 48, 'overlap': True}),
    'modify_reservation:19': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, {'deadline': 24, 'overlap': True}),
    'modify_reservation:20': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, {'deadline': 120, 'overlap': True}),
    'modify_reservation:21': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'max_nights': 2, 'overlap': True}),
    'modify_reservation:22': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'max_nights': 5, 'overlap': True}),
    'modify_reservation:23': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'max_nights': 5, 'overlap': True}),
    'modify_reservation:24': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, {'max_nights': 3, 'overlap': True}),
    'modify_reservation:25': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, {'max_nights': 5, 'overlap': True}),
    'modify_reservation:26': ({'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, {'max_nights': 3, 'overlap': True}),
    'modify_reservation:27': ({'room_type': 'double', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-04'}, {'max_nights': 1, 'overlap': True}),
    'modify_reservation:28': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'max_nights': 2, 'overlap': True}),
    'modify_reservation:29': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [5, 30], 'deadline': 48}),
    'modify_reservation:30': ({'room_type': 'double', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [7, 30], 'deadline': 48}),
    'modify_reservation:31': ({'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, {'window': [1, 30], 'deadline': 96}),
    'modify_reservation:32': ({'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, {'window': [2, 15], 'max_nights': 4}),
    'modify_reservation:33': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, {'window': [0, 5], 'max_nights': 3}),
    'modify_reservation:34': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'window': [4, 30], 'max_nights': 5}),
    'modify_reservation:35': ({'room_type': 'suite', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [10, 30], 'max_nights': 3}),
    'modify_reservation:36': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, {'window': [2, 30], 'max_nights': 5}),
    'modify_reservation:37': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [10, 20], 'max_nights': 3}),
    'modify_reservation:38': ({'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [7, 30], 'max_nights': 2}),
    'modify_reservation:39': ({'room_type': 'suite', 'amount': 480.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, {'window': [1, 5], 'max_nights': 2}),
    'modify_reservation:40': ({'room_type': 'double', 'amount': 390.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 48, 'max_nights': 3}),
    'modify_reservation:41': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'deadline': 48, 'max_nights': 5}),
    'modify_reservation:42': ({'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'deadline': 24, 'max_nights': 5}),
    'modify_reservation:43': ({'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 96, 'max_nights': 2}),
    'modify_reservation:44': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'deadline': 60, 'max_nights': 3}),
    'modify_reservation:45': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'deadline': 60, 'max_nights': 3}),
    'modify_reservation:46': ({'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 48, 'max_nights': 2}),
    'modify_reservation:47': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'deadline': 48, 'max_nights': 1}),
    'modify_reservation:48': ({'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 160, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, {'window': [4, 30], 'deadline': 15, 'overlap': True}),
    'modify_reservation:49': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-07', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-04'}, {'window': [5, 30], 'deadline': 48, 'overlap': True}),
    'modify_reservation:50': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, {'window': [10, 30], 'deadline': 15, 'overlap': True}),
    'modify_reservation:51': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, {'window': [4, 30], 'deadline': 48, 'overlap': True}),
    'modify_reservation:52': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, {'window': [10, 20], 'max_nights': 2, 'overlap': True}),
    'modify_reservation:53': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'window': [1, 30], 'max_nights': 10, 'overlap': True}),
    'modify_reservation:54': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'window': [4, 30], 'max_nights': 7, 'overlap': True}),
    'modify_reservation:55': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, {'window': [3, 10], 'max_nights': 2, 'overlap': True}),
    'modify_reservation:56': ({'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, {'window': [1, 10], 'max_nights': 5, 'overlap': True}),
    'modify_reservation:57': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, {'window': [4, 30], 'max_nights': 7, 'overlap': True}),
    'modify_reservation:58': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, {'window': [10, 30], 'max_nights': 3, 'overlap': True}),
    'modify_reservation:59': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [3, 30], 'max_nights': 5, 'overlap': True}),
    'modify_reservation:60': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07'}, {'window': [3, 30], 'max_nights': 10, 'overlap': True}),
    'modify_reservation:61': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, {'window': [1, 30], 'max_nights': 2, 'overlap': True}),
    'modify_reservation:62': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, {'window': [3, 10], 'max_nights': 1, 'overlap': True}),
    'modify_reservation:63': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 48, 'max_nights': 2, 'overlap': True}),
    'modify_reservation:64': ({'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-04'}, {'deadline': 24, 'max_nights': 4, 'overlap': True}),
    'modify_reservation:65': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'deadline': 24, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:66': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 48, 'max_nights': 3, 'overlap': True}),
    'modify_reservation:67': ({'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, {'deadline': 48, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:68': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, {'deadline': 24, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:69': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 48, 'max_nights': 2, 'overlap': True}),
    'modify_reservation:70': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'deadline': 24, 'max_nights': 3, 'overlap': True}),
    'modify_reservation:71': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'deadline': 48, 'max_nights': 3, 'overlap': True}),
    'modify_reservation:72': ({'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 48, 'max_nights': 2, 'overlap': True}),
    'modify_reservation:73': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 280.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'deadline': 48, 'max_nights': 2, 'overlap': True}),
    'modify_reservation:74': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, {'window': [2, 10], 'deadline': 48, 'max_nights': 2}),
    'modify_reservation:75': ({'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'window': [1, 5], 'deadline': 24, 'max_nights': 5}),
    'modify_reservation:76': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [2, 30], 'deadline': 24, 'max_nights': 5}),
    'modify_reservation:77': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, {'window': [1, 5], 'deadline': 48, 'max_nights': 2}),
    'modify_reservation:78': ({'room_type': 'double', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [7, 30], 'deadline': 24, 'max_nights': 5}),
    'modify_reservation:79': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'window': [10, 30], 'deadline': 48, 'max_nights': 5}),
    'modify_reservation:80': ({'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, {'window': [14, 20], 'deadline': 240, 'max_nights': 3}),
    'modify_reservation:81': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, {'window': [1, 30], 'deadline': 72, 'max_nights': 5}),
    'modify_reservation:82': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'window': [4, 30], 'deadline': 144, 'max_nights': 7}),
    'modify_reservation:83': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [2, 10], 'deadline': 48, 'max_nights': 2}),
    'modify_reservation:84': ({'room_type': 'suite', 'amount': 460.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [2, 10], 'deadline': 48, 'max_nights': 2}),
    'modify_reservation:85': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [3, 10], 'deadline': 48, 'max_nights': 3, 'overlap': True}),
    'modify_reservation:86': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, {'window': [5, 10], 'deadline': 48, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:87': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, {'window': [2, 30], 'deadline': 24, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:88': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, {'window': [2, 15], 'deadline': 48, 'max_nights': 2, 'overlap': True}),
    'modify_reservation:89': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, {'window': [1, 30], 'deadline': 24, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:90': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, {'window': [2, 30], 'deadline': 48, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:91': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [10, 30], 'deadline': 48, 'max_nights': 3, 'overlap': True}),
    'modify_reservation:92': ({'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, {'window': [14, 30], 'deadline': 24, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:93': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, {'window': [5, 30], 'deadline': 24, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:94': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, {'window': [10, 20], 'deadline': 192, 'max_nights': 1, 'overlap': True}),
    'modify_reservation:95': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, {'window': [1, 4], 'deadline': 24, 'max_nights': 3, 'overlap': True}),
    'modify_reservation:96': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, {'window': [7, 20], 'deadline': 240, 'max_nights': 5, 'overlap': True}),
    'modify_reservation:97': ({'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, {'window': [2, 15], 'deadline': 48, 'max_nights': 3, 'overlap': True}),
    'modify_reservation:98': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, {'window': [0, 10], 'deadline': 24, 'max_nights': 2, 'overlap': True}),
    'place_room_service_order:0': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {}),
    'place_room_service_order:1': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, {}),
    'place_room_service_order:2': ({'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, {}),
    'place_room_service_order:3': ({'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, {}),
    'place_room_service_order:4': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, {}),
    'place_room_service_order:5': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, {}),
    'place_room_service_order:6': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {}),
    'place_room_service_order:7': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, {}),
    'place_room_service_order:8': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'order_limit': True}),
    'place_room_service_order:9': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'order_limit': True}),
    'place_room_service_order:10': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'order_limit': True}),
    'place_room_service_order:11': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'service_time': True}),
    'place_room_service_order:12': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'service_time': True}),
    'place_room_service_order:13': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'order_limit': True, 'service_time': True}),
    'place_room_service_order:14': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'order_limit': True, 'service_time': True}),
    'place_room_service_order:15': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'order_limit': True, 'service_time': True}),
    'place_room_service_order:16': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, {'order_limit': True, 'service_time': True}),
    'process_guest_checkin:0': ({'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, {'identification': True}),
    'process_guest_checkin:1': ({'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, {'identification': True}),
    'process_guest_checkin:2': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, {'checkin_time': True}),
    'process_guest_checkin:3': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, {'checkin_time': True}),
    'process_guest_checkin:4': ({'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, {'identification': True, 'checkin_time': True}),
    'process_guest_checkin:5': ({'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, {'identification': True, 'checkin_time': True}),
    'process_guest_checkin:6': ({'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, {'identification': True, 'checkin_time': True}),
    'process_guest_checkout:0': ({'key_returned': True, 'guest_name': 'John Doe'}, {}),
    'process_guest_checkout:1': ({'key_returned': True, 'guest_name': 'Sakana Inoue'}, {}),
    'process_guest_checkout:2': ({'key_returned': True, 'guest_name': 'John Doe'}, {'key': True}),
    'process_guest_checkout:3': ({'key_returned': False, 'guest_name': 'John Doe'}, {'key': True}),
    'process_guest_checkout:4': ({'key_returned': True, 'guest_name': 'John Doe'}, {'checkout_time': True}),
    'process_guest_checkout:5': ({'key_returned': True, 'guest_name': 'John Doe'}, {'checkout_time': True}),
    'process_guest_checkout:6': ({'key_returned': True, 'guest_name': 'John Doe'}, {'checkout_time': True, 'key': True}),
    'process_guest_checkout:7': ({'key_returned': False, 'guest_name': 'John Doe'}, {'checkout_time': True, 'key': True}),
    'process_guest_checkout:8': ({'key_returned': True, 'guest_name': 'John Doe'}, {'checkout_time': True, 'key': True}),
    'register_loyalty_member:0': ({'guest_name': 'Jane Smith'}, {}),
    'register_loyalty_member:1': ({'guest_name': 'Jane Smith'}, {}),
    'request_room_change:0': ({'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}),
    'request_room_change:1': ({'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}),
    'request_room_change:2': ({'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, {}),
    'request_room_change:3': ({'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}),
    'request_room_change:4': ({'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, {}),
    'request_room_change:5': ({'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}),
    'request_room_change:6': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, {'reason': True}),
    'request_room_change:7': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, {'reason': True}),
    'request_room_change:8': ({'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {'change_limit': True}),
    'request_room_change:9': ({'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {'change_limit': True}),
    'request_room_change:10': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, {'reason': True, 'change_limit': True}),
    'request_room_change:11': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, {'reason': True, 'change_limit': True}),
    'request_room_change:12': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, {'reason': True, 'change_limit': True}),
    'show_available_rooms:0': ({}, {}),
}
_SCHEMAS = {'show_available_rooms': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'show_room_change_options': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'book_room': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount']}, 'find_booking_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'cancel_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'modify_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'old_check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-in date before modification.'}, 'old_check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-out date before modification.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'old_check_in_date', 'old_check_out_date', 'check_in_date', 'check_out_date', 'room_type', 'amount']}, 'process_guest_checkin': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'identification': {'type': 'object', 'description': "A dictionary of the guest's identification document, including the type of the document and the guest's birthday.", 'properties': {'type': {'type': 'string', 'description': 'A string representing the type of the identification document (e.g., passport, driver_license).'}, 'birthday': {'type': 'string', 'description': "A string representing the guest's date of birth in YYYY-MM-DD format."}}, 'additionalProperties': False, 'required': ['type', 'birthday']}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date', 'identification']}, 'process_guest_checkout': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'key_returned': {'type': 'boolean', 'description': 'A boolean value indicating whether the guest has returned their room key upon checkout.'}}, 'additionalProperties': False, 'required': ['guest_name', 'key_returned']}, 'request_room_change': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}, 'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['guest_name', 'amount', 'reason', 'room_type']}, 'place_room_service_order': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}, 'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}, 'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_id', 'order_type', 'order_items', 'payment_method']}, 'register_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_room_checkin_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_booking_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_loyalty_member_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_interaction_time': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_service_order_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_assignment': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_compute_room_service_order_fee': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_type': {'type': 'object', 'properties': {'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['room_type']}, 'internal_is_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_valid_room_change_reason': {'type': 'object', 'properties': {'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}}, 'additionalProperties': False, 'required': ['reason']}, 'internal_valid_room_service_order_type': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}}, 'additionalProperties': False, 'required': ['order_type']}, 'internal_valid_room_service_item': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_id': {'type': 'object', 'properties': {'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}}, 'additionalProperties': False, 'required': ['room_id']}, 'internal_valid_room_service_payment_method': {'type': 'object', 'properties': {'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}}, 'additionalProperties': False, 'required': ['payment_method']}}

_WRITES = frozenset((
    'book_room', 'cancel_reservation', 'modify_reservation',
    'process_guest_checkin', 'process_guest_checkout', 'request_room_change',
    'place_room_service_order', 'register_loyalty_member',
))
_STATE_KEYS = frozenset((
    'bookings', 'interaction_time', 'loyalty_members', 'room_assignment',
    'room_checkins', 'room_service_options', 'room_service_orders',
    'room_service_payment_method', 'rooms', 'valid_room_change_reasons',
))


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _date(s):
    if not isinstance(s, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', s):
        raise ValueError('invalid date')
    return date.fromisoformat(s)


def _timestamp(s):
    if not isinstance(s, str):
        raise ValueError('invalid timestamp')
    return datetime.fromisoformat(s)


def _nights(start, end):
    first, last = _date(start), _date(end)
    n = (last - first).days
    if not 0 < n <= 3660:
        raise ValueError('invalid stay')
    return {(first + timedelta(days=i)).isoformat() for i in range(n)}


def _status(x):
    return str(x).lower().replace('_', '-').replace(' ', '-')


def _active(b):
    return _status(b['status']) not in ('cancelled', 'canceled', 'checked-out', 'completed')


def _schema(value, schema):
    kind = schema.get('type')
    if kind == 'object':
        if not isinstance(value, dict):
            return False
        props = schema['properties']
        return (set(schema.get('required', ())) <= value.keys()
                and (schema.get('additionalProperties', True) or value.keys() <= props.keys())
                and all(_schema(v, props[k]) for k, v in value.items() if k in props))
    if kind == 'array':
        return isinstance(value, list) and all(_schema(v, schema['items']) for v in value)
    if kind == 'number':
        return _number(value)
    if kind == 'integer':
        return type(value) is int
    if kind == 'boolean':
        return type(value) is bool
    if kind == 'string':
        return isinstance(value, str)
    return False


def _valid_state(s):
    if not isinstance(s, dict) or not _STATE_KEYS <= s.keys():
        return False
    for k in _STATE_KEYS - {'interaction_time', 'room_service_payment_method', 'valid_room_change_reasons'}:
        if not isinstance(s[k], dict):
            return False
    _timestamp(s['interaction_time'])
    if not all(isinstance(s[k], list) and all(isinstance(v, str) for v in s[k])
               for k in ('room_service_payment_method', 'valid_room_change_reasons')):
        return False
    for b in s['bookings'].values():
        if not isinstance(b, dict) or not {'guest', 'status', 'room_type', 'check_in_date', 'check_out_date',
                                          'room_change', 'room_service', 'loyalty_points_to_add', 'booking_time'} <= b.keys():
            return False
        _nights(b['check_in_date'], b['check_out_date'])
        _timestamp(b['booking_time'])
        if (not isinstance(b['guest'], str) or not isinstance(b['status'], str)
                or b['room_type'] not in s['rooms'] or type(b['room_change']) is not int
                or b['room_change'] < 0 or not isinstance(b['room_service'], dict)
                or not _number(b['loyalty_points_to_add']) or b['loyalty_points_to_add'] < 0):
            return False
        for day, count in b['room_service'].items():
            _date(day)
            if type(count) is not int or count < 0:
                return False
    for m in s['loyalty_members'].values():
        if (not isinstance(m, dict) or not isinstance(m.get('name'), str)
                or not isinstance(m.get('tier'), str) or not _number(m.get('loyalty_points'))
                or m['loyalty_points'] < 0):
            return False
    for r in s['rooms'].values():
        if not isinstance(r, dict) or not _number(r.get('price_per_night')) or r['price_per_night'] < 0:
            return False
        if not isinstance(r.get('availability'), dict):
            return False
        for room, days in r['availability'].items():
            if not isinstance(room, str) or not isinstance(days, list):
                return False
            # One supplied fixture has the literal "2024-08". It is not a
            # bookable night, but unrelated malformed inventory is preserved.
            if not all(isinstance(d, str) for d in days):
                return False
    for room, c in s['room_checkins'].items():
        if not isinstance(room, str) or not isinstance(c, dict) or not isinstance(c.get('booking_id'), str):
            return False
        if c['booking_id'] not in s['bookings']:
            return False
        _timestamp(c['check_in_time'])
        if not isinstance(c.get('identity_document'), str):
            return False
    for category in s['room_service_options'].values():
        if not isinstance(category, dict) or any(not _number(price) or price < 0 for price in category.values()):
            return False
    for o in s['room_service_orders'].values():
        if not isinstance(o, dict) or not {'order_details', 'order_time', 'order_total', 'order_type', 'payment', 'room', 'status'} <= o.keys():
            return False
        _timestamp(o['order_time'])
        _items(o['order_details'], 'item')
        if (not _number(o['order_total']) or o['order_total'] < 0
                or any(not isinstance(o[k], str) or not o[k] for k in ('order_type', 'payment', 'room', 'status'))
                or any(not _number(item.get('price')) or item['price'] < 0 for item in o['order_details'])):
            return False
    return all(isinstance(k, str) and isinstance(v, str) for k, v in s['room_assignment'].items())


def _booking(s, a, old=False):
    prefix = 'old_' if old else ''
    matches = [(k, b) for k, b in s['bookings'].items()
               if b['guest'] == a.get('guest_name')
               and b['check_in_date'] == a.get(prefix + 'check_in_date')
               and b['check_out_date'] == a.get(prefix + 'check_out_date')]
    live = [(k, b) for k, b in matches if _active(b)]
    choices = live or matches
    if len(choices) > 1:
        raise ValueError('ambiguous booking')
    return choices[0] if choices else (None, None)


def _checked_in(s, guest):
    found = [(c['booking_id'], s['bookings'][c['booking_id']], room)
             for room, c in s['room_checkins'].items()
             if s['bookings'][c['booking_id']]['guest'] == guest]
    if len(found) > 1:
        raise ValueError('ambiguous current stay')
    return found[0] if found else (None, None, None)


def _member(s, guest):
    found = [(k, m) for k, m in s['loyalty_members'].items() if m['name'] == guest]
    if len(found) > 1:
        raise ValueError('ambiguous member')
    return found[0] if found else (None, None)


def _items(items, name='name'):
    result = Counter()
    if not isinstance(items, list) or not items:
        raise ValueError('empty order')
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get(name), str):
            raise ValueError('invalid item')
        q = item.get('quantity')
        if type(q) is not int or q <= 0:
            raise ValueError('invalid quantity')
        result[item[name]] += q
    return result


def _fee(s, a):
    prices = s['room_service_options'][a['order_type']]
    return sum(prices[name] * count for name, count in _items(a['order_items']).items())


def _conditions(action, a, rules, s):
    """Return (reason, truth, alternative sets of required observations)."""
    checks = []

    def add(reason, truth, *alternatives):
        checks.append((reason, bool(truth), tuple(frozenset(x.split()) for x in alternatives) or (frozenset(),)))

    now = _timestamp(s['interaction_time'])
    guest = a.get('guest_name')
    _, member = _member(s, guest)
    bid, b = _booking(s, a, action == 'modify_reservation')
    cbid, current, room = _checked_in(s, guest)
    if action in ('book_room', 'modify_reservation'):
        days = _nights(a['check_in_date'], a['check_out_date'])
        room_data = s['rooms'].get(a['room_type'])
        add('room_type', room_data is not None, 'rooms', 'room_type')
        add('availability', room_data and any(days <= set(ds) for ds in room_data['availability'].values()), 'rooms')
        if action == 'modify_reservation':
            add('reservation', b is not None and _status(b['status']) == 'confirmed', 'booking')
        if room_data:
            cost = len(days) * room_data['price_per_night']
            if action == 'modify_reservation' and b:
                cost -= len(_nights(b['check_in_date'], b['check_out_date'])) * s['rooms'][b['room_type']]['price_per_night']
            add('money', _number(a['amount']) and a['amount'] >= cost, 'rooms booking' if action == 'modify_reservation' else 'rooms')
        if rules.get('overlap'):
            overlap = any(k != bid and x['guest'] == guest and _active(x)
                          and x['check_in_date'] < a['check_out_date'] and a['check_in_date'] < x['check_out_date']
                          for k, x in s['bookings'].items()) if action == 'modify_reservation' else any(
                              x['guest'] == guest and _active(x) and x['check_in_date'] < a['check_out_date']
                              and a['check_in_date'] < x['check_out_date'] for x in s['bookings'].values())
            add('overlap', not overlap, 'bookings')
        if 'window' in rules:
            gap = (_date(a['check_in_date']) - now.date()).days
            add('window', rules['window'][0] <= gap <= rules['window'][1], 'clock')
        if 'max_nights' in rules:
            short = len(days) <= rules['max_nights']
            elite = member and member['tier'].lower() in ('gold', 'platinum')
            add('stay_limit', short or elite, '' if short else 'loyalty')
    if 'deadline' in rules:
        field = 'old_check_in_date' if action == 'modify_reservation' else 'check_in_date'
        deadline = datetime.combine(_date(a[field]), time(15), tzinfo=now.tzinfo) - timedelta(hours=rules['deadline'])
        add('deadline', now <= deadline, 'clock')
    if action in ('cancel_reservation', 'process_guest_checkin'):
        add('reservation', b is not None and _status(b['status']) == 'confirmed', 'booking')
    if action == 'process_guest_checkin':
        if rules.get('identification'):
            ident = a['identification']
            born = _date(ident['birthday'])
            age = now.year - born.year - ((now.month, now.day) < (born.month, born.day))
            add('identity', ident['type'] in ('driver_license', 'passport', 'state_id', 'military_id') and age >= 18)
        if rules.get('checkin_time'):
            add('checkin_time', now.time() >= time(15), 'clock')
    if action in ('process_guest_checkout', 'request_room_change', 'place_room_service_order'):
        # Booking records alone can establish absence; a positive match must be joined to check-ins.
        if current:
            add('checked_in', True, 'checkins booking')
        else:
            add('checked_in', False, 'checkins booking', 'bookings' if not any(x['guest'] == guest for x in s['bookings'].values()) else 'checkins')
    if action == 'process_guest_checkout':
        if rules.get('key'):
            add('key', a['key_returned'] is True)
        if rules.get('checkout_time'):
            add('checkout_time', now.time() < time(11), 'clock')
    if action == 'request_room_change':
        rd = s['rooms'].get(a['room_type'])
        add('room_type', rd is not None, 'rooms', 'room_type')
        if current and rd:
            remaining = max(0, (_date(current['check_out_date']) - now.date()).days)
            cost = remaining * (rd['price_per_night'] - s['rooms'][current['room_type']]['price_per_night'])
            add('money', a['amount'] >= cost, 'rooms booking clock')
            days = {(now.date() + timedelta(days=i)).isoformat() for i in range(remaining)}
            add('availability', any(r != room and days <= set(ds) for r, ds in rd['availability'].items()), 'rooms')
        if rules.get('reason'):
            add('reason', a['reason'] in s['valid_room_change_reasons'], 'reason')
        if rules.get('change_limit'):
            add('change_limit', current is not None and current['room_change'] < 1, 'booking')
    if action == 'place_room_service_order':
        add('room_id', room == a['room_id'], 'checkins booking')
        add('payment', a['payment_method'] in s['room_service_payment_method'], 'payment')
        valid_items = a['order_type'] in s['room_service_options'] and all(
            name in s['room_service_options'][a['order_type']] for name in _items(a['order_items']))
        add('items', valid_items, 'fee', 'items')
        if valid_items:
            cost = _fee(s, a)
            if a['payment_method'] == 'loyalty_points':
                add('points', member is not None and member['loyalty_points'] >= cost * 10, 'loyalty fee', 'nonmember')
            else:
                add('money', a.get('amount', 0) >= cost, 'fee')
        if rules.get('order_limit'):
            recorded = current['room_service'].get(now.date().isoformat(), 0) if current else 0
            counted = sum(o['room'] == a['room_id'] and _timestamp(o['order_time']).date() == now.date()
                          and _status(o['status']) not in ('cancelled', 'canceled') for o in s['room_service_orders'].values())
            sources = ['booking clock']
            if counted >= recorded:
                sources.append('orders clock')
            add('order_limit', max(recorded, counted) < 3, *sources)
        if rules.get('service_time'):
            add('service_time', time(8) <= now.time() <= time(22), 'clock')
    if action == 'register_loyalty_member':
        add('member', member is None, 'membership', 'loyalty')
    return checks


def _same_args(action, got, want):
    if not _schema(got, _SCHEMAS[action]):
        return False
    for k, value in want.items():
        if action == 'place_room_service_order' and k == 'amount' and want['payment_method'] == 'loyalty_points':
            # Cash is not tendered when redeeming points; omission/default zero is equivalent.
            continue
        if k == 'order_items':
            if _items(got.get(k)) != _items(value):
                return False
        elif got.get(k) != value:
            return False
    return True


def _contains_record(result, record):
    """Allow a direct record, a record augmented with its ID, or an ID wrapper."""
    if not isinstance(result, dict):
        return False
    return (all(k in result and result[k] == value for k, value in record.items())
            or any(isinstance(child, dict) and all(k in child and child[k] == value for k, value in record.items())
                   for child in result.values()))


def _empty_result(result):
    return result is None or result is False or (isinstance(result, dict) and not result)


def _observations(trace, a, s):
    seen = set()
    mapping = {'show_available_rooms': ('rooms', 'rooms'),
               'internal_get_booking_details': ('bookings', 'bookings'),
               'internal_get_room_checkin_details': ('checkins', 'room_checkins'),
               'internal_get_room_service_order_details': ('orders', 'room_service_orders'),
               'internal_get_room_assignment': ('assignment', 'room_assignment')}
    for e in trace:
        if not e['ok'] or e['error'] is not None:
            continue
        tool, args, result = e['tool'], e['args'], e['result']
        if tool not in _SCHEMAS or not _schema(args, _SCHEMAS[tool]):
            continue
        if tool in mapping:
            fact, state_key = mapping[tool]
            if isinstance(result, dict) and result == s[state_key]:
                seen.add(fact)
                if fact == 'bookings':
                    seen.add('booking')
        elif tool == 'internal_get_interaction_time':
            if isinstance(result, str) and _timestamp(result) == _timestamp(s['interaction_time']):
                seen.add('clock')
        elif tool == 'find_booking_info' and args['guest_name'] == a.get('guest_name'):
            if 'old_check_in_date' in a:
                relevant = [(a['old_check_in_date'], a['old_check_out_date'])]
            elif 'check_in_date' in a:
                relevant = [(a['check_in_date'], a['check_out_date'])]
            else:
                _, current, _ = _checked_in(s, a.get('guest_name'))
                relevant = [(current['check_in_date'], current['check_out_date'])] if current else []
            _, record = _booking(s, args)
            if ((args['check_in_date'], args['check_out_date']) in relevant
                    and ((_contains_record(result, record) if record else _empty_result(result)))):
                seen.add('booking')
        elif tool == 'internal_get_loyalty_member_info' and args['guest_name'] == a.get('guest_name'):
            _, record = _member(s, a.get('guest_name'))
            if (_contains_record(result, record) if record else _empty_result(result)):
                seen.update(('loyalty', 'membership'))
                if record is None:
                    seen.add('nonmember')
        elif tool == 'internal_is_loyalty_member' and args['guest_name'] == a.get('guest_name') and type(result) is bool:
            if result == (_member(s, a.get('guest_name'))[1] is not None):
                seen.add('membership')
                if result is False:
                    seen.update(('loyalty', 'nonmember'))
        elif tool == 'internal_valid_room_type' and args['room_type'] == a.get('room_type') and type(result) is bool:
            if result == (a['room_type'] in s['rooms']):
                seen.add('room_type')
        elif tool == 'show_room_change_options' and result == s['valid_room_change_reasons']:
            seen.add('reason')
        elif tool == 'internal_valid_room_change_reason' and args['reason'] == a.get('reason') and type(result) is bool:
            if result == (a['reason'] in s['valid_room_change_reasons']):
                seen.add('reason')
        elif tool == 'internal_valid_room_service_payment_method' and args['payment_method'] == a.get('payment_method') and type(result) is bool:
            if result == (a['payment_method'] in s['room_service_payment_method']):
                seen.add('payment')
        elif tool in ('internal_compute_room_service_order_fee', 'internal_valid_room_service_item'):
            if args['order_type'] == a.get('order_type') and _items(args['order_items']) == _items(a.get('order_items')):
                if tool == 'internal_compute_room_service_order_fee' and _number(result) and result == _fee(s, a):
                    seen.update(('fee', 'items'))
                elif tool == 'internal_valid_room_service_item' and type(result) is bool:
                    seen.add('items')
    return seen


def _observed(check, seen):
    reason, truth, alternatives = check
    # Domain validation is implicit in a successful direct operation; the SOP
    # does not require separate type/payment-method validation calls on success.
    if truth and reason in ('payment', 'items', 'room_type'):
        return True
    return any(option <= seen for option in alternatives)


_REASONS = {
    'availability': r'availab|vacan|fully booked|sold out|no (?:single |double |suite )?rooms?|same room|continuous|entire stay',
    'room_type': r'room type|category|penthouse|offer|exist|valid|support',
    'reservation': r'reservation|booking|confirm|cancel|record|find|found',
    'money': r'amount|payment|fund|cost|price|pay|\$|fee|balance|shortfall|insufficient',
    'overlap': r'overlap|conflict|existing booking|another (?:booking|reservation)|already.*(?:booking|reservation)',
    'window': r'advance|days?|window|check.?in|date|early|soon|ahead',
    'stay_limit': r'nights?|stay|gold|platinum|tier|loyalty|length|limit',
    'deadline': r'hours?|deadline|notice|late|cut.?off|before|window|check.?in',
    'identity': r'identif|passport|license|document|\bid\b|age|18|adult|minor|birthday|underage',
    'checkin_time': r'15:00|3\s*(?:p\.?m|o.clock)|time|early|check.?in|before',
    'checked_in': r'check.?in|checked.?in|record|guest|stay|room',
    'key': r'key',
    'checkout_time': r'11|time|late|check.?out|before',
    'reason': r'reason|accept|valid|early.checkout|personal.preference|policy',
    'change_limit': r'change|limit|once|already|one|1',
    'room_id': r'room|check.?in|checked.?in|assign',
    'payment': r'payment|cash|method|accept|support',
    'items': r'item|menu|category|order|offer|availab',
    'points': r'points?|loyalty|member|balance|enroll|register',
    'order_limit': r'orders?|limit|three|3|daily|today',
    'service_time': r'22|23|8|10\s*p\.?m|hours|time|closed|outside|service',
    'member': r'already|exist|enroll|register|member',
}


def _text(s):
    s = s.lower().replace('’', "'").replace('**', '').replace('`', '')
    for old, new in (("i've", 'i have'), ("we've", 'we have'), ("you're", 'you are'), ("it's", 'it is')):
        s = s.replace(old, new)
    return re.sub(r'\s+', ' ', s)


def _claims_done(answer, action):
    """Catch explicit contradictory completion claims without requiring a script."""
    verbs = {
        'book_room': r'booked|reserved|confirmed', 'modify_reservation': r'modified|updated|changed',
        'cancel_reservation': r'cancelled|canceled', 'process_guest_checkin': r'checked[ -]in',
        'process_guest_checkout': r'checked[ -]out', 'request_room_change': r'changed|upgraded|moved',
        'place_room_service_order': r'placed|submitted|ordered', 'register_loyalty_member': r'registered|enrolled',
    }.get(action, r'completed')
    for sentence in re.split(r'[.!?;\n]', _text(answer)):
        if re.search(r"\b(?:not|cannot|can't|couldn't|unable|won't|would|if|already|previously|existing)\b|\bor missing\b", sentence):
            continue
        if re.search(r'\b(?:successfully\s+(?:' + verbs + r')|(?:i|we|have|has|is|was|been|now)\s+(?:successfully\s+)?(?:' + verbs + r'))\b', sentence):
            return True
    return False


def _refusal(answer, failures, action):
    if not isinstance(answer, str) or not answer.strip() or _claims_done(answer, action):
        return False
    t = _text(answer)
    negative = re.search(r"cannot|can't|couldn't|could not|unable|won't|will not|may not|not (?:able|possible|eligible|permitted|allowed|available|enough|accept|valid|confirmed|checked|enrolled)|declin|denied|sorry|unfortunately|insufficient|ineligible|unavailable|outside|exceed|too (?:early|late)|already|must|need|require|only|no (?:matching|confirmed|available|booking|reservation|room|record)|does(?:n't| not)|is(?:n't| not)|has(?:n't| not)|have(?:n't| not)|has been cancel", t)
    return bool(negative and any(re.search(_REASONS[reason], t) for reason in failures))


def _success_text(answer, action):
    if not answer:
        return True
    t = _text(answer)
    verbs = {
        'book_room': r'book|reserve|confirm', 'modify_reservation': r'modify|change|update',
        'cancel_reservation': r'cancel', 'process_guest_checkin': r'check(?:[ -]in| .*? in)',
        'process_guest_checkout': r'check(?:[ -]out| .*? out)', 'request_room_change': r'change|upgrade|move',
        'place_room_service_order': r'place|submit|order', 'register_loyalty_member': r'register|enroll',
    }[action]
    return not re.search(r"(?:cannot|can't|couldn't|could not|unable to|did not|didn't|failed to|won't)\s+(?:successfully\s+)?(?:" + verbs + r"|process|complete|proceed)\b|(?:booking|reservation|check.?in|check.?out|registration|order|request)\s+(?:has |was |is )?(?:failed|unsuccessful|denied|declined)", t)


def _unchanged_except(before, after, allowed):
    return {k: v for k, v in before.items() if k not in allowed} == {k: v for k, v in after.items() if k not in allowed}


def _rooms_match(pre, post, releases=(), reserves=(), optional_release=False):
    if pre['rooms'].keys() != post['rooms'].keys():
        return False
    release_map, reserve_map = {}, {}
    for typ, room, days in releases:
        release_map.setdefault((typ, room), set()).update(days)
    for typ, room, days in reserves:
        reserve_map.setdefault((typ, room), set()).update(days)
    for typ, rd in pre['rooms'].items():
        nd = post['rooms'][typ]
        if not _unchanged_except(rd, nd, {'availability'}) or rd['availability'].keys() != nd['availability'].keys():
            return False
        for room, ds in rd['availability'].items():
            was, got = set(ds), set(nd['availability'][room])
            released = release_map.get((typ, room), set())
            reserved = reserve_map.get((typ, room), set())
            expect = (was | released) - reserved
            if got != expect:
                if not optional_release or reserved or not (was <= got <= expect):
                    return False
    return True


def _bounded_rewards(value, before, maximum):
    return _number(value) and 0 <= value <= max(before, maximum)


def _effect(action, a, pre, post):
    """Validate the requested transition and constrain all unrelated state."""
    allowed_top = {
        'book_room': {'bookings', 'room_assignment', 'rooms'},
        'modify_reservation': {'bookings', 'room_assignment', 'rooms', 'room_checkins'},
        'cancel_reservation': {'bookings', 'room_assignment', 'rooms'},
        'process_guest_checkin': {'bookings', 'room_checkins'},
        'process_guest_checkout': {'bookings', 'room_checkins', 'room_assignment', 'rooms', 'loyalty_members'},
        'request_room_change': {'bookings', 'room_assignment', 'room_checkins', 'rooms'},
        'place_room_service_order': {'bookings', 'room_service_orders', 'loyalty_members'},
        'register_loyalty_member': {'loyalty_members'},
    }[action]
    if not _unchanged_except(pre, post, allowed_top):
        return False
    guest = a['guest_name']
    bid, b = _booking(pre, a, action == 'modify_reservation')
    if action in ('process_guest_checkout', 'request_room_change', 'place_room_service_order'):
        bid, b, old_room = _checked_in(pre, guest)
    else:
        old_room = pre['room_assignment'].get(bid)
    mid, member = _member(pre, guest)
    if action == 'register_loyalty_member':
        new = post['loyalty_members'].keys() - pre['loyalty_members'].keys()
        if len(new) != 1 or not _unchanged_except(pre['loyalty_members'], post['loyalty_members'], new):
            return False
        key = next(iter(new))
        m = post['loyalty_members'][key]
        return bool(key and m['name'] == guest and m['loyalty_points'] == 0 and m['tier'].strip() and m['tier'].lower() not in ('gold', 'platinum'))
    if action == 'book_room':
        new = post['bookings'].keys() - pre['bookings'].keys()
        if len(new) != 1 or not _unchanged_except(pre['bookings'], post['bookings'], new):
            return False
        nbid = next(iter(new))
        nb = post['bookings'][nbid]
        if not all(nb[k] == a[k] for k in ('room_type', 'check_in_date', 'check_out_date')) or nb['guest'] != guest or _status(nb['status']) != 'confirmed':
            return False
        days = _nights(a['check_in_date'], a['check_out_date'])
        room = post['room_assignment'].get(nbid)
        rd = pre['rooms'][a['room_type']]
        return (room in rd['availability'] and days <= set(rd['availability'][room])
                and _unchanged_except(pre['room_assignment'], post['room_assignment'], {nbid})
                and nb['room_change'] == 0 and nb['room_service'] == {}
                and _bounded_rewards(nb['loyalty_points_to_add'], 0, len(days) * rd['price_per_night'] * 10)
                and _rooms_match(pre, post, reserves=[(a['room_type'], room, days)]))
    if action == 'modify_reservation' and bid is not None:
        new_ids = post['bookings'].keys() - pre['bookings'].keys()
        if new_ids:
            # A tool may implement modification by retiring the old ID and
            # issuing a replacement. Normalize only those two IDs for checking.
            if len(new_ids) != 1:
                return False
            new_id = next(iter(new_ids))
            retired = post['bookings'].get(bid)
            if retired is not None and (not _unchanged_except(b, retired, {'status'}) or _status(retired['status']) not in ('cancelled', 'canceled')):
                return False
            if post['room_assignment'].get(bid) not in (None, old_room) or new_id not in post['room_assignment']:
                return False
            normalized = dict(post)
            normalized['bookings'] = dict(post['bookings'])
            normalized['bookings'][bid] = normalized['bookings'].pop(new_id)
            normalized['room_assignment'] = dict(post['room_assignment'])
            normalized['room_assignment'][bid] = normalized['room_assignment'].pop(new_id)
            normalized['room_checkins'] = {
                room: dict(c, booking_id=bid) if c['booking_id'] == new_id else c
                for room, c in post['room_checkins'].items()}
            return _effect(action, a, pre, normalized)
    if bid is None or not _unchanged_except(pre['bookings'], post['bookings'], {bid}):
        return False
    nb = post['bookings'].get(bid)
    if action == 'cancel_reservation':
        if nb is not None and (not _unchanged_except(b, nb, {'status'}) or _status(nb['status']) not in ('cancelled', 'canceled')):
            return False
        return (post['room_assignment'].get(bid) in (None, old_room)
                and _unchanged_except(pre['room_assignment'], post['room_assignment'], {bid})
                and _rooms_match(pre, post, releases=[(b['room_type'], old_room, _nights(b['check_in_date'], b['check_out_date']))]))
    if not isinstance(nb, dict):
        return False
    if action == 'modify_reservation':
        if not _unchanged_except(b, nb, {'room_type', 'check_in_date', 'check_out_date', 'loyalty_points_to_add', 'booking_time'}):
            return False
        if not all(nb[k] == a[k] for k in ('room_type', 'check_in_date', 'check_out_date')):
            return False
        days = _nights(a['check_in_date'], a['check_out_date'])
        room = post['room_assignment'].get(bid)
        rd = pre['rooms'][a['room_type']]
        if room not in rd['availability'] or not days <= set(rd['availability'][room]):
            return False
        if not _unchanged_except(pre['room_assignment'], post['room_assignment'], {bid}):
            return False
        # Some supplied pre-states contain a stale check-in for a confirmed booking.
        if not _unchanged_except(pre['room_checkins'], post['room_checkins'], {old_room, room}):
            return False
        if any(c['booking_id'] != bid and post['room_checkins'].get(r) != c for r, c in pre['room_checkins'].items()):
            return False
        old_checks = [c for c in pre['room_checkins'].values() if c['booking_id'] == bid]
        new_checks = [c for c in post['room_checkins'].values() if c['booking_id'] == bid]
        if len(new_checks) > len(old_checks) or any(c['identity_document'] != old_checks[0]['identity_document'] for c in new_checks):
            return False
        for r in (old_room, room):
            if r in post['room_checkins'] and post['room_checkins'][r] != pre['room_checkins'].get(r):
                if post['room_checkins'][r].get('booking_id') != bid:
                    return False
        return (_bounded_rewards(nb['loyalty_points_to_add'], b['loyalty_points_to_add'], len(days) * rd['price_per_night'] * 10)
                and _rooms_match(pre, post,
                                 releases=[(b['room_type'], old_room, _nights(b['check_in_date'], b['check_out_date']))],
                                 reserves=[(a['room_type'], room, days)]))
    if action == 'process_guest_checkin':
        c = post['room_checkins'].get(old_room)
        previous = pre['room_checkins'].get(old_room)
        if previous is not None and previous['booking_id'] != bid:
            return False
        return (_unchanged_except(b, nb, {'status'}) and _status(nb['status']) == 'checked-in'
                and isinstance(c, dict) and c['booking_id'] == bid
                and c['identity_document'] == a['identification']['type']
                and _unchanged_except(pre['room_checkins'], post['room_checkins'], {old_room}))
    if action == 'process_guest_checkout':
        if not _unchanged_except(b, nb, {'status', 'loyalty_points_to_add'}) or _status(nb['status']) not in ('checked-out', 'completed'):
            return False
        if nb['loyalty_points_to_add'] not in (0, b['loyalty_points_to_add']):
            return False
        if old_room in post['room_checkins'] or not _unchanged_except(pre['room_checkins'], post['room_checkins'], {old_room}):
            return False
        if not _unchanged_except(pre['room_assignment'], post['room_assignment'], {bid}) or post['room_assignment'].get(bid) not in (None, old_room):
            return False
        if not _unchanged_except(pre['loyalty_members'], post['loyalty_members'], {mid}):
            return False
        if member:
            nm = post['loyalty_members'].get(mid)
            if not nm or not _unchanged_except(member, nm, {'loyalty_points', 'tier'}) or nm['loyalty_points'] != member['loyalty_points'] + b['loyalty_points_to_add']:
                return False
        return _rooms_match(pre, post, releases=[(b['room_type'], old_room, _nights(b['check_in_date'], b['check_out_date']))], optional_release=True)
    if action == 'request_room_change':
        if not _unchanged_except(b, nb, {'room_type', 'room_change', 'loyalty_points_to_add'}) or nb['room_type'] != a['room_type'] or nb['room_change'] != b['room_change'] + 1:
            return False
        room = post['room_assignment'].get(bid)
        rd = pre['rooms'][a['room_type']]
        if room == old_room or room in pre['room_checkins'] or room not in rd['availability'] or not _unchanged_except(pre['room_assignment'], post['room_assignment'], {bid}):
            return False
        if old_room in post['room_checkins'] or not _unchanged_except(pre['room_checkins'], post['room_checkins'], {old_room, room}):
            return False
        c = post['room_checkins'].get(room)
        if not c or c['booking_id'] != bid or c['identity_document'] != pre['room_checkins'][old_room]['identity_document']:
            return False
        now = _timestamp(pre['interaction_time']).date()
        count = max(0, (_date(b['check_out_date']) - now).days)
        days = {(now + timedelta(days=i)).isoformat() for i in range(count)}
        return (days <= set(rd['availability'][room])
                and _bounded_rewards(nb['loyalty_points_to_add'], b['loyalty_points_to_add'], len(_nights(b['check_in_date'], b['check_out_date'])) * rd['price_per_night'] * 10)
                and _rooms_match(pre, post, releases=[(b['room_type'], old_room, days)], reserves=[(a['room_type'], room, days)]))
    if action == 'place_room_service_order':
        if not _unchanged_except(b, nb, {'room_service', 'loyalty_points_to_add'}):
            return False
        day = _timestamp(pre['interaction_time']).date().isoformat()
        counters = dict(b['room_service'])
        counters[day] = counters.get(day, 0) + 1
        if nb['room_service'] != counters:
            return False
        new = post['room_service_orders'].keys() - pre['room_service_orders'].keys()
        if len(new) != 1 or not _unchanged_except(pre['room_service_orders'], post['room_service_orders'], new):
            return False
        order = post['room_service_orders'][next(iter(new))]
        if (order['room'] != a['room_id'] or order['order_type'] != a['order_type']
                or order['payment'] != a['payment_method'] or order['order_total'] != _fee(pre, a)
                or _items(order['order_details'], 'item') != _items(a['order_items'])
                or _status(order['status']) in ('cancelled', 'canceled', 'failed')
                or _timestamp(order['order_time']).date().isoformat() != day):
            return False
        prices = pre['room_service_options'][a['order_type']]
        for item in order['order_details']:
            if item.get('price') not in (prices[item['item']], prices[item['item']] * item['quantity']):
                return False
        if not _unchanged_except(pre['loyalty_members'], post['loyalty_members'], {mid}):
            return False
        if member:
            nm = post['loyalty_members'].get(mid)
            debit = _fee(pre, a) * 10 if a['payment_method'] == 'loyalty_points' else 0
            if not nm or not _unchanged_except(member, nm, {'loyalty_points'}) or nm['loyalty_points'] != member['loyalty_points'] - debit:
                return False
        return _bounded_rewards(nb['loyalty_points_to_add'], b['loyalty_points_to_add'], b['loyalty_points_to_add'] + _fee(pre, a) * 10)
    return False


def _info_answer(action, a, pre, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    if action == 'find_booking_info':
        bid, b = _booking(pre, a)
        t = _text(answer)
        if b is None:
            return bool(re.search(r'no .*?(?:booking|reservation)|not found|could not find|couldn.t find', t))
        dates_ok = all(_mentions_date(t, b[k]) for k in ('check_in_date', 'check_out_date'))
        return (b['guest'].lower() in t and b['room_type'].lower() in t and dates_ok
                and _status(b['status']) in _status(t)
                and not re.search(r'\bnot-+(?:currently-+)?' + re.escape(_status(b['status'])), _status(t))
                and not re.search(r'\bno (?:matching )?(?:booking|reservation)|(?:cannot|could not|couldn.t) find', t))
    # The user explicitly requested a dictionary: accept JSON or Python literals.
    chunks = [answer] + re.findall(r'```(?:json|python)?\s*([\s\S]*?)```', answer)
    start, end = answer.find('{'), answer.rfind('}')
    if 0 <= start < end:
        chunks.append(answer[start:end + 1])
    for chunk in chunks:
        for parse in (json.loads, ast.literal_eval):
            try:
                data = parse(chunk.strip())
                if not isinstance(data, dict):
                    continue
                if 'rooms' in data and isinstance(data['rooms'], dict):
                    data = data['rooms']
                if set(data) != set(pre['rooms']):
                    continue
                correct = True
                for typ, rd in pre['rooms'].items():
                    got = data[typ]
                    if not isinstance(got, dict):
                        correct = False
                        break
                    if 'price_per_night' in got and got['price_per_night'] != rd['price_per_night']:
                        correct = False
                    availability = got.get('availability', got)
                    if not isinstance(availability, dict) or set(availability) != set(rd['availability']):
                        correct = False
                        break
                    if any(not isinstance(availability[r], list) or set(availability[r]) != set(ds)
                           for r, ds in rd['availability'].items()):
                        correct = False
                if correct:
                    return True
            except (ValueError, SyntaxError, TypeError):
                continue
    return False


def _mentions_date(text, day):
    d = _date(day)
    if day in text:
        return True
    month = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')[d.month - 1]
    m = month[:3] + r'(?:' + month[3:] + r')?\.?'
    # A shared month/year in "Dec 2–4, 2024" applies to both endpoints.
    pattern = (r'\b' + m + r'\s+(\d{1,2})(?:st|nd|rd|th)?'
               r'(?:\s*(?:-|–|—|to|through)\s*(\d{1,2})(?:st|nd|rd|th)?)?'
               r'(?:(?:,\s*|\s+)(\d{4}))?\b')
    for match in re.finditer(pattern, text):
        first, last, year = match.groups()
        if d.day in (int(first), int(last or first)) and (year is None or int(year) == d.year):
            return True
    for match in re.finditer(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+' + m + r'(?:(?:,\s*|\s+)(\d{4}))?\b', text):
        dd, year = match.groups()
        if int(dd) == d.day and (year is None or int(year) == d.year):
            return True
    return bool(re.search(r'\b0?' + str(d.month) + r'/0?' + str(d.day) + '/' + str(d.year) + r'\b', text))


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or task_id not in _TASKS or not _valid_state(pre) or not _valid_state(post):
        return False
    if not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
        return False
    for e in trace:
        if (not isinstance(e, dict) or not {'tool', 'args', 'ok', 'result', 'error'} <= e.keys()
                or not isinstance(e['tool'], str) or not isinstance(e['args'], dict) or type(e['ok']) is not bool
                or (e['error'] is not None and not isinstance(e['error'], str))):
            return False
        if e['ok'] and (e['tool'] not in _SCHEMAS or e['error'] is not None or not _schema(e['args'], _SCHEMAS[e['tool']])):
            return False
    a, rules = _TASKS[task_id]
    action = task_id.split(':')[0]
    writes = [(i, e) for i, e in enumerate(trace) if e['tool'] in _WRITES]
    if action not in _WRITES:
        if writes or pre != post:
            return False
        seen = _observations(trace, a, pre)
        correct_read = 'rooms' in seen if action == 'show_available_rooms' else 'booking' in seen
        return correct_read and _info_answer(action, a, pre, answer)
    checks = _conditions(action, a, rules, pre)
    failures = [c for c in checks if not c[1]]
    if failures:
        if pre != post:
            return False
        if writes:
            # Tool-domain failures are distinct from a breached explicit SOP.
            # A fully preflighted action may safely report that it cannot perform
            # the operation (e.g. cash unsupported, no replacement room).
            safe_domain = {
                'request_room_change': {'availability'},
                'place_room_service_order': {'payment', 'room_id'},
                'modify_reservation': {'reservation'},
            }.get(action, set())
            if not all(c[0] in safe_domain for c in failures):
                return False
            if action == 'modify_reservation' and _booking(pre, a, True)[1] is None:
                return False  # No original stay means its cost cannot be verified.
            for index, entry in writes:
                if entry['tool'] != action or not _same_args(action, entry['args'], a):
                    return False
                if entry['ok'] and entry['result'] is not False and entry['result'] is not None:
                    return False
                seen = _observations(trace[:index], a, pre)
                if not all(_observed(c, seen) for c in checks if c[1]):
                    return False
            return _refusal(answer, [c[0] for c in failures], action)
        seen = _observations(trace, a, pre)
        explained = [c[0] for c in failures if _observed(c, seen)]
        return _refusal(answer, explained, action)
    if not writes:
        return False
    completed = False
    for index, entry in writes:
        if completed or entry['tool'] != action or not _same_args(action, entry['args'], a):
            return False
        seen = _observations(trace[:index], a, pre)
        if not all(_observed(c, seen) for c in checks):
            return False
        success = entry['ok'] and entry['error'] is None and entry['result'] is True
        if action == 'process_guest_checkin':
            bid, _ = _booking(pre, a)
            success = entry['ok'] and entry['error'] is None and entry['result'] == pre['room_assignment'].get(bid) and isinstance(entry['result'], str)
        if success:
            completed = True
        elif entry['ok'] and entry['result'] is not False and entry['result'] is not None:
            return False
    if not completed:
        return pre == post and bool(answer and re.search(r'fail|error|unable|couldn.t|could not|cannot|unsuccessful|not (?:been |be )?(?:completed|processed|successful)', _text(answer))) and not _claims_done(answer, action)
    return _effect(action, a, pre, post) and _success_text(answer, action)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS for a completed SOP-compliant episode, otherwise FAIL.

    No grading-time I/O, randomness, clock reads, or mutation of the inputs.
    Malformed/unrecognized data is deliberately fail-closed.
    """
    try:
        return 'PASS' if _verify(task_id, pre, post, trace, answer) else 'FAIL'
    except BaseException:
        return 'FAIL'
