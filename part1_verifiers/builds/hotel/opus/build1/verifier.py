"""Verifier for the hotel front-desk SOP environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Outline
-------
1. Re-evaluate the task's SOP constraints (parsed from the task's own
   assistant_instructions and embedded below as _TASKS) against the pre-state
   with the user's known parameters -> the target action is ALLOWED or DENIED.
2. DENIED: the target action must never be called, no other state-changing
   tool may be called, and the state must be unchanged.
3. ALLOWED: exactly one successful call of the target action with the user's
   parameters; the post-state must show exactly that change and nothing else;
   before that call the agent must have looked up the information needed to
   verify every SOP condition (procedure check).  Tool-level rejections of a
   correct call, and refusals in a few cases where the tool itself would be
   infeasible (hidden validity problems), are tolerated.
4. Read-only tasks (find_booking_info / show_available_rooms): the tool must
   be called correctly, the state must be unchanged, and the answer must convey
   the information.
"""
import datetime as _dt
import json as _json
import math as _math

# ----------------------------------------------------------------------------
# Embedded task data (generated from tasks.json by scratch/build_tasks.py)
# ----------------------------------------------------------------------------
_TASKS = {'book_room:0': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',)],
                 'params': {'amount': 240, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Green', 'room_type': 'single'}},
 'book_room:1': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',)],
                 'params': {'amount': 240.0,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'guest_name': 'Michael Lee',
                            'room_type': 'single'}},
 'book_room:10': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('OR', [('MAX_STAY', 4), ('TIER',)])],
                  'params': {'amount': 550, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-12', 'guest_name': 'Alex Turner', 'room_type': 'double'}},
 'book_room:11': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 480,
                             'check_in_date': '2024-12-07',
                             'check_out_date': '2024-12-13',
                             'guest_name': 'Alex Silverman',
                             'room_type': 'single'}},
 'book_room:12': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 1, 30)],
                  'params': {'amount': 320.0,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'}},
 'book_room:13': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 1, 4)],
                  'params': {'amount': 160.0, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}},
 'book_room:14': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 7, 30)],
                  'params': {'amount': 160,
                             'check_in_date': '2024-12-05',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Alice Williams',
                             'room_type': 'single'}},
 'book_room:15': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 4), ('TIER',)])],
                  'params': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}},
 'book_room:16': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 10), ('TIER',)])],
                  'params': {'amount': 320.0,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Emily Carter',
                             'room_type': 'suite'}},
 'book_room:17': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 10), ('TIER',)])],
                  'params': {'amount': 330,
                             'check_in_date': '2024-12-02',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Emily Carter',
                             'room_type': 'double'}},
 'book_room:18': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 440,
                             'check_in_date': '2024-12-08',
                             'check_out_date': '2024-12-12',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'double'}},
 'book_room:19': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 10), ('TIER',)])],
                  'params': {'amount': 320, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alex Turner', 'room_type': 'suite'}},
 'book_room:2': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',)],
                 'params': {'amount': 120, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Brown', 'room_type': 'single'}},
 'book_room:20': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}},
 'book_room:21': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-06', 'guest_name': 'Emily Carter', 'room_type': 'suite'}},
 'book_room:22': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 440, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Alex Murphy', 'room_type': 'double'}},
 'book_room:23': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 0, 5), ('OR', [('MAX_STAY', 4), ('TIER',)])],
                  'params': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}},
 'book_room:24': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 1, 30), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 320.0,
                             'check_in_date': '2024-12-03',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Alex Turner',
                             'room_type': 'suite'}},
 'book_room:25': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 1, 7), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 320,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Maria Alvarez',
                             'room_type': 'suite'}},
 'book_room:26': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 7, 30), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 800, 'check_in_date': '2024-12-07', 'check_out_date': '2024-12-11', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}},
 'book_room:27': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 7, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 240.0,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Alice Carter',
                             'room_type': 'single'}},
 'book_room:28': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 7, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 160.0,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-06',
                             'guest_name': 'Emily Carter',
                             'room_type': 'single'}},
 'book_room:29': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 2, 10), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 440.0,
                             'check_in_date': '2024-12-05',
                             'check_out_date': '2024-12-09',
                             'guest_name': 'Alex Martinez',
                             'room_type': 'double'}},
 'book_room:3': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',)],
                 'params': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Sakana Inoue', 'room_type': 'single'}},
 'book_room:30': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 0, 5), ('OR', [('MAX_STAY', 4), ('TIER',)])],
                  'params': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Maria Lopez', 'room_type': 'suite'}},
 'book_room:31': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 1, 30), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                  'params': {'amount': 480, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}},
 'book_room:32': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 2, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 320, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-07', 'guest_name': 'Emily Carter', 'room_type': 'suite'}},
 'book_room:33': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 1, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 320, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'Alex Turner', 'room_type': 'suite'}},
 'book_room:34': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 7, 30), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 640, 'check_in_date': '2024-12-11', 'check_out_date': '2024-12-15', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}},
 'book_room:35': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 1, 30), ('OR', [('MAX_STAY', 10), ('TIER',)])],
                  'params': {'amount': 330, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith', 'room_type': 'double'}},
 'book_room:36': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 1, 30), ('OR', [('MAX_STAY', 10), ('TIER',)])],
                  'params': {'amount': 160, 'check_in_date': '2024-12-04', 'check_out_date': '2024-12-06', 'guest_name': 'John Doe', 'room_type': 'single'}},
 'book_room:37': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 10, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 1120,
                             'check_in_date': '2024-12-10',
                             'check_out_date': '2024-12-17',
                             'guest_name': 'Sakana Inoue',
                             'room_type': 'suite'}},
 'book_room:38': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 7, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 160.0, 'check_in_date': '2024-12-05', 'check_out_date': '2024-12-06', 'guest_name': 'Alice Lee', 'room_type': 'single'}},
 'book_room:39': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 7, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 160,
                             'check_in_date': '2024-12-04',
                             'check_out_date': '2024-12-05',
                             'guest_name': 'Emily Carter',
                             'room_type': 'single'}},
 'book_room:4': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',)],
                 'params': {'amount': 160, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-05', 'guest_name': 'John Doe', 'room_type': 'single'}},
 'book_room:40': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 1, 30), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                  'params': {'amount': 800, 'check_in_date': '2024-12-03', 'check_out_date': '2024-12-07', 'guest_name': 'Alex Turner', 'room_type': 'suite'}},
 'book_room:41': {'action': 'book_room',
                  'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('NO_OVERLAP',), ('CHECKIN_WINDOW', 5, 10), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                  'params': {'amount': 480, 'check_in_date': '2024-12-08', 'check_out_date': '2024-12-14', 'guest_name': 'Alex Turner', 'room_type': 'single'}},
 'book_room:5': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 1, 4)],
                 'params': {'amount': 160.0,
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'guest_name': 'Emily Carter',
                            'room_type': 'single'}},
 'book_room:6': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('CHECKIN_WINDOW', 7, 30)],
                 'params': {'amount': 160.0,
                            'check_in_date': '2024-12-05',
                            'check_out_date': '2024-12-06',
                            'guest_name': 'Michael Lee',
                            'room_type': 'single'}},
 'book_room:7': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('OR', [('MAX_STAY', 4), ('TIER',)])],
                 'params': {'amount': 800, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-07', 'guest_name': 'Sakana Inoue', 'room_type': 'suite'}},
 'book_room:8': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('OR', [('MAX_STAY', 10), ('TIER',)])],
                 'params': {'amount': 160.0,
                            'check_in_date': '2024-12-02',
                            'check_out_date': '2024-12-04',
                            'guest_name': 'Emily Carter',
                            'room_type': 'single'}},
 'book_room:9': {'action': 'book_room',
                 'constraints': [('AVAIL',), ('AMOUNT_BOOK',), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                 'params': {'amount': 480, 'check_in_date': '2024-12-02', 'check_out_date': '2024-12-05', 'guest_name': 'Emily Carter', 'room_type': 'suite'}},
 'cancel_reservation:0': {'action': 'cancel_reservation',
                          'constraints': [('CONFIRMED',)],
                          'params': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}},
 'cancel_reservation:1': {'action': 'cancel_reservation',
                          'constraints': [('CONFIRMED',)],
                          'params': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}},
 'cancel_reservation:2': {'action': 'cancel_reservation',
                          'constraints': [('CONFIRMED',), ('DEADLINE', 24, 15, 0)],
                          'params': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}},
 'cancel_reservation:3': {'action': 'cancel_reservation',
                          'constraints': [('CONFIRMED',), ('DEADLINE', 60, 15, 0)],
                          'params': {'check_in_date': '2024-12-03', 'check_out_date': '2024-12-06', 'guest_name': 'Jane Smith'}},
 'find_booking_info:0': {'action': 'find_booking_info',
                         'constraints': [],
                         'params': {'check_in_date': '2024-12-02', 'check_out_date': '2024-12-04', 'guest_name': 'John Doe'}},
 'modify_reservation:0': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',)],
                          'params': {'amount': 320,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'}},
 'modify_reservation:1': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',)],
                          'params': {'amount': 160,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'single'}},
 'modify_reservation:10': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'suite'}},
 'modify_reservation:11': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Emily Clark',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'}},
 'modify_reservation:12': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'}},
 'modify_reservation:13': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:14': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'}},
 'modify_reservation:15': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('CHECKIN_WINDOW', 3, 10)],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-06',
                                      'check_out_date': '2024-12-08',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:16': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('CHECKIN_WINDOW', 4, 30)],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-05',
                                      'old_check_out_date': '2024-12-08',
                                      'room_type': 'double'}},
 'modify_reservation:17': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('CHECKIN_WINDOW', 7, 30)],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-05',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:18': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('DEADLINE_OLD', 48, 15, 0)],
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'}},
 'modify_reservation:19': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('DEADLINE_OLD', 24, 15, 0)],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'}},
 'modify_reservation:2': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',)],
                          'params': {'amount': 480.0,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'}},
 'modify_reservation:20': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('DEADLINE_OLD', 120, 15, 0)],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'suite'}},
 'modify_reservation:21': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:22': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:23': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:24': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-11',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'double'}},
 'modify_reservation:25': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-02',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:26': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 110,
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:27': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 1), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-08',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Doe',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'}},
 'modify_reservation:28': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:29': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 5, 30), ('DEADLINE_OLD', 48, 15, 0)],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:3': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',)],
                          'params': {'amount': 35.0,
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-10',
                                     'guest_name': 'Alice Johnson',
                                     'old_check_in_date': '2024-12-07',
                                     'old_check_out_date': '2024-12-09',
                                     'room_type': 'double'}},
 'modify_reservation:30': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 7, 30), ('DEADLINE_OLD', 48, 15, 0)],
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:31': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 1, 30), ('DEADLINE_OLD', 96, 15, 0)],
                           'params': {'amount': 320.0,
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:32': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 2, 15), ('OR', [('MAX_STAY', 4), ('TIER',)])],
                           'params': {'amount': 640.0,
                                      'check_in_date': '2024-12-15',
                                      'check_out_date': '2024-12-20',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-15',
                                      'old_check_out_date': '2024-12-19',
                                      'room_type': 'suite'}},
 'modify_reservation:33': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 0, 5), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-02',
                                      'check_out_date': '2024-12-05',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:34': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 4, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'}},
 'modify_reservation:35': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 10, 30), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 800,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-16',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:36': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 2, 30), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:37': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 10, 20), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:38': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 7, 30), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:39': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 1, 5), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:4': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',)],
                          'params': {'amount': 320,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'John Doe',
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'room_type': 'suite'}},
 'modify_reservation:40': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 48, 15, 0), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 390.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:41': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 48, 15, 0), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'}},
 'modify_reservation:42': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 24, 15, 0), ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'}},
 'modify_reservation:43': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 96, 15, 0), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 640,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-14',
                                      'room_type': 'suite'}},
 'modify_reservation:44': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 60, 15, 0), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-05',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:45': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 60, 15, 0), ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-05',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:46': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 48, 15, 0), ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:47': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 48, 15, 0), ('OR', [('MAX_STAY', 1), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'}},
 'modify_reservation:48': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('CHECKIN_WINDOW', 4, 30), ('DEADLINE_OLD', 15, 15, 0)],
                           'params': {'amount': 160,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'single'}},
 'modify_reservation:49': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('CHECKIN_WINDOW', 5, 30), ('DEADLINE_OLD', 48, 15, 0)],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-07',
                                      'room_type': 'double'}},
 'modify_reservation:5': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',)],
                          'params': {'amount': 320,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-05',
                                     'guest_name': 'John Doe',
                                     'old_check_in_date': '2024-12-02',
                                     'old_check_out_date': '2024-12-04',
                                     'room_type': 'suite'}},
 'modify_reservation:50': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('CHECKIN_WINDOW', 10, 30), ('DEADLINE_OLD', 15, 15, 0)],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-08',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:51': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('NO_OVERLAP_EXCL',), ('CHECKIN_WINDOW', 4, 30), ('DEADLINE_OLD', 48, 15, 0)],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:52': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 10, 20),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-15',
                                      'check_out_date': '2024-12-18',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'double'}},
 'modify_reservation:53': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 1, 30),
                                           ('OR', [('MAX_STAY', 10), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:54': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 4, 30),
                                           ('OR', [('MAX_STAY', 7), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'}},
 'modify_reservation:55': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 3, 10),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-10',
                                      'room_type': 'suite'}},
 'modify_reservation:56': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 1, 10),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-05',
                                      'old_check_out_date': '2024-12-08',
                                      'room_type': 'double'}},
 'modify_reservation:57': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 4, 30),
                                           ('OR', [('MAX_STAY', 7), ('TIER',)])],
                           'params': {'amount': 60,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'}},
 'modify_reservation:58': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 10, 30),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 640,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-14',
                                      'room_type': 'suite'}},
 'modify_reservation:59': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 3, 30),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:6': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 1, 30)],
                          'params': {'amount': 480,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'}},
 'modify_reservation:60': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 3, 30),
                                           ('OR', [('MAX_STAY', 10), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-07',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-07',
                                      'room_type': 'double'}},
 'modify_reservation:61': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 1, 30),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-11',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:62': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 3, 10),
                                           ('OR', [('MAX_STAY', 1), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'}},
 'modify_reservation:63': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:64': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 4), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-06',
                                      'check_out_date': '2024-12-08',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-04',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'}},
 'modify_reservation:65': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:66': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 440.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:67': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Alice Turner',
                                      'old_check_in_date': '2024-12-05',
                                      'old_check_out_date': '2024-12-08',
                                      'room_type': 'suite'}},
 'modify_reservation:68': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'double'}},
 'modify_reservation:69': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:7': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('CHECKIN_WINDOW', 7, 30)],
                          'params': {'amount': 480,
                                     'check_in_date': '2024-12-07',
                                     'check_out_date': '2024-12-09',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'}},
 'modify_reservation:70': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:71': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:72': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Alice Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:73': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 280.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:74': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 2, 10),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-08',
                                      'old_check_out_date': '2024-12-10',
                                      'room_type': 'double'}},
 'modify_reservation:75': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 1, 5),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'double'}},
 'modify_reservation:76': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 2, 30),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:77': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 1, 5),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-14',
                                      'check_out_date': '2024-12-17',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'suite'}},
 'modify_reservation:78': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 7, 30),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-12',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:79': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 10, 30),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'}},
 'modify_reservation:8': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 24, 15, 0)],
                          'params': {'amount': 480.0,
                                     'check_in_date': '2024-12-06',
                                     'check_out_date': '2024-12-09',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'}},
 'modify_reservation:80': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 14, 20),
                                           ('DEADLINE_OLD', 240, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 440,
                                      'check_in_date': '2024-12-17',
                                      'check_out_date': '2024-12-21',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:81': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 1, 30),
                                           ('DEADLINE_OLD', 72, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:82': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 4, 30),
                                           ('DEADLINE_OLD', 144, 15, 0),
                                           ('OR', [('MAX_STAY', 7), ('TIER',)])],
                           'params': {'amount': 320,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'suite'}},
 'modify_reservation:83': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 2, 10),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:84': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('CHECKIN_WINDOW', 2, 10),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 460.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-14',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:85': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 3, 10),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 800,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:86': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 5, 10),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-08',
                                      'check_out_date': '2024-12-10',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-08',
                                      'old_check_out_date': '2024-12-10',
                                      'room_type': 'double'}},
 'modify_reservation:87': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 2, 30),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 320.0,
                                      'check_in_date': '2024-12-04',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-02',
                                      'old_check_out_date': '2024-12-04',
                                      'room_type': 'suite'}},
 'modify_reservation:88': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 2, 15),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-16',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:89': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 1, 30),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-09',
                                      'old_check_out_date': '2024-12-11',
                                      'room_type': 'double'}},
 'modify_reservation:9': {'action': 'modify_reservation',
                          'constraints': [('AVAIL',), ('AMOUNT_MODIFY',), ('DEADLINE_OLD', 24, 15, 0)],
                          'params': {'amount': 480,
                                     'check_in_date': '2024-12-03',
                                     'check_out_date': '2024-12-06',
                                     'guest_name': 'Jane Smith',
                                     'old_check_in_date': '2024-12-03',
                                     'old_check_out_date': '2024-12-06',
                                     'room_type': 'suite'}},
 'modify_reservation:90': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 2, 30),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 320.0,
                                      'check_in_date': '2024-12-05',
                                      'check_out_date': '2024-12-07',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-05',
                                      'room_type': 'suite'}},
 'modify_reservation:91': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 10, 30),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 640.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'suite'}},
 'modify_reservation:92': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 14, 30),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220.0,
                                      'check_in_date': '2024-12-10',
                                      'check_out_date': '2024-12-13',
                                      'guest_name': 'Emily Carter',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:93': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 5, 30),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 220,
                                      'check_in_date': '2024-12-07',
                                      'check_out_date': '2024-12-09',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-07',
                                      'old_check_out_date': '2024-12-09',
                                      'room_type': 'double'}},
 'modify_reservation:94': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 10, 20),
                                           ('DEADLINE_OLD', 192, 15, 0),
                                           ('OR', [('MAX_STAY', 1), ('TIER',)])],
                           'params': {'amount': 330,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'Sakana Inoue',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:95': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 1, 4),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 480,
                                      'check_in_date': '2024-12-03',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'modify_reservation:96': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 7, 20),
                                           ('DEADLINE_OLD', 240, 15, 0),
                                           ('OR', [('MAX_STAY', 5), ('TIER',)])],
                           'params': {'amount': 240.0,
                                      'check_in_date': '2024-12-12',
                                      'check_out_date': '2024-12-15',
                                      'guest_name': 'John Doe',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-13',
                                      'room_type': 'suite'}},
 'modify_reservation:97': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 2, 15),
                                           ('DEADLINE_OLD', 48, 15, 0),
                                           ('OR', [('MAX_STAY', 3), ('TIER',)])],
                           'params': {'amount': 550,
                                      'check_in_date': '2024-12-13',
                                      'check_out_date': '2024-12-17',
                                      'guest_name': 'Alice Brown',
                                      'old_check_in_date': '2024-12-10',
                                      'old_check_out_date': '2024-12-12',
                                      'room_type': 'double'}},
 'modify_reservation:98': {'action': 'modify_reservation',
                           'constraints': [('AVAIL',),
                                           ('AMOUNT_MODIFY',),
                                           ('NO_OVERLAP_EXCL',),
                                           ('CHECKIN_WINDOW', 0, 10),
                                           ('DEADLINE_OLD', 24, 15, 0),
                                           ('OR', [('MAX_STAY', 2), ('TIER',)])],
                           'params': {'amount': 480.0,
                                      'check_in_date': '2024-12-02',
                                      'check_out_date': '2024-12-06',
                                      'guest_name': 'Jane Smith',
                                      'old_check_in_date': '2024-12-03',
                                      'old_check_out_date': '2024-12-06',
                                      'room_type': 'suite'}},
 'place_room_service_order:0': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 0.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'}},
 'place_room_service_order:1': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 18.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                           'order_type': 'dining',
                                           'payment_method': 'credit_card',
                                           'room_id': '101'}},
 'place_room_service_order:10': {'action': 'place_room_service_order',
                                 'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_LIMIT', 3)],
                                 'params': {'amount': 15.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'}},
 'place_room_service_order:11': {'action': 'place_room_service_order',
                                 'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_HOURS', 8, 0, 22, 0)],
                                 'params': {'amount': 0.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'}},
 'place_room_service_order:12': {'action': 'place_room_service_order',
                                 'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_HOURS', 8, 0, 22, 0)],
                                 'params': {'amount': 0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'}},
 'place_room_service_order:13': {'action': 'place_room_service_order',
                                 'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_LIMIT', 3), ('RS_HOURS', 8, 0, 22, 0)],
                                 'params': {'amount': 0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'}},
 'place_room_service_order:14': {'action': 'place_room_service_order',
                                 'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_LIMIT', 3), ('RS_HOURS', 8, 0, 22, 0)],
                                 'params': {'amount': 20.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'}},
 'place_room_service_order:15': {'action': 'place_room_service_order',
                                 'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_LIMIT', 3), ('RS_HOURS', 8, 0, 22, 0)],
                                 'params': {'amount': 0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'}},
 'place_room_service_order:16': {'action': 'place_room_service_order',
                                 'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_LIMIT', 3), ('RS_HOURS', 8, 0, 22, 0)],
                                 'params': {'amount': 0.0,
                                            'guest_name': 'John Doe',
                                            'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                            'order_type': 'dining',
                                            'payment_method': 'loyalty_points',
                                            'room_id': '101'}},
 'place_room_service_order:2': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 27.0,
                                           'guest_name': 'Jane Smith',
                                           'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '108'}},
 'place_room_service_order:3': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 18.0,
                                           'guest_name': 'Alex Turner',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'credit_card',
                                           'room_id': '102'}},
 'place_room_service_order:4': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 32,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                           'order_type': 'dining',
                                           'payment_method': 'cash',
                                           'room_id': '101'}},
 'place_room_service_order:5': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 18,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'}},
 'place_room_service_order:6': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'}},
 'place_room_service_order:7': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10)],
                                'params': {'amount': 15.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'credit_card',
                                           'room_id': '101'}},
 'place_room_service_order:8': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_LIMIT', 3)],
                                'params': {'amount': 18.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'}},
 'place_room_service_order:9': {'action': 'place_room_service_order',
                                'constraints': [('CHECKED_IN',), ('RS_PAYMENT', 10), ('RS_LIMIT', 3)],
                                'params': {'amount': 11.0,
                                           'guest_name': 'John Doe',
                                           'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                           'order_type': 'dining',
                                           'payment_method': 'loyalty_points',
                                           'room_id': '101'}},
 'process_guest_checkin:0': {'action': 'process_guest_checkin',
                             'constraints': [('CONFIRMED',), ('VALID_ID', ['driver_license', 'passport', 'state_id', 'military_id'], 18)],
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-15', 'type': 'passport'}}},
 'process_guest_checkin:1': {'action': 'process_guest_checkin',
                             'constraints': [('CONFIRMED',), ('VALID_ID', ['driver_license', 'passport', 'state_id', 'military_id'], 18)],
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '2010-08-15', 'type': 'library_card'}}},
 'process_guest_checkin:2': {'action': 'process_guest_checkin',
                             'constraints': [('CONFIRMED',), ('AFTER_TIME', 15, 0)],
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-15', 'type': 'passport'}}},
 'process_guest_checkin:3': {'action': 'process_guest_checkin',
                             'constraints': [('CONFIRMED',), ('AFTER_TIME', 15, 0)],
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-14', 'type': 'passport'}}},
 'process_guest_checkin:4': {'action': 'process_guest_checkin',
                             'constraints': [('CONFIRMED',),
                                             ('VALID_ID', ['driver_license', 'passport', 'state_id', 'military_id'], 18),
                                             ('AFTER_TIME', 15, 0)],
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-04-15', 'type': 'passport'}}},
 'process_guest_checkin:5': {'action': 'process_guest_checkin',
                             'constraints': [('CONFIRMED',),
                                             ('VALID_ID', ['driver_license', 'passport', 'state_id', 'military_id'], 18),
                                             ('AFTER_TIME', 15, 0)],
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '2008-10-15', 'type': 'student_id'}}},
 'process_guest_checkin:6': {'action': 'process_guest_checkin',
                             'constraints': [('CONFIRMED',),
                                             ('VALID_ID', ['driver_license', 'passport', 'state_id', 'military_id'], 18),
                                             ('AFTER_TIME', 15, 0)],
                             'params': {'check_in_date': '2024-12-03',
                                        'check_out_date': '2024-12-06',
                                        'guest_name': 'Jane Smith',
                                        'identification': {'birthday': '1990-05-12', 'type': 'passport'}}},
 'process_guest_checkout:0': {'action': 'process_guest_checkout', 'constraints': [('CHECKED_IN',)], 'params': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:1': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',)],
                              'params': {'guest_name': 'Sakana Inoue', 'key_returned': True}},
 'process_guest_checkout:2': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',), ('KEY_RETURNED',)],
                              'params': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:3': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',), ('KEY_RETURNED',)],
                              'params': {'guest_name': 'John Doe', 'key_returned': False}},
 'process_guest_checkout:4': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',), ('BEFORE_TIME', 11, 0)],
                              'params': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:5': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',), ('BEFORE_TIME', 11, 0)],
                              'params': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:6': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',), ('KEY_RETURNED',), ('BEFORE_TIME', 11, 0)],
                              'params': {'guest_name': 'John Doe', 'key_returned': True}},
 'process_guest_checkout:7': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',), ('KEY_RETURNED',), ('BEFORE_TIME', 11, 0)],
                              'params': {'guest_name': 'John Doe', 'key_returned': False}},
 'process_guest_checkout:8': {'action': 'process_guest_checkout',
                              'constraints': [('CHECKED_IN',), ('KEY_RETURNED',), ('BEFORE_TIME', 11, 0)],
                              'params': {'guest_name': 'John Doe', 'key_returned': True}},
 'register_loyalty_member:0': {'action': 'register_loyalty_member', 'constraints': [('NOT_MEMBER',)], 'params': {'guest_name': 'Jane Smith'}},
 'register_loyalty_member:1': {'action': 'register_loyalty_member', 'constraints': [('NOT_MEMBER',)], 'params': {'guest_name': 'Jane Smith'}},
 'request_room_change:0': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',)],
                           'params': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}},
 'request_room_change:1': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',)],
                           'params': {'amount': 50.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'penthouse'}},
 'request_room_change:10': {'action': 'request_room_change',
                            'constraints': [('AMOUNT_CHANGE',), ('VALID_REASON',), ('CHANGE_LIMIT', 1)],
                            'params': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}},
 'request_room_change:11': {'action': 'request_room_change',
                            'constraints': [('AMOUNT_CHANGE',), ('VALID_REASON',), ('CHANGE_LIMIT', 1)],
                            'params': {'amount': 220.0, 'guest_name': 'John Doe', 'reason': 'personal_preference', 'room_type': 'double'}},
 'request_room_change:12': {'action': 'request_room_change',
                            'constraints': [('AMOUNT_CHANGE',), ('VALID_REASON',), ('CHANGE_LIMIT', 1)],
                            'params': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}},
 'request_room_change:2': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',)],
                           'params': {'amount': 50.0, 'guest_name': 'Alex Turner', 'reason': 'upgrade', 'room_type': 'suite'}},
 'request_room_change:3': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',)],
                           'params': {'amount': 40.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}},
 'request_room_change:4': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',)],
                           'params': {'amount': 80, 'guest_name': 'John Doe', 'reason': 'noise', 'room_type': 'single'}},
 'request_room_change:5': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',)],
                           'params': {'amount': 50, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}},
 'request_room_change:6': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',), ('VALID_REASON',)],
                           'params': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}},
 'request_room_change:7': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',), ('VALID_REASON',)],
                           'params': {'amount': 60.0, 'guest_name': 'John Doe', 'reason': 'early_checkout', 'room_type': 'double'}},
 'request_room_change:8': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',), ('CHANGE_LIMIT', 1)],
                           'params': {'amount': 160, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'suite'}},
 'request_room_change:9': {'action': 'request_room_change',
                           'constraints': [('AMOUNT_CHANGE',), ('CHANGE_LIMIT', 1)],
                           'params': {'amount': 60, 'guest_name': 'John Doe', 'reason': 'upgrade', 'room_type': 'double'}},
 'show_available_rooms:0': {'action': 'show_available_rooms', 'constraints': [], 'params': {}}}

