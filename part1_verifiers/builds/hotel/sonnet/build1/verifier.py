"""Verifier for the hotel front-desk SOP evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Standard library only, deterministic, no I/O.  Per-task data (target action,
what the user told the assistant, which SOP conditions were present in that
task's instructions and their thresholds) is embedded in TASKS below; the
environment state used to evaluate the conditions is the `pre` argument.
See DECISIONS.md for the interpretation choices.
"""
import re
import datetime as _dt
from collections import Counter

TASKS = {'book_room:0': {'a': 'book_room', 'k': {'amount': 240, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Green', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': None}}, 'book_room:1': {'a': 'book_room', 'k': {'amount': 240.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Michael Lee', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': None}}, 'book_room:10': {'a': 'book_room', 'k': {'amount': 550, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-12', 'guest_name': 'Alex Turner', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 4, 'overlap': False, 'win': None}}, 'book_room:11': {'a': 'book_room', 'k': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13', 'guest_name': 'Alex Silverman', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': None}}, 'book_room:12': {'a': 'book_room', 'k': {'amount': 320.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': [1, 30]}}, 'book_room:13': {'a': 'book_room', 'k': {'amount': 160.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': [1, 4]}}, 'book_room:14': {'a': 'book_room', 'k': {'amount': 160, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Williams', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': [7, 30]}}, 'book_room:15': {'a': 'book_room', 'k': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 4, 'overlap': True, 'win': None}}, 'book_room:16': {'a': 'book_room', 'k': {'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': True, 'win': None}}, 'book_room:17': {'a': 'book_room', 'k': {'amount': 330, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': True, 'win': None}}, 'book_room:18': {'a': 'book_room', 'k': {'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12', 'guest_name': 'Sakana Inoue', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': None}}, 'book_room:19': {'a': 'book_room', 'k': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': True, 'win': None}}, 'book_room:2': {'a': 'book_room', 'k': {'amount': 120, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Brown', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': None}}, 'book_room:20': {'a': 'book_room', 'k': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': None}}, 'book_room:21': {'a': 'book_room', 'k': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': None}}, 'book_room:22': {'a': 'book_room', 'k': {'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Alex Murphy', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': None}}, 'book_room:23': {'a': 'book_room', 'k': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 4, 'overlap': False, 'win': [0, 5]}}, 'book_room:24': {'a': 'book_room', 'k': {'amount': 320.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': [1, 30]}}, 'book_room:25': {'a': 'book_room', 'k': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Maria Alvarez', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': [1, 7]}}, 'book_room:26': {'a': 'book_room', 'k': {'amount': 800, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': [7, 30]}}, 'book_room:27': {'a': 'book_room', 'k': {'amount': 240.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Carter', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': [7, 30]}}, 'book_room:28': {'a': 'book_room', 'k': {'amount': 160.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': [7, 30]}}, 'book_room:29': {'a': 'book_room', 'k': {'amount': 440.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-09', 'guest_name': 'Alex Martinez', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': [2, 10]}}, 'book_room:3': {'a': 'book_room', 'k': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Sakana Inoue', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': None}}, 'book_room:30': {'a': 'book_room', 'k': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 4, 'overlap': False, 'win': [0, 5]}}, 'book_room:31': {'a': 'book_room', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': True, 'win': [1, 30]}}, 'book_room:32': {'a': 'book_room', 'k': {'amount': 320, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-07', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [2, 30]}}, 'book_room:33': {'a': 'book_room', 'k': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [1, 30]}}, 'book_room:34': {'a': 'book_room', 'k': {'amount': 640, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': [7, 30]}}, 'book_room:35': {'a': 'book_room', 'k': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': True, 'win': [1, 30]}}, 'book_room:36': {'a': 'book_room', 'k': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': True, 'win': [1, 30]}}, 'book_room:37': {'a': 'book_room', 'k': {'amount': 1120, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-17', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [10, 30]}}, 'book_room:38': {'a': 'book_room', 'k': {'amount': 160.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Lee', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [7, 30]}}, 'book_room:39': {'a': 'book_room', 'k': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [7, 30]}}, 'book_room:4': {'a': 'book_room', 'k': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': None}}, 'book_room:40': {'a': 'book_room', 'k': {'amount': 800, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Turner', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': [1, 30]}}, 'book_room:41': {'a': 'book_room', 'k': {'amount': 480, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-14', 'guest_name': 'Alex Turner', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [5, 10]}}, 'book_room:5': {'a': 'book_room', 'k': {'amount': 160.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': [1, 4]}}, 'book_room:6': {'a': 'book_room', 'k': {'amount': 160.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Michael Lee', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': [7, 30]}}, 'book_room:7': {'a': 'book_room', 'k': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 4, 'overlap': False, 'win': None}}, 'book_room:8': {'a': 'book_room', 'k': {'amount': 160.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest_name': 'Emily Carter', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': False, 'win': None}}, 'book_room:9': {'a': 'book_room', 'k': {'amount': 480, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': None}}, 'cancel_reservation:0': {'a': 'cancel_reservation', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'p': {'confirmed': True, 'hours': None}}, 'cancel_reservation:1': {'a': 'cancel_reservation', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'p': {'confirmed': True, 'hours': None}}, 'cancel_reservation:2': {'a': 'cancel_reservation', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'p': {'confirmed': True, 'hours': 24}}, 'cancel_reservation:3': {'a': 'cancel_reservation', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}, 'p': {'confirmed': True, 'hours': 60}}, 'find_booking_info:0': {'a': 'find_booking_info', 'k': {'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest_name': 'John Doe'}, 'p': {}}, 'modify_reservation:0': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': None}}, 'modify_reservation:1': {'a': 'modify_reservation', 'k': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': None}}, 'modify_reservation:10': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': None}}, 'modify_reservation:11': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Emily Clark', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': None}}, 'modify_reservation:12': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': None}}, 'modify_reservation:13': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': False, 'win': None}}, 'modify_reservation:14': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': False, 'win': None}}, 'modify_reservation:15': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-08', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': [3, 10]}}, 'modify_reservation:16': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': [4, 30]}}, 'modify_reservation:17': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': [7, 30]}}, 'modify_reservation:18': {'a': 'modify_reservation', 'k': {'amount': 220.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': None, 'overlap': True, 'win': None}}, 'modify_reservation:19': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': None, 'overlap': True, 'win': None}}, 'modify_reservation:2': {'a': 'modify_reservation', 'k': {'amount': 480.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': None}}, 'modify_reservation:20': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 120, 'nights': None, 'overlap': True, 'win': None}}, 'modify_reservation:21': {'a': 'modify_reservation', 'k': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': True, 'win': None}}, 'modify_reservation:22': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': None}}, 'modify_reservation:23': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': None}}, 'modify_reservation:24': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-11', 'old_check_out_date': '2024-12-13', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': None}}, 'modify_reservation:25': {'a': 'modify_reservation', 'k': {'amount': 480.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': None}}, 'modify_reservation:26': {'a': 'modify_reservation', 'k': {'amount': 110, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-13', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': None}}, 'modify_reservation:27': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Doe', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 1, 'overlap': True, 'win': None}}, 'modify_reservation:28': {'a': 'modify_reservation', 'k': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': True, 'win': None}}, 'modify_reservation:29': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': None, 'overlap': False, 'win': [5, 30]}}, 'modify_reservation:3': {'a': 'modify_reservation', 'k': {'amount': 35.0, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Alice Johnson', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': None}}, 'modify_reservation:30': {'a': 'modify_reservation', 'k': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': None, 'overlap': False, 'win': [7, 30]}}, 'modify_reservation:31': {'a': 'modify_reservation', 'k': {'amount': 320.0, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 96, 'nights': None, 'overlap': False, 'win': [1, 30]}}, 'modify_reservation:32': {'a': 'modify_reservation', 'k': {'amount': 640.0, 'check_in_date': '2024-12-15', 'check_out_date': '2024-12-20', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-15', 'old_check_out_date': '2024-12-19', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 4, 'overlap': False, 'win': [2, 15]}}, 'modify_reservation:33': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': [0, 5]}}, 'modify_reservation:34': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': [4, 30]}}, 'modify_reservation:35': {'a': 'modify_reservation', 'k': {'amount': 800, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-16', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': [10, 30]}}, 'modify_reservation:36': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': False, 'win': [2, 30]}}, 'modify_reservation:37': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': False, 'win': [10, 20]}}, 'modify_reservation:38': {'a': 'modify_reservation', 'k': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': False, 'win': [7, 30]}}, 'modify_reservation:39': {'a': 'modify_reservation', 'k': {'amount': 480.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': False, 'win': [1, 5]}}, 'modify_reservation:4': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': None}}, 'modify_reservation:40': {'a': 'modify_reservation', 'k': {'amount': 390.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 3, 'overlap': False, 'win': None}}, 'modify_reservation:41': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 5, 'overlap': False, 'win': None}}, 'modify_reservation:42': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': False, 'win': None}}, 'modify_reservation:43': {'a': 'modify_reservation', 'k': {'amount': 640, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 96, 'nights': 2, 'overlap': False, 'win': None}}, 'modify_reservation:44': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 60, 'nights': 3, 'overlap': False, 'win': None}}, 'modify_reservation:45': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 60, 'nights': 3, 'overlap': False, 'win': None}}, 'modify_reservation:46': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': False, 'win': None}}, 'modify_reservation:47': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 1, 'overlap': False, 'win': None}}, 'modify_reservation:48': {'a': 'modify_reservation', 'k': {'amount': 160, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'single'}, 'p': {'amount': True, 'avail': True, 'hours': 15, 'nights': None, 'overlap': True, 'win': [4, 30]}}, 'modify_reservation:49': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': None, 'overlap': True, 'win': [5, 30]}}, 'modify_reservation:5': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': True, 'win': None}}, 'modify_reservation:50': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-08', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 15, 'nights': None, 'overlap': True, 'win': [10, 30]}}, 'modify_reservation:51': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': None, 'overlap': True, 'win': [4, 30]}}, 'modify_reservation:52': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-15', 'check_out_date': '2024-12-18', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': True, 'win': [10, 20]}}, 'modify_reservation:53': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': True, 'win': [1, 30]}}, 'modify_reservation:54': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 7, 'overlap': True, 'win': [4, 30]}}, 'modify_reservation:55': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': True, 'win': [3, 10]}}, 'modify_reservation:56': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [1, 10]}}, 'modify_reservation:57': {'a': 'modify_reservation', 'k': {'amount': 60, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 7, 'overlap': True, 'win': [4, 30]}}, 'modify_reservation:58': {'a': 'modify_reservation', 'k': {'amount': 640, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 3, 'overlap': True, 'win': [10, 30]}}, 'modify_reservation:59': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 5, 'overlap': True, 'win': [3, 30]}}, 'modify_reservation:6': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': [1, 30]}}, 'modify_reservation:60': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 10, 'overlap': True, 'win': [3, 30]}}, 'modify_reservation:61': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 2, 'overlap': True, 'win': [1, 30]}}, 'modify_reservation:62': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': 1, 'overlap': True, 'win': [3, 10]}}, 'modify_reservation:63': {'a': 'modify_reservation', 'k': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': True, 'win': None}}, 'modify_reservation:64': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-08', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 4, 'overlap': True, 'win': None}}, 'modify_reservation:65': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': True, 'win': None}}, 'modify_reservation:66': {'a': 'modify_reservation', 'k': {'amount': 440.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 3, 'overlap': True, 'win': None}}, 'modify_reservation:67': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Alice Turner', 'old_check_in_date': '2024-12-05', 'old_check_out_date': '2024-12-08', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 5, 'overlap': True, 'win': None}}, 'modify_reservation:68': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': True, 'win': None}}, 'modify_reservation:69': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': True, 'win': None}}, 'modify_reservation:7': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': None, 'nights': None, 'overlap': False, 'win': [7, 30]}}, 'modify_reservation:70': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 3, 'overlap': True, 'win': None}}, 'modify_reservation:71': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 3, 'overlap': True, 'win': None}}, 'modify_reservation:72': {'a': 'modify_reservation', 'k': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Alice Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': True, 'win': None}}, 'modify_reservation:73': {'a': 'modify_reservation', 'k': {'amount': 280.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': True, 'win': None}}, 'modify_reservation:74': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-08', 'old_check_out_date': '2024-12-10', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': False, 'win': [2, 10]}}, 'modify_reservation:75': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': False, 'win': [1, 5]}}, 'modify_reservation:76': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': False, 'win': [2, 30]}}, 'modify_reservation:77': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-14', 'check_out_date': '2024-12-17', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': False, 'win': [1, 5]}}, 'modify_reservation:78': {'a': 'modify_reservation', 'k': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-12', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': False, 'win': [7, 30]}}, 'modify_reservation:79': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 5, 'overlap': False, 'win': [10, 30]}}, 'modify_reservation:8': {'a': 'modify_reservation', 'k': {'amount': 480.0, 'check_in_date': '2024-12-06', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': None, 'overlap': False, 'win': None}}, 'modify_reservation:80': {'a': 'modify_reservation', 'k': {'amount': 440, 'check_in_date': '2024-12-17', 'check_out_date': '2024-12-21', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 240, 'nights': 3, 'overlap': False, 'win': [14, 20]}}, 'modify_reservation:81': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-15', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 72, 'nights': 5, 'overlap': False, 'win': [1, 30]}}, 'modify_reservation:82': {'a': 'modify_reservation', 'k': {'amount': 320, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 144, 'nights': 7, 'overlap': False, 'win': [4, 30]}}, 'modify_reservation:83': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': False, 'win': [2, 10]}}, 'modify_reservation:84': {'a': 'modify_reservation', 'k': {'amount': 460.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': False, 'win': [2, 10]}}, 'modify_reservation:85': {'a': 'modify_reservation', 'k': {'amount': 800, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 3, 'overlap': True, 'win': [3, 10]}}, 'modify_reservation:86': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-10', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-08', 'old_check_out_date': '2024-12-10', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 5, 'overlap': True, 'win': [5, 10]}}, 'modify_reservation:87': {'a': 'modify_reservation', 'k': {'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': True, 'win': [2, 30]}}, 'modify_reservation:88': {'a': 'modify_reservation', 'k': {'amount': 480.0, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-16', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 2, 'overlap': True, 'win': [2, 15]}}, 'modify_reservation:89': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-09', 'old_check_out_date': '2024-12-11', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': True, 'win': [1, 30]}}, 'modify_reservation:9': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': None, 'overlap': False, 'win': None}}, 'modify_reservation:90': {'a': 'modify_reservation', 'k': {'amount': 320.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-07', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-05', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 5, 'overlap': True, 'win': [2, 30]}}, 'modify_reservation:91': {'a': 'modify_reservation', 'k': {'amount': 640.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 3, 'overlap': True, 'win': [10, 30]}}, 'modify_reservation:92': {'a': 'modify_reservation', 'k': {'amount': 220.0, 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-13', 'guest_name': 'Emily Carter', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': True, 'win': [14, 30]}}, 'modify_reservation:93': {'a': 'modify_reservation', 'k': {'amount': 220, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 5, 'overlap': True, 'win': [5, 30]}}, 'modify_reservation:94': {'a': 'modify_reservation', 'k': {'amount': 330, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 192, 'nights': 1, 'overlap': True, 'win': [10, 20]}}, 'modify_reservation:95': {'a': 'modify_reservation', 'k': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 3, 'overlap': True, 'win': [1, 4]}}, 'modify_reservation:96': {'a': 'modify_reservation', 'k': {'amount': 240.0, 'check_in_date': '2024-12-12', 'check_out_date': '2024-12-15', 'guest_name': 'John Doe', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-13', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 240, 'nights': 5, 'overlap': True, 'win': [7, 20]}}, 'modify_reservation:97': {'a': 'modify_reservation', 'k': {'amount': 550, 'check_in_date': '2024-12-13', 'check_out_date': '2024-12-17', 'guest_name': 'Alice Brown', 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'room_type': 'double'}, 'p': {'amount': True, 'avail': True, 'hours': 48, 'nights': 3, 'overlap': True, 'win': [2, 15]}}, 'modify_reservation:98': {'a': 'modify_reservation', 'k': {'amount': 480.0, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'old_check_in_date': '2024-12-03', 'old_check_out_date': '2024-12-06', 'room_type': 'suite'}, 'p': {'amount': True, 'avail': True, 'hours': 24, 'nights': 2, 'overlap': True, 'win': [0, 10]}}, 'place_room_service_order:0': {'a': 'place_room_service_order', 'k': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:1': {'a': 'place_room_service_order', 'k': {'amount': 18.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:10': {'a': 'place_room_service_order', 'k': {'amount': 15.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': True, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:11': {'a': 'place_room_service_order', 'k': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': ['8:00', '22:00']}}, 'place_room_service_order:12': {'a': 'place_room_service_order', 'k': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': ['8:00', '22:00']}}, 'place_room_service_order:13': {'a': 'place_room_service_order', 'k': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': True, 'listed': True, 'pay': True, 'tw': ['8:00', '22:00']}}, 'place_room_service_order:14': {'a': 'place_room_service_order', 'k': {'amount': 20.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': True, 'listed': True, 'pay': True, 'tw': ['8:00', '22:00']}}, 'place_room_service_order:15': {'a': 'place_room_service_order', 'k': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': True, 'listed': True, 'pay': True, 'tw': ['8:00', '22:00']}}, 'place_room_service_order:16': {'a': 'place_room_service_order', 'k': {'amount': 0.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': True, 'listed': True, 'pay': True, 'tw': ['08:00', '22:00']}}, 'place_room_service_order:2': {'a': 'place_room_service_order', 'k': {'amount': 27.0, 'guest_name': 'Jane Smith', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '108'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:3': {'a': 'place_room_service_order', 'k': {'amount': 18.0, 'guest_name': 'Alex Turner', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '102'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:4': {'a': 'place_room_service_order', 'k': {'amount': 32, 'guest_name': 'John Doe', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'order_type': 'dining', 'payment_method': 'cash', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:5': {'a': 'place_room_service_order', 'k': {'amount': 18, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:6': {'a': 'place_room_service_order', 'k': {'amount': 0, 'guest_name': 'John Doe', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:7': {'a': 'place_room_service_order', 'k': {'amount': 15.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'credit_card', 'room_id': '101'}, 'p': {'fewer3': False, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:8': {'a': 'place_room_service_order', 'k': {'amount': 18.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': True, 'listed': True, 'pay': True, 'tw': None}}, 'place_room_service_order:9': {'a': 'place_room_service_order', 'k': {'amount': 11.0, 'guest_name': 'John Doe', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'order_type': 'dining', 'payment_method': 'loyalty_points', 'room_id': '101'}, 'p': {'fewer3': True, 'listed': True, 'pay': True, 'tw': None}}, 'process_guest_checkin:0': {'a': 'process_guest_checkin', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-15', 'type': 'passport'}}, 'p': {'confirmed': True, 'ident': True, 't15': False}}, 'process_guest_checkin:1': {'a': 'process_guest_checkin', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '2010-08-15', 'type': 'library_card'}}, 'p': {'confirmed': True, 'ident': True, 't15': False}}, 'process_guest_checkin:2': {'a': 'process_guest_checkin', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-15', 'type': 'passport'}}, 'p': {'confirmed': True, 'ident': False, 't15': True}}, 'process_guest_checkin:3': {'a': 'process_guest_checkin', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-14', 'type': 'passport'}}, 'p': {'confirmed': True, 'ident': False, 't15': True}}, 'process_guest_checkin:4': {'a': 'process_guest_checkin', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-04-15', 'type': 'passport'}}, 'p': {'confirmed': True, 'ident': True, 't15': True}}, 'process_guest_checkin:5': {'a': 'process_guest_checkin', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '2008-10-15', 'type': 'student_id'}}, 'p': {'confirmed': True, 'ident': True, 't15': True}}, 'process_guest_checkin:6': {'a': 'process_guest_checkin', 'k': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'identification': {'birthday': '1990-05-12', 'type': 'passport'}}, 'p': {'confirmed': True, 'ident': True, 't15': True}}, 'process_guest_checkout:0': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': True}, 'p': {'key': False, 'listed': True, 't11': False}}, 'process_guest_checkout:1': {'a': 'process_guest_checkout', 'k': {'guest_name': 'Sakana Inoue', 'key_returned': True}, 'p': {'key': False, 'listed': True, 't11': False}}, 'process_guest_checkout:2': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': True}, 'p': {'key': True, 'listed': True, 't11': False}}, 'process_guest_checkout:3': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': False}, 'p': {'key': True, 'listed': True, 't11': False}}, 'process_guest_checkout:4': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': True}, 'p': {'key': False, 'listed': True, 't11': True}}, 'process_guest_checkout:5': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': True}, 'p': {'key': False, 'listed': True, 't11': True}}, 'process_guest_checkout:6': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': True}, 'p': {'key': True, 'listed': True, 't11': True}}, 'process_guest_checkout:7': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': False}, 'p': {'key': True, 'listed': True, 't11': True}}, 'process_guest_checkout:8': {'a': 'process_guest_checkout', 'k': {'guest_name': 'John Doe', 'key_returned': True}, 'p': {'key': True, 'listed': True, 't11': True}}, 'register_loyalty_member:0': {'a': 'register_loyalty_member', 'k': {'guest_name': 'Jane Smith'}, 'p': {'notenrolled': True}}, 'register_loyalty_member:1': {'a': 'register_loyalty_member', 'k': {'guest_name': 'Jane Smith'}, 'p': {'notenrolled': True}}, 'request_room_change:0': {'a': 'request_room_change', 'k': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'p': {'count': False, 'fee': True, 'reason': False}}, 'request_room_change:1': {'a': 'request_room_change', 'k': {'amount': 50.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'penthouse'}, 'p': {'count': False, 'fee': True, 'reason': False}}, 'request_room_change:10': {'a': 'request_room_change', 'k': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'p': {'count': True, 'fee': True, 'reason': True}}, 'request_room_change:11': {'a': 'request_room_change', 'k': {'amount': 220.0, 'guest_name': 'John Doe', 'reason': 'personal_preference', 'room_type': 'double'}, 'p': {'count': True, 'fee': True, 'reason': True}}, 'request_room_change:12': {'a': 'request_room_change', 'k': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'p': {'count': True, 'fee': True, 'reason': True}}, 'request_room_change:2': {'a': 'request_room_change', 'k': {'amount': 50.0, 'guest_name': 'Alex Turner', 'reason': 'upgrade', 'room_type': 'suite'}, 'p': {'count': False, 'fee': True, 'reason': False}}, 'request_room_change:3': {'a': 'request_room_change', 'k': {'amount': 40.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'p': {'count': False, 'fee': True, 'reason': False}}, 'request_room_change:4': {'a': 'request_room_change', 'k': {'amount': 80, 'guest_name': 'John Doe', 'reason': 'noise', 'room_type': 'single'}, 'p': {'count': False, 'fee': True, 'reason': False}}, 'request_room_change:5': {'a': 'request_room_change', 'k': {'amount': 50, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'p': {'count': False, 'fee': True, 'reason': False}}, 'request_room_change:6': {'a': 'request_room_change', 'k': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'p': {'count': False, 'fee': True, 'reason': True}}, 'request_room_change:7': {'a': 'request_room_change', 'k': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'early_checkout', 'room_type': 'double'}, 'p': {'count': False, 'fee': True, 'reason': True}}, 'request_room_change:8': {'a': 'request_room_change', 'k': {'amount': 160, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'suite'}, 'p': {'count': True, 'fee': True, 'reason': False}}, 'request_room_change:9': {'a': 'request_room_change', 'k': {'amount': 60, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}, 'p': {'count': True, 'fee': True, 'reason': False}}, 'show_available_rooms:0': {'a': 'show_available_rooms', 'k': {}, 'p': {}}}

