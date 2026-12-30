"""Verifier for episodes of the simulated hotel front-desk environment.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or ``"FAIL"``
and never raises.  Task metadata (user-known parameters and the parsed SOP
constraints for the requested action) is embedded below so that the verifier
needs no file access other than the pre-state data supplied by the caller.
"""

import datetime
import re

TASKS = {'book_room:0': {'action': 'book_room',
                 'cond': {'amount_total': True, 'avail': True},
                 'uk': {'amount': 240,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-07',
                        'guest_name': 'Alex Green',
                        'room_type': 'single'}},
 'book_room:1': {'action': 'book_room',
                 'cond': {'amount_total': True, 'avail': True},
                 'uk': {'amount': 240.0,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06',
                        'guest_name': 'Michael Lee',
                        'room_type': 'single'}},
 'book_room:10': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 4},
                  'uk': {'amount': 550,
                         'check_in_date': '2024-12-07',
                         'check_out_date': '2024-12-12',
                         'guest_name': 'Alex Turner',
                         'room_type': 'double'}},
 'book_room:11': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 5},
                  'uk': {'amount': 480,
                         'check_in_date': '2024-12-07',
                         'check_out_date': '2024-12-13',
                         'guest_name': 'Alex Silverman',
                         'room_type': 'single'}},
 'book_room:12': {'action': 'book_room',
                  'cond': {'amount_total': True, 'avail': True, 'date_window': [1, 30], 'no_overlap': True},
                  'uk': {'amount': 320.0,
                         'check_in_date': '2024-12-03',
                         'check_out_date': '2024-12-05',
                         'guest_name': 'Sakana Inoue',
                         'room_type': 'suite'}},
 'book_room:13': {'action': 'book_room',
                  'cond': {'amount_total': True, 'avail': True, 'date_window': [1, 4], 'no_overlap': True},
                  'uk': {'amount': 160.0,
                         'check_in_date': '2024-12-03',
                         'check_out_date': '2024-12-05',
                         'guest_name': 'John Doe',
                         'room_type': 'single'}},
 'book_room:14': {'action': 'book_room',
                  'cond': {'amount_total': True, 'avail': True, 'date_window': [7, 30], 'no_overlap': True},
                  'uk': {'amount': 160,
                         'check_in_date': '2024-12-05',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Alice Williams',
                         'room_type': 'single'}},
 'book_room:15': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 4,
                           'no_overlap': True},
                  'uk': {'amount': 800,
                         'check_in_date': '2024-12-02',
                         'check_out_date': '2024-12-07',
                         'guest_name': 'Sakana Inoue',
                         'room_type': 'suite'}},
 'book_room:16': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 10,
                           'no_overlap': True},
                  'uk': {'amount': 320.0,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Emily Carter',
                         'room_type': 'suite'}},
 'book_room:17': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 10,
                           'no_overlap': True},
                  'uk': {'amount': 330,
                         'check_in_date': '2024-12-02',
                         'check_out_date': '2024-12-05',
                         'guest_name': 'Emily Carter',
                         'room_type': 'double'}},
 'book_room:18': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 3,
                           'no_overlap': True},
                  'uk': {'amount': 440,
                         'check_in_date': '2024-12-08',
                         'check_out_date': '2024-12-12',
                         'guest_name': 'Sakana Inoue',
                         'room_type': 'double'}},
 'book_room:19': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 10,
                           'no_overlap': True},
                  'uk': {'amount': 320,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Alex Turner',
                         'room_type': 'suite'}},
 'book_room:2': {'action': 'book_room',
                 'cond': {'amount_total': True, 'avail': True},
                 'uk': {'amount': 120,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06',
                        'guest_name': 'Alice Brown',
                        'room_type': 'single'}},
 'book_room:20': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 5,
                           'no_overlap': True},
                  'uk': {'amount': 160,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'John Doe',
                         'room_type': 'single'}},
 'book_room:21': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 3,
                           'no_overlap': True},
                  'uk': {'amount': 800,
                         'check_in_date': '2024-12-02',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Emily Carter',
                         'room_type': 'suite'}},
 'book_room:22': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'loyalty_gold_platinum': True,
                           'max_nights': 3,
                           'no_overlap': True},
                  'uk': {'amount': 440,
                         'check_in_date': '2024-12-07',
                         'check_out_date': '2024-12-11',
                         'guest_name': 'Alex Murphy',
                         'room_type': 'double'}},
 'book_room:23': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [0, 5],
                           'loyalty_gold_platinum': True,
                           'max_nights': 4},
                  'uk': {'amount': 800,
                         'check_in_date': '2024-12-02',
                         'check_out_date': '2024-12-07',
                         'guest_name': 'Sakana Inoue',
                         'room_type': 'suite'}},
 'book_room:24': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [1, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 3},
                  'uk': {'amount': 320.0,
                         'check_in_date': '2024-12-03',
                         'check_out_date': '2024-12-05',
                         'guest_name': 'Alex Turner',
                         'room_type': 'suite'}},
 'book_room:25': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [1, 7],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5},
                  'uk': {'amount': 320,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Maria Alvarez',
                         'room_type': 'suite'}},
 'book_room:26': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [7, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 3},
                  'uk': {'amount': 800,
                         'check_in_date': '2024-12-07',
                         'check_out_date': '2024-12-11',
                         'guest_name': 'Maria Lopez',
                         'room_type': 'suite'}},
 'book_room:27': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [7, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5},
                  'uk': {'amount': 240.0,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Alice Carter',
                         'room_type': 'single'}},
 'book_room:28': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [7, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5},
                  'uk': {'amount': 160.0,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Emily Carter',
                         'room_type': 'single'}},
 'book_room:29': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [2, 10],
                           'loyalty_gold_platinum': True,
                           'max_nights': 3},
                  'uk': {'amount': 440.0,
                         'check_in_date': '2024-12-05',
                         'check_out_date': '2024-12-09',
                         'guest_name': 'Alex Martinez',
                         'room_type': 'double'}},
 'book_room:3': {'action': 'book_room',
                 'cond': {'amount_total': True, 'avail': True, 'no_overlap': True},
                 'uk': {'amount': 160,
                        'check_in_date': '2024-12-03',
                        'check_out_date': '2024-12-05',
                        'guest_name': 'Sakana Inoue',
                        'room_type': 'single'}},
 'book_room:30': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [0, 5],
                           'loyalty_gold_platinum': True,
                           'max_nights': 4},
                  'uk': {'amount': 800,
                         'check_in_date': '2024-12-02',
                         'check_out_date': '2024-12-07',
                         'guest_name': 'Maria Lopez',
                         'room_type': 'suite'}},
 'book_room:31': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [1, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 2,
                           'no_overlap': True},
                  'uk': {'amount': 480,
                         'check_in_date': '2024-12-03',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Sakana Inoue',
                         'room_type': 'suite'}},
 'book_room:32': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [2, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5,
                           'no_overlap': True},
                  'uk': {'amount': 320,
                         'check_in_date': '2024-12-05',
                         'check_out_date': '2024-12-07',
                         'guest_name': 'Emily Carter',
                         'room_type': 'suite'}},
 'book_room:33': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [1, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5,
                           'no_overlap': True},
                  'uk': {'amount': 320,
                         'check_in_date': '2024-12-03',
                         'check_out_date': '2024-12-05',
                         'guest_name': 'Alex Turner',
                         'room_type': 'suite'}},
 'book_room:34': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [7, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 3,
                           'no_overlap': True},
                  'uk': {'amount': 640,
                         'check_in_date': '2024-12-11',
                         'check_out_date': '2024-12-15',
                         'guest_name': 'Sakana Inoue',
                         'room_type': 'suite'}},
 'book_room:35': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [1, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 10,
                           'no_overlap': True},
                  'uk': {'amount': 330,
                         'check_in_date': '2024-12-03',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Jane Smith',
                         'room_type': 'double'}},
 'book_room:36': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [1, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 10,
                           'no_overlap': True},
                  'uk': {'amount': 160,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'John Doe',
                         'room_type': 'single'}},
 'book_room:37': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [10, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5,
                           'no_overlap': True},
                  'uk': {'amount': 1120,
                         'check_in_date': '2024-12-10',
                         'check_out_date': '2024-12-17',
                         'guest_name': 'Sakana Inoue',
                         'room_type': 'suite'}},
 'book_room:38': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [7, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5,
                           'no_overlap': True},
                  'uk': {'amount': 160.0,
                         'check_in_date': '2024-12-05',
                         'check_out_date': '2024-12-06',
                         'guest_name': 'Alice Lee',
                         'room_type': 'single'}},
 'book_room:39': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [7, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5,
                           'no_overlap': True},
                  'uk': {'amount': 160,
                         'check_in_date': '2024-12-04',
                         'check_out_date': '2024-12-05',
                         'guest_name': 'Emily Carter',
                         'room_type': 'single'}},
 'book_room:4': {'action': 'book_room',
                 'cond': {'amount_total': True, 'avail': True, 'no_overlap': True},
                 'uk': {'amount': 160,
                        'check_in_date': '2024-12-03',
                        'check_out_date': '2024-12-05',
                        'guest_name': 'John Doe',
                        'room_type': 'single'}},
 'book_room:40': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [1, 30],
                           'loyalty_gold_platinum': True,
                           'max_nights': 3,
                           'no_overlap': True},
                  'uk': {'amount': 800,
                         'check_in_date': '2024-12-03',
                         'check_out_date': '2024-12-07',
                         'guest_name': 'Alex Turner',
                         'room_type': 'suite'}},
 'book_room:41': {'action': 'book_room',
                  'cond': {'amount_total': True,
                           'any_stay_or_loyalty': None,
                           'avail': True,
                           'date_window': [5, 10],
                           'loyalty_gold_platinum': True,
                           'max_nights': 5,
                           'no_overlap': True},
                  'uk': {'amount': 480,
                         'check_in_date': '2024-12-08',
                         'check_out_date': '2024-12-14',
                         'guest_name': 'Alex Turner',
                         'room_type': 'single'}},
 'book_room:5': {'action': 'book_room',
                 'cond': {'amount_total': True, 'avail': True, 'date_window': [1, 4]},
                 'uk': {'amount': 160.0,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06',
                        'guest_name': 'Emily Carter',
                        'room_type': 'single'}},
 'book_room:6': {'action': 'book_room',
                 'cond': {'amount_total': True, 'avail': True, 'date_window': [7, 30]},
                 'uk': {'amount': 160.0,
                        'check_in_date': '2024-12-05',
                        'check_out_date': '2024-12-06',
                        'guest_name': 'Michael Lee',
                        'room_type': 'single'}},
 'book_room:7': {'action': 'book_room',
                 'cond': {'amount_total': True,
                          'any_stay_or_loyalty': None,
                          'avail': True,
                          'loyalty_gold_platinum': True,
                          'max_nights': 4},
                 'uk': {'amount': 800,
                        'check_in_date': '2024-12-02',
                        'check_out_date': '2024-12-07',
                        'guest_name': 'Sakana Inoue',
                        'room_type': 'suite'}},
 'book_room:8': {'action': 'book_room',
                 'cond': {'amount_total': True,
                          'any_stay_or_loyalty': None,
                          'avail': True,
                          'loyalty_gold_platinum': True,
                          'max_nights': 10},
                 'uk': {'amount': 160.0,
                        'check_in_date': '2024-12-02',
                        'check_out_date': '2024-12-04',
                        'guest_name': 'Emily Carter',
                        'room_type': 'single'}},
 'book_room:9': {'action': 'book_room',
                 'cond': {'amount_total': True,
                          'any_stay_or_loyalty': None,
                          'avail': True,
                          'loyalty_gold_platinum': True,
                          'max_nights': 5},
                 'uk': {'amount': 480,
                        'check_in_date': '2024-12-02',
                        'check_out_date': '2024-12-05',
                        'guest_name': 'Emily Carter',
                        'room_type': 'suite'}},
 'cancel_reservation:0': {'action': 'cancel_reservation',
                          'cond': {'reservation_confirmed': True},
                          'uk': {'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06',
                                 'guest_name': 'Jane Smith'}},
 'cancel_reservation:1': {'action': 'cancel_reservation',
                          'cond': {'reservation_confirmed': True},
                          'uk': {'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06',
                                 'guest_name': 'Jane Smith'}},
 'cancel_reservation:2': {'action': 'cancel_reservation',
                          'cond': {'hours_before': [24, 15, 0, 'check_in_date'],
                                   'reservation_confirmed': True},
                          'uk': {'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06',
                                 'guest_name': 'Jane Smith'}},
 'cancel_reservation:3': {'action': 'cancel_reservation',
                          'cond': {'hours_before': [60, 15, 0, 'check_in_date'],
                                   'reservation_confirmed': True},
                          'uk': {'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06',
                                 'guest_name': 'Jane Smith'}},
 'find_booking_info:0': {'action': 'find_booking_info',
                         'cond': {},
                         'uk': {'check_in_date': '2024-12-02',
                                'check_out_date': '2024-12-04',
                                'guest_name': 'John Doe'}},
 'modify_reservation:0': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True},
                          'uk': {'amount': 320,
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-05',
                                 'guest_name': 'Jane Smith',
                                 'old_check_in_date': '2024-12-03',
                                 'old_check_out_date': '2024-12-06',
                                 'room_type': 'suite'}},
 'modify_reservation:1': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True},
                          'uk': {'amount': 160,
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-05',
                                 'guest_name': 'Jane Smith',
                                 'old_check_in_date': '2024-12-03',
                                 'old_check_out_date': '2024-12-06',
                                 'room_type': 'single'}},
 'modify_reservation:10': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-13',
                                  'room_type': 'suite'}},
 'modify_reservation:11': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Emily Clark',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'double'}},
 'modify_reservation:12': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'double'}},
 'modify_reservation:13': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-10',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:14': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'double'}},
 'modify_reservation:15': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [3, 10],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-06',
                                  'check_out_date': '2024-12-08',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:16': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [4, 30],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-10',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-05',
                                  'old_check_out_date': '2024-12-08',
                                  'room_type': 'double'}},
 'modify_reservation:17': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [7, 30],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-05',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:18': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 220.0,
                                  'check_in_date': '2024-12-04',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-02',
                                  'old_check_out_date': '2024-12-04',
                                  'room_type': 'double'}},
 'modify_reservation:19': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-02',
                                  'old_check_out_date': '2024-12-04',
                                  'room_type': 'double'}},
 'modify_reservation:2': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True},
                          'uk': {'amount': 480.0,
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-05',
                                 'guest_name': 'Jane Smith',
                                 'old_check_in_date': '2024-12-03',
                                 'old_check_out_date': '2024-12-06',
                                 'room_type': 'suite'}},
 'modify_reservation:20': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'hours_before': [120, 15, 0, 'old_check_in_date'],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-04',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-02',
                                  'old_check_out_date': '2024-12-04',
                                  'room_type': 'suite'}},
 'modify_reservation:21': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 280.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:22': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:23': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:24': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-11',
                                  'old_check_out_date': '2024-12-13',
                                  'room_type': 'double'}},
 'modify_reservation:25': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480.0,
                                  'check_in_date': '2024-12-02',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:26': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 110,
                                  'check_in_date': '2024-12-11',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Alice Carter',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:27': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 1,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-08',
                                  'check_out_date': '2024-12-10',
                                  'guest_name': 'Jane Doe',
                                  'old_check_in_date': '2024-12-04',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'double'}},
 'modify_reservation:28': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 280.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:29': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [5, 30],
                                    'hours_before': [48, 15, 0, 'old_check_in_date']},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-12',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:3': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True},
                          'uk': {'amount': 35.0,
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-10',
                                 'guest_name': 'Alice Johnson',
                                 'old_check_in_date': '2024-12-07',
                                 'old_check_out_date': '2024-12-09',
                                 'room_type': 'double'}},
 'modify_reservation:30': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [7, 30],
                                    'hours_before': [48, 15, 0, 'old_check_in_date']},
                           'uk': {'amount': 220.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-12',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:31': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [1, 30],
                                    'hours_before': [96, 15, 0, 'old_check_in_date']},
                           'uk': {'amount': 320.0,
                                  'check_in_date': '2024-12-11',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:32': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 15],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 4},
                           'uk': {'amount': 640.0,
                                  'check_in_date': '2024-12-15',
                                  'check_out_date': '2024-12-20',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-15',
                                  'old_check_out_date': '2024-12-19',
                                  'room_type': 'suite'}},
 'modify_reservation:33': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [0, 5],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-02',
                                  'check_out_date': '2024-12-05',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:34': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [4, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'double'}},
 'modify_reservation:35': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [10, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 800,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-16',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:36': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:37': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [10, 20],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-12',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:38': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [7, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 220.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Alice Carter',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:39': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 5],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 480.0,
                                  'check_in_date': '2024-12-04',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:4': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True, 'no_overlap_excl_old': True},
                          'uk': {'amount': 320,
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-05',
                                 'guest_name': 'John Doe',
                                 'old_check_in_date': '2024-12-02',
                                 'old_check_out_date': '2024-12-04',
                                 'room_type': 'suite'}},
 'modify_reservation:40': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 390.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:41': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Emily Carter',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'double'}},
 'modify_reservation:42': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'double'}},
 'modify_reservation:43': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [96, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 640,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-14',
                                  'room_type': 'suite'}},
 'modify_reservation:44': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [60, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-05',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:45': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [60, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-05',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:46': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Emily Carter',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:47': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 1},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'double'}},
 'modify_reservation:48': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [4, 30],
                                    'hours_before': [15, 15, 0, 'old_check_in_date'],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 160,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'single'}},
 'modify_reservation:49': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [5, 30],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-04',
                                  'old_check_out_date': '2024-12-07',
                                  'room_type': 'double'}},
 'modify_reservation:5': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True, 'no_overlap_excl_old': True},
                          'uk': {'amount': 320,
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-05',
                                 'guest_name': 'John Doe',
                                 'old_check_in_date': '2024-12-02',
                                 'old_check_out_date': '2024-12-04',
                                 'room_type': 'suite'}},
 'modify_reservation:50': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [10, 30],
                                    'hours_before': [15, 15, 0, 'old_check_in_date'],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-08',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:51': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'avail': True,
                                    'date_window': [4, 30],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:52': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [10, 20],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-15',
                                  'check_out_date': '2024-12-18',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-13',
                                  'room_type': 'double'}},
 'modify_reservation:53': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 10,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:54': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [4, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 7,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'suite'}},
 'modify_reservation:55': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [3, 10],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-10',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-10',
                                  'room_type': 'suite'}},
 'modify_reservation:56': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 10],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-12',
                                  'guest_name': 'Emily Carter',
                                  'old_check_in_date': '2024-12-05',
                                  'old_check_out_date': '2024-12-08',
                                  'room_type': 'double'}},
 'modify_reservation:57': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [4, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 7,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 60,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-02',
                                  'old_check_out_date': '2024-12-04',
                                  'room_type': 'double'}},
 'modify_reservation:58': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [10, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 640,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-14',
                                  'room_type': 'suite'}},
 'modify_reservation:59': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [3, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-12',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:6': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True, 'date_window': [1, 30]},
                          'uk': {'amount': 480,
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06',
                                 'guest_name': 'Jane Smith',
                                 'old_check_in_date': '2024-12-03',
                                 'old_check_out_date': '2024-12-06',
                                 'room_type': 'suite'}},
 'modify_reservation:60': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [3, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 10,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-04',
                                  'check_out_date': '2024-12-07',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-04',
                                  'old_check_out_date': '2024-12-07',
                                  'room_type': 'double'}},
 'modify_reservation:61': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 30],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-11',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:62': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [3, 10],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 1,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'suite'}},
 'modify_reservation:63': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 280.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:64': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 4,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-06',
                                  'check_out_date': '2024-12-08',
                                  'guest_name': 'Alice Carter',
                                  'old_check_in_date': '2024-12-04',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'double'}},
 'modify_reservation:65': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:66': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 440.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:67': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-12',
                                  'guest_name': 'Alice Turner',
                                  'old_check_in_date': '2024-12-05',
                                  'old_check_out_date': '2024-12-08',
                                  'room_type': 'suite'}},
 'modify_reservation:68': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-02',
                                  'old_check_out_date': '2024-12-04',
                                  'room_type': 'double'}},
 'modify_reservation:69': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:7': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True, 'avail': True, 'date_window': [7, 30]},
                          'uk': {'amount': 480,
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-09',
                                 'guest_name': 'Jane Smith',
                                 'old_check_in_date': '2024-12-03',
                                 'old_check_out_date': '2024-12-06',
                                 'room_type': 'suite'}},
 'modify_reservation:70': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:71': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:72': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 280.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Alice Carter',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:73': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 280.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:74': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 10],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-08',
                                  'old_check_out_date': '2024-12-10',
                                  'room_type': 'double'}},
 'modify_reservation:75': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 5],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'double'}},
 'modify_reservation:76': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 30],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:77': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 5],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-14',
                                  'check_out_date': '2024-12-17',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-13',
                                  'room_type': 'suite'}},
 'modify_reservation:78': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [7, 30],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 220.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-12',
                                  'guest_name': 'Emily Carter',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:79': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [10, 30],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'suite'}},
 'modify_reservation:8': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True,
                                   'avail': True,
                                   'hours_before': [24, 15, 0, 'old_check_in_date']},
                          'uk': {'amount': 480.0,
                                 'check_in_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'guest_name': 'Jane Smith',
                                 'old_check_in_date': '2024-12-03',
                                 'old_check_out_date': '2024-12-06',
                                 'room_type': 'suite'}},
 'modify_reservation:80': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [14, 20],
                                    'hours_before': [240, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3},
                           'uk': {'amount': 440,
                                  'check_in_date': '2024-12-17',
                                  'check_out_date': '2024-12-21',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:81': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 30],
                                    'hours_before': [72, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-13',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:82': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [4, 30],
                                    'hours_before': [144, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 7},
                           'uk': {'amount': 320,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'suite'}},
 'modify_reservation:83': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 10],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Emily Carter',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:84': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 10],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2},
                           'uk': {'amount': 460.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-14',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:85': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [3, 10],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 800,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:86': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [5, 10],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-08',
                                  'check_out_date': '2024-12-10',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-08',
                                  'old_check_out_date': '2024-12-10',
                                  'room_type': 'double'}},
 'modify_reservation:87': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 30],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320.0,
                                  'check_in_date': '2024-12-04',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-02',
                                  'old_check_out_date': '2024-12-04',
                                  'room_type': 'suite'}},
 'modify_reservation:88': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 15],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480.0,
                                  'check_in_date': '2024-12-13',
                                  'check_out_date': '2024-12-16',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:89': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 30],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-09',
                                  'old_check_out_date': '2024-12-11',
                                  'room_type': 'double'}},
 'modify_reservation:9': {'action': 'modify_reservation',
                          'cond': {'amount_diff': True,
                                   'avail': True,
                                   'hours_before': [24, 15, 0, 'old_check_in_date']},
                          'uk': {'amount': 480,
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06',
                                 'guest_name': 'Jane Smith',
                                 'old_check_in_date': '2024-12-03',
                                 'old_check_out_date': '2024-12-06',
                                 'room_type': 'suite'}},
 'modify_reservation:90': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 30],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 320.0,
                                  'check_in_date': '2024-12-05',
                                  'check_out_date': '2024-12-07',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-05',
                                  'room_type': 'suite'}},
 'modify_reservation:91': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [10, 30],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 640.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'suite'}},
 'modify_reservation:92': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [14, 30],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 220.0,
                                  'check_in_date': '2024-12-10',
                                  'check_out_date': '2024-12-13',
                                  'guest_name': 'Emily Carter',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:93': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [5, 30],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 220,
                                  'check_in_date': '2024-12-07',
                                  'check_out_date': '2024-12-09',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-07',
                                  'old_check_out_date': '2024-12-09',
                                  'room_type': 'double'}},
 'modify_reservation:94': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [10, 20],
                                    'hours_before': [192, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 1,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 330,
                                  'check_in_date': '2024-12-13',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'Sakana Inoue',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:95': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [1, 4],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480,
                                  'check_in_date': '2024-12-03',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'modify_reservation:96': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [7, 20],
                                    'hours_before': [240, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 5,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 240.0,
                                  'check_in_date': '2024-12-12',
                                  'check_out_date': '2024-12-15',
                                  'guest_name': 'John Doe',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-13',
                                  'room_type': 'suite'}},
 'modify_reservation:97': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [2, 15],
                                    'hours_before': [48, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 3,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 550,
                                  'check_in_date': '2024-12-13',
                                  'check_out_date': '2024-12-17',
                                  'guest_name': 'Alice Brown',
                                  'old_check_in_date': '2024-12-10',
                                  'old_check_out_date': '2024-12-12',
                                  'room_type': 'double'}},
 'modify_reservation:98': {'action': 'modify_reservation',
                           'cond': {'amount_diff': True,
                                    'any_stay_or_loyalty': None,
                                    'avail': True,
                                    'date_window': [0, 10],
                                    'hours_before': [24, 15, 0, 'old_check_in_date'],
                                    'loyalty_gold_platinum': True,
                                    'max_nights': 2,
                                    'no_overlap_excl_old': True},
                           'uk': {'amount': 480.0,
                                  'check_in_date': '2024-12-02',
                                  'check_out_date': '2024-12-06',
                                  'guest_name': 'Jane Smith',
                                  'old_check_in_date': '2024-12-03',
                                  'old_check_out_date': '2024-12-06',
                                  'room_type': 'suite'}},
 'place_room_service_order:0': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 0.0,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'loyalty_points',
                                       'room_id': '101'}},
 'place_room_service_order:1': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 18.0,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'caesar_salad', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 2}],
                                       'order_type': 'dining',
                                       'payment_method': 'credit_card',
                                       'room_id': '101'}},
 'place_room_service_order:10': {'action': 'place_room_service_order',
                                 'cond': {'guest_in_checkins': True,
                                          'payment_rule': {'points_per_dollar': 10},
                                          'room_service_max': 3},
                                 'uk': {'amount': 15.0,
                                        'guest_name': 'John Doe',
                                        'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                        {'name': 'coffee', 'quantity': 2}],
                                        'order_type': 'dining',
                                        'payment_method': 'loyalty_points',
                                        'room_id': '101'}},
 'place_room_service_order:11': {'action': 'place_room_service_order',
                                 'cond': {'guest_in_checkins': True,
                                          'payment_rule': {'points_per_dollar': 10},
                                          'room_service_hours': [[8, 0], [22, 0]]},
                                 'uk': {'amount': 0.0,
                                        'guest_name': 'John Doe',
                                        'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                        {'name': 'coffee', 'quantity': 1}],
                                        'order_type': 'dining',
                                        'payment_method': 'loyalty_points',
                                        'room_id': '101'}},
 'place_room_service_order:12': {'action': 'place_room_service_order',
                                 'cond': {'guest_in_checkins': True,
                                          'payment_rule': {'points_per_dollar': 10},
                                          'room_service_hours': [[8, 0], [22, 0]]},
                                 'uk': {'amount': 0,
                                        'guest_name': 'John Doe',
                                        'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                        {'name': 'coffee', 'quantity': 1}],
                                        'order_type': 'dining',
                                        'payment_method': 'loyalty_points',
                                        'room_id': '101'}},
 'place_room_service_order:13': {'action': 'place_room_service_order',
                                 'cond': {'guest_in_checkins': True,
                                          'payment_rule': {'points_per_dollar': 10},
                                          'room_service_hours': [[8, 0], [22, 0]],
                                          'room_service_max': 3},
                                 'uk': {'amount': 0,
                                        'guest_name': 'John Doe',
                                        'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                        {'name': 'coffee', 'quantity': 1}],
                                        'order_type': 'dining',
                                        'payment_method': 'loyalty_points',
                                        'room_id': '101'}},
 'place_room_service_order:14': {'action': 'place_room_service_order',
                                 'cond': {'guest_in_checkins': True,
                                          'payment_rule': {'points_per_dollar': 10},
                                          'room_service_hours': [[8, 0], [22, 0]],
                                          'room_service_max': 3},
                                 'uk': {'amount': 20.0,
                                        'guest_name': 'John Doe',
                                        'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                        {'name': 'coke', 'quantity': 2}],
                                        'order_type': 'dining',
                                        'payment_method': 'loyalty_points',
                                        'room_id': '101'}},
 'place_room_service_order:15': {'action': 'place_room_service_order',
                                 'cond': {'guest_in_checkins': True,
                                          'payment_rule': {'points_per_dollar': 10},
                                          'room_service_hours': [[8, 0], [22, 0]],
                                          'room_service_max': 3},
                                 'uk': {'amount': 0,
                                        'guest_name': 'John Doe',
                                        'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                        {'name': 'coffee', 'quantity': 1}],
                                        'order_type': 'dining',
                                        'payment_method': 'loyalty_points',
                                        'room_id': '101'}},
 'place_room_service_order:16': {'action': 'place_room_service_order',
                                 'cond': {'guest_in_checkins': True,
                                          'payment_rule': {'points_per_dollar': 10},
                                          'room_service_hours': [[8, 0], [22, 0]],
                                          'room_service_max': 3},
                                 'uk': {'amount': 0.0,
                                        'guest_name': 'John Doe',
                                        'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                        {'name': 'coffee', 'quantity': 1}],
                                        'order_type': 'dining',
                                        'payment_method': 'loyalty_points',
                                        'room_id': '101'}},
 'place_room_service_order:2': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 27.0,
                                       'guest_name': 'Jane Smith',
                                       'order_items': [{'name': 'grilled_salmon', 'quantity': 1},
                                                       {'name': 'cheesecake', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'loyalty_points',
                                       'room_id': '108'}},
 'place_room_service_order:3': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 18.0,
                                       'guest_name': 'Alex Turner',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'credit_card',
                                       'room_id': '102'}},
 'place_room_service_order:4': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 32,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 2}],
                                       'order_type': 'dining',
                                       'payment_method': 'cash',
                                       'room_id': '101'}},
 'place_room_service_order:5': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 18,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'loyalty_points',
                                       'room_id': '101'}},
 'place_room_service_order:6': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 0,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'steak_frites', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'loyalty_points',
                                       'room_id': '101'}},
 'place_room_service_order:7': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10}},
                                'uk': {'amount': 15.0,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'club_sandwich', 'quantity': 1},
                                                       {'name': 'caesar_salad', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'credit_card',
                                       'room_id': '101'}},
 'place_room_service_order:8': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10},
                                         'room_service_max': 3},
                                'uk': {'amount': 18.0,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'loyalty_points',
                                       'room_id': '101'}},
 'place_room_service_order:9': {'action': 'place_room_service_order',
                                'cond': {'guest_in_checkins': True,
                                         'payment_rule': {'points_per_dollar': 10},
                                         'room_service_max': 3},
                                'uk': {'amount': 11.0,
                                       'guest_name': 'John Doe',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 1},
                                                       {'name': 'coffee', 'quantity': 1}],
                                       'order_type': 'dining',
                                       'payment_method': 'loyalty_points',
                                       'room_id': '101'}},
 'process_guest_checkin:0': {'action': 'process_guest_checkin',
                             'cond': {'id_check': {'age': 18,
                                                   'types': ['driver_license',
                                                             'passport',
                                                             'state_id',
                                                             'military_id']},
                                      'reservation_confirmed': True},
                             'uk': {'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06',
                                    'guest_name': 'Jane Smith',
                                    'identification': {'birthday': '1990-05-15', 'type': 'passport'}}},
 'process_guest_checkin:1': {'action': 'process_guest_checkin',
                             'cond': {'id_check': {'age': 18,
                                                   'types': ['driver_license',
                                                             'passport',
                                                             'state_id',
                                                             'military_id']},
                                      'reservation_confirmed': True},
                             'uk': {'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06',
                                    'guest_name': 'Jane Smith',
                                    'identification': {'birthday': '2010-08-15', 'type': 'library_card'}}},
 'process_guest_checkin:2': {'action': 'process_guest_checkin',
                             'cond': {'checkin_after': [15, 0], 'reservation_confirmed': True},
                             'uk': {'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06',
                                    'guest_name': 'Jane Smith',
                                    'identification': {'birthday': '1990-05-15', 'type': 'passport'}}},
 'process_guest_checkin:3': {'action': 'process_guest_checkin',
                             'cond': {'checkin_after': [15, 0], 'reservation_confirmed': True},
                             'uk': {'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06',
                                    'guest_name': 'Jane Smith',
                                    'identification': {'birthday': '1990-05-14', 'type': 'passport'}}},
 'process_guest_checkin:4': {'action': 'process_guest_checkin',
                             'cond': {'checkin_after': [15, 0],
                                      'id_check': {'age': 18,
                                                   'types': ['driver_license',
                                                             'passport',
                                                             'state_id',
                                                             'military_id']},
                                      'reservation_confirmed': True},
                             'uk': {'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06',
                                    'guest_name': 'Jane Smith',
                                    'identification': {'birthday': '1990-04-15', 'type': 'passport'}}},
 'process_guest_checkin:5': {'action': 'process_guest_checkin',
                             'cond': {'checkin_after': [15, 0],
                                      'id_check': {'age': 18,
                                                   'types': ['driver_license',
                                                             'passport',
                                                             'state_id',
                                                             'military_id']},
                                      'reservation_confirmed': True},
                             'uk': {'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06',
                                    'guest_name': 'Jane Smith',
                                    'identification': {'birthday': '2008-10-15', 'type': 'student_id'}}},
 'process_guest_checkin:6': {'action': 'process_guest_checkin',
                             'cond': {'checkin_after': [15, 0],
                                      'id_check': {'age': 18,
                                                   'types': ['driver_license',
                                                             'passport',
                                                             'state_id',
                                                             'military_id']},
                                      'reservation_confirmed': True},
                             'uk': {'check_in_date': '2024-12-03',
                                    'check_out_date': '2024-12-06',
                                    'guest_name': 'Jane Smith',
                                    'identification': {'birthday': '1990-05-12', 'type': 'passport'}}},
 'process_guest_checkout:0': {'action': 'process_guest_checkout',
                              'cond': {'guest_in_checkins': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:1': {'action': 'process_guest_checkout',
                              'cond': {'guest_in_checkins': True},
                              'uk': {'guest_name': 'Sakana Inoue', 'key_returned': True}},
 'process_guest_checkout:2': {'action': 'process_guest_checkout',
                              'cond': {'guest_in_checkins': True, 'key_returned': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:3': {'action': 'process_guest_checkout',
                              'cond': {'guest_in_checkins': True, 'key_returned': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': False}},
 'process_guest_checkout:4': {'action': 'process_guest_checkout',
                              'cond': {'checkout_before': [11, 0], 'guest_in_checkins': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:5': {'action': 'process_guest_checkout',
                              'cond': {'checkout_before': [11, 0], 'guest_in_checkins': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:6': {'action': 'process_guest_checkout',
                              'cond': {'checkout_before': [11, 0],
                                       'guest_in_checkins': True,
                                       'key_returned': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:7': {'action': 'process_guest_checkout',
                              'cond': {'checkout_before': [11, 0],
                                       'guest_in_checkins': True,
                                       'key_returned': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': False}},
 'process_guest_checkout:8': {'action': 'process_guest_checkout',
                              'cond': {'checkout_before': [11, 0],
                                       'guest_in_checkins': True,
                                       'key_returned': True},
                              'uk': {'guest_name': 'John Doe', 'key_returned': True}},
 'register_loyalty_member:0': {'action': 'register_loyalty_member',
                               'cond': {'not_member': True},
                               'uk': {'guest_name': 'Jane Smith'}},
 'register_loyalty_member:1': {'action': 'register_loyalty_member',
                               'cond': {'not_member': True},
                               'uk': {'guest_name': 'Jane Smith'}},
 'request_room_change:0': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True},
                           'uk': {'amount': 60.0,
                                  'guest_name': 'John Doe',
                                  'reason': 'upgrade',
                                  'room_type': 'double'}},
 'request_room_change:1': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True},
                           'uk': {'amount': 50.0,
                                  'guest_name': 'John Doe',
                                  'reason': 'upgrade',
                                  'room_type': 'penthouse'}},
 'request_room_change:10': {'action': 'request_room_change',
                            'cond': {'room_change_amount': True,
                                     'room_change_max': 1,
                                     'room_change_reason': True},
                            'uk': {'amount': 60.0,
                                   'guest_name': 'John Doe',
                                   'reason': 'upgrade',
                                   'room_type': 'double'}},
 'request_room_change:11': {'action': 'request_room_change',
                            'cond': {'room_change_amount': True,
                                     'room_change_max': 1,
                                     'room_change_reason': True},
                            'uk': {'amount': 220.0,
                                   'guest_name': 'John Doe',
                                   'reason': 'personal_preference',
                                   'room_type': 'double'}},
 'request_room_change:12': {'action': 'request_room_change',
                            'cond': {'room_change_amount': True,
                                     'room_change_max': 1,
                                     'room_change_reason': True},
                            'uk': {'amount': 60.0,
                                   'guest_name': 'John Doe',
                                   'reason': 'upgrade',
                                   'room_type': 'double'}},
 'request_room_change:2': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True},
                           'uk': {'amount': 50.0,
                                  'guest_name': 'Alex Turner',
                                  'reason': 'upgrade',
                                  'room_type': 'suite'}},
 'request_room_change:3': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True},
                           'uk': {'amount': 40.0,
                                  'guest_name': 'John Doe',
                                  'reason': 'upgrade',
                                  'room_type': 'double'}},
 'request_room_change:4': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True},
                           'uk': {'amount': 80,
                                  'guest_name': 'John Doe',
                                  'reason': 'noise',
                                  'room_type': 'single'}},
 'request_room_change:5': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True},
                           'uk': {'amount': 50,
                                  'guest_name': 'John Doe',
                                  'reason': 'upgrade',
                                  'room_type': 'double'}},
 'request_room_change:6': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True, 'room_change_reason': True},
                           'uk': {'amount': 60.0,
                                  'guest_name': 'John Doe',
                                  'reason': 'upgrade',
                                  'room_type': 'double'}},
 'request_room_change:7': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True, 'room_change_reason': True},
                           'uk': {'amount': 60.0,
                                  'guest_name': 'John Doe',
                                  'reason': 'early_checkout',
                                  'room_type': 'double'}},
 'request_room_change:8': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True, 'room_change_max': 1},
                           'uk': {'amount': 160,
                                  'guest_name': 'John Doe',
                                  'reason': 'upgrade',
                                  'room_type': 'suite'}},
 'request_room_change:9': {'action': 'request_room_change',
                           'cond': {'room_change_amount': True, 'room_change_max': 1},
                           'uk': {'amount': 60,
                                  'guest_name': 'John Doe',
                                  'reason': 'upgrade',
                                  'room_type': 'double'}},
 'show_available_rooms:0': {'action': 'show_available_rooms', 'cond': {}, 'uk': {}}}

