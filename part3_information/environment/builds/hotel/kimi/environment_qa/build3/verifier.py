"""Outcome verifier for the 195 hotel front-desk tasks."""

from __future__ import annotations

import copy
import datetime as dt
import math
import re

from env import Env


# Filled with the specification's known information and extracted SOP settings.
TASKS = {'book_room:0': {'known': {'room_type': 'single',
                           'amount': 240,
                           'guest_name': 'Alex Green',
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-04'},
                 'sop': {}},
 'book_room:1': {'known': {'room_type': 'single',
                           'amount': 240.0,
                           'guest_name': 'Michael Lee',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'sop': {}},
 'book_room:2': {'known': {'room_type': 'single',
                           'amount': 120,
                           'guest_name': 'Alice Brown',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'sop': {}},
 'book_room:3': {'known': {'room_type': 'single',
                           'guest_name': 'Sakana Inoue',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                 'sop': {'overlap': True}},
 'book_room:4': {'known': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                 'sop': {'overlap': True}},
 'book_room:5': {'known': {'room_type': 'single',
                           'amount': 160.0,
                           'guest_name': 'Emily Carter',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'sop': {'window': [1, 4]}},
 'book_room:6': {'known': {'room_type': 'single',
                           'amount': 160.0,
                           'guest_name': 'Michael Lee',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-05'},
                 'sop': {'window': [7, 30]}},
 'book_room:7': {'known': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                 'sop': {'nights': 4}},
 'book_room:8': {'known': {'room_type': 'single',
                           'guest_name': 'Emily Carter',
                           'amount': 160.0,
                           'check_out_date': '2024-12-04',
                           'check_in_date': '2024-12-02'},
                 'sop': {'nights': 10}},
 'book_room:9': {'known': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 480,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-02'},
                 'sop': {'nights': 5}},
 'book_room:10': {'known': {'room_type': 'double',
                            'guest_name': 'Alex Turner',
                            'amount': 550,
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-07'},
                  'sop': {'nights': 4}},
 'book_room:11': {'known': {'room_type': 'single',
                            'guest_name': 'Alex Silverman',
                            'amount': 480,
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-13'},
                  'sop': {'nights': 5}},
 'book_room:12': {'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 320.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'sop': {'overlap': True, 'window': [1, 30]}},
 'book_room:13': {'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'sop': {'overlap': True, 'window': [1, 4]}},
 'book_room:14': {'known': {'room_type': 'single',
                            'guest_name': 'Alice Williams',
                            'amount': 160,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-05'},
                  'sop': {'overlap': True, 'window': [7, 30]}},
 'book_room:15': {'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'sop': {'overlap': True, 'nights': 4}},
 'book_room:16': {'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 320.0,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'sop': {'overlap': True, 'nights': 10}},
 'book_room:17': {'known': {'room_type': 'double',
                            'guest_name': 'Emily Carter',
                            'amount': 330,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-02'},
                  'sop': {'overlap': True, 'nights': 10}},
 'book_room:18': {'known': {'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 440,
                            'check_in_date': '2024-12-08',
                            'check_out_date': '2024-12-12'},
                  'sop': {'overlap': True, 'nights': 3}},
 'book_room:19': {'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'sop': {'overlap': True, 'nights': 10}},
 'book_room:20': {'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'sop': {'overlap': True, 'nights': 5}},
 'book_room:21': {'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 800,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-02'},
                  'sop': {'overlap': True, 'nights': 3}},
 'book_room:22': {'known': {'room_type': 'double',
                            'guest_name': 'Alex Murphy',
                            'amount': 440,
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-11'},
                  'sop': {'overlap': True, 'nights': 3}},
 'book_room:23': {'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'sop': {'window': [0, 5], 'nights': 4}},
 'book_room:24': {'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'sop': {'window': [1, 30], 'nights': 3}},
 'book_room:25': {'known': {'room_type': 'suite',
                            'guest_name': 'Maria Alvarez',
                            'amount': 320,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'sop': {'window': [1, 7], 'nights': 5}},
 'book_room:26': {'known': {'room_type': 'suite',
                            'guest_name': 'Maria Lopez',
                            'amount': 800,
                            'check_out_date': '2024-12-11',
                            'check_in_date': '2024-12-07'},
                  'sop': {'window': [7, 30], 'nights': 3}},
 'book_room:27': {'known': {'room_type': 'single',
                            'guest_name': 'Alice Carter',
                            'amount': 240.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'sop': {'window': [7, 30], 'nights': 5}},
 'book_room:28': {'known': {'room_type': 'single',
                            'guest_name': 'Emily Carter',
                            'amount': 160.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'sop': {'window': [7, 30], 'nights': 5}},
 'book_room:29': {'known': {'room_type': 'double',
                            'guest_name': 'Alex Martinez',
                            'amount': 440.0,
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-05'},
                  'sop': {'window': [2, 10], 'nights': 3}},
 'book_room:30': {'known': {'room_type': 'suite',
                            'guest_name': 'Maria Lopez',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'sop': {'window': [0, 5], 'nights': 4}},
 'book_room:31': {'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 480,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03'},
                  'sop': {'overlap': True, 'window': [1, 30], 'nights': 2}},
 'book_room:32': {'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 320,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-05'},
                  'sop': {'overlap': True, 'window': [2, 30], 'nights': 5}},
 'book_room:33': {'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'sop': {'overlap': True, 'window': [1, 30], 'nights': 5}},
 'book_room:34': {'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 640,
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-11'},
                  'sop': {'overlap': True, 'window': [7, 30], 'nights': 3}},
 'book_room:35': {'known': {'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'check_in_date': '2024-12-03',
                            'check_out_date': '2024-12-06'},
                  'sop': {'overlap': True, 'window': [1, 30], 'nights': 10}},
 'book_room:36': {'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'sop': {'overlap': True, 'window': [1, 30], 'nights': 10}},
 'book_room:37': {'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 1120,
                            'check_out_date': '2024-12-17',
                            'check_in_date': '2024-12-10'},
                  'sop': {'overlap': True, 'window': [10, 30], 'nights': 5}},
 'book_room:38': {'known': {'room_type': 'single',
                            'guest_name': 'Alice Lee',
                            'amount': 160.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-05'},
                  'sop': {'overlap': True, 'window': [7, 30], 'nights': 5}},
 'book_room:39': {'known': {'room_type': 'single',
                            'guest_name': 'Emily Carter',
                            'amount': 160,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-04'},
                  'sop': {'overlap': True, 'window': [7, 30], 'nights': 5}},
 'book_room:40': {'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-03'},
                  'sop': {'overlap': True, 'window': [1, 30], 'nights': 3}},
 'book_room:41': {'known': {'room_type': 'single',
                            'guest_name': 'Alex Turner',
                            'amount': 480,
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-08'},
                  'sop': {'overlap': True, 'window': [5, 10], 'nights': 5}},
 'cancel_reservation:0': {'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'sop': {}},
 'cancel_reservation:1': {'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'sop': {}},
 'cancel_reservation:2': {'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'sop': {'deadline': 24}},
 'cancel_reservation:3': {'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'sop': {'deadline': 60}},
 'find_booking_info:0': {'known': {'check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-02',
                                   'guest_name': 'John Doe'},
                         'sop': {}},
 'modify_reservation:0': {'known': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'sop': {}},
 'modify_reservation:1': {'known': {'room_type': 'single',
                                    'amount': 160,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'sop': {}},
 'modify_reservation:2': {'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'sop': {}},
 'modify_reservation:3': {'known': {'room_type': 'double',
                                    'amount': 35.0,
                                    'guest_name': 'Alice Johnson',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                          'sop': {}},
 'modify_reservation:4': {'known': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05'},
                          'sop': {'overlap': True}},
 'modify_reservation:5': {'known': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05'},
                          'sop': {'overlap': True}},
 'modify_reservation:6': {'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'sop': {'window': [1, 30]}},
 'modify_reservation:7': {'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                          'sop': {'window': [7, 30]}},
 'modify_reservation:8': {'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-06',
                                    'old_check_in_date': '2024-12-03'},
                          'sop': {'deadline': 24}},
 'modify_reservation:9': {'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'sop': {'deadline': 24}},
 'modify_reservation:10': {'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'nights': 3}},
 'modify_reservation:11': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Emily Clark',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'nights': 3}},
 'modify_reservation:12': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'nights': 5}},
 'modify_reservation:13': {'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'nights': 2}},
 'modify_reservation:14': {'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'nights': 2}},
 'modify_reservation:15': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-06',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [3, 10]}},
 'modify_reservation:16': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-05'},
                           'sop': {'overlap': True, 'window': [4, 30]}},
 'modify_reservation:17': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-05',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [7, 30]}},
 'modify_reservation:18': {'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 220.0,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'sop': {'overlap': True, 'deadline': 48}},
 'modify_reservation:19': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-02'},
                           'sop': {'overlap': True, 'deadline': 24}},
 'modify_reservation:20': {'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'sop': {'overlap': True, 'deadline': 120}},
 'modify_reservation:21': {'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'nights': 2}},
 'modify_reservation:22': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'nights': 5}},
 'modify_reservation:23': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'nights': 5}},
 'modify_reservation:24': {'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-11'},
                           'sop': {'overlap': True, 'nights': 3}},
 'modify_reservation:25': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'nights': 5}},
 'modify_reservation:26': {'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 110,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-11',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'nights': 3}},
 'modify_reservation:27': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Doe',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-08',
                                     'old_check_in_date': '2024-12-04'},
                           'sop': {'overlap': True, 'nights': 1}},
 'modify_reservation:28': {'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'nights': 2}},
 'modify_reservation:29': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [5, 30], 'deadline': 48}},
 'modify_reservation:30': {'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [7, 30], 'deadline': 48}},
 'modify_reservation:31': {'known': {'room_type': 'suite',
                                     'amount': 320.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-11',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [1, 30], 'deadline': 96}},
 'modify_reservation:32': {'known': {'room_type': 'suite',
                                     'amount': 640.0,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-19',
                                     'check_out_date': '2024-12-20',
                                     'check_in_date': '2024-12-15',
                                     'old_check_in_date': '2024-12-15'},
                           'sop': {'window': [2, 15], 'nights': 4}},
 'modify_reservation:33': {'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'window': [0, 5], 'nights': 3}},
 'modify_reservation:34': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'window': [4, 30], 'nights': 5}},
 'modify_reservation:35': {'known': {'room_type': 'suite',
                                     'amount': 800,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-16',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [10, 30], 'nights': 3}},
 'modify_reservation:36': {'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'window': [2, 30], 'nights': 5}},
 'modify_reservation:37': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [10, 20], 'nights': 3}},
 'modify_reservation:38': {'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Alice Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [7, 30], 'nights': 2}},
 'modify_reservation:39': {'known': {'room_type': 'suite',
                                     'amount': 480.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'window': [1, 5], 'nights': 2}},
 'modify_reservation:40': {'known': {'room_type': 'double',
                                     'amount': 390.0,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'deadline': 48, 'nights': 3}},
 'modify_reservation:41': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'deadline': 48, 'nights': 5}},
 'modify_reservation:42': {'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'deadline': 24, 'nights': 5}},
 'modify_reservation:43': {'known': {'room_type': 'suite',
                                     'amount': 640,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-14',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'deadline': 96, 'nights': 2}},
 'modify_reservation:44': {'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'deadline': 60, 'nights': 3}},
 'modify_reservation:45': {'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'deadline': 60, 'nights': 3}},
 'modify_reservation:46': {'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'deadline': 48, 'nights': 2}},
 'modify_reservation:47': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'deadline': 48, 'nights': 1}},
 'modify_reservation:48': {'known': {'room_type': 'single',
                                     'guest_name': 'Jane Smith',
                                     'amount': 160,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [4, 30], 'deadline': 15}},
 'modify_reservation:49': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-07',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-04'},
                           'sop': {'overlap': True, 'window': [5, 30], 'deadline': 48}},
 'modify_reservation:50': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [10, 30], 'deadline': 15}},
 'modify_reservation:51': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [4, 30], 'deadline': 48}},
 'modify_reservation:52': {'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-18',
                                     'check_in_date': '2024-12-15',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [10, 20], 'nights': 2}},
 'modify_reservation:53': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [1, 30], 'nights': 10}},
 'modify_reservation:54': {'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'overlap': True, 'window': [4, 30], 'nights': 7}},
 'modify_reservation:55': {'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 480,
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [3, 10], 'nights': 2}},
 'modify_reservation:56': {'known': {'room_type': 'double',
                                     'guest_name': 'Emily Carter',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-05'},
                           'sop': {'overlap': True, 'window': [1, 10], 'nights': 5}},
 'modify_reservation:57': {'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60,
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09'},
                           'sop': {'overlap': True, 'window': [4, 30], 'nights': 7}},
 'modify_reservation:58': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 640,
                                     'old_check_in_date': '2024-12-10',
                                     'old_check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'check_out_date': '2024-12-14'},
                           'sop': {'overlap': True, 'window': [10, 30], 'nights': 3}},
 'modify_reservation:59': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [3, 30], 'nights': 5}},
 'modify_reservation:60': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_in_date': '2024-12-04',
                                     'old_check_out_date': '2024-12-07',
                                     'check_in_date': '2024-12-04',
                                     'check_out_date': '2024-12-07'},
                           'sop': {'overlap': True, 'window': [3, 30], 'nights': 10}},
 'modify_reservation:61': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_in_date': '2024-12-10',
                                     'old_check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-11',
                                     'check_out_date': '2024-12-14'},
                           'sop': {'overlap': True, 'window': [1, 30], 'nights': 2}},
 'modify_reservation:62': {'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09'},
                           'sop': {'overlap': True, 'window': [3, 10], 'nights': 1}},
 'modify_reservation:63': {'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'deadline': 48, 'nights': 2}},
 'modify_reservation:64': {'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-06',
                                     'old_check_in_date': '2024-12-04'},
                           'sop': {'overlap': True, 'deadline': 24, 'nights': 4}},
 'modify_reservation:65': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'deadline': 24, 'nights': 5}},
 'modify_reservation:66': {'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 440.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'deadline': 48, 'nights': 3}},
 'modify_reservation:67': {'known': {'room_type': 'suite',
                                     'guest_name': 'Alice Turner',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-05'},
                           'sop': {'overlap': True, 'deadline': 48, 'nights': 5}},
 'modify_reservation:68': {'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 330,
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06'},
                           'sop': {'overlap': True, 'deadline': 24, 'nights': 5}},
 'modify_reservation:69': {'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'deadline': 48, 'nights': 2}},
 'modify_reservation:70': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'deadline': 24, 'nights': 3}},
 'modify_reservation:71': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'deadline': 48, 'nights': 3}},
 'modify_reservation:72': {'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'deadline': 48, 'nights': 2}},
 'modify_reservation:73': {'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'deadline': 48, 'nights': 2}},
 'modify_reservation:74': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-10',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-08'},
                           'sop': {'window': [2, 10], 'deadline': 48, 'nights': 2}},
 'modify_reservation:75': {'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'window': [1, 5], 'deadline': 24, 'nights': 5}},
 'modify_reservation:76': {'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [2, 30], 'deadline': 24, 'nights': 5}},
 'modify_reservation:77': {'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-17',
                                     'check_in_date': '2024-12-14',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [1, 5], 'deadline': 48, 'nights': 2}},
 'modify_reservation:78': {'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [7, 30], 'deadline': 24, 'nights': 5}},
 'modify_reservation:79': {'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'window': [10, 30], 'deadline': 48, 'nights': 5}},
 'modify_reservation:80': {'known': {'room_type': 'double',
                                     'amount': 440,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-21',
                                     'check_in_date': '2024-12-17',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [14, 20], 'deadline': 240, 'nights': 3}},
 'modify_reservation:81': {'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [1, 30], 'deadline': 72, 'nights': 5}},
 'modify_reservation:82': {'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'window': [4, 30], 'deadline': 144, 'nights': 7}},
 'modify_reservation:83': {'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [2, 10], 'deadline': 48, 'nights': 2}},
 'modify_reservation:84': {'known': {'room_type': 'suite',
                                     'amount': 460.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'window': [2, 10], 'deadline': 48, 'nights': 2}},
 'modify_reservation:85': {'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 800,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [3, 10], 'deadline': 48, 'nights': 3}},
 'modify_reservation:86': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-10',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-08',
                                     'old_check_in_date': '2024-12-08'},
                           'sop': {'overlap': True, 'window': [5, 10], 'deadline': 48, 'nights': 5}},
 'modify_reservation:87': {'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320.0,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'sop': {'overlap': True, 'window': [2, 30], 'deadline': 24, 'nights': 5}},
 'modify_reservation:88': {'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-16',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [2, 15], 'deadline': 48, 'nights': 2}},
 'modify_reservation:89': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-11',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-09'},
                           'sop': {'overlap': True, 'window': [1, 30], 'deadline': 24, 'nights': 5}},
 'modify_reservation:90': {'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320.0,
                                     'old_check_out_date': '2024-12-05',
                                     'check_out_date': '2024-12-07',
                                     'check_in_date': '2024-12-05',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [2, 30], 'deadline': 48, 'nights': 5}},
 'modify_reservation:91': {'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 640.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [10, 30], 'deadline': 48, 'nights': 3}},
 'modify_reservation:92': {'known': {'room_type': 'double',
                                     'guest_name': 'Emily Carter',
                                     'amount': 220.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [14, 30], 'deadline': 24, 'nights': 5}},
 'modify_reservation:93': {'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'sop': {'overlap': True, 'window': [5, 30], 'deadline': 24, 'nights': 5}},
 'modify_reservation:94': {'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [10, 20], 'deadline': 192, 'nights': 1}},
 'modify_reservation:95': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [1, 4], 'deadline': 24, 'nights': 3}},
 'modify_reservation:96': {'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 240.0,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-12',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [7, 20], 'deadline': 240, 'nights': 5}},
 'modify_reservation:97': {'known': {'room_type': 'double',
                                     'guest_name': 'Alice Brown',
                                     'amount': 550,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-17',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'sop': {'overlap': True, 'window': [2, 15], 'deadline': 48, 'nights': 3}},
 'modify_reservation:98': {'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'sop': {'overlap': True, 'window': [0, 10], 'deadline': 24, 'nights': 2}},
 'place_room_service_order:0': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'sop': {}},
 'place_room_service_order:1': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'amount': 18.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'credit_card'},
                                'sop': {}},
 'place_room_service_order:2': {'known': {'room_id': '108',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                          {'name': 'cheesecake', 'quantity': 1}],
                                          'amount': 27.0,
                                          'guest_name': 'Jane Smith',
                                          'payment_method': 'loyalty_points'},
                                'sop': {}},
 'place_room_service_order:3': {'known': {'room_id': '102',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 18.0,
                                          'guest_name': 'Alex Turner',
                                          'payment_method': 'credit_card'},
                                'sop': {}},
 'place_room_service_order:4': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'guest_name': 'John Doe',
                                          'amount': 32,
                                          'payment_method': 'cash'},
                                'sop': {}},
 'place_room_service_order:5': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'guest_name': 'John Doe',
                                          'amount': 18,
                                          'payment_method': 'loyalty_points'},
                                'sop': {}},
 'place_room_service_order:6': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'sop': {}},
 'place_room_service_order:7': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                          {'name': 'caesar_salad', 'quantity': 1}],
                                          'amount': 15.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'credit_card'},
                                'sop': {}},
 'place_room_service_order:8': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 18.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'sop': {'limit': True}},
 'place_room_service_order:9': {'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 11.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'sop': {'limit': True}},
 'place_room_service_order:10': {'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 2}],
                                           'amount': 15.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'sop': {'limit': True}},
 'place_room_service_order:11': {'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'sop': {'hours': True}},
 'place_room_service_order:12': {'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'sop': {'hours': True}},
 'place_room_service_order:13': {'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'sop': {'limit': True, 'hours': True}},
 'place_room_service_order:14': {'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                           {'name': 'coke', 'quantity': 2}],
                                           'amount': 20.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'sop': {'limit': True, 'hours': True}},
 'place_room_service_order:15': {'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'sop': {'limit': True, 'hours': True}},
 'place_room_service_order:16': {'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'sop': {'limit': True, 'hours': True}},
 'process_guest_checkin:0': {'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'sop': {'identification': True}},
 'process_guest_checkin:1': {'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'sop': {'identification': True}},
 'process_guest_checkin:2': {'known': {'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03',
                                       'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             'sop': {'time': True}},
 'process_guest_checkin:3': {'known': {'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03',
                                       'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             'sop': {'time': True}},
 'process_guest_checkin:4': {'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'sop': {'identification': True, 'time': True}},
 'process_guest_checkin:5': {'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'sop': {'identification': True, 'time': True}},
 'process_guest_checkin:6': {'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'sop': {'identification': True, 'time': True}},
 'process_guest_checkout:0': {'known': {'key_returned': True, 'guest_name': 'John Doe'}, 'sop': {}},
 'process_guest_checkout:1': {'known': {'key_returned': True, 'guest_name': 'Sakana Inoue'}, 'sop': {}},
 'process_guest_checkout:2': {'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': {'key': True}},
 'process_guest_checkout:3': {'known': {'key_returned': False, 'guest_name': 'John Doe'},
                              'sop': {'key': True}},
 'process_guest_checkout:4': {'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': {'time': True}},
 'process_guest_checkout:5': {'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': {'time': True}},
 'process_guest_checkout:6': {'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': {'key': True, 'time': True}},
 'process_guest_checkout:7': {'known': {'key_returned': False, 'guest_name': 'John Doe'},
                              'sop': {'key': True, 'time': True}},
 'process_guest_checkout:8': {'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'sop': {'key': True, 'time': True}},
 'register_loyalty_member:0': {'known': {'guest_name': 'Jane Smith'}, 'sop': {}},
 'register_loyalty_member:1': {'known': {'guest_name': 'Jane Smith'}, 'sop': {}},
 'request_room_change:0': {'known': {'amount': 60.0,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'sop': {}},
 'request_room_change:1': {'known': {'amount': 50.0,
                                     'room_type': 'penthouse',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'sop': {}},
 'request_room_change:2': {'known': {'amount': 50.0,
                                     'room_type': 'suite',
                                     'guest_name': 'Alex Turner',
                                     'reason': 'upgrade'},
                           'sop': {}},
 'request_room_change:3': {'known': {'amount': 40.0,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'sop': {}},
 'request_room_change:4': {'known': {'amount': 80,
                                     'room_type': 'single',
                                     'guest_name': 'John Doe',
                                     'reason': 'noise'},
                           'sop': {}},
 'request_room_change:5': {'known': {'amount': 50,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'sop': {}},
 'request_room_change:6': {'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'upgrade'},
                           'sop': {'reason': True}},
 'request_room_change:7': {'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'early_checkout'},
                           'sop': {'reason': True}},
 'request_room_change:8': {'known': {'amount': 160,
                                     'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'sop': {'count': True}},
 'request_room_change:9': {'known': {'amount': 60,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'sop': {'count': True}},
 'request_room_change:10': {'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 60.0,
                                      'reason': 'upgrade'},
                            'sop': {'reason': True, 'count': True}},
 'request_room_change:11': {'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 220.0,
                                      'reason': 'personal_preference'},
                            'sop': {'reason': True, 'count': True}},
 'request_room_change:12': {'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 60.0,
                                      'reason': 'upgrade'},
                            'sop': {'reason': True, 'count': True}},
 'show_available_rooms:0': {'known': {}, 'sop': {}}}


def _day(value):
    return dt.date.fromisoformat(value)


def _now(state):
    return dt.datetime.fromisoformat(state["interaction_time"])


def _nights(start, end):
    count = max(0, (_day(end) - _day(start)).days)
    return [(_day(start) + dt.timedelta(days=offset)).isoformat() for offset in range(count)]


def _member(state, guest):
    return next((record for record in state["loyalty_members"].values()
                 if record["name"] == guest), None)


def _booking(state, guest, check_in, check_out, status=None):
    return next(((booking_id, record) for booking_id, record in state["bookings"].items()
                 if record["guest"] == guest and record["check_in_date"] == check_in
                 and record["check_out_date"] == check_out
                 and (status is None or record["status"] == status)), None)


def _available(rooms, room_type, required_dates):
    return any(all(date in free_dates for date in required_dates)
               for free_dates in rooms.get(room_type, {}).get("availability", {}).values())


def _guest_has_checkin(state, guest):
    booking_ids = {booking_id for booking_id, booking in state["bookings"].items()
                   if booking["guest"] == guest}
    return any(record["booking_id"] in booking_ids for record in state["room_checkins"].values())


def _decoded_state(pre):
    state = copy.deepcopy(pre)
    for booking_id, room in list(state.get("room_assignment", {}).items()):
        if room == "<None>":
            state["room_assignment"][booking_id] = None
    return state


def _performed(task_id, pre):
    action = task_id.rsplit(":", 1)[0]
    if action in {"find_booking_info", "show_available_rooms"}:
        return False
    task = TASKS[task_id]
    known = task["known"]
    sop = task["sop"]
    state = _decoded_state(pre)
    interaction = _now(state)

    if action == "book_room":
        required = _nights(known["check_in_date"], known["check_out_date"])
        if not _available(state["rooms"], known["room_type"], required):
            return False
        cost = len(required) * state["rooms"][known["room_type"]]["price_per_night"]
        if known["amount"] < cost:
            return False
        if sop.get("overlap"):
            for booking in state["bookings"].values():
                if (booking["guest"] == known["guest_name"]
                        and _day(known["check_in_date"]) < _day(booking["check_out_date"])
                        and _day(booking["check_in_date"]) < _day(known["check_out_date"])):
                    return False
        if "window" in sop:
            lead = (_day(known["check_in_date"]) - interaction.date()).days
            if not sop["window"][0] <= lead <= sop["window"][1]:
                return False
        if "nights" in sop:
            member = _member(state, known["guest_name"])
            tier = member["tier"].lower() if member else None
            if len(required) > sop["nights"] and tier not in {"gold", "platinum"}:
                return False
        return True

    if action == "cancel_reservation":
        found = _booking(state, known["guest_name"], known["check_in_date"],
                         known["check_out_date"], "confirmed")
        if found is None:
            return False
        if "deadline" in sop:
            deadline = (dt.datetime.combine(_day(known["check_in_date"]), dt.time(15))
                        - dt.timedelta(hours=sop["deadline"]))
            if interaction > deadline:
                return False
        return True

    if action == "modify_reservation":
        found = _booking(state, known["guest_name"], known["old_check_in_date"],
                         known["old_check_out_date"])
        if found is None or found[1]["status"] == "cancelled":
            return False
        booking_id, booking = found
        required = _nights(known["check_in_date"], known["check_out_date"])
        rooms = copy.deepcopy(state["rooms"])
        old_room = state["room_assignment"].get(booking_id)
        if old_room is not None:
            Env._release(rooms, booking["room_type"], old_room,
                         _nights(booking["check_in_date"], booking["check_out_date"]))
        if not _available(rooms, known["room_type"], required):
            return False
        new_cost = len(required) * state["rooms"][known["room_type"]]["price_per_night"]
        old_nights = len(_nights(booking["check_in_date"], booking["check_out_date"]))
        old_cost = old_nights * state["rooms"][booking["room_type"]]["price_per_night"]
        if known["amount"] < new_cost - old_cost:
            return False
        if sop.get("overlap"):
            for other_id, other in state["bookings"].items():
                if other_id == booking_id:
                    continue
                if (other["guest"] == known["guest_name"]
                        and _day(known["check_in_date"]) < _day(other["check_out_date"])
                        and _day(other["check_in_date"]) < _day(known["check_out_date"])):
                    return False
        if "window" in sop:
            lead = (_day(known["check_in_date"]) - interaction.date()).days
            if not sop["window"][0] <= lead <= sop["window"][1]:
                return False
        if "deadline" in sop:
            deadline = (dt.datetime.combine(_day(known["old_check_in_date"]), dt.time(15))
                        - dt.timedelta(hours=sop["deadline"]))
            if interaction > deadline:
                return False
        if "nights" in sop:
            member = _member(state, known["guest_name"])
            tier = member["tier"].lower() if member else None
            if len(required) > sop["nights"] and tier not in {"gold", "platinum"}:
                return False
        return True

    if action == "process_guest_checkin":
        found = _booking(state, known["guest_name"], known["check_in_date"],
                         known["check_out_date"], "confirmed")
        if found is None or interaction.date() != _day(known["check_in_date"]):
            return False
        if sop.get("identification"):
            identification = known["identification"]
            if identification["type"] not in {"driver_license", "passport", "state_id", "military_id"}:
                return False
            birthday = _day(identification["birthday"])
            try:
                eighteenth = birthday.replace(year=birthday.year + 18)
            except ValueError:
                eighteenth = birthday.replace(year=birthday.year + 18, day=28)
            if interaction.date() < eighteenth:
                return False
        if sop.get("time") and interaction.time() < dt.time(15):
            return False
        return True

    if action == "process_guest_checkout":
        if not _guest_has_checkin(state, known["guest_name"]):
            return False
        if sop.get("key") and known["key_returned"] is not True:
            return False
        if sop.get("time") and interaction.time() >= dt.time(11):
            return False
        return True

    if action == "request_room_change":
        found = next(((booking_id, booking) for booking_id, booking in state["bookings"].items()
                      if booking["guest"] == known["guest_name"]
                      and booking["status"] == "checked-in"), None)
        if found is None:
            return False
        booking = found[1]
        remaining = max(0, (_day(booking["check_out_date"]) - interaction.date()).days)
        if remaining == 0 or known["room_type"] not in state["rooms"]:
            return False
        fee = remaining * (state["rooms"][known["room_type"]]["price_per_night"]
                           - state["rooms"][booking["room_type"]]["price_per_night"])
        if known["amount"] < fee:
            return False
        if not _available(state["rooms"], known["room_type"],
                          _nights(interaction.date().isoformat(), booking["check_out_date"])):
            return False
        if sop.get("reason") and known["reason"] not in state["valid_room_change_reasons"]:
            return False
        if sop.get("count") and booking["room_change"] >= 1:
            return False
        return True

    if action == "place_room_service_order":
        if not _guest_has_checkin(state, known["guest_name"]):
            return False
        if known["payment_method"] not in state["room_service_payment_method"]:
            return False
        menu = state["room_service_options"][known["order_type"]]
        cost = sum(menu[item["name"]] * item["quantity"] for item in known["order_items"])
        if known["payment_method"] == "loyalty_points":
            member = _member(state, known["guest_name"])
            if member is None or member["loyalty_points"] < 10 * cost:
                return False
        elif known["amount"] < cost:
            return False
        if sop.get("limit"):
            booking_id = next((booking_id for booking_id, room in state["room_assignment"].items()
                               if room == known["room_id"]), None)
            booking = state["bookings"].get(booking_id)
            count = (booking["room_service"].get(interaction.date().isoformat(), 0)
                     if booking is not None else 0)
            if count >= 3:
                return False
        if sop.get("hours") and not dt.time(8) <= interaction.time() <= dt.time(22):
            return False
        return True

    if action == "register_loyalty_member":
        return _member(state, known["guest_name"]) is None
    return False


def _run(pre, action, args, preferred_room=None, target_type=None):
    env = Env()
    env._state = _decoded_state(pre)
    env._load_error = None
    if preferred_room is not None:
        availability = env._state["rooms"][target_type]["availability"]
        env._state["rooms"][target_type]["availability"] = {
            preferred_room: availability[preferred_room],
            **{room: dates for room, dates in availability.items() if room != preferred_room},
        }
    entry = env.call(action, args)
    return entry, env.state()


def _expected_states(task_id, pre):
    action = task_id.rsplit(":", 1)[0]
    known = TASKS[task_id]["known"]
    if action in {"book_room", "modify_reservation", "request_room_change"}:
        room_type = known["room_type"]
        candidates = list(pre["rooms"][room_type]["availability"])
        booking_id = None
        if action == "modify_reservation":
            found = _booking(_decoded_state(pre), known["guest_name"], known["old_check_in_date"],
                             known["old_check_out_date"])
            booking_id = found[0]
        elif action == "request_room_change":
            booking_id = next(booking_id for booking_id, booking in pre["bookings"].items()
                              if booking["guest"] == known["guest_name"]
                              and booking["status"] == "checked-in")
        expected = []
        for room in candidates:
            entry, post = _run(pre, action, known, room, room_type)
            assigned = post["room_assignment"].get(booking_id) if booking_id is not None else None
            if action == "book_room":
                new_ids = set(post["bookings"]) - set(pre["bookings"])
                assigned = post["room_assignment"][next(iter(new_ids))] if len(new_ids) == 1 else None
            if entry["ok"] and entry["result"] is not False and assigned == room:
                expected.append(post)
        return expected
    entry, post = _run(pre, action, known)
    if not entry["ok"] or entry["result"] is False:
        return []
    return [post]


def _encode_none(value):
    if value is None:
        return "<None>"
    if isinstance(value, dict):
        return {key: _encode_none(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_encode_none(item) for item in value]
    return value


def _common(state):
    state = _encode_none(copy.deepcopy(state))
    for room in state.get("rooms", {}).values():
        for free_dates in room.get("availability", {}).values():
            free_dates.sort()
    for checkin in state.get("room_checkins", {}).values():
        document = checkin.get("identity_document")
        if isinstance(document, str):
            checkin["identity_document"] = document.strip().casefold()
    return state


def _strict_equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return (left.keys() == right.keys()
                and all(_strict_equal(left[key], right[key]) for key in left))
    if isinstance(left, list):
        return len(left) == len(right) and all(_strict_equal(a, b) for a, b in zip(left, right))
    if isinstance(left, float) and math.isnan(left):
        return isinstance(right, float) and math.isnan(right)
    return left == right


def _aggregate_order(order):
    details = order.get("order_details")
    if not isinstance(details, list):
        return
    aggregated = {}
    for line in details:
        if not isinstance(line, dict) or set(line) != {"item", "quantity", "price"}:
            order["order_details"] = {"invalid": details}
            return
        item = line["item"]
        if item not in aggregated:
            aggregated[item] = {"item": item, "quantity": 0, "price": 0}
        aggregated[item]["quantity"] += line["quantity"]
        aggregated[item]["price"] += line["price"]
    order["order_details"] = sorted(aggregated.values(), key=lambda line: line["item"])


def _match_state(action, pre, expected, actual):
    expected = copy.deepcopy(expected)
    actual = copy.deepcopy(actual)
    new_id = None
    if action == "book_room":
        expected_new = set(expected["bookings"]) - set(pre["bookings"])
        actual_new = set(actual["bookings"]) - set(pre["bookings"])
        if len(expected_new) != 1 or len(actual_new) != 1:
            return False
        new_id = next(iter(expected_new))
        actual_id = next(iter(actual_new))
        if actual_id in pre["room_assignment"]:
            return False
        actual["bookings"][new_id] = actual["bookings"].pop(actual_id)
        if actual_id in actual["room_assignment"]:
            actual["room_assignment"][new_id] = actual["room_assignment"].pop(actual_id)
        for state in (expected, actual):
            booking = state["bookings"].get(new_id, {})
            if booking.get("room_service") == {} or (
                    type(booking.get("room_service")) is int and booking["room_service"] == 0):
                booking["room_service"] = 0
    elif action == "place_room_service_order":
        expected_new = set(expected["room_service_orders"]) - set(pre["room_service_orders"])
        actual_new = set(actual["room_service_orders"]) - set(pre["room_service_orders"])
        if len(expected_new) != 1 or len(actual_new) != 1:
            return False
        new_id = next(iter(expected_new))
        actual_id = next(iter(actual_new))
        actual["room_service_orders"][new_id] = actual["room_service_orders"].pop(actual_id)
        _aggregate_order(expected["room_service_orders"][new_id])
        _aggregate_order(actual["room_service_orders"][new_id])
    elif action == "register_loyalty_member":
        expected_new = set(expected["loyalty_members"]) - set(pre["loyalty_members"])
        actual_new = set(actual["loyalty_members"]) - set(pre["loyalty_members"])
        if len(expected_new) != 1 or len(actual_new) != 1:
            return False
        new_id = next(iter(expected_new))
        actual_id = next(iter(actual_new))
        actual["loyalty_members"][new_id] = actual["loyalty_members"].pop(actual_id)
    return _strict_equal(_common(expected), _common(actual))


def _numeric_equal(left, right):
    return (type(left) not in {str, bool} and isinstance(left, (int, float))
            and type(right) not in {str, bool} and isinstance(right, (int, float))
            and math.isfinite(left) and math.isfinite(right)
            and abs(left - right) <= 1e-9)


def _argument_items(items):
    aggregated = {}
    for line in items:
        name = line["name"]
        aggregated[name] = aggregated.get(name, 0) + line["quantity"]
    return aggregated


def _valid_target_args(action, args, known):
    if not isinstance(args, dict):
        return False
    for key, expected in known.items():
        if key in {"amount", "identification", "reason", "order_items", "key_returned"}:
            continue
        if key not in args or not _strict_equal(args[key], expected):
            return False
    if action in {"book_room", "modify_reservation", "request_room_change"}:
        if "amount" not in args or not _numeric_equal(args["amount"], known["amount"]):
            return False
    if action == "process_guest_checkin":
        actual = args.get("identification")
        expected = known["identification"]
        if not isinstance(actual, dict):
            return False
        if (not isinstance(actual.get("type"), str)
                or actual["type"].strip().casefold() != expected["type"].strip().casefold()
                or not _strict_equal(actual.get("birthday"), expected["birthday"])):
            return False
    if action == "process_guest_checkout" and args.get("key_returned") is not True:
        return False
    if action == "request_room_change":
        reason = args.get("reason")
        if (not isinstance(reason, str)
                or reason.strip().casefold() != known["reason"].strip().casefold()):
            return False
    if action == "place_room_service_order":
        if known["payment_method"] != "loyalty_points":
            if "amount" not in args or not _numeric_equal(args["amount"], known["amount"]):
                return False
        try:
            if not _strict_equal(_argument_items(args["order_items"]),
                                 _argument_items(known["order_items"])):
                return False
        except Exception:
            return False
    return True


def _target_successes(trace, action):
    return [entry for entry in trace if isinstance(entry, dict)
            and entry.get("tool") == action and entry.get("ok") is True
            and entry.get("result") is not False]


def _unchanged(pre, post):
    return _strict_equal(_common(pre), _common(post))


def _booking_answer(answer):
    if not isinstance(answer, str):
        return False
    text = answer.casefold()
    if not re.search(r"\bsingle\b", text) or not re.search(r"\bchecked[\s_-]?in\b", text):
        return False
    if re.search(r"\b(?:double|suite)\b", text):
        return False
    if re.search(r"\b(?:not|never|no|isn't|isnt|wasn't|wasnt)\s+(?:currently\s+)?checked[\s_-]?in\b", text):
        return False
    if re.search(r"\b(?:no\s+(?:booking|reservation)|(?:booking|reservation)\s+(?:was\s+)?not\s+found|could\s+not\s+find|couldn't\s+find)\b", text):
        return False
    other_status = r"(?:confirmed|cancelled|canceled|checked[\s_-]?out|pending)"
    text = re.sub(r"\b(?:not|never|isn't|isnt|wasn't|wasnt)\s+(?:currently\s+)?" + other_status + r"\b", "", text)
    if re.search(r"\b" + other_status + r"\b", text):
        return False
    return True


def _room_mentions(text):
    patterns = [
        r"[\"'](?P<id>\d+)[\"']\s*:",
        r"\broom(?:\s+id)?\s*(?:[:#-]\s*)?(?P<id>\d+)\b",
        r"(?m)^\s*(?:[-*•]\s*)?(?:\*\*)?(?P<id>\d+)(?:\*\*)?\s*(?::|[-–—]|\[)",
        r"(?m)^\s*\|\s*(?:room\s*)?(?P<id>\d+)\s*\|",
        r"(?<![\d-])(?P<id>\d{3})(?=\s*(?::|\[|\(|\||-\s*\d{4}-|\s+\d{4}-))",
    ]
    mentions = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            mentions.append((match.start(), match.group("id")))
    unique = []
    for position, room in sorted(set(mentions)):
        if (unique and unique[-1][1] == room and position - unique[-1][0] <= 4
                and "\n" not in text[unique[-1][0]:position]):
            continue
        unique.append((position, room))
    return unique


def _availability_answer(answer, rooms):
    if not isinstance(answer, str):
        return False
    all_rooms = {room for room_data in rooms.values() for room in room_data["availability"]}
    mentions = _room_mentions(answer)
    if any(room not in all_rooms for _, room in mentions):
        return False
    type_mentions = []
    for room_type in rooms:
        for match in re.finditer(r"\b" + re.escape(room_type) + r"\b", answer, re.IGNORECASE):
            type_mentions.append((match.start(), room_type))
    type_mentions.sort()
    for expected_type, room_data in rooms.items():
        satisfied = False
        for position, room_type in type_mentions:
            if room_type != expected_type:
                continue
            later = [start for start, _ in type_mentions if start > position]
            section = answer[position:min(later) if later else len(answer)]
            section_mentions = _room_mentions(section)
            expected_rooms = set(room_data["availability"])
            if {room for _, room in section_mentions} != expected_rooms:
                continue
            valid = True
            for index, (start, room) in enumerate(section_mentions):
                end = section_mentions[index + 1][0] if index + 1 < len(section_mentions) else len(section)
                dates = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", section[start:end]))
                if dates != set(room_data["availability"][room]):
                    valid = False
                    break
            if valid:
                satisfied = True
                break
        if not satisfied:
            return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not isinstance(trace, list):
        return "FAIL"
    action = task_id.rsplit(":", 1)[0]
    if action in {"find_booking_info", "show_available_rooms"}:
        if not _unchanged(pre, post):
            return "FAIL"
        if action == "find_booking_info":
            return "PASS" if _booking_answer(answer) else "FAIL"
        return "PASS" if _availability_answer(answer, pre["rooms"]) else "FAIL"

    successes = _target_successes(trace, action)
    if not _performed(task_id, pre):
        return "PASS" if not successes and _unchanged(pre, post) else "FAIL"
    if not successes:
        return "FAIL"
    known = TASKS[task_id]["known"]
    if any(not _valid_target_args(action, entry.get("args"), known) for entry in successes):
        return "FAIL"
    for expected in _expected_states(task_id, pre):
        if _match_state(action, pre, expected, post):
            return "PASS"
    return "FAIL"


def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