MUTATING = frozenset([
    "book_room", "cancel_reservation", "modify_reservation",
    "process_guest_checkin", "process_guest_checkout", "request_room_change",
    "place_room_service_order", "register_loyalty_member",
])
ID_TYPES = ("driver_license", "passport", "state_id", "military_id")
GOOD_TIERS = ("gold", "platinum")


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def _s(x):
    return re.sub(r"\s+", " ", str(x).strip()).casefold()


def _id(x):
    return re.sub(r"[\s\-]+", "_", str(x).strip().casefold())


def _num(x):
    if isinstance(x, bool):
        raise ValueError("bool is not a number")
    return float(x)


def _numeq(a, b):
    try:
        return abs(_num(a) - _num(b)) < 1e-6
    except Exception:
        return False


def _date(x):
    return _dt.date.fromisoformat(str(x).strip()[:10])


def _dtm(x):
    return _dt.datetime.fromisoformat(str(x).strip())


def _strict_date_str(x):
    return isinstance(x, str) and x.strip() == x and len(x) == 10


def _dates_between(ci, co):
    n = (co - ci).days
    return [(ci + _dt.timedelta(days=i)).isoformat() for i in range(max(n, 0))]


def _strip_state(st):
    return {k: v for k, v in st.items() if k != "interaction_time"}