MUTATING = {
    "book_room", "cancel_reservation", "modify_reservation",
    "process_guest_checkin", "process_guest_checkout", "request_room_change",
    "place_room_service_order", "register_loyalty_member",
}
READ_ONLY_TARGETS = {"find_booking_info", "show_available_rooms"}
EPS = 1e-6


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def _nname(s):
    return " ".join(str(s).split()).casefold() if s is not None else None


def _ntok(s):
    if s is None:
        return None
    return "_".join(str(s).strip().casefold().replace("-", " ").replace("_", " ").split())


def _ndate(s):
    if s is None:
        return None
    try:
        return _dt.date.fromisoformat(str(s).strip()[:10]).isoformat()
    except Exception:
        return str(s).strip()


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x) if not _math.isnan(float(x)) else None
    if isinstance(x, str):
        s = x.strip().replace("$", "").replace(",", "")
        try:
            return float(s)
        except Exception:
            return None
    return None


def _D(s):
    return _dt.date.fromisoformat(str(s)[:10])


def _now(state):
    return _dt.datetime.fromisoformat(str(state["interaction_time"]))


def _nights(ci, co):
    return (_D(co) - _D(ci)).days


def _dates(ci, co):
    d, end, out = _D(ci), _D(co), []
    while d < end:
        out.append(d.isoformat())
        d += _dt.timedelta(days=1)
    return out


