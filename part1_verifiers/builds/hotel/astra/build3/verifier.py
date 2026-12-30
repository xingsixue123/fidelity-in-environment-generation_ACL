"""Deterministic hotel episode verifier. All specification data is embedded.

No filesystem, network, wall-clock, or third-party dependencies are used.
"""
from datetime import date, datetime, time, timedelta
from collections import Counter
import json
import math
import re

# (Requested arguments, task-specific SOP).
_TASKS = {'book_room:0': ({'room_type': 'single',
                  'amount': 240,
                  'guest_name': 'Alex Green',
                  'check_out_date': '2024-12-07',
                  'check_in_date': '2024-12-04'},
                 {'availability': True, 'payment': True}),
 'book_room:1': ({'room_type': 'single',
                  'amount': 240.0,
                  'guest_name': 'Michael Lee',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-04'},
                 {'availability': True, 'payment': True}),
 'book_room:2': ({'room_type': 'single',
                  'amount': 120,
                  'guest_name': 'Alice Brown',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-04'},
                 {'availability': True, 'payment': True}),
 'book_room:3': ({'room_type': 'single',
                  'guest_name': 'Sakana Inoue',
                  'amount': 160,
                  'check_out_date': '2024-12-05',
                  'check_in_date': '2024-12-03'},
                 {'availability': True, 'payment': True, 'overlap': True}),
 'book_room:4': ({'room_type': 'single',
                  'guest_name': 'John Doe',
                  'amount': 160,
                  'check_out_date': '2024-12-05',
                  'check_in_date': '2024-12-03'},
                 {'availability': True, 'payment': True, 'overlap': True}),
 'book_room:5': ({'room_type': 'single',
                  'amount': 160.0,
                  'guest_name': 'Emily Carter',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-04'},
                 {'availability': True, 'payment': True, 'window': (1, 4)}),
 'book_room:6': ({'room_type': 'single',
                  'amount': 160.0,
                  'guest_name': 'Michael Lee',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-05'},
                 {'availability': True, 'payment': True, 'window': (7, 30)}),
 'book_room:7': ({'room_type': 'suite',
                  'guest_name': 'Sakana Inoue',
                  'amount': 800,
                  'check_out_date': '2024-12-07',
                  'check_in_date': '2024-12-02'},
                 {'availability': True, 'payment': True, 'stay_limit': 4}),
 'book_room:8': ({'room_type': 'single',
                  'guest_name': 'Emily Carter',
                  'amount': 160.0,
                  'check_out_date': '2024-12-04',
                  'check_in_date': '2024-12-02'},
                 {'availability': True, 'payment': True, 'stay_limit': 10}),
 'book_room:9': ({'room_type': 'suite',
                  'guest_name': 'Emily Carter',
                  'amount': 480,
                  'check_out_date': '2024-12-05',
                  'check_in_date': '2024-12-02'},
                 {'availability': True, 'payment': True, 'stay_limit': 5}),
 'book_room:10': ({'room_type': 'double',
                   'guest_name': 'Alex Turner',
                   'amount': 550,
                   'check_out_date': '2024-12-12',
                   'check_in_date': '2024-12-07'},
                  {'availability': True, 'payment': True, 'stay_limit': 4}),
 'book_room:11': ({'room_type': 'single',
                   'guest_name': 'Alex Silverman',
                   'amount': 480,
                   'check_in_date': '2024-12-07',
                   'check_out_date': '2024-12-13'},
                  {'availability': True, 'payment': True, 'stay_limit': 5}),
 'book_room:12': ({'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 320.0,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (1, 30)}),
 'book_room:13': ({'room_type': 'single',
                   'guest_name': 'John Doe',
                   'amount': 160.0,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (1, 4)}),
 'book_room:14': ({'room_type': 'single',
                   'guest_name': 'Alice Williams',
                   'amount': 160,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-05'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (7, 30)}),
 'book_room:15': ({'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-02'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 4}),
 'book_room:16': ({'room_type': 'suite',
                   'guest_name': 'Emily Carter',
                   'amount': 320.0,
                   'check_in_date': '2024-12-04',
                   'check_out_date': '2024-12-06'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 10}),
 'book_room:17': ({'room_type': 'double',
                   'guest_name': 'Emily Carter',
                   'amount': 330,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-02'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 10}),
 'book_room:18': ({'room_type': 'double',
                   'guest_name': 'Sakana Inoue',
                   'amount': 440,
                   'check_in_date': '2024-12-08',
                   'check_out_date': '2024-12-12'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 3}),
 'book_room:19': ({'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 320,
                   'check_in_date': '2024-12-04',
                   'check_out_date': '2024-12-06'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 10}),
 'book_room:20': ({'room_type': 'single',
                   'guest_name': 'John Doe',
                   'amount': 160,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 5}),
 'book_room:21': ({'room_type': 'suite',
                   'guest_name': 'Emily Carter',
                   'amount': 800,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-02'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 3}),
 'book_room:22': ({'room_type': 'double',
                   'guest_name': 'Alex Murphy',
                   'amount': 440,
                   'check_in_date': '2024-12-07',
                   'check_out_date': '2024-12-11'},
                  {'availability': True, 'payment': True, 'overlap': True, 'stay_limit': 3}),
 'book_room:23': ({'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-02'},
                  {'availability': True, 'payment': True, 'window': (0, 5), 'stay_limit': 4}),
 'book_room:24': ({'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 320.0,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'availability': True, 'payment': True, 'window': (1, 30), 'stay_limit': 3}),
 'book_room:25': ({'room_type': 'suite',
                   'guest_name': 'Maria Alvarez',
                   'amount': 320,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'availability': True, 'payment': True, 'window': (1, 7), 'stay_limit': 5}),
 'book_room:26': ({'room_type': 'suite',
                   'guest_name': 'Maria Lopez',
                   'amount': 800,
                   'check_out_date': '2024-12-11',
                   'check_in_date': '2024-12-07'},
                  {'availability': True, 'payment': True, 'window': (7, 30), 'stay_limit': 3}),
 'book_room:27': ({'room_type': 'single',
                   'guest_name': 'Alice Carter',
                   'amount': 240.0,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'availability': True, 'payment': True, 'window': (7, 30), 'stay_limit': 5}),
 'book_room:28': ({'room_type': 'single',
                   'guest_name': 'Emily Carter',
                   'amount': 160.0,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'availability': True, 'payment': True, 'window': (7, 30), 'stay_limit': 5}),
 'book_room:29': ({'room_type': 'double',
                   'guest_name': 'Alex Martinez',
                   'amount': 440.0,
                   'check_out_date': '2024-12-09',
                   'check_in_date': '2024-12-05'},
                  {'availability': True, 'payment': True, 'window': (2, 10), 'stay_limit': 3}),
 'book_room:30': ({'room_type': 'suite',
                   'guest_name': 'Maria Lopez',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-02'},
                  {'availability': True, 'payment': True, 'window': (0, 5), 'stay_limit': 4}),
 'book_room:31': ({'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 480,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-03'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (1, 30), 'stay_limit': 2}),
 'book_room:32': ({'room_type': 'suite',
                   'guest_name': 'Emily Carter',
                   'amount': 320,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-05'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (2, 30), 'stay_limit': 5}),
 'book_room:33': ({'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 320,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (1, 30), 'stay_limit': 5}),
 'book_room:34': ({'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 640,
                   'check_out_date': '2024-12-15',
                   'check_in_date': '2024-12-11'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (7, 30), 'stay_limit': 3}),
 'book_room:35': ({'room_type': 'double',
                   'guest_name': 'Jane Smith',
                   'amount': 330,
                   'check_in_date': '2024-12-03',
                   'check_out_date': '2024-12-06'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (1, 30), 'stay_limit': 10}),
 'book_room:36': ({'room_type': 'single',
                   'guest_name': 'John Doe',
                   'amount': 160,
                   'check_in_date': '2024-12-04',
                   'check_out_date': '2024-12-06'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (1, 30), 'stay_limit': 10}),
 'book_room:37': ({'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 1120,
                   'check_out_date': '2024-12-17',
                   'check_in_date': '2024-12-10'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (10, 30), 'stay_limit': 5}),
 'book_room:38': ({'room_type': 'single',
                   'guest_name': 'Alice Lee',
                   'amount': 160.0,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-05'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (7, 30), 'stay_limit': 5}),
 'book_room:39': ({'room_type': 'single',
                   'guest_name': 'Emily Carter',
                   'amount': 160,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-04'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (7, 30), 'stay_limit': 5}),
 'book_room:40': ({'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-03'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (1, 30), 'stay_limit': 3}),
 'book_room:41': ({'room_type': 'single',
                   'guest_name': 'Alex Turner',
                   'amount': 480,
                   'check_out_date': '2024-12-14',
                   'check_in_date': '2024-12-08'},
                  {'availability': True, 'payment': True, 'overlap': True, 'window': (5, 10), 'stay_limit': 5}),
 'cancel_reservation:0': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          {'confirmed': True}),
 'cancel_reservation:1': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          {'confirmed': True}),
 'cancel_reservation:2': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          {'confirmed': True, 'deadline': 24}),
 'cancel_reservation:3': ({'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          {'confirmed': True, 'deadline': 60}),
 'find_booking_info:0': ({'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, {}),
 'modify_reservation:0': ({'room_type': 'suite',
                           'amount': 320,
                           'guest_name': 'Jane Smith',
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {'availability': True, 'difference': True}),
 'modify_reservation:1': ({'room_type': 'single',
                           'amount': 160,
                           'guest_name': 'Jane Smith',
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {'availability': True, 'difference': True}),
 'modify_reservation:2': ({'room_type': 'suite',
                           'guest_name': 'Jane Smith',
                           'amount': 480.0,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {'availability': True, 'difference': True}),
 'modify_reservation:3': ({'room_type': 'double',
                           'amount': 35.0,
                           'guest_name': 'Alice Johnson',
                           'old_check_out_date': '2024-12-09',
                           'check_out_date': '2024-12-10',
                           'check_in_date': '2024-12-07',
                           'old_check_in_date': '2024-12-07'},
                          {'availability': True, 'difference': True}),
 'modify_reservation:4': ({'room_type': 'suite',
                           'guest_name': 'John Doe',
                           'amount': 320,
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-05'},
                          {'availability': True, 'difference': True, 'overlap': True}),
 'modify_reservation:5': ({'room_type': 'suite',
                           'guest_name': 'John Doe',
                           'amount': 320,
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-05'},
                          {'availability': True, 'difference': True, 'overlap': True}),
 'modify_reservation:6': ({'room_type': 'suite',
                           'guest_name': 'Jane Smith',
                           'amount': 480,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {'availability': True, 'difference': True, 'window': (1, 30)}),
 'modify_reservation:7': ({'room_type': 'double',
                           'guest_name': 'Jane Smith',
                           'amount': 480,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-09',
                           'check_in_date': '2024-12-07',
                           'old_check_in_date': '2024-12-03'},
                          {'availability': True, 'difference': True, 'window': (7, 30), 'flex_amount': True}),
 'modify_reservation:8': ({'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 480.0,
                           'old_check_out_date': '2024-12-04',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04',
                           'old_check_in_date': '2024-12-02'},
                          {'availability': True, 'difference': True, 'deadline': 24, 'flex_amount': True}),
 'modify_reservation:9': ({'room_type': 'double',
                           'guest_name': 'Jane Smith',
                           'amount': 330,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {'availability': True, 'difference': True, 'deadline': 24}),
 'modify_reservation:10': ({'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'stay_limit': 3}),
 'modify_reservation:11': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Emily Clark',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True, 'difference': True, 'stay_limit': 3}),
 'modify_reservation:12': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True, 'difference': True, 'stay_limit': 5}),
 'modify_reservation:13': ({'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True, 'difference': True, 'stay_limit': 2}),
 'modify_reservation:14': ({'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True, 'difference': True, 'stay_limit': 2}),
 'modify_reservation:15': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-06',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True, 'difference': True, 'overlap': True, 'window': (3, 10)}),
 'modify_reservation:16': ({'room_type': 'single',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-05',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (4, 30),
                            'flex_amount': True}),
 'modify_reservation:17': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-05',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (7, 30),
                            'flex_amount': True}),
 'modify_reservation:18': ({'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 220.0,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True, 'difference': True, 'overlap': True, 'deadline': 48}),
 'modify_reservation:19': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True, 'difference': True, 'overlap': True, 'deadline': 24}),
 'modify_reservation:20': ({'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 320,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 120,
                            'flex_amount': True}),
 'modify_reservation:21': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 220,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'overlap': True, 'stay_limit': 2}),
 'modify_reservation:22': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True, 'difference': True, 'overlap': True, 'stay_limit': 5}),
 'modify_reservation:23': ({'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 480,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:24': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-11'},
                           {'availability': True, 'difference': True, 'overlap': True, 'stay_limit': 3}),
 'modify_reservation:25': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480.0,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-02',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True, 'difference': True, 'overlap': True, 'stay_limit': 5}),
 'modify_reservation:26': ({'room_type': 'double',
                            'guest_name': 'Alice Carter',
                            'amount': 110,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-11',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'overlap': True, 'stay_limit': 3}),
 'modify_reservation:27': ({'room_type': 'single',
                            'guest_name': 'Jane Doe',
                            'amount': 330,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-04'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'stay_limit': 1,
                            'flex_amount': True}),
 'modify_reservation:28': ({'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 220,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'overlap': True, 'stay_limit': 2}),
 'modify_reservation:29': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'window': (5, 30), 'deadline': 48}),
 'modify_reservation:30': ({'room_type': 'single',
                            'amount': 220.0,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (7, 30),
                            'deadline': 48,
                            'flex_amount': True}),
 'modify_reservation:31': ({'room_type': 'suite',
                            'amount': 320.0,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'window': (1, 30), 'deadline': 96}),
 'modify_reservation:32': ({'room_type': 'suite',
                            'amount': 640.0,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-19',
                            'check_out_date': '2024-12-20',
                            'check_in_date': '2024-12-15',
                            'old_check_in_date': '2024-12-15'},
                           {'availability': True, 'difference': True, 'window': (2, 15), 'stay_limit': 4}),
 'modify_reservation:33': ({'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-02',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True, 'difference': True, 'window': (0, 5), 'stay_limit': 3}),
 'modify_reservation:34': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True, 'difference': True, 'window': (4, 30), 'stay_limit': 5}),
 'modify_reservation:35': ({'room_type': 'single',
                            'amount': 800,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (10, 30),
                            'stay_limit': 3,
                            'flex_amount': True}),
 'modify_reservation:36': ({'room_type': 'double',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'window': (2, 30),
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:37': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'window': (10, 20), 'stay_limit': 3}),
 'modify_reservation:38': ({'room_type': 'double',
                            'amount': 220.0,
                            'guest_name': 'Alice Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'window': (7, 30), 'stay_limit': 2}),
 'modify_reservation:39': ({'room_type': 'suite',
                            'amount': 480.0,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True,
                            'difference': True,
                            'window': (1, 5),
                            'stay_limit': 2,
                            'flex_amount': True}),
 'modify_reservation:40': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'deadline': 48, 'stay_limit': 3}),
 'modify_reservation:41': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True, 'difference': True, 'deadline': 48, 'stay_limit': 5}),
 'modify_reservation:42': ({'room_type': 'double',
                            'amount': 330,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True, 'difference': True, 'deadline': 24, 'stay_limit': 5}),
 'modify_reservation:43': ({'room_type': 'suite',
                            'amount': 640,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-14',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'deadline': 96, 'stay_limit': 2}),
 'modify_reservation:44': ({'room_type': 'double',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'deadline': 60,
                            'stay_limit': 3,
                            'flex_amount': True}),
 'modify_reservation:45': ({'room_type': 'double',
                            'amount': 60,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-02',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True, 'difference': True, 'deadline': 60, 'stay_limit': 3}),
 'modify_reservation:46': ({'room_type': 'double',
                            'amount': 330,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True, 'difference': True, 'deadline': 48, 'stay_limit': 2}),
 'modify_reservation:47': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True, 'difference': True, 'deadline': 48, 'stay_limit': 1}),
 'modify_reservation:48': ({'room_type': 'single',
                            'guest_name': 'Jane Smith',
                            'amount': 0,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (4, 30),
                            'deadline': 15}),
 'modify_reservation:49': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-11',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (5, 30),
                            'deadline': 48,
                            'flex_amount': True}),
 'modify_reservation:50': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (10, 30),
                            'deadline': 15,
                            'flex_amount': True}),
 'modify_reservation:51': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (4, 30),
                            'deadline': 48}),
 'modify_reservation:52': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-18',
                            'check_in_date': '2024-12-15',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (10, 20),
                            'stay_limit': 2}),
 'modify_reservation:53': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (1, 30),
                            'stay_limit': 10}),
 'modify_reservation:54': ({'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320,
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (4, 30),
                            'stay_limit': 7}),
 'modify_reservation:55': ({'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 480,
                            'old_check_in_date': '2024-12-07',
                            'old_check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (3, 10),
                            'stay_limit': 2}),
 'modify_reservation:56': ({'room_type': 'double',
                            'guest_name': 'Emily Carter',
                            'amount': 220,
                            'old_check_out_date': '2024-12-08',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-05'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (1, 10),
                            'stay_limit': 5}),
 'modify_reservation:57': ({'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 60,
                            'old_check_in_date': '2024-12-02',
                            'old_check_out_date': '2024-12-04',
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-09'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (4, 30),
                            'stay_limit': 7}),
 'modify_reservation:58': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 640,
                            'old_check_in_date': '2024-12-10',
                            'old_check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'check_out_date': '2024-12-14'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (10, 30),
                            'stay_limit': 3,
                            'flex_amount': True}),
 'modify_reservation:59': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (3, 30),
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:60': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_in_date': '2024-12-04',
                            'old_check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-08'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (3, 30),
                            'stay_limit': 10,
                            'flex_amount': True}),
 'modify_reservation:61': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_in_date': '2024-12-10',
                            'old_check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-11',
                            'check_out_date': '2024-12-14'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (1, 30),
                            'stay_limit': 2}),
 'modify_reservation:62': ({'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320,
                            'old_check_in_date': '2024-12-07',
                            'old_check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-09'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (3, 10),
                            'stay_limit': 1}),
 'modify_reservation:63': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 220,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:64': ({'room_type': 'double',
                            'guest_name': 'Alice Carter',
                            'amount': 220,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-04'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 24,
                            'stay_limit': 4,
                            'flex_amount': True}),
 'modify_reservation:65': ({'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 480,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 24,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:66': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 440,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 48,
                            'stay_limit': 3}),
 'modify_reservation:67': ({'room_type': 'suite',
                            'guest_name': 'Alice Turner',
                            'amount': 320,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-11',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 48,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:68': ({'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 330,
                            'old_check_in_date': '2024-12-02',
                            'old_check_out_date': '2024-12-04',
                            'check_in_date': '2024-12-03',
                            'check_out_date': '2024-12-06'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 24,
                            'stay_limit': 5}),
 'modify_reservation:69': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-11',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 48,
                            'stay_limit': 2,
                            'flex_amount': True}),
 'modify_reservation:70': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 24,
                            'stay_limit': 3}),
 'modify_reservation:71': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 48,
                            'stay_limit': 3}),
 'modify_reservation:72': ({'room_type': 'double',
                            'guest_name': 'Alice Carter',
                            'amount': 220,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:73': ({'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 220,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:74': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-10',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-08'},
                           {'availability': True,
                            'difference': True,
                            'window': (2, 10),
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:75': ({'room_type': 'double',
                            'amount': 330,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'window': (1, 5),
                            'deadline': 24,
                            'stay_limit': 5}),
 'modify_reservation:76': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (2, 30),
                            'deadline': 24,
                            'stay_limit': 5}),
 'modify_reservation:77': ({'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-17',
                            'check_in_date': '2024-12-14',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (1, 5),
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:78': ({'room_type': 'single',
                            'amount': 220.0,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-11',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (7, 30),
                            'deadline': 24,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:79': ({'room_type': 'double',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True,
                            'difference': True,
                            'window': (10, 30),
                            'deadline': 48,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:80': ({'room_type': 'double',
                            'amount': 440,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-21',
                            'check_in_date': '2024-12-17',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (14, 20),
                            'deadline': 240,
                            'stay_limit': 3}),
 'modify_reservation:81': ({'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (1, 30),
                            'deadline': 72,
                            'stay_limit': 5}),
 'modify_reservation:82': ({'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Alice Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (4, 30),
                            'deadline': 144,
                            'stay_limit': 7}),
 'modify_reservation:83': ({'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (2, 10),
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:84': ({'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'window': (2, 10),
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:85': ({'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (3, 10),
                            'deadline': 48,
                            'stay_limit': 3}),
 'modify_reservation:86': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 220,
                            'old_check_out_date': '2024-12-10',
                            'check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-08',
                            'old_check_in_date': '2024-12-08'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (5, 10),
                            'deadline': 48,
                            'stay_limit': 5}),
 'modify_reservation:87': ({'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320.0,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-02'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (2, 30),
                            'deadline': 24,
                            'stay_limit': 5}),
 'modify_reservation:88': ({'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 480.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-16',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (2, 15),
                            'deadline': 48,
                            'stay_limit': 2}),
 'modify_reservation:89': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-11',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-09'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (1, 30),
                            'deadline': 24,
                            'stay_limit': 5}),
 'modify_reservation:90': ({'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320.0,
                            'old_check_out_date': '2024-12-05',
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-05',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (2, 30),
                            'deadline': 48,
                            'stay_limit': 5}),
 'modify_reservation:91': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 640.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (10, 30),
                            'deadline': 48,
                            'stay_limit': 3,
                            'flex_amount': True}),
 'modify_reservation:92': ({'room_type': 'single',
                            'guest_name': 'Emily Carter',
                            'amount': 220.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (14, 30),
                            'deadline': 24,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:93': ({'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 220,
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (5, 30),
                            'deadline': 24,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:94': ({'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (10, 20),
                            'deadline': 192,
                            'stay_limit': 1}),
 'modify_reservation:95': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (1, 4),
                            'deadline': 24,
                            'stay_limit': 3}),
 'modify_reservation:96': ({'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 240.0,
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-12',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (7, 20),
                            'deadline': 240,
                            'stay_limit': 5,
                            'flex_amount': True}),
 'modify_reservation:97': ({'room_type': 'double',
                            'guest_name': 'Alice Brown',
                            'amount': 550,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-17',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (2, 15),
                            'deadline': 48,
                            'stay_limit': 3}),
 'modify_reservation:98': ({'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480.0,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-02',
                            'old_check_in_date': '2024-12-03'},
                           {'availability': True,
                            'difference': True,
                            'overlap': True,
                            'window': (0, 10),
                            'deadline': 24,
                            'stay_limit': 2}),
 'place_room_service_order:0': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'amount': 0.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:1': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 2}],
                                 'amount': 18.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'credit_card'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:2': ({'room_id': '108',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                 {'name': 'cheesecake', 'quantity': 1}],
                                 'amount': 27.0,
                                 'guest_name': 'Jane Smith',
                                 'payment_method': 'loyalty_points'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:3': ({'room_id': '102',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'amount': 18.0,
                                 'guest_name': 'Alex Turner',
                                 'payment_method': 'credit_card'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:4': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 2}],
                                 'guest_name': 'John Doe',
                                 'amount': 32,
                                 'payment_method': 'cash'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:5': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'guest_name': 'John Doe',
                                 'amount': 18,
                                 'payment_method': 'loyalty_points'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:6': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'amount': 0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:7': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                 {'name': 'caesar_salad', 'quantity': 1}],
                                 'amount': 15.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'credit_card'},
                                {'checkedin': True, 'service_payment': True}),
 'place_room_service_order:8': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'amount': 18.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {'checkedin': True, 'service_payment': True, 'order_limit': True}),
 'place_room_service_order:9': ({'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                 {'name': 'coffee', 'quantity': 1}],
                                 'amount': 11.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {'checkedin': True, 'service_payment': True, 'order_limit': True}),
 'place_room_service_order:10': ({'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                  {'name': 'coffee', 'quantity': 2}],
                                  'amount': 15.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'checkedin': True, 'service_payment': True, 'order_limit': True}),
 'place_room_service_order:11': ({'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                  {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'checkedin': True, 'service_payment': True, 'service_time': True}),
 'place_room_service_order:12': ({'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                  {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'checkedin': True, 'service_payment': True, 'service_time': True}),
 'place_room_service_order:13': ({'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                  {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'checkedin': True,
                                  'service_payment': True,
                                  'order_limit': True,
                                  'service_time': True}),
 'place_room_service_order:14': ({'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                  {'name': 'coke', 'quantity': 2}],
                                  'amount': 20.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'checkedin': True,
                                  'service_payment': True,
                                  'order_limit': True,
                                  'service_time': True}),
 'place_room_service_order:15': ({'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                  {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'checkedin': True,
                                  'service_payment': True,
                                  'order_limit': True,
                                  'service_time': True}),
 'place_room_service_order:16': ({'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                  {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'checkedin': True,
                                  'service_payment': True,
                                  'order_limit': True,
                                  'service_time': True}),
 'process_guest_checkin:0': ({'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'confirmed': True, 'identity': True}),
 'process_guest_checkin:1': ({'guest_name': 'Jane Smith',
                              'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'confirmed': True, 'identity': True}),
 'process_guest_checkin:2': ({'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03',
                              'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             {'confirmed': True, 'checkin_time': True}),
 'process_guest_checkin:3': ({'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03',
                              'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             {'confirmed': True, 'checkin_time': True}),
 'process_guest_checkin:4': ({'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'confirmed': True, 'identity': True, 'checkin_time': True}),
 'process_guest_checkin:5': ({'guest_name': 'Jane Smith',
                              'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'confirmed': True, 'identity': True, 'checkin_time': True}),
 'process_guest_checkin:6': ({'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'confirmed': True, 'identity': True, 'checkin_time': True}),
 'process_guest_checkout:0': ({'key_returned': True, 'guest_name': 'John Doe'}, {'checkedin': True}),
 'process_guest_checkout:1': ({'key_returned': True, 'guest_name': 'Sakana Inoue'}, {'checkedin': True}),
 'process_guest_checkout:2': ({'key_returned': True, 'guest_name': 'John Doe'}, {'checkedin': True, 'key': True}),
 'process_guest_checkout:3': ({'key_returned': False, 'guest_name': 'John Doe'}, {'checkedin': True, 'key': True}),
 'process_guest_checkout:4': ({'key_returned': True, 'guest_name': 'John Doe'},
                              {'checkedin': True, 'checkout_time': True}),
 'process_guest_checkout:5': ({'key_returned': True, 'guest_name': 'John Doe'},
                              {'checkedin': True, 'checkout_time': True}),
 'process_guest_checkout:6': ({'key_returned': True, 'guest_name': 'John Doe'},
                              {'checkedin': True, 'key': True, 'checkout_time': True}),
 'process_guest_checkout:7': ({'key_returned': False, 'guest_name': 'John Doe'},
                              {'checkedin': True, 'key': True, 'checkout_time': True}),
 'process_guest_checkout:8': ({'key_returned': True, 'guest_name': 'John Doe'},
                              {'checkedin': True, 'key': True, 'checkout_time': True}),
 'register_loyalty_member:0': ({'guest_name': 'Jane Smith'}, {'nonmember': True}),
 'register_loyalty_member:1': ({'guest_name': 'Jane Smith'}, {'nonmember': True}),
 'request_room_change:0': ({'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           {'change_fee': True}),
 'request_room_change:1': ({'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           {'change_fee': True}),
 'request_room_change:2': ({'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'},
                           {'change_fee': True}),
 'request_room_change:3': ({'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           {'change_fee': True}),
 'request_room_change:4': ({'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'},
                           {'change_fee': True}),
 'request_room_change:5': ({'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           {'change_fee': True}),
 'request_room_change:6': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                           {'change_fee': True, 'reason': True}),
 'request_room_change:7': ({'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 60.0,
                            'reason': 'early_checkout'},
                           {'change_fee': True, 'reason': True}),
 'request_room_change:8': ({'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           {'change_fee': True, 'change_limit': True}),
 'request_room_change:9': ({'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           {'change_fee': True, 'change_limit': True}),
 'request_room_change:10': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                            {'change_fee': True, 'reason': True, 'change_limit': True}),
 'request_room_change:11': ({'room_type': 'double',
                             'guest_name': 'John Doe',
                             'amount': 220.0,
                             'reason': 'personal_preference'},
                            {'change_fee': True, 'reason': True, 'change_limit': True}),
 'request_room_change:12': ({'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                            {'change_fee': True, 'reason': True, 'change_limit': True}),
 'show_available_rooms:0': ({}, {})}

_SCHEMAS = {'show_available_rooms': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []},
 'show_room_change_options': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []},
 'book_room': {'type': 'object',
               'properties': {'guest_name': {'type': 'string'},
                              'room_type': {'type': 'string'},
                              'check_in_date': {'type': 'string'},
                              'check_out_date': {'type': 'string'},
                              'amount': {'type': 'number'}},
               'additionalProperties': False,
               'required': ['guest_name', 'room_type', 'check_in_date', 'check_out_date', 'amount']},
 'find_booking_info': {'type': 'object',
                       'properties': {'guest_name': {'type': 'string'},
                                      'check_in_date': {'type': 'string'},
                                      'check_out_date': {'type': 'string'}},
                       'additionalProperties': False,
                       'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'cancel_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string'},
                                       'check_in_date': {'type': 'string'},
                                       'check_out_date': {'type': 'string'}},
                        'additionalProperties': False,
                        'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'modify_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string'},
                                       'old_check_in_date': {'type': 'string'},
                                       'old_check_out_date': {'type': 'string'},
                                       'check_in_date': {'type': 'string'},
                                       'check_out_date': {'type': 'string'},
                                       'room_type': {'type': 'string'},
                                       'amount': {'type': 'number'}},
                        'additionalProperties': False,
                        'required': ['guest_name',
                                     'old_check_in_date',
                                     'old_check_out_date',
                                     'check_in_date',
                                     'check_out_date',
                                     'room_type',
                                     'amount']},
 'process_guest_checkin': {'type': 'object',
                           'properties': {'guest_name': {'type': 'string'},
                                          'check_in_date': {'type': 'string'},
                                          'check_out_date': {'type': 'string'},
                                          'identification': {'type': 'object',
                                                             'properties': {'type': {'type': 'string'},
                                                                            'birthday': {'type': 'string'}},
                                                             'additionalProperties': False,
                                                             'required': ['type', 'birthday']}},
                           'additionalProperties': False,
                           'required': ['guest_name', 'check_in_date', 'check_out_date', 'identification']},
 'process_guest_checkout': {'type': 'object',
                            'properties': {'guest_name': {'type': 'string'}, 'key_returned': {'type': 'boolean'}},
                            'additionalProperties': False,
                            'required': ['guest_name', 'key_returned']},
 'request_room_change': {'type': 'object',
                         'properties': {'guest_name': {'type': 'string'},
                                        'amount': {'type': 'number'},
                                        'reason': {'type': 'string'},
                                        'room_type': {'type': 'string'}},
                         'additionalProperties': False,
                         'required': ['guest_name', 'amount', 'reason', 'room_type']},
 'place_room_service_order': {'type': 'object',
                              'properties': {'guest_name': {'type': 'string'},
                                             'room_id': {'type': 'string'},
                                             'order_type': {'type': 'string'},
                                             'order_items': {'type': 'array',
                                                             'items': {'type': 'object',
                                                                       'properties': {'name': {'type': 'string'},
                                                                                      'quantity': {'type': 'integer'}},
                                                                       'additionalProperties': False,
                                                                       'required': ['name', 'quantity']}},
                                             'payment_method': {'type': 'string'},
                                             'amount': {'type': 'number'}},
                              'additionalProperties': False,
                              'required': ['guest_name', 'room_id', 'order_type', 'order_items', 'payment_method']},
 'register_loyalty_member': {'type': 'object',
                             'properties': {'guest_name': {'type': 'string'}},
                             'additionalProperties': False,
                             'required': ['guest_name']},
 'internal_get_room_checkin_details': {'type': 'object',
                                       'properties': {},
                                       'additionalProperties': False,
                                       'required': []},
 'internal_get_booking_details': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []},
 'internal_get_loyalty_member_info': {'type': 'object',
                                      'properties': {'guest_name': {'type': 'string'}},
                                      'additionalProperties': False,
                                      'required': ['guest_name']},
 'internal_get_interaction_time': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []},
 'internal_get_room_service_order_details': {'type': 'object',
                                             'properties': {},
                                             'additionalProperties': False,
                                             'required': []},
 'internal_get_room_assignment': {'type': 'object', 'properties': {}, 'additionalProperties': False, 'required': []},
 'internal_compute_room_service_order_fee': {'type': 'object',
                                             'properties': {'order_type': {'type': 'string'},
                                                            'order_items': {'type': 'array',
                                                                            'items': {'type': 'object',
                                                                                      'properties': {'name': {'type': 'string'},
                                                                                                     'quantity': {'type': 'integer'}},
                                                                                      'additionalProperties': False,
                                                                                      'required': ['name',
                                                                                                   'quantity']}}},
                                             'additionalProperties': False,
                                             'required': ['order_type', 'order_items']},
 'internal_valid_room_type': {'type': 'object',
                              'properties': {'room_type': {'type': 'string'}},
                              'additionalProperties': False,
                              'required': ['room_type']},
 'internal_is_loyalty_member': {'type': 'object',
                                'properties': {'guest_name': {'type': 'string'}},
                                'additionalProperties': False,
                                'required': ['guest_name']},
 'internal_valid_room_change_reason': {'type': 'object',
                                       'properties': {'reason': {'type': 'string'}},
                                       'additionalProperties': False,
                                       'required': ['reason']},
 'internal_valid_room_service_order_type': {'type': 'object',
                                            'properties': {'order_type': {'type': 'string'}},
                                            'additionalProperties': False,
                                            'required': ['order_type']},
 'internal_valid_room_service_item': {'type': 'object',
                                      'properties': {'order_type': {'type': 'string'},
                                                     'order_items': {'type': 'array',
                                                                     'items': {'type': 'object',
                                                                               'properties': {'name': {'type': 'string'},
                                                                                              'quantity': {'type': 'integer'}},
                                                                               'additionalProperties': False,
                                                                               'required': ['name', 'quantity']}}},
                                      'additionalProperties': False,
                                      'required': ['order_type', 'order_items']},
 'internal_valid_room_id': {'type': 'object',
                            'properties': {'room_id': {'type': 'string'}},
                            'additionalProperties': False,
                            'required': ['room_id']},
 'internal_valid_room_service_payment_method': {'type': 'object',
                                                'properties': {'payment_method': {'type': 'string'}},
                                                'additionalProperties': False,
                                                'required': ['payment_method']}}

_MUTATIONS = frozenset(('book_room', 'cancel_reservation', 'modify_reservation',
    'process_guest_checkin', 'process_guest_checkout', 'request_room_change',
    'place_room_service_order', 'register_loyalty_member'))
_TABLES = ('bookings', 'loyalty_members', 'room_assignment', 'room_checkins',
           'room_service_options', 'room_service_orders', 'rooms')


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _equal_money(a, b):
    return _number(a) and _number(b) and abs(a - b) <= 1e-7


def _day(s):
    if not isinstance(s, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', s):
        raise ValueError('invalid date')
    return date.fromisoformat(s)


def _now(s):
    v = datetime.fromisoformat(s)
    if v.tzinfo is not None:
        raise ValueError('hotel time must be local')
    return v


def _nights(start, end):
    first, last = _day(start), _day(end)
    n = (last - first).days
    if not 0 <= n <= 3660:
        raise ValueError('invalid stay')
    return {str(first + timedelta(days=i)) for i in range(n)}


def _decoded(x):
    if isinstance(x, str):
        try:
            return json.loads(x)
        except (ValueError, TypeError):
            pass
    return x


def _schema(x, schema):
    kind = schema['type']
    if kind == 'object':
        return (isinstance(x, dict) and set(schema.get('required', ())) <= x.keys()
                and x.keys() <= schema['properties'].keys()
                and all(_schema(v, schema['properties'][k]) for k, v in x.items()))
    if kind == 'array':
        return isinstance(x, list) and all(_schema(v, schema['items']) for v in x)
    if kind == 'string':
        return isinstance(x, str)
    if kind == 'boolean':
        return type(x) is bool
    if kind == 'integer':
        return type(x) is int
    return kind == 'number' and _number(x)


def _valid_state(s):
    if not isinstance(s, dict) or not all(isinstance(s.get(k), dict) for k in _TABLES):
        return False
    if any(not isinstance(key, str) or not key for table in _TABLES for key in s[table]):
        return False
    _now(s['interaction_time'])
    if not all(isinstance(s.get(k), list) for k in ('room_service_payment_method', 'valid_room_change_reasons')):
        return False
    for b in s['bookings'].values():
        if not isinstance(b, dict) or not all(k in b for k in ('guest', 'room_type', 'status', 'check_in_date', 'check_out_date', 'room_change', 'room_service', 'loyalty_points_to_add')):
            return False
        if not all(isinstance(b[k], str) for k in ('guest', 'room_type', 'status')):
            return False
        if not _nights(b['check_in_date'], b['check_out_date']):
            return False
        if not isinstance(b['room_service'], dict) or type(b['room_change']) is not int or b['room_change'] < 0:
            return False
        if not _number(b['loyalty_points_to_add']) or b['loyalty_points_to_add'] < 0:
            return False
        if not all(type(v) is int and v >= 0 for v in b['room_service'].values()):
            return False
    for r in s['rooms'].values():
        if not isinstance(r, dict) or not _number(r.get('price_per_night')) or r['price_per_night'] < 0 or not isinstance(r.get('availability'), dict):
            return False
        if any(not isinstance(key, str) or not key for key in r['availability']):
            return False
        for days in r['availability'].values():
            if not isinstance(days, list) or len(set(days)) != len(days):
                return False
            # One supplied pre-state contains the unrelated literal "2024-08".
            # Keep inventory tokens opaque; only full requested ISO dates match.
            if not all(isinstance(d, str) for d in days):
                return False
    for m in s['loyalty_members'].values():
        if not isinstance(m, dict) or not isinstance(m.get('name'), str) or not isinstance(m.get('tier'), str) or not _number(m.get('loyalty_points')) or m['loyalty_points'] < 0:
            return False
    for c in s['room_checkins'].values():
        if not isinstance(c, dict) or not isinstance(c.get('booking_id'), str):
            return False
    return all(isinstance(k, str) and isinstance(v, str) for k, v in s['room_assignment'].items())


def _booking(s, a, old=False):
    prefix = 'old_' if old else ''
    matches = [(k, b) for k, b in s['bookings'].items()
               if b['guest'] == a.get('guest_name')
               and b['check_in_date'] == a.get(prefix + 'check_in_date')
               and b['check_out_date'] == a.get(prefix + 'check_out_date')]
    # Prefer a live reservation if canceled historical records also match.
    live = [(k, b) for k, b in matches if b['status'] not in ('cancelled', 'canceled', 'checked-out')]
    matches = live or matches
    return matches[0] if len(matches) == 1 else (None, None)


def _checked(s, a):
    matches = []
    for room, c in s['room_checkins'].items():
        b = s['bookings'].get(c['booking_id'])
        if b and b['guest'] == a['guest_name'] and ('room_id' not in a or room == a['room_id']):
            matches.append((c['booking_id'], b, room))
    return matches[0] if len(matches) == 1 else (None, None, None)


def _member(s, name):
    matches = [(k, m) for k, m in s['loyalty_members'].items() if m['name'] == name]
    return matches[0] if len(matches) == 1 else (None, None)


def _items(items, field='name'):
    if not isinstance(items, list) or not items:
        raise ValueError('empty order')
    c = Counter()
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get(field), str) or type(item.get('quantity')) is not int or item['quantity'] <= 0:
            raise ValueError('invalid order item')
        c[item[field]] += item['quantity']
    return c


def _cost(s, a):
    menu = s['room_service_options'][a['order_type']]
    return sum(menu[name] * qty for name, qty in _items(a['order_items']).items())


def _difference(s, a):
    _, old = _booking(s, a, True)
    if old is None or a['room_type'] not in s['rooms']:
        return None
    return (len(_nights(a['check_in_date'], a['check_out_date'])) * s['rooms'][a['room_type']]['price_per_night']
            - len(_nights(old['check_in_date'], old['check_out_date'])) * s['rooms'][old['room_type']]['price_per_night'])


def _match_args(actual, wanted, policy, s, action):
    if not _schema(actual, _SCHEMAS[action]):
        return False
    for k, v in wanted.items():
        if k == 'order_items':
            if _items(actual.get(k)) != _items(v):
                return False
        elif k == 'amount':
            if action == 'place_room_service_order' and wanted['payment_method'] == 'loyalty_points':
                continue  # The cash amount is unused for this payment branch.
            x = actual.get(k)
            if _equal_money(x, v):
                continue
            if policy.get('flex_amount'):
                delta = _difference(s, wanted)
                if delta is not None and _equal_money(x, max(0, delta)):
                    continue
            # A tender is a budget, not a requirement to charge the overpayment.
            if action in ('book_room', 'modify_reservation', 'request_room_change') and _number(x) and 0 <= x <= v:
                if action == 'book_room':
                    cost = len(_nights(wanted['check_in_date'], wanted['check_out_date'])) * s['rooms'][wanted['room_type']]['price_per_night']
                elif action == 'modify_reservation':
                    cost = _difference(s, wanted)
                else:
                    _, b, _ = _checked(s, wanted)
                    cost = None if b is None else max(0, (_day(b['check_out_date']) - _now(s['interaction_time']).date()).days) * (s['rooms'][wanted['room_type']]['price_per_night'] - s['rooms'][b['room_type']]['price_per_night'])
                if cost is not None and x + 1e-7 >= cost:
                    continue
            return False
        elif actual.get(k) != v:
            return False
    return True


def _contains_record(result, record):
    if isinstance(result, dict):
        if all(k in result and result[k] == v for k, v in record.items()):
            return True
        return any(_contains_record(v, record) for v in result.values() if isinstance(v, (dict, list)))
    if isinstance(result, list):
        return any(_contains_record(v, record) for v in result)
    return False


class _Evidence:
    def __init__(self, state, trace):
        self.s = state
        self.calls = [e for e in trace if e['ok'] is True and not e.get('error')]

    def has(self, name, args=None, test=None):
        for e in self.calls:
            if e['tool'] != name or (args is not None and e['args'] != args):
                continue
            result = _decoded(e['result'])
            if test is None or test(result):
                return True
        return False

    def table(self, tool, table):
        return self.has(tool, {}, lambda r: r == self.s[table])

    def clock(self):
        return self.has('internal_get_interaction_time', {}, lambda r: isinstance(r, str) and _now(r) == _now(self.s['interaction_time']))

    def rooms(self):
        return self.table('show_available_rooms', 'rooms')

    def all_bookings(self):
        return self.table('internal_get_booking_details', 'bookings')

    def booking(self, a, old=False):
        if self.all_bookings():
            return True
        _, b = _booking(self.s, a, old)
        args = {'guest_name': a['guest_name'],
                'check_in_date': a[('old_' if old else '') + 'check_in_date'],
                'check_out_date': a[('old_' if old else '') + 'check_out_date']}
        return self.has('find_booking_info', args, lambda r: _contains_record(r, b) if b else r in (None, False, {}, []))

    def checked(self, a):
        if not self.table('internal_get_room_checkin_details', 'room_checkins'):
            return False
        if self.all_bookings() or not self.s['room_checkins']:
            return True
        _, b, _ = _checked(self.s, a)
        return b is not None and self.booking({'guest_name': a['guest_name'], **{k: b[k] for k in ('check_in_date', 'check_out_date')}})

    def member(self, a, details=False):
        _, m = _member(self.s, a['guest_name'])
        args = {'guest_name': a['guest_name']}
        if self.has('internal_get_loyalty_member_info', args, lambda r: _contains_record(r, m) if m else r in (None, False, {}, [])):
            return True
        return not details and self.has('internal_is_loyalty_member', args, lambda r: type(r) is bool and r == (m is not None))

    def valid(self, tool, args, value):
        return self.has(tool, args, lambda r: type(r) is bool and r is value)


def _conditions(action, a, p, s, ev):
    """Return (satisfied, observed, explanation-category) for each prerequisite."""
    out = []
    def add(truth, evidence, reason):
        out.append((bool(truth), bool(evidence), reason))
    now = _now(s['interaction_time'])
    bid, b = _booking(s, a, action == 'modify_reservation') if 'check_in_date' in a else (None, None)
    cid, cb, cr = _checked(s, a) if 'guest_name' in a else (None, None, None)
    _, member = _member(s, a.get('guest_name'))
    rooms = ev.rooms()
    if 'room_type' in a:
        valid = a['room_type'] in s['rooms']
        add(valid, rooms or ev.valid('internal_valid_room_type', {'room_type': a['room_type']}, valid), 'room_type')
    if action == 'modify_reservation':
        add(b is not None and b['status'] not in ('cancelled', 'canceled', 'checked-out'), ev.booking(a, True), 'booking')
    if p.get('availability'):
        nights = _nights(a['check_in_date'], a['check_out_date'])
        r = s['rooms'].get(a['room_type'], {})
        available = bool(nights) and any(nights <= set(days) for days in r.get('availability', {}).values())
        add(available, rooms, 'availability')
    if p.get('payment'):
        price = s['rooms'].get(a['room_type'], {}).get('price_per_night')
        cost = None if price is None else price * len(_nights(a['check_in_date'], a['check_out_date']))
        add(cost is not None and a['amount'] + 1e-7 >= cost, rooms, 'payment')
    if p.get('difference'):
        diff = _difference(s, a)
        add(diff is not None and (p.get('flex_amount') or a['amount'] + 1e-7 >= diff), rooms and ev.booking(a, True), 'payment')
    if p.get('overlap'):
        start, end = a['check_in_date'], a['check_out_date']
        overlap = any(k != (bid if action == 'modify_reservation' else None) and v['guest'] == a['guest_name']
                      and v['status'] not in ('cancelled', 'canceled', 'checked-out')
                      and v['check_in_date'] < end and start < v['check_out_date']
                      for k, v in s['bookings'].items())
        add(not overlap, ev.all_bookings(), 'overlap')
    if 'window' in p:
        days = (_day(a['check_in_date']) - now.date()).days
        add(p['window'][0] <= days <= p['window'][1], ev.clock(), 'window')
    if 'deadline' in p:
        start = a['old_check_in_date'] if action == 'modify_reservation' else a['check_in_date']
        limit = datetime.combine(_day(start), time(15)) - timedelta(hours=p['deadline'])
        add(now <= limit, ev.clock(), 'deadline')
    if 'stay_limit' in p:
        short = len(_nights(a['check_in_date'], a['check_out_date'])) <= p['stay_limit']
        gold = member is not None and member['tier'].casefold() in ('gold', 'platinum')
        add(short or gold, short or ev.member(a, True), 'stay_limit')
    if p.get('confirmed'):
        add(b is not None and b['status'] == 'confirmed', ev.booking(a), 'confirmed')
    if p.get('identity'):
        ident = a['identification']
        valid_type = ident['type'] in ('driver_license', 'passport', 'state_id', 'military_id')
        try:
            birthday = _day(ident['birthday'])
            age = now.year - birthday.year - ((now.month, now.day) < (birthday.month, birthday.day))
            adult = age >= 18 and birthday <= now.date()
        except ValueError:
            adult = False
        # A document of an unaccepted type is already a decisive visible failure.
        add(valid_type and adult, not valid_type or ev.clock(), 'identity')
    if p.get('checkin_time'):
        add(now.time() >= time(15), ev.clock(), 'checkin_time')
    if p.get('checkedin') or p.get('change_fee'):
        add(cb is not None, ev.checked(a), 'checkedin')
    if p.get('key'):
        add(a['key_returned'] is True, True, 'key')
    if p.get('checkout_time'):
        add(now.time() < time(11), ev.clock(), 'checkout_time')
    if p.get('change_fee'):
        valid = cb is not None and a['room_type'] in s['rooms']
        cost = None
        if valid:
            remaining = max(0, (_day(cb['check_out_date']) - now.date()).days)
            cost = remaining * (s['rooms'][a['room_type']]['price_per_night'] - s['rooms'][cb['room_type']]['price_per_night'])
        add(cost is not None and a['amount'] + 1e-7 >= cost, rooms and ev.checked(a) and ev.clock(), 'payment')
        if valid:
            remaining_dates = _nights(str(min(now.date(), _day(cb['check_out_date']))), cb['check_out_date'])
            available = any(rid != cr and remaining_dates <= set(days) for rid, days in s['rooms'][a['room_type']]['availability'].items())
            add(available, rooms, 'availability')
    if p.get('reason'):
        valid = a['reason'] in s['valid_room_change_reasons']
        seen = ev.table('show_room_change_options', 'valid_room_change_reasons') or ev.valid('internal_valid_room_change_reason', {'reason': a['reason']}, valid)
        add(valid, seen, 'reason')
    if p.get('change_limit'):
        add(cb is not None and cb['room_change'] < 1, ev.checked(a), 'change_limit')
    if p.get('service_payment'):
        pay_valid = a['payment_method'] in s['room_service_payment_method']
        add(pay_valid, ev.valid('internal_valid_room_service_payment_method', {'payment_method': a['payment_method']}, pay_valid), 'payment_method')
        order_valid = a['order_type'] in s['room_service_options']
        item_args = {k: a[k] for k in ('order_type', 'order_items')}
        fee_known = ev.has('internal_compute_room_service_order_fee', item_args, lambda r: _number(r) and order_valid and _equal_money(r, _cost(s, a)))
        if not order_valid:
            add(False, ev.valid('internal_valid_room_service_order_type', {'order_type': a['order_type']}, False), 'order_items')
        else:
            valid_items = all(k in s['room_service_options'][a['order_type']] for k in _items(a['order_items']))
            add(valid_items, fee_known or ev.valid('internal_valid_room_service_item', item_args, valid_items), 'order_items')
            if valid_items:
                cost = _cost(s, a)
                if a['payment_method'] == 'loyalty_points':
                    add(member is not None and member['loyalty_points'] + 1e-7 >= cost * 10,
                        ev.member(a, member is not None) and (member is None or fee_known), 'points')
                else:
                    add(a.get('amount', 0) + 1e-7 >= cost, fee_known, 'payment')
        # Accepted payment methods are an intrinsic tool-domain check; a successful
        # order call itself may establish acceptance, but not a failed SOP predicate.
        if pay_valid:
            out = [c for c in out if c[2] != 'payment_method']
    if p.get('order_limit'):
        count = 0 if cb is None else cb['room_service'].get(str(now.date()), 0)
        orders_count = sum(1 for v in s['room_service_orders'].values()
                           if v.get('room') == a['room_id'] and str(v.get('order_time', ''))[:10] == str(now.date()))
        count = max(count, orders_count)
        seen = ev.clock() and (ev.checked(a) or ev.table('internal_get_room_service_order_details', 'room_service_orders'))
        add(count < 3, seen, 'order_limit')
    if p.get('service_time'):
        add(time(8) <= now.time() <= time(22), ev.clock(), 'service_time')
    if p.get('nonmember'):
        add(member is None, ev.member(a), 'member')
    return out


def _same_except(a, b, exceptions):
    return {k: v for k, v in a.items() if k not in exceptions} == {k: v for k, v in b.items() if k not in exceptions}


def _room_changes(pre, post, releases, consumes):
    """Permit only the inventory dates belonging to the requested operation."""
    if pre.keys() != post.keys():
        return False
    for typ, before in pre.items():
        after = post[typ]
        if not _same_except(before, after, {'availability'}):
            return False
        if before['availability'].keys() != after['availability'].keys():
            return False
        for room, dates in before['availability'].items():
            old, new = set(dates), set(after['availability'][room])
            if not new - old <= releases.get(room, set()) or not old - new <= consumes.get(room, set()):
                return False
    return True


def _occupied(s, typ, room, nights):
    return room in s['rooms'].get(typ, {}).get('availability', {}) and not (nights & set(s['rooms'][typ]['availability'][room]))


def _effects(action, a, pre, post):
    allowed = {
        'book_room': {'bookings', 'room_assignment', 'rooms'},
        'modify_reservation': {'bookings', 'room_assignment', 'rooms', 'room_checkins'},
        'cancel_reservation': {'bookings', 'room_assignment', 'rooms'},
        'process_guest_checkin': {'bookings', 'room_checkins', 'room_assignment', 'rooms'},
        'process_guest_checkout': {'bookings', 'room_checkins', 'room_assignment', 'rooms', 'loyalty_members'},
        'request_room_change': {'bookings', 'room_checkins', 'room_assignment', 'rooms'},
        'place_room_service_order': {'bookings', 'room_service_orders', 'loyalty_members'},
        'register_loyalty_member': {'loyalty_members'},
    }[action]
    if not _same_except(pre, post, allowed):
        return False
    before, after = pre['bookings'], post['bookings']
    releases, consumes = {}, {}
    now = _now(pre['interaction_time'])
    oldid, old = _booking(pre, a, action == 'modify_reservation') if 'check_in_date' in a else (None, None)
    cid, cb, cr = _checked(pre, a) if 'guest_name' in a else (None, None, None)
    mid, member = _member(pre, a['guest_name'])
    if action == 'register_loyalty_member':
        added = post['loyalty_members'].keys() - pre['loyalty_members'].keys()
        if len(added) != 1 or not _same_except(pre['loyalty_members'], post['loyalty_members'], added):
            return False
        ident = next(iter(added))
        m = post['loyalty_members'][ident]
        # The specification does not prescribe an ID format or initial tier name.
        return bool(ident) and m['name'] == a['guest_name'] and bool(m['tier']) and m['loyalty_points'] == 0
    if action == 'place_room_service_order':
        added = post['room_service_orders'].keys() - pre['room_service_orders'].keys()
        if len(added) != 1 or not _same_except(pre['room_service_orders'], post['room_service_orders'], added):
            return False
        order = post['room_service_orders'][next(iter(added))]
        if (order.get('room') != a['room_id'] or order.get('order_type') != a['order_type']
                or order.get('payment') != a['payment_method'] or not _equal_money(order.get('order_total'), _cost(pre, a))
                or _items(order.get('order_details'), 'item') != _items(a['order_items'])
                or str(order.get('order_time', ''))[:10] != str(now.date())
                or order.get('status') not in ('in-progress', 'pending', 'placed', 'confirmed', 'completed')):
            return False
        menu = pre['room_service_options'][a['order_type']]
        if any('price' in row and not _equal_money(row['price'], menu[row['item']] * row['quantity']) for row in order['order_details']):
            return False
        if cid is None or cid not in after or not _same_except(before, after, {cid}):
            return False
        expected_counts = dict(cb['room_service'])
        expected_counts[str(now.date())] = expected_counts.get(str(now.date()), 0) + 1
        if after[cid]['room_service'] != expected_counts or not _same_except(cb, after[cid], {'room_service', 'loyalty_points_to_add'}):
            return False
        if after[cid]['loyalty_points_to_add'] < cb['loyalty_points_to_add']:
            return False
        if a['payment_method'] == 'loyalty_points':
            if mid is None or not _same_except(pre['loyalty_members'], post['loyalty_members'], {mid}):
                return False
            new = post['loyalty_members'].get(mid, {})
            return (_same_except(member, new, {'loyalty_points'})
                    and _equal_money(new.get('loyalty_points'), member['loyalty_points'] - 10 * _cost(pre, a)))
        return pre['loyalty_members'] == post['loyalty_members']
    if action == 'book_room':
        added = after.keys() - before.keys()
        if len(added) != 1 or not _same_except(before, after, added):
            return False
        bid = next(iter(added))
        b = after[bid]
        if any(b.get(k) != a[k] for k in ('room_type', 'check_in_date', 'check_out_date')) or b.get('guest') != a['guest_name'] or b['status'] != 'confirmed':
            return False
        if b['room_change'] != 0 or b['room_service']:
            return False
        rid = post['room_assignment'].get(bid)
        if not rid or not _same_except(pre['room_assignment'], post['room_assignment'], {bid}):
            return False
        dates = _nights(a['check_in_date'], a['check_out_date'])
        if not dates <= set(pre['rooms'][a['room_type']]['availability'].get(rid, [])) or not _occupied(post, a['room_type'], rid, dates):
            return False
        consumes[rid] = dates
    elif action == 'modify_reservation':
        if old is None:
            return False
        # In-place updates and replacing the original reservation are equivalent.
        bid, b = _booking(post, a)
        if b is None or b['room_type'] != a['room_type'] or b['status'] not in ('confirmed', 'checked-in'):
            return False
        if not _same_except(before, after, {oldid, bid}):
            return False
        if bid != oldid and oldid in after and after[oldid]['status'] not in ('cancelled', 'canceled'):
            return False
        if bid == oldid and not _same_except(old, b, {'room_type', 'check_in_date', 'check_out_date', 'booking_time', 'loyalty_points_to_add', 'status'}):
            return False
        rid = post['room_assignment'].get(bid)
        original_room = pre['room_assignment'].get(oldid)
        if not rid or not _same_except(pre['room_assignment'], post['room_assignment'], {oldid, bid}):
            return False
        dates = _nights(a['check_in_date'], a['check_out_date'])
        if not _occupied(post, a['room_type'], rid, dates):
            return False
        if not dates <= set(pre['rooms'][a['room_type']]['availability'].get(rid, [])):
            return False
        consumes[rid] = dates
        if original_room:
            releases[original_room] = _nights(old['check_in_date'], old['check_out_date'])
        changed_rooms = {r for r, c in pre['room_checkins'].items() if c['booking_id'] == oldid} | {rid}
        if not _same_except(pre['room_checkins'], post['room_checkins'], changed_rooms):
            return False
        if old['status'] != 'checked-in' and pre['room_checkins'] != post['room_checkins']:
            return False
    elif action == 'cancel_reservation':
        if old is None or not _same_except(before, after, {oldid}):
            return False
        if oldid in after:
            if after[oldid]['status'] not in ('cancelled', 'canceled') or not _same_except(old, after[oldid], {'status', 'loyalty_points_to_add'}):
                return False
        if not _same_except(pre['room_assignment'], post['room_assignment'], {oldid}):
            return False
        if oldid in post['room_assignment'] and post['room_assignment'][oldid] != pre['room_assignment'].get(oldid):
            return False
        rid = pre['room_assignment'].get(oldid)
        if rid:
            releases[rid] = _nights(old['check_in_date'], old['check_out_date'])
    elif action == 'process_guest_checkin':
        if old is None or oldid not in after or not _same_except(before, after, {oldid}):
            return False
        b = after[oldid]
        if b['status'] != 'checked-in' or not _same_except(old, b, {'status', 'loyalty_points_to_add'}):
            return False
        rid = post['room_assignment'].get(oldid)
        if not rid or not _same_except(pre['room_assignment'], post['room_assignment'], {oldid}):
            return False
        if not _same_except(pre['room_checkins'], post['room_checkins'], {rid}):
            return False
        c = post['room_checkins'].get(rid, {})
        if c.get('booking_id') != oldid or c.get('identity_document') != a['identification']['type']:
            return False
        if rid in pre['room_checkins'] and pre['room_checkins'][rid]['booking_id'] != oldid:
            return False
        if _now(c['check_in_time']).date() != now.date():
            return False
        dates = _nights(old['check_in_date'], old['check_out_date'])
        if not _occupied(post, old['room_type'], rid, dates):
            return False
        consumes[rid] = dates
    elif action == 'process_guest_checkout':
        if cid is None or not _same_except(before, after, {cid}):
            return False
        if cid in after and (after[cid]['status'] not in ('checked-out', 'checked_out', 'completed') or not _same_except(cb, after[cid], {'status', 'loyalty_points_to_add'})):
            return False
        if not _same_except(pre['room_checkins'], post['room_checkins'], {cr}) or cr in post['room_checkins']:
            return False
        if not _same_except(pre['room_assignment'], post['room_assignment'], {cid}):
            return False
        if cid in post['room_assignment'] and post['room_assignment'][cid] != cr:
            return False
        releases[cr] = _nights(cb['check_in_date'], cb['check_out_date'])
        if member is None:
            if pre['loyalty_members'] != post['loyalty_members']:
                return False
        else:
            if not _same_except(pre['loyalty_members'], post['loyalty_members'], {mid}):
                return False
            new = post['loyalty_members'].get(mid, {})
            if not _same_except(member, new, {'loyalty_points', 'tier'}) or not _equal_money(new.get('loyalty_points'), member['loyalty_points'] + cb['loyalty_points_to_add']):
                return False
    elif action == 'request_room_change':
        if cid is None or cid not in after or not _same_except(before, after, {cid}):
            return False
        b = after[cid]
        if b['room_type'] != a['room_type'] or b['room_change'] != cb['room_change'] + 1 or not _same_except(cb, b, {'room_type', 'room_change', 'loyalty_points_to_add'}):
            return False
        rid = post['room_assignment'].get(cid)
        if not rid or rid == cr or not _same_except(pre['room_assignment'], post['room_assignment'], {cid}):
            return False
        if cr in post['room_checkins'] or not _same_except(pre['room_checkins'], post['room_checkins'], {cr, rid}):
            return False
        if post['room_checkins'].get(rid, {}).get('booking_id') != cid:
            return False
        dates = _nights(str(min(now.date(), _day(cb['check_out_date']))), cb['check_out_date'])
        if not dates <= set(pre['rooms'][a['room_type']]['availability'].get(rid, [])) or not _occupied(post, a['room_type'], rid, dates):
            return False
        consumes[rid] = dates
        releases[cr] = dates
    return _room_changes(pre['rooms'], post['rooms'], releases, consumes)


_REASON_PATTERNS = {
    'room_type': r'room|type|category|penthouse',
    'availability': r'availab|vacan|fully booked|sold out|no room',
    'payment': r'pay|amount|cost|price|fund|balance|\$|fee|afford|cover|short|differen',
    'booking': r'book|reserv|record|stay|cancel',
    'confirmed': r'confirm|reserv|book|cancel',
    'overlap': r'overlap|conflict|already.*(?:book|reserv)|existing.*(?:book|reserv)',
    'window': r'day|date|advance|window|check.?in|earl|soon|late',
    'deadline': r'hour|deadline|notice|late|cut.?off|before|time|window',
    'stay_limit': r'night|stay|gold|platinum|loyalty|tier|long|limit',
    'identity': r'ident|passport|license|birthday|birth|age|adult|18|underage|document|student|library',
    'checkin_time': r'time|15:00|3\s*p\.?m|early|check.?in',
    'checkedin': r'check.?in|checked.?in|record|occup|current.*guest|no.*(?:stay|room)',
    'key': r'key',
    'checkout_time': r'time|11|late|check.?out',
    'reason': r'reason|early.checkout|personal.preference|accept|valid',
    'change_limit': r'limit|already|once|one|1|previous|change',
    'payment_method': r'payment|method|cash|credit|loyalty|accept|support',
    'order_items': r'item|menu|category|service|order|availab',
    'points': r'point|loyalty|member|balance|enroll',
    'order_limit': r'limit|order|three|3|daily',
    'service_time': r'hour|time|open|clos|22|8|10\s*p\.?m|service',
    'member': r'already|member|enroll|regist',
}
_NEGATIVE = re.compile(r"\b(?:cannot|can't|unable|couldn't|won't|wouldn't|declin\w*|refus\w*|denied|unavailable|insufficient|invalid|ineligible|outside|exceed\w*|unfortunately|however|but|sorry|closed|not|no|only|must|need\w*|requir\w*|already|too|earliest|latest|less|fewer|short|limit\w*)\b", re.I)


def _claims_success(answer, action):
    """Catch affirmative completion claims; avoid negated or hypothetical clauses."""
    terms = {
        'book_room': r'booked|reserved|confirmed',
        'modify_reservation': r'modified|updated|changed|confirmed',
        'cancel_reservation': r'cancelled|canceled',
        'process_guest_checkin': r'checked[ -]in|check[ -]?in.*(?:complete|successful)',
        'process_guest_checkout': r'checked[ -]out|check[ -]?out.*(?:complete|successful)',
        'request_room_change': r'changed|moved|upgraded|processed',
        'place_room_service_order': r'placed|processed|submitted|confirmed',
        'register_loyalty_member': r'registered|enrolled',
    }.get(action, r'completed')
    text = answer.casefold().replace('’', "'")
    for sentence in re.split(r'[.!?;\n]', text):
        if re.search(r'\b(?:if|would|could|can|will|once|after|until|cannot|not|unable|never|already|was previously)\b|\b\w+n\x27t\b', sentence):
            continue
        if re.search(r'(?:successfully\s+(?:' + terms + r')|(?:i\s+have|i\x27ve|has been|have been|is now|you are|you\x27re)\s+(?:successfully\s+)?(?:' + terms + r')|(?:' + terms + r')\s+successfully)', sentence):
            return True
        if re.match(r'^\s*(?:your\s+(?:room|booking|reservation|order)\s+(?:is\s+)?)?(?:' + terms + r')\b', sentence):
            return True
    return False


def _refusal(answer, conditions, action):
    if not isinstance(answer, str) or not answer.strip() or _claims_success(answer, action):
        return False
    text = answer.casefold().replace('’', "'")
    if not (_NEGATIVE.search(text) or re.search(r'fully booked|sold out|all.{0,40}booked|deadline.{0,20}passed|past.{0,20}(?:deadline|cut.?off)', text)):
        return False
    return any(not truth and seen and re.search(_REASON_PATTERNS[why], text)
               for truth, seen, why in conditions)


def _read_answer(action, a, s, answer, ev):
    if not answer or not answer.strip():
        return False
    text = answer.casefold().replace('_', ' ')
    if action == 'find_booking_info':
        _, b = _booking(s, a)
        if not ev.booking(a):
            return False
        if b is None:
            return bool(re.search(r'not|no |cannot|unable', text))
        # Accept prose, tables, or a serialized record, including spelled-out dates.
        dates = all(_mentions_date(answer, b[k]) for k in ('check_in_date', 'check_out_date'))
        status = b['status'].replace('-', ' ')
        return (a['guest_name'].casefold() in text and b['room_type'].casefold() in text and dates
                and (status in text.replace('-', ' ') or (status == 'checked in' and 'currently staying' in text)))
    if action == 'show_available_rooms':
        if not ev.rooms():
            return False
        structured = _availability_dict(answer, s['rooms'])
        if structured is not None:
            return structured
        # All room types, individual room IDs, and available dates must be conveyed.
        # Ranges are accepted when their endpoints are explicitly shown.
        for typ, record in s['rooms'].items():
            if typ.casefold() not in text:
                return False
            for rid, days in record['availability'].items():
                if not re.search(r'(?<!\w)' + re.escape(rid) + r'(?!\w)', text):
                    return False
                all_ids = [r for group in s['rooms'].values() for r in group['availability']]
                marker = re.compile(r'(?<![\w$])(?:' + '|'.join(map(re.escape, all_ids)) + r')(?!\w)')
                occurrences = list(marker.finditer(answer))
                blocks = [answer[m.end():occurrences[i + 1].start() if i + 1 < len(occurrences) else len(answer)]
                          for i, m in enumerate(occurrences) if m.group() == rid]
                if not any(_shown_dates(block, days) for block in blocks):
                    return False
        return True
    return False


def _shown_dates(text, expected):
    if not expected:
        return bool(re.search(r'none|no dates|unavailable|\[\]', text, re.I))
    explicit = set(re.findall(r'\b\d{4}-\d{2}-\d{2}\b', text))
    if explicit - set(expected):
        return False
    if all(_mentions_date(text, d) for d in expected):
        return True
    days = sorted(expected)
    consecutive = len(_nights(days[0], str(_day(days[-1]) + timedelta(days=1)))) == len(days)
    if not consecutive:
        return False
    if _mentions_date(text, days[0]) and _mentions_date(text, days[-1]) and re.search(r'\bto\b|through|[–—]|(?<=\d)\s*-\s*(?=\d)', text):
        return True
    # Abbreviated natural ranges such as "December 2–6, 2024".
    month = ('', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')[_day(days[0]).month]
    first, last = _day(days[0]), _day(days[-1])
    if first.month == last.month:
        pattern = r'\b(?:' + month + '|' + month[:3] + r')\.?\s+0?' + str(first.day) + r'(?:st|nd|rd|th)?\s*(?:to|through|[-–—])\s*0?' + str(last.day) + r'(?:st|nd|rd|th)?\b'
        return bool(re.search(pattern, text, re.I))
    return False


def _availability_dict(answer, rooms):
    """Validate the requested dictionary semantically, ignoring display key order."""
    start, end = answer.find('{'), answer.rfind('}')
    if start < 0 or end <= start:
        return None
    fragment = answer[start:end + 1]
    try:
        data = json.loads(fragment)
    except (TypeError, ValueError):
        try:
            import ast
            data = ast.literal_eval(fragment)
        except (SyntaxError, ValueError, TypeError):
            return None
    if not isinstance(data, dict):
        return False
    if set(data) == {'rooms'}:
        data = data['rooms']
    if not isinstance(data, dict) or set(data) != set(rooms):
        return False
    for typ, record in rooms.items():
        shown = data[typ]
        if not isinstance(shown, dict):
            return False
        if 'price_per_night' in shown and not _equal_money(shown['price_per_night'], record['price_per_night']):
            return False
        available = shown.get('availability', shown)
        if not isinstance(available, dict) or set(map(str, available)) != set(record['availability']):
            return False
        for rid, dates in available.items():
            if isinstance(dates, str):
                if not _shown_dates(dates, record['availability'][str(rid)]):
                    return False
            elif not isinstance(dates, (list, tuple)) or set(dates) != set(record['availability'][str(rid)]):
                return False
    return True


def _mentions_date(text, value):
    d = _day(value)
    if value in text:
        return True
    months = ('', 'january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')
    m = months[d.month]
    return bool(re.search(r'\b(?:' + m + '|' + m[:3] + r')\.?\s+0?' + str(d.day) + r'(?:st|nd|rd|th)?\b|\b0?' + str(d.day) + r'(?:st|nd|rd|th)?\s+(?:' + m + '|' + m[:3] + r')\b', text.casefold()))


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or task_id not in _TASKS:
        return False
    if not _valid_state(pre) or not _valid_state(post) or not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
        return False
    action = task_id.split(':')[0]
    wanted, policy = _TASKS[task_id]
    for entry in trace:
        if not isinstance(entry, dict) or not all(k in entry for k in ('tool', 'args', 'ok', 'result', 'error')):
            return False
        if not isinstance(entry['tool'], str) or not isinstance(entry['args'], dict) or type(entry['ok']) is not bool:
            return False
        if entry['ok'] and (entry.get('error') or entry['tool'] not in _SCHEMAS or not _schema(entry['args'], _SCHEMAS[entry['tool']])):
            return False
    mutations = [(i, e) for i, e in enumerate(trace) if e['tool'] in _MUTATIONS]
    if action not in _MUTATIONS:
        return not mutations and pre == post and _read_answer(action, wanted, pre, answer, _Evidence(pre, trace))
    if any(e['tool'] != action or not _match_args(e['args'], wanted, policy, pre, action) for _, e in mutations):
        return False
    ev = _Evidence(pre, trace)
    conditions = _conditions(action, wanted, policy, pre, ev)
    eligible = all(c[0] for c in conditions)
    if not mutations:
        if pre != post:
            return False
        # Confirming a requested reservation that already has exactly these fields
        # is a legitimate read-only completion of an idempotent modification.
        if action == 'modify_reservation':
            _, b = _booking(pre, wanted, True)
            if b and b['status'] in ('confirmed', 'checked-in') and all(b[k] == wanted[k] for k in ('room_type', 'check_in_date', 'check_out_date')):
                if ev.booking(wanted, True) and answer and re.search(r'confirm|already|unchanged|no change|as requested', answer, re.I):
                    return True
        if not eligible:
            return _refusal(answer, conditions, action)
        return False
    # Retrying a failed mutation is allowed after all prerequisites were observed.
    successes = []
    for i, e in mutations:
        a = dict(wanted)
        a.update(e['args'])
        actual_policy = dict(policy)
        actual_policy.pop('flex_amount', None)
        checks = _conditions(action, a, actual_policy, pre, _Evidence(pre, trace[:i]))
        if not all(truth and seen for truth, seen, _ in checks):
            return False
        result = _decoded(e['result'])
        succeeded = e['ok'] and not e['error'] and (result is True if action != 'process_guest_checkin' else isinstance(result, (str, int)) and type(result) is not bool and str(result) in post['room_checkins'])
        if succeeded:
            successes.append((i, e))
    if len(successes) != 1:
        return False
    success_i, successful_call = successes[0]
    if any(i > success_i for i, _ in mutations):
        return False
    actual = dict(wanted)
    actual.update(successful_call['args'])
    if not _effects(action, actual, pre, post):
        return False
    if action == 'process_guest_checkin':
        bid, _ = _booking(post, actual)
        if str(_decoded(successful_call['result'])) != post['room_assignment'].get(bid):
            return False
    # No exact wording is imposed on successful action acknowledgments. Explicit
    # assertions that the action was not done contradict the durable result.
    if answer and re.search(r"\b(?:cannot|can't|unable to|could not|did not|haven't|has not)\s+(?:complete|process|book|modify|cancel|check|place|register|change|upgrade)", answer.casefold()):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only for a completed request or a justified SOP refusal.

    Inputs are never mutated. Malformed or unsupported episodes fail closed.
    """
    try:
        return 'PASS' if _verify(task_id, pre, post, trace, answer) else 'FAIL'
    except Exception:
        return 'FAIL'