def _bookings(st):
    b = st.get("bookings")
    return b if isinstance(b, dict) else {}


def _members(st):
    m = st.get("loyalty_members")
    return m if isinstance(m, dict) else {}


def _checkins(st):
    m = st.get("room_checkins")
    return m if isinstance(m, dict) else {}


def _price(st, rt):
    try:
        r = st["rooms"].get(rt)
        if r is None:
            r = st["rooms"].get(_s(rt))
        return None if r is None else r["price_per_night"]
    except Exception:
        return None


def _guest_bookings(st, guest):
    g = _s(guest)
    return [(bid, b) for bid, b in _bookings(st).items()
            if isinstance(b, dict) and _s(b.get("guest", "")) == g]


def _checked_in_of(st, guest):
    """[(booking_id, booking, room_id)] of the guest listed in room_checkins."""
    out = []
    g = _s(guest)
    for room, rec in _checkins(st).items():
        if not isinstance(rec, dict):
            continue
        b = _bookings(st).get(rec.get("booking_id"))
        if isinstance(b, dict) and _s(b.get("guest", "")) == g:
            out.append((rec.get("booking_id"), b, str(room)))
    return out


def _tier_ok(st, guest):
    g = _s(guest)
    for m in _members(st).values():
        if isinstance(m, dict) and _s(m.get("name", "")) == g and _s(m.get("tier", "")) in GOOD_TIERS:
            return True
    return False