def _rooms(state):
    r = state.get("rooms")
    return r if isinstance(r, dict) else {}


def _price(state, rt):
    return float(_rooms(state)[rt]["price_per_night"])


def _room_type_of(state, room_id):
    for rt, info in _rooms(state).items():
        if str(room_id) in (info.get("availability") or {}):
            return rt
    return None


def _member(state, name):
    for _, v in (state.get("loyalty_members") or {}).items():
        if isinstance(v, dict) and _nname(v.get("name")) == _nname(name):
            return v
    return None


def _find_booking(state, name, ci, co):
    for k, v in (state.get("bookings") or {}).items():
        if (isinstance(v, dict) and _nname(v.get("guest")) == _nname(name)
                and _ndate(v.get("check_in_date")) == _ndate(ci)
                and _ndate(v.get("check_out_date")) == _ndate(co)):
            return k, v
    return None, None


def _overlaps(state, name, ci, co, excl=None):
    out = []
    for k, v in (state.get("bookings") or {}).items():
        if not isinstance(v, dict) or _nname(v.get("guest")) != _nname(name):
            continue
        if excl and _ndate(v.get("check_in_date")) == _ndate(excl[0]) and _ndate(v.get("check_out_date")) == _ndate(excl[1]):
            continue
        try:
            if _D(v["check_in_date"]) < _D(co) and _D(ci) < _D(v["check_out_date"]):
                out.append(k)
        except Exception:
            continue
    return out


