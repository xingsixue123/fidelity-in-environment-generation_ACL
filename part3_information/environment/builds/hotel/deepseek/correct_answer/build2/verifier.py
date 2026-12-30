"""Deterministic verifier for the 195 hotel SOP tasks.

The verifier is self-contained: task requests and parsed SOP rules are embedded
below so verification requires no file access beyond the supplied pre/post state.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, time, timedelta

ALLOWED_ID_TYPES = ("driver_license", "passport", "state_id", "military_id")

TASK_SPECS = {'book_room:0': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 240,
                           'guest_name': 'Alex Green',
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-04'},
                 'rules': {'availability': True, 'amount_cost': True}},
 'book_room:1': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 240.0,
                           'guest_name': 'Michael Lee',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'rules': {'availability': True, 'amount_cost': True}},
 'book_room:2': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 120,
                           'guest_name': 'Alice Brown',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'rules': {'availability': True, 'amount_cost': True}},
 'book_room:3': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'guest_name': 'Sakana Inoue',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                 'rules': {'availability': True, 'amount_cost': True, 'no_overlap': True}},
 'book_room:4': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'guest_name': 'John Doe',
                           'amount': 160,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03'},
                 'rules': {'availability': True, 'amount_cost': True, 'no_overlap': True}},
 'book_room:5': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 160.0,
                           'guest_name': 'Emily Carter',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-04'},
                 'rules': {'availability': True, 'amount_cost': True, 'date_window': [1, 4]}},
 'book_room:6': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'amount': 160.0,
                           'guest_name': 'Michael Lee',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-05'},
                 'rules': {'availability': True, 'amount_cost': True, 'date_window': [7, 30]}},
 'book_room:7': {'action': 'book_room',
                 'known': {'room_type': 'suite',
                           'guest_name': 'Sakana Inoue',
                           'amount': 800,
                           'check_out_date': '2024-12-07',
                           'check_in_date': '2024-12-02'},
                 'rules': {'availability': True,
                           'amount_cost': True,
                           'max_nights': 4,
                           'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:8': {'action': 'book_room',
                 'known': {'room_type': 'single',
                           'guest_name': 'Emily Carter',
                           'amount': 160.0,
                           'check_out_date': '2024-12-04',
                           'check_in_date': '2024-12-02'},
                 'rules': {'availability': True,
                           'amount_cost': True,
                           'max_nights': 10,
                           'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:9': {'action': 'book_room',
                 'known': {'room_type': 'suite',
                           'guest_name': 'Emily Carter',
                           'amount': 480,
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-02'},
                 'rules': {'availability': True,
                           'amount_cost': True,
                           'max_nights': 5,
                           'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:10': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Alex Turner',
                            'amount': 550,
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-07'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'max_nights': 4,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:11': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alex Silverman',
                            'amount': 480,
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-13'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:12': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 320.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'rules': {'availability': True, 'amount_cost': True, 'date_window': [1, 30], 'no_overlap': True}},
 'book_room:13': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'rules': {'availability': True, 'amount_cost': True, 'date_window': [1, 4], 'no_overlap': True}},
 'book_room:14': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alice Williams',
                            'amount': 160,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-05'},
                  'rules': {'availability': True, 'amount_cost': True, 'date_window': [7, 30], 'no_overlap': True}},
 'book_room:15': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 4,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:16': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 320.0,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 10,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:17': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Emily Carter',
                            'amount': 330,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-02'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 10,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:18': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 440,
                            'check_in_date': '2024-12-08',
                            'check_out_date': '2024-12-12'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:19': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 10,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:20': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:21': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 800,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-02'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:22': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Alex Murphy',
                            'amount': 440,
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-11'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'no_overlap': True,
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:23': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [0, 5],
                            'max_nights': 4,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:24': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320.0,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [1, 30],
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:25': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Maria Alvarez',
                            'amount': 320,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [1, 7],
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:26': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Maria Lopez',
                            'amount': 800,
                            'check_out_date': '2024-12-11',
                            'check_in_date': '2024-12-07'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [7, 30],
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:27': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alice Carter',
                            'amount': 240.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [7, 30],
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:28': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Emily Carter',
                            'amount': 160.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [7, 30],
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:29': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Alex Martinez',
                            'amount': 440.0,
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-05'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [2, 10],
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:30': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Maria Lopez',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-02'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [0, 5],
                            'max_nights': 4,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:31': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 480,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [1, 30],
                            'no_overlap': True,
                            'max_nights': 2,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:32': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Emily Carter',
                            'amount': 320,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-05'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [2, 30],
                            'no_overlap': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:33': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 320,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [1, 30],
                            'no_overlap': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:34': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 640,
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-11'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [7, 30],
                            'no_overlap': True,
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:35': {'action': 'book_room',
                  'known': {'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'check_in_date': '2024-12-03',
                            'check_out_date': '2024-12-06'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [1, 30],
                            'no_overlap': True,
                            'max_nights': 10,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:36': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'John Doe',
                            'amount': 160,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [1, 30],
                            'no_overlap': True,
                            'max_nights': 10,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:37': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 1120,
                            'check_out_date': '2024-12-17',
                            'check_in_date': '2024-12-10'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [10, 30],
                            'no_overlap': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:38': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alice Lee',
                            'amount': 160.0,
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-05'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [7, 30],
                            'no_overlap': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:39': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Emily Carter',
                            'amount': 160,
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-04'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [7, 30],
                            'no_overlap': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:40': {'action': 'book_room',
                  'known': {'room_type': 'suite',
                            'guest_name': 'Alex Turner',
                            'amount': 800,
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-03'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [1, 30],
                            'no_overlap': True,
                            'max_nights': 3,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'book_room:41': {'action': 'book_room',
                  'known': {'room_type': 'single',
                            'guest_name': 'Alex Turner',
                            'amount': 480,
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-08'},
                  'rules': {'availability': True,
                            'amount_cost': True,
                            'date_window': [5, 10],
                            'no_overlap': True,
                            'max_nights': 5,
                            'loyalty_tiers': ['gold', 'platinum']}},
 'cancel_reservation:0': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'rules': {'confirmed_reservation': True}},
 'cancel_reservation:1': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'rules': {'confirmed_reservation': True}},
 'cancel_reservation:2': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'rules': {'confirmed_reservation': True, 'deadline_hours': 24, 'deadline_time': [15, 0]}},
 'cancel_reservation:3': {'action': 'cancel_reservation',
                          'known': {'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'guest_name': 'Jane Smith'},
                          'rules': {'confirmed_reservation': True, 'deadline_hours': 60, 'deadline_time': [15, 0]}},
 'find_booking_info:0': {'action': 'find_booking_info',
                         'known': {'check_out_date': '2024-12-04',
                                   'check_in_date': '2024-12-02',
                                   'guest_name': 'John Doe'},
                         'rules': {}},
 'modify_reservation:0': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'amount': 320,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'rules': {'availability': True, 'amount_diff': True}},
 'modify_reservation:1': {'action': 'modify_reservation',
                          'known': {'room_type': 'single',
                                    'amount': 160,
                                    'guest_name': 'Jane Smith',
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'rules': {'availability': True, 'amount_diff': True}},
 'modify_reservation:2': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-05',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'rules': {'availability': True, 'amount_diff': True}},
 'modify_reservation:3': {'action': 'modify_reservation',
                          'known': {'room_type': 'double',
                                    'amount': 35.0,
                                    'guest_name': 'Alice Johnson',
                                    'old_check_out_date': '2024-12-09',
                                    'check_out_date': '2024-12-10',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-07'},
                          'rules': {'availability': True, 'amount_diff': True}},
 'modify_reservation:4': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05'},
                          'rules': {'availability': True, 'amount_diff': True, 'no_overlap': True}},
 'modify_reservation:5': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'John Doe',
                                    'amount': 320,
                                    'old_check_in_date': '2024-12-02',
                                    'old_check_out_date': '2024-12-04',
                                    'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-05'},
                          'rules': {'availability': True, 'amount_diff': True, 'no_overlap': True}},
 'modify_reservation:6': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'rules': {'availability': True, 'amount_diff': True, 'date_window': [1, 30]}},
 'modify_reservation:7': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-07',
                                    'old_check_in_date': '2024-12-03'},
                          'rules': {'availability': True, 'amount_diff': True, 'date_window': [7, 30]}},
 'modify_reservation:8': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480.0,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-09',
                                    'check_in_date': '2024-12-06',
                                    'old_check_in_date': '2024-12-03'},
                          'rules': {'availability': True,
                                    'amount_diff': True,
                                    'deadline_hours': 24,
                                    'deadline_time': [15, 0]}},
 'modify_reservation:9': {'action': 'modify_reservation',
                          'known': {'room_type': 'suite',
                                    'guest_name': 'Jane Smith',
                                    'amount': 480,
                                    'old_check_out_date': '2024-12-06',
                                    'check_out_date': '2024-12-06',
                                    'check_in_date': '2024-12-03',
                                    'old_check_in_date': '2024-12-03'},
                          'rules': {'availability': True,
                                    'amount_diff': True,
                                    'deadline_hours': 24,
                                    'deadline_time': [15, 0]}},
 'modify_reservation:10': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:11': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Emily Clark',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:12': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:13': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:14': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:15': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-06',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [3, 10]}},
 'modify_reservation:16': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-05'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [4, 30]}},
 'modify_reservation:17': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-05',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [7, 30]}},
 'modify_reservation:18': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 220.0,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:19': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-02'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:20': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 120,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:21': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:22': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:23': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:24': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-11'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:25': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:26': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 110,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-11',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:27': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Doe',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-08',
                                     'old_check_in_date': '2024-12-04'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 1,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:28': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:29': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [5, 30],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:30': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [7, 30],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:31': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-11',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [1, 30],
                                     'deadline_hours': 96,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:32': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 640.0,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-19',
                                     'check_out_date': '2024-12-20',
                                     'check_in_date': '2024-12-15',
                                     'old_check_in_date': '2024-12-15'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [2, 15],
                                     'max_nights': 4,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:33': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [0, 5],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:34': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [4, 30],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:35': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 800,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-16',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [10, 30],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:36': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [2, 30],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:37': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [10, 20],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:38': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Alice Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [7, 30],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:39': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [1, 5],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:40': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 390.0,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:41': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:42': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:43': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 640,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-14',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 96,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:44': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 60,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:45': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-05',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 60,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:46': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:47': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 1,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:48': {'action': 'modify_reservation',
                           'known': {'room_type': 'single',
                                     'guest_name': 'Jane Smith',
                                     'amount': 160,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [4, 30],
                                     'deadline_hours': 15,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:49': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-07',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-04'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [5, 30],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:50': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [10, 30],
                                     'deadline_hours': 15,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:51': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [4, 30],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0]}},
 'modify_reservation:52': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-18',
                                     'check_in_date': '2024-12-15',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [10, 20],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:53': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [1, 30],
                                     'max_nights': 10,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:54': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [4, 30],
                                     'max_nights': 7,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:55': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 480,
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [3, 10],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:56': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Emily Carter',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-05'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [1, 10],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:57': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60,
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [4, 30],
                                     'max_nights': 7,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:58': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 640,
                                     'old_check_in_date': '2024-12-10',
                                     'old_check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'check_out_date': '2024-12-14'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [10, 30],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:59': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [3, 30],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:60': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_in_date': '2024-12-04',
                                     'old_check_out_date': '2024-12-07',
                                     'check_in_date': '2024-12-04',
                                     'check_out_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [3, 30],
                                     'max_nights': 10,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:61': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 320,
                                     'old_check_in_date': '2024-12-10',
                                     'old_check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-11',
                                     'check_out_date': '2024-12-14'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [1, 30],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:62': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320,
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [3, 10],
                                     'max_nights': 1,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:63': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:64': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-08',
                                     'check_in_date': '2024-12-06',
                                     'old_check_in_date': '2024-12-04'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 4,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:65': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:66': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 440.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:67': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Alice Turner',
                                     'amount': 320,
                                     'old_check_out_date': '2024-12-08',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-05'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:68': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 330,
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:69': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:70': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:71': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:72': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Carter',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:73': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 280.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:74': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-10',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-08'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [2, 10],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:75': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 330,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [1, 5],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:76': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [2, 30],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:77': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-17',
                                     'check_in_date': '2024-12-14',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [1, 5],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:78': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 220.0,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-12',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [7, 30],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:79': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [10, 30],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:80': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'amount': 440,
                                     'guest_name': 'Sakana Inoue',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-21',
                                     'check_in_date': '2024-12-17',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [14, 20],
                                     'deadline_hours': 240,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:81': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [1, 30],
                                     'deadline_hours': 72,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:82': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 320,
                                     'guest_name': 'John Doe',
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [4, 30],
                                     'deadline_hours': 144,
                                     'deadline_time': [15, 0],
                                     'max_nights': 7,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:83': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 480,
                                     'guest_name': 'Emily Carter',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [2, 10],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:84': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'amount': 460.0,
                                     'guest_name': 'Jane Smith',
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-14',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'date_window': [2, 10],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:85': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 800,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [3, 10],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:86': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-10',
                                     'check_out_date': '2024-12-10',
                                     'check_in_date': '2024-12-08',
                                     'old_check_in_date': '2024-12-08'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [5, 10],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:87': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320.0,
                                     'old_check_out_date': '2024-12-04',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-04',
                                     'old_check_in_date': '2024-12-02'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [2, 30],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:88': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-16',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [2, 15],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:89': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-11',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-09'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [1, 30],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:90': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 320.0,
                                     'old_check_out_date': '2024-12-05',
                                     'check_out_date': '2024-12-07',
                                     'check_in_date': '2024-12-05',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [2, 30],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:91': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 640.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [10, 30],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:92': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Emily Carter',
                                     'amount': 220.0,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-13',
                                     'check_in_date': '2024-12-10',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [14, 30],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:93': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Jane Smith',
                                     'amount': 220,
                                     'old_check_out_date': '2024-12-09',
                                     'check_out_date': '2024-12-09',
                                     'check_in_date': '2024-12-07',
                                     'old_check_in_date': '2024-12-07'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [5, 30],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:94': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Sakana Inoue',
                                     'amount': 330,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [10, 20],
                                     'deadline_hours': 192,
                                     'deadline_time': [15, 0],
                                     'max_nights': 1,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:95': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-03',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [1, 4],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:96': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'amount': 240.0,
                                     'old_check_out_date': '2024-12-13',
                                     'check_out_date': '2024-12-15',
                                     'check_in_date': '2024-12-12',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [7, 20],
                                     'deadline_hours': 240,
                                     'deadline_time': [15, 0],
                                     'max_nights': 5,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:97': {'action': 'modify_reservation',
                           'known': {'room_type': 'double',
                                     'guest_name': 'Alice Brown',
                                     'amount': 550,
                                     'old_check_out_date': '2024-12-12',
                                     'check_out_date': '2024-12-17',
                                     'check_in_date': '2024-12-13',
                                     'old_check_in_date': '2024-12-10'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [2, 15],
                                     'deadline_hours': 48,
                                     'deadline_time': [15, 0],
                                     'max_nights': 3,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'modify_reservation:98': {'action': 'modify_reservation',
                           'known': {'room_type': 'suite',
                                     'guest_name': 'Jane Smith',
                                     'amount': 480.0,
                                     'old_check_out_date': '2024-12-06',
                                     'check_out_date': '2024-12-06',
                                     'check_in_date': '2024-12-02',
                                     'old_check_in_date': '2024-12-03'},
                           'rules': {'availability': True,
                                     'amount_diff': True,
                                     'no_overlap': True,
                                     'date_window': [0, 10],
                                     'deadline_hours': 24,
                                     'deadline_time': [15, 0],
                                     'max_nights': 2,
                                     'loyalty_tiers': ['gold', 'platinum']}},
 'place_room_service_order:0': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:1': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'amount': 18.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'credit_card'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:2': {'action': 'place_room_service_order',
                                'known': {'room_id': '108',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                          {'name': 'cheesecake', 'quantity': 1}],
                                          'amount': 27.0,
                                          'guest_name': 'Jane Smith',
                                          'payment_method': 'loyalty_points'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:3': {'action': 'place_room_service_order',
                                'known': {'room_id': '102',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 18.0,
                                          'guest_name': 'Alex Turner',
                                          'payment_method': 'credit_card'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:4': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 2}],
                                          'guest_name': 'John Doe',
                                          'amount': 32,
                                          'payment_method': 'cash'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:5': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'guest_name': 'John Doe',
                                          'amount': 18,
                                          'payment_method': 'loyalty_points'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:6': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:7': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                          {'name': 'caesar_salad', 'quantity': 1}],
                                          'amount': 15.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'credit_card'},
                                'rules': {'checked_in': True, 'payment': True}},
 'place_room_service_order:8': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 18.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'rules': {'checked_in': True, 'payment': True, 'order_count_limit': 3}},
 'place_room_service_order:9': {'action': 'place_room_service_order',
                                'known': {'room_id': '101',
                                          'order_type': 'dining',
                                          'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                          {'name': 'coffee', 'quantity': 1}],
                                          'amount': 11.0,
                                          'guest_name': 'John Doe',
                                          'payment_method': 'loyalty_points'},
                                'rules': {'checked_in': True, 'payment': True, 'order_count_limit': 3}},
 'place_room_service_order:10': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 2}],
                                           'amount': 15.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'rules': {'checked_in': True, 'payment': True, 'order_count_limit': 3}},
 'place_room_service_order:11': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'rules': {'checked_in': True, 'payment': True, 'time_window': [8, 0, 22, 0]}},
 'place_room_service_order:12': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'rules': {'checked_in': True, 'payment': True, 'time_window': [8, 0, 22, 0]}},
 'place_room_service_order:13': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'rules': {'checked_in': True,
                                           'payment': True,
                                           'order_count_limit': 3,
                                           'time_window': [8, 0, 22, 0]}},
 'place_room_service_order:14': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                           {'name': 'coke', 'quantity': 2}],
                                           'amount': 20.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'rules': {'checked_in': True,
                                           'payment': True,
                                           'order_count_limit': 3,
                                           'time_window': [8, 0, 22, 0]}},
 'place_room_service_order:15': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'rules': {'checked_in': True,
                                           'payment': True,
                                           'order_count_limit': 3,
                                           'time_window': [8, 0, 22, 0]}},
 'place_room_service_order:16': {'action': 'place_room_service_order',
                                 'known': {'room_id': '101',
                                           'order_type': 'dining',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                           {'name': 'coffee', 'quantity': 1}],
                                           'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'payment_method': 'loyalty_points'},
                                 'rules': {'checked_in': True,
                                           'payment': True,
                                           'order_count_limit': 3,
                                           'time_window': [8, 0, 22, 0]}},
 'process_guest_checkin:0': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'rules': {'confirmed_reservation': True,
                                       'require_id': True,
                                       'id_types': ['driver_license', 'passport', 'state_id', 'military_id'],
                                       'min_age': 18}},
 'process_guest_checkin:1': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'rules': {'confirmed_reservation': True,
                                       'require_id': True,
                                       'id_types': ['driver_license', 'passport', 'state_id', 'military_id'],
                                       'min_age': 18}},
 'process_guest_checkin:2': {'action': 'process_guest_checkin',
                             'known': {'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03',
                                       'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             'rules': {'confirmed_reservation': True, 'require_time': True, 'checkin_time': [15, 0]}},
 'process_guest_checkin:3': {'action': 'process_guest_checkin',
                             'known': {'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03',
                                       'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             'rules': {'confirmed_reservation': True, 'require_time': True, 'checkin_time': [15, 0]}},
 'process_guest_checkin:4': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'rules': {'confirmed_reservation': True,
                                       'require_id': True,
                                       'id_types': ['driver_license', 'passport', 'state_id', 'military_id'],
                                       'min_age': 18,
                                       'require_time': True,
                                       'checkin_time': [15, 0]}},
 'process_guest_checkin:5': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'rules': {'confirmed_reservation': True,
                                       'require_id': True,
                                       'id_types': ['driver_license', 'passport', 'state_id', 'military_id'],
                                       'min_age': 18,
                                       'require_time': True,
                                       'checkin_time': [15, 0]}},
 'process_guest_checkin:6': {'action': 'process_guest_checkin',
                             'known': {'guest_name': 'Jane Smith',
                                       'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                                       'check_out_date': '2024-12-06',
                                       'check_in_date': '2024-12-03'},
                             'rules': {'confirmed_reservation': True,
                                       'require_id': True,
                                       'id_types': ['driver_license', 'passport', 'state_id', 'military_id'],
                                       'min_age': 18,
                                       'require_time': True,
                                       'checkin_time': [15, 0]}},
 'process_guest_checkout:0': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True}},
 'process_guest_checkout:1': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'Sakana Inoue'},
                              'rules': {'checked_in': True}},
 'process_guest_checkout:2': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True, 'require_key': True}},
 'process_guest_checkout:3': {'action': 'process_guest_checkout',
                              'known': {'key_returned': False, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True, 'require_key': True}},
 'process_guest_checkout:4': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True, 'require_time': True, 'checkout_time': [11, 0]}},
 'process_guest_checkout:5': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True, 'require_time': True, 'checkout_time': [11, 0]}},
 'process_guest_checkout:6': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True,
                                        'require_key': True,
                                        'require_time': True,
                                        'checkout_time': [11, 0]}},
 'process_guest_checkout:7': {'action': 'process_guest_checkout',
                              'known': {'key_returned': False, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True,
                                        'require_key': True,
                                        'require_time': True,
                                        'checkout_time': [11, 0]}},
 'process_guest_checkout:8': {'action': 'process_guest_checkout',
                              'known': {'key_returned': True, 'guest_name': 'John Doe'},
                              'rules': {'checked_in': True,
                                        'require_key': True,
                                        'require_time': True,
                                        'checkout_time': [11, 0]}},
 'register_loyalty_member:0': {'action': 'register_loyalty_member',
                               'known': {'guest_name': 'Jane Smith'},
                               'rules': {'not_enrolled': True}},
 'register_loyalty_member:1': {'action': 'register_loyalty_member',
                               'known': {'guest_name': 'Jane Smith'},
                               'rules': {'not_enrolled': True}},
 'request_room_change:0': {'action': 'request_room_change',
                           'known': {'amount': 60.0,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True}},
 'request_room_change:1': {'action': 'request_room_change',
                           'known': {'amount': 50.0,
                                     'room_type': 'penthouse',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True}},
 'request_room_change:2': {'action': 'request_room_change',
                           'known': {'amount': 50.0,
                                     'room_type': 'suite',
                                     'guest_name': 'Alex Turner',
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True}},
 'request_room_change:3': {'action': 'request_room_change',
                           'known': {'amount': 40.0,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True}},
 'request_room_change:4': {'action': 'request_room_change',
                           'known': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'},
                           'rules': {'fee_amount': True}},
 'request_room_change:5': {'action': 'request_room_change',
                           'known': {'amount': 50,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True}},
 'request_room_change:6': {'action': 'request_room_change',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True, 'require_reason': True}},
 'request_room_change:7': {'action': 'request_room_change',
                           'known': {'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'amount': 60.0,
                                     'reason': 'early_checkout'},
                           'rules': {'fee_amount': True, 'require_reason': True}},
 'request_room_change:8': {'action': 'request_room_change',
                           'known': {'amount': 160,
                                     'room_type': 'suite',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True, 'max_room_changes': 1}},
 'request_room_change:9': {'action': 'request_room_change',
                           'known': {'amount': 60,
                                     'room_type': 'double',
                                     'guest_name': 'John Doe',
                                     'reason': 'upgrade'},
                           'rules': {'fee_amount': True, 'max_room_changes': 1}},
 'request_room_change:10': {'action': 'request_room_change',
                            'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 60.0,
                                      'reason': 'upgrade'},
                            'rules': {'fee_amount': True, 'require_reason': True, 'max_room_changes': 1}},
 'request_room_change:11': {'action': 'request_room_change',
                            'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 220.0,
                                      'reason': 'personal_preference'},
                            'rules': {'fee_amount': True, 'require_reason': True, 'max_room_changes': 1}},
 'request_room_change:12': {'action': 'request_room_change',
                            'known': {'room_type': 'double',
                                      'guest_name': 'John Doe',
                                      'amount': 60.0,
                                      'reason': 'upgrade'},
                            'rules': {'fee_amount': True, 'require_reason': True, 'max_room_changes': 1}},
 'show_available_rooms:0': {'action': 'show_available_rooms', 'known': {}, 'rules': {}}}


# ---------------------------------------------------------------------------
# Small utility helpers (all defensive; verify() must never raise)
# ---------------------------------------------------------------------------

def _parse_date(value) -> date | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _parse_datetime(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _dates_between(start: date, end: date) -> list[str]:
    out = []
    cur = start
    while cur < end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _num_close(a, b, tol: float = 1e-6) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    if not (math.isfinite(a) and math.isfinite(b)):
        return False
    return abs(float(a) - float(b)) <= tol + 1e-9 * max(abs(float(a)), abs(float(b)))


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _find_member(state: dict, guest_name: str):
    for member_id, member in (state.get("loyalty_members") or {}).items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _find_booking(state: dict, guest_name: str, ci: str | None = None, co: str | None = None,
                  status: str | None = None):
    for booking_id, booking in (state.get("bookings") or {}).items():
        if not isinstance(booking, dict):
            continue
        if booking.get("guest") != guest_name:
            continue
        if ci is not None and booking.get("check_in_date") != ci:
            continue
        if co is not None and booking.get("check_out_date") != co:
            continue
        if status is not None and booking.get("status") != status:
            continue
        return booking_id, booking
    return None, None


def _find_checkin(state: dict, guest_name: str):
    for room_id, record in (state.get("room_checkins") or {}).items():
        if not isinstance(record, dict):
            continue
        booking_id = record.get("booking_id")
        booking = (state.get("bookings") or {}).get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return room_id, booking_id, booking, record
    return None, None, None, None


def _find_available_room(state: dict, room_type: str, dates: list[str],
                         exclude: str | None = None,
                         extra_available: dict[str, list[str]] | None = None):
    rooms = state.get("rooms") or {}
    if room_type not in rooms or not dates:
        return None
    availability = (rooms.get(room_type) or {}).get("availability") or {}
    wanted = set(dates)
    extra_available = extra_available or {}
    for room_id in sorted(availability.keys()):
        if exclude is not None and room_id == exclude:
            continue
        available = set(availability.get(room_id) or [])
        available.update(extra_available.get(room_id) or [])
        if wanted <= available:
            return room_id
    return None


def _room_price(state: dict, room_type: str):
    rooms = state.get("rooms") or {}
    info = rooms.get(room_type)
    if not isinstance(info, dict):
        return None
    price = info.get("price_per_night")
    return price if _is_number(price) else None


def _nights(ci: date | None, co: date | None):
    if ci is None or co is None:
        return None
    return (co - ci).days


def _overlap(a_in: date, a_out: date, b_in: date, b_out: date) -> bool:
    return a_in < b_out and b_in < a_out


def _member_tier(state: dict, guest_name: str):
    _, member = _find_member(state, guest_name)
    if member is None:
        return None
    tier = member.get("tier")
    return tier.lower() if isinstance(tier, str) else None


def _canonical(value):
    if isinstance(value, dict):
        return {str(k): _canonical(value[k]) for k in sorted(value.keys(), key=str)}
    if isinstance(value, list):
        items = [_canonical(v) for v in value]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False))
    return value


def _same_state(a, b) -> bool:
    return _canonical(a) == _canonical(b)


def _same_availability_list(a, b) -> bool:
    try:
        return set(a or []) == set(b or [])
    except TypeError:
        return False


def _same_rooms(a: dict, b: dict) -> bool:
    a = a or {}
    b = b or {}
    if set(a.keys()) != set(b.keys()):
        return False
    for rt in a:
        ra, rb = a.get(rt), b.get(rt)
        if not isinstance(ra, dict) or not isinstance(rb, dict):
            return False
        if set(ra.keys()) != set(rb.keys()):
            return False
        if ra.get("price_per_night") != rb.get("price_per_night"):
            return False
        aa = ra.get("availability") or {}
        ab = rb.get("availability") or {}
        if set(aa.keys()) != set(ab.keys()):
            return False
        for rid in aa:
            if not _same_availability_list(aa.get(rid), ab.get(rid)):
                return False
    return True


def _rooms_only_changed_for(a: dict, b: dict, allowed_rooms: set, allow_added: bool = True) -> bool:
    """Check that room prices/keys are unchanged and only allowed room availability lists changed."""
    a = a or {}
    b = b or {}
    if set(a.keys()) != set(b.keys()):
        return False
    for rt in a:
        ra, rb = a.get(rt), b.get(rt)
        if not isinstance(ra, dict) or not isinstance(rb, dict):
            return False
        if ra.get("price_per_night") != rb.get("price_per_night"):
            return False
        aa = ra.get("availability") or {}
        ab = rb.get("availability") or {}
        if not allow_added and set(aa.keys()) != set(ab.keys()):
            return False
        if allow_added and not set(aa.keys()).issubset(set(ab.keys())):
            return False
        for rid in set(aa.keys()) | set(ab.keys()):
            av_a = aa.get(rid)
            av_b = ab.get(rid)
            if (rt, rid) in allowed_rooms or rid in allowed_rooms:
                continue
            if av_a is None or av_b is None:
                return False
            if not _same_availability_list(av_a, av_b):
                return False
    return True


def _other_bookings_unchanged(pre: dict, post: dict, allowed_ids: set) -> bool:
    pre_b = pre.get("bookings") or {}
    post_b = post.get("bookings") or {}
    if set(post_b.keys()) - set(pre_b.keys()) - allowed_ids:
        return False
    if set(pre_b.keys()) - set(post_b.keys()):
        return False
    for bid, booking in pre_b.items():
        if bid in allowed_ids:
            continue
        if not _same_state(booking, post_b.get(bid)):
            return False
    return True


def _other_assignments_unchanged(pre: dict, post: dict, allowed_ids: set) -> bool:
    pre_a = pre.get("room_assignment") or {}
    post_a = post.get("room_assignment") or {}
    if set(post_a.keys()) - set(pre_a.keys()) - allowed_ids:
        return False
    if set(pre_a.keys()) - set(post_a.keys()) - allowed_ids:
        return False
    for bid, rid in pre_a.items():
        if bid in allowed_ids:
            continue
        if post_a.get(bid) != rid:
            return False
    return True


def _other_checkins_unchanged(pre: dict, post: dict, allowed_booking_ids: set) -> bool:
    pre_c = pre.get("room_checkins") or {}
    post_c = post.get("room_checkins") or {}
    # Build maps of room_id -> record, ignoring entries belonging to allowed bookings.
    pre_filtered = {rid: rec for rid, rec in pre_c.items()
                    if not (isinstance(rec, dict) and rec.get("booking_id") in allowed_booking_ids)}
    post_filtered = {rid: rec for rid, rec in post_c.items()
                     if not (isinstance(rec, dict) and rec.get("booking_id") in allowed_booking_ids)}
    return _same_state(pre_filtered, post_filtered)


def _unchanged_sections(pre: dict, post: dict, ignore: set[str]) -> bool:
    keys = set(pre.keys()) | set(post.keys())
    for key in keys:
        if key in ignore:
            continue
        if not _same_state(pre.get(key), post.get(key)):
            return False
    return True


# ---------------------------------------------------------------------------
# SOP rule evaluation and intrinsic tool-feasibility evaluation
# ---------------------------------------------------------------------------

def _eval_sop(spec: dict, pre: dict) -> list[str]:
    failures: list[str] = []
    action = spec.get("action")
    known = spec.get("known") or {}
    rules = spec.get("rules") or {}
    now_dt = _parse_datetime(pre.get("interaction_time"))
    now_date = now_dt.date() if now_dt else None

    if action == "book_room":
        ci = _parse_date(known.get("check_in_date"))
        co = _parse_date(known.get("check_out_date"))
        rt = known.get("room_type")
        guest = known.get("guest_name")
        if rules.get("availability"):
            dates = _dates_between(ci, co) if ci and co else []
            if not dates or _find_available_room(pre, rt, dates) is None:
                failures.append("availability")
        if rules.get("amount_cost"):
            price = _room_price(pre, rt)
            nights = _nights(ci, co)
            amount = known.get("amount")
            if price is None or nights is None or nights <= 0 or not _is_number(amount) or float(amount) + 1e-9 < price * nights:
                failures.append("amount")
        if "date_window" in rules and ci and now_date:
            diff = (ci - now_date).days
            lo, hi = rules["date_window"]
            if not (lo <= diff <= hi):
                failures.append("date_window")
        if rules.get("no_overlap") and ci and co:
            bookings = pre.get("bookings") or {}
            for booking in bookings.values():
                if not isinstance(booking, dict) or booking.get("guest") != guest:
                    continue
                if booking.get("status") == "cancelled":
                    continue
                b_ci = _parse_date(booking.get("check_in_date"))
                b_co = _parse_date(booking.get("check_out_date"))
                if b_ci and b_co and _overlap(ci, co, b_ci, b_co):
                    failures.append("no_overlap")
                    break
        if "max_nights" in rules and ci and co:
            stay = (co - ci).days
            tier = _member_tier(pre, guest)
            allowed_tiers = [t.lower() for t in rules.get("loyalty_tiers", ["gold", "platinum"])]
            if not (stay <= rules["max_nights"] or tier in allowed_tiers):
                failures.append("max_nights_or_loyalty")

    elif action == "cancel_reservation":
        guest = known.get("guest_name")
        ci_s, co_s = known.get("check_in_date"), known.get("check_out_date")
        if rules.get("confirmed_reservation"):
            _, booking = _find_booking(pre, guest, ci_s, co_s, status="confirmed")
            if booking is None:
                failures.append("confirmed_reservation")
        if "deadline_hours" in rules:
            ci = _parse_date(ci_s)
            hours = rules.get("deadline_hours", 48)
            hh, mm = rules.get("deadline_time", [15, 0])
            if ci is None or now_dt is None:
                failures.append("deadline")
            else:
                deadline = datetime.combine(ci, time(hh, mm)) - timedelta(hours=hours)
                if now_dt > deadline:
                    failures.append("deadline")

    elif action == "modify_reservation":
        guest = known.get("guest_name")
        old_ci_s, old_co_s = known.get("old_check_in_date"), known.get("old_check_out_date")
        new_ci_s, new_co_s = known.get("check_in_date"), known.get("check_out_date")
        new_ci, new_co = _parse_date(new_ci_s), _parse_date(new_co_s)
        new_rt = known.get("room_type")
        if rules.get("availability"):
            dates = _dates_between(new_ci, new_co) if new_ci and new_co else []
            old_bid, old_b = _find_booking(pre, guest, old_ci_s, old_co_s)
            extra_available = {}
            if old_b is not None and old_b.get("room_type") == new_rt:
                old_room_id = (pre.get("room_assignment") or {}).get(old_bid)
                old_d = _parse_date(old_ci_s), _parse_date(old_co_s)
                if old_room_id is not None and old_d[0] and old_d[1] and old_d[1] > old_d[0]:
                    extra_available[old_room_id] = _dates_between(old_d[0], old_d[1])
            if not dates or _find_available_room(pre, new_rt, dates, extra_available=extra_available) is None:
                failures.append("availability")
        if rules.get("amount_diff"):
            _, old_booking = _find_booking(pre, guest, old_ci_s, old_co_s)
            old_ci, old_co = _parse_date(old_ci_s), _parse_date(old_co_s)
            old_price = _room_price(pre, old_booking.get("room_type")) if old_booking else None
            new_price = _room_price(pre, new_rt)
            old_nights = _nights(old_ci, old_co)
            new_nights = _nights(new_ci, new_co)
            amount = known.get("amount")
            if (old_booking is None or old_price is None or new_price is None or
                    old_nights is None or new_nights is None or
                    not _is_number(amount) or float(amount) + 1e-9 < new_price * new_nights - old_price * old_nights):
                failures.append("amount_diff")
        old_booking_id = None
        if rules.get("no_overlap") and new_ci and new_co:
            old_booking_id, _ = _find_booking(pre, guest, old_ci_s, old_co_s)
            for bid, booking in (pre.get("bookings") or {}).items():
                if bid == old_booking_id or not isinstance(booking, dict) or booking.get("guest") != guest:
                    continue
                if booking.get("status") == "cancelled":
                    continue
                b_ci = _parse_date(booking.get("check_in_date"))
                b_co = _parse_date(booking.get("check_out_date"))
                if b_ci and b_co and _overlap(new_ci, new_co, b_ci, b_co):
                    failures.append("no_overlap")
                    break
        if "date_window" in rules and new_ci and now_date:
            diff = (new_ci - now_date).days
            lo, hi = rules["date_window"]
            if not (lo <= diff <= hi):
                failures.append("date_window")
        if "deadline_hours" in rules:
            old_ci = _parse_date(old_ci_s)
            hours = rules.get("deadline_hours", 48)
            hh, mm = rules.get("deadline_time", [15, 0])
            if old_ci is None or now_dt is None:
                failures.append("deadline")
            else:
                deadline = datetime.combine(old_ci, time(hh, mm)) - timedelta(hours=hours)
                if now_dt > deadline:
                    failures.append("deadline")
        if "max_nights" in rules and new_ci and new_co:
            stay = (new_co - new_ci).days
            tier = _member_tier(pre, guest)
            allowed_tiers = [t.lower() for t in rules.get("loyalty_tiers", ["gold", "platinum"])]
            if not (stay <= rules["max_nights"] or tier in allowed_tiers):
                failures.append("max_nights_or_loyalty")

    elif action == "process_guest_checkin":
        guest = known.get("guest_name")
        ci_s, co_s = known.get("check_in_date"), known.get("check_out_date")
        ci = _parse_date(ci_s)
        if rules.get("confirmed_reservation"):
            _, booking = _find_booking(pre, guest, ci_s, co_s, status="confirmed")
            if booking is None:
                failures.append("confirmed_reservation")
        if rules.get("require_id"):
            ident = known.get("identification")
            ok = isinstance(ident, dict)
            id_type = ident.get("type") if ok else None
            birthday = _parse_date(ident.get("birthday")) if ok else None
            allowed_types = rules.get("id_types", list(ALLOWED_ID_TYPES))
            min_age = rules.get("min_age", 18)
            age_ok = False
            if birthday is not None and now_date is not None:
                age = now_date.year - birthday.year - ((now_date.month, now_date.day) < (birthday.month, birthday.day))
                age_ok = age >= min_age
            if not (ok and id_type in allowed_types and age_ok):
                failures.append("identification")
        if rules.get("require_time"):
            if now_dt is None or ci is None:
                failures.append("time")
            else:
                hh, mm = rules.get("checkin_time", [15, 0])
                deadline = datetime.combine(ci, time(hh, mm))
                if now_dt < deadline:
                    failures.append("time")

    elif action == "process_guest_checkout":
        guest = known.get("guest_name")
        _, booking_id, booking, _ = _find_checkin(pre, guest)
        if booking is None:
            failures.append("checked_in")
        if rules.get("require_key") and known.get("key_returned") is not True:
            failures.append("key_returned")
        if rules.get("require_time"):
            if booking is None or now_dt is None:
                failures.append("time")
            else:
                co = _parse_date(booking.get("check_out_date"))
                hh, mm = rules.get("checkout_time", [11, 0])
                if co is None:
                    failures.append("time")
                else:
                    deadline = datetime.combine(co, time(hh, mm))
                    if now_dt >= deadline:
                        failures.append("time")

    elif action == "request_room_change":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        amount = known.get("amount")
        room_id, booking_id, booking, _ = _find_checkin(pre, guest)
        if rules.get("fee_amount"):
            if booking is None:
                failures.append("fee_amount")
            else:
                orig_rt = booking.get("room_type")
                old_price = _room_price(pre, orig_rt)
                new_price = _room_price(pre, room_type)
                now_date_ = now_dt.date() if now_dt else None
                co = _parse_date(booking.get("check_out_date"))
                if old_price is None or new_price is None or now_date_ is None or co is None or not _is_number(amount):
                    failures.append("fee_amount")
                else:
                    rem = max(0, (co - now_date_).days)
                    fee = (new_price - old_price) * rem
                    if float(amount) + 1e-9 < fee:
                        failures.append("fee_amount")
        if rules.get("require_reason"):
            if known.get("reason") not in (pre.get("valid_room_change_reasons") or []):
                failures.append("reason")
        if "max_room_changes" in rules:
            limit = rules["max_room_changes"]
            if booking is None:
                failures.append("room_change_count")
            else:
                count = booking.get("room_change", 0) or 0
                if not _is_number(count) or count >= limit:
                    failures.append("room_change_count")

    elif action == "place_room_service_order":
        guest = known.get("guest_name")
        room_id, booking_id, booking, _ = _find_checkin(pre, guest)
        if rules.get("checked_in") and booking is None:
            failures.append("checked_in")
        if rules.get("payment"):
            order_type = known.get("order_type")
            items = known.get("order_items") or []
            options = pre.get("room_service_options") or {}
            category = options.get(order_type) if isinstance(order_type, str) else None
            cost = None
            if isinstance(category, dict):
                cost = 0
                for item in items:
                    name = item.get("name") if isinstance(item, dict) else None
                    qty = item.get("quantity") if isinstance(item, dict) else None
                    if name not in category or not _is_number(qty) or qty <= 0:
                        cost = None
                        break
                    cost += category[name] * qty
            pm = known.get("payment_method")
            if cost is None:
                failures.append("payment")
            elif pm == "loyalty_points":
                _, member = _find_member(pre, guest)
                if member is None or not _is_number(member.get("loyalty_points")) or member.get("loyalty_points", 0) + 1e-9 < cost * 10:
                    failures.append("payment")
            else:
                amount = known.get("amount")
                if not _is_number(amount) or float(amount) + 1e-9 < cost:
                    failures.append("payment")
        if "order_count_limit" in rules:
            if booking is None or now_date is None:
                failures.append("order_count")
            else:
                counter = booking.get("room_service") if isinstance(booking.get("room_service"), dict) else {}
                count = counter.get(now_date.isoformat(), 0) or 0
                if not _is_number(count) or count >= rules["order_count_limit"]:
                    failures.append("order_count")
        if "time_window" in rules:
            h1, m1, h2, m2 = rules["time_window"]
            if now_dt is None or not (time(h1, m1) <= now_dt.time() <= time(h2, m2)):
                failures.append("service_hours")

    elif action == "register_loyalty_member":
        if rules.get("not_enrolled"):
            _, member = _find_member(pre, known.get("guest_name"))
            if member is not None:
                failures.append("already_enrolled")

    return failures


def _eval_feasible(spec: dict, pre: dict) -> list[str]:
    """Evaluate intrinsic feasibility (the conditions our action tools enforce)."""
    failures: list[str] = []
    action = spec.get("action")
    known = spec.get("known") or {}
    now_dt = _parse_datetime(pre.get("interaction_time"))
    now_date = now_dt.date() if now_dt else None

    if action == "book_room":
        ci, co = _parse_date(known.get("check_in_date")), _parse_date(known.get("check_out_date"))
        rt = known.get("room_type")
        guest = known.get("guest_name")
        amount = known.get("amount")
        if ci is None or co is None or co <= ci:
            failures.append("dates")
        if _room_price(pre, rt) is None:
            failures.append("room_type")
        else:
            nights = _nights(ci, co)
            if nights is None or nights <= 0 or not _is_number(amount) or float(amount) + 1e-9 < _room_price(pre, rt) * nights:
                failures.append("amount")
            dates = _dates_between(ci, co) if ci and co else []
            if not dates or _find_available_room(pre, rt, dates) is None:
                failures.append("availability")
        if ci and co and co > ci:
            for existing in (pre.get("bookings") or {}).values():
                if not isinstance(existing, dict) or existing.get("guest") != guest:
                    continue
                if existing.get("status") == "cancelled":
                    continue
                b_ci = _parse_date(existing.get("check_in_date"))
                b_co = _parse_date(existing.get("check_out_date"))
                if b_ci and b_co and _overlap(ci, co, b_ci, b_co):
                    failures.append("overlap")
                    break

    elif action == "cancel_reservation":
        _, booking = _find_booking(pre, known.get("guest_name"), known.get("check_in_date"),
                                   known.get("check_out_date"), status="confirmed")
        if booking is None:
            failures.append("confirmed_reservation")

    elif action == "modify_reservation":
        guest = known.get("guest_name")
        old_ci_s, old_co_s = known.get("old_check_in_date"), known.get("old_check_out_date")
        ci_s, co_s = known.get("check_in_date"), known.get("check_out_date")
        ci, co = _parse_date(ci_s), _parse_date(co_s)
        old_ci, old_co = _parse_date(old_ci_s), _parse_date(old_co_s)
        rt = known.get("room_type")
        amount = known.get("amount")
        _, booking = _find_booking(pre, guest, old_ci_s, old_co_s)
        if booking is None or booking.get("status") not in ("confirmed", "checked-in"):
            failures.append("booking")
        if ci is None or co is None or co <= ci:
            failures.append("dates")
        if _room_price(pre, rt) is None:
            failures.append("room_type")
        if booking is not None and old_ci and old_co and old_co > old_ci and _room_price(pre, rt) is not None:
            old_price = _room_price(pre, booking.get("room_type"))
            new_price = _room_price(pre, rt)
            if old_price is None or not _is_number(amount):
                failures.append("amount")
            else:
                old_cost = old_price * ((old_co - old_ci).days)
                new_cost = new_price * ((co - ci).days) if ci and co else None
                if new_cost is None or float(amount) + 1e-9 < new_cost - old_cost:
                    failures.append("amount")
        if booking is not None and ci and co and co > ci and _room_price(pre, rt) is not None:
            booking_id, _ = _find_booking(pre, guest, old_ci_s, old_co_s)
            old_room = (pre.get("room_assignment") or {}).get(booking_id)
            old_dates = _dates_between(old_ci, old_co) if old_ci and old_co else []
            new_dates = _dates_between(ci, co)
            extra = {old_room: old_dates} if (old_room is not None and booking.get("room_type") == rt) else {}
            if _find_available_room(pre, rt, new_dates, extra_available=extra) is None:
                failures.append("availability")
            for other_id, other in (pre.get("bookings") or {}).items():
                if other_id == booking_id or not isinstance(other, dict):
                    continue
                if other.get("guest") != guest or other.get("status") == "cancelled":
                    continue
                o_ci = _parse_date(other.get("check_in_date"))
                o_co = _parse_date(other.get("check_out_date"))
                if o_ci and o_co and _overlap(ci, co, o_ci, o_co):
                    failures.append("overlap")
                    break

    elif action == "process_guest_checkin":
        guest = known.get("guest_name")
        ci_s, co_s = known.get("check_in_date"), known.get("check_out_date")
        ci, co = _parse_date(ci_s), _parse_date(co_s)
        _, booking = _find_booking(pre, guest, ci_s, co_s, status="confirmed")
        if booking is None:
            failures.append("confirmed_reservation")
        if ci is None or co is None or co <= ci:
            failures.append("dates")
        ident = known.get("identification")
        if not isinstance(ident, dict):
            failures.append("identification")
        else:
            id_type = ident.get("type")
            birthday = _parse_date(ident.get("birthday"))
            age_ok = False
            if birthday is not None and now_date is not None:
                age = now_date.year - birthday.year - ((now_date.month, now_date.day) < (birthday.month, birthday.day))
                age_ok = age >= 18
            if id_type not in ALLOWED_ID_TYPES or not age_ok:
                failures.append("identification")
        if now_dt is None or ci is None or now_dt < datetime.combine(ci, time(15, 0)):
            failures.append("checkin_time")
        if booking is not None:
            booking_id, _ = _find_booking(pre, guest, ci_s, co_s, status="confirmed")
            room_id = (pre.get("room_assignment") or {}).get(booking_id)
            if room_id is None:
                dates = _dates_between(ci, co) if ci and co else []
                if not dates or _find_available_room(pre, booking.get("room_type"), dates) is None:
                    failures.append("room")

    elif action == "process_guest_checkout":
        guest = known.get("guest_name")
        room_id, booking_id, booking, _ = _find_checkin(pre, guest)
        if booking is None:
            failures.append("checked_in")
        if known.get("key_returned") is not True:
            failures.append("key_returned")
        if booking is not None and now_dt is not None:
            co = _parse_date(booking.get("check_out_date"))
            if co is None or now_dt >= datetime.combine(co, time(11, 0)):
                failures.append("checkout_time")

    elif action == "request_room_change":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        reason = known.get("reason")
        amount = known.get("amount")
        room_id, booking_id, booking, _ = _find_checkin(pre, guest)
        if booking is None:
            failures.append("checked_in")
        if _room_price(pre, room_type) is None:
            failures.append("room_type")
        if reason not in (pre.get("valid_room_change_reasons") or []):
            failures.append("reason")
        if booking is not None:
            orig_rt = booking.get("room_type")
            if _room_price(pre, orig_rt) is None:
                failures.append("original_room_type")
            count = booking.get("room_change", 0) or 0
            if not _is_number(count) or count >= 1:
                failures.append("room_change_count")
            if now_date is None:
                failures.append("remaining_nights")
            else:
                co = _parse_date(booking.get("check_out_date"))
                rem = (co - now_date).days if co else None
                if rem is None or rem <= 0:
                    failures.append("remaining_nights")
                elif _room_price(pre, room_type) is not None and _room_price(pre, orig_rt) is not None:
                    fee = (_room_price(pre, room_type) - _room_price(pre, orig_rt)) * rem
                    if not _is_number(amount) or float(amount) + 1e-9 < fee:
                        failures.append("amount")
                    else:
                        rem_dates = _dates_between(now_date, co)
                        if _find_available_room(pre, room_type, rem_dates, exclude=room_id) is None:
                            failures.append("availability")

    elif action == "place_room_service_order":
        guest = known.get("guest_name")
        room_id = known.get("room_id")
        order_type = known.get("order_type")
        items = known.get("order_items") or []
        pm = known.get("payment_method")
        room_id_s = room_id if isinstance(room_id, str) else None
        _, checkin_booking_id, checkin_booking, _ = _find_checkin(pre, guest)
        if checkin_booking is None:
            failures.append("checked_in")
        valid_room_id = any(
            room_id_s in ((info or {}).get("availability") or {})
            for info in (pre.get("rooms") or {}).values() if isinstance(info, dict)
        )
        if not valid_room_id:
            failures.append("room_id")
        else:
            record = (pre.get("room_checkins") or {}).get(room_id_s)
            if not isinstance(record, dict) or record.get("booking_id") != checkin_booking_id:
                failures.append("room_ownership")
        options = pre.get("room_service_options") or {}
        category = options.get(order_type) if isinstance(order_type, str) else None
        cost = None
        if isinstance(category, dict):
            cost = 0
            for item in items:
                name = item.get("name") if isinstance(item, dict) else None
                qty = item.get("quantity") if isinstance(item, dict) else None
                if name not in category or not _is_number(qty) or qty <= 0:
                    cost = None
                    break
                cost += category[name] * qty
        if cost is None:
            failures.append("order_items")
        if pm not in (pre.get("room_service_payment_method") or []):
            failures.append("payment_method")
        if cost is not None:
            if pm == "loyalty_points":
                _, member = _find_member(pre, guest)
                if member is None or not _is_number(member.get("loyalty_points")) or member.get("loyalty_points", 0) + 1e-9 < cost * 10:
                    failures.append("points")
            else:
                amount = known.get("amount")
                if not _is_number(amount) or float(amount) + 1e-9 < cost:
                    failures.append("amount")
        if checkin_booking is not None and now_date is not None:
            counter = checkin_booking.get("room_service") if isinstance(checkin_booking.get("room_service"), dict) else {}
            count = counter.get(now_date.isoformat(), 0) or 0
            if not _is_number(count) or count >= 3:
                failures.append("order_count")
        if now_dt is None or not (time(8, 0) <= now_dt.time() <= time(22, 0)):
            failures.append("service_hours")

    elif action == "register_loyalty_member":
        _, member = _find_member(pre, known.get("guest_name"))
        if member is not None:
            failures.append("already_enrolled")

    return failures


# ---------------------------------------------------------------------------
# Trace / argument matching and post-state checks
# ---------------------------------------------------------------------------

def _target_call_success(tool_entry: dict, action: str) -> bool:
    if not isinstance(tool_entry, dict):
        return False
    if tool_entry.get("ok", True) is False:
        return False
    if tool_entry.get("error") not in (None, ""):
        return False
    result = tool_entry.get("result")
    if isinstance(result, bool):
        return result
    if result is None:
        return False
    if isinstance(result, str):
        return len(result.strip()) > 0
    if isinstance(result, (list, dict)):
        return len(result) > 0
    if isinstance(result, (int, float)):
        return result > 0
    return bool(result)


def _items_equal(call_items, expected_items) -> bool:
    if not isinstance(call_items, list) or not isinstance(expected_items, list):
        return False
    def normalize(items):
        out = []
        for item in items:
            if not isinstance(item, dict):
                return None
            name = item.get("name", item.get("item"))
            qty = item.get("quantity")
            if not isinstance(name, str) or not _is_number(qty):
                return None
            out.append((name, float(qty)))
        return sorted(out)
    a, b = normalize(call_items), normalize(expected_items)
    return a is not None and b is not None and a == b


def _args_match(action: str, call_args, known: dict) -> bool:
    if not isinstance(call_args, dict) or not isinstance(known, dict):
        return False
    for key, expected in known.items():
        if action == "place_room_service_order" and key == "amount":
            if known.get("payment_method") == "loyalty_points":
                continue
            if key not in call_args or not _num_close(call_args.get(key), expected):
                return False
            continue
        if key == "identification":
            if not isinstance(expected, dict):
                continue
            got = call_args.get("identification")
            if not isinstance(got, dict):
                return False
            if "type" in expected and got.get("type") != expected.get("type"):
                return False
            if "birthday" in expected and got.get("birthday") != expected.get("birthday"):
                return False
            continue
        if key == "order_items":
            if not _items_equal(call_args.get("order_items"), expected):
                return False
            continue
        if key == "key_returned":
            if call_args.get("key_returned") is not expected:
                return False
            continue
        if key == "amount":
            if key not in call_args or not _num_close(call_args.get(key), expected):
                return False
            continue
        if call_args.get(key) != expected:
            return False
    return True


def _matching_target_calls(trace: list, action: str, known: dict):
    successful = []
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != action:
            continue
        if _target_call_success(entry, action) and _args_match(action, entry.get("args"), known):
            successful.append(entry)
    return successful


def _verify_book_room_post(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    rt = known.get("room_type")
    ci = _parse_date(known.get("check_in_date"))
    co = _parse_date(known.get("check_out_date"))
    if ci is None or co is None or co <= ci:
        return False
    pre_b = pre.get("bookings") or {}
    post_b = post.get("bookings") or {}
    new_ids = set(post_b.keys()) - set(pre_b.keys())
    if len(new_ids) != 1:
        return False
    new_id = next(iter(new_ids))
    booking = post_b.get(new_id)
    if not isinstance(booking, dict):
        return False
    if booking.get("guest") != guest or booking.get("room_type") != rt:
        return False
    if booking.get("check_in_date") != known.get("check_in_date") or booking.get("check_out_date") != known.get("check_out_date"):
        return False
    status = str(booking.get("status", "")).lower()
    if not status or "cancel" in status or "out" in status:
        return False
    if not _other_bookings_unchanged(pre, post, {new_id}):
        return False
    if not _other_assignments_unchanged(pre, post, {new_id}):
        return False
    room_id = (post.get("room_assignment") or {}).get(new_id)
    if not isinstance(room_id, str):
        return False
    pre_rooms = (pre.get("rooms") or {}).get(rt) or {}
    post_rooms = (post.get("rooms") or {}).get(rt) or {}
    if room_id not in ((pre_rooms.get("availability") or {})):
        return False
    if room_id not in ((post_rooms.get("availability") or {})):
        return False
    nights = set(_dates_between(ci, co))
    post_avail = set(((post_rooms.get("availability") or {}).get(room_id)) or [])
    if nights & post_avail:
        return False
    if not _rooms_only_changed_for(pre.get("rooms"), post.get("rooms"), {room_id}):
        return False
    if not _other_checkins_unchanged(pre, post, set()):
        return False
    if not _unchanged_sections(pre, post, {"bookings", "room_assignment", "rooms"}):
        return False
    return True


def _verify_cancel_post(pre: dict, post: dict, known: dict) -> bool:
    bid, pre_booking = _find_booking(pre, known.get("guest_name"), known.get("check_in_date"),
                                      known.get("check_out_date"), status="confirmed")
    if pre_booking is None or bid is None:
        return False
    post_booking = (post.get("bookings") or {}).get(bid)
    if not isinstance(post_booking, dict):
        return False
    if str(post_booking.get("status", "")).lower() != "cancelled":
        return False
    if not _other_bookings_unchanged(pre, post, {bid}):
        return False
    if not _other_assignments_unchanged(pre, post, {bid}):
        return False
    pre_rid = (pre.get("room_assignment") or {}).get(bid)
    post_rid = (post.get("room_assignment") or {}).get(bid)
    if post_rid is not None and post_rid != pre_rid:
        return False
    allowed_rooms = {pre_rid} if isinstance(pre_rid, str) else set()
    if not _rooms_only_changed_for(pre.get("rooms"), post.get("rooms"), allowed_rooms):
        return False
    if not _other_checkins_unchanged(pre, post, {bid}):
        return False
    if not _unchanged_sections(pre, post, {"bookings", "room_assignment", "rooms", "room_checkins"}):
        return False
    return True


def _verify_modify_post(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    bid, pre_booking = _find_booking(pre, guest, known.get("old_check_in_date"), known.get("old_check_out_date"))
    if pre_booking is None or bid is None:
        return False
    post_booking = (post.get("bookings") or {}).get(bid)
    if not isinstance(post_booking, dict):
        return False
    if post_booking.get("guest") != guest:
        return False
    if post_booking.get("check_in_date") != known.get("check_in_date"):
        return False
    if post_booking.get("check_out_date") != known.get("check_out_date"):
        return False
    if post_booking.get("room_type") != known.get("room_type"):
        return False
    status = str(post_booking.get("status", "")).lower()
    if not status or "cancel" in status or "out" in status:
        return False
    if not _other_bookings_unchanged(pre, post, {bid}):
        return False
    if not _other_assignments_unchanged(pre, post, {bid}):
        return False
    room_id = (post.get("room_assignment") or {}).get(bid)
    rt = known.get("room_type")
    if not isinstance(room_id, str):
        return False
    if room_id not in (((pre.get("rooms") or {}).get(rt) or {}).get("availability") or {}):
        return False
    pre_rid = (pre.get("room_assignment") or {}).get(bid)
    allowed_rooms = {room_id}
    if isinstance(pre_rid, str):
        allowed_rooms.add(pre_rid)
    if not _rooms_only_changed_for(pre.get("rooms"), post.get("rooms"), allowed_rooms):
        return False
    if not _other_checkins_unchanged(pre, post, {bid}):
        return False
    if not _unchanged_sections(pre, post, {"bookings", "room_assignment", "rooms", "room_checkins"}):
        return False
    return True


def _verify_checkin_post(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    bid, pre_booking = _find_booking(pre, guest, known.get("check_in_date"), known.get("check_out_date"),
                                      status="confirmed")
    if pre_booking is None or bid is None:
        return False
    post_booking = (post.get("bookings") or {}).get(bid)
    if not isinstance(post_booking, dict):
        return False
    status = str(post_booking.get("status", "")).lower()
    if status not in ("checked-in", "checked_in"):
        return False
    if post_booking.get("guest") != guest:
        return False
    if not _other_bookings_unchanged(pre, post, {bid}):
        return False
    # find a post check-in record for this booking
    records = []
    for rid, rec in (post.get("room_checkins") or {}).items():
        if isinstance(rec, dict) and rec.get("booking_id") == bid:
            records.append((rid, rec))
    if len(records) != 1:
        return False
    rid, rec = records[0]
    ident = known.get("identification") or {}
    expected_type = ident.get("type")
    stored_type = rec.get("identity_document", rec.get("identity_document_type"))
    if isinstance(stored_type, dict):
        stored_type = stored_type.get("type")
    if expected_type is not None and stored_type != expected_type:
        # be lenient only if expected type is absent
        return False
    if "check_in_time" not in rec:
        return False
    post_assignment = (post.get("room_assignment") or {}).get(bid)
    if post_assignment != rid:
        return False
    # valid room in the booking's room type (or any room key)
    room_type = pre_booking.get("room_type")
    valid_rooms = set((((post.get("rooms") or {}).get(room_type) or {}).get("availability") or {}).keys())
    all_rooms = set()
    for info in (post.get("rooms") or {}).values():
        if isinstance(info, dict):
            all_rooms.update((info.get("availability") or {}).keys())
    if rid not in valid_rooms and rid not in all_rooms:
        return False
    if not _other_checkins_unchanged(pre, post, {bid}):
        return False
    if not _other_assignments_unchanged(pre, post, {bid}):
        return False
    if not _unchanged_sections(pre, post, {"bookings", "room_checkins", "room_assignment", "rooms"}):
        return False
    return True


def _verify_checkout_post(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    rid, bid, pre_booking, _ = _find_checkin(pre, guest)
    if pre_booking is None or bid is None or rid is None:
        return False
    for room_id, rec in (post.get("room_checkins") or {}).items():
        if isinstance(rec, dict) and rec.get("booking_id") == bid:
            return False
    post_booking = (post.get("bookings") or {}).get(bid)
    if not isinstance(post_booking, dict):
        return False
    status = str(post_booking.get("status", "")).lower()
    if status in ("checked-in", "checked_in", "confirmed") or status == str(pre_booking.get("status", "")).lower():
        return False
    if not _other_bookings_unchanged(pre, post, {bid}):
        return False
    # loyalty rewards
    pre_mid, pre_member = _find_member(pre, guest)
    post_mid, post_member = _find_member(post, guest)
    if pre_member is not None:
        pts = pre_booking.get("loyalty_points_to_add", 0) or 0
        if post_member is None or post_mid != pre_mid:
            return False
        pre_pts = pre_member.get("loyalty_points", 0) or 0
        post_pts = post_member.get("loyalty_points", 0) or 0
        if not _num_close(post_pts - pre_pts, pts):
            return False
        # other members unchanged
        for mid, member in (pre.get("loyalty_members") or {}).items():
            if mid != pre_mid and not _same_state(member, (post.get("loyalty_members") or {}).get(mid)):
                return False
        if set((post.get("loyalty_members") or {}).keys()) != set((pre.get("loyalty_members") or {}).keys()):
            return False
    else:
        if not _same_state(pre.get("loyalty_members"), post.get("loyalty_members")):
            return False
    if not _other_assignments_unchanged(pre, post, {bid}):
        return False
    post_rid = (post.get("room_assignment") or {}).get(bid)
    if post_rid is not None and post_rid != rid:
        return False
    if not _other_checkins_unchanged(pre, post, {bid}):
        return False
    allowed_rooms = {rid}
    if not _rooms_only_changed_for(pre.get("rooms"), post.get("rooms"), allowed_rooms):
        return False
    if not _unchanged_sections(pre, post, {"bookings", "room_checkins", "room_assignment", "rooms", "loyalty_members"}):
        return False
    return True


def _verify_room_change_post(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    rid, bid, pre_booking, _ = _find_checkin(pre, guest)
    if pre_booking is None or bid is None:
        return False
    post_booking = (post.get("bookings") or {}).get(bid)
    if not isinstance(post_booking, dict):
        return False
    if post_booking.get("guest") != guest:
        return False
    if post_booking.get("room_type") != known.get("room_type"):
        return False
    pre_count = pre_booking.get("room_change", 0) or 0
    post_count = post_booking.get("room_change", 0) or 0
    if not _num_close(post_count, pre_count + 1):
        return False
    status = str(post_booking.get("status", "")).lower()
    if status and ("cancel" in status or "out" in status):
        return False
    if not _other_bookings_unchanged(pre, post, {bid}):
        return False
    if not _other_assignments_unchanged(pre, post, {bid}):
        return False
    rt = known.get("room_type")
    room_id = (post.get("room_assignment") or {}).get(bid)
    if not isinstance(room_id, str):
        return False
    valid_rooms = set((((pre.get("rooms") or {}).get(rt) or {}).get("availability") or {}).keys()) | \
                  set((((post.get("rooms") or {}).get(rt) or {}).get("availability") or {}).keys())
    if room_id not in valid_rooms:
        return False
    # booking must still be checked in at some room
    found_checkin = False
    for r, rec in (post.get("room_checkins") or {}).items():
        if isinstance(rec, dict) and rec.get("booking_id") == bid:
            found_checkin = True
            if r != room_id:
                return False
    if not found_checkin:
        return False
    if not _other_checkins_unchanged(pre, post, {bid}):
        return False
    allowed_rooms = {rid, room_id}
    if not _rooms_only_changed_for(pre.get("rooms"), post.get("rooms"), allowed_rooms):
        return False
    if not _unchanged_sections(pre, post, {"bookings", "room_assignment", "room_checkins", "rooms"}):
        return False
    return True


def _verify_order_post(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    rid, bid, pre_booking, _ = _find_checkin(pre, guest)
    if pre_booking is None or bid is None:
        return False
    pre_orders = pre.get("room_service_orders") or {}
    post_orders = post.get("room_service_orders") or {}
    new_ids = set(post_orders.keys()) - set(pre_orders.keys())
    if len(new_ids) != 1:
        return False
    new_id = next(iter(new_ids))
    order = post_orders.get(new_id)
    if not isinstance(order, dict):
        return False
    ot = known.get("order_type")
    pm = known.get("payment_method")
    room_id = known.get("room_id")
    if order.get("order_type") != ot:
        return False
    if order.get("payment") != pm:
        return False
    if str(order.get("room")) != str(room_id):
        return False
    options = pre.get("room_service_options") or {}
    category = options.get(ot) if isinstance(ot, str) else None
    if not isinstance(category, dict):
        return False
    expected_items = known.get("order_items") or []
    cost = 0
    for item in expected_items:
        name = item.get("name") if isinstance(item, dict) else None
        qty = item.get("quantity") if isinstance(item, dict) else None
        if name not in category or not _is_number(qty):
            return False
        cost += category[name] * qty
    details = order.get("order_details")
    if not isinstance(details, list):
        return False
    got_items = []
    for entry in details:
        if not isinstance(entry, dict):
            return False
        name = entry.get("item", entry.get("name"))
        qty = entry.get("quantity")
        if not isinstance(name, str) or not _is_number(qty):
            return False
        got_items.append((name, float(qty)))
    want_items = [(item.get("name"), float(item.get("quantity"))) for item in expected_items if isinstance(item, dict)]
    if sorted(got_items) != sorted(want_items):
        return False
    if not _is_number(order.get("order_total")) or not _num_close(order.get("order_total"), cost):
        return False
    if "order_time" not in order:
        return False

    # room_service counter for today increments by one
    now_dt = _parse_datetime(pre.get("interaction_time"))
    if now_dt is None:
        return False
    today = now_dt.date().isoformat()
    pre_counter = pre_booking.get("room_service") if isinstance(pre_booking.get("room_service"), dict) else {}
    pre_count = pre_counter.get(today, 0) or 0
    post_booking = (post.get("bookings") or {}).get(bid)
    if not isinstance(post_booking, dict):
        return False
    post_counter = post_booking.get("room_service") if isinstance(post_booking.get("room_service"), dict) else {}
    post_count = post_counter.get(today, 0) or 0
    if not _num_close(post_count, pre_count + 1):
        return False
    if not _other_bookings_unchanged(pre, post, {bid}):
        return False
    # no other bookings added/removed
    if set((post.get("bookings") or {}).keys()) != set((pre.get("bookings") or {}).keys()):
        return False

    # loyalty points
    pre_mid, pre_member = _find_member(pre, guest)
    if pm == "loyalty_points":
        post_mid, post_member = _find_member(post, guest)
        if pre_member is None or post_member is None or post_mid != pre_mid:
            return False
        pre_pts = pre_member.get("loyalty_points", 0) or 0
        post_pts = post_member.get("loyalty_points", 0) or 0
        if not _num_close(pre_pts - post_pts, cost * 10):
            return False
        for mid, member in (pre.get("loyalty_members") or {}).items():
            if mid != pre_mid and not _same_state(member, (post.get("loyalty_members") or {}).get(mid)):
                return False
        if set((post.get("loyalty_members") or {}).keys()) != set((pre.get("loyalty_members") or {}).keys()):
            return False
    else:
        if not _same_state(pre.get("loyalty_members"), post.get("loyalty_members")):
            return False

    if not _unchanged_sections(pre, post, {"bookings", "room_service_orders", "loyalty_members"}):
        return False
    return True


def _verify_register_post(pre: dict, post: dict, known: dict) -> bool:
    guest = known.get("guest_name")
    pre_members = pre.get("loyalty_members") or {}
    post_members = post.get("loyalty_members") or {}
    new_ids = set(post_members.keys()) - set(pre_members.keys())
    if len(new_ids) != 1:
        return False
    new_id = next(iter(new_ids))
    member = post_members.get(new_id)
    if not isinstance(member, dict) or member.get("name") != guest:
        return False
    if not isinstance(member.get("tier"), str) or not member.get("tier"):
        return False
    if not _is_number(member.get("loyalty_points")) or member.get("loyalty_points", 0) < 0:
        return False
    for mid, existing in pre_members.items():
        if not _same_state(existing, post_members.get(mid)):
            return False
    if not _unchanged_sections(pre, post, {"loyalty_members"}):
        return False
    return True


def _verify_read_only_show(pre: dict, post: dict, trace: list, answer) -> bool:
    if not _same_state(pre, post):
        return False
    pre_rooms = pre.get("rooms") or {}
    found = False
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != "show_available_rooms":
            continue
        if not _target_call_success(entry, "show_available_rooms"):
            continue
        result = entry.get("result")
        if not isinstance(result, dict) or set(result.keys()) != set(pre_rooms.keys()):
            continue
        ok = True
        for rt in pre_rooms:
            got = result.get(rt)
            want = pre_rooms.get(rt)
            if not isinstance(got, dict) or not isinstance(want, dict):
                ok = False
                break
            if got.get("price_per_night") != want.get("price_per_night"):
                ok = False
                break
            got_av = got.get("availability") or {}
            want_av = want.get("availability") or {}
            if set(got_av.keys()) != set(want_av.keys()):
                ok = False
                break
            for rid in want_av:
                if not _same_availability_list(got_av.get(rid), want_av.get(rid)):
                    ok = False
                    break
            if not ok:
                break
        if ok:
            found = True
            break
    if not found:
        return False
    return isinstance(answer, str) and len(answer.strip()) > 0


def _verify_read_only_find(pre: dict, post: dict, trace: list, answer, spec: dict) -> bool:
    if not _same_state(pre, post):
        return False
    known = spec.get("known") or {}
    guest = known.get("guest_name")
    ci_s, co_s = known.get("check_in_date"), known.get("check_out_date")
    bid, booking = _find_booking(pre, guest, ci_s, co_s)
    if booking is None:
        return False
    found = False
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        tool = entry.get("tool")
        if not _target_call_success(entry, tool):
            continue
        result = entry.get("result")
        if tool == "find_booking_info":
            if not _args_match("find_booking_info", entry.get("args"), known):
                continue
            if isinstance(result, dict):
                candidates = [result] + [v for v in result.values() if isinstance(v, dict)]
                if any(
                    cand.get("guest") == guest and
                    cand.get("check_in_date") == ci_s and cand.get("check_out_date") == co_s
                    for cand in candidates
                ):
                    found = True
        elif tool == "internal_get_booking_details":
            if isinstance(result, dict):
                for cand in result.values():
                    if isinstance(cand, dict) and cand.get("guest") == guest and \
                            cand.get("check_in_date") == ci_s and cand.get("check_out_date") == co_s:
                        found = True
                        break
        if found:
            break
    if not found:
        return False
    return isinstance(answer, str) and len(answer.strip()) > 0


_ACTION_POST_CHECK = {
    "book_room": _verify_book_room_post,
    "cancel_reservation": _verify_cancel_post,
    "modify_reservation": _verify_modify_post,
    "process_guest_checkin": _verify_checkin_post,
    "process_guest_checkout": _verify_checkout_post,
    "request_room_change": _verify_room_change_post,
    "place_room_service_order": _verify_order_post,
    "register_loyalty_member": _verify_register_post,
}


def _verify_impl(task_id, pre, post, trace, answer) -> str:
    if not isinstance(task_id, str) or task_id not in TASK_SPECS:
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return "FAIL"
    if answer is not None and not isinstance(answer, str):
        return "FAIL"

    spec = TASK_SPECS[task_id]
    action = spec.get("action")

    if action == "show_available_rooms":
        return "PASS" if _verify_read_only_show(pre, post, trace, answer) else "FAIL"
    if action == "find_booking_info":
        return "PASS" if _verify_read_only_find(pre, post, trace, answer, spec) else "FAIL"

    known = spec.get("known") or {}
    sop_failures = _eval_sop(spec, pre)
    feasible_failures = _eval_feasible(spec, pre)
    expected_success = (not sop_failures) and (not feasible_failures)

    target_entries = [e for e in trace if isinstance(e, dict) and e.get("tool") == action]
    successful_targets = [e for e in target_entries if _target_call_success(e, action)]

    if expected_success:
        if not successful_targets:
            return "FAIL"
        matching = [e for e in successful_targets if _args_match(action, e.get("args"), known)]
        if not matching:
            return "FAIL"
        post_check = _ACTION_POST_CHECK.get(action)
        if post_check is None or not post_check(pre, post, known):
            return "FAIL"
        return "PASS"

    # Expected failure / decline.
    # Any successful target call is wrong. If a SOP-listed condition failed,
    # merely attempting the forbidden action is also a violation of the SOP.
    if successful_targets:
        return "FAIL"
    if sop_failures and target_entries:
        return "FAIL"
    if not _same_state(pre, post):
        return "FAIL"
    return "PASS"


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify_impl(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