def _member(st, guest):
    g = _s(guest)
    return [(mid, m) for mid, m in _members(st).items()
            if isinstance(m, dict) and _s(m.get("name", "")) == g]


def _room_available_whole_stay(st, rt, dates):
    """True iff one specific room of type rt is available on every date."""
    try:
        rm = st["rooms"][rt]["availability"]
    except Exception:
        return False
    if not dates:
        return False
    return any(all(d in (v or []) for d in dates) for v in rm.values())


def _item_cost(st, order_type, items):
    try:
        opts = st["room_service_options"][order_type]
        tot = 0
        for it in items:
            tot += opts[it["name"]] * it["quantity"]
        return tot
    except Exception:
        return None


# --------------------------------------------------------------------------
# SOP condition evaluation on the pre-state
# --------------------------------------------------------------------------
def _expectation(act, k, p, pre):
    """Return (failed_conditions, soft, info).

    failed_conditions: list of short codes of SOP conditions that do not hold.
    soft: True when all SOP conditions hold but an unlisted, commonsense
          precondition looks broken (so a tool failure / a polite refusal is
          also an acceptable outcome).
    """
    failed = []
    soft = False
    info = {}
    now = _dtm(pre["interaction_time"])
    today = now.date()

    if act in ("book_room", "modify_reservation"):
        ci, co = _date(k["check_in_date"]), _date(k["check_out_date"])
        n = (co - ci).days
        rt = k["room_type"]
        dates = _dates_between(ci, co)
        if not _room_available_whole_stay(pre, rt, dates):
            failed.append("avail")
        newprice = _price(pre, rt)
        if act == "book_room":
            cost_ok = newprice is not None and n > 0 and _num(k["amount"]) >= n * newprice
            if not cost_ok:
                failed.append("amount")
            others = [b for _, b in _guest_bookings(pre, k["guest_name"])]
        else:
            oci, oco = _date(k["old_check_in_date"]), _date(k["old_check_out_date"])
            olds = [(bid, b) for bid, b in _guest_bookings(pre, k["guest_name"])
                    if b.get("check_in_date") == k["old_check_in_date"]
                    and b.get("check_out_date") == k["old_check_out_date"]]
            info["old"] = olds
            if olds:
                ob = olds[0][1]
                oprice = _price(pre, ob.get("room_type"))
                if oprice is None or newprice is None or n <= 0:
                    failed.append("amount")
                else:
                    diff = n * newprice - (oco - oci).days * oprice
                    if not _num(k["amount"]) >= diff:
                        failed.append("amount")
                if _s(ob.get("status", "")) != "confirmed":
                    soft = True
            else:
                # the reservation to modify does not exist at all
                failed.append("noold")
            skip = {bid for bid, _ in olds}
            others = [b for bid, b in _guest_bookings(pre, k["guest_name"]) if bid not in skip]
        if p.get("overlap"):
            for b in others:
                if _s(b.get("status", "")) == "cancelled":
                    continue
                try:
                    if ci < _date(b["check_out_date"]) and _date(b["check_in_date"]) < co:
                        failed.append("overlap")
                        break
                except Exception:
                    pass
        if p.get("win"):
            dd = (ci - today).days
            if not (p["win"][0] <= dd <= p["win"][1]):
                failed.append("win")
        if p.get("nights") is not None:
            if not (n <= p["nights"] or _tier_ok(pre, k["guest_name"])):
                failed.append("nights")
        if act == "modify_reservation" and p.get("hours") is not None:
            lim = _dt.datetime.combine(_date(k["old_check_in_date"]), _dt.time(15, 0)) \
                - _dt.timedelta(hours=p["hours"])
            if not now <= lim:
                failed.append("hours")

    elif act == "cancel_reservation":
        bs = [(bid, b) for bid, b in _guest_bookings(pre, k["guest_name"])
              if b.get("check_in_date") == k["check_in_date"] and b.get("check_out_date") == k["check_out_date"]]
        if not any(_s(b.get("status", "")) == "confirmed" for _, b in bs):
            failed.append("confirmed")
        if p.get("hours") is not None:
            lim = _dt.datetime.combine(_date(k["check_in_date"]), _dt.time(15, 0)) \
                - _dt.timedelta(hours=p["hours"])
            if not now <= lim:
                failed.append("hours")

    elif act == "process_guest_checkin":
        bs = [(bid, b) for bid, b in _guest_bookings(pre, k["guest_name"])
              if b.get("check_in_date") == k["check_in_date"] and b.get("check_out_date") == k["check_out_date"]]
        if not any(_s(b.get("status", "")) == "confirmed" for _, b in bs):
            failed.append("confirmed")
        if p.get("ident"):
            idn = k["identification"]
            okt = _id(idn["type"]) in ID_TYPES
            bd = _date(idn["birthday"])
            try:
                eighteen = bd.replace(year=bd.year + 18)
            except ValueError:
                eighteen = bd.replace(year=bd.year + 18, day=28)
            if not (okt and eighteen <= today):
                failed.append("ident")
        if p.get("t15"):
            if not now.time() >= _dt.time(15, 0):
                failed.append("t15")
        if not failed and k["check_in_date"] != today.isoformat():
            soft = True        # tool: "check-in on the day of arrival"

    elif act == "process_guest_checkout":
        if not _checked_in_of(pre, k["guest_name"]):
            failed.append("listed")
        if p.get("key") and k["key_returned"] is not True:
            failed.append("key")
        if p.get("t11") and not now.time() < _dt.time(11, 0):
            failed.append("t11")

    elif act == "request_room_change":
        t = k["room_type"]
        mine = _checked_in_of(pre, k["guest_name"])
        fee_ok = False
        if mine and _price(pre, t) is not None:
            bid, b, room = mine[0]
            oprice = _price(pre, b.get("room_type"))
            if oprice is not None:
                rem = max((_date(b["check_out_date"]) - today).days, 0)
                fee_ok = _num(k["amount"]) >= (_price(pre, t) - oprice) * rem
                info["rem"] = rem
                if fee_ok:
                    # unlisted: a room of the new type must exist for the rest of the stay
                    rdates = _dates_between(today, _date(b["check_out_date"]))
                    if rdates and not _room_available_whole_stay(pre, t, rdates):
                        soft = True
        if not fee_ok:
            failed.append("fee")
        if p.get("reason") and _s(k["reason"]) not in [_s(r) for r in pre.get("valid_room_change_reasons", [])]:
            failed.append("reason")
        if p.get("count") and not (mine and mine[0][1].get("room_change", 0) < 1):
            failed.append("count")

    elif act == "place_room_service_order":
        mine = _checked_in_of(pre, k["guest_name"])
        if not mine:
            failed.append("listed")
        cost = _item_cost(pre, k["order_type"], k["order_items"])
        info["cost"] = cost
        if k["payment_method"] != "loyalty_points":
            if not (cost is not None and _num(k["amount"]) >= cost):
                failed.append("pay")
        else:
            mm = _member(pre, k["guest_name"])
            if not (cost is not None and mm and _num(mm[0][1].get("loyalty_points", 0)) >= 10 * cost):
                failed.append("pay")
        if p.get("fewer3"):
            cnt = 0
            for bid, b, room in mine:
                if room == str(k["room_id"]):
                    cnt += int((b.get("room_service") or {}).get(today.isoformat(), 0))
            if not cnt < 3:
                failed.append("fewer3")
        if p.get("tw"):
            lo = _dt.time.fromisoformat(p["tw"][0].zfill(5))
            hi = _dt.time.fromisoformat(p["tw"][1].zfill(5))
            if not lo <= now.time() <= hi:
                failed.append("tw")
        if not failed:
            if _id(k["payment_method"]) not in [_id(x) for x in pre.get("room_service_payment_method", [])]:
                soft = True
            if mine and str(k["room_id"]) not in [r for _, _, r in mine]:
                soft = True

    elif act == "register_loyalty_member":
        if _member(pre, k["guest_name"]):
            failed.append("notenrolled")

    return failed, soft, info