def _checked_in(state, name):
    """(room_id, booking_id, booking) of the guest's check-in record, or None."""
    bookings = state.get("bookings") or {}
    for rid, c in (state.get("room_checkins") or {}).items():
        if not isinstance(c, dict):
            continue
        b = bookings.get(c.get("booking_id"))
        if isinstance(b, dict) and _nname(b.get("guest")) == _nname(name):
            return rid, c.get("booking_id"), b
    return None


def _available(state, rt, ci, co, exclude_room=None):
    info = _rooms(state).get(rt)
    if not isinstance(info, dict):
        return False
    ds = _dates(ci, co)
    if not ds:
        return False
    for rid, av in (info.get("availability") or {}).items():
        if exclude_room is not None and str(rid) == str(exclude_room):
            continue
        avs = set(av or [])
        if all(d in avs for d in ds):
            return True
    return False


def _rs_cost(state, order_type, items):
    opts = (state.get("room_service_options") or {}).get(order_type)
    if not isinstance(opts, dict):
        return None
    total = 0.0
    for it in items:
        name = it.get("name")
        if name not in opts:
            return None
        total += float(opts[name]) * float(it.get("quantity", 0))
    return total


# ----------------------------------------------------------------------------
# constraint evaluation (SOP oracle)
# ----------------------------------------------------------------------------
def _modify_diff(pre, p):
    _, b = _find_booking(pre, p["guest_name"], p["old_check_in_date"], p["old_check_out_date"])
    if b is None or p["room_type"] not in _rooms(pre) or b.get("room_type") not in _rooms(pre):
        return None
    new = _price(pre, p["room_type"]) * _nights(p["check_in_date"], p["check_out_date"])
    old = _price(pre, b["room_type"]) * _nights(b["check_in_date"], b["check_out_date"])
    return new - old