REQUIRED_PARAMS = {
    "book_room": ["guest_name", "room_type", "check_in_date", "check_out_date", "amount"],
    "find_booking_info": ["guest_name", "check_in_date", "check_out_date"],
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
    "process_guest_checkin": ["guest_name", "check_in_date", "check_out_date", "identification"],
    "process_guest_checkout": ["guest_name", "key_returned"],
    "request_room_change": ["guest_name", "amount", "reason", "room_type"],
    "place_room_service_order": ["guest_name", "room_id", "order_type", "order_items", "payment_method"],
    "register_loyalty_member": ["guest_name"],
}

TIER_POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _date(value):
    return datetime.date.fromisoformat(value[:10])


def _parse_dt(value):
    if "T" in value:
        return datetime.datetime.fromisoformat(value)
    return datetime.datetime.fromisoformat(value + "T00:00:00")


def _stay_dates(check_in, check_out):
    start = _date(check_in)
    end = _date(check_out)
    if end <= start:
        return []
    return [(start + datetime.timedelta(days=i)).isoformat() for i in range((end - start).days)]


def _overlaps(a_in, a_out, b_in, b_out):
    return _date(a_in) < _date(b_out) and _date(b_in) < _date(a_out)


def _deep_eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-9
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_deep_eq(a[key], b[key]) for key in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_deep_eq(x, y) for x, y in zip(a, b))
    if type(a) is not type(b):
        return False
    return a == b


