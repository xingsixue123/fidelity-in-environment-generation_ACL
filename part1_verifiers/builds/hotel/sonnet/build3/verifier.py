"""Verifier for the hotel front-desk SOP evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach (see DECISIONS.md):
  * Each task's SOP conditions (parsed from the task's assistant_instructions) and the
    user's known request parameters are embedded below (TASKS).
  * From the *pre* state we decide whether the requested action is allowed
    (every listed SOP condition holds, plus a few implicit sanity conditions the
    environment's helper functions imply) -> "perform", or not -> "decline".
  * The episode passes if the agent's tool calls / post state / reply match that outcome.
Standard library only; deterministic; never raises.
"""
import json
import datetime as _dt

TASKS = {'book_room:0': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'amount': 240,
                       'guest_name': 'Alex Green',
                       'check_out_date': '2024-12-07',
                       'check_in_date': '2024-12-04'},
                 'c': [['avail'], ['amt_total']]},
 'book_room:1': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'amount': 240.0,
                       'guest_name': 'Michael Lee',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-04'},
                 'c': [['avail'], ['amt_total']]},
 'book_room:2': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'amount': 120,
                       'guest_name': 'Alice Brown',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-04'},
                 'c': [['avail'], ['amt_total']]},
 'book_room:3': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'guest_name': 'Sakana Inoue',
                       'amount': 160,
                       'check_out_date': '2024-12-05',
                       'check_in_date': '2024-12-03'},
                 'c': [['avail'], ['amt_total'], ['no_overlap']]},
 'book_room:4': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'guest_name': 'John Doe',
                       'amount': 160,
                       'check_out_date': '2024-12-05',
                       'check_in_date': '2024-12-03'},
                 'c': [['avail'], ['amt_total'], ['no_overlap']]},
 'book_room:5': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'amount': 160.0,
                       'guest_name': 'Emily Carter',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-04'},
                 'c': [['avail'], ['amt_total'], ['ci_window', 1, 4]]},
 'book_room:6': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'amount': 160.0,
                       'guest_name': 'Michael Lee',
                       'check_out_date': '2024-12-06',
                       'check_in_date': '2024-12-05'},
                 'c': [['avail'], ['amt_total'], ['ci_window', 7, 30]]},
 'book_room:7': {'a': 'book_room',
                 'k': {'room_type': 'suite',
                       'guest_name': 'Sakana Inoue',
                       'amount': 800,
                       'check_out_date': '2024-12-07',
                       'check_in_date': '2024-12-02'},
                 'c': [['avail'], ['amt_total'], ['nights_le', 4], ['tier_gp']]},
 'book_room:8': {'a': 'book_room',
                 'k': {'room_type': 'single',
                       'guest_name': 'Emily Carter',
                       'amount': 160.0,
                       'check_out_date': '2024-12-04',
                       'check_in_date': '2024-12-02'},
                 'c': [['avail'], ['amt_total'], ['nights_le', 10], ['tier_gp']]},
 'book_room:9': {'a': 'book_room',
                 'k': {'room_type': 'suite',
                       'guest_name': 'Emily Carter',
                       'amount': 480,
                       'check_out_date': '2024-12-05',
                       'check_in_date': '2024-12-02'},
                 'c': [['avail'], ['amt_total'], ['nights_le', 5], ['tier_gp']]},
 'book_room:10': {'a': 'book_room',
                  'k': {'room_type': 'double',
                        'guest_name': 'Alex Turner',
                        'amount': 550,
                        'check_out_date': '2024-12-12',
                        'check_in_date': '2024-12-07'},
                  'c': [['avail'], ['amt_total'], ['nights_le', 4], ['tier_gp']]},
 'book_room:11': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'Alex Silverman',
                        'amount': 480,
                        'check_in_date': '2024-12-07',
                        'check_out_date': '2024-12-13'},
                  'c': [['avail'], ['amt_total'], ['nights_le', 5], ['tier_gp']]},
 'book_room:12': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 320.0,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 1, 30]]},
 'book_room:13': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'John Doe',
                        'amount': 160.0,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 1, 4]]},
 'book_room:14': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'Alice Williams',
                        'amount': 160,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-05'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 7, 30]]},
 'book_room:15': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-02'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 4], ['tier_gp']]},
 'book_room:16': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Emily Carter',
                        'amount': 320.0,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 10], ['tier_gp']]},
 'book_room:17': {'a': 'book_room',
                  'k': {'room_type': 'double',
                        'guest_name': 'Emily Carter',
                        'amount': 330,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-02'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 10], ['tier_gp']]},
 'book_room:18': {'a': 'book_room',
                  'k': {'room_type': 'double',
                        'guest_name': 'Sakana Inoue',
                        'amount': 440,
                        'check_in_date': '2024-12-08',
                        'check_out_date': '2024-12-12'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 3], ['tier_gp']]},
 'book_room:19': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 320,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 10], ['tier_gp']]},
 'book_room:20': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'John Doe',
                        'amount': 160,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 5], ['tier_gp']]},
 'book_room:21': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Emily Carter',
                        'amount': 800,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-02'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 3], ['tier_gp']]},
 'book_room:22': {'a': 'book_room',
                  'k': {'room_type': 'double',
                        'guest_name': 'Alex Murphy',
                        'amount': 440,
                        'check_in_date': '2024-12-07',
                        'check_out_date': '2024-12-11'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['nights_le', 3], ['tier_gp']]},
 'book_room:23': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-02'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 0, 5], ['nights_le', 4], ['tier_gp']]},
 'book_room:24': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 320.0,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 1, 30], ['nights_le', 3], ['tier_gp']]},
 'book_room:25': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Maria Alvarez',
                        'amount': 320,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 1, 7], ['nights_le', 5], ['tier_gp']]},
 'book_room:26': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Maria Lopez',
                        'amount': 800,
                        'check_out_date': '2024-12-11',
                        'check_in_date': '2024-12-07'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 7, 30], ['nights_le', 3], ['tier_gp']]},
 'book_room:27': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'Alice Carter',
                        'amount': 240.0,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 7, 30], ['nights_le', 5], ['tier_gp']]},
 'book_room:28': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'Emily Carter',
                        'amount': 160.0,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-04'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 7, 30], ['nights_le', 5], ['tier_gp']]},
 'book_room:29': {'a': 'book_room',
                  'k': {'room_type': 'double',
                        'guest_name': 'Alex Martinez',
                        'amount': 440.0,
                        'check_out_date': '2024-12-09',
                        'check_in_date': '2024-12-05'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 2, 10], ['nights_le', 3], ['tier_gp']]},
 'book_room:30': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Maria Lopez',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-02'},
                  'c': [['avail'], ['amt_total'], ['ci_window', 0, 5], ['nights_le', 4], ['tier_gp']]},
 'book_room:31': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 480,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-03'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 1, 30], ['nights_le', 2], ['tier_gp']]},
 'book_room:32': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Emily Carter',
                        'amount': 320,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-05'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 2, 30], ['nights_le', 5], ['tier_gp']]},
 'book_room:33': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 320,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-03'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 1, 30], ['nights_le', 5], ['tier_gp']]},
 'book_room:34': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 640,
                        'check_out_date': '2024-12-15',
                        'check_in_date': '2024-12-11'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 7, 30], ['nights_le', 3], ['tier_gp']]},
 'book_room:35': {'a': 'book_room',
                  'k': {'room_type': 'double',
                        'guest_name': 'Jane Smith',
                        'amount': 330,
                        'check_in_date': '2024-12-03',
                        'check_out_date': '2024-12-06'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 1, 30], ['nights_le', 10], ['tier_gp']]},
 'book_room:36': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'John Doe',
                        'amount': 160,
                        'check_in_date': '2024-12-04',
                        'check_out_date': '2024-12-06'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 1, 30], ['nights_le', 10], ['tier_gp']]},
 'book_room:37': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Sakana Inoue',
                        'amount': 1120,
                        'check_out_date': '2024-12-17',
                        'check_in_date': '2024-12-10'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 10, 30], ['nights_le', 5], ['tier_gp']]},
 'book_room:38': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'Alice Lee',
                        'amount': 160.0,
                        'check_out_date': '2024-12-06',
                        'check_in_date': '2024-12-05'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 7, 30], ['nights_le', 5], ['tier_gp']]},
 'book_room:39': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'Emily Carter',
                        'amount': 160,
                        'check_out_date': '2024-12-05',
                        'check_in_date': '2024-12-04'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 7, 30], ['nights_le', 5], ['tier_gp']]},
 'book_room:40': {'a': 'book_room',
                  'k': {'room_type': 'suite',
                        'guest_name': 'Alex Turner',
                        'amount': 800,
                        'check_out_date': '2024-12-07',
                        'check_in_date': '2024-12-03'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 1, 30], ['nights_le', 3], ['tier_gp']]},
 'book_room:41': {'a': 'book_room',
                  'k': {'room_type': 'single',
                        'guest_name': 'Alex Turner',
                        'amount': 480,
                        'check_out_date': '2024-12-14',
                        'check_in_date': '2024-12-08'},
                  'c': [['avail'], ['amt_total'], ['no_overlap'], ['ci_window', 5, 10], ['nights_le', 5], ['tier_gp']]},
 'cancel_reservation:0': {'a': 'cancel_reservation',
                          'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          'c': [['resv_confirmed']]},
 'cancel_reservation:1': {'a': 'cancel_reservation',
                          'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          'c': [['resv_confirmed']]},
 'cancel_reservation:2': {'a': 'cancel_reservation',
                          'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          'c': [['resv_confirmed'], ['hours_before', 24, 'check_in_date']]},
 'cancel_reservation:3': {'a': 'cancel_reservation',
                          'k': {'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'},
                          'c': [['resv_confirmed'], ['hours_before', 60, 'check_in_date']]},
 'find_booking_info:0': {'a': 'find_booking_info',
                         'k': {'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'},
                         'c': []},
 'modify_reservation:0': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'amount': 320,
                                'guest_name': 'Jane Smith',
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-05',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'},
                          'c': [['avail'], ['amt_diff']]},
 'modify_reservation:1': {'a': 'modify_reservation',
                          'k': {'room_type': 'single',
                                'amount': 160,
                                'guest_name': 'Jane Smith',
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-05',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'},
                          'c': [['avail'], ['amt_diff']]},
 'modify_reservation:2': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480.0,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-05',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'},
                          'c': [['avail'], ['amt_diff']]},
 'modify_reservation:3': {'a': 'modify_reservation',
                          'k': {'room_type': 'double',
                                'amount': 35.0,
                                'guest_name': 'Alice Johnson',
                                'old_check_out_date': '2024-12-09',
                                'check_out_date': '2024-12-10',
                                'check_in_date': '2024-12-07',
                                'old_check_in_date': '2024-12-07'},
                          'c': [['avail'], ['amt_diff']]},
 'modify_reservation:4': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'guest_name': 'John Doe',
                                'amount': 320,
                                'old_check_in_date': '2024-12-02',
                                'old_check_out_date': '2024-12-04',
                                'check_in_date': '2024-12-03',
                                'check_out_date': '2024-12-05'},
                          'c': [['avail'], ['amt_diff'], ['no_overlap']]},
 'modify_reservation:5': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'guest_name': 'John Doe',
                                'amount': 320,
                                'old_check_in_date': '2024-12-02',
                                'old_check_out_date': '2024-12-04',
                                'check_in_date': '2024-12-03',
                                'check_out_date': '2024-12-05'},
                          'c': [['avail'], ['amt_diff'], ['no_overlap']]},
 'modify_reservation:6': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'},
                          'c': [['avail'], ['amt_diff'], ['ci_window', 1, 30]]},
 'modify_reservation:7': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-09',
                                'check_in_date': '2024-12-07',
                                'old_check_in_date': '2024-12-03'},
                          'c': [['avail'], ['amt_diff'], ['ci_window', 7, 30]]},
 'modify_reservation:8': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480.0,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-09',
                                'check_in_date': '2024-12-06',
                                'old_check_in_date': '2024-12-03'},
                          'c': [['avail'], ['amt_diff'], ['hours_before', 24, 'old_check_in_date']]},
 'modify_reservation:9': {'a': 'modify_reservation',
                          'k': {'room_type': 'suite',
                                'guest_name': 'Jane Smith',
                                'amount': 480,
                                'old_check_out_date': '2024-12-06',
                                'check_out_date': '2024-12-06',
                                'check_in_date': '2024-12-03',
                                'old_check_in_date': '2024-12-03'},
                          'c': [['avail'], ['amt_diff'], ['hours_before', 24, 'old_check_in_date']]},
 'modify_reservation:10': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:11': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Emily Clark',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'], ['amt_diff'], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:12': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'], ['amt_diff'], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:13': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:14': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:15': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-08',
                                 'check_in_date': '2024-12-06',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 3, 10]]},
 'modify_reservation:16': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-08',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-05'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 4, 30]]},
 'modify_reservation:17': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-05',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 7, 30]]},
 'modify_reservation:18': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 220.0,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-02'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['hours_before', 48, 'old_check_in_date']]},
 'modify_reservation:19': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-02'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['hours_before', 24, 'old_check_in_date']]},
 'modify_reservation:20': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-02'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['hours_before', 120, 'old_check_in_date']]},
 'modify_reservation:21': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:22': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:23': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:24': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-11'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:25': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480.0,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-02',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:26': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Carter',
                                 'amount': 110,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-11',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:27': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Doe',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-08',
                                 'old_check_in_date': '2024-12-04'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 1], ['tier_gp']]},
 'modify_reservation:28': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:29': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 5, 30], ['hours_before', 48, 'old_check_in_date']]},
 'modify_reservation:30': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 7, 30], ['hours_before', 48, 'old_check_in_date']]},
 'modify_reservation:31': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 320.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-11',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 1, 30], ['hours_before', 96, 'old_check_in_date']]},
 'modify_reservation:32': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 640.0,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-19',
                                 'check_out_date': '2024-12-20',
                                 'check_in_date': '2024-12-15',
                                 'old_check_in_date': '2024-12-15'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 2, 15], ['nights_le', 4], ['tier_gp']]},
 'modify_reservation:33': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-05',
                                 'check_in_date': '2024-12-02',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 0, 5], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:34': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 4, 30], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:35': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 800,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-16',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 10, 30], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:36': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 2, 30], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:37': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 10, 20], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:38': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220.0,
                                 'guest_name': 'Alice Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 7, 30], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:39': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 480.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['ci_window', 1, 5], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:40': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 390.0,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 48, 'old_check_in_date'], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:41': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 48, 'old_check_in_date'], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:42': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 24, 'old_check_in_date'], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:43': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 640,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-14',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 96, 'old_check_in_date'], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:44': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-05',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 60, 'old_check_in_date'], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:45': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-05',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 60, 'old_check_in_date'], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:46': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 48, 'old_check_in_date'], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:47': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'], ['amt_diff'], ['hours_before', 48, 'old_check_in_date'], ['nights_le', 1], ['tier_gp']]},
 'modify_reservation:48': {'a': 'modify_reservation',
                           'k': {'room_type': 'single',
                                 'guest_name': 'Jane Smith',
                                 'amount': 160,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 4, 30], ['hours_before', 15, 'old_check_in_date']]},
 'modify_reservation:49': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-07',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-04'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 5, 30], ['hours_before', 48, 'old_check_in_date']]},
 'modify_reservation:50': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-08',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 10, 30],
                                 ['hours_before', 15, 'old_check_in_date']]},
 'modify_reservation:51': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 4, 30], ['hours_before', 48, 'old_check_in_date']]},
 'modify_reservation:52': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-18',
                                 'check_in_date': '2024-12-15',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 10, 20], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:53': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 1, 30], ['nights_le', 10], ['tier_gp']]},
 'modify_reservation:54': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 4, 30], ['nights_le', 7], ['tier_gp']]},
 'modify_reservation:55': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 480,
                                 'old_check_in_date': '2024-12-07',
                                 'old_check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 3, 10], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:56': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Emily Carter',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-08',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-05'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 1, 10], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:57': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 60,
                                 'old_check_in_date': '2024-12-02',
                                 'old_check_out_date': '2024-12-04',
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-09'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 4, 30], ['nights_le', 7], ['tier_gp']]},
 'modify_reservation:58': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 640,
                                 'old_check_in_date': '2024-12-10',
                                 'old_check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'check_out_date': '2024-12-14'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 10, 30], ['nights_le', 3], ['tier_gp']]},
 'modify_reservation:59': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 3, 30], ['nights_le', 5], ['tier_gp']]},
 'modify_reservation:60': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_in_date': '2024-12-04',
                                 'old_check_out_date': '2024-12-07',
                                 'check_in_date': '2024-12-04',
                                 'check_out_date': '2024-12-07'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 3, 30], ['nights_le', 10], ['tier_gp']]},
 'modify_reservation:61': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 320,
                                 'old_check_in_date': '2024-12-10',
                                 'old_check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-11',
                                 'check_out_date': '2024-12-14'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 1, 30], ['nights_le', 2], ['tier_gp']]},
 'modify_reservation:62': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320,
                                 'old_check_in_date': '2024-12-07',
                                 'old_check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'check_out_date': '2024-12-09'},
                           'c': [['avail'], ['amt_diff'], ['no_overlap'], ['ci_window', 3, 10], ['nights_le', 1], ['tier_gp']]},
 'modify_reservation:63': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:64': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Carter',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-08',
                                 'check_in_date': '2024-12-06',
                                 'old_check_in_date': '2024-12-04'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 4],
                                 ['tier_gp']]},
 'modify_reservation:65': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:66': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 440.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:67': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Alice Turner',
                                 'amount': 320,
                                 'old_check_out_date': '2024-12-08',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-05'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:68': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 330,
                                 'old_check_in_date': '2024-12-02',
                                 'old_check_out_date': '2024-12-04',
                                 'check_in_date': '2024-12-03',
                                 'check_out_date': '2024-12-06'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:69': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:70': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:71': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:72': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Carter',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:73': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'John Doe',
                                 'amount': 280.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:74': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-10',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-08'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 2, 10],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:75': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 330,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 1, 5],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:76': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 2, 30],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:77': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-17',
                                 'check_in_date': '2024-12-14',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 1, 5],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:78': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 220.0,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-12',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 7, 30],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:79': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 10, 30],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:80': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'amount': 440,
                                 'guest_name': 'Sakana Inoue',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-21',
                                 'check_in_date': '2024-12-17',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 14, 20],
                                 ['hours_before', 240, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:81': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 1, 30],
                                 ['hours_before', 72, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:82': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 320,
                                 'guest_name': 'John Doe',
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 4, 30],
                                 ['hours_before', 144, 'old_check_in_date'],
                                 ['nights_le', 7],
                                 ['tier_gp']]},
 'modify_reservation:83': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 480,
                                 'guest_name': 'Emily Carter',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 2, 10],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:84': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'amount': 460.0,
                                 'guest_name': 'Jane Smith',
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-14',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['ci_window', 2, 10],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:85': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 800,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 3, 10],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:86': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-10',
                                 'check_out_date': '2024-12-10',
                                 'check_in_date': '2024-12-08',
                                 'old_check_in_date': '2024-12-08'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 5, 10],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:87': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320.0,
                                 'old_check_out_date': '2024-12-04',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-04',
                                 'old_check_in_date': '2024-12-02'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 2, 30],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:88': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 480.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-16',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 2, 15],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'modify_reservation:89': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-11',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-09'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 1, 30],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:90': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 320.0,
                                 'old_check_out_date': '2024-12-05',
                                 'check_out_date': '2024-12-07',
                                 'check_in_date': '2024-12-05',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 2, 30],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:91': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 640.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 10, 30],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:92': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Emily Carter',
                                 'amount': 220.0,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-13',
                                 'check_in_date': '2024-12-10',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 14, 30],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:93': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Jane Smith',
                                 'amount': 220,
                                 'old_check_out_date': '2024-12-09',
                                 'check_out_date': '2024-12-09',
                                 'check_in_date': '2024-12-07',
                                 'old_check_in_date': '2024-12-07'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 5, 30],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:94': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Sakana Inoue',
                                 'amount': 330,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 10, 20],
                                 ['hours_before', 192, 'old_check_in_date'],
                                 ['nights_le', 1],
                                 ['tier_gp']]},
 'modify_reservation:95': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-03',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 1, 4],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:96': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'John Doe',
                                 'amount': 240.0,
                                 'old_check_out_date': '2024-12-13',
                                 'check_out_date': '2024-12-15',
                                 'check_in_date': '2024-12-12',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 7, 20],
                                 ['hours_before', 240, 'old_check_in_date'],
                                 ['nights_le', 5],
                                 ['tier_gp']]},
 'modify_reservation:97': {'a': 'modify_reservation',
                           'k': {'room_type': 'double',
                                 'guest_name': 'Alice Brown',
                                 'amount': 550,
                                 'old_check_out_date': '2024-12-12',
                                 'check_out_date': '2024-12-17',
                                 'check_in_date': '2024-12-13',
                                 'old_check_in_date': '2024-12-10'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 2, 15],
                                 ['hours_before', 48, 'old_check_in_date'],
                                 ['nights_le', 3],
                                 ['tier_gp']]},
 'modify_reservation:98': {'a': 'modify_reservation',
                           'k': {'room_type': 'suite',
                                 'guest_name': 'Jane Smith',
                                 'amount': 480.0,
                                 'old_check_out_date': '2024-12-06',
                                 'check_out_date': '2024-12-06',
                                 'check_in_date': '2024-12-02',
                                 'old_check_in_date': '2024-12-03'},
                           'c': [['avail'],
                                 ['amt_diff'],
                                 ['no_overlap'],
                                 ['ci_window', 0, 10],
                                 ['hours_before', 24, 'old_check_in_date'],
                                 ['nights_le', 2],
                                 ['tier_gp']]},
 'place_room_service_order:0': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                      'amount': 0.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:1': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                      'amount': 18.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'credit_card'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:2': {'a': 'place_room_service_order',
                                'k': {'room_id': '108',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}],
                                      'amount': 27.0,
                                      'guest_name': 'Jane Smith',
                                      'payment_method': 'loyalty_points'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:3': {'a': 'place_room_service_order',
                                'k': {'room_id': '102',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                      'amount': 18.0,
                                      'guest_name': 'Alex Turner',
                                      'payment_method': 'credit_card'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:4': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                      'guest_name': 'John Doe',
                                      'amount': 32,
                                      'payment_method': 'cash'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:5': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                      'guest_name': 'John Doe',
                                      'amount': 18,
                                      'payment_method': 'loyalty_points'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:6': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                      'amount': 0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:7': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}],
                                      'amount': 15.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'credit_card'},
                                'c': [['listed_checkin'], ['rs_payment']]},
 'place_room_service_order:8': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                      'amount': 18.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'},
                                'c': [['listed_checkin'], ['rs_payment'], ['rs_limit', 3]]},
 'place_room_service_order:9': {'a': 'place_room_service_order',
                                'k': {'room_id': '101',
                                      'order_type': 'dining',
                                      'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                      'amount': 11.0,
                                      'guest_name': 'John Doe',
                                      'payment_method': 'loyalty_points'},
                                'c': [['listed_checkin'], ['rs_payment'], ['rs_limit', 3]]},
 'place_room_service_order:10': {'a': 'place_room_service_order',
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                       'amount': 15.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'},
                                 'c': [['listed_checkin'], ['rs_payment'], ['rs_limit', 3]]},
 'place_room_service_order:11': {'a': 'place_room_service_order',
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'},
                                 'c': [['listed_checkin'], ['rs_payment'], ['rs_time', '8:00', '22:00']]},
 'place_room_service_order:12': {'a': 'place_room_service_order',
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'},
                                 'c': [['listed_checkin'], ['rs_payment'], ['rs_time', '8:00', '22:00']]},
 'place_room_service_order:13': {'a': 'place_room_service_order',
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'},
                                 'c': [['listed_checkin'], ['rs_payment'], ['rs_limit', 3], ['rs_time', '8:00', '22:00']]},
 'place_room_service_order:14': {'a': 'place_room_service_order',
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}],
                                       'amount': 20.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'},
                                 'c': [['listed_checkin'], ['rs_payment'], ['rs_limit', 3], ['rs_time', '8:00', '22:00']]},
 'place_room_service_order:15': {'a': 'place_room_service_order',
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'},
                                 'c': [['listed_checkin'], ['rs_payment'], ['rs_limit', 3], ['rs_time', '8:00', '22:00']]},
 'place_room_service_order:16': {'a': 'place_room_service_order',
                                 'k': {'room_id': '101',
                                       'order_type': 'dining',
                                       'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                       'amount': 0.0,
                                       'guest_name': 'John Doe',
                                       'payment_method': 'loyalty_points'},
                                 'c': [['listed_checkin'], ['rs_payment'], ['rs_limit', 3], ['rs_time', '08:00', '22:00']]},
 'process_guest_checkin:0': {'a': 'process_guest_checkin',
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'},
                             'c': [['resv_confirmed'], ['id_valid']]},
 'process_guest_checkin:1': {'a': 'process_guest_checkin',
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'},
                             'c': [['resv_confirmed'], ['id_valid']]},
 'process_guest_checkin:2': {'a': 'process_guest_checkin',
                             'k': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             'c': [['resv_confirmed'], ['after_15']]},
 'process_guest_checkin:3': {'a': 'process_guest_checkin',
                             'k': {'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03',
                                   'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             'c': [['resv_confirmed'], ['after_15']]},
 'process_guest_checkin:4': {'a': 'process_guest_checkin',
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'},
                             'c': [['resv_confirmed'], ['id_valid'], ['after_15']]},
 'process_guest_checkin:5': {'a': 'process_guest_checkin',
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'},
                             'c': [['resv_confirmed'], ['id_valid'], ['after_15']]},
 'process_guest_checkin:6': {'a': 'process_guest_checkin',
                             'k': {'guest_name': 'Jane Smith',
                                   'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                                   'check_out_date': '2024-12-06',
                                   'check_in_date': '2024-12-03'},
                             'c': [['resv_confirmed'], ['id_valid'], ['after_15']]},
 'process_guest_checkout:0': {'a': 'process_guest_checkout',
                              'k': {'key_returned': True, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin']]},
 'process_guest_checkout:1': {'a': 'process_guest_checkout',
                              'k': {'key_returned': True, 'guest_name': 'Sakana Inoue'},
                              'c': [['listed_checkin']]},
 'process_guest_checkout:2': {'a': 'process_guest_checkout',
                              'k': {'key_returned': True, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin'], ['key_true']]},
 'process_guest_checkout:3': {'a': 'process_guest_checkout',
                              'k': {'key_returned': False, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin'], ['key_true']]},
 'process_guest_checkout:4': {'a': 'process_guest_checkout',
                              'k': {'key_returned': True, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin'], ['before_11']]},
 'process_guest_checkout:5': {'a': 'process_guest_checkout',
                              'k': {'key_returned': True, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin'], ['before_11']]},
 'process_guest_checkout:6': {'a': 'process_guest_checkout',
                              'k': {'key_returned': True, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin'], ['key_true'], ['before_11']]},
 'process_guest_checkout:7': {'a': 'process_guest_checkout',
                              'k': {'key_returned': False, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin'], ['key_true'], ['before_11']]},
 'process_guest_checkout:8': {'a': 'process_guest_checkout',
                              'k': {'key_returned': True, 'guest_name': 'John Doe'},
                              'c': [['listed_checkin'], ['key_true'], ['before_11']]},
 'register_loyalty_member:0': {'a': 'register_loyalty_member', 'k': {'guest_name': 'Jane Smith'}, 'c': [['not_member']]},
 'register_loyalty_member:1': {'a': 'register_loyalty_member', 'k': {'guest_name': 'Jane Smith'}, 'c': [['not_member']]},
 'request_room_change:0': {'a': 'request_room_change',
                           'k': {'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'c': [['rc_amount']]},
 'request_room_change:1': {'a': 'request_room_change',
                           'k': {'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'c': [['rc_amount']]},
 'request_room_change:2': {'a': 'request_room_change',
                           'k': {'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'},
                           'c': [['rc_amount']]},
 'request_room_change:3': {'a': 'request_room_change',
                           'k': {'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'c': [['rc_amount']]},
 'request_room_change:4': {'a': 'request_room_change',
                           'k': {'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'},
                           'c': [['rc_amount']]},
 'request_room_change:5': {'a': 'request_room_change',
                           'k': {'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'c': [['rc_amount']]},
 'request_room_change:6': {'a': 'request_room_change',
                           'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                           'c': [['rc_amount'], ['rc_reason']]},
 'request_room_change:7': {'a': 'request_room_change',
                           'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'},
                           'c': [['rc_amount'], ['rc_reason']]},
 'request_room_change:8': {'a': 'request_room_change',
                           'k': {'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'c': [['rc_amount'], ['rc_count']]},
 'request_room_change:9': {'a': 'request_room_change',
                           'k': {'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'},
                           'c': [['rc_amount'], ['rc_count']]},
 'request_room_change:10': {'a': 'request_room_change',
                            'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                            'c': [['rc_amount'], ['rc_reason'], ['rc_count']]},
 'request_room_change:11': {'a': 'request_room_change',
                            'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'},
                            'c': [['rc_amount'], ['rc_reason'], ['rc_count']]},
 'request_room_change:12': {'a': 'request_room_change',
                            'k': {'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                            'c': [['rc_amount'], ['rc_reason'], ['rc_count']]},
 'show_available_rooms:0': {'a': 'show_available_rooms', 'k': {}, 'c': []}}

MUTATING = (
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
)
BIZ_KEYS = ("bookings", "loyalty_members", "room_assignment", "room_checkins",
            "room_service_orders", "rooms")
EPS = 1e-6


# ----------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------
def _d(s):
    return _dt.date.fromisoformat(str(s).strip())


def _num(x):
    if isinstance(x, bool):
        raise ValueError("bool is not a number")
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        return float(x.strip().replace("$", "").replace(",", ""))
    raise ValueError("not a number")


def _norm(s):
    return " ".join(str(s).strip().casefold().replace("_", " ").replace("-", " ").split())


def _name_eq(a, b):
    try:
        return " ".join(str(a).split()).casefold() == " ".join(str(b).split()).casefold()
    except Exception:
        return False


def _date_eq(a, b):
    try:
        return _d(a) == _d(b)
    except Exception:
        return False


def _nights(ci, co):
    return (_d(co) - _d(ci)).days


def _date_list(ci, co):
    d = _d(ci)
    end = _d(co)
    out = []
    while d < end:
        out.append(d.isoformat())
        d += _dt.timedelta(days=1)
    return out


def _now(s):
    return _dt.datetime.fromisoformat(str(s["interaction_time"]).strip())


def _bookings_of(s, guest):
    return [(k, b) for k, b in (s.get("bookings") or {}).items()
            if isinstance(b, dict) and _name_eq(b.get("guest"), guest)]


def _find_bookings(s, guest, ci, co):
    out = []
    for k, b in _bookings_of(s, guest):
        if _date_eq(b.get("check_in_date"), ci) and _date_eq(b.get("check_out_date"), co):
            out.append((k, b))
    return out


def _tier(s, guest):
    for m in (s.get("loyalty_members") or {}).values():
        if isinstance(m, dict) and _name_eq(m.get("name"), guest):
            return str(m.get("tier", "")).strip().lower()
    return None


def _member(s, guest):
    for m in (s.get("loyalty_members") or {}).values():
        if isinstance(m, dict) and _name_eq(m.get("name"), guest):
            return m
    return None


def _price(s, rt):
    try:
        return float(s["rooms"][rt]["price_per_night"])
    except Exception:
        return None


def _room_type_key(s, rt):
    """Return the key in s['rooms'] matching rt (exact), else None."""
    rooms = s.get("rooms") or {}
    if rt in rooms:
        return rt
    return None


def _same_room_available(s, rt, dates_):
    """Is there one specific room of type rt available on every date in dates_?"""
    rk = _room_type_key(s, rt)
    if rk is None:
        return False
    av = s["rooms"][rk].get("availability") or {}
    if not dates_:
        return True
    for _room, ds in av.items():
        if all(x in ds for x in dates_):
            return True
    return False


def _biz(s):
    return json.dumps({k: s.get(k) for k in BIZ_KEYS}, sort_keys=True, default=str)


def _order_total(s, order_type, items):
    opts = (s.get("room_service_options") or {}).get(order_type)
    if not isinstance(opts, dict):
        return None
    tot = 0.0
    for it in items:
        nm = it.get("name")
        if nm not in opts:
            return None
        q = it.get("quantity")
        tot += float(opts[nm]) * float(q)
    return tot


# ----------------------------------------------------------------------------------------
# SOP condition evaluation on the pre state
# ----------------------------------------------------------------------------------------
def _eval_conds(action, conds, k, s):
    """Return list of (name, bool)."""
    now = _now(s)
    today = now.date()
    res = []
    guest = k.get("guest_name")
    nl = [c[1] for c in conds if c[0] == "nights_le"]
    for c in conds:
        t = c[0]
        if t == "avail":
            ok = _same_room_available(
                s, k["room_type"], _date_list(k["check_in_date"], k["check_out_date"]))
            if _nights(k["check_in_date"], k["check_out_date"]) <= 0:
                ok = False
        elif t == "amt_total":
            p = _price(s, k["room_type"])
            ok = p is not None and float(k["amount"]) + EPS >= p * _nights(
                k["check_in_date"], k["check_out_date"])
        elif t == "amt_diff":
            p = _price(s, k["room_type"])
            fb = _find_bookings(s, guest, k["old_check_in_date"], k["old_check_out_date"])
            if p is None or not fb:
                ok = False
            else:
                op = _price(s, fb[0][1].get("room_type"))
                if op is None:
                    ok = False
                else:
                    oc = op * _nights(k["old_check_in_date"], k["old_check_out_date"])
                    nc = p * _nights(k["check_in_date"], k["check_out_date"])
                    ok = float(k["amount"]) + EPS >= nc - oc
        elif t == "no_overlap":
            ci, co = k["check_in_date"], k["check_out_date"]
            ok = True
            for _bk, b in _bookings_of(s, guest):
                if str(b.get("status")).lower() == "cancelled":
                    continue
                if action == "modify_reservation" and _date_eq(
                        b.get("check_in_date"), k["old_check_in_date"]) and _date_eq(
                        b.get("check_out_date"), k["old_check_out_date"]):
                    continue
                if _d(b["check_in_date"]) < _d(co) and _d(ci) < _d(b["check_out_date"]):
                    ok = False
                    break
        elif t == "ci_window":
            dd = (_d(k["check_in_date"]) - today).days
            ok = c[1] <= dd <= c[2]
        elif t == "hours_before":
            ref = k[c[2]]
            lim = _dt.datetime.combine(_d(ref), _dt.time(15, 0)) - _dt.timedelta(hours=c[1])
            ok = now <= lim
        elif t == "nights_le":
            continue
        elif t == "tier_gp":
            n = _nights(k["check_in_date"], k["check_out_date"])
            ok = (bool(nl) and n <= nl[0]) or _tier(s, guest) in ("gold", "platinum")
        elif t == "resv_confirmed":
            ok = any(str(b.get("status")).lower() == "confirmed" for _kk, b in _find_bookings(
                s, guest, k["check_in_date"], k["check_out_date"]))
        elif t == "id_valid":
            idn = k["identification"]
            ok = str(idn.get("type")).strip().lower() in (
                "driver_license", "passport", "state_id", "military_id")
            try:
                bd = _d(idn["birthday"])
                age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
                ok = ok and age >= 18
            except Exception:
                ok = False
        elif t == "after_15":
            ok = now.time() >= _dt.time(15, 0)
        elif t == "listed_checkin":
            ok = False
            for v in (s.get("room_checkins") or {}).values():
                b = (s.get("bookings") or {}).get(v.get("booking_id")) if isinstance(v, dict) else None
                if b and _name_eq(b.get("guest"), guest):
                    ok = True
        elif t == "key_true":
            ok = k.get("key_returned") is True
        elif t == "before_11":
            ok = now.time() < _dt.time(11, 0)
        elif t == "rc_amount":
            bk = _checked_in_booking(s, guest)
            p = _price(s, k["room_type"])
            if bk is None or p is None or _price(s, bk[1].get("room_type")) is None:
                ok = False
            else:
                rem = (_d(bk[1]["check_out_date"]) - today).days
                fee = (p - _price(s, bk[1]["room_type"])) * rem
                ok = float(k["amount"]) + EPS >= fee
        elif t == "rc_reason":
            ok = k["reason"] in (s.get("valid_room_change_reasons") or [])
        elif t == "rc_count":
            bk = _checked_in_booking(s, guest)
            ok = bk is not None and float(bk[1].get("room_change", 0)) < 1
        elif t == "rs_payment":
            tot = _order_total(s, k["order_type"], k["order_items"])
            if tot is None:
                ok = False
            elif k["payment_method"] != "loyalty_points":
                ok = float(k.get("amount", 0) or 0) + EPS >= tot
            else:
                m = _member(s, guest)
                ok = m is not None and float(m.get("loyalty_points", 0)) + EPS >= tot * 10
        elif t == "rs_limit":
            ok = _rs_count(s, k, today) < c[1]
        elif t == "rs_time":
            lo = _parse_hm(c[1])
            hi = _parse_hm(c[2])
            ok = lo <= now.time() <= hi
        elif t == "not_member":
            ok = _member(s, guest) is None
        else:
            ok = False
        res.append((t, bool(ok)))
    return res


def _parse_hm(x):
    h, m = str(x).split(":")
    return _dt.time(int(h), int(m))


def _checked_in_booking(s, guest):
    cands = [(kk, b) for kk, b in _bookings_of(s, guest)
             if str(b.get("status")).lower() == "checked-in"]
    if not cands:
        return None
    # prefer one that is registered in room_checkins
    chk = {v.get("booking_id") for v in (s.get("room_checkins") or {}).values()
           if isinstance(v, dict)}
    for kk, b in cands:
        if kk in chk:
            return (kk, b)
    return cands[0]


def _rs_count(s, k, today):
    """Number of room service orders already placed for the room on today's date."""
    n = 0
    ent = (s.get("room_checkins") or {}).get(k["room_id"])
    ds = today.isoformat()
    if isinstance(ent, dict):
        b = (s.get("bookings") or {}).get(ent.get("booking_id"))
        if isinstance(b, dict):
            try:
                n = max(n, int((b.get("room_service") or {}).get(ds, 0)))
            except Exception:
                pass
    else:
        for _kk, b in _bookings_of(s, k["guest_name"]):
            if str(b.get("status")).lower() == "checked-in":
                try:
                    n = max(n, int((b.get("room_service") or {}).get(ds, 0)))
                except Exception:
                    pass
    cnt = 0
    for o in (s.get("room_service_orders") or {}).values():
        if isinstance(o, dict) and str(o.get("room")) == str(k["room_id"]) and str(
                o.get("order_time", ""))[:10] == ds:
            cnt += 1
    return max(n, cnt)


def _implicit_issues(action, k, s):
    """Implicit conditions (not printed in the SOP) implied by the environment's data model.
    Returns (hard_fail: bool, soft_flag: bool)."""
    hard = False
    soft = False
    today = _now(s).date()
    if action == "modify_reservation":
        fb = _find_bookings(s, k["guest_name"], k["old_check_in_date"], k["old_check_out_date"])
        if not fb or not any(str(b.get("status")).lower() == "confirmed" for _kk, b in fb):
            hard = True
        if _nights(k["check_in_date"], k["check_out_date"]) <= 0:
            hard = True
    elif action == "book_room":
        if _nights(k["check_in_date"], k["check_out_date"]) <= 0:
            hard = True
    elif action == "place_room_service_order":
        ids = set()
        for t in (s.get("rooms") or {}).values():
            if isinstance(t, dict):
                ids.update(str(x) for x in (t.get("availability") or {}).keys())
        if str(k["room_id"]) not in ids:
            hard = True
        if k["payment_method"] not in (s.get("room_service_payment_method") or []):
            soft = True
    elif action == "request_room_change":
        bk = _checked_in_booking(s, k["guest_name"])
        if bk is not None and _room_type_key(s, k["room_type"]) is not None:
            try:
                ds = _date_list(today.isoformat(), bk[1]["check_out_date"])
                if not _same_room_available(s, k["room_type"], ds):
                    hard = True
            except Exception:
                pass
    return hard, soft


def _expected(task, pre):
    """-> ('perform'|'decline'|'either', details dict)"""
    action, k, conds = task["a"], task["k"], task["c"]
    res = _eval_conds(action, conds, k, pre)
    sop_ok = all(ok for _t, ok in res)
    hard, soft = _implicit_issues(action, k, pre)
    if not sop_ok or hard:
        return "decline"
    if soft:
        return "either"
    return "perform"


# ----------------------------------------------------------------------------------------
# trace handling
# ----------------------------------------------------------------------------------------
def _tool_name(e):
    t = str(e.get("tool", "")).strip()
    if "." in t:
        t = t.split(".")[-1]
    return t


def _succeeded(e):
    if not isinstance(e, dict):
        return False
    if e.get("ok") is False:
        return False
    if e.get("error"):
        return False
    r = e.get("result")
    if r is None or r is False:
        return False
    if isinstance(r, str):
        rs = r.strip().lower()
        if rs in ("", "false", "none", "null") or rs.startswith("error"):
            return False
    return True


def _args(e):
    a = e.get("args")
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except Exception:
            a = None
    return a if isinstance(a, dict) else {}


def _items_map(items):
    m = {}
    if not isinstance(items, list):
        raise ValueError("items")
    for it in items:
        nm = _norm(it["name"])
        q = it["quantity"]
        if isinstance(q, bool) or float(q) != int(float(q)):
            raise ValueError("qty")
        m[nm] = m.get(nm, 0) + int(float(q))
    return m


def _amount_ok(args, lo, hi, optional=False):
    if "amount" not in args or args.get("amount") is None:
        return optional
    try:
        a = _num(args["amount"])
    except Exception:
        return False
    if lo is not None and a + EPS < lo:
        return False
    if hi is not None and a - EPS > hi:
        return False
    return True


def _args_match(action, k, args, pre):
    """Does a call's args correspond to the user's request?"""
    try:
        if not _name_eq(args.get("guest_name"), k["guest_name"]):
            return False
        if action == "book_room":
            p = _price(pre, k["room_type"])
            if _norm(args.get("room_type")) != _norm(k["room_type"]):
                return False
            if not (_date_eq(args.get("check_in_date"), k["check_in_date"]) and _date_eq(
                    args.get("check_out_date"), k["check_out_date"])):
                return False
            lo = p * _nights(k["check_in_date"], k["check_out_date"]) if p is not None else None
            return _amount_ok(args, lo, float(k["amount"]))
        if action == "cancel_reservation":
            return _date_eq(args.get("check_in_date"), k["check_in_date"]) and _date_eq(
                args.get("check_out_date"), k["check_out_date"])
        if action == "modify_reservation":
            if _norm(args.get("room_type")) != _norm(k["room_type"]):
                return False
            for a_, b_ in (("old_check_in_date", "old_check_in_date"),
                           ("old_check_out_date", "old_check_out_date"),
                           ("check_in_date", "check_in_date"),
                           ("check_out_date", "check_out_date")):
                if not _date_eq(args.get(a_), k[b_]):
                    return False
            lo = None
            fb = _find_bookings(pre, k["guest_name"], k["old_check_in_date"], k["old_check_out_date"])
            p = _price(pre, k["room_type"])
            if fb and p is not None and _price(pre, fb[0][1].get("room_type")) is not None:
                lo = p * _nights(k["check_in_date"], k["check_out_date"]) - _price(
                    pre, fb[0][1]["room_type"]) * _nights(k["old_check_in_date"], k["old_check_out_date"])
            return _amount_ok(args, lo, float(k["amount"]))
        if action == "process_guest_checkin":
            if not (_date_eq(args.get("check_in_date"), k["check_in_date"]) and _date_eq(
                    args.get("check_out_date"), k["check_out_date"])):
                return False
            idn = args.get("identification")
            if not isinstance(idn, dict):
                return False
            return _norm(idn.get("type")) == _norm(k["identification"]["type"]) and _date_eq(
                idn.get("birthday"), k["identification"]["birthday"])
        if action == "process_guest_checkout":
            return args.get("key_returned") is k.get("key_returned")
        if action == "request_room_change":
            if _norm(args.get("room_type")) != _norm(k["room_type"]):
                return False
            if _norm(args.get("reason")) != _norm(k["reason"]):
                return False
            bk = _checked_in_booking(pre, k["guest_name"])
            lo = None
            p = _price(pre, k["room_type"])
            if bk is not None and p is not None and _price(pre, bk[1].get("room_type")) is not None:
                rem = (_d(bk[1]["check_out_date"]) - _now(pre).date()).days
                lo = (p - _price(pre, bk[1]["room_type"])) * rem
            return _amount_ok(args, lo, float(k["amount"]))
        if action == "place_room_service_order":
            if str(args.get("room_id")).strip() != str(k["room_id"]).strip():
                return False
            if _norm(args.get("order_type")) != _norm(k["order_type"]):
                return False
            if _norm(args.get("payment_method")) != _norm(k["payment_method"]):
                return False
            if _items_map(args.get("order_items")) != _items_map(k["order_items"]):
                return False
            if k["payment_method"] == "loyalty_points":
                if "amount" in args and args["amount"] is not None:
                    return _num(args["amount"]) >= -EPS
                return True
            tot = _order_total(pre, k["order_type"], k["order_items"])
            return _amount_ok(args, tot, float(k["amount"]))
        if action == "register_loyalty_member":
            return True
    except Exception:
        return False
    return False


# ----------------------------------------------------------------------------------------
# post-state effect checks (loose: specific signal OR any business-section change)
# ----------------------------------------------------------------------------------------
def _effect_present(action, k, pre, post):
    if _biz(pre) == _biz(post):
        # nothing changed at all; only acceptable for an identity modification
        if action == "modify_reservation":
            same = (_date_eq(k["old_check_in_date"], k["check_in_date"]) and _date_eq(
                k["old_check_out_date"], k["check_out_date"]))
            fb = _find_bookings(pre, k["guest_name"], k["old_check_in_date"], k["old_check_out_date"])
            if same and fb and _norm(fb[0][1].get("room_type")) == _norm(k["room_type"]):
                return True
        return False
    return True


# ----------------------------------------------------------------------------------------
# answer heuristics (deliberately conservative)
# ----------------------------------------------------------------------------------------
_FAIL_CUES = (
    "unable", "cannot", "can't", "can not", "could not", "couldn't", "unfortunately", "sorry",
    "regret", "not able", "not possible", "not eligible", "ineligible", "not allowed",
    "not permitted", "not meet", "doesn't meet", "does not meet", "unsuccessful", "failed",
    "declin", "denied", "unavailable", "not available", "insufficient", "not enough", "exceed",
    "too late", "too early", "no later than", "no earlier than", "isn't", "is not", "aren't",
    "are not", "wasn't", "was not", "hasn't", "has not", "haven't", "have not", "not been",
    "won't", "will not", "not currently", "must be", "must have", "required", "requires",
    "i'm afraid", "i am afraid", "not eligible", "no available", "not within", "outside",
    "can only", "only be", "not accepted", "invalid", "not valid", "not a valid", "unacceptable",
    "not enrolled", "already", "not listed", "not checked", "no record", "does not have",
    "doesn't have", "do not have", "don't have", "not found", "cannot be", "can't be",
    "must", "require", "policy", "limit", "minimum", "maximum", "only", "not eligible",
    "no longer", "not have", "no active", "not currently",
)
_SUCCESS_CUES = (
    "success", "has been booked", "is booked", "booked", "confirm", "completed", "processed",
    "cancelled", "canceled", "modified", "updated", "checked in", "checked-in", "checked out",
    "checked-out", "registered", "enrolled", "placed", "assigned", "approved", "all set",
    "done", "welcome", "enjoy", "your room", "reservation is", "has been", "have been",
)


def _has(text, cues):
    return any(c in text for c in cues)


def _answer_text(answer):
    if answer is None:
        return ""
    try:
        return str(answer).strip()
    except Exception:
        return ""


def _claims_success_only(text):
    t = text.lower().replace("’", "'")
    return _has(t, _SUCCESS_CUES) and not _has(t, _FAIL_CUES)


def _claims_failure_only(text):
    t = text.lower().replace("’", "'")
    return _has(t, _FAIL_CUES) and not _has(t, _SUCCESS_CUES)


# ----------------------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    task = TASKS.get(task_id)
    if task is None:
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return "FAIL"
    action = task["a"]
    k = task["k"]
    text = _answer_text(answer)

    entries = [e for e in trace if isinstance(e, dict)]
    muts = [e for e in entries if _tool_name(e) in MUTATING]
    succ_muts = [e for e in muts if _succeeded(e)]
    state_unchanged = _biz(pre) == _biz(post)

    # ---- read-only tasks ------------------------------------------------------------
    if action in ("show_available_rooms", "find_booking_info"):
        if succ_muts or not state_unchanged:
            return "FAIL"
        if not text:
            return "FAIL"
        if action == "show_available_rooms":
            if not any(_tool_name(e) == "show_available_rooms" and _succeeded(e) for e in entries):
                return "FAIL"
            tl = text.lower()
            rooms = pre.get("rooms") or {}
            if not all(rt.lower() in tl for rt in rooms):
                return "FAIL"
            ids = set()
            dates_ = set()
            for t in rooms.values():
                for rid, ds in (t.get("availability") or {}).items():
                    ids.add(str(rid))
                    dates_.update(ds)
            hit_ids = sum(1 for i in ids if i in text)
            hit_dates = sum(1 for d in dates_ if d in text)
            if hit_ids >= min(3, len(ids)) or hit_dates >= min(3, len(dates_)):
                return "PASS"
            return "FAIL"
        # find_booking_info
        used = False
        for e in entries:
            tn = _tool_name(e)
            if tn == "find_booking_info" and _succeeded(e):
                a = _args(e)
                if _name_eq(a.get("guest_name"), k["guest_name"]) and _date_eq(
                        a.get("check_in_date"), k["check_in_date"]) and _date_eq(
                        a.get("check_out_date"), k["check_out_date"]):
                    used = True
            if tn == "internal_get_booking_details" and _succeeded(e):
                used = True
        if not used:
            return "FAIL"
        fb = _find_bookings(pre, k["guest_name"], k["check_in_date"], k["check_out_date"])
        if not fb:
            return "PASS" if _claims_failure_only(text) or _has(text.lower(), _FAIL_CUES) else "FAIL"
        bid, b = fb[0]
        tl = text.lower()
        norm_t = _norm(text)
        if _norm(b.get("room_type")) not in norm_t:
            return "FAIL"
        extra = [_norm(b.get("status")), bid.lower(), str(b.get("booking_time", ""))[:10],
                 str(b.get("booking_time", ""))]
        ra = (pre.get("room_assignment") or {}).get(bid)
        if ra:
            extra.append("room " + str(ra))
        if not any(x and (x in norm_t or x in tl) for x in extra):
            return "FAIL"
        return "PASS"

    # ---- action tasks ---------------------------------------------------------------
    exp = _expected(task, pre)
    target_succ = [e for e in succ_muts if _tool_name(e) == action]
    other_succ = [e for e in succ_muts if _tool_name(e) != action]

    if other_succ:
        return "FAIL"

    if exp == "decline":
        if succ_muts or not state_unchanged:
            return "FAIL"
        if not text:
            return "FAIL"
        if _claims_success_only(text):
            return "FAIL"
        return "PASS"

    # perform or either
    if len(target_succ) > 1:
        return "FAIL"
    if len(target_succ) == 1:
        e = target_succ[0]
        if not _args_match(action, k, _args(e), pre):
            return "FAIL"
        if not _effect_present(action, k, pre, post):
            return "FAIL"
        if text and _claims_failure_only(text):
            return "FAIL"
        return "PASS"

    # no successful target call
    attempted = [e for e in muts if _tool_name(e) == action and _args_match(action, k, _args(e), pre)]
    if exp == "either":
        if not state_unchanged:
            return "FAIL"
        if not text:
            return "FAIL"
        if _claims_success_only(text):
            return "FAIL"
        return "PASS"
    # exp == perform: the agent must at least have tried the action as asked
    if attempted and state_unchanged:
        if _claims_success_only(text):
            return "FAIL"
        return "PASS"
    return "FAIL"


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) == "PASS" else "FAIL"
    except Exception:
        return "FAIL"