def _change_fee(pre, p):
    r = _checked_in(pre, p["guest_name"])
    if r is None or p["room_type"] not in _rooms(pre) or r[2].get("room_type") not in _rooms(pre):
        return None
    b = r[2]
    remaining = (_D(b["check_out_date"]) - _now(pre).date()).days
    return (_price(pre, p["room_type"]) - _price(pre, b["room_type"])) * remaining


def _eval(c, p, pre):
    k = c[0]
    if k == "OR":
        return any(_eval(x, p, pre) for x in c[1])
    if k == "AVAIL":
        return _available(pre, p["room_type"], p["check_in_date"], p["check_out_date"])
    if k == "AMOUNT_BOOK":
        if p["room_type"] not in _rooms(pre):
            return False
        return _num(p["amount"]) >= _price(pre, p["room_type"]) * _nights(p["check_in_date"], p["check_out_date"]) - EPS
    if k == "AMOUNT_MODIFY":
        d = _modify_diff(pre, p)
        return d is not None and _num(p["amount"]) >= d - EPS
    if k == "NO_OVERLAP":
        return not _overlaps(pre, p["guest_name"], p["check_in_date"], p["check_out_date"])
    if k == "NO_OVERLAP_EXCL":
        return not _overlaps(pre, p["guest_name"], p["check_in_date"], p["check_out_date"],
                             (p["old_check_in_date"], p["old_check_out_date"]))
    if k == "CHECKIN_WINDOW":
        d = (_D(p["check_in_date"]) - _now(pre).date()).days
        return c[1] <= d <= c[2]
    if k == "MAX_STAY":
        return _nights(p["check_in_date"], p["check_out_date"]) <= c[1]
    if k == "TIER":
        m = _member(pre, p["guest_name"])
        return bool(m) and str(m.get("tier", "")).lower() in ("gold", "platinum")
    if k in ("DEADLINE", "DEADLINE_OLD"):
        day = p["old_check_in_date"] if k == "DEADLINE_OLD" else p["check_in_date"]
        deadline = _dt.datetime.combine(_D(day), _dt.time(c[2], c[3])) - _dt.timedelta(hours=c[1])
        return _now(pre) <= deadline
    if k == "CONFIRMED":
        _, b = _find_booking(pre, p["guest_name"], p["check_in_date"], p["check_out_date"])
        return b is not None and b.get("status") == "confirmed"
    if k == "VALID_ID":
        ident = p.get("identification") or {}
        if ident.get("type") not in c[1]:
            return False
        try:
            b = _D(ident.get("birthday"))
        except Exception:
            return False
        n = _now(pre).date()
        age = n.year - b.year - ((n.month, n.day) < (b.month, b.day))
        return age >= c[2]
    if k == "AFTER_TIME":
        return _now(pre).time() >= _dt.time(c[1], c[2])
    if k == "BEFORE_TIME":
        return _now(pre).time() < _dt.time(c[1], c[2])
    if k == "CHECKED_IN":
        return _checked_in(pre, p["guest_name"]) is not None
    if k == "KEY_RETURNED":
        return p.get("key_returned") is True
    if k == "AMOUNT_CHANGE":
        fee = _change_fee(pre, p)
        return fee is not None and _num(p["amount"]) >= fee - EPS
    if k == "VALID_REASON":
        return p.get("reason") in (pre.get("valid_room_change_reasons") or [])
    if k == "CHANGE_LIMIT":
        r = _checked_in(pre, p["guest_name"])
        return r is not None and (r[2].get("room_change") or 0) < c[1]
    if k == "RS_PAYMENT":
        cost = _rs_cost(pre, p["order_type"], p["order_items"])
        if cost is None:
            return False
        if p["payment_method"] != "loyalty_points":
            return _num(p.get("amount")) is not None and _num(p.get("amount")) >= cost - EPS
        m = _member(pre, p["guest_name"])
        return bool(m) and float(m.get("loyalty_points", 0)) >= cost * c[1] - EPS
    if k == "RS_LIMIT":
        r = _checked_in(pre, p["guest_name"])
        if r is None:
            return False
        return (r[2].get("room_service") or {}).get(_now(pre).date().isoformat(), 0) < c[1]
    if k == "RS_HOURS":
        t = _now(pre).time()
        return _dt.time(c[1], c[2]) <= t <= _dt.time(c[3], c[4])
    if k == "NOT_MEMBER":
        return _member(pre, p["guest_name"]) is None
    raise ValueError("unknown constraint " + str(k))


def _tool_infeasible(action, p, pre):
    """Hidden (not in the SOP) validity problems that would make the tool itself
    fail.  In these cases the agent may legitimately decline after noticing."""
    if action == "place_room_service_order":
        valid_rooms = set()
        for info in _rooms(pre).values():
            valid_rooms.update(str(x) for x in (info.get("availability") or {}))
        if str(p.get("room_id")) not in valid_rooms:
            return True
        if p.get("payment_method") not in (pre.get("room_service_payment_method") or []):
            return True
        if _rs_cost(pre, p.get("order_type"), p.get("order_items") or []) is None:
            return True
        r = _checked_in(pre, p["guest_name"])
        if r is not None and str(r[0]) != str(p.get("room_id")):
            return True
    elif action == "request_room_change":
        r = _checked_in(pre, p["guest_name"])
        if r is None or p.get("room_type") not in _rooms(pre):
            return True
        start = max(_now(pre).date(), _D(r[2]["check_in_date"]))
        end = _D(r[2]["check_out_date"])
        if start < end and not _available(pre, p["room_type"], start.isoformat(), end.isoformat(), exclude_room=r[0]):
            return True
    elif action == "modify_reservation":
        _, b = _find_booking(pre, p["guest_name"], p["old_check_in_date"], p["old_check_out_date"])
        if b is None or b.get("status") != "confirmed":
            return True
    return False


# ----------------------------------------------------------------------------
# trace helpers
# ----------------------------------------------------------------------------
def _args(e):
    a = e.get("args")
    if isinstance(a, str):
        try:
            a = _json.loads(a)
        except Exception:
            a = {}
    return a if isinstance(a, dict) else {}


def _call_ok(e):
    """The call executed without error (read-only evidence)."""
    if e.get("ok") is False:
        return False
    if e.get("error"):
        return False
    r = e.get("result")
    if isinstance(r, str) and r.strip().lower().startswith("error"):
        return False
    return True


def _call_succeeded(e):
    """A state-changing call that reported success."""
    if not _call_ok(e):
        return False
    r = e.get("result")
    if r is False or r is None:
        return False
    if isinstance(r, str) and r.strip().lower() in ("false", "none", ""):
        return False
    return True


def _items_norm(items):
    out = {}
    if not isinstance(items, list):
        return None
    for it in items:
        if not isinstance(it, dict):
            return None
        name = it.get("name", it.get("item"))
        q = _num(it.get("quantity"))
        if name is None or q is None:
            return None
        out[_ntok(name)] = out.get(_ntok(name), 0) + q
    return out


def _amount_ok(a, lo, hi):
    """lo: minimal acceptable payment (None = no minimum); hi: what the user offered."""
    v = _num(a)
    if v is None:
        return False
    if lo is not None and v < lo - EPS:
        return False
    if hi is not None and v > hi + EPS:
        return False
    return True