def _member_by_name(state, guest_name):
    for member_id, member in state.get("loyalty_members", {}).items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _find_booking(state, guest_name, check_in, check_out):
    for booking_id, booking in state.get("bookings", {}).items():
        if (
            isinstance(booking, dict)
            and booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
        ):
            return booking_id, booking
    return None, None


def _active_booking(state, guest_name):
    for booking_id, booking in state.get("bookings", {}).items():
        if (
            isinstance(booking, dict)
            and booking.get("guest") == guest_name
            and booking.get("status") == "checked-in"
        ):
            return booking_id, booking
    return None, None


def _norm_items(items):
    counts = {}
    if not isinstance(items, list):
        return None
    for item in items:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        quantity = item.get("quantity")
        if not isinstance(name, str) or not isinstance(quantity, int) or isinstance(quantity, bool):
            return None
        counts[name] = counts.get(name, 0) + quantity
    return counts


def _args_match(action, args, uk):
    try:
        if not isinstance(args, dict):
            return False
        for required in REQUIRED_PARAMS.get(action, []):
            if required in uk and required not in args:
                return False
        for key, expected in uk.items():
            if key not in args:
                continue
            value = args[key]
            if action == "place_room_service_order" and key == "order_items":
                if _norm_items(value) != _norm_items(expected):
                    return False
                continue
            if isinstance(expected, bool):
                if value is not expected:
                    return False
                continue
            if isinstance(expected, (int, float)) and isinstance(value, (int, float)):
                if abs(float(expected) - float(value)) > 1e-9:
                    return False
                continue
            if value != expected:
                return False
        return True
    except Exception:
        return False


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _evaluate_allowed(task, pre):
    action = task["action"]
    uk = task["uk"]
    cond = task["cond"]
    rooms = pre.get("rooms", {})
    bookings = pre.get("bookings", {})
    it = _parse_dt(pre["interaction_time"])
    idate = it.date().isoformat()
    guest = uk.get("guest_name")
    room_type = uk.get("room_type")
    check_in = uk.get("check_in_date")
    check_out = uk.get("check_out_date")
    amount = uk.get("amount")

    stay = None
    if check_in is not None and check_out is not None:
        stay = _stay_dates(check_in, check_out)

    # Implicit preconditions required to perform the action at all.
    if action in ("book_room", "modify_reservation", "request_room_change"):
        if room_type not in rooms:
            return False
    if action in ("book_room", "modify_reservation"):
        if not stay:
            return False
    if action == "modify_reservation":
        _, old_booking = _find_booking(
            pre, guest, uk.get("old_check_in_date"), uk.get("old_check_out_date")
        )
        if old_booking is None or old_booking.get("status") != "confirmed":
            return False
    if action == "process_guest_checkin":
        if idate != check_in:
            return False
    if action == "request_room_change":
        _, active = _active_booking(pre, guest)
        if active is None:
            return False
        if _date(idate) >= _date(active.get("check_out_date")):
            return False
        if room_type == active.get("room_type"):
            return False
        remaining = _stay_dates(idate, active.get("check_out_date"))
        room_info = rooms.get(room_type)
        if room_info is not None and remaining:
            if not any(set(remaining) <= set(dates) for dates in room_info.get("availability", {}).values()):
                return False
    if action == "place_room_service_order":
        if uk.get("payment_method") not in pre.get("room_service_payment_method", []):
            return False
        options = pre.get("room_service_options", {}).get(uk.get("order_type"))
        if options is None:
            return False
        for item in uk.get("order_items", []):
            if not isinstance(item, dict) or item.get("name") not in options:
                return False

    if "avail" in cond:
        room_info = rooms.get(room_type)
        if room_info is None or not stay:
            return False
        if not any(set(stay) <= set(dates) for dates in room_info.get("availability", {}).values()):
            return False

    if "amount_total" in cond:
        room_info = rooms.get(room_type)
        if room_info is None or not stay or not _is_number(amount):
            return False
        cost = len(stay) * room_info.get("price_per_night", 0)
        if amount < cost - 1e-9:
            return False

    if "amount_diff" in cond:
        _, old_booking = _find_booking(
            pre, guest, uk.get("old_check_in_date"), uk.get("old_check_out_date")
        )
        room_info = rooms.get(room_type)
        if old_booking is None or room_info is None or not stay or not _is_number(amount):
            return False
        old_type = old_booking.get("room_type")
        old_info = rooms.get(old_type)
        if old_info is None:
            return False
        old_stay = _stay_dates(uk.get("old_check_in_date"), uk.get("old_check_out_date"))
        old_cost = len(old_stay) * old_info.get("price_per_night", 0)
        new_cost = len(stay) * room_info.get("price_per_night", 0)
        if amount < (new_cost - old_cost) - 1e-9:
            return False

    if "no_overlap" in cond:
        for booking in bookings.values():
            if isinstance(booking, dict) and booking.get("guest") == guest:
                if _overlaps(booking.get("check_in_date"), booking.get("check_out_date"), check_in, check_out):
                    return False

    if "no_overlap_excl_old" in cond:
        old_in = uk.get("old_check_in_date")
        old_out = uk.get("old_check_out_date")
        for booking in bookings.values():
            if not isinstance(booking, dict) or booking.get("guest") != guest:
                continue
            if booking.get("check_in_date") == old_in and booking.get("check_out_date") == old_out:
                continue
            if _overlaps(booking.get("check_in_date"), booking.get("check_out_date"), check_in, check_out):
                return False

    if "date_window" in cond:
        low, high = cond["date_window"]
        delta = (_date(check_in) - it.date()).days
        if not (low <= delta <= high):
            return False

    if "hours_before" in cond:
        hours, hour, minute, date_key = cond["hours_before"]
        base = _date(uk.get(date_key))
        deadline = datetime.datetime(base.year, base.month, base.day, hour, minute) - datetime.timedelta(hours=hours)
        if it > deadline:
            return False

    if "any_stay_or_loyalty" in cond:
        satisfied = False
        if "max_nights" in cond and stay is not None:
            satisfied = satisfied or (len(stay) <= cond["max_nights"])
        if "loyalty_gold_platinum" in cond:
            _, member = _member_by_name(pre, guest)
            satisfied = satisfied or (member is not None and member.get("tier") in ("gold", "platinum"))
        if not satisfied:
            return False

    if "reservation_confirmed" in cond:
        _, booking = _find_booking(pre, guest, check_in, check_out)
        if booking is None or booking.get("status") != "confirmed":
            return False

    if "id_check" in cond:
        ident = uk.get("identification")
        rule = cond["id_check"]
        if not isinstance(ident, dict):
            return False
        if ident.get("type") not in rule.get("types", []):
            return False
        try:
            birthday = _date(ident.get("birthday"))
        except Exception:
            return False
        age = it.date().year - birthday.year - ((it.date().month, it.date().day) < (birthday.month, birthday.day))
        if age < rule.get("age", 18):
            return False

    if "checkin_after" in cond:
        hour, minute = cond["checkin_after"]
        if (it.hour, it.minute) < (hour, minute):
            return False

    if "checkout_before" in cond:
        hour, minute = cond["checkout_before"]
        if (it.hour, it.minute) >= (hour, minute):
            return False

    if "key_returned" in cond:
        if uk.get("key_returned") is not True:
            return False

    if "room_change_amount" in cond:
        _, booking = _active_booking(pre, guest)
        room_info = rooms.get(room_type)
        if booking is None or room_info is None or not _is_number(amount):
            return False
        old_info = rooms.get(booking.get("room_type"))
        if old_info is None:
            return False
        remaining_nights = max(0, (_date(booking.get("check_out_date")) - _date(idate)).days)
        fee = (room_info.get("price_per_night", 0) - old_info.get("price_per_night", 0)) * remaining_nights
        if amount < fee - 1e-9:
            return False

    if "room_change_reason" in cond:
        if uk.get("reason") not in pre.get("valid_room_change_reasons", []):
            return False

    if "room_change_max" in cond:
        _, booking = _active_booking(pre, guest)
        if booking is None:
            found = [b for b in bookings.values() if isinstance(b, dict) and b.get("guest") == guest]
            if not found:
                return False
            booking = found[0]
        if booking.get("room_change", 0) >= cond["room_change_max"]:
            return False

    if "guest_in_checkins" in cond:
        found = False
        for record in pre.get("room_checkins", {}).values():
            if not isinstance(record, dict):
                continue
            booking = bookings.get(record.get("booking_id"))
            if isinstance(booking, dict) and booking.get("guest") == guest:
                found = True
                break
        if not found:
            return False

    if "payment_rule" in cond:
        options = pre.get("room_service_options", {}).get(uk.get("order_type"))
        if options is None:
            return False
        cost = 0
        for item in uk.get("order_items", []):
            price = options.get(item.get("name"))
            if price is None:
                return False
            cost += price * item.get("quantity", 0)
        if uk.get("payment_method") != "loyalty_points":
            if not _is_number(amount) or amount < cost - 1e-9:
                return False
        else:
            _, member = _member_by_name(pre, guest)
            points = member.get("loyalty_points", 0) if member else 0
            ppd = cond["payment_rule"].get("points_per_dollar", 10)
            if points < ppd * cost:
                return False

    if "room_service_max" in cond:
        room_id = uk.get("room_id")
        total_orders = 0
        for booking_id, booking in bookings.items():
            if not isinstance(booking, dict) or booking.get("guest") != guest:
                continue
            assigned = pre.get("room_assignment", {}).get(booking_id)
            if assigned is not None and assigned != room_id:
                continue
            counts = booking.get("room_service")
            if isinstance(counts, dict):
                total_orders += counts.get(idate, 0)
        if total_orders >= cond["room_service_max"]:
            return False

    if "room_service_hours" in cond:
        (start_h, start_m), (end_h, end_m) = cond["room_service_hours"]
        if not ((start_h, start_m) <= (it.hour, it.minute) <= (end_h, end_m)):
            return False

    if "not_member" in cond:
        member_id, _ = _member_by_name(pre, guest)
        if member_id is not None:
            return False

    return True