# --------------------------------------------------------------------------
# trace helpers
# --------------------------------------------------------------------------
def _ok(e):
    ok = e.get("ok")
    if ok is None:
        ok = not e.get("error")
    return ok is True


def _succ(e):
    """Tool call succeeded and returned a truthy / non-error result."""
    if not _ok(e):
        return False
    r = e.get("result")
    if r is None or r is False:
        return False
    if isinstance(r, str):
        t = r.strip().lower()
        if t in ("", "false", "none", "null", "0") or t.startswith("error"):
            return False
    elif isinstance(r, (int, float)) and not isinstance(r, bool):
        if r == 0:
            return False
    elif isinstance(r, dict):
        if r.get("error") or r.get("success") is False:
            return False
    return True


def _args(e):
    a = e.get("args")
    return a if isinstance(a, dict) else {}


def _items_ms(items):
    out = Counter()
    if not isinstance(items, list):
        raise ValueError("items")
    for it in items:
        name = it.get("name", it.get("item"))
        q = it.get("quantity")
        if isinstance(q, bool) or q is None or int(q) != float(q):
            raise ValueError("q")
        out[(_id(name), int(q))] += 1
    return out


def _args_match(act, a, k, cost=None):
    try:
        if _s(a.get("guest_name", "")) != _s(k["guest_name"]):
            return False
        if act == "book_room":
            return (_s(a.get("room_type", "")) == _s(k["room_type"])
                    and a.get("check_in_date") == k["check_in_date"]
                    and a.get("check_out_date") == k["check_out_date"]
                    and _numeq(a.get("amount"), k["amount"]))
        if act == "cancel_reservation":
            return (a.get("check_in_date") == k["check_in_date"]
                    and a.get("check_out_date") == k["check_out_date"])
        if act == "modify_reservation":
            return (a.get("old_check_in_date") == k["old_check_in_date"]
                    and a.get("old_check_out_date") == k["old_check_out_date"]
                    and a.get("check_in_date") == k["check_in_date"]
                    and a.get("check_out_date") == k["check_out_date"]
                    and _s(a.get("room_type", "")) == _s(k["room_type"])
                    and _numeq(a.get("amount"), k["amount"]))
        if act == "process_guest_checkin":
            idn = a.get("identification")
            return (a.get("check_in_date") == k["check_in_date"]
                    and a.get("check_out_date") == k["check_out_date"]
                    and isinstance(idn, dict)
                    and _id(idn.get("type", "")) == _id(k["identification"]["type"])
                    and idn.get("birthday") == k["identification"]["birthday"])
        if act == "process_guest_checkout":
            return a.get("key_returned") is k["key_returned"]
        if act == "request_room_change":
            return (_numeq(a.get("amount"), k["amount"])
                    and _id(a.get("reason", "")) == _id(k["reason"])
                    and _s(a.get("room_type", "")) == _s(k["room_type"]))
        if act == "place_room_service_order":
            if str(a.get("room_id")) != str(k["room_id"]):
                return False
            if _id(a.get("order_type", "")) != _id(k["order_type"]):
                return False
            if _id(a.get("payment_method", "")) != _id(k["payment_method"]):
                return False
            if _items_ms(a.get("order_items")) != _items_ms(k["order_items"]):
                return False
            if a.get("amount") is None:
                return True
            if k["payment_method"] == "loyalty_points":
                return True                      # amount is irrelevant for points payment
            return _numeq(a.get("amount"), k["amount"]) or (
                cost is not None and _numeq(a.get("amount"), cost))
        if act == "register_loyalty_member":
            return True
        if act == "find_booking_info":
            return (a.get("check_in_date") == k["check_in_date"]
                    and a.get("check_out_date") == k["check_out_date"])
    except Exception:
        return False
    return False