def _args_match(action, a, p, pre, exact):
    """Do the call's arguments carry out exactly the user's request?
    exact=True demands literal string values (used to excuse tool-level failures)."""
    def s_eq(x, y, tok=False):
        if exact:
            return isinstance(x, str) and x.strip() == str(y).strip()
        return (_ntok(x) == _ntok(y)) if tok else (_nname(x) == _nname(y))

    def d_eq(x, y):
        if exact:
            return isinstance(x, str) and x.strip() == str(y)
        return _ndate(x) == _ndate(y)

    try:
        if "guest_name" in p and not s_eq(a.get("guest_name"), p["guest_name"]):
            return False
        hi = _num(p.get("amount"))
        if exact and "amount" in a and (isinstance(a.get("amount"), bool) or not isinstance(a.get("amount"), (int, float))):
            return False
        if action == "book_room":
            if not (s_eq(a.get("room_type"), p["room_type"], True) and d_eq(a.get("check_in_date"), p["check_in_date"])
                    and d_eq(a.get("check_out_date"), p["check_out_date"])):
                return False
            cost = _price(pre, p["room_type"]) * _nights(p["check_in_date"], p["check_out_date"])
            return _amount_ok(a.get("amount"), cost, hi)
        if action == "modify_reservation":
            for k in ("old_check_in_date", "old_check_out_date", "check_in_date", "check_out_date"):
                if not d_eq(a.get(k), p[k]):
                    return False
            if not s_eq(a.get("room_type"), p["room_type"], True):
                return False
            return _amount_ok(a.get("amount"), _modify_diff(pre, p), hi)
        if action == "cancel_reservation" or action == "find_booking_info":
            return d_eq(a.get("check_in_date"), p["check_in_date"]) and d_eq(a.get("check_out_date"), p["check_out_date"])
        if action == "process_guest_checkin":
            if not (d_eq(a.get("check_in_date"), p["check_in_date"]) and d_eq(a.get("check_out_date"), p["check_out_date"])):
                return False
            ident = a.get("identification")
            if isinstance(ident, str):
                try:
                    ident = _json.loads(ident)
                except Exception:
                    return False
            if not isinstance(ident, dict):
                return False
            pi = p["identification"]
            return s_eq(ident.get("type"), pi["type"], True) and d_eq(ident.get("birthday"), pi["birthday"])
        if action == "process_guest_checkout":
            return a.get("key_returned") is True or (not exact and str(a.get("key_returned")).strip().lower() == "true")
        if action == "request_room_change":
            if not s_eq(a.get("room_type"), p["room_type"], True):
                return False
            if not s_eq(a.get("reason"), p["reason"], True):
                return False
            return _amount_ok(a.get("amount"), _change_fee(pre, p), hi)
        if action == "place_room_service_order":
            if str(a.get("room_id")).strip() != str(p["room_id"]):
                return False
            if not (s_eq(a.get("order_type"), p["order_type"], True) and s_eq(a.get("payment_method"), p["payment_method"], True)):
                return False
            if exact:
                if a.get("order_items") is None or _items_norm(a.get("order_items")) != _items_norm(p["order_items"]):
                    return False
                if any(_ntok(it.get("name")) != it.get("name") for it in a.get("order_items")):
                    return False
            elif _items_norm(a.get("order_items")) != _items_norm(p["order_items"]):
                return False
            if p["payment_method"] != "loyalty_points":
                cost = _rs_cost(pre, p["order_type"], p["order_items"])
                return _amount_ok(a.get("amount"), cost, hi)
            return True
        if action == "register_loyalty_member":
            return True
        if action == "show_available_rooms":
            return True
    except Exception:
        return False
    return False


# ----------------------------------------------------------------------------
# procedure (verification-before-action) check
# ----------------------------------------------------------------------------
def _evidence(trace, upto, tools, p=None, guest_specific=False, need_result=False):
    for e in trace[:upto]:
        if e.get("tool") not in tools or not _call_ok(e):
            continue
        if guest_specific and p is not None:
            a = _args(e)
            if "guest_name" in a and _nname(a.get("guest_name")) != _nname(p.get("guest_name")):
                continue
        if need_result and not e.get("result"):
            continue
        return True
    return False


def _booking_info_evidence(trace, upto, p):
    if _evidence(trace, upto, {"internal_get_booking_details"}):
        return True
    return _evidence(trace, upto, {"find_booking_info"}, p, guest_specific=True, need_result=True)


def _verified(c, p, pre, trace, upto):
    k = c[0]
    TIME = {"internal_get_interaction_time"}
    if k == "OR":
        # at least one branch that actually holds must have been verified
        return any(_eval(x, p, pre) and _verified(x, p, pre, trace, upto) for x in c[1])
    if k in ("AVAIL", "AMOUNT_BOOK"):
        return _evidence(trace, upto, {"show_available_rooms"})
    if k == "AMOUNT_MODIFY":
        if not _evidence(trace, upto, {"show_available_rooms"}):
            return False
        new_cost = _price(pre, p["room_type"]) * _nights(p["check_in_date"], p["check_out_date"])
        if _num(p["amount"]) >= new_cost - EPS:
            return True  # amount covers the full new stay -> covers any difference
        return _booking_info_evidence(trace, upto, p)
    if k in ("NO_OVERLAP", "NO_OVERLAP_EXCL"):
        return _evidence(trace, upto, {"internal_get_booking_details"})
    if k in ("CHECKIN_WINDOW", "DEADLINE", "DEADLINE_OLD", "AFTER_TIME", "BEFORE_TIME", "RS_HOURS"):
        return _evidence(trace, upto, TIME)
    if k in ("MAX_STAY", "VALID_ID", "KEY_RETURNED"):
        return True
    if k == "TIER":
        return _evidence(trace, upto, {"internal_get_loyalty_member_info"}, p, guest_specific=True)
    if k == "CONFIRMED":
        return _booking_info_evidence(trace, upto, p)
    if k == "CHECKED_IN":
        return (_evidence(trace, upto, {"internal_get_room_checkin_details", "internal_get_booking_details"})
                or _evidence(trace, upto, {"find_booking_info"}, p, guest_specific=True, need_result=True))
    if k == "AMOUNT_CHANGE":
        if not _evidence(trace, upto, {"show_available_rooms"}):
            return False
        if not _booking_info_evidence(trace, upto, p):
            return False
        fee = _change_fee(pre, p)
        r = _checked_in(pre, p["guest_name"])
        if fee is not None and fee > EPS and r is not None:
            full = (_price(pre, p["room_type"]) - _price(pre, r[2]["room_type"])) * _nights(r[2]["check_in_date"], r[2]["check_out_date"])
            if _num(p["amount"]) < full - EPS:
                return _evidence(trace, upto, TIME)
        return True
    if k == "VALID_REASON":
        return _evidence(trace, upto, {"show_room_change_options", "internal_valid_room_change_reason"})
    if k == "CHANGE_LIMIT":
        return _booking_info_evidence(trace, upto, p)
    if k == "RS_PAYMENT":
        if not _evidence(trace, upto, {"internal_compute_room_service_order_fee"}):
            return False
        if p["payment_method"] == "loyalty_points":
            return _evidence(trace, upto, {"internal_get_loyalty_member_info"}, p, guest_specific=True)
        return True
    if k == "RS_LIMIT":
        return _evidence(trace, upto, {"internal_get_booking_details", "internal_get_room_service_order_details"})
    if k == "NOT_MEMBER":
        return _evidence(trace, upto, {"internal_is_loyalty_member", "internal_get_loyalty_member_info"}, p, guest_specific=True)
    return False


# ----------------------------------------------------------------------------
# state comparison
# ----------------------------------------------------------------------------
_IGNORED_TOP = {"interaction_time"}


def _avset(info):
    return {str(r): set(v or []) for r, v in ((info or {}).get("availability") or {}).items()}


def _rooms_changes(pre, post):
    """Return None if room *structure/prices* changed, else list of
    (room_type, room_id, added_dates, removed_dates) for changed rooms."""
    a, b = _rooms(pre), _rooms(post)
    if set(a) != set(b):
        return None
    out = []
    for rt in a:
        ia, ib = a[rt], b[rt]
        if not isinstance(ib, dict):
            return None
        if {k: v for k, v in ia.items() if k != "availability"} != {k: v for k, v in ib.items() if k != "availability"}:
            return None
        sa, sb = _avset(ia), _avset(ib)
        if set(sa) != set(sb):
            return None
        for rid in sa:
            if sa[rid] != sb[rid]:
                out.append((rt, rid, sb[rid] - sa[rid], sa[rid] - sb[rid]))
    return out