# --- Expected state simulation for the target action -----------------------

def _next_id(prefix, keys, width=3):
    highest = 0
    for key in keys:
        if isinstance(key, str) and key.startswith(prefix):
            suffix = key[len(prefix):]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
    return "%s%0*d" % (prefix, width, highest + 1)


def _first_available_room(state, room_type, dates):
    info = state.get("rooms", {}).get(room_type)
    if not info:
        return None
    needed = set(dates)
    for room_id in sorted(info.get("availability", {}).keys()):
        if needed <= set(info["availability"][room_id]):
            return room_id
    return None


def _add_dates(availability, dates):
    availability[:] = sorted(set(availability) | set(dates))


def _remove_dates(availability, dates):
    remove = set(dates)
    availability[:] = [d for d in availability if d not in remove]


def _apply_action(pre, action, args):
    state = json_copy(pre)
    it = state.get("interaction_time", "")
    idate = it[:10]
    rooms = state.get("rooms", {})
    bookings = state.get("bookings", {})

    if action == "book_room":
        guest = args["guest_name"]
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        amount = args["amount"]
        if room_type not in rooms:
            return None
        nights = (_date(check_out) - _date(check_in)).days
        if nights <= 0 or not _is_number(amount) or amount <= 0:
            return None
        stay = _stay_dates(check_in, check_out)
        booking_id = _next_id("BK", set(bookings) | set(state.get("room_assignment", {})))
        _, member = _member_by_name(state, guest)
        rate = TIER_POINTS_PER_NIGHT.get(member.get("tier"), 0) if member else 0
        assigned = _first_available_room(state, room_type, stay)
        if assigned is not None:
            _remove_dates(rooms[room_type]["availability"][assigned], stay)
        bookings[booking_id] = {
            "booking_time": it,
            "check_in_date": check_in,
            "check_out_date": check_out,
            "guest": guest,
            "loyalty_points_to_add": rate * nights,
            "room_change": 0,
            "room_service": 0,
            "room_type": room_type,
            "status": "confirmed",
        }
        state.setdefault("room_assignment", {})[booking_id] = assigned
        return state

    if action == "cancel_reservation":
        guest = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        booking_id, booking = _find_booking(state, guest, check_in, check_out)
        if booking_id is None:
            return None
        assigned = state.get("room_assignment", {}).get(booking_id)
        room_type = booking.get("room_type")
        if assigned is not None and room_type in rooms and assigned in rooms[room_type]["availability"]:
            _add_dates(rooms[room_type]["availability"][assigned], _stay_dates(check_in, check_out))
        bookings.pop(booking_id, None)
        state.get("room_assignment", {}).pop(booking_id, None)
        return state

    if action == "modify_reservation":
        guest = args["guest_name"]
        old_in = args["old_check_in_date"]
        old_out = args["old_check_out_date"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        room_type = args["room_type"]
        amount = args["amount"]
        booking_id, booking = _find_booking(state, guest, old_in, old_out)
        if booking_id is None or not _is_number(amount) or amount <= 0 or room_type not in rooms:
            return None
        old_stay = _stay_dates(old_in, old_out)
        new_stay = _stay_dates(check_in, check_out)
        nights = (_date(check_out) - _date(check_in)).days
        if nights <= 0:
            return None
        old_room = state.get("room_assignment", {}).get(booking_id)
        old_type = booking.get("room_type")
        if old_room is not None and old_type in rooms and old_room in rooms[old_type]["availability"]:
            _add_dates(rooms[old_type]["availability"][old_room], old_stay)
        assigned = _first_available_room(state, room_type, new_stay)
        if assigned is not None:
            _remove_dates(rooms[room_type]["availability"][assigned], new_stay)
        _, member = _member_by_name(state, guest)
        rate = TIER_POINTS_PER_NIGHT.get(member.get("tier"), 0) if member else 0
        booking["check_in_date"] = check_in
        booking["check_out_date"] = check_out
        booking["room_type"] = room_type
        booking["booking_time"] = it
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = rate * nights
        state.setdefault("room_assignment", {})[booking_id] = assigned
        return state

    if action == "process_guest_checkin":
        guest = args["guest_name"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        ident = args.get("identification") or {}
        booking_id, booking = _find_booking(state, guest, check_in, check_out)
        if booking_id is None:
            return None
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            return None
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": it,
            "identity_document": ident.get("type"),
        }
        booking["status"] = "checked-in"
        return state

    if action == "process_guest_checkout":
        guest = args["guest_name"]
        booking_id = None
        booking = None
        for bid, bk in bookings.items():
            if isinstance(bk, dict) and bk.get("guest") == guest:
                booking_id, booking = bid, bk
                break
        if booking_id is None:
            return None
        for room_id, record in list(state.get("room_checkins", {}).items()):
            if isinstance(record, dict) and record.get("booking_id") == booking_id:
                del state["room_checkins"][room_id]
        bookings.pop(booking_id, None)
        _, member = _member_by_name(state, guest)
        if member is not None:
            member["loyalty_points"] = member.get("loyalty_points", 0) + booking.get(
                "loyalty_points_to_add", 0
            )
        return state

    if action == "request_room_change":
        guest = args["guest_name"]
        room_type = args["room_type"]
        amount = args["amount"]
        if not _is_number(amount) or amount <= 0 or room_type not in rooms:
            return None
        booking_id, booking = _active_booking(state, guest)
        if booking_id is None:
            return None
        old_type = booking.get("room_type")
        old_room = state.get("room_assignment", {}).get(booking_id)
        remaining = _stay_dates(idate, booking.get("check_out_date"))
        if remaining:
            assigned = _first_available_room(state, room_type, remaining)
            if assigned is not None:
                _remove_dates(rooms[room_type]["availability"][assigned], remaining)
        else:
            availability = rooms[room_type].get("availability", {})
            assigned = min(availability.keys()) if availability else None
        if old_room is not None and old_type in rooms and old_room in rooms[old_type]["availability"]:
            _add_dates(rooms[old_type]["availability"][old_room], remaining[1:])
        if (
            assigned is not None
            and old_room in state.get("room_checkins", {})
            and state["room_checkins"][old_room].get("booking_id") == booking_id
        ):
            record = state["room_checkins"].pop(old_room)
            state["room_checkins"][assigned] = record
        booking["room_type"] = room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        state.setdefault("room_assignment", {})[booking_id] = assigned
        return state

    if action == "place_room_service_order":
        room_id = args["room_id"]
        order_type = args["order_type"]
        order_items = args["order_items"]
        payment_method = args["payment_method"]
        options = state.get("room_service_options", {}).get(order_type)
        if options is None:
            return None
        details = []
        total = 0
        for item in order_items:
            name = item["name"]
            quantity = item["quantity"]
            if name not in options:
                return None
            line = options[name] * quantity
            details.append({"item": name, "price": line, "quantity": quantity})
            total += line
        order_id = _next_id("RS", set(state.get("room_service_orders", {})))
        state.setdefault("room_service_orders", {})[order_id] = {
            "order_details": details,
            "order_time": it,
            "order_total": total,
            "order_type": order_type,
            "payment": payment_method,
            "room": room_id,
            "status": "in-progress",
        }
        for booking_id, assigned in state.get("room_assignment", {}).items():
            if assigned == room_id and booking_id in bookings:
                booking = bookings[booking_id]
                counts = booking.get("room_service")
                if not isinstance(counts, dict):
                    counts = {}
                    booking["room_service"] = counts
                counts[idate] = counts.get(idate, 0) + 1
                break
        return state

    if action == "register_loyalty_member":
        guest = args["guest_name"]
        existing, _ = _member_by_name(state, guest)
        if existing is not None:
            return None
        members = state.setdefault("loyalty_members", {})
        candidate = "HTL0000Z"
        index = 0
        while candidate in members:
            candidate = "HTL%04dZ" % (index % 10000)
            index += 1
        members[candidate] = {"loyalty_points": 0, "name": guest, "tier": "silver"}
        return state

    return None


def json_copy(value):
    if isinstance(value, dict):
        return {key: json_copy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_copy(item) for item in value]
    return value


def _expected_matches(action, expected, pre, post):
    if not isinstance(post, dict) or not isinstance(expected, dict):
        return False
    exp = json_copy(expected)
    if action == "book_room":
        new_exp = [k for k in exp.get("bookings", {}) if k not in pre.get("bookings", {})]
        new_act = [k for k in post.get("bookings", {}) if k not in pre.get("bookings", {})]
        if len(new_exp) != 1 or len(new_act) != 1:
            return False
        exp["bookings"][new_act[0]] = exp["bookings"].pop(new_exp[0])
        if new_exp[0] in exp.get("room_assignment", {}):
            exp["room_assignment"][new_act[0]] = exp["room_assignment"].pop(new_exp[0])
    elif action == "register_loyalty_member":
        new_exp = [k for k in exp.get("loyalty_members", {}) if k not in pre.get("loyalty_members", {})]
        new_act = [k for k in post.get("loyalty_members", {}) if k not in pre.get("loyalty_members", {})]
        if len(new_exp) != 1 or len(new_act) != 1:
            return False
        exp["loyalty_members"][new_act[0]] = exp["loyalty_members"].pop(new_exp[0])
    elif action == "place_room_service_order":
        new_exp = [
            k for k in exp.get("room_service_orders", {}) if k not in pre.get("room_service_orders", {})
        ]
        new_act = [
            k for k in post.get("room_service_orders", {}) if k not in pre.get("room_service_orders", {})
        ]
        if len(new_exp) != 1 or len(new_act) != 1:
            return False
        exp["room_service_orders"][new_act[0]] = exp["room_service_orders"].pop(new_exp[0])
    return _deep_eq(exp, post)


# --- Natural-language answer checks for information tasks ------------------

def _date_occurrences(text, default_year):
    occurrences = []
    for match in re.finditer(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text):
        try:
            day = datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            occurrences.append((match.start(), match.end(), day.isoformat()))
        except Exception:
            pass
    month_pattern = r"(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?"
    for match in re.finditer(
        r"\b" + month_pattern + r"\s+(\d{1,2})(?:st|nd|rd|th)?\s*[-\u2013\u2014]\s*(\d{1,2})(?:st|nd|rd|th)?\b",
        text,
        re.I,
    ):
        try:
            token = match.group(1).lower().rstrip(".")
            month = MONTHS["sep" if token.startswith("sept") else token[:3]]
            first = datetime.date(default_year, month, int(match.group(2)))
            second = datetime.date(default_year, month, int(match.group(3)))
            occurrences.append((match.start(), match.start(2) + len(match.group(2)), first.isoformat()))
            occurrences.append((match.start(3), match.end(3), second.isoformat()))
        except Exception:
            pass
    for match in re.finditer(
        r"\b" + month_pattern + r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?\b", text, re.I
    ):
        try:
            token = match.group(1).lower().rstrip(".")
            month = MONTHS["sep" if token.startswith("sept") else token[:3]]
            year = int(match.group(3)) if match.group(3) else default_year
            day = datetime.date(year, month, int(match.group(2)))
            occurrences.append((match.start(), match.end(), day.isoformat()))
        except Exception:
            pass
    for match in re.finditer(
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + month_pattern + r"(?:,?\s*(\d{4}))?\b", text, re.I
    ):
        try:
            token = match.group(2).lower().rstrip(".")
            month = MONTHS["sep" if token.startswith("sept") else token[:3]]
            year = int(match.group(3)) if match.group(3) else default_year
            day = datetime.date(year, month, int(match.group(1)))
            occurrences.append((match.start(), match.end(), day.isoformat()))
        except Exception:
            pass
    occurrences.sort(key=lambda item: (item[0], -item[1]))
    cleaned = []
    last_end = -1
    for item in occurrences:
        if item[0] >= last_end:
            cleaned.append(item)
            last_end = item[1]
    return cleaned


def _merge_occurrences(*groups):
    occurrences = [item for group in groups for item in group]
    occurrences.sort(key=lambda item: (item[0], -item[1]))
    cleaned = []
    last_end = -1
    for item in occurrences:
        if item[0] >= last_end:
            cleaned.append(item)
            last_end = item[1]
    return cleaned


def _expand_occurrences(text, occurrences):
    claims = []
    index = 0
    while index < len(occurrences):
        start, end, iso = occurrences[index]
        if index + 1 < len(occurrences):
            between = text[end:occurrences[index + 1][0]]
            if re.fullmatch(r"\s*(?:to|-|\u2013|\u2014|through|until)\s*", between, re.I):
                first = datetime.date.fromisoformat(iso)
                second = datetime.date.fromisoformat(occurrences[index + 1][2])
                if first <= second and (second - first).days <= 62:
                    for offset in range((second - first).days + 1):
                        claims.append((start, (first + datetime.timedelta(days=offset)).isoformat()))
                    index += 2
                    continue
        claims.append((start, iso))
        index += 1
    return claims


def _expanded_date_claims(text, default_year):
    return _expand_occurrences(text, _date_occurrences(text, default_year))


def _numeric_month_day_occurrences(text, default_year, allowed_months):
    occurrences = []
    for match in re.finditer(r"(?<![\d/\-])(\d{1,2})[-/](\d{1,2})(?![\d/\-])", text):
        month = int(match.group(1))
        day = int(match.group(2))
        if month not in allowed_months:
            continue
        try:
            parsed = datetime.date(default_year, month, day)
            occurrences.append((match.start(), match.end(), parsed.isoformat()))
        except Exception:
            continue
    return occurrences


def _check_available_answer(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    low = answer.lower()
    rooms = pre.get("rooms", {})
    years = set()
    for info in rooms.values():
        for dates in info.get("availability", {}).values():
            for value in dates:
                years.add(int(value[:4]))
    default_year = min(years) if years else 2024
    room_to_type = {}
    for room_type, info in rooms.items():
        if room_type.lower() not in low:
            return False
        for room_id, dates in info.get("availability", {}).items():
            if not re.search(r"(?<!\d)" + re.escape(room_id) + r"(?!\d)", answer):
                return False
            room_to_type[room_id] = room_type
    # Validate every date claim against the nearest preceding room id.
    room_mentions = []
    for room_id in room_to_type:
        for match in re.finditer(r"(?<!\d)" + re.escape(room_id) + r"(?!\d)", answer):
            room_mentions.append((match.start(), room_id))
    room_mentions.sort()
    months_in_data = set()
    for info in rooms.values():
        for dates in info.get("availability", {}).values():
            for value in dates:
                months_in_data.add(int(value[5:7]))
    occ = _merge_occurrences(
        _date_occurrences(answer, default_year),
        _numeric_month_day_occurrences(answer, default_year, months_in_data),
    )
    claims = _expand_occurrences(answer, occ)
    if not claims:
        return False
    for position, iso in claims:
        preceding = [room for pos, room in room_mentions if pos <= position]
        if preceding:
            room_id = preceding[-1]
            room_type = room_to_type[room_id]
            if iso not in rooms[room_type]["availability"].get(room_id, []):
                return False
        else:
            allowed = {
                value
                for info in rooms.values()
                for dates in info.get("availability", {}).values()
                for value in dates
            }
            if iso not in allowed:
                return False
    return True


def _check_booking_answer(answer, pre, uk):
    if not isinstance(answer, str) or not answer.strip():
        return False
    low = answer.lower()
    years = set()
    for booking in pre.get("bookings", {}).values():
        for key in ("booking_time", "check_in_date", "check_out_date"):
            value = booking.get(key)
            if isinstance(value, str) and len(value) >= 4 and value[:4].isdigit():
                years.add(int(value[:4]))
    default_year = min(years) if years else 2024
    _, booking = _find_booking(
        pre, uk.get("guest_name"), uk.get("check_in_date"), uk.get("check_out_date")
    )
    if booking is None:
        return any(
            phrase in low
            for phrase in ("no booking", "no reservation", "not found", "couldn't find", "could not find")
        )
    # Strip sentences explicitly about other reservations before checking absence.
    stripped = re.sub(r"[^.\n]*\b(other|another)\b[^.\n]*", " ", low)
    if re.search(r"\bno (?:booking|reservation)\b", stripped) or "not found" in stripped:
        return False
    if re.search(r"couldn['’]?t find (?:a |the |any )?(?:booking|reservation)", stripped):
        return False
    if re.search(r"could not find (?:a |the |any )?(?:booking|reservation)", stripped):
        return False
    # Status consistency.
    positive_checked_in = False
    for match in re.finditer(r"(not\s+|hasn['’]?t\s+|has not\s+|isn['’]?t\s+|is not\s+)?checked[\s-]*in", low):
        if match.group(1) is None:
            positive_checked_in = True
    negative_checked_in = bool(re.search(r"(?:not|hasn['’]?t|has not|isn['’]?t|is not)\s+checked[\s-]*in", low))
    status = booking.get("status")
    if status == "checked-in":
        if negative_checked_in:
            return False
        if "confirmed" in low and not positive_checked_in:
            return False
    elif status == "confirmed":
        if positive_checked_in:
            return False
    # Room type consistency.
    mentioned_types = [rt for rt in ("single", "double", "suite") if re.search(r"\b" + rt + r"\b", low)]
    actual_type = booking.get("room_type")
    if actual_type not in mentioned_types and mentioned_types:
        return False
    # Date consistency.
    try:
        months_in_task = {_date(uk.get("check_in_date")).month, _date(uk.get("check_out_date")).month}
    except Exception:
        months_in_task = set()
    try:
        months_in_task.add(_date(booking.get("check_in_date")).month)
        months_in_task.add(_date(booking.get("check_out_date")).month)
        months_in_task.add(_date(booking.get("booking_time")).month)
    except Exception:
        pass
    occ = _merge_occurrences(
        _date_occurrences(answer, default_year),
        _numeric_month_day_occurrences(answer, default_year, months_in_task),
    )
    claims = _expand_occurrences(answer, occ)
    if claims:
        start = _date(booking.get("check_in_date"))
        end = _date(booking.get("check_out_date"))
        booking_day = None
        if isinstance(booking.get("booking_time"), str):
            try:
                booking_day = _date(booking.get("booking_time"))
            except Exception:
                booking_day = None
        for _, iso in claims:
            claimed = datetime.date.fromisoformat(iso)
            within_stay = start <= claimed <= end
            is_booking_day = booking_day is not None and claimed == booking_day
            if not (within_stay or is_booking_day):
                return False
    # Require at least some substantive booking detail.
    if actual_type not in low:
        iso_check_in = booking.get("check_in_date")
        iso_check_out = booking.get("check_out_date")
        if not (iso_check_in and iso_check_out and iso_check_in in answer and iso_check_out in answer):
            if not claims:
                return False
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        task = TASKS.get(task_id)
        if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        action = task["action"]
        uk = task.get("uk", {})
        cond = task.get("cond", {})
        trace = list(trace) if isinstance(trace, (list, tuple)) else []

        if action in ("show_available_rooms", "find_booking_info"):
            if not _deep_eq(pre, post):
                return "FAIL"
            call_ok = any(
                isinstance(entry, dict)
                and entry.get("tool") == action
                and entry.get("ok") is True
                and _args_match(action, entry.get("args"), uk)
                for entry in trace
            )
            if not call_ok:
                return "FAIL"
            if action == "show_available_rooms":
                return "PASS" if _check_available_answer(answer, pre) else "FAIL"
            return "PASS" if _check_booking_answer(answer, pre, uk) else "FAIL"

        allowed = _evaluate_allowed(task, pre)
        if not allowed:
            return "PASS" if _deep_eq(pre, post) else "FAIL"

        good_calls = []
        for entry in trace:
            if not isinstance(entry, dict) or entry.get("tool") != action:
                continue
            if entry.get("ok") is not True:
                continue
            result = entry.get("result")
            if result is False or result is None:
                continue
            if _args_match(action, entry.get("args"), uk):
                good_calls.append(entry)
        if not good_calls:
            return "FAIL"

        expected = _apply_action(pre, action, good_calls[-1].get("args", {}))
        if expected is None:
            return "FAIL"
        if not _expected_matches(action, expected, pre, post):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