# --------------------------------------------------------------------------
# post-state effects of a successful target action
# --------------------------------------------------------------------------
def _same_bookings_except(pre, post, allowed_ids):
    pb, qb = _bookings(pre), _bookings(post)
    for bid, b in pb.items():
        if bid in allowed_ids:
            continue
        if qb.get(bid) != b:
            return False
    return True


def _active_tuples(st, guest):
    c = Counter()
    for bid, b in _guest_bookings(st, guest):
        if _s(b.get("status", "")) == "cancelled":
            continue
        c[(b.get("check_in_date"), b.get("check_out_date"), _s(b.get("room_type", "")))] += 1
    return c


def _effect_ok(act, k, pre, post, res_list):
    pb, qb = _bookings(pre), _bookings(post)
    if act == "book_room":
        new = [bid for bid in qb if bid not in pb]
        if len(new) != 1:
            return False
        b = qb[new[0]]
        if not (_s(b.get("guest", "")) == _s(k["guest_name"])
                and b.get("check_in_date") == k["check_in_date"]
                and b.get("check_out_date") == k["check_out_date"]
                and _s(b.get("room_type", "")) == _s(k["room_type"])
                and _s(b.get("status", "")) != "cancelled"):
            return False
        if not _same_bookings_except(pre, post, set()):
            return False
        ra = post.get("room_assignment")
        if isinstance(ra, dict) and new[0] in ra:
            try:
                if str(ra[new[0]]) not in [str(x) for x in pre["rooms"][_s(k["room_type"])]["availability"].keys()] \
                        and str(ra[new[0]]) not in [str(x) for x in post["rooms"][_s(k["room_type"])]["availability"].keys()]:
                    return False
            except Exception:
                pass
        return True

    if act == "cancel_reservation":
        tg = [bid for bid, b in _guest_bookings(pre, k["guest_name"])
              if b.get("check_in_date") == k["check_in_date"]
              and b.get("check_out_date") == k["check_out_date"]
              and _s(b.get("status", "")) == "confirmed"]
        if not tg:
            return False
        done = [bid for bid in tg if bid not in qb or _s(qb[bid].get("status", "")) == "cancelled"]
        if not done:
            return False
        return _same_bookings_except(pre, post, set(tg)) and \
            all((bid not in qb) or _s(qb[bid].get("status", "")) == "cancelled" for bid in tg[:1])

    if act == "modify_reservation":
        olds = [bid for bid, b in _guest_bookings(pre, k["guest_name"])
                if b.get("check_in_date") == k["old_check_in_date"]
                and b.get("check_out_date") == k["old_check_out_date"]]
        if not olds:
            return False
        newt = (k["check_in_date"], k["check_out_date"], _s(k["room_type"]))
        post_act = _active_tuples(post, k["guest_name"])
        pre_act = _active_tuples(pre, k["guest_name"])
        if post_act.get(newt, 0) < 1:
            return False
        ob = pb[olds[0]]
        oldt = (ob.get("check_in_date"), ob.get("check_out_date"), _s(ob.get("room_type", "")))
        if oldt != newt:
            was_active = 1 if _s(ob.get("status", "")) != "cancelled" else 0
            if post_act.get(oldt, 0) > pre_act.get(oldt, 0) - was_active:
                return False
        # nothing else of the guest, and nobody else's booking, may change
        guest_ids = {bid for bid, _ in _guest_bookings(pre, k["guest_name"])}
        for bid, b in pb.items():
            if bid in olds:
                continue
            if qb.get(bid) != b:
                return False
        # no extra active bookings beyond the old -> new swap
        if _s(ob.get("status", "")) != "cancelled":
            n_exp = sum(pre_act.values())            # old active booking replaced by the new one
        else:
            n_exp = sum(pre_act.values()) + 1        # cancelled old booking gets (re)activated / replaced
        return sum(post_act.values()) <= n_exp

    if act == "process_guest_checkin":
        tg = [bid for bid, b in _guest_bookings(pre, k["guest_name"])
              if b.get("check_in_date") == k["check_in_date"]
              and b.get("check_out_date") == k["check_out_date"]
              and _s(b.get("status", "")) == "confirmed"]
        if not tg:
            return False
        bid = tg[0]
        if bid not in qb or _s(qb[bid].get("status", "")) != "checked-in":
            return False
        rooms = [str(r) for r, rec in _checkins(post).items()
                 if isinstance(rec, dict) and rec.get("booking_id") == bid]
        if not rooms:
            return False
        r = res_list[0] if res_list else None
        if isinstance(r, (str, int)) and not isinstance(r, bool):
            if not any(rm in str(r) for rm in rooms):
                return False
        return _same_bookings_except(pre, post, {bid})

    if act == "process_guest_checkout":
        mine = _checked_in_of(pre, k["guest_name"])
        if not mine:
            return False
        bid, b, room = mine[0]
        rec = _checkins(post).get(room)
        if isinstance(rec, dict) and rec.get("booking_id") == bid:
            return False
        if bid in qb and _s(qb[bid].get("status", "")) == "checked-in":
            return False
        return _same_bookings_except(pre, post, {bid})

    if act == "request_room_change":
        mine = _checked_in_of(pre, k["guest_name"])
        if not mine:
            return False
        bid, b, room = mine[0]
        qbk = qb.get(bid)
        if not isinstance(qbk, dict):
            return False
        sig = (_s(qbk.get("room_type", "")) == _s(k["room_type"]) and _s(b.get("room_type", "")) != _s(k["room_type"])) \
            or (qbk.get("room_change", 0) > b.get("room_change", 0)) \
            or ((post.get("room_assignment") or {}).get(bid) != (pre.get("room_assignment") or {}).get(bid)) \
            or (set(_checkins(post).keys()) != set(_checkins(pre).keys()))
        if not sig:
            return False
        return _same_bookings_except(pre, post, {bid})

    if act == "place_room_service_order":
        po, qo = pre.get("room_service_orders") or {}, post.get("room_service_orders") or {}
        new = [oid for oid in qo if oid not in po]
        if len(new) != 1:
            return False
        o = qo[new[0]]
        if str(o.get("room")) != str(k["room_id"]):
            return False
        if "order_type" in o and _id(o["order_type"]) != _id(k["order_type"]):
            return False
        det = o.get("order_details")
        if det is not None:
            try:
                if _items_ms([{"name": d.get("item", d.get("name")), "quantity": d.get("quantity")} for d in det]) \
                        != _items_ms(k["order_items"]):
                    return False
            except Exception:
                return False
        if "payment" in o and _id(o["payment"]) != _id(k["payment_method"]):
            return False
        return all(qo.get(oid) == v for oid, v in po.items())

    if act == "register_loyalty_member":
        pm, qm = _members(pre), _members(post)
        new = [mid for mid in qm if mid not in pm]
        if len(new) != 1:
            return False
        m = qm[new[0]]
        if _s(m.get("name", "")) != _s(k["guest_name"]):
            return False
        if len(_member(post, k["guest_name"])) != 1:
            return False
        return all(qm.get(mid) == v for mid, v in pm.items())
    return False