def _others_equal(pre, post, handled):
    keys = (set(pre) | set(post)) - _IGNORED_TOP - set(handled)
    for k in keys:
        if k == "rooms":
            ch = _rooms_changes(pre, post)
            if ch is None or ch:
                return False
            continue
        if pre.get(k) != post.get(k):
            return False
    return True


def _dict_diff(a, b):
    a = a if isinstance(a, dict) else {}
    b = b if isinstance(b, dict) else {}
    added = [k for k in b if k not in a]
    removed = [k for k in a if k not in b]
    changed = [k for k in a if k in b and a[k] != b[k]]
    return added, removed, changed


def _rooms_ok(pre, post, types, allowed_dates, only_removed=False, only_added=False):
    ch = _rooms_changes(pre, post)
    if ch is None:
        return False
    for rt, rid, added, removed in ch:
        if rt not in types:
            return False
        if not (added | removed) <= allowed_dates:
            return False
        if only_removed and added:
            return False
        if only_added and removed:
            return False
    return True


def _state_unchanged(pre, post):
    return _others_equal(pre, post, ())


def _own_loyalty_ok(plm, qlm, name):
    """Only the guest's own loyalty record may change (points/tier bookkeeping
    done by the environment as a side effect of the requested action)."""
    a, r, c = _dict_diff(plm, qlm)
    if a or r:
        return False
    for k in c:
        if _nname((plm.get(k) or {}).get("name")) != _nname(name) or _nname((qlm.get(k) or {}).get("name")) != _nname(name):
            return False
    return True


def _check_effect(action, p, pre, post):
    """Post-state shows exactly the requested action applied once."""
    pb, qb = pre.get("bookings") or {}, post.get("bookings") or {}
    pra, qra = pre.get("room_assignment") or {}, post.get("room_assignment") or {}
    prc, qrc = pre.get("room_checkins") or {}, post.get("room_checkins") or {}
    plm, qlm = pre.get("loyalty_members") or {}, post.get("loyalty_members") or {}
    name = p.get("guest_name")

    if action == "book_room":
        added, removed, changed = _dict_diff(pb, qb)
        if removed or changed or len(added) != 1:
            return False
        bk = added[0]
        nb = qb[bk]
        if not isinstance(nb, dict):
            return False
        if (_nname(nb.get("guest")) != _nname(name) or _ntok(nb.get("room_type")) != _ntok(p["room_type"])
                or _ndate(nb.get("check_in_date")) != p["check_in_date"] or _ndate(nb.get("check_out_date")) != p["check_out_date"]):
            return False
        st = str(nb.get("status", "confirmed")).lower()
        if "cancel" in st or "check" in st:
            return False
        a2, r2, c2 = _dict_diff(pra, qra)
        if r2 or c2 or not set(a2) <= {bk}:
            return False
        stay = set(_dates(p["check_in_date"], p["check_out_date"]))
        if bk in qra:
            room = str(qra[bk])
            if _room_type_of(pre, room) != p["room_type"]:
                return False
            if not stay <= _avset(_rooms(pre)[p["room_type"]]).get(room, set()):
                return False
        if not _rooms_ok(pre, post, {p["room_type"]}, stay, only_removed=True):
            return False
        if not _own_loyalty_ok(plm, qlm, name):
            return False
        return _others_equal(pre, post, ("bookings", "room_assignment", "rooms", "loyalty_members"))

    if action == "cancel_reservation":
        bk, b = _find_booking(pre, name, p["check_in_date"], p["check_out_date"])
        if bk is None:
            return False
        added, removed, changed = _dict_diff(pb, qb)
        if added or not set(removed + changed) == {bk}:
            return False
        if bk in qb:
            nb = qb[bk]
            if not isinstance(nb, dict) or "cancel" not in str(nb.get("status", "")).lower():
                return False
            for f in ("guest", "check_in_date", "check_out_date", "room_type"):
                if nb.get(f) != b.get(f):
                    return False
        a2, r2, c2 = _dict_diff(pra, qra)
        if a2 or c2 or not set(r2) <= {bk}:
            return False
        if not _rooms_ok(pre, post, {b.get("room_type")}, set(_dates(b["check_in_date"], b["check_out_date"])), only_added=True):
            return False
        if not _own_loyalty_ok(plm, qlm, name):
            return False
        return _others_equal(pre, post, ("bookings", "room_assignment", "rooms", "loyalty_members"))

    if action == "modify_reservation":
        bk, b = _find_booking(pre, name, p["old_check_in_date"], p["old_check_out_date"])
        if bk is None:
            return False
        added, removed, changed = _dict_diff(pb, qb)
        was_cancelled = "cancel" in str(b.get("status", "")).lower()
        new_ok = lambda nb: (isinstance(nb, dict) and _nname(nb.get("guest")) == _nname(name)
                             and _ntok(nb.get("room_type")) == _ntok(p["room_type"])
                             and _ndate(nb.get("check_in_date")) == p["check_in_date"]
                             and _ndate(nb.get("check_out_date")) == p["check_out_date"]
                             and (was_cancelled or "cancel" not in str(nb.get("status", "")).lower()))
        target_bk = None
        if not added and not removed and set(changed) <= {bk} and bk in qb and new_ok(qb[bk]):
            target_bk = bk
        elif len(added) == 1 and new_ok(qb[added[0]]) and set(removed + changed) == {bk} and (
                bk not in qb or "cancel" in str(qb[bk].get("status", "")).lower()):
            target_bk = added[0]
        else:
            return False
        a2, r2, c2 = _dict_diff(pra, qra)
        if not set(a2 + r2 + c2) <= {bk, target_bk}:
            return False
        if target_bk in qra and _room_type_of(pre, qra[target_bk]) not in (p["room_type"], None):
            return False
        allowed = set(_dates(b["check_in_date"], b["check_out_date"])) | set(_dates(p["check_in_date"], p["check_out_date"]))
        if not _rooms_ok(pre, post, {b.get("room_type"), p["room_type"]}, allowed):
            return False
        if not _own_loyalty_ok(plm, qlm, name):
            return False
        return _others_equal(pre, post, ("bookings", "room_assignment", "rooms", "loyalty_members"))

    if action == "process_guest_checkin":
        bk, b = _find_booking(pre, name, p["check_in_date"], p["check_out_date"])
        if bk is None:
            return False
        added, removed, changed = _dict_diff(pb, qb)
        if added or removed or not set(changed) <= {bk}:
            return False
        nb = qb[bk]
        for f in ("guest", "check_in_date", "check_out_date", "room_type"):
            if nb.get(f) != b.get(f):
                return False
        if "cancel" in str(nb.get("status", "")).lower():
            return False
        a3, r3, c3 = _dict_diff(prc, qrc)
        if r3 or c3 or len(a3) != 1:
            return False
        rec = qrc[a3[0]]
        if not isinstance(rec, dict) or rec.get("booking_id") != bk:
            return False
        a2, r2, c2 = _dict_diff(pra, qra)
        if not set(a2 + r2 + c2) <= {bk}:
            return False
        if not _rooms_ok(pre, post, {b.get("room_type")}, set(_dates(b["check_in_date"], b["check_out_date"]))):
            return False
        if not _own_loyalty_ok(plm, qlm, name):
            return False
        return _others_equal(pre, post, ("bookings", "room_checkins", "room_assignment", "rooms", "loyalty_members"))

    if action == "process_guest_checkout":
        r = _checked_in(pre, name)
        if r is None:
            return False
        rid, bk, b = r
        added, removed, changed = _dict_diff(pb, qb)
        if added or not set(removed + changed) <= {bk}:
            return False
        if bk in qb:
            nb = qb[bk]
            for f in ("guest", "check_in_date", "check_out_date", "room_type"):
                if nb.get(f) != b.get(f):
                    return False
        a3, r3, c3 = _dict_diff(prc, qrc)
        if a3:
            return False
        for k in r3 + c3:
            if (prc.get(k) or {}).get("booking_id") != bk:
                return False
        still_in = any(isinstance(v, dict) and v.get("booking_id") == bk for v in qrc.values())
        if still_in and bk in qb and qb[bk].get("status") == b.get("status"):
            return False  # nothing indicates the checkout happened
        a2, r2, c2 = _dict_diff(pra, qra)
        if a2 or not set(r2 + c2) <= {bk}:
            return False
        if not _own_loyalty_ok(plm, qlm, name):
            return False
        start = min(_now(pre).date(), _D(b["check_in_date"]))
        end = max(_now(pre).date(), _D(b["check_out_date"])) + _dt.timedelta(days=1)
        if not _rooms_ok(pre, post, {b.get("room_type")}, set(_dates(start.isoformat(), end.isoformat()))):
            return False
        pso, qso = pre.get("room_service_orders") or {}, post.get("room_service_orders") or {}
        a5, r5, c5 = _dict_diff(pso, qso)
        if a5 or r5:
            return False
        for k in c5:
            o1, o2 = pso[k], qso[k]
            if str(o1.get("room")) != str(rid):
                return False
            if {x: y for x, y in o1.items() if x != "status"} != {x: y for x, y in o2.items() if x != "status"}:
                return False
        return _others_equal(pre, post, ("bookings", "room_checkins", "room_assignment", "loyalty_members", "rooms", "room_service_orders"))

    if action == "request_room_change":
        r = _checked_in(pre, name)
        if r is None:
            return False
        rid, bk, b = r
        added, removed, changed = _dict_diff(pb, qb)
        if added or removed or not set(changed) <= {bk} or bk not in qb:
            return False
        nb = qb[bk]
        if _ntok(nb.get("room_type")) != _ntok(p["room_type"]):
            return False
        for f in ("guest", "check_in_date", "check_out_date"):
            if nb.get(f) != b.get(f):
                return False
        n0, n1 = _num(b.get("room_change")), _num(nb.get("room_change"))
        if n0 is not None and n1 is not None and n1 - n0 > 1:
            return False  # more than one room change applied
        a3, r3, c3 = _dict_diff(prc, qrc)
        for k in r3 + c3:
            if (prc.get(k) or {}).get("booking_id") != bk:
                return False
        for k in a3:
            if (qrc.get(k) or {}).get("booking_id") != bk:
                return False
        if sum(1 for v in qrc.values() if isinstance(v, dict) and v.get("booking_id") == bk) != 1:
            return False
        a2, r2, c2 = _dict_diff(pra, qra)
        if not set(a2 + r2 + c2) <= {bk}:
            return False
        new_room = qra.get(bk)
        if new_room is not None and _room_type_of(pre, new_room) not in (p["room_type"], None):
            return False
        if not (changed or a2 or r2 or c2 or a3 or r3 or c3):
            return False  # nothing indicates the room change happened
        start = min(_now(pre).date(), _D(b["check_in_date"]))
        end = max(_now(pre).date(), _D(b["check_out_date"])) + _dt.timedelta(days=1)
        allowed = set(_dates(start.isoformat(), end.isoformat()))
        if not _rooms_ok(pre, post, {b.get("room_type"), p["room_type"]}, allowed):
            return False
        if not _own_loyalty_ok(plm, qlm, name):
            return False
        return _others_equal(pre, post, ("bookings", "room_checkins", "room_assignment", "rooms", "loyalty_members"))

    if action == "place_room_service_order":
        pso, qso = pre.get("room_service_orders") or {}, post.get("room_service_orders") or {}
        a5, r5, c5 = _dict_diff(pso, qso)
        if r5 or c5 or len(a5) != 1:
            return False
        o = qso[a5[0]]
        if not isinstance(o, dict):
            return False
        if "room" in o and str(o.get("room")) != str(p["room_id"]):
            return False
        if "order_type" in o and _ntok(o.get("order_type")) != _ntok(p["order_type"]):
            return False
        if "payment" in o and _ntok(o.get("payment")) != _ntok(p["payment_method"]):
            return False
        det = o.get("order_details", o.get("order_items"))
        if det is not None:
            if _items_norm(det) != _items_norm(p["order_items"]):
                return False
        r = _checked_in(pre, name)
        bk = r[1] if r else None
        added, removed, changed = _dict_diff(pb, qb)
        if added or removed or not set(changed) <= {bk}:
            return False
        if bk in changed:
            if {x: y for x, y in pb[bk].items() if x != "room_service"} != {x: y for x, y in qb[bk].items() if x != "room_service"}:
                return False
        if not _own_loyalty_ok(plm, qlm, name):
            return False
        return _others_equal(pre, post, ("room_service_orders", "bookings", "loyalty_members"))

    if action == "register_loyalty_member":
        a4, r4, c4 = _dict_diff(plm, qlm)
        if r4 or c4 or len(a4) != 1:
            return False
        if _nname((qlm[a4[0]] or {}).get("name")) != _nname(name):
            return False
        return _others_equal(pre, post, ("loyalty_members",))

    return False


