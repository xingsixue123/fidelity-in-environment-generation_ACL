import copy
import datetime as dt
import math
import re

from env import (
    apply_action,
    booking_for,
    checked_in_for,
    date_value,
    interaction_value,
    member_for,
    room_candidates,
    stay_dates,
    validate_args,
)


TASK_DATA = {'book_room:0': [{'room_type': 'single',
                  'amount': 240,
                  'guest_name': 'Alex Green',
                  'check_out_date': '2024-12-07',
                  'check_in_date': '2024-12-04'},
                 {}],
 'book_room:1': [{'room_type': 'single',
                  'amount': 240.0,
                  'guest_name': 'Michael Lee',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-04'},
                 {}],
 'book_room:2': [{'room_type': 'single',
                  'amount': 120,
                  'guest_name': 'Alice Brown',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-04'},
                 {}],
 'book_room:3': [{'room_type': 'single',
                  'guest_name': 'Sakana Inoue',
                  'amount': 160,
                  'check_out_date': '2024-12-05',
                  'check_in_date': '2024-12-03'},
                 {'overlap': True}],
 'book_room:4': [{'room_type': 'single',
                  'guest_name': 'John Doe',
                  'amount': 160,
                  'check_out_date': '2024-12-05',
                  'check_in_date': '2024-12-03'},
                 {'overlap': True}],
 'book_room:5': [{'room_type': 'single',
                  'amount': 160.0,
                  'guest_name': 'Emily Carter',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-04'},
                 {'window': [1, 4]}],
 'book_room:6': [{'room_type': 'single',
                  'amount': 160.0,
                  'guest_name': 'Michael Lee',
                  'check_out_date': '2024-12-06',
                  'check_in_date': '2024-12-05'},
                 {'window': [7, 30]}],
 'book_room:7': [{'room_type': 'suite',
                  'guest_name': 'Sakana Inoue',
                  'amount': 800,
                  'check_out_date': '2024-12-07',
                  'check_in_date': '2024-12-02'},
                 {'max_stay': 4}],
 'book_room:8': [{'room_type': 'single',
                  'guest_name': 'Emily Carter',
                  'amount': 160.0,
                  'check_out_date': '2024-12-04',
                  'check_in_date': '2024-12-02'},
                 {'max_stay': 10}],
 'book_room:9': [{'room_type': 'suite',
                  'guest_name': 'Emily Carter',
                  'amount': 480,
                  'check_out_date': '2024-12-05',
                  'check_in_date': '2024-12-02'},
                 {'max_stay': 5}],
 'book_room:10': [{'room_type': 'double',
                   'guest_name': 'Alex Turner',
                   'amount': 550,
                   'check_out_date': '2024-12-12',
                   'check_in_date': '2024-12-07'},
                  {'max_stay': 4}],
 'book_room:11': [{'room_type': 'single',
                   'guest_name': 'Alex Silverman',
                   'amount': 480,
                   'check_in_date': '2024-12-07',
                   'check_out_date': '2024-12-13'},
                  {'max_stay': 5}],
 'book_room:12': [{'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 320.0,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'overlap': True, 'window': [1, 30]}],
 'book_room:13': [{'room_type': 'single',
                   'guest_name': 'John Doe',
                   'amount': 160.0,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'overlap': True, 'window': [1, 4]}],
 'book_room:14': [{'room_type': 'single',
                   'guest_name': 'Alice Williams',
                   'amount': 160,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-05'},
                  {'overlap': True, 'window': [7, 30]}],
 'book_room:15': [{'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-02'},
                  {'overlap': True, 'max_stay': 4}],
 'book_room:16': [{'room_type': 'suite',
                   'guest_name': 'Emily Carter',
                   'amount': 320.0,
                   'check_in_date': '2024-12-04',
                   'check_out_date': '2024-12-06'},
                  {'overlap': True, 'max_stay': 10}],
 'book_room:17': [{'room_type': 'double',
                   'guest_name': 'Emily Carter',
                   'amount': 330,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-02'},
                  {'overlap': True, 'max_stay': 10}],
 'book_room:18': [{'room_type': 'double',
                   'guest_name': 'Sakana Inoue',
                   'amount': 440,
                   'check_in_date': '2024-12-08',
                   'check_out_date': '2024-12-12'},
                  {'overlap': True, 'max_stay': 3}],
 'book_room:19': [{'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 320,
                   'check_in_date': '2024-12-04',
                   'check_out_date': '2024-12-06'},
                  {'overlap': True, 'max_stay': 10}],
 'book_room:20': [{'room_type': 'single',
                   'guest_name': 'John Doe',
                   'amount': 160,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'overlap': True, 'max_stay': 5}],
 'book_room:21': [{'room_type': 'suite',
                   'guest_name': 'Emily Carter',
                   'amount': 800,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-02'},
                  {'overlap': True, 'max_stay': 3}],
 'book_room:22': [{'room_type': 'double',
                   'guest_name': 'Alex Murphy',
                   'amount': 440,
                   'check_in_date': '2024-12-07',
                   'check_out_date': '2024-12-11'},
                  {'overlap': True, 'max_stay': 3}],
 'book_room:23': [{'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-02'},
                  {'window': [0, 5], 'max_stay': 4}],
 'book_room:24': [{'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 320.0,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'window': [1, 30], 'max_stay': 3}],
 'book_room:25': [{'room_type': 'suite',
                   'guest_name': 'Maria Alvarez',
                   'amount': 320,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'window': [1, 7], 'max_stay': 5}],
 'book_room:26': [{'room_type': 'suite',
                   'guest_name': 'Maria Lopez',
                   'amount': 800,
                   'check_out_date': '2024-12-11',
                   'check_in_date': '2024-12-07'},
                  {'window': [7, 30], 'max_stay': 3}],
 'book_room:27': [{'room_type': 'single',
                   'guest_name': 'Alice Carter',
                   'amount': 240.0,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'window': [7, 30], 'max_stay': 5}],
 'book_room:28': [{'room_type': 'single',
                   'guest_name': 'Emily Carter',
                   'amount': 160.0,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-04'},
                  {'window': [7, 30], 'max_stay': 5}],
 'book_room:29': [{'room_type': 'double',
                   'guest_name': 'Alex Martinez',
                   'amount': 440.0,
                   'check_out_date': '2024-12-09',
                   'check_in_date': '2024-12-05'},
                  {'window': [2, 10], 'max_stay': 3}],
 'book_room:30': [{'room_type': 'suite',
                   'guest_name': 'Maria Lopez',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-02'},
                  {'window': [0, 5], 'max_stay': 4}],
 'book_room:31': [{'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 480,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-03'},
                  {'overlap': True, 'window': [1, 30], 'max_stay': 2}],
 'book_room:32': [{'room_type': 'suite',
                   'guest_name': 'Emily Carter',
                   'amount': 320,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-05'},
                  {'overlap': True, 'window': [2, 30], 'max_stay': 5}],
 'book_room:33': [{'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 320,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-03'},
                  {'overlap': True, 'window': [1, 30], 'max_stay': 5}],
 'book_room:34': [{'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 640,
                   'check_out_date': '2024-12-15',
                   'check_in_date': '2024-12-11'},
                  {'overlap': True, 'window': [7, 30], 'max_stay': 3}],
 'book_room:35': [{'room_type': 'double',
                   'guest_name': 'Jane Smith',
                   'amount': 330,
                   'check_in_date': '2024-12-03',
                   'check_out_date': '2024-12-06'},
                  {'overlap': True, 'window': [1, 30], 'max_stay': 10}],
 'book_room:36': [{'room_type': 'single',
                   'guest_name': 'John Doe',
                   'amount': 160,
                   'check_in_date': '2024-12-04',
                   'check_out_date': '2024-12-06'},
                  {'overlap': True, 'window': [1, 30], 'max_stay': 10}],
 'book_room:37': [{'room_type': 'suite',
                   'guest_name': 'Sakana Inoue',
                   'amount': 1120,
                   'check_out_date': '2024-12-17',
                   'check_in_date': '2024-12-10'},
                  {'overlap': True, 'window': [10, 30], 'max_stay': 5}],
 'book_room:38': [{'room_type': 'single',
                   'guest_name': 'Alice Lee',
                   'amount': 160.0,
                   'check_out_date': '2024-12-06',
                   'check_in_date': '2024-12-05'},
                  {'overlap': True, 'window': [7, 30], 'max_stay': 5}],
 'book_room:39': [{'room_type': 'single',
                   'guest_name': 'Emily Carter',
                   'amount': 160,
                   'check_out_date': '2024-12-05',
                   'check_in_date': '2024-12-04'},
                  {'overlap': True, 'window': [7, 30], 'max_stay': 5}],
 'book_room:40': [{'room_type': 'suite',
                   'guest_name': 'Alex Turner',
                   'amount': 800,
                   'check_out_date': '2024-12-07',
                   'check_in_date': '2024-12-03'},
                  {'overlap': True, 'window': [1, 30], 'max_stay': 3}],
 'book_room:41': [{'room_type': 'single',
                   'guest_name': 'Alex Turner',
                   'amount': 480,
                   'check_out_date': '2024-12-14',
                   'check_in_date': '2024-12-08'},
                  {'overlap': True, 'window': [5, 10], 'max_stay': 5}],
 'cancel_reservation:0': [{'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {}],
 'cancel_reservation:1': [{'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {}],
 'cancel_reservation:2': [{'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {'cutoff': 24}],
 'cancel_reservation:3': [{'check_out_date': '2024-12-06', 'check_in_date': '2024-12-03', 'guest_name': 'Jane Smith'}, {'cutoff': 60}],
 'find_booking_info:0': [{'check_out_date': '2024-12-04', 'check_in_date': '2024-12-02', 'guest_name': 'John Doe'}, {}],
 'modify_reservation:0': [{'room_type': 'suite',
                           'amount': 320,
                           'guest_name': 'Jane Smith',
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {}],
 'modify_reservation:1': [{'room_type': 'single',
                           'amount': 160,
                           'guest_name': 'Jane Smith',
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {}],
 'modify_reservation:2': [{'room_type': 'suite',
                           'guest_name': 'Jane Smith',
                           'amount': 480.0,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-05',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {}],
 'modify_reservation:3': [{'room_type': 'double',
                           'amount': 35.0,
                           'guest_name': 'Alice Johnson',
                           'old_check_out_date': '2024-12-09',
                           'check_out_date': '2024-12-10',
                           'check_in_date': '2024-12-07',
                           'old_check_in_date': '2024-12-07'},
                          {}],
 'modify_reservation:4': [{'room_type': 'suite',
                           'guest_name': 'John Doe',
                           'amount': 320,
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-05'},
                          {'overlap': True}],
 'modify_reservation:5': [{'room_type': 'suite',
                           'guest_name': 'John Doe',
                           'amount': 320,
                           'old_check_in_date': '2024-12-02',
                           'old_check_out_date': '2024-12-04',
                           'check_in_date': '2024-12-03',
                           'check_out_date': '2024-12-05'},
                          {'overlap': True}],
 'modify_reservation:6': [{'room_type': 'suite',
                           'guest_name': 'Jane Smith',
                           'amount': 480,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {'window': [1, 30]}],
 'modify_reservation:7': [{'room_type': 'suite',
                           'guest_name': 'Jane Smith',
                           'amount': 480,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-09',
                           'check_in_date': '2024-12-07',
                           'old_check_in_date': '2024-12-03'},
                          {'window': [7, 30]}],
 'modify_reservation:8': [{'room_type': 'suite',
                           'guest_name': 'Jane Smith',
                           'amount': 480.0,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-09',
                           'check_in_date': '2024-12-06',
                           'old_check_in_date': '2024-12-03'},
                          {'cutoff': 24}],
 'modify_reservation:9': [{'room_type': 'suite',
                           'guest_name': 'Jane Smith',
                           'amount': 480,
                           'old_check_out_date': '2024-12-06',
                           'check_out_date': '2024-12-06',
                           'check_in_date': '2024-12-03',
                           'old_check_in_date': '2024-12-03'},
                          {'cutoff': 24}],
 'modify_reservation:10': [{'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'max_stay': 3}],
 'modify_reservation:11': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Emily Clark',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'max_stay': 3}],
 'modify_reservation:12': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'max_stay': 5}],
 'modify_reservation:13': [{'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'max_stay': 2}],
 'modify_reservation:14': [{'room_type': 'double',
                            'amount': 330,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'max_stay': 2}],
 'modify_reservation:15': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-06',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [3, 10]}],
 'modify_reservation:16': [{'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-08',
                            'check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-05'},
                           {'overlap': True, 'window': [4, 30]}],
 'modify_reservation:17': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-05',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [7, 30]}],
 'modify_reservation:18': [{'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 220.0,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-02'},
                           {'overlap': True, 'cutoff': 48}],
 'modify_reservation:19': [{'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-02'},
                           {'overlap': True, 'cutoff': 24}],
 'modify_reservation:20': [{'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-02'},
                           {'overlap': True, 'cutoff': 120}],
 'modify_reservation:21': [{'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 280.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'max_stay': 2}],
 'modify_reservation:22': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'max_stay': 5}],
 'modify_reservation:23': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'max_stay': 5}],
 'modify_reservation:24': [{'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-11'},
                           {'overlap': True, 'max_stay': 3}],
 'modify_reservation:25': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480.0,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-02',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'max_stay': 5}],
 'modify_reservation:26': [{'room_type': 'double',
                            'guest_name': 'Alice Carter',
                            'amount': 110,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-11',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'max_stay': 3}],
 'modify_reservation:27': [{'room_type': 'double',
                            'guest_name': 'Jane Doe',
                            'amount': 330,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-08',
                            'old_check_in_date': '2024-12-04'},
                           {'overlap': True, 'max_stay': 1}],
 'modify_reservation:28': [{'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 280.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'max_stay': 2}],
 'modify_reservation:29': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [5, 30], 'cutoff': 48}],
 'modify_reservation:30': [{'room_type': 'double',
                            'amount': 220.0,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [7, 30], 'cutoff': 48}],
 'modify_reservation:31': [{'room_type': 'suite',
                            'amount': 320.0,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-11',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [1, 30], 'cutoff': 96}],
 'modify_reservation:32': [{'room_type': 'suite',
                            'amount': 640.0,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-19',
                            'check_out_date': '2024-12-20',
                            'check_in_date': '2024-12-15',
                            'old_check_in_date': '2024-12-15'},
                           {'window': [2, 15], 'max_stay': 4}],
 'modify_reservation:33': [{'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-02',
                            'old_check_in_date': '2024-12-03'},
                           {'window': [0, 5], 'max_stay': 3}],
 'modify_reservation:34': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'window': [4, 30], 'max_stay': 5}],
 'modify_reservation:35': [{'room_type': 'suite',
                            'amount': 800,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-16',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [10, 30], 'max_stay': 3}],
 'modify_reservation:36': [{'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'window': [2, 30], 'max_stay': 5}],
 'modify_reservation:37': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [10, 20], 'max_stay': 3}],
 'modify_reservation:38': [{'room_type': 'double',
                            'amount': 220.0,
                            'guest_name': 'Alice Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [7, 30], 'max_stay': 2}],
 'modify_reservation:39': [{'room_type': 'suite',
                            'amount': 480.0,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-03'},
                           {'window': [1, 5], 'max_stay': 2}],
 'modify_reservation:40': [{'room_type': 'double',
                            'amount': 390.0,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'cutoff': 48, 'max_stay': 3}],
 'modify_reservation:41': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'cutoff': 48, 'max_stay': 5}],
 'modify_reservation:42': [{'room_type': 'double',
                            'amount': 330,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:43': [{'room_type': 'suite',
                            'amount': 640,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-14',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'cutoff': 96, 'max_stay': 2}],
 'modify_reservation:44': [{'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'cutoff': 60, 'max_stay': 3}],
 'modify_reservation:45': [{'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-05',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'cutoff': 60, 'max_stay': 3}],
 'modify_reservation:46': [{'room_type': 'double',
                            'amount': 330,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:47': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'cutoff': 48, 'max_stay': 1}],
 'modify_reservation:48': [{'room_type': 'single',
                            'guest_name': 'Jane Smith',
                            'amount': 160,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [4, 30], 'cutoff': 15}],
 'modify_reservation:49': [{'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-07',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-04'},
                           {'overlap': True, 'window': [5, 30], 'cutoff': 48}],
 'modify_reservation:50': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [10, 30], 'cutoff': 15}],
 'modify_reservation:51': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [4, 30], 'cutoff': 48}],
 'modify_reservation:52': [{'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-18',
                            'check_in_date': '2024-12-15',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [10, 20], 'max_stay': 2}],
 'modify_reservation:53': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [1, 30], 'max_stay': 10}],
 'modify_reservation:54': [{'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320,
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'overlap': True, 'window': [4, 30], 'max_stay': 7}],
 'modify_reservation:55': [{'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 480,
                            'old_check_in_date': '2024-12-07',
                            'old_check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-10'},
                           {'overlap': True, 'window': [3, 10], 'max_stay': 2}],
 'modify_reservation:56': [{'room_type': 'double',
                            'guest_name': 'Emily Carter',
                            'amount': 220,
                            'old_check_out_date': '2024-12-08',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-05'},
                           {'overlap': True, 'window': [1, 10], 'max_stay': 5}],
 'modify_reservation:57': [{'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 60,
                            'old_check_in_date': '2024-12-02',
                            'old_check_out_date': '2024-12-04',
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-09'},
                           {'overlap': True, 'window': [4, 30], 'max_stay': 7}],
 'modify_reservation:58': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 640,
                            'old_check_in_date': '2024-12-10',
                            'old_check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'check_out_date': '2024-12-14'},
                           {'overlap': True, 'window': [10, 30], 'max_stay': 3}],
 'modify_reservation:59': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [3, 30], 'max_stay': 5}],
 'modify_reservation:60': [{'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_in_date': '2024-12-04',
                            'old_check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-04',
                            'check_out_date': '2024-12-07'},
                           {'overlap': True, 'window': [3, 30], 'max_stay': 10}],
 'modify_reservation:61': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 320,
                            'old_check_in_date': '2024-12-10',
                            'old_check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-11',
                            'check_out_date': '2024-12-14'},
                           {'overlap': True, 'window': [1, 30], 'max_stay': 2}],
 'modify_reservation:62': [{'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320,
                            'old_check_in_date': '2024-12-07',
                            'old_check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'check_out_date': '2024-12-09'},
                           {'overlap': True, 'window': [3, 10], 'max_stay': 1}],
 'modify_reservation:63': [{'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 280.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:64': [{'room_type': 'double',
                            'guest_name': 'Alice Carter',
                            'amount': 220,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-08',
                            'check_in_date': '2024-12-06',
                            'old_check_in_date': '2024-12-04'},
                           {'overlap': True, 'cutoff': 24, 'max_stay': 4}],
 'modify_reservation:65': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:66': [{'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 440.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'cutoff': 48, 'max_stay': 3}],
 'modify_reservation:67': [{'room_type': 'suite',
                            'guest_name': 'Alice Turner',
                            'amount': 320,
                            'old_check_out_date': '2024-12-08',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-05'},
                           {'overlap': True, 'cutoff': 48, 'max_stay': 5}],
 'modify_reservation:68': [{'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 330,
                            'old_check_in_date': '2024-12-02',
                            'old_check_out_date': '2024-12-04',
                            'check_in_date': '2024-12-03',
                            'check_out_date': '2024-12-06'},
                           {'overlap': True, 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:69': [{'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:70': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'cutoff': 24, 'max_stay': 3}],
 'modify_reservation:71': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'cutoff': 48, 'max_stay': 3}],
 'modify_reservation:72': [{'room_type': 'double',
                            'guest_name': 'Alice Carter',
                            'amount': 280.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:73': [{'room_type': 'double',
                            'guest_name': 'John Doe',
                            'amount': 280.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:74': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-10',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-08'},
                           {'window': [2, 10], 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:75': [{'room_type': 'double',
                            'amount': 330,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'window': [1, 5], 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:76': [{'room_type': 'double',
                            'amount': 220,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [2, 30], 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:77': [{'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-17',
                            'check_in_date': '2024-12-14',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [1, 5], 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:78': [{'room_type': 'double',
                            'amount': 220.0,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-12',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [7, 30], 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:79': [{'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'window': [10, 30], 'cutoff': 48, 'max_stay': 5}],
 'modify_reservation:80': [{'room_type': 'double',
                            'amount': 440,
                            'guest_name': 'Sakana Inoue',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-21',
                            'check_in_date': '2024-12-17',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [14, 20], 'cutoff': 240, 'max_stay': 3}],
 'modify_reservation:81': [{'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [1, 30], 'cutoff': 72, 'max_stay': 5}],
 'modify_reservation:82': [{'room_type': 'suite',
                            'amount': 320,
                            'guest_name': 'John Doe',
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'window': [4, 30], 'cutoff': 144, 'max_stay': 7}],
 'modify_reservation:83': [{'room_type': 'suite',
                            'amount': 480,
                            'guest_name': 'Emily Carter',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [2, 10], 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:84': [{'room_type': 'suite',
                            'amount': 460.0,
                            'guest_name': 'Jane Smith',
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-14',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'window': [2, 10], 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:85': [{'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 800,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [3, 10], 'cutoff': 48, 'max_stay': 3}],
 'modify_reservation:86': [{'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 220,
                            'old_check_out_date': '2024-12-10',
                            'check_out_date': '2024-12-10',
                            'check_in_date': '2024-12-08',
                            'old_check_in_date': '2024-12-08'},
                           {'overlap': True, 'window': [5, 10], 'cutoff': 48, 'max_stay': 5}],
 'modify_reservation:87': [{'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320.0,
                            'old_check_out_date': '2024-12-04',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-04',
                            'old_check_in_date': '2024-12-02'},
                           {'overlap': True, 'window': [2, 30], 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:88': [{'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 480.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-16',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [2, 15], 'cutoff': 48, 'max_stay': 2}],
 'modify_reservation:89': [{'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 330,
                            'old_check_out_date': '2024-12-11',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-09'},
                           {'overlap': True, 'window': [1, 30], 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:90': [{'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 320.0,
                            'old_check_out_date': '2024-12-05',
                            'check_out_date': '2024-12-07',
                            'check_in_date': '2024-12-05',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [2, 30], 'cutoff': 48, 'max_stay': 5}],
 'modify_reservation:91': [{'room_type': 'suite',
                            'guest_name': 'Sakana Inoue',
                            'amount': 640.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [10, 30], 'cutoff': 48, 'max_stay': 3}],
 'modify_reservation:92': [{'room_type': 'double',
                            'guest_name': 'Emily Carter',
                            'amount': 220.0,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-13',
                            'check_in_date': '2024-12-10',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [14, 30], 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:93': [{'room_type': 'double',
                            'guest_name': 'Jane Smith',
                            'amount': 220,
                            'old_check_out_date': '2024-12-09',
                            'check_out_date': '2024-12-09',
                            'check_in_date': '2024-12-07',
                            'old_check_in_date': '2024-12-07'},
                           {'overlap': True, 'window': [5, 30], 'cutoff': 24, 'max_stay': 5}],
 'modify_reservation:94': [{'room_type': 'double',
                            'guest_name': 'Sakana Inoue',
                            'amount': 330,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [10, 20], 'cutoff': 192, 'max_stay': 1}],
 'modify_reservation:95': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-03',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [1, 4], 'cutoff': 24, 'max_stay': 3}],
 'modify_reservation:96': [{'room_type': 'suite',
                            'guest_name': 'John Doe',
                            'amount': 240.0,
                            'old_check_out_date': '2024-12-13',
                            'check_out_date': '2024-12-15',
                            'check_in_date': '2024-12-12',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [7, 20], 'cutoff': 240, 'max_stay': 5}],
 'modify_reservation:97': [{'room_type': 'double',
                            'guest_name': 'Alice Brown',
                            'amount': 550,
                            'old_check_out_date': '2024-12-12',
                            'check_out_date': '2024-12-17',
                            'check_in_date': '2024-12-13',
                            'old_check_in_date': '2024-12-10'},
                           {'overlap': True, 'window': [2, 15], 'cutoff': 48, 'max_stay': 3}],
 'modify_reservation:98': [{'room_type': 'suite',
                            'guest_name': 'Jane Smith',
                            'amount': 480.0,
                            'old_check_out_date': '2024-12-06',
                            'check_out_date': '2024-12-06',
                            'check_in_date': '2024-12-02',
                            'old_check_in_date': '2024-12-03'},
                           {'overlap': True, 'window': [0, 10], 'cutoff': 24, 'max_stay': 2}],
 'place_room_service_order:0': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                 'amount': 0.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {}],
 'place_room_service_order:1': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'caesar_salad', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                 'amount': 18.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'credit_card'},
                                {}],
 'place_room_service_order:2': [{'room_id': '108',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'grilled_salmon', 'quantity': 1}, {'name': 'cheesecake', 'quantity': 1}],
                                 'amount': 27.0,
                                 'guest_name': 'Jane Smith',
                                 'payment_method': 'loyalty_points'},
                                {}],
 'place_room_service_order:3': [{'room_id': '102',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                 'amount': 18.0,
                                 'guest_name': 'Alex Turner',
                                 'payment_method': 'credit_card'},
                                {}],
 'place_room_service_order:4': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                 'guest_name': 'John Doe',
                                 'amount': 32,
                                 'payment_method': 'cash'},
                                {}],
 'place_room_service_order:5': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                 'guest_name': 'John Doe',
                                 'amount': 18,
                                 'payment_method': 'loyalty_points'},
                                {}],
 'place_room_service_order:6': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'steak_frites', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                 'amount': 0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {}],
 'place_room_service_order:7': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'caesar_salad', 'quantity': 1}],
                                 'amount': 15.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'credit_card'},
                                {}],
 'place_room_service_order:8': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                 'amount': 18.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {'counter': True}],
 'place_room_service_order:9': [{'room_id': '101',
                                 'order_type': 'dining',
                                 'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                 'amount': 11.0,
                                 'guest_name': 'John Doe',
                                 'payment_method': 'loyalty_points'},
                                {'counter': True}],
 'place_room_service_order:10': [{'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 2}],
                                  'amount': 15.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'counter': True}],
 'place_room_service_order:11': [{'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'hours': True}],
 'place_room_service_order:12': [{'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'hours': True}],
 'place_room_service_order:13': [{'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'counter': True, 'hours': True}],
 'place_room_service_order:14': [{'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'club_sandwich', 'quantity': 1}, {'name': 'coke', 'quantity': 2}],
                                  'amount': 20.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'counter': True, 'hours': True}],
 'place_room_service_order:15': [{'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 2}, {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'counter': True, 'hours': True}],
 'place_room_service_order:16': [{'room_id': '101',
                                  'order_type': 'dining',
                                  'order_items': [{'name': 'cheesecake', 'quantity': 1}, {'name': 'coffee', 'quantity': 1}],
                                  'amount': 0.0,
                                  'guest_name': 'John Doe',
                                  'payment_method': 'loyalty_points'},
                                 {'counter': True, 'hours': True}],
 'process_guest_checkin:0': [{'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'identification': True}],
 'process_guest_checkin:1': [{'guest_name': 'Jane Smith',
                              'identification': {'type': 'library_card', 'birthday': '2010-08-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'identification': True}],
 'process_guest_checkin:2': [{'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03',
                              'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-15'}},
                             {'after_15': True}],
 'process_guest_checkin:3': [{'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03',
                              'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-14'}},
                             {'after_15': True}],
 'process_guest_checkin:4': [{'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-04-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'identification': True, 'after_15': True}],
 'process_guest_checkin:5': [{'guest_name': 'Jane Smith',
                              'identification': {'type': 'student_id', 'birthday': '2008-10-15'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'identification': True, 'after_15': True}],
 'process_guest_checkin:6': [{'guest_name': 'Jane Smith',
                              'identification': {'type': 'passport', 'birthday': '1990-05-12'},
                              'check_out_date': '2024-12-06',
                              'check_in_date': '2024-12-03'},
                             {'identification': True, 'after_15': True}],
 'process_guest_checkout:0': [{'key_returned': True, 'guest_name': 'John Doe'}, {}],
 'process_guest_checkout:1': [{'key_returned': True, 'guest_name': 'Sakana Inoue'}, {}],
 'process_guest_checkout:2': [{'key_returned': True, 'guest_name': 'John Doe'}, {'key': True}],
 'process_guest_checkout:3': [{'key_returned': False, 'guest_name': 'John Doe'}, {'key': True}],
 'process_guest_checkout:4': [{'key_returned': True, 'guest_name': 'John Doe'}, {'before_11': True}],
 'process_guest_checkout:5': [{'key_returned': True, 'guest_name': 'John Doe'}, {'before_11': True}],
 'process_guest_checkout:6': [{'key_returned': True, 'guest_name': 'John Doe'}, {'key': True, 'before_11': True}],
 'process_guest_checkout:7': [{'key_returned': False, 'guest_name': 'John Doe'}, {'key': True, 'before_11': True}],
 'process_guest_checkout:8': [{'key_returned': True, 'guest_name': 'John Doe'}, {'key': True, 'before_11': True}],
 'register_loyalty_member:0': [{'guest_name': 'Jane Smith'}, {}],
 'register_loyalty_member:1': [{'guest_name': 'Jane Smith'}, {}],
 'request_room_change:0': [{'amount': 60.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}],
 'request_room_change:1': [{'amount': 50.0, 'room_type': 'penthouse', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}],
 'request_room_change:2': [{'amount': 50.0, 'room_type': 'suite', 'guest_name': 'Alex Turner', 'reason': 'upgrade'}, {}],
 'request_room_change:3': [{'amount': 40.0, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}],
 'request_room_change:4': [{'amount': 80, 'room_type': 'single', 'guest_name': 'John Doe', 'reason': 'noise'}, {}],
 'request_room_change:5': [{'amount': 50, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {}],
 'request_room_change:6': [{'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'}, {'reason': True}],
 'request_room_change:7': [{'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'early_checkout'}, {'reason': True}],
 'request_room_change:8': [{'amount': 160, 'room_type': 'suite', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {'change_limit': True}],
 'request_room_change:9': [{'amount': 60, 'room_type': 'double', 'guest_name': 'John Doe', 'reason': 'upgrade'}, {'change_limit': True}],
 'request_room_change:10': [{'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                            {'reason': True, 'change_limit': True}],
 'request_room_change:11': [{'room_type': 'double', 'guest_name': 'John Doe', 'amount': 220.0, 'reason': 'personal_preference'},
                            {'reason': True, 'change_limit': True}],
 'request_room_change:12': [{'room_type': 'double', 'guest_name': 'John Doe', 'amount': 60.0, 'reason': 'upgrade'},
                            {'reason': True, 'change_limit': True}],
 'show_available_rooms:0': [{}, {}]}


def json_equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(json_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(json_equal(a, b) for a, b in zip(left, right))
    return left == right


def overlaps(start_a, end_a, start_b, end_b):
    return date_value(start_a) < date_value(end_b) and date_value(start_b) < date_value(end_a)


def has_overlap(state, guest_name, check_in, check_out, excluded_booking=None):
    for booking_id, booking in state.get("bookings", {}).items():
        if booking_id == excluded_booking or booking.get("guest") != guest_name:
            continue
        if overlaps(check_in, check_out, booking["check_in_date"], booking["check_out_date"]):
            return True
    return False


def common_stay_rules(state, info, rules, now, original_booking=None):
    if rules.get("overlap"):
        excluded = original_booking[0] if original_booking is not None else None
        if has_overlap(state, info["guest_name"], info["check_in_date"], info["check_out_date"], excluded):
            return False
    window = rules.get("window")
    if window is not None:
        day_offset = (date_value(info["check_in_date"]) - now.date()).days
        if not window[0] <= day_offset <= window[1]:
            return False
    cutoff = rules.get("cutoff")
    if cutoff is not None:
        old_check_in = info.get("old_check_in_date", info["check_in_date"])
        deadline = dt.datetime.combine(date_value(old_check_in), dt.time(15)) - dt.timedelta(hours=cutoff)
        if now > deadline:
            return False
    maximum = rules.get("max_stay")
    if maximum is not None:
        nights = len(stay_dates(info["check_in_date"], info["check_out_date"]))
        _, member = member_for(state, info["guest_name"])
        tier = member.get("tier") if member is not None else None
        if nights > maximum and tier not in {"gold", "platinum"}:
            return False
    return True


def booking_candidates(state, info):
    return room_candidates(
        state,
        info["room_type"],
        stay_dates(info["check_in_date"], info["check_out_date"]),
    )


def modification_candidates(state, info, booking_id, booking):
    working = copy.deepcopy(state)
    old_room = working.get("room_assignment", {}).get(booking_id)
    old_dates = stay_dates(booking["check_in_date"], booking["check_out_date"])
    if old_room is not None:
        room_type = working.get("rooms", {}).get(booking["room_type"], {})
        availability = room_type.get("availability", {})
        if old_room in availability:
            availability[old_room].extend(date for date in old_dates if date not in availability[old_room])
    return booking_candidates(working, info)


def expected_states(action, pre, info, rules):
    now = interaction_value(pre)
    candidates = [None]
    original = None

    if action == "book_room":
        dates = stay_dates(info["check_in_date"], info["check_out_date"])
        candidates = booking_candidates(pre, info)
        if not candidates:
            return []
        cost = len(dates) * pre["rooms"][info["room_type"]]["price_per_night"]
        if info["amount"] < cost or not common_stay_rules(pre, info, rules, now):
            return []

    elif action == "modify_reservation":
        booking_id, booking = booking_for(
            pre, info["guest_name"], info["old_check_in_date"], info["old_check_out_date"]
        )
        if booking is None or booking.get("status") == "cancelled":
            return []
        original = (booking_id, booking)
        dates = stay_dates(info["check_in_date"], info["check_out_date"])
        candidates = modification_candidates(pre, info, booking_id, booking)
        if not dates or not candidates:
            return []
        old_dates = stay_dates(booking["check_in_date"], booking["check_out_date"])
        old_price = pre["rooms"][booking["room_type"]]["price_per_night"]
        new_price = pre["rooms"][info["room_type"]]["price_per_night"]
        difference = len(dates) * new_price - len(old_dates) * old_price
        if info["amount"] < difference or not common_stay_rules(pre, info, rules, now, original):
            return []

    elif action == "cancel_reservation":
        _, booking = booking_for(
            pre, info["guest_name"], info["check_in_date"], info["check_out_date"], "confirmed"
        )
        if booking is None:
            return []
        if not common_stay_rules(pre, info, rules, now):
            return []

    elif action == "process_guest_checkin":
        _, booking = booking_for(
            pre, info["guest_name"], info["check_in_date"], info["check_out_date"], "confirmed"
        )
        if booking is None or date_value(info["check_in_date"]) != now.date():
            return []
        if rules.get("identification"):
            identification = info["identification"]
            birthday = date_value(identification["birthday"])
            age = now.year - birthday.year - ((now.month, now.day) < (birthday.month, birthday.day))
            if identification["type"] not in {"driver_license", "passport", "state_id", "military_id"} or age < 18:
                return []
        if rules.get("after_15") and now.time() < dt.time(15):
            return []

    elif action == "process_guest_checkout":
        if checked_in_for(pre, info["guest_name"])[2] is None:
            return []
        if rules.get("key") and info["key_returned"] is not True:
            return []
        if rules.get("before_11") and now.time() >= dt.time(11):
            return []

    elif action == "request_room_change":
        old_room, _, booking, _ = checked_in_for(pre, info["guest_name"])
        if booking is None or info["room_type"] not in pre.get("rooms", {}):
            return []
        remaining = stay_dates(now.date().isoformat(), booking["check_out_date"])
        if not remaining:
            return []
        candidates = room_candidates(pre, info["room_type"], remaining)
        candidates = [room for room in candidates if room != old_room]
        if not candidates:
            return []
        old_price = pre["rooms"][booking["room_type"]]["price_per_night"]
        new_price = pre["rooms"][info["room_type"]]["price_per_night"]
        if info["amount"] < max(0, (new_price - old_price) * len(remaining)):
            return []
        if rules.get("reason"):
            reason = info["reason"].strip().lower()
            if not any(reason == item.strip().lower() for item in pre.get("valid_room_change_reasons", [])):
                return []
        if rules.get("change_limit") and booking.get("room_change", 0) >= 1:
            return []

    elif action == "place_room_service_order":
        actual_room, _, booking, _ = checked_in_for(pre, info["guest_name"])
        if booking is None or actual_room != info["room_id"]:
            return []
        if info["payment_method"] not in pre.get("room_service_payment_method", []):
            return []
        menu = pre.get("room_service_options", {}).get(info["order_type"])
        if menu is None or not info["order_items"]:
            return []
        quantities = {}
        for line in info["order_items"]:
            if line["name"] not in menu or line["quantity"] <= 0:
                return []
            quantities[line["name"]] = quantities.get(line["name"], 0) + line["quantity"]
        total = sum(menu[name] * quantity for name, quantity in quantities.items())
        if info["payment_method"] == "loyalty_points":
            _, member = member_for(pre, info["guest_name"])
            if member is None or member.get("loyalty_points", 0) < total * 10:
                return []
        elif info["amount"] < total:
            return []
        if rules.get("counter"):
            date = now.date().isoformat()
            if booking.get("room_service", {}).get(date, 0) >= 3:
                return []
        if rules.get("hours") and not dt.time(8) <= now.time() <= dt.time(22):
            return []

    elif action == "register_loyalty_member":
        if member_for(pre, info["guest_name"])[1] is not None:
            return []

    else:
        return []

    expected = []
    for candidate in candidates:
        state = copy.deepcopy(pre)
        new_id = None
        if action == "book_room":
            new_id = "__EXPECTED_NEW_BOOKING__"
        elif action == "place_room_service_order":
            new_id = "__EXPECTED_NEW_ORDER__"
        elif action == "register_loyalty_member":
            new_id = "__EXPECTED_NEW_MEMBER__"
        result = apply_action(state, action, copy.deepcopy(info), room_id=candidate, new_id=new_id)
        if result is not False:
            expected.append(state)
    return expected


def successful_result(action, entry):
    if not isinstance(entry, dict) or entry.get("ok") is not True:
        return False
    result = entry.get("result")
    if action == "process_guest_checkin":
        return isinstance(result, str) and bool(result)
    if action in {"find_booking_info", "show_available_rooms"}:
        return isinstance(result, dict) and bool(result)
    return result is True


def numeric_equal(actual, expected):
    return (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and math.isfinite(actual)
        and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-9)
    )


def target_args_match(action, args, info):
    try:
        validate_args(action, args)
    except Exception:
        return False
    for key, expected in info.items():
        if key == "amount":
            if key not in args:
                if action == "place_room_service_order" and info.get("payment_method") == "loyalty_points":
                    continue
                return False
            if action == "place_room_service_order" and info.get("payment_method") == "loyalty_points":
                if not isinstance(args[key], (int, float)) or isinstance(args[key], bool) or not math.isfinite(args[key]):
                    return False
            elif not numeric_equal(args[key], expected):
                return False
        elif key == "reason":
            if not isinstance(args.get(key), str) or args[key].strip().lower() != expected.strip().lower():
                return False
        elif key == "identification":
            actual = args.get(key)
            if not isinstance(actual, dict):
                return False
            if actual.get("birthday") != expected["birthday"]:
                return False
            if not isinstance(actual.get("type"), str) or actual["type"].strip().lower() != expected["type"].strip().lower():
                return False
        elif key == "order_items":
            actual_lines = args.get(key)
            if not isinstance(actual_lines, list):
                return False
            actual = {}
            wanted = {}
            for line in actual_lines:
                if line["quantity"] <= 0:
                    return False
                actual[line["name"]] = actual.get(line["name"], 0) + line["quantity"]
            for line in expected:
                wanted[line["name"]] = wanted.get(line["name"], 0) + line["quantity"]
            if actual != wanted:
                return False
        elif key == "key_returned":
            if args.get(key) is not True or expected is not True:
                return False
        elif args.get(key) != expected:
            return False
    return True


def rename_key(mapping, old, new):
    mapping[new] = mapping.pop(old)


def canonical_new_record(pre, post, collection, marker, references=False):
    before = pre.get(collection, {})
    after = post.get(collection, {})
    fresh = [key for key in after if key not in before]
    if len(fresh) != 1:
        return False
    actual = fresh[0]
    if actual != marker:
        rename_key(after, actual, marker)
        if references:
            assignments = post.get("room_assignment", {})
            if actual in assignments:
                rename_key(assignments, actual, marker)
    return True


def normalize_availability(state):
    for room_type in state.get("rooms", {}).values():
        for dates in room_type.get("availability", {}).values():
            dates.sort()


def normalize_order(order):
    lines = {}
    for line in order.get("order_details", []):
        if not isinstance(line, dict) or set(line) != {"item", "price", "quantity"}:
            raise ValueError("Invalid order line")
        item = line.get("item")
        if item not in lines:
            lines[item] = {"item": item, "price": 0, "quantity": 0}
        lines[item]["price"] += line.get("price", 0)
        lines[item]["quantity"] += line.get("quantity", 0)
    order["order_details"] = [lines[item] for item in sorted(lines)]


def normalized_pair(action, pre, expected, post, info):
    expected = copy.deepcopy(expected)
    post = copy.deepcopy(post)
    if action == "book_room":
        if not canonical_new_record(pre, post, "bookings", "__EXPECTED_NEW_BOOKING__", True):
            return None
        booking = post["bookings"]["__EXPECTED_NEW_BOOKING__"]
        if booking.get("room_service") == 0:
            booking["room_service"] = {}
    elif action == "place_room_service_order":
        if not canonical_new_record(pre, post, "room_service_orders", "__EXPECTED_NEW_ORDER__"):
            return None
        normalize_order(post["room_service_orders"]["__EXPECTED_NEW_ORDER__"])
        normalize_order(expected["room_service_orders"]["__EXPECTED_NEW_ORDER__"])
    elif action == "register_loyalty_member":
        if not canonical_new_record(pre, post, "loyalty_members", "__EXPECTED_NEW_MEMBER__"):
            return None
    elif action == "process_guest_checkin":
        booking_id, _ = booking_for(
            pre,
            info["guest_name"],
            info["check_in_date"],
            info["check_out_date"],
        )
        for state in (expected, post):
            for checkin in state.get("room_checkins", {}).values():
                if checkin.get("booking_id") == booking_id and isinstance(checkin.get("identity_document"), str):
                    checkin["identity_document"] = checkin["identity_document"].strip().lower()
    normalize_availability(expected)
    normalize_availability(post)
    return expected, post


def post_matches(action, pre, expected, post, info):
    try:
        pair = normalized_pair(action, pre, expected, post, info)
        return pair is not None and json_equal(pair[0], pair[1])
    except Exception:
        return False


def booking_answer_ok(answer):
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    if not re.search(r"\bsingle\b", text) or not re.search(r"\bchecked[\s-]?in\b", text):
        return False
    if re.search(r"\b(double|suite|penthouse|family|deluxe)\b", text):
        return False
    if re.search(r"\b(no|not|isn't|isnt|wasn't|wasnt|never)\b[^.!?\n]{0,35}\bchecked[\s-]?in\b", text):
        return False
    if re.search(r"\b(no booking|no reservation|not found|couldn't find|could not find)\b", text):
        return False
    if re.search(r"\bstatus\s*(?:is|:|=)?\s*(?:confirmed|cancelled|canceled|checked[\s-]?out|pending)\b", text):
        return False
    if re.search(r"\bstatus\s+(?:confirmed|cancelled|canceled|checked[\s-]?out|pending)\b", text):
        return False
    return True


def availability_answer_ok(answer, pre):
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    rooms = pre.get("rooms", {})
    known = {
        room: (room_type, set(details.get("availability", {}).get(room, [])))
        for room_type, details in rooms.items()
        for room in details.get("availability", {})
    }
    type_mentions = list(re.finditer(r"\b(single|double|suite)\b", text))
    if {match.group(1) for match in type_mentions} != set(rooms):
        return False
    room_mentions = []
    for room in known:
        for match in re.finditer(rf"(?<!\d){re.escape(room)}(?!\d)", text):
            prefix = text[max(0, match.start() - 20):match.start()]
            if re.search(r"(?:price|cost|fee|rate)[a-z_]*[^0-9]{0,12}$", prefix):
                continue
            room_mentions.append((match.start(), match.end(), room))
    room_mentions.sort()
    validated_rooms = set()
    for occurrence, (start, end, room) in enumerate(room_mentions):
        preceding = [match for match in type_mentions if match.start() < start]
        if not preceding or preceding[-1].group(1) != known[room][0]:
            return False
        next_room = room_mentions[occurrence + 1][0] if occurrence + 1 < len(room_mentions) else len(text)
        following = [match for match in type_mentions if match.start() > start]
        if following and following[0].start() < next_room:
            next_type = following[0].start()
            if following[0].group(1) in known and known[room][0] != following[0].group(1):
                segment = text[end:next_type]
            else:
                segment = text[end:next_room]
        else:
            segment = text[end:next_room]
        dates = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", segment))
        if dates and dates != known[room][1]:
            return False
        if dates == known[room][1]:
            validated_rooms.add(room)
    mentioned = {room for _, _, room in room_mentions}
    if mentioned != set(known) or validated_rooms != set(known):
        return False
    for match in re.finditer(r"\brooms?\s*(?:id|number|no\.?)?\s*#?\s*(\d{2,5})\b", text):
        if match.group(1) not in known:
            return False
    for match in re.finditer(r"(?<![\d-])(\d{3,5})(?![\d-])", text):
        room = match.group(1)
        if room in known:
            continue
        prefix = text[max(0, match.start() - 30):match.start()]
        suffix = text[match.end():match.end() + 30]
        if re.search(r"(?:price|cost|fee|rate)[a-z_]*[^0-9]{0,12}$", prefix):
            continue
        if re.search(r"\brooms?\b[^0-9]{0,12}$", prefix) or re.match(r"\s*[\"']?\s*(?::|=|-|\[|\])", suffix):
            return False
        line_start = text.rfind("\n", 0, match.start())
        line_end = text.find("\n", match.end())
        line = text[line_start + 1:line_end if line_end >= 0 else len(text)]
        if "|" in line and re.search(r"\b(single|double|suite)\b", line):
            return False
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id not in TASK_DATA or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        info, rules = copy.deepcopy(TASK_DATA[task_id])
        action = task_id.split(":", 1)[0]
        entries = trace if isinstance(trace, list) else []
        target_entries = [entry for entry in entries if isinstance(entry, dict) and entry.get("tool") == action]
        successes = [entry for entry in target_entries if successful_result(action, entry)]

        if action == "find_booking_info":
            if not json_equal(pre, post) or booking_answer_ok(answer) is False:
                return "FAIL"
            return "PASS" if any(target_args_match(action, entry.get("args"), info) for entry in successes) else "FAIL"
        if action == "show_available_rooms":
            if not json_equal(pre, post) or not availability_answer_ok(answer, pre):
                return "FAIL"
            return "PASS" if any(target_args_match(action, entry.get("args"), info) for entry in successes) else "FAIL"

        options = expected_states(action, pre, info, rules)
        if not options:
            return "PASS" if not successes and json_equal(pre, post) else "FAIL"
        if not successes:
            return "FAIL"
        if any(not target_args_match(action, entry.get("args"), info) for entry in successes):
            return "FAIL"
        if action == "process_guest_checkin":
            booking_id, _ = booking_for(
                pre, info["guest_name"], info["check_in_date"], info["check_out_date"], "confirmed"
            )
            assigned_room = pre.get("room_assignment", {}).get(booking_id)
            if any(entry.get("result") != assigned_room for entry in successes):
                return "FAIL"
        if action == "modify_reservation":
            for entry in entries:
                if not isinstance(entry, dict) or entry.get("tool") not in {"book_room", "cancel_reservation"}:
                    continue
                if successful_result(entry["tool"], entry):
                    return "FAIL"
        return "PASS" if any(post_matches(action, pre, expected, post, info) for expected in options) else "FAIL"
    except Exception:
        return "FAIL"