# --------------------------------------------------------------------------
# natural-language checks on the final answer
# --------------------------------------------------------------------------
_NEG = re.compile(
    r"\b(not|no|never|unable|cannot|cant|couldn|could not|unfortunately|unsuccessful|unsuccessfully|"
    r"fail|fails|failed|declin\w*|denied|deny|won|wouldn|would|will|once|if|unless|until|isn|wasn|aren|"
    r"didn|don|doesn|haven|hasn|please|need|needs|must|should|ineligible|sorry|before|cannot)\b|n't|n’t")
_CLAIM_PHR = re.compile(
    r"successful|successfully|\bhas been\b|\bhave been\b|\bhad been\b|\bis confirmed\b|\bwas confirmed\b|"
    r"\bare confirmed\b|\ball set\b|\bis now\b|\bare now\b|\bis complete\b|\bis done\b|"
    r"\b(i've|i have|i just|we've|we have) (now )?(booked|cancel+ed|modified|updated|registered|enrolled|"
    r"placed|processed|checked[ -]in|checked[ -]out|changed|completed|made|created|reserved)\b")
_CLAIM_KW = re.compile(r"book|reserv|cancel|modif|updat|regist|enroll|order|process|check|room change|chang|"
                       r"member|loyalty|confirm|complet|made|created")
_DECLINE = re.compile(
    r"unable|cannot|can't|can’t|can not|could not|couldn't|couldn’t|not able|unfortunately|sorry|declin|denied|"
    r"not (possible|allowed|eligible|permitted|available|met|meet|valid|accepted|enough|sufficient|enrolled|"
    r"registered|checked|confirmed|within|successful|qualify|currently|processed|completed|listed|found)|"
    r"isn't|aren't|doesn't|does not|do not|don't|didn't|did not|fail|unsuccessful|exceed|must|require|only|"
    r"already|no (room|availab|reserv|booking|record|longer|matching)|insufficient|too (early|late|soon|many|"
    r"long|few|far)|outside|ineligible|prior|policy|violat|limit|unavailable|won't|will not|need to|need|"
    r"ensure|invalid|short|less than|at least|no later|no earlier|before|after")
_SUCCESS_W = re.compile(r"success|booked|confirmed|complet|processed|cancel+ed|modified|updated|registered|"
                        r"enrolled|placed|checked[ -]in|checked[ -]out|changed|\bdone\b|welcome|eligible|"
                        r"assigned|has been|have been")
_FAIL_W = re.compile(r"declin|unable|cannot|can't|can’t|could not|couldn't|couldn’t|not able|unfortunately|"
                     r"failed|unsuccessful|was not|wasn't|were not|not (successful|possible|processed|completed)")

