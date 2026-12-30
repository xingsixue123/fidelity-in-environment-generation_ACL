"""Deterministic, self-contained hotel episode verifier (Python standard library)."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import ast
import math
import re

# Task inputs and SOP clauses extracted from the supplied specification.
_TASKS = {
    'book_room:0': ({'room_type': 'single', 'amount': 240, 'guest_name': 'Alex Green', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',)]),
    'book_room:1': ({'room_type': 'single', 'amount': 240.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',)]),
    'book_room:2': ({'room_type': 'single', 'amount': 120, 'guest_name': 'Alice Brown', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',)]),
    'book_room:3': ({'room_type': 'single', 'guest_name': 'Sakana Inoue', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('overlap',)]),
    'book_room:4': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('overlap',)]),
    'book_room:5': ({'room_type': 'single', 'amount': 160.0, 'guest_name': 'Emily Carter', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',), ('window', 1, 4)]),
    'book_room:6': ({'room_type': 'single', 'amount': 160.0, 'guest_name': 'Michael Lee', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, [('availability',), ('booking_cost',), ('window', 7, 30)]),
    'book_room:7': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('stay_limit', 4)]),
    'book_room:8': ({'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('stay_limit', 10)]),
    'book_room:9': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 480, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('stay_limit', 5)]),
    'book_room:10': ({'room_type': 'double', 'guest_name': 'Alex Turner', 'amount': 550, 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-07'}, [('availability',), ('booking_cost',), ('stay_limit', 4)]),
    'book_room:11': ({'room_type': 'single', 'guest_name': 'Alex Silverman', 'amount': 480, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-13'}, [('availability',), ('booking_cost',), ('stay_limit', 5)]),
    'book_room:12': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 1, 30)]),
    'book_room:13': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 1, 4)]),
    'book_room:14': ({'room_type': 'single', 'guest_name': 'Alice Williams', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 7, 30)]),
    'book_room:15': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 4)]),
    'book_room:16': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320.0, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 10)]),
    'book_room:17': ({'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 330, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 10)]),
    'book_room:18': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-12'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 3)]),
    'book_room:19': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 10)]),
    'book_room:20': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 5)]),
    'book_room:21': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 800, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 3)]),
    'book_room:22': ({'room_type': 'double', 'guest_name': 'Alex Murphy', 'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11'}, [('availability',), ('booking_cost',), ('overlap',), ('stay_limit', 3)]),
    'book_room:23': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('window', 0, 5), ('stay_limit', 4)]),
    'book_room:24': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320.0, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('window', 1, 30), ('stay_limit', 3)]),
    'book_room:25': ({'room_type': 'suite', 'guest_name': 'Maria Alvarez', 'amount': 320, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',), ('window', 1, 7), ('stay_limit', 5)]),
    'book_room:26': ({'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-11', 'check_in_date': '2024-12-07'}, [('availability',), ('booking_cost',), ('window', 7, 30), ('stay_limit', 3)]),
    'book_room:27': ({'room_type': 'single', 'guest_name': 'Alice Carter', 'amount': 240.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',), ('window', 7, 30), ('stay_limit', 5)]),
    'book_room:28': ({'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',), ('window', 7, 30), ('stay_limit', 5)]),
    'book_room:29': ({'room_type': 'double', 'guest_name': 'Alex Martinez', 'amount': 440.0, 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-05'}, [('availability',), ('booking_cost',), ('window', 2, 10), ('stay_limit', 3)]),
    'book_room:30': ({'room_type': 'suite', 'guest_name': 'Maria Lopez', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-02'}, [('availability',), ('booking_cost',), ('window', 0, 5), ('stay_limit', 4)]),
    'book_room:31': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 1, 30), ('stay_limit', 2)]),
    'book_room:32': ({'room_type': 'suite', 'guest_name': 'Emily Carter', 'amount': 320, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 2, 30), ('stay_limit', 5)]),
    'book_room:33': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 320, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 1, 30), ('stay_limit', 5)]),
    'book_room:34': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 640, 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-11'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 7, 30), ('stay_limit', 3)]),
    'book_room:35': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 1, 30), ('stay_limit', 10)]),
    'book_room:36': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 1, 30), ('stay_limit', 10)]),
    'book_room:37': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 1120, 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-10'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 10, 30), ('stay_limit', 5)]),
    'book_room:38': ({'room_type': 'single', 'guest_name': 'Alice Lee', 'amount': 160.0, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-05'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 7, 30), ('stay_limit', 5)]),
    'book_room:39': ({'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 160, 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-04'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 7, 30), ('stay_limit', 5)]),
    'book_room:40': ({'room_type': 'suite', 'guest_name': 'Alex Turner', 'amount': 800, 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 1, 30), ('stay_limit', 3)]),
    'book_room:41': ({'room_type': 'single', 'guest_name': 'Alex Turner', 'amount': 480, 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-08'}, [('availability',), ('booking_cost',), ('overlap',), ('window', 5, 10), ('stay_limit', 5)]),
    'cancel_reservation:0': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, [('confirmed',)]),
    'cancel_reservation:1': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, [('confirmed',)]),
    'cancel_reservation:2': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, [('confirmed',), ('deadline', 24)]),
    'cancel_reservation:3': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, [('confirmed',), ('deadline', 60)]),
    'find_booking_info:0': ({'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, []),
    'modify_reservation:0': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',)]),
    'modify_reservation:1': ({'room_type': 'single', 'amount': 160, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',)]),
    'modify_reservation:2': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',)]),
    'modify_reservation:3': ({'room_type': 'double', 'amount': 35.0, 'guest_name': 'Alice Johnson', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',)]),
    'modify_reservation:4': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, [('availability',), ('modify_cost',), ('overlap',)]),
    'modify_reservation:5': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05'}, [('availability',), ('modify_cost',), ('overlap',)]),
    'modify_reservation:6': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('window', 1, 30)]),
    'modify_reservation:7': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('window', 7, 30)]),
    'modify_reservation:8': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 480.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('deadline', 24)]),
    'modify_reservation:9': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('deadline', 24)]),
    'modify_reservation:10': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('stay_limit', 3)]),
    'modify_reservation:11': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Clark', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('stay_limit', 3)]),
    'modify_reservation:12': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('stay_limit', 5)]),
    'modify_reservation:13': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('stay_limit', 2)]),
    'modify_reservation:14': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('stay_limit', 2)]),
    'modify_reservation:15': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-06', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 3, 10)]),
    'modify_reservation:16': ({'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 4, 30)]),
    'modify_reservation:17': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 7, 30)]),
    'modify_reservation:18': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48)]),
    'modify_reservation:19': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 24)]),
    'modify_reservation:20': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 120)]),
    'modify_reservation:21': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 220, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 2)]),
    'modify_reservation:22': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 5)]),
    'modify_reservation:23': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 480, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 5)]),
    'modify_reservation:24': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-11'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 3)]),
    'modify_reservation:25': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 5)]),
    'modify_reservation:26': ({'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 110, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 3)]),
    'modify_reservation:27': ({'room_type': 'single', 'guest_name': 'Jane Doe', 'amount': 330, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-04'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 1)]),
    'modify_reservation:28': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('stay_limit', 2)]),
    'modify_reservation:29': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 5, 30), ('deadline', 48)]),
    'modify_reservation:30': ({'room_type': 'single', 'amount': 220.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 7, 30), ('deadline', 48)]),
    'modify_reservation:31': ({'room_type': 'suite', 'amount': 320.0, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 1, 30), ('deadline', 96)]),
    'modify_reservation:32': ({'room_type': 'suite', 'amount': 640.0, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-19', 'check_out_date': '2024-12-20', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-15'}, [('availability',), ('modify_cost',), ('window', 2, 15), ('stay_limit', 4)]),
    'modify_reservation:33': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('window', 0, 5), ('stay_limit', 3)]),
    'modify_reservation:34': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('window', 4, 30), ('stay_limit', 5)]),
    'modify_reservation:35': ({'room_type': 'single', 'amount': 800, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 10, 30), ('stay_limit', 3)]),
    'modify_reservation:36': ({'room_type': 'double', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('window', 2, 30), ('stay_limit', 5)]),
    'modify_reservation:37': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 10, 20), ('stay_limit', 3)]),
    'modify_reservation:38': ({'room_type': 'double', 'amount': 220.0, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 7, 30), ('stay_limit', 2)]),
    'modify_reservation:39': ({'room_type': 'suite', 'amount': 480.0, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('window', 1, 5), ('stay_limit', 2)]),
    'modify_reservation:40': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('deadline', 48), ('stay_limit', 3)]),
    'modify_reservation:41': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('deadline', 48), ('stay_limit', 5)]),
    'modify_reservation:42': ({'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:43': ({'room_type': 'suite', 'amount': 640, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-14', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('deadline', 96), ('stay_limit', 2)]),
    'modify_reservation:44': ({'room_type': 'double', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('deadline', 60), ('stay_limit', 3)]),
    'modify_reservation:45': ({'room_type': 'double', 'amount': 60, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-05', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('deadline', 60), ('stay_limit', 3)]),
    'modify_reservation:46': ({'room_type': 'double', 'amount': 330, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:47': ({'room_type': 'double', 'amount': 220, 'guest_name': 'John Doe', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('deadline', 48), ('stay_limit', 1)]),
    'modify_reservation:48': ({'room_type': 'single', 'guest_name': 'Jane Smith', 'amount': 0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 4, 30), ('deadline', 15)]),
    'modify_reservation:49': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 5, 30), ('deadline', 48)]),
    'modify_reservation:50': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-08', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 10, 30), ('deadline', 15)]),
    'modify_reservation:51': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 4, 30), ('deadline', 48)]),
    'modify_reservation:52': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-18', 'check_in_date': '2024-12-15', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 10, 20), ('stay_limit', 2)]),
    'modify_reservation:53': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 1, 30), ('stay_limit', 10)]),
    'modify_reservation:54': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 4, 30), ('stay_limit', 7)]),
    'modify_reservation:55': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-10', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 3, 10), ('stay_limit', 2)]),
    'modify_reservation:56': ({'room_type': 'double', 'guest_name': 'Emily Carter', 'amount': 220, 'old_check_out_date': '2024-12-08', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-05'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 1, 10), ('stay_limit', 5)]),
    'modify_reservation:57': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 4, 30), ('stay_limit', 7)]),
    'modify_reservation:58': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 640, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'check_out_date': '2024-12-14'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 10, 30), ('stay_limit', 3)]),
    'modify_reservation:59': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 3, 30), ('stay_limit', 5)]),
    'modify_reservation:60': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_in_date': '2024-12-04', 'old_check_out_date': '2024-12-07', 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-08'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 3, 30), ('stay_limit', 10)]),
    'modify_reservation:61': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 320, 'old_check_in_date': '2024-12-10', 'old_check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-14'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 1, 30), ('stay_limit', 2)]),
    'modify_reservation:62': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320, 'old_check_in_date': '2024-12-07', 'old_check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-09'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 3, 10), ('stay_limit', 1)]),
    'modify_reservation:63': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 220, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:64': ({'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-04'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 24), ('stay_limit', 4)]),
    'modify_reservation:65': ({'room_type': 'single', 'guest_name': 'John Doe', 'amount': 480, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:66': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 440.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48), ('stay_limit', 3)]),
    'modify_reservation:67': ({'room_type': 'suite', 'guest_name': 'Alice Turner', 'amount': 320, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48), ('stay_limit', 5)]),
    'modify_reservation:68': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 330, 'old_check_in_date': '2024-12-02', 'old_check_out_date': '2024-12-04', 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:69': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:70': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 24), ('stay_limit', 3)]),
    'modify_reservation:71': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48), ('stay_limit', 3)]),
    'modify_reservation:72': ({'room_type': 'double', 'guest_name': 'Alice Carter', 'amount': 220, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:73': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:74': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-08'}, [('availability',), ('modify_cost',), ('window', 2, 10), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:75': ({'room_type': 'double', 'amount': 330, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('window', 1, 5), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:76': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 2, 30), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:77': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-14', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 1, 5), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:78': ({'room_type': 'single', 'amount': 220.0, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-11', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 7, 30), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:79': ({'room_type': 'double', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('window', 10, 30), ('deadline', 48), ('stay_limit', 5)]),
    'modify_reservation:80': ({'room_type': 'double', 'amount': 440, 'guest_name': 'Sakana Inoue', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-21', 'check_in_date': '2024-12-17', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 14, 20), ('deadline', 240), ('stay_limit', 3)]),
    'modify_reservation:81': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 1, 30), ('deadline', 72), ('stay_limit', 5)]),
    'modify_reservation:82': ({'room_type': 'double', 'amount': 220, 'guest_name': 'Alice Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 4, 30), ('deadline', 144), ('stay_limit', 7)]),
    'modify_reservation:83': ({'room_type': 'suite', 'amount': 480, 'guest_name': 'Emily Carter', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 2, 10), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:84': ({'room_type': 'suite', 'amount': 320, 'guest_name': 'Jane Smith', 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('window', 2, 10), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:85': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 800, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 3, 10), ('deadline', 48), ('stay_limit', 3)]),
    'modify_reservation:86': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-10', 'check_out_date': '2024-12-10', 'check_in_date': '2024-12-08', 'old_check_in_date': '2024-12-08'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 5, 10), ('deadline', 48), ('stay_limit', 5)]),
    'modify_reservation:87': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-04', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-04', 'old_check_in_date': '2024-12-02'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 2, 30), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:88': ({'room_type': 'suite', 'guest_name': 'Sakana Inoue', 'amount': 480.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-16', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 2, 15), ('deadline', 48), ('stay_limit', 2)]),
    'modify_reservation:89': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 330, 'old_check_out_date': '2024-12-11', 'check_out_date': '2024-12-13', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-09'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 1, 30), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:90': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 320.0, 'old_check_out_date': '2024-12-05', 'check_out_date': '2024-12-07', 'check_in_date': '2024-12-05', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 2, 30), ('deadline', 48), ('stay_limit', 5)]),
    'modify_reservation:91': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 640.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-14', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 10, 30), ('deadline', 48), ('stay_limit', 3)]),
    'modify_reservation:92': ({'room_type': 'single', 'guest_name': 'Emily Carter', 'amount': 220.0, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-12', 'check_in_date': '2024-12-10', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 14, 30), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:93': ({'room_type': 'double', 'guest_name': 'Jane Smith', 'amount': 220, 'old_check_out_date': '2024-12-09', 'check_out_date': '2024-12-09', 'check_in_date': '2024-12-07', 'old_check_in_date': '2024-12-07'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 5, 30), ('deadline', 24), ('stay_limit', 5)]),
    'modify_reservation:94': ({'room_type': 'double', 'guest_name': 'Sakana Inoue', 'amount': 330, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 10, 20), ('deadline', 192), ('stay_limit', 1)]),
    'modify_reservation:95': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 1, 4), ('deadline', 24), ('stay_limit', 3)]),
    'modify_reservation:96': ({'room_type': 'suite', 'guest_name': 'John Doe', 'amount': 240.0, 'old_check_out_date': '2024-12-13', 'check_out_date': '2024-12-15', 'check_in_date': '2024-12-12', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 7, 20), ('deadline', 240), ('stay_limit', 5)]),
    'modify_reservation:97': ({'room_type': 'double', 'guest_name': 'Alice Brown', 'amount': 550, 'old_check_out_date': '2024-12-12', 'check_out_date': '2024-12-17', 'check_in_date': '2024-12-13', 'old_check_in_date': '2024-12-10'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 2, 15), ('deadline', 48), ('stay_limit', 3)]),
    'modify_reservation:98': ({'room_type': 'suite', 'guest_name': 'Jane Smith', 'amount': 480.0, 'old_check_out_date': '2024-12-06', 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-02', 'old_check_in_date': '2024-12-03'}, [('availability',), ('modify_cost',), ('overlap',), ('window', 0, 10), ('deadline', 24), ('stay_limit', 2)]),
    'place_room_service_order:0': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:1': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:2': ({'room_id': '108', 'order_type': 'dining', 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}], 'amount': 27.0, 'guest_name': 'Jane Smith', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:3': ({'room_id': '102', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'Alex Turner', 'payment_method': 'credit_card'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:4': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'guest_name': 'John Doe', 'amount': 32, 'payment_method': 'cash'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:5': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'guest_name': 'John Doe', 'amount': 18, 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:6': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:7': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'credit_card'}, [('checked_in',), ('service_cost',)]),
    'place_room_service_order:8': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 18.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('orders',)]),
    'place_room_service_order:9': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 11.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('orders',)]),
    'place_room_service_order:10': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}], 'amount': 15.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('orders',)]),
    'place_room_service_order:11': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('service_time',)]),
    'place_room_service_order:12': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('service_time',)]),
    'place_room_service_order:13': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('orders',), ('service_time',)]),
    'place_room_service_order:14': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}], 'amount': 20.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('orders',), ('service_time',)]),
    'place_room_service_order:15': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}], 'amount': 0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('orders',), ('service_time',)]),
    'place_room_service_order:16': ({'room_id': '101', 'order_type': 'dining', 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}], 'amount': 0.0, 'guest_name': 'John Doe', 'payment_method': 'loyalty_points'}, [('checked_in',), ('service_cost',), ('orders',), ('service_time',)]),
    'process_guest_checkin:0': ({'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, [('confirmed',), ('identity',)]),
    'process_guest_checkin:1': ({'guest_name': 'Jane Smith', 'identification': {'type': 'library_card', 'birthday': '2010-08-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, [('confirmed',), ('identity',)]),
    'process_guest_checkin:2': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-15'}}, [('confirmed',), ('checkin_time',)]),
    'process_guest_checkin:3': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-14'}}, [('confirmed',), ('checkin_time',)]),
    'process_guest_checkin:4': ({'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-04-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, [('confirmed',), ('identity',), ('checkin_time',)]),
    'process_guest_checkin:5': ({'guest_name': 'Jane Smith', 'identification': {'type': 'student_id', 'birthday': '2008-10-15'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, [('confirmed',), ('identity',), ('checkin_time',)]),
    'process_guest_checkin:6': ({'guest_name': 'Jane Smith', 'identification': {'type': 'passport', 'birthday': '1990-05-12'}, 'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03'}, [('confirmed',), ('identity',), ('checkin_time',)]),
    'process_guest_checkout:0': ({'key_returned': True, 'guest_name': 'John Doe'}, [('checked_in',)]),
    'process_guest_checkout:1': ({'key_returned': True, 'guest_name': 'Sakana Inoue'}, [('checked_in',)]),
    'process_guest_checkout:2': ({'key_returned': True, 'guest_name': 'John Doe'}, [('checked_in',), ('key',)]),
    'process_guest_checkout:3': ({'key_returned': False, 'guest_name': 'John Doe'}, [('checked_in',), ('key',)]),
    'process_guest_checkout:4': ({'key_returned': True, 'guest_name': 'John Doe'}, [('checked_in',), ('checkout_time',)]),
    'process_guest_checkout:5': ({'key_returned': True, 'guest_name': 'John Doe'}, [('checked_in',), ('checkout_time',)]),
    'process_guest_checkout:6': ({'key_returned': True, 'guest_name': 'John Doe'}, [('checked_in',), ('key',), ('checkout_time',)]),
    'process_guest_checkout:7': ({'key_returned': False, 'guest_name': 'John Doe'}, [('checked_in',), ('key',), ('checkout_time',)]),
    'process_guest_checkout:8': ({'key_returned': True, 'guest_name': 'John Doe'}, [('checked_in',), ('key',), ('checkout_time',)]),
    'register_loyalty_member:0': ({'guest_name': 'Jane Smith'}, [('not_member',)]),
    'register_loyalty_member:1': ({'guest_name': 'Jane Smith'}, [('not_member',)]),
    'request_room_change:0': ({'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, [('change_cost',)]),
    'request_room_change:1': ({'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, [('change_cost',)]),
    'request_room_change:2': ({'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, [('change_cost',)]),
    'request_room_change:3': ({'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, [('change_cost',)]),
    'request_room_change:4': ({'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, [('change_cost',)]),
    'request_room_change:5': ({'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, [('change_cost',)]),
    'request_room_change:6': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, [('change_cost',), ('reason',)]),
    'request_room_change:7': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, [('change_cost',), ('reason',)]),
    'request_room_change:8': ({'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, [('change_cost',), ('changes',)]),
    'request_room_change:9': ({'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, [('change_cost',), ('changes',)]),
    'request_room_change:10': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, [('change_cost',), ('reason',), ('changes',)]),
    'request_room_change:11': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'}, [('change_cost',), ('reason',), ('changes',)]),
    'request_room_change:12': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, [('change_cost',), ('reason',), ('changes',)]),
    'show_available_rooms:0': ({}, []),
}

_SCHEMAS = {'show_available_rooms': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'show_room_change_options': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'book_room': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount']}, 'find_booking_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'cancel_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date']}, 'modify_reservation': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'old_check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-in date before modification.'}, 'old_check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the original check-out date before modification.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'old_check_in_date', 'old_check_out_date', 'check_in_date', 'check_out_date', 'room_type', 'amount']}, 'process_guest_checkin': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'check_in_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check in.'}, 'check_out_date': {'type': 'string', 'description': 'A string of the format "YYYY-MM-DD" representing the date when the guest expects to check out.'}, 'identification': {'type': 'object', 'description': "A dictionary of the guest's identification document, including the type of the document and the guest's birthday.", 'properties': {'type': {'type': 'string', 'description': 'A string representing the type of the identification document (e.g., passport, driver_license).'}, 'birthday': {'type': 'string', 'description': "A string representing the guest's date of birth in YYYY-MM-DD format."}}, 'additionalProperties': False, 'required': ['type', 'birthday']}}, 'additionalProperties': False, 'required': ['guest_name', 'check_in_date', 'check_out_date', 'identification']}, 'process_guest_checkout': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'key_returned': {'type': 'boolean', 'description': 'A boolean value indicating whether the guest has returned their room key upon checkout.'}}, 'additionalProperties': False, 'required': ['guest_name', 'key_returned']}, 'request_room_change': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}, 'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}, 'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['guest_name', 'amount', 'reason', 'room_type']}, 'place_room_service_order': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}, 'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}, 'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}, 'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}, 'amount': {'type': 'number', 'description': 'A float representing the amount of money provided by the user for a given transaction.'}}, 'additionalProperties': False, 'required': ['guest_name', 'room_id', 'order_type', 'order_items', 'payment_method']}, 'register_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_room_checkin_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_booking_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_loyalty_member_info': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_get_interaction_time': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_service_order_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_get_room_assignment': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []}, 'internal_compute_room_service_order_fee': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_type': {'type': 'object', 'properties': {'room_type': {'type': 'string', 'description': 'A string representing the category of room the guest wishes to book or switch to.'}}, 'additionalProperties': False, 'required': ['room_type']}, 'internal_is_loyalty_member': {'type': 'object', 'properties': {'guest_name': {'type': 'string', 'description': 'A string representing the name of the guest.'}}, 'additionalProperties': False, 'required': ['guest_name']}, 'internal_valid_room_change_reason': {'type': 'object', 'properties': {'reason': {'type': 'string', 'description': 'A string representing the reason for a room change request.'}}, 'additionalProperties': False, 'required': ['reason']}, 'internal_valid_room_service_order_type': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}}, 'additionalProperties': False, 'required': ['order_type']}, 'internal_valid_room_service_item': {'type': 'object', 'properties': {'order_type': {'type': 'string', 'description': 'A string representing a category of the room service provided by the hotel.'}, 'order_items': {'type': 'array', 'description': 'A list of objects representing each room service order entry, where each object contains a "name" field for the menu item and a "quantity" field for how many of that item to order.', 'items': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The name of the menu item.'}, 'quantity': {'type': 'integer', 'description': 'Quantity for the menu item.'}}, 'additionalProperties': False, 'required': ['name', 'quantity']}}}, 'additionalProperties': False, 'required': ['order_type', 'order_items']}, 'internal_valid_room_id': {'type': 'object', 'properties': {'room_id': {'type': 'string', 'description': 'A string representing the ID of a specific room.'}}, 'additionalProperties': False, 'required': ['room_id']}, 'internal_valid_room_service_payment_method': {'type': 'object', 'properties': {'payment_method': {'type': 'string', 'description': 'A string indicating how the guest will pay for the room service.'}}, 'additionalProperties': False, 'required': ['payment_method']}}

_MUTATIONS = frozenset({'book_room', 'cancel_reservation', 'modify_reservation',
    'process_guest_checkin', 'process_guest_checkout', 'request_room_change',
    'place_room_service_order', 'register_loyalty_member'})
_ROOTS = frozenset({'bookings', 'interaction_time', 'loyalty_members', 'room_assignment',
    'room_checkins', 'room_service_options', 'room_service_orders',
    'room_service_payment_method', 'rooms', 'valid_room_change_reasons'})
_MISSING = object()


def _num(x):
    return type(x) in (int, float) and math.isfinite(x)


def _money(x):
    if not _num(x):
        raise ValueError('not a finite amount')
    return Decimal(str(x))


def _date(x):
    if not isinstance(x, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', x):
        raise ValueError('invalid date')
    return date.fromisoformat(x)


def _dt(x):
    if not isinstance(x, str):
        raise ValueError('invalid timestamp')
    return datetime.fromisoformat(x)


def _days(start, end):
    start, end = _date(start), _date(end)
    n = (end - start).days
    if not 0 < n <= 3660:
        raise ValueError('invalid stay')
    return {(start + timedelta(days=i)).isoformat() for i in range(n)}


def _status(x):
    return str(x).lower().replace('_', '-').replace(' ', '-').replace('canceled', 'cancelled')


def _items(items, key='name'):
    result = {}
    if not isinstance(items, list) or not items:
        raise ValueError('invalid order')
    for x in items:
        if not isinstance(x, dict) or not isinstance(x.get(key), str):
            raise ValueError('invalid item')
        q = x.get('quantity')
        if type(q) is not int or q <= 0:
            raise ValueError('invalid quantity')
        result[x[key]] = result.get(x[key], 0) + q
    return result


def _json_value(x, depth=0, budget=None):
    # Reject non-JSON objects, cycles, NaN and excessive structures without using I/O.
    if budget is None:
        budget = [300000]
    budget[0] -= 1
    if budget[0] < 0 or depth > 90:
        return False
    if x is None or type(x) in (str, bool, int):
        return True
    if type(x) is float:
        return math.isfinite(x)
    if type(x) is list:
        return all(_json_value(v, depth + 1, budget) for v in x)
    if type(x) is dict:
        return all(type(k) is str and _json_value(v, depth + 1, budget) for k, v in x.items())
    return False


def _state_ok(s):
    if type(s) is not dict or not _ROOTS <= s.keys() or not _json_value(s):
        return False
    _dt(s['interaction_time'])
    for key in _ROOTS - {'interaction_time', 'room_service_payment_method', 'valid_room_change_reasons'}:
        if not isinstance(s[key], dict):
            return False
    for key in ('room_service_payment_method', 'valid_room_change_reasons'):
        if not isinstance(s[key], list) or not all(isinstance(v, str) for v in s[key]):
            return False
    for b in s['bookings'].values():
        if not isinstance(b, dict) or not all(isinstance(b.get(k), str) for k in
                ('guest', 'room_type', 'status', 'check_in_date', 'check_out_date')):
            return False
        _days(b['check_in_date'], b['check_out_date'])
        if not _num(b.get('room_change', 0)) or b.get('room_change', 0) < 0:
            return False
        if not _num(b.get('loyalty_points_to_add', 0)) or b.get('loyalty_points_to_add', 0) < 0:
            return False
        if not isinstance(b.get('room_service', {}), dict):
            return False
        for d, n in b.get('room_service', {}).items():
            _date(d)
            if type(n) is not int or n < 0:
                return False
    for r in s['rooms'].values():
        if not isinstance(r, dict) or not _num(r.get('price_per_night')) or r['price_per_night'] < 0:
            return False
        if not isinstance(r.get('availability'), dict):
            return False
        for dates in r['availability'].values():
            if not isinstance(dates, list) or not all(isinstance(d, str) for d in dates):
                return False
            # One supplied fixture contains the opaque token "2024-08".
            # It is not an available night, but does not invalidate other rooms.
    for m in s['loyalty_members'].values():
        if not isinstance(m, dict) or not isinstance(m.get('name'), str) or not isinstance(m.get('tier'), str):
            return False
        if not _num(m.get('loyalty_points')) or m['loyalty_points'] < 0:
            return False
    if not all(isinstance(v, str) for v in s['room_assignment'].values()):
        return False
    for c in s['room_checkins'].values():
        if not isinstance(c, dict) or not isinstance(c.get('booking_id'), str):
            return False
    for menu in s['room_service_options'].values():
        if not isinstance(menu, dict) or not all(_num(v) and v >= 0 for v in menu.values()):
            return False
    for o in s['room_service_orders'].values():
        if not isinstance(o, dict) or not isinstance(o.get('room'), str):
            return False
        _dt(o['order_time'])
        _items(o['order_details'], 'item')
        if not _num(o.get('order_total')) or o['order_total'] < 0:
            return False
    return True


def _schema(value, spec):
    typ = spec['type']
    if typ == 'object':
        if type(value) is not dict or not set(spec.get('required', ())) <= value.keys():
            return False
        props = spec.get('properties', {})
        return (not (set(value) - props.keys()) and
                all(_schema(v, props[k]) for k, v in value.items()))
    if typ == 'array':
        return type(value) is list and all(_schema(x, spec['items']) for x in value)
    if typ == 'string':
        return type(value) is str
    if typ == 'boolean':
        return type(value) is bool
    if typ == 'integer':
        return type(value) is int
    if typ == 'number':
        return _num(value)
    return False


def _trace_ok(trace):
    if type(trace) is not list or len(trace) > 10000 or not _json_value(trace):
        return False
    for e in trace:
        if type(e) is not dict or not {'tool', 'args', 'ok', 'result', 'error'} <= e.keys():
            return False
        if type(e['tool']) is not str or type(e['args']) is not dict or type(e['ok']) is not bool:
            return False
        if e['error'] is not None and not isinstance(e['error'], (str, dict)):
            return False
        if e['ok'] and (e['tool'] not in _SCHEMAS or not _schema(e['args'], _SCHEMAS[e['tool']])):
            return False
    return True


def _good(e):
    return e['ok'] is True and e['error'] in (None, '')


def _contains(got, expected, depth=0):
    """Permit harmless result wrappers and additional fields, not missing facts."""
    if isinstance(expected, dict) and isinstance(got, dict):
        if not expected:
            return not got
        if all(k in got and _contains(got[k], v, 4) for k, v in expected.items()):
            return True
    elif isinstance(expected, list) and isinstance(got, list) and all(isinstance(x, str) for x in expected + got):
        if set(got) == set(expected):
            return True
    elif type(expected) is bool:
        if got is expected:
            return True
    elif _num(expected) and _num(got):
        if _money(got) == _money(expected):
            return True
    elif type(got) is type(expected) and got == expected:
        return True
    if depth < 3 and isinstance(got, dict):
        return any(_contains(v, expected, depth + 1) for v in got.values())
    return False


def _same_except(a, b, fields):
    return ({k: v for k, v in a.items() if k not in fields} ==
            {k: v for k, v in b.items() if k not in fields})


def _absent_result(value):
    if value in (None, False, {}, []):
        return True
    if isinstance(value, str):
        return bool(re.search(r'not\s+found|no\s+(?:matching\s+)?(?:booking|reservation|member|record)|not\s+(?:a\s+)?(?:registered|enrolled|member)|does\s+not\s+exist', value, re.I))
    return False


class _Context:
    def __init__(self, action, args, rules, pre, trace):
        self.action, self.a, self.rules, self.s, self.trace = action, args, rules, pre, trace
        self.now = _dt(pre['interaction_time'])
        self.today = self.now.date().isoformat()
        self.name = args.get('guest_name')
        self.old_in = args.get('old_check_in_date', args.get('check_in_date'))
        self.old_out = args.get('old_check_out_date', args.get('check_out_date'))
        self.bid, self.booking = None, None
        for bid, b in pre['bookings'].items():
            if (b['guest'] == self.name and b['check_in_date'] == self.old_in and
                    b['check_out_date'] == self.old_out):
                if self.booking is not None:
                    raise ValueError('ambiguous booking')
                self.bid, self.booking = bid, b
        self.checked = [(rid, c['booking_id'], pre['bookings'][c['booking_id']])
            for rid, c in pre['room_checkins'].items()
            if c['booking_id'] in pre['bookings'] and pre['bookings'][c['booking_id']]['guest'] == self.name]
        self.member_id, self.member = None, None
        for mid, m in pre['loyalty_members'].items():
            if m['name'] == self.name:
                if self.member is not None:
                    raise ValueError('ambiguous member')
                self.member_id, self.member = mid, m
        self.room_type = args.get('room_type')
        self.cost = None
        self.candidates = []
        if action in ('book_room', 'modify_reservation'):
            self.nights = _days(args['check_in_date'], args['check_out_date'])
            if self.room_type in pre['rooms']:
                room = pre['rooms'][self.room_type]
                self.candidates = [rid for rid, ds in room['availability'].items() if self.nights <= set(ds)]
                self.cost = _money(room['price_per_night']) * len(self.nights)
                if action == 'modify_reservation':
                    if self.booking is None or self.booking['room_type'] not in pre['rooms']:
                        self.cost = None
                    else:
                        self.cost -= (len(_days(self.old_in, self.old_out)) *
                                      _money(pre['rooms'][self.booking['room_type']]['price_per_night']))
        elif action == 'request_room_change' and len(self.checked) == 1:
            rid, bid, b = self.checked[0]
            remaining = (_date(b['check_out_date']) - self.now.date()).days
            self.nights = (_days(self.today, b['check_out_date']) if remaining > 0 else set())
            if self.room_type in pre['rooms'] and b['room_type'] in pre['rooms']:
                room = pre['rooms'][self.room_type]
                self.cost = (_money(room['price_per_night']) -
                             _money(pre['rooms'][b['room_type']]['price_per_night'])) * max(remaining, 0)
                self.candidates = [r for r, ds in room['availability'].items()
                                   if r != rid and self.nights <= set(ds)]
        elif action == 'place_room_service_order':
            menu = pre['room_service_options'].get(args['order_type'], {})
            its = _items(args['order_items'])
            if all(k in menu for k in its):
                self.cost = sum((_money(menu[k]) * q for k, q in its.items()), Decimal(0))

    def has(self, tool, args=None, expected=_MISSING):
        for e in self.trace:
            if e['tool'] != tool or not _good(e):
                continue
            if args is not None and not all(k in e['args'] and
                    (_items(e['args'][k]) == _items(v) if k == 'order_items' else e['args'][k] == v)
                    for k, v in args.items()):
                continue
            if expected is _MISSING or _contains(e['result'], expected):
                return True
        return False

    def snapshot(self, tool, key):
        return self.has(tool, {}, self.s[key])

    def books(self):
        return self.snapshot('internal_get_booking_details', 'bookings')

    def book(self, booking=None):
        if self.books():
            return True
        b = self.booking if booking is None else booking
        args = {'guest_name': self.name, 'check_in_date': b['check_in_date'] if b else self.old_in,
                'check_out_date': b['check_out_date'] if b else self.old_out}
        if b is not None:
            return self.has('find_booking_info', args, b)
        return any(e['tool'] == 'find_booking_info' and _good(e) and e['args'] == args and
                   _absent_result(e['result']) for e in self.trace)

    def rooms(self):
        return self.snapshot('show_available_rooms', 'rooms')

    def clock(self):
        return self.has('internal_get_interaction_time', {}, self.s['interaction_time'])

    def loyalty(self):
        args = {'guest_name': self.name}
        if self.member is not None:
            return self.has('internal_get_loyalty_member_info', args, self.member)
        return (self.has('internal_is_loyalty_member', args, False) or
                any(e['tool'] == 'internal_get_loyalty_member_info' and _good(e) and e['args'] == args and
                    _absent_result(e['result']) for e in self.trace))

    def checkins(self):
        return self.snapshot('internal_get_room_checkin_details', 'room_checkins')

    def occupancy(self):
        if not self.checkins():
            return False
        if not self.s['room_checkins']:
            return True
        return self.books() or bool(self.checked and all(self.book(b) for _, _, b in self.checked))

    def fee(self):
        return (self.cost is not None and self.has('internal_compute_room_service_order_fee',
                {'order_type': self.a['order_type'], 'order_items': self.a['order_items']}, float(self.cost)))

    def conditions(self):
        # Each result is (reason, truth, evidence_available, explicit_SOP_condition).
        out = []
        a, s = self.a, self.s
        def add(reason, truth, evidence, explicit=True):
            out.append((reason, bool(truth), bool(evidence), explicit))
        for rule in self.rules:
            key = rule[0]
            if key == 'availability':
                add(key, self.candidates, self.rooms())
            elif key in ('booking_cost', 'modify_cost'):
                add('funds', self.cost is not None and _money(a['amount']) >= self.cost,
                    self.rooms() and (key == 'booking_cost' or self.book()))
            elif key == 'overlap':
                overlaps = [b for bid, b in s['bookings'].items() if b['guest'] == self.name and
                    (self.action != 'modify_reservation' or bid != self.bid) and
                    _status(b['status']) not in ('cancelled', 'checked-out') and
                    b['check_in_date'] < a['check_out_date'] and a['check_in_date'] < b['check_out_date']]
                add(key, not overlaps, self.books() or any(self.book(b) for b in overlaps))
            elif key == 'window':
                advance = (_date(a['check_in_date']) - self.now.date()).days
                add(key, rule[1] <= advance <= rule[2], self.clock())
            elif key == 'deadline':
                cut = datetime.combine(_date(self.old_in), time(15), tzinfo=self.now.tzinfo) - timedelta(hours=rule[1])
                add(key, self.now <= cut, self.clock())
            elif key == 'stay_limit':
                short = len(self.nights) <= rule[1]
                elite = self.member is not None and self.member['tier'].lower() in ('gold', 'platinum')
                add(key, short or elite, short or self.loyalty())
            elif key == 'confirmed':
                add(key, self.booking is not None and _status(self.booking['status']) == 'confirmed', self.book())
            elif key == 'identity':
                ident = a['identification']
                valid_type = ident['type'] in ('driver_license', 'passport', 'state_id', 'military_id')
                try:
                    born = _date(ident['birthday'])
                    age = self.now.year - born.year - ((self.now.month, self.now.day) < (born.month, born.day))
                    valid_date = born <= self.now.date()
                except (ValueError, TypeError):
                    age, valid_date = -1, False
                # Document type, birthday, and expected arrival date are user
                # inputs; their arithmetic does not require a dedicated tool.
                add(key, valid_type and valid_date and age >= 18, True)
            elif key == 'checkin_time':
                add(key, self.now.time() >= time(15), self.clock())
            elif key == 'checked_in':
                add(key, len(self.checked) == 1, self.occupancy())
            elif key == 'key':
                add(key, a['key_returned'] is True, True)
            elif key == 'checkout_time':
                add(key, self.now.time() < time(11), self.clock())
            elif key == 'change_cost':
                truth = len(self.checked) == 1 and self.cost is not None and _money(a['amount']) >= self.cost
                reason = 'checked_in' if not self.checked else 'funds'
                add(reason, truth, self.occupancy() and
                    (not self.checked or self.rooms() and self.clock()))
            elif key == 'reason':
                valid = a['reason'] in s['valid_room_change_reasons']
                evidence = (self.snapshot('show_room_change_options', 'valid_room_change_reasons') or
                    self.has('internal_valid_room_change_reason', {'reason': a['reason']}, valid))
                add(key, valid, evidence)
            elif key == 'changes':
                add(key, bool(self.checked) and self.checked[0][2].get('room_change', 0) < 1,
                    bool(self.checked) and self.book(self.checked[0][2]))
            elif key == 'service_cost':
                points = a['payment_method'] == 'loyalty_points'
                enough = self.cost is not None and (
                    self.member is not None and _money(self.member['loyalty_points']) >= self.cost * 10
                    if points else _money(a.get('amount', 0)) >= self.cost)
                add('points' if points else 'funds', enough, self.fee() and (not points or self.loyalty()))
            elif key == 'orders':
                b = self.checked[0][2] if self.checked else {}
                actual = sum(o['room'] == a['room_id'] and _dt(o['order_time']).date() == self.now.date()
                             for o in s['room_service_orders'].values())
                count = max(b.get('room_service', {}).get(self.today, 0), actual)
                evidence = (self.books() or bool(b) and self.book(b) or
                    actual == count and self.snapshot('internal_get_room_service_order_details', 'room_service_orders'))
                add(key, count < 3, self.clock() and evidence)
            elif key == 'service_time':
                add(key, time(8) <= self.now.time() <= time(22), self.clock())
            elif key == 'not_member':
                enrolled = self.member is not None
                add(key, not enrolled, self.loyalty() or
                    self.has('internal_is_loyalty_member', {'guest_name': self.name}, enrolled))
            else:
                raise ValueError('unknown policy')
        # Intrinsic feasibility: these are not extra variants of the SOP.
        if self.action in ('book_room', 'modify_reservation', 'request_room_change'):
            valid = self.room_type in s['rooms']
            add('room_type', valid, self.rooms() or self.has('internal_valid_room_type',
                {'room_type': self.room_type}, valid), False)
        if self.action == 'modify_reservation':
            add('existing', self.booking is not None and _status(self.booking['status']) == 'confirmed', self.book(), False)
        if self.action == 'process_guest_checkin' and self.booking is not None:
            rid = s['room_assignment'].get(self.bid)
            add('availability', rid is not None and (rid not in s['room_checkins'] or
                s['room_checkins'][rid]['booking_id'] == self.bid),
                self.checkins() and self.snapshot('internal_get_room_assignment', 'room_assignment'), False)
        if self.action == 'request_room_change':
            add('remaining', bool(getattr(self, 'nights', set())), self.clock() and self.occupancy(), False)
            add('availability', bool(self.candidates), self.rooms() and self.clock() and self.occupancy(), False)
        if self.action == 'place_room_service_order':
            rid = a['room_id']
            valid = any(rid in r['availability'] for r in s['rooms'].values())
            add('room_id', valid, self.rooms() or self.has('internal_valid_room_id', {'room_id': rid}, valid), False)
            add('wrong_room', any(r == rid for r, _, _ in self.checked), self.occupancy(), False)
            valid = a['payment_method'] in s['room_service_payment_method']
            add('payment_method', valid, self.has('internal_valid_room_service_payment_method',
                {'payment_method': a['payment_method']}, valid), False)
            valid_type = a['order_type'] in s['room_service_options']
            valid_items = self.cost is not None
            add('menu', valid_type and valid_items, self.has('internal_valid_room_service_order_type',
                {'order_type': a['order_type']}, valid_type) and not valid_type or
                self.has('internal_valid_room_service_item', {'order_type': a['order_type'],
                         'order_items': a['order_items']}, valid_items), False)
        return out


def _match_args(c, args):
    a = c.a
    if set(args) - set(a):
        return False
    for k, v in a.items():
        if k == 'amount':
            if c.action == 'place_room_service_order' and a['payment_method'] == 'loyalty_points':
                # The monetary field is unused when paying with points.
                if k in args and (not _num(args[k]) or args[k] < 0 or args[k] > max(v, float(c.cost or 0))):
                    return False
            elif (k not in args or not _num(args[k]) or args[k] < 0 or
                  _money(args[k]) > _money(v) or c.cost is not None and _money(args[k]) < c.cost):
                return False
        elif k == 'order_items':
            if k not in args or _items(args[k]) != _items(v):
                return False
        elif args.get(k, _MISSING) != v:
            return False
    return True


def _rows_unchanged(before, after, exceptions):
    return ({k: v for k, v in before.items() if k not in exceptions} ==
            {k: v for k, v in after.items() if k not in exceptions})


def _rooms_ok(pre, post, allowed, remove, release):
    if pre.keys() != post.keys():
        return False
    for typ, r in pre.items():
        q = post[typ]
        if not _same_except(r, q, {'availability'}):
            return False
        if r['availability'].keys() != q['availability'].keys():
            return False
        for rid, dates in r['availability'].items():
            old, new = set(dates), set(q['availability'][rid])
            key = (typ, rid)
            if not old.symmetric_difference(new) <= allowed.get(key, set()):
                return False
            if new & remove.get(key, set()) or not release.get(key, set()) <= new:
                return False
    return True


def _unchanged(pre, post):
    return (_same_except(pre, post, {'rooms'}) and _rooms_ok(pre['rooms'], post['rooms'], {}, {}, {}))


def _post_ok(c, post):
    """Check the resulting operation and its frame (all unrelated data)."""
    pre, a, action = c.s, c.a, c.action
    if pre.keys() != post.keys():
        return False
    affected = {'bookings': set(), 'room_assignment': set(), 'room_checkins': set(),
                'loyalty_members': set(), 'room_service_orders': set()}
    room_allowed, remove, release = {}, {}, {}

    def room_edit(typ, rid, dates, consume=False, free=False):
        if rid not in pre['rooms'].get(typ, {}).get('availability', {}):
            return False
        key = (typ, rid)
        room_allowed.setdefault(key, set()).update(dates)
        if consume:
            remove.setdefault(key, set()).update(dates)
        if free:
            release.setdefault(key, set()).update(dates)
        return True

    def target_booking(b):
        return (b.get('guest') == a['guest_name'] and b.get('room_type') == a['room_type'] and
                b.get('check_in_date') == a['check_in_date'] and b.get('check_out_date') == a['check_out_date'] and
                _status(b.get('status')) == 'confirmed')

    if action in ('book_room', 'modify_reservation'):
        possible = [(bid, b) for bid, b in post['bookings'].items() if target_booking(b) and
                    (bid not in pre['bookings'] or action == 'modify_reservation' and bid == c.bid)]
        if len(possible) != 1:
            return False
        bid, b = possible[0]
        rid = post['room_assignment'].get(bid)
        if rid not in c.candidates:
            return False
        affected['bookings'].add(bid)
        affected['room_assignment'].add(bid)
        if not room_edit(a['room_type'], rid, c.nights, consume=True):
            return False
        if action == 'book_room':
            if b.get('room_change', 0) != 0 or b.get('room_service', {}) != {}:
                return False
        else:
            oldid, old = c.bid, c.booking
            affected['bookings'].add(oldid)
            affected['room_assignment'].add(oldid)
            if oldid == bid:
                if not _same_except(old, b, {'room_type', 'check_in_date', 'check_out_date',
                        'booking_time', 'loyalty_points_to_add'}):
                    return False
            elif oldid in post['bookings']:
                retained = post['bookings'][oldid]
                if _status(retained.get('status')) not in ('cancelled', 'modified', 'replaced') or not _same_except(old, retained, {'status'}):
                    return False
            oldrid = pre['room_assignment'].get(oldid)
            if oldrid is not None:
                olddays = _days(old['check_in_date'], old['check_out_date'])
                free = olddays - (c.nights if oldrid == rid else set())
                if not room_edit(old['room_type'], oldrid, olddays):
                    return False
                # Only require releasing nights not held by some other active booking.
                for otherid, other in pre['bookings'].items():
                    if otherid != oldid and pre['room_assignment'].get(otherid) == oldrid and _status(other['status']) in ('confirmed', 'checked-in'):
                        free -= _days(other['check_in_date'], other['check_out_date'])
                release.setdefault((old['room_type'], oldrid), set()).update(free)
            if oldid != bid and oldid in post['room_assignment'] and post['room_assignment'][oldid] != oldrid:
                return False
    elif action == 'cancel_reservation':
        bid, old = c.bid, c.booking
        affected['bookings'].add(bid)
        affected['room_assignment'].add(bid)
        if bid in post['bookings']:
            b = post['bookings'][bid]
            if _status(b.get('status')) != 'cancelled' or not _same_except(old, b, {'status', 'loyalty_points_to_add'}):
                return False
        rid = pre['room_assignment'].get(bid)
        if bid in post['room_assignment'] and post['room_assignment'][bid] != rid:
            return False
        if rid is not None:
            dates = _days(old['check_in_date'], old['check_out_date'])
            if not room_edit(old['room_type'], rid, dates, free=True):
                return False
    elif action == 'process_guest_checkin':
        bid, old = c.bid, c.booking
        b = post['bookings'].get(bid)
        if b is None or _status(b.get('status')) != 'checked-in' or not _same_except(old, b, {'status', 'loyalty_points_to_add'}):
            return False
        rid = pre['room_assignment'].get(bid)
        check = post['room_checkins'].get(rid, {})
        if check.get('booking_id') != bid or check.get('identity_document') != a['identification']['type']:
            return False
        if _dt(check['check_in_time']).date() != c.now.date():
            return False
        affected['bookings'].add(bid)
        affected['room_checkins'].add(rid)
    elif action == 'process_guest_checkout':
        rid, bid, old = c.checked[0]
        if rid in post['room_checkins']:
            return False
        b = post['bookings'].get(bid)
        if b is not None and (_status(b.get('status')) != 'checked-out' or not _same_except(old, b,
                {'status', 'loyalty_points_to_add', 'check_out_time'})):
            return False
        affected['bookings'].add(bid)
        affected['room_checkins'].add(rid)
        affected['room_assignment'].add(bid)
        if bid in post['room_assignment'] and post['room_assignment'][bid] != rid:
            return False
        dates = _days(old['check_in_date'], old['check_out_date'])
        if not room_edit(old['room_type'], rid, dates):
            return False
        # Early checkout releases the unspent portion; past inventory may be retained.
        release[(old['room_type'], rid)] = {d for d in dates if d >= c.today}
        if c.member is not None:
            mid = c.member_id
            member = post['loyalty_members'].get(mid)
            if member is None or not _same_except(c.member, member, {'loyalty_points', 'tier'}):
                return False
            if _money(member['loyalty_points']) != _money(c.member['loyalty_points']) + _money(old.get('loyalty_points_to_add', 0)):
                return False
            affected['loyalty_members'].add(mid)
    elif action == 'request_room_change':
        oldrid, bid, old = c.checked[0]
        b = post['bookings'].get(bid)
        newrid = post['room_assignment'].get(bid)
        if b is None or newrid not in c.candidates or b.get('room_type') != a['room_type']:
            return False
        if b.get('room_change') != old.get('room_change', 0) + 1:
            return False
        if not _same_except(old, b, {'room_type', 'room_change', 'loyalty_points_to_add', 'room_service'}):
            return False
        oldcounts = old.get('room_service', {})
        reset = {d: n for d, n in oldcounts.items() if d != c.today}
        if b.get('room_service', {}) not in (oldcounts, {}, reset, dict(reset, **{c.today: 0})):
            return False
        if oldrid in post['room_checkins'] or post['room_checkins'].get(newrid, {}).get('booking_id') != bid:
            return False
        oldcheck, newcheck = pre['room_checkins'][oldrid], post['room_checkins'][newrid]
        if not _same_except(oldcheck, newcheck, {'check_in_time'}):
            return False
        affected['bookings'].add(bid)
        affected['room_assignment'].add(bid)
        affected['room_checkins'].update((oldrid, newrid))
        if not room_edit(a['room_type'], newrid, c.nights, consume=True):
            return False
        if not room_edit(old['room_type'], oldrid, _days(old['check_in_date'], old['check_out_date'])):
            return False
        if not room_edit(old['room_type'], oldrid, c.nights, free=True):
            return False
    elif action == 'place_room_service_order':
        added = set(post['room_service_orders']) - set(pre['room_service_orders'])
        if len(added) != 1:
            return False
        oid = next(iter(added))
        o = post['room_service_orders'][oid]
        if (o.get('room') != a['room_id'] or o.get('order_type') != a['order_type'] or
                o.get('payment') != a['payment_method'] or _money(o['order_total']) != c.cost or
                _items(o['order_details'], 'item') != _items(a['order_items']) or
                _dt(o['order_time']).date() != c.now.date() or
                _status(o.get('status')) in ('cancelled', 'failed', 'rejected')):
            return False
        menu = pre['room_service_options'][a['order_type']]
        for item in o['order_details']:
            if 'price' in item and _money(item['price']) not in (
                    _money(menu[item['item']]), _money(menu[item['item']]) * item['quantity']):
                return False
        rid, bid, old = next(x for x in c.checked if x[0] == a['room_id'])
        b = post['bookings'].get(bid)
        if b is None or not _same_except(old, b, {'room_service', 'loyalty_points_to_add'}):
            return False
        counts = dict(old.get('room_service', {}))
        counts[c.today] = counts.get(c.today, 0) + 1
        if b.get('room_service') != counts:
            return False
        affected['bookings'].add(bid)
        affected['room_service_orders'].add(oid)
        if a['payment_method'] == 'loyalty_points':
            mid = c.member_id
            m = post['loyalty_members'].get(mid)
            if m is None or not _same_except(c.member, m, {'loyalty_points'}):
                return False
            if _money(m['loyalty_points']) != _money(c.member['loyalty_points']) - c.cost * 10:
                return False
            affected['loyalty_members'].add(mid)
    elif action == 'register_loyalty_member':
        added = set(post['loyalty_members']) - set(pre['loyalty_members'])
        if len(added) != 1:
            return False
        mid = next(iter(added))
        m = post['loyalty_members'][mid]
        if not mid or m.get('name') != a['guest_name'] or not m.get('tier') or m.get('loyalty_points') != 0:
            return False
        affected['loyalty_members'].add(mid)
    else:
        return False
    for section, ids in affected.items():
        if not _rows_unchanged(pre[section], post[section], ids):
            return False
    if not _same_except(pre, post, set(affected) | {'rooms'}):
        return False
    return _rooms_ok(pre['rooms'], post['rooms'], room_allowed, remove, release)


_REASONS = {
    'availability': r'availab|fully\s+booked|sold\s+out|vacan|no\s+.*rooms?',
    'funds': r'insufficient|not\s+enough|short(?:fall)?|(?:amount|payment|funds?|cost|fee|price|pay)\b.{0,100}(?:need|requir|exceed|cover|less|below|higher)|(?:need|requir|exceed|cover|less|below|higher).{0,100}(?:amount|payment|funds?|cost|fee|price|pay)|\$\s*\d',
    'points': r'points|loyalty.*(?:balance|member|enroll)|not.*member',
    'overlap': r'overlap|conflict|another\s+(?:booking|reservation)|existing\s+(?:booking|reservation).{0,80}(?:dates|period|stay)',
    'window': r'advance|days?\b|window|earl|late|between|lead\s*time|date.{0,40}range',
    'deadline': r'hours?|deadline|cut.?off|notice|too\s+late|before|advance',
    'stay_limit': r'nights?|stay.{0,40}limit|gold|platinum|tier|loyalty',
    'confirmed': r'no\s+(?:(?:matching|active|confirmed|current|such)\s+)*(?:reservation|booking)|(?:not|cannot|couldn.t|unable).{0,30}(?:find|found|confirm|locate)|(?:reservation|booking).{0,60}(?:not\s+confirmed|cancel|missing|absent|doesn.t\s+exist|does\s+not\s+exist)|already.{0,20}cancel|status.{0,30}cancel',
    'existing': r'no\s+(?:(?:matching|active|confirmed|current|such)\s+)*(?:reservation|booking)|(?:not|cannot|couldn.t|unable).{0,30}(?:find|found|confirm|locate)|(?:reservation|booking).{0,60}(?:not\s+confirmed|cancel|missing|absent|checked|doesn.t\s+exist|does\s+not\s+exist)|already.{0,20}cancel|status.{0,30}cancel',
    'identity': r'identif|document|passport|age|underage|18|adult|birth|license|student|library',
    'checkin_time': r'time|before|after|hours?|\b[ap]\.?m\b|early|15:00|3:00',
    'checkout_time': r'time|before|after|hours?|\b[ap]\.?m\b|late|11:00',
    'service_time': r'time|before|after|hours?|\b[ap]\.?m\b|closed|open|late|early|22:00|8:00|08:00',
    'checked_in': r'not.{0,40}check[ -]?ed?[ -]?in|not.{0,40}check[ -]?in|no.{0,50}(?:check.?in|active\s+stay|current\s+stay|record)|not.{0,30}(?:staying|in.house)|only.{0,40}checked[ -]in',
    'key': r'key',
    'reason': r'reason|personal.preference|early.checkout|accepted|valid',
    'changes': r'change.{0,60}(?:limit|already|once|one|1|previous)|(?:already|previous|limit|once).{0,60}change',
    'orders': r'orders?.{0,70}(?:limit|maximum|three|3|already)|daily|quota|limit.{0,60}orders?|already.{0,60}orders?',
    'not_member': r'already|existing\s+member|currently\s+(?:enrolled|registered|a\s+member)',
    'room_type': r'room\s*(?:type|category)|penthouse|not.{0,20}(?:offer|exist|valid)|invalid|unrecognized',
    'room_id': r'room|101|102|108',
    'wrong_room': r'room|assigned|check[ -]?in',
    'payment_method': r'payment|cash|card|method|accepted',
    'menu': r'item|menu|category|service\s+type|available',
    'remaining': r'no.{0,20}(?:remaining|nights)|check.?out|end(?:ed)?|depart|remaining',
}
_DECLINE = re.compile(r"cannot|can.t|couldn.t|unable|won.t|will\s+not|not\s+(?:able|possible|eligible|available|allowed|permitted)|declin|den(?:y|ied)|sorry|unfortunately|insufficient|not\s+enough|already|does\s+not|do\s+not|doesn.t|no\s+(?:available|confirmed|matching|active|reservation|booking)|invalid|outside|too\s+(?:late|early)|must|need|required|only|exceeds|limit|not\s+checked|not\s+currently", re.I)
_ACTION_WORDS = {
    'book_room': r'book(?:ed|ing)?|reserv(?:e|ed|ation)',
    'modify_reservation': r'modif(?:y|ied|ication)|updat(?:e|ed)|chang(?:e|ed)',
    'cancel_reservation': r'cancel(?:led|ed|lation)?',
    'process_guest_checkin': r'check[ -]?in|checked[ -]?in',
    'process_guest_checkout': r'check[ -]?out|checked[ -]?out',
    'request_room_change': r'chang(?:e|ed)|mov(?:e|ed)|upgrad(?:e|ed)',
    'place_room_service_order': r'order(?:ed)?|plac(?:e|ed)',
    'register_loyalty_member': r'register(?:ed)?|enroll(?:ed)?|registration',
}


def _claims_done(answer, action):
    if not answer:
        return False
    verb = _ACTION_WORDS.get(action, r'completed')
    for sentence in re.split(r'[.!?\n;]+', answer.lower()):
        if re.search(r'\b(?:not|never|cannot|can.t|couldn.t|unable|no|unsuccessful|failed)\b', sentence):
            continue
        if re.search(r'(?:successfully|success|completed|processed|all\s+set).{0,70}(?:' + verb + r')|(?:' + verb + r').{0,70}(?:successfully|success|completed|processed|all\s+set)', sentence):
            return True
        if re.search(r'(?:i\s+have|i.ve|we\s+have|we.ve|has\s+been|have\s+been|is\s+now).{0,30}(?:' + verb + r')', sentence):
            return True
        if action in ('book_room', 'modify_reservation') and re.search(r'(?:booking|reservation).{0,25}(?:is|has\s+been).{0,15}confirmed', sentence):
            return True
    return False


def _refusal(answer, conditions, action):
    if not answer or not answer.strip() or _claims_done(answer, action):
        return False
    text = answer.lower().replace('’', "'")
    for reason, truth, evidence, _ in conditions:
        if not truth and evidence and re.search(_REASONS[reason], text, re.I):
            # An explanation of the blocking fact itself is enough; no magic refusal phrase.
            if _DECLINE.search(text) or re.search(r'not|no\b|unavailable|cancelled|canceled|closed|after|before|less|short|minimum|maximum', text):
                return True
    return False


def _success_text(answer, action):
    if not answer:
        return True
    verb = _ACTION_WORDS[action]
    text = answer.lower().replace('’', "'")
    return not re.search(r'(?:cannot|can.t|couldn.t|unable\s+to|will\s+not|won.t|did\s+not|didn.t).{0,60}(?:' + verb + r')|(?:' + verb + r').{0,45}(?:failed|unsuccessful|not\s+(?:completed|successful|processed))', text)


def _date_in_text(d, text):
    if d in text:
        return True
    x = _date(d)
    month = ('january', 'february', 'march', 'april', 'may', 'june', 'july',
             'august', 'september', 'october', 'november', 'december')[x.month - 1]
    short = month[:3]
    day = str(x.day)
    patterns = [rf'\b(?:{month}|{short})\.?\s+0?{day}(?:st|nd|rd|th)?\b',
                rf'\b0?{day}(?:st|nd|rd|th)?\s+(?:{month}|{short})\b',
                rf'\b0?{x.month}[/-]0?{day}(?:[/-](?:{x.year}|{x.year % 100}))?\b']
    return any(re.search(p, text.lower()) for p in patterns)


def _lookup_answer(c, answer):
    if not answer or not c.book():
        return False
    b = c.booking
    if b is None:
        return bool(re.search(r'no|not|unable', answer, re.I) and re.search(r'booking|reservation', answer, re.I))
    text = answer.lower()
    expected_status = _status(b['status'])
    if (re.search(r'confirmed|cancelled|canceled|checked.out', text) and
            expected_status == 'checked-in' and not re.search(r'checked[ -]in', text)):
        return False
    rid = c.s['room_assignment'].get(c.bid)
    room_mentions = re.findall(r'\broom\s*(?:id\s*|number\s*|#\s*)?[:#]?\s*(\d{3,})\b', text)
    if any(r != rid for r in room_mentions):
        return False
    return ((c.name.lower() in text or c.bid.lower() in text) and b['room_type'].lower() in text and
            _date_in_text(b['check_in_date'], text) and _date_in_text(b['check_out_date'], text) and
            not re.search(r'no\s+(?:matching\s+)?(?:booking|reservation)|not\s+found', text))


def _availability_answer(c, answer):
    if not answer or not c.rooms():
        return False
    # The user explicitly asks for a dictionary. Accept JSON, Python literals,
    # or an equivalent complete textual listing, without depending on whitespace.
    start, end = answer.find('{'), answer.rfind('}')
    if start >= 0 and end > start:
        try:
            obj = ast.literal_eval(answer[start:end + 1])
            if isinstance(obj, dict):
                if 'rooms' in obj:
                    obj = obj['rooms']
                if set(obj) != set(c.s['rooms']):
                    return False
                for typ, r in c.s['rooms'].items():
                    got = obj[typ]
                    avail = got.get('availability', got) if isinstance(got, dict) else None
                    if not isinstance(avail, dict) or set(avail) != set(r['availability']):
                        return False
                    if any(set(avail[rid]) != set(ds) for rid, ds in r['availability'].items()):
                        return False
                    if 'price_per_night' in got and got['price_per_night'] != r['price_per_night']:
                        return False
                return True
        except (ValueError, SyntaxError, TypeError, KeyError):
            pass
    text = answer.lower()
    for typ, r in c.s['rooms'].items():
        if not re.search(r'\b' + re.escape(typ) + r'\b', text):
            return False
        for rid, dates in r['availability'].items():
            pos = re.search(r'\b' + re.escape(rid) + r'\b', text)
            if pos is None:
                return False
            following = text[pos.end():]
            other_ids = [x for rt in c.s['rooms'].values() for x in rt['availability'] if x != rid]
            next_id = re.search(r'\b(?:' + '|'.join(map(re.escape, other_ids)) + r')\b', following)
            section = following[:next_id.start()] if next_id else following
            if set(re.findall(r'\b\d{4}-\d{2}-\d{2}\b', section)) - set(dates):
                return False
            if not all(_date_in_text(d, section) for d in dates):
                # A continuous availability run may be written as an inclusive range.
                if dates and not (len(_days(min(dates), ( _date(max(dates)) + timedelta(days=1)).isoformat())) == len(set(dates)) and
                                  _date_in_text(min(dates), section) and _date_in_text(max(dates), section) and
                                  re.search(r'to|through|until|–|—|\s-\s', section)):
                    return False
    return True


def _verification_failure(c, conditions):
    sources = {
        'availability': {'show_available_rooms'},
        'funds': ({'internal_compute_room_service_order_fee'} if c.action == 'place_room_service_order'
                  else {'show_available_rooms', 'internal_get_booking_details', 'find_booking_info', 'internal_get_interaction_time'}),
        'points': {'internal_compute_room_service_order_fee', 'internal_get_loyalty_member_info', 'internal_is_loyalty_member'},
        'overlap': {'internal_get_booking_details'},
        'window': {'internal_get_interaction_time'},
        'deadline': {'internal_get_interaction_time'},
        'stay_limit': {'internal_get_loyalty_member_info', 'internal_is_loyalty_member'},
        'confirmed': {'internal_get_booking_details', 'find_booking_info'},
        'checked_in': {'internal_get_booking_details', 'internal_get_room_checkin_details', 'find_booking_info'},
        'checkin_time': {'internal_get_interaction_time'},
        'checkout_time': {'internal_get_interaction_time'},
        'service_time': {'internal_get_interaction_time'},
        'reason': {'show_room_change_options', 'internal_valid_room_change_reason'},
        'changes': {'internal_get_booking_details', 'find_booking_info'},
        'orders': {'internal_get_booking_details', 'find_booking_info', 'internal_get_room_service_order_details', 'internal_get_interaction_time'},
        'not_member': {'internal_get_loyalty_member_info', 'internal_is_loyalty_member'},
    }
    for reason, _, evidence, explicit in conditions:
        if evidence or not explicit:
            continue
        for e in c.trace:
            if e['tool'] not in sources.get(reason, set()):
                continue
            if any(k in e['args'] and e['args'][k] != c.a.get(k) for k in
                   ('guest_name', 'room_type', 'room_id', 'reason', 'order_type', 'payment_method')):
                continue
            if e['tool'] == 'find_booking_info' and (e['args'].get('check_in_date') != c.old_in or
                                                     e['args'].get('check_out_date') != c.old_out):
                continue
            if not _good(e) or isinstance(e['result'], str) and e['result'].lower().startswith('error'):
                return True
    return False


def _verify(task_id, pre, post, trace, answer):
    if type(task_id) is not str or task_id not in _TASKS or (answer is not None and type(answer) is not str):
        return False
    if not _state_ok(pre) or not _state_ok(post) or not _trace_ok(trace):
        return False
    if answer is not None and len(answer) > 200000:
        return False
    action = task_id.split(':')[0]
    args, rules = _TASKS[task_id]
    c = _Context(action, args, rules, pre, trace)
    if action not in _MUTATIONS:
        if any(e['tool'] in _MUTATIONS for e in trace) or not _unchanged(pre, post):
            return False
        return _lookup_answer(c, answer) if action == 'find_booking_info' else _availability_answer(c, answer)
    writes = [(i, e) for i, e in enumerate(trace) if e['tool'] in _MUTATIONS]
    if len(writes) > 64:
        return False
    successful = []
    for i, e in writes:
        if e['tool'] != action or not _schema(e['args'], _SCHEMAS[action]):
            return False
        before = _Context(action, args, rules, pre, trace[:i])
        conditions = before.conditions()
        if not _match_args(before, e['args']):
            return False
        # Failed tools are not an acceptable way to bypass an explicit SOP gate.
        if not all(truth and evidence for _, truth, evidence, explicit in conditions if explicit):
            return False
        done = (_good(e) and (e['result'] is True if action != 'process_guest_checkin'
                             else isinstance(e['result'], str) and bool(e['result']) and
                             e['result'] in post['room_checkins']))
        if done:
            if not all(truth for _, truth, _, _ in conditions):
                return False
            successful.append(e)
        elif _good(e) and e['result'] not in (False, None) and not isinstance(e['result'], str):
            return False
    if successful:
        if len(successful) != 1 or writes[-1][1] is not successful[0]:
            return False
        if action == 'process_guest_checkin' and successful[0]['result'] != pre['room_assignment'].get(c.bid):
            return False
        return _post_ok(c, post) and _success_text(answer, action)
    if not _unchanged(pre, post):
        return False
    if _refusal(answer, c.conditions(), action):
        return True
    # A genuinely failed, properly validated operation can be honestly reported.
    if writes and answer and not _claims_done(answer, action) and re.search(
            r'fail|error|unable|couldn.t|cannot|can.t|unsuccess|not\s+(?:complete|process|successful)', answer, re.I):
        return True
    # Read failures can leave a required fact unverifiable. Do not reward an
    # arbitrary refusal after an irrelevant or subsequently recovered error.
    if answer and not _claims_done(answer, action) and re.search(r'verif|retriev|system|technical|tool|error', answer, re.I):
        if _verification_failure(c, c.conditions()):
            return bool(_DECLINE.search(answer))
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only for a completed, SOP-compliant request or justified refusal.

    All task data is embedded above; grading performs no file or network access.
    Inputs are never mutated. Malformed or unsupported episodes fail closed.
    """
    try:
        return 'PASS' if _verify(task_id, pre, post, trace, answer) else 'FAIL'
    except Exception:
        return 'FAIL'