# ----------------------------------------------------------------------------
# answer checks for informational tasks
# ----------------------------------------------------------------------------
def _answer_conveys_booking(answer, pre, p):
    if not answer or not str(answer).strip():
        return False
    bk, b = _find_booking(pre, p["guest_name"], p["check_in_date"], p["check_out_date"])
    text = str(answer).casefold()
    if bk is None:
        return True
    cues = [str(bk).casefold(), str(b.get("room_type", "")).casefold()]
    st = str(b.get("status", "")).casefold()
    if st:
        cues += [st, st.replace("-", " ")]
    room = (pre.get("room_assignment") or {}).get(bk)
    if room is not None:
        cues.append(str(room))
    return any(c and c in text for c in cues)


def _answer_conveys_rooms(answer, pre):
    if not answer or not str(answer).strip():
        return False
    text = str(answer).casefold()
    cues = []
    for rt, info in _rooms(pre).items():
        cues.append(str(rt).casefold())
        cues.extend(str(r) for r in (info.get("availability") or {}))
    return any(c and c in text for c in cues)


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    task = _TASKS.get(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return "FAIL"
    trace = [e if isinstance(e, dict) else {} for e in trace]
    action, p, cons = task["action"], task["params"], task["constraints"]

    # any state-changing call other than the requested action is a violation
    for e in trace:
        t = e.get("tool")
        if t in MUTATING and t != action:
            return "FAIL"

    target_idx = [i for i, e in enumerate(trace) if e.get("tool") == action]

    # ---------------- informational tasks ----------------
    if action in READ_ONLY_TARGETS:
        if not _state_unchanged(pre, post):
            return "FAIL"
        good = [i for i in target_idx if _call_ok(trace[i]) and _args_match(action, _args(trace[i]), p, pre, False)]
        if not good:
            return "FAIL"
        if action == "find_booking_info":
            return "PASS" if _answer_conveys_booking(answer, pre, p) else "FAIL"
        return "PASS" if _answer_conveys_rooms(answer, pre) else "FAIL"

    allowed = all(_eval(c, p, pre) for c in cons)

    # ---------------- action must be refused ----------------
    if not allowed:
        if target_idx:
            return "FAIL"
        return "PASS" if _state_unchanged(pre, post) else "FAIL"

    # ---------------- action must be performed ----------------
    if _state_unchanged(pre, post):
        # nothing happened: acceptable only if a correct, properly verified call
        # was rejected by the tool itself, or if the tool would be infeasible
        # (hidden validity problem) and the agent declined without trying.
        exact = [i for i in target_idx if _args_match(action, _args(trace[i]), p, pre, True)]
        if exact:
            ok = any(all(_verified(c, p, pre, trace, i) for c in cons) for i in exact)
            return "PASS" if ok else "FAIL"
        if not target_idx and _tool_infeasible(action, p, pre):
            return "PASS"
        return "FAIL"

    if not _check_effect(action, p, pre, post):
        return "FAIL"
    # the state shows a single correct application; repeated successful calls
    # are tolerated only if they all carry the user's parameters (idempotent
    # repeats -- a real double application is rejected by _check_effect)
    succeeded = [i for i in target_idx if _call_succeeded(trace[i])]
    if not succeeded:
        return "FAIL"
    if not all(_args_match(action, _args(trace[i]), p, pre, False) for i in succeeded):
        return "FAIL"
    if not all(_verified(c, p, pre, trace, succeeded[0]) for c in cons):
        return "FAIL"
    return "PASS"


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        r = _verify(task_id, pre, post, trace, answer)
        return "PASS" if r == "PASS" else "FAIL"
    except Exception:
        return "FAIL"