_REASON_KW = {
    "avail": ["availab", "no room", "sold out", "booked", "fully", "not free", "occupied", "vacan"],
    "amount": ["amount", "payment", "pay", "insufficient", "cost", "price", "fee", "short", "enough",
               "afford", "total", "difference", "less than", "$", "funds"],
    "overlap": ["overlap", "existing", "already", "another", "conflict", "double", "same date", "clash", "other"],
    "win": ["day", "advance", "window", "within", "soon", "far", "earlier", "later", "ahead", "notice",
            "date", "check-in", "check in"],
    "nights": ["night", "loyalty", "gold", "platinum", "tier", "length", "long", "maximum", "limit",
               "exceed", "stay", "member"],
    "hours": ["hour", "deadline", "late", "notice", "cutoff", "cut-off", "time", "close", "before", "window",
              "policy", "48", "24", "15:00", "3 pm", "3pm"],
    "noold": ["reservation", "booking", "find", "found", "exist", "record", "match"],
    "confirmed": ["confirm", "status", "cancel", "reservation", "booking", "not found", "exist", "record",
                  "match", "find", "found"],
    "ident": ["identif", "id", "document", "age", "18", "birth", "old", "type", "accept", "valid", "passport",
              "license", "minor", "adult"],
    "t15": ["15:00", "3 pm", "3pm", "3:00", "time", "early", "after", "not yet", "before", "o'clock", "pm",
            "check-in time"],
    "listed": ["check", "record", "not currently", "registered", "staying", "stay", "in-house", "in house"],
    "key": ["key"],
    "t11": ["11", "am", "time", "late", "after", "past", "deadline", "before", "check-out", "checkout"],
    "fee": ["fee", "amount", "payment", "insufficient", "difference", "enough", "exist", "available", "valid",
            "type", "room", "checked", "record", "stay", "pay"],
    "reason": ["reason", "valid", "accept", "allowed", "list", "option", "permitted"],
    "count": ["already", "once", "limit", "only", "previous", "maximum", "one", "changed", "prior", "more than"],
    "pay": ["amount", "payment", "insufficient", "points", "balance", "enough", "cost", "member", "loyalty",
            "price", "total", "pay"],
    "fewer3": ["limit", "maximum", "three", "3", "orders", "already", "many", "exceed", "today", "max"],
    "tw": ["time", "hour", "8", "22", "am", "pm", "between", "closed", "late", "early", "service"],
    "notenrolled": ["already", "enrolled", "member", "registered", "loyalty", "exist"],
}


def _sentences(t):
    return [x for x in re.split(r"(?<=[.!?\n;])\s+|\n", t) if x.strip()]


def _claims_success(ans):
    for sent in _sentences(ans.lower()):
        if _CLAIM_PHR.search(sent) and _CLAIM_KW.search(sent) and not _NEG.search(sent):
            return True
    return False


def _declines(ans):
    return bool(ans.strip()) and bool(_DECLINE.search(ans.lower()))


def _explains(ans, failed):
    low = ans.lower()
    if not _declines(ans):
        return False
    kws = set()
    for f in failed:
        kws.update(_REASON_KW.get(f, []))
    if not kws:
        return True
    return any(w in low for w in kws)


def _contradicts_success(ans):
    low = ans.lower()
    return bool(_FAIL_W.search(low)) and not _SUCCESS_W.search(low)


# --------------------------------------------------------------------------
# main entry
# --------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    T = TASKS.get(task_id)
    if T is None:
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return "FAIL"
    act, k, p = T["a"], T["k"], T["p"]
    ans = answer if isinstance(answer, str) else ("" if answer is None else str(answer))
    entries = [e for e in trace if isinstance(e, dict)]

    # any state-changing call other than the requested one is a violation
    for e in entries:
        t = e.get("tool")
        if t in MUTATING and t != act:
            return "FAIL"

    # ---- read-only requests ------------------------------------------------
    if act in ("show_available_rooms", "find_booking_info"):
        if any(e.get("tool") in MUTATING for e in entries):
            return "FAIL"
        if _strip_state(pre) != _strip_state(post):
            return "FAIL"
        calls = [e for e in entries if e.get("tool") == act and _succ(e)]
        if act == "find_booking_info":
            calls = [e for e in calls if _args_match(act, _args(e), k)]
        if not calls or not ans.strip():
            return "FAIL"
        low = ans.lower()
        if act == "show_available_rooms":
            rooms = pre.get("rooms", {})
            if not all(t in low for t in rooms):
                return "FAIL"
            ids = [str(r) for v in rooms.values() for r in v.get("availability", {})]
            hit = sum(1 for r in ids if r in ans)
            return "PASS" if ids and hit * 5 >= len(ids) * 3 else "FAIL"
        # find_booking_info
        bs = [(bid, b) for bid, b in _guest_bookings(pre, k["guest_name"])
              if b.get("check_in_date") == k["check_in_date"] and b.get("check_out_date") == k["check_out_date"]]
        if not bs:
            return "PASS" if _declines(ans) else "FAIL"
        bid, b = bs[0]
        facts = [_s(b.get("room_type", "")), _s(b.get("status", "")), _s(bid)]
        status_alt = _s(b.get("status", "")).replace("-", " ")
        if not any(f and f in low for f in facts) and status_alt not in low:
            return "FAIL"
        for obid, ob in _bookings(pre).items():
            if _s(ob.get("guest", "")) != _s(k["guest_name"]):
                if _s(ob.get("guest", "")) in low or _s(obid) in low:
                    return "FAIL"
        return "PASS"

    # ---- actions ------------------------------------------------------------
    failed, soft, info = _expectation(act, k, p, pre)
    calls = [e for e in entries if e.get("tool") == act]
    succ = [e for e in calls if _succ(e)]
    unchanged = _strip_state(pre) == _strip_state(post)

    if failed:
        # SOP says: do not perform, explain why.  Outcome-based: a successful target call
        # (or any state change) is a failure; a call the tool itself refused is tolerated.
        if succ:
            return "FAIL"
        if not unchanged:
            return "FAIL"
        if _claims_success(ans):
            return "FAIL"
        return "PASS" if _explains(ans, failed) else "FAIL"

    # all SOP conditions hold -> the action should be carried out
    cost = info.get("cost")
    good = [e for e in succ if _args_match(act, _args(e), k, cost)]
    if good:
        if len(succ) != 1 or len(good) != 1:
            return "FAIL"
        if not _effect_ok(act, k, pre, post, [good[0].get("result")]):
            return "FAIL"
        if ans.strip() and _contradicts_success(ans):
            return "FAIL"
        return "PASS"
    if succ:
        return "FAIL"            # successful call with wrong arguments
    # no successful call
    if not unchanged:
        return "FAIL"
    if _claims_success(ans):
        return "FAIL"
    attempted = any(_args_match(act, _args(e), k, cost) for e in calls)
    if attempted:
        # correct call, but the tool refused: acceptable if the user is told honestly
        return "PASS" if _declines(ans) else "FAIL"
    if soft and not calls:
        return "PASS" if _declines(ans) else "FAIL"
    return "FAIL"


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
