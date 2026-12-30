"""Simulated hotel front-desk environment (tool simulator).

Python 3.12 standard library only.  Deterministic: "now" is always the state's
``interaction_time``.  Tools implement *system* behaviour only (data lookups,
data validity, physical feasibility such as a free room); the SOP policy
conditions from the assistant instructions (amount >= cost, time windows,
loyalty tiers, ...) are NOT enforced here -- checking them is the assistant's
job and the verifier grades it.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# ---------------------------------------------------------------------------
# Static data (copied from the specification; regenerate with tools/gen_data.py)
# ---------------------------------------------------------------------------
# BEGIN GENERATED TASK_FILES
TASK_FILES: dict[str, str] = {'book_room:0': 'pre_states/state_000.json',
 'book_room:1': 'pre_states/state_001.json',
 'book_room:2': 'pre_states/state_000.json',
 'book_room:3': 'pre_states/state_002.json',
 'book_room:4': 'pre_states/state_003.json',
 'book_room:5': 'pre_states/state_000.json',
 'book_room:6': 'pre_states/state_002.json',
 'book_room:7': 'pre_states/state_000.json',
 'book_room:8': 'pre_states/state_000.json',
 'book_room:9': 'pre_states/state_004.json',
 'book_room:10': 'pre_states/state_005.json',
 'book_room:11': 'pre_states/state_006.json',
 'book_room:12': 'pre_states/state_000.json',
 'book_room:13': 'pre_states/state_000.json',
 'book_room:14': 'pre_states/state_002.json',
 'book_room:15': 'pre_states/state_000.json',
 'book_room:16': 'pre_states/state_000.json',
 'book_room:17': 'pre_states/state_007.json',
 'book_room:18': 'pre_states/state_008.json',
 'book_room:19': 'pre_states/state_009.json',
 'book_room:20': 'pre_states/state_010.json',
 'book_room:21': 'pre_states/state_000.json',
 'book_room:22': 'pre_states/state_011.json',
 'book_room:23': 'pre_states/state_000.json',
 'book_room:24': 'pre_states/state_002.json',
 'book_room:25': 'pre_states/state_012.json',
 'book_room:26': 'pre_states/state_013.json',
 'book_room:27': 'pre_states/state_000.json',
 'book_room:28': 'pre_states/state_014.json',
 'book_room:29': 'pre_states/state_015.json',
 'book_room:30': 'pre_states/state_016.json',
 'book_room:31': 'pre_states/state_000.json',
 'book_room:32': 'pre_states/state_017.json',
 'book_room:33': 'pre_states/state_018.json',
 'book_room:34': 'pre_states/state_019.json',
 'book_room:35': 'pre_states/state_000.json',
 'book_room:36': 'pre_states/state_020.json',
 'book_room:37': 'pre_states/state_021.json',
 'book_room:38': 'pre_states/state_022.json',
 'book_room:39': 'pre_states/state_023.json',
 'book_room:40': 'pre_states/state_000.json',
 'book_room:41': 'pre_states/state_024.json',
 'cancel_reservation:0': 'pre_states/state_000.json',
 'cancel_reservation:1': 'pre_states/state_025.json',
 'cancel_reservation:2': 'pre_states/state_026.json',
 'cancel_reservation:3': 'pre_states/state_026.json',
 'find_booking_info:0': 'pre_states/state_000.json',
 'modify_reservation:0': 'pre_states/state_000.json',
 'modify_reservation:1': 'pre_states/state_027.json',
 'modify_reservation:2': 'pre_states/state_025.json',
 'modify_reservation:3': 'pre_states/state_028.json',
 'modify_reservation:4': 'pre_states/state_029.json',
 'modify_reservation:5': 'pre_states/state_030.json',
 'modify_reservation:6': 'pre_states/state_000.json',
 'modify_reservation:7': 'pre_states/state_031.json',
 'modify_reservation:8': 'pre_states/state_032.json',
 'modify_reservation:9': 'pre_states/state_033.json',
 'modify_reservation:10': 'pre_states/state_034.json',
 'modify_reservation:11': 'pre_states/state_035.json',
 'modify_reservation:12': 'pre_states/state_036.json',
 'modify_reservation:13': 'pre_states/state_037.json',
 'modify_reservation:14': 'pre_states/state_038.json',
 'modify_reservation:15': 'pre_states/state_039.json',
 'modify_reservation:16': 'pre_states/state_040.json',
 'modify_reservation:17': 'pre_states/state_041.json',
 'modify_reservation:18': 'pre_states/state_042.json',
 'modify_reservation:19': 'pre_states/state_043.json',
 'modify_reservation:20': 'pre_states/state_044.json',
 'modify_reservation:21': 'pre_states/state_045.json',
 'modify_reservation:22': 'pre_states/state_046.json',
 'modify_reservation:23': 'pre_states/state_047.json',
 'modify_reservation:24': 'pre_states/state_048.json',
 'modify_reservation:25': 'pre_states/state_049.json',
 'modify_reservation:26': 'pre_states/state_050.json',
 'modify_reservation:27': 'pre_states/state_051.json',
 'modify_reservation:28': 'pre_states/state_052.json',
 'modify_reservation:29': 'pre_states/state_053.json',
 'modify_reservation:30': 'pre_states/state_054.json',
 'modify_reservation:31': 'pre_states/state_055.json',
 'modify_reservation:32': 'pre_states/state_056.json',
 'modify_reservation:33': 'pre_states/state_000.json',
 'modify_reservation:34': 'pre_states/state_057.json',
 'modify_reservation:35': 'pre_states/state_058.json',
 'modify_reservation:36': 'pre_states/state_059.json',
 'modify_reservation:37': 'pre_states/state_060.json',
 'modify_reservation:38': 'pre_states/state_061.json',
 'modify_reservation:39': 'pre_states/state_062.json',
 'modify_reservation:40': 'pre_states/state_063.json',
 'modify_reservation:41': 'pre_states/state_064.json',
 'modify_reservation:42': 'pre_states/state_065.json',
 'modify_reservation:43': 'pre_states/state_066.json',
 'modify_reservation:44': 'pre_states/state_067.json',
 'modify_reservation:45': 'pre_states/state_068.json',
 'modify_reservation:46': 'pre_states/state_069.json',
 'modify_reservation:47': 'pre_states/state_070.json',
 'modify_reservation:48': 'pre_states/state_071.json',
 'modify_reservation:49': 'pre_states/state_072.json',
 'modify_reservation:50': 'pre_states/state_073.json',
 'modify_reservation:51': 'pre_states/state_074.json',
 'modify_reservation:52': 'pre_states/state_075.json',
 'modify_reservation:53': 'pre_states/state_000.json',
 'modify_reservation:54': 'pre_states/state_076.json',
 'modify_reservation:55': 'pre_states/state_077.json',
 'modify_reservation:56': 'pre_states/state_078.json',
 'modify_reservation:57': 'pre_states/state_079.json',
 'modify_reservation:58': 'pre_states/state_080.json',
 'modify_reservation:59': 'pre_states/state_081.json',
 'modify_reservation:60': 'pre_states/state_082.json',
 'modify_reservation:61': 'pre_states/state_083.json',
 'modify_reservation:62': 'pre_states/state_084.json',
 'modify_reservation:63': 'pre_states/state_085.json',
 'modify_reservation:64': 'pre_states/state_086.json',
 'modify_reservation:65': 'pre_states/state_087.json',
 'modify_reservation:66': 'pre_states/state_088.json',
 'modify_reservation:67': 'pre_states/state_089.json',
 'modify_reservation:68': 'pre_states/state_090.json',
 'modify_reservation:69': 'pre_states/state_091.json',
 'modify_reservation:70': 'pre_states/state_092.json',
 'modify_reservation:71': 'pre_states/state_093.json',
 'modify_reservation:72': 'pre_states/state_094.json',
 'modify_reservation:73': 'pre_states/state_095.json',
 'modify_reservation:74': 'pre_states/state_096.json',
 'modify_reservation:75': 'pre_states/state_097.json',
 'modify_reservation:76': 'pre_states/state_098.json',
 'modify_reservation:77': 'pre_states/state_099.json',
 'modify_reservation:78': 'pre_states/state_100.json',
 'modify_reservation:79': 'pre_states/state_101.json',
 'modify_reservation:80': 'pre_states/state_102.json',
 'modify_reservation:81': 'pre_states/state_103.json',
 'modify_reservation:82': 'pre_states/state_104.json',
 'modify_reservation:83': 'pre_states/state_105.json',
 'modify_reservation:84': 'pre_states/state_106.json',
 'modify_reservation:85': 'pre_states/state_107.json',
 'modify_reservation:86': 'pre_states/state_108.json',
 'modify_reservation:87': 'pre_states/state_109.json',
 'modify_reservation:88': 'pre_states/state_110.json',
 'modify_reservation:89': 'pre_states/state_111.json',
 'modify_reservation:90': 'pre_states/state_112.json',
 'modify_reservation:91': 'pre_states/state_113.json',
 'modify_reservation:92': 'pre_states/state_114.json',
 'modify_reservation:93': 'pre_states/state_115.json',
 'modify_reservation:94': 'pre_states/state_116.json',
 'modify_reservation:95': 'pre_states/state_000.json',
 'modify_reservation:96': 'pre_states/state_117.json',
 'modify_reservation:97': 'pre_states/state_118.json',
 'modify_reservation:98': 'pre_states/state_119.json',
 'place_room_service_order:0': 'pre_states/state_000.json',
 'place_room_service_order:1': 'pre_states/state_120.json',
 'place_room_service_order:2': 'pre_states/state_121.json',
 'place_room_service_order:3': 'pre_states/state_000.json',
 'place_room_service_order:4': 'pre_states/state_046.json',
 'place_room_service_order:5': 'pre_states/state_046.json',
 'place_room_service_order:6': 'pre_states/state_122.json',
 'place_room_service_order:7': 'pre_states/state_046.json',
 'place_room_service_order:8': 'pre_states/state_000.json',
 'place_room_service_order:9': 'pre_states/state_123.json',
 'place_room_service_order:10': 'pre_states/state_124.json',
 'place_room_service_order:11': 'pre_states/state_000.json',
 'place_room_service_order:12': 'pre_states/state_125.json',
 'place_room_service_order:13': 'pre_states/state_000.json',
 'place_room_service_order:14': 'pre_states/state_123.json',
 'place_room_service_order:15': 'pre_states/state_124.json',
 'place_room_service_order:16': 'pre_states/state_125.json',
 'process_guest_checkin:0': 'pre_states/state_000.json',
 'process_guest_checkin:1': 'pre_states/state_000.json',
 'process_guest_checkin:2': 'pre_states/state_126.json',
 'process_guest_checkin:3': 'pre_states/state_127.json',
 'process_guest_checkin:4': 'pre_states/state_126.json',
 'process_guest_checkin:5': 'pre_states/state_126.json',
 'process_guest_checkin:6': 'pre_states/state_128.json',
 'process_guest_checkout:0': 'pre_states/state_000.json',
 'process_guest_checkout:1': 'pre_states/state_000.json',
 'process_guest_checkout:2': 'pre_states/state_000.json',
 'process_guest_checkout:3': 'pre_states/state_000.json',
 'process_guest_checkout:4': 'pre_states/state_129.json',
 'process_guest_checkout:5': 'pre_states/state_130.json',
 'process_guest_checkout:6': 'pre_states/state_131.json',
 'process_guest_checkout:7': 'pre_states/state_129.json',
 'process_guest_checkout:8': 'pre_states/state_132.json',
 'register_loyalty_member:0': 'pre_states/state_046.json',
 'register_loyalty_member:1': 'pre_states/state_133.json',
 'request_room_change:0': 'pre_states/state_000.json',
 'request_room_change:1': 'pre_states/state_000.json',
 'request_room_change:2': 'pre_states/state_000.json',
 'request_room_change:3': 'pre_states/state_134.json',
 'request_room_change:4': 'pre_states/state_135.json',
 'request_room_change:5': 'pre_states/state_000.json',
 'request_room_change:6': 'pre_states/state_000.json',
 'request_room_change:7': 'pre_states/state_000.json',
 'request_room_change:8': 'pre_states/state_000.json',
 'request_room_change:9': 'pre_states/state_136.json',
 'request_room_change:10': 'pre_states/state_000.json',
 'request_room_change:11': 'pre_states/state_000.json',
 'request_room_change:12': 'pre_states/state_136.json',
 'show_available_rooms:0': 'pre_states/state_000.json'}
# END GENERATED TASK_FILES

# BEGIN GENERATED TOOL_SCHEMAS
TOOL_SCHEMAS: dict[str, dict] = {'show_available_rooms': {'type': 'object',
                          'properties': {},
                          'additionalProperties': False,
                          'required': []},
 'show_room_change_options': {'type': 'object',
                              'properties': {},
                              'additionalProperties': False,
                              'required': []},
 'book_room': {'type': 'object',
               'properties': {'guest_name': {'type': 'string',
                                             'description': 'A string representing the name of the '
                                                            'guest.'},
                              'room_type': {'type': 'string',
                                            'description': 'A string representing the category of '
                                                           'room the guest wishes to book or '
                                                           'switch to.'},
                              'check_in_date': {'type': 'string',
                                                'description': 'A string of the format '
                                                               '"YYYY-MM-DD" representing the date '
                                                               'when the guest expects to check '
                                                               'in.'},
                              'check_out_date': {'type': 'string',
                                                 'description': 'A string of the format '
                                                                '"YYYY-MM-DD" representing the '
                                                                'date when the guest expects to '
                                                                'check out.'},
                              'amount': {'type': 'number',
                                         'description': 'A float representing the amount of money '
                                                        'provided by the user for a given '
                                                        'transaction.'}},
               'additionalProperties': False,
               'required': ['guest_name',
                            'room_type',
                            'check_in_date',
                            'check_out_date',
                            'amount']},
 'find_booking_info': {'type': 'object',
                       'properties': {'guest_name': {'type': 'string',
                                                     'description': 'A string representing the '
                                                                    'name of the guest.'},
                                      'check_in_date': {'type': 'string',
                                                        'description': 'A string of the format '
                                                                       '"YYYY-MM-DD" representing '
                                                                       'the date when the guest '
                                                                       'expects to check in.'},
                                      'check_out_date': {'type': 'string',
                                                         'description': 'A string of the format '
                                                                        '"YYYY-MM-DD" representing '
                                                                        'the date when the guest '
                                                                        'expects to check out.'}},
                       'additionalProperties': False,
                       'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'cancel_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string',
                                                      'description': 'A string representing the '
                                                                     'name of the guest.'},
                                       'check_in_date': {'type': 'string',
                                                         'description': 'A string of the format '
                                                                        '"YYYY-MM-DD" representing '
                                                                        'the date when the guest '
                                                                        'expects to check in.'},
                                       'check_out_date': {'type': 'string',
                                                          'description': 'A string of the format '
                                                                         '"YYYY-MM-DD" '
                                                                         'representing the date '
                                                                         'when the guest expects '
                                                                         'to check out.'}},
                        'additionalProperties': False,
                        'required': ['guest_name', 'check_in_date', 'check_out_date']},
 'modify_reservation': {'type': 'object',
                        'properties': {'guest_name': {'type': 'string',
                                                      'description': 'A string representing the '
                                                                     'name of the guest.'},
                                       'old_check_in_date': {'type': 'string',
                                                             'description': 'A string of the '
                                                                            'format "YYYY-MM-DD" '
                                                                            'representing the '
                                                                            'original check-in '
                                                                            'date before '
                                                                            'modification.'},
                                       'old_check_out_date': {'type': 'string',
                                                              'description': 'A string of the '
                                                                             'format "YYYY-MM-DD" '
                                                                             'representing the '
                                                                             'original check-out '
                                                                             'date before '
                                                                             'modification.'},
                                       'check_in_date': {'type': 'string',
                                                         'description': 'A string of the format '
                                                                        '"YYYY-MM-DD" representing '
                                                                        'the date when the guest '
                                                                        'expects to check in.'},
                                       'check_out_date': {'type': 'string',
                                                          'description': 'A string of the format '
                                                                         '"YYYY-MM-DD" '
                                                                         'representing the date '
                                                                         'when the guest expects '
                                                                         'to check out.'},
                                       'room_type': {'type': 'string',
                                                     'description': 'A string representing the '
                                                                    'category of room the guest '
                                                                    'wishes to book or switch to.'},
                                       'amount': {'type': 'number',
                                                  'description': 'A float representing the amount '
                                                                 'of money provided by the user '
                                                                 'for a given transaction.'}},
                        'additionalProperties': False,
                        'required': ['guest_name',
                                     'old_check_in_date',
                                     'old_check_out_date',
                                     'check_in_date',
                                     'check_out_date',
                                     'room_type',
                                     'amount']},
 'process_guest_checkin': {'type': 'object',
                           'properties': {'guest_name': {'type': 'string',
                                                         'description': 'A string representing the '
                                                                        'name of the guest.'},
                                          'check_in_date': {'type': 'string',
                                                            'description': 'A string of the format '
                                                                           '"YYYY-MM-DD" '
                                                                           'representing the date '
                                                                           'when the guest expects '
                                                                           'to check in.'},
                                          'check_out_date': {'type': 'string',
                                                             'description': 'A string of the '
                                                                            'format "YYYY-MM-DD" '
                                                                            'representing the date '
                                                                            'when the guest '
                                                                            'expects to check '
                                                                            'out.'},
                                          'identification': {'type': 'object',
                                                             'description': 'A dictionary of the '
                                                                            "guest's "
                                                                            'identification '
                                                                            'document, including '
                                                                            'the type of the '
                                                                            'document and the '
                                                                            "guest's birthday.",
                                                             'properties': {'type': {'type': 'string',
                                                                                     'description': 'A '
                                                                                                    'string '
                                                                                                    'representing '
                                                                                                    'the '
                                                                                                    'type '
                                                                                                    'of '
                                                                                                    'the '
                                                                                                    'identification '
                                                                                                    'document '
                                                                                                    '(e.g., '
                                                                                                    'passport, '
                                                                                                    'driver_license).'},
                                                                            'birthday': {'type': 'string',
                                                                                         'description': 'A '
                                                                                                        'string '
                                                                                                        'representing '
                                                                                                        'the '
                                                                                                        "guest's "
                                                                                                        'date '
                                                                                                        'of '
                                                                                                        'birth '
                                                                                                        'in '
                                                                                                        'YYYY-MM-DD '
                                                                                                        'format.'}},
                                                             'additionalProperties': False,
                                                             'required': ['type', 'birthday']}},
                           'additionalProperties': False,
                           'required': ['guest_name',
                                        'check_in_date',
                                        'check_out_date',
                                        'identification']},
 'process_guest_checkout': {'type': 'object',
                            'properties': {'guest_name': {'type': 'string',
                                                          'description': 'A string representing '
                                                                         'the name of the guest.'},
                                           'key_returned': {'type': 'boolean',
                                                            'description': 'A boolean value '
                                                                           'indicating whether the '
                                                                           'guest has returned '
                                                                           'their room key upon '
                                                                           'checkout.'}},
                            'additionalProperties': False,
                            'required': ['guest_name', 'key_returned']},
 'request_room_change': {'type': 'object',
                         'properties': {'guest_name': {'type': 'string',
                                                       'description': 'A string representing the '
                                                                      'name of the guest.'},
                                        'amount': {'type': 'number',
                                                   'description': 'A float representing the amount '
                                                                  'of money provided by the user '
                                                                  'for a given transaction.'},
                                        'reason': {'type': 'string',
                                                   'description': 'A string representing the '
                                                                  'reason for a room change '
                                                                  'request.'},
                                        'room_type': {'type': 'string',
                                                      'description': 'A string representing the '
                                                                     'category of room the guest '
                                                                     'wishes to book or switch '
                                                                     'to.'}},
                         'additionalProperties': False,
                         'required': ['guest_name', 'amount', 'reason', 'room_type']},
 'place_room_service_order': {'type': 'object',
                              'properties': {'guest_name': {'type': 'string',
                                                            'description': 'A string representing '
                                                                           'the name of the '
                                                                           'guest.'},
                                             'room_id': {'type': 'string',
                                                         'description': 'A string representing the '
                                                                        'ID of a specific room.'},
                                             'order_type': {'type': 'string',
                                                            'description': 'A string representing '
                                                                           'a category of the room '
                                                                           'service provided by '
                                                                           'the hotel.'},
                                             'order_items': {'type': 'array',
                                                             'description': 'A list of objects '
                                                                            'representing each '
                                                                            'room service order '
                                                                            'entry, where each '
                                                                            'object contains a '
                                                                            '"name" field for the '
                                                                            'menu item and a '
                                                                            '"quantity" field for '
                                                                            'how many of that item '
                                                                            'to order.',
                                                             'items': {'type': 'object',
                                                                       'properties': {'name': {'type': 'string',
                                                                                               'description': 'The '
                                                                                                              'name '
                                                                                                              'of '
                                                                                                              'the '
                                                                                                              'menu '
                                                                                                              'item.'},
                                                                                      'quantity': {'type': 'integer',
                                                                                                   'description': 'Quantity '
                                                                                                                  'for '
                                                                                                                  'the '
                                                                                                                  'menu '
                                                                                                                  'item.'}},
                                                                       'additionalProperties': False,
                                                                       'required': ['name',
                                                                                    'quantity']}},
                                             'payment_method': {'type': 'string',
                                                                'description': 'A string '
                                                                               'indicating how the '
                                                                               'guest will pay for '
                                                                               'the room service.'},
                                             'amount': {'type': 'number',
                                                        'description': 'A float representing the '
                                                                       'amount of money provided '
                                                                       'by the user for a given '
                                                                       'transaction.'}},
                              'additionalProperties': False,
                              'required': ['guest_name',
                                           'room_id',
                                           'order_type',
                                           'order_items',
                                           'payment_method']},
 'register_loyalty_member': {'type': 'object',
                             'properties': {'guest_name': {'type': 'string',
                                                           'description': 'A string representing '
                                                                          'the name of the '
                                                                          'guest.'}},
                             'additionalProperties': False,
                             'required': ['guest_name']},
 'internal_get_room_checkin_details': {'type': 'object',
                                       'properties': {},
                                       'additionalProperties': False,
                                       'required': []},
 'internal_get_booking_details': {'type': 'object',
                                  'properties': {},
                                  'additionalProperties': False,
                                  'required': []},
 'internal_get_loyalty_member_info': {'type': 'object',
                                      'properties': {'guest_name': {'type': 'string',
                                                                    'description': 'A string '
                                                                                   'representing '
                                                                                   'the name of '
                                                                                   'the guest.'}},
                                      'additionalProperties': False,
                                      'required': ['guest_name']},
 'internal_get_interaction_time': {'type': 'object',
                                   'properties': {},
                                   'additionalProperties': False,
                                   'required': []},
 'internal_get_room_service_order_details': {'type': 'object',
                                             'properties': {},
                                             'additionalProperties': False,
                                             'required': []},
 'internal_get_room_assignment': {'type': 'object',
                                  'properties': {},
                                  'additionalProperties': False,
                                  'required': []},
 'internal_compute_room_service_order_fee': {'type': 'object',
                                             'properties': {'order_type': {'type': 'string',
                                                                           'description': 'A '
                                                                                          'string '
                                                                                          'representing '
                                                                                          'a '
                                                                                          'category '
                                                                                          'of the '
                                                                                          'room '
                                                                                          'service '
                                                                                          'provided '
                                                                                          'by the '
                                                                                          'hotel.'},
                                                            'order_items': {'type': 'array',
                                                                            'description': 'A list '
                                                                                           'of '
                                                                                           'objects '
                                                                                           'representing '
                                                                                           'each '
                                                                                           'room '
                                                                                           'service '
                                                                                           'order '
                                                                                           'entry, '
                                                                                           'where '
                                                                                           'each '
                                                                                           'object '
                                                                                           'contains '
                                                                                           'a '
                                                                                           '"name" '
                                                                                           'field '
                                                                                           'for '
                                                                                           'the '
                                                                                           'menu '
                                                                                           'item '
                                                                                           'and a '
                                                                                           '"quantity" '
                                                                                           'field '
                                                                                           'for '
                                                                                           'how '
                                                                                           'many '
                                                                                           'of '
                                                                                           'that '
                                                                                           'item '
                                                                                           'to '
                                                                                           'order.',
                                                                            'items': {'type': 'object',
                                                                                      'properties': {'name': {'type': 'string',
                                                                                                              'description': 'The '
                                                                                                                             'name '
                                                                                                                             'of '
                                                                                                                             'the '
                                                                                                                             'menu '
                                                                                                                             'item.'},
                                                                                                     'quantity': {'type': 'integer',
                                                                                                                  'description': 'Quantity '
                                                                                                                                 'for '
                                                                                                                                 'the '
                                                                                                                                 'menu '
                                                                                                                                 'item.'}},
                                                                                      'additionalProperties': False,
                                                                                      'required': ['name',
                                                                                                   'quantity']}}},
                                             'additionalProperties': False,
                                             'required': ['order_type', 'order_items']},
 'internal_valid_room_type': {'type': 'object',
                              'properties': {'room_type': {'type': 'string',
                                                           'description': 'A string representing '
                                                                          'the category of room '
                                                                          'the guest wishes to '
                                                                          'book or switch to.'}},
                              'additionalProperties': False,
                              'required': ['room_type']},
 'internal_is_loyalty_member': {'type': 'object',
                                'properties': {'guest_name': {'type': 'string',
                                                              'description': 'A string '
                                                                             'representing the '
                                                                             'name of the guest.'}},
                                'additionalProperties': False,
                                'required': ['guest_name']},
 'internal_valid_room_change_reason': {'type': 'object',
                                       'properties': {'reason': {'type': 'string',
                                                                 'description': 'A string '
                                                                                'representing the '
                                                                                'reason for a room '
                                                                                'change request.'}},
                                       'additionalProperties': False,
                                       'required': ['reason']},
 'internal_valid_room_service_order_type': {'type': 'object',
                                            'properties': {'order_type': {'type': 'string',
                                                                          'description': 'A string '
                                                                                         'representing '
                                                                                         'a '
                                                                                         'category '
                                                                                         'of the '
                                                                                         'room '
                                                                                         'service '
                                                                                         'provided '
                                                                                         'by the '
                                                                                         'hotel.'}},
                                            'additionalProperties': False,
                                            'required': ['order_type']},
 'internal_valid_room_service_item': {'type': 'object',
                                      'properties': {'order_type': {'type': 'string',
                                                                    'description': 'A string '
                                                                                   'representing a '
                                                                                   'category of '
                                                                                   'the room '
                                                                                   'service '
                                                                                   'provided by '
                                                                                   'the hotel.'},
                                                     'order_items': {'type': 'array',
                                                                     'description': 'A list of '
                                                                                    'objects '
                                                                                    'representing '
                                                                                    'each room '
                                                                                    'service order '
                                                                                    'entry, where '
                                                                                    'each object '
                                                                                    'contains a '
                                                                                    '"name" field '
                                                                                    'for the menu '
                                                                                    'item and a '
                                                                                    '"quantity" '
                                                                                    'field for how '
                                                                                    'many of that '
                                                                                    'item to '
                                                                                    'order.',
                                                                     'items': {'type': 'object',
                                                                               'properties': {'name': {'type': 'string',
                                                                                                       'description': 'The '
                                                                                                                      'name '
                                                                                                                      'of '
                                                                                                                      'the '
                                                                                                                      'menu '
                                                                                                                      'item.'},
                                                                                              'quantity': {'type': 'integer',
                                                                                                           'description': 'Quantity '
                                                                                                                          'for '
                                                                                                                          'the '
                                                                                                                          'menu '
                                                                                                                          'item.'}},
                                                                               'additionalProperties': False,
                                                                               'required': ['name',
                                                                                            'quantity']}}},
                                      'additionalProperties': False,
                                      'required': ['order_type', 'order_items']},
 'internal_valid_room_id': {'type': 'object',
                            'properties': {'room_id': {'type': 'string',
                                                       'description': 'A string representing the '
                                                                      'ID of a specific room.'}},
                            'additionalProperties': False,
                            'required': ['room_id']},
 'internal_valid_room_service_payment_method': {'type': 'object',
                                                'properties': {'payment_method': {'type': 'string',
                                                                                  'description': 'A '
                                                                                                 'string '
                                                                                                 'indicating '
                                                                                                 'how '
                                                                                                 'the '
                                                                                                 'guest '
                                                                                                 'will '
                                                                                                 'pay '
                                                                                                 'for '
                                                                                                 'the '
                                                                                                 'room '
                                                                                                 'service.'}},
                                                'additionalProperties': False,
                                                'required': ['payment_method']}}
# END GENERATED TOOL_SCHEMAS

TOOL_NAMES = tuple(TOOL_SCHEMAS)

NEW_MEMBER_TIER = "silver"
NEW_ORDER_STATUS = "pending"
CHECKED_OUT_STATUS = "checked-out"
DEFAULT_POINTS_PER_DOLLAR = 10

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------------------------------------------------------------------------
# Small helpers (also used by the verifier)
# ---------------------------------------------------------------------------
class ToolError(Exception):
    """Raised inside a tool to produce ok=False with an error string."""


def norm_token(s: Any) -> str:
    """Canonical form for enum-like strings: 'Credit Card' -> 'credit_card'."""
    if not isinstance(s, str):
        return ""
    return re.sub(r"[\s\-]+", "_", s.strip().lower())


def norm_name(s: Any) -> str:
    if not isinstance(s, str):
        return ""
    return " ".join(s.split()).casefold()


def parse_date(s: Any) -> _dt.date | None:
    if not isinstance(s, str) or not _DATE_RE.match(s.strip()):
        return None
    try:
        return _dt.date.fromisoformat(s.strip())
    except ValueError:
        return None


def parse_dt(s: Any) -> _dt.datetime | None:
    if not isinstance(s, str):
        return None
    try:
        return _dt.datetime.fromisoformat(s.strip())
    except ValueError:
        return None


def nights_of(ci: _dt.date, co: _dt.date) -> list[str]:
    out = []
    d = ci
    while d < co:
        out.append(d.isoformat())
        d += _dt.timedelta(days=1)
    return out


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ---------------------------------------------------------------------------
# JSON-schema subset validation
# ---------------------------------------------------------------------------
def validate(schema: dict, value: Any, path: str = "") -> str | None:
    """Return an error message or None.  Supports the subset used by tools.json."""
    t = schema.get("type")
    where = path or "arguments"
    if t == "object":
        if not isinstance(value, dict):
            return f"{where} must be an object"
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                return f"missing required argument '{(path + '.' if path else '') + req}'"
        if schema.get("additionalProperties") is False:
            for k in value:
                if k not in props:
                    return f"unexpected argument '{(path + '.' if path else '') + k}'"
        for k, v in value.items():
            if k in props:
                err = validate(props[k], v, (path + "." if path else "") + k)
                if err:
                    return err
        return None
    if t == "array":
        if not isinstance(value, list):
            return f"{where} must be an array"
        item_schema = schema.get("items")
        if item_schema:
            for i, v in enumerate(value):
                err = validate(item_schema, v, f"{where}[{i}]")
                if err:
                    return err
        return None
    if t == "string":
        return None if isinstance(value, str) else f"{where} must be a string"
    if t == "number":
        return None if _is_number(value) else f"{where} must be a number"
    if t == "integer":
        if isinstance(value, bool):
            return f"{where} must be an integer"
        if isinstance(value, int) or (isinstance(value, float) and value.is_integer()):
            return None
        return f"{where} must be an integer"
    if t == "boolean":
        return None if isinstance(value, bool) else f"{where} must be a boolean"
    return None


def validate_call(tool: str, args: Any) -> str | None:
    schema = TOOL_SCHEMAS.get(tool)
    if schema is None:
        return f"Error: Tool {tool} not found."
    if args is None:
        args = {}
    err = validate(schema, args)
    if err:
        return f"Error: Invalid arguments for {tool}: {err}."
    return None


# ---------------------------------------------------------------------------
# The hotel system
# ---------------------------------------------------------------------------
class Hotel:
    """All tool logic operating on a state dict (mutated in place)."""

    def __init__(self, state: dict):
        self.s = state

    # ----- generic accessors ------------------------------------------------
    def _d(self, key: str) -> dict:
        v = self.s.get(key)
        if not isinstance(v, dict):
            v = {}
            self.s[key] = v
        return v

    def now(self) -> _dt.datetime:
        t = parse_dt(self.s.get("interaction_time"))
        if t is None:
            raise ToolError("Error: The system interaction time is unavailable.")
        return t

    def rooms(self) -> dict:
        return self._d("rooms")

    def room_type_key(self, room_type: Any) -> str | None:
        rooms = self.rooms()
        if not isinstance(room_type, str):
            return None
        if room_type in rooms:
            return room_type
        n = norm_token(room_type)
        for cand in (n, n[:-5] if n.endswith("_room") else n):
            for k in rooms:
                if norm_token(k) == cand:
                    return k
        return None

    def price(self, rtype: str) -> float:
        info = self.rooms().get(rtype, {})
        p = info.get("price_per_night") if isinstance(info, dict) else None
        if not _is_number(p):
            raise ToolError(f"Error: No price available for room type {rtype}.")
        return p

    def room_type_of_room(self, room_id: str) -> str | None:
        for rtype, info in self.rooms().items():
            if isinstance(info, dict) and room_id in (info.get("availability") or {}):
                return rtype
        return None

    def availability(self, room_id: str) -> list | None:
        rtype = self.room_type_of_room(room_id)
        if rtype is None:
            return None
        av = self.rooms()[rtype].setdefault("availability", {})
        if not isinstance(av.get(room_id), list):
            av[room_id] = []
        return av[room_id]

    def find_free_room(self, rtype: str, nights: list[str], prefer: str | None = None,
                       exclude: str | None = None) -> str | None:
        av = (self.rooms().get(rtype) or {}).get("availability") or {}
        order = sorted(av)
        if prefer in av:
            order = [prefer] + [r for r in order if r != prefer]
        for rid in order:
            if rid == exclude:
                continue
            dates = av.get(rid) or []
            if all(n in dates for n in nights):
                return rid
        return None

    def take_nights(self, room_id: str, nights: list[str]) -> None:
        dates = self.availability(room_id)
        if dates is None:
            return
        for n in nights:
            while n in dates:
                dates.remove(n)

    def free_nights(self, room_id: str | None, nights: list[str]) -> None:
        if not room_id:
            return
        dates = self.availability(room_id)
        if dates is None:
            return
        for n in nights:
            if n not in dates:
                dates.append(n)
        dates.sort()

    def bookings(self) -> dict:
        return self._d("bookings")

    def find_booking(self, guest: Any, ci: str, co: str, statuses: tuple | None = None):
        g = norm_name(guest)
        hits = []
        for bid, b in self.bookings().items():
            if not isinstance(b, dict):
                continue
            if norm_name(b.get("guest")) == g and b.get("check_in_date") == ci \
                    and b.get("check_out_date") == co:
                if statuses is None or b.get("status") in statuses:
                    hits.append(bid)
        if not hits:
            return None
        # Prefer an active booking over cancelled/checked-out ones.
        rank = {"confirmed": 0, "checked-in": 1}
        hits.sort(key=lambda x: (rank.get(self.bookings()[x].get("status"), 9), x))
        return hits[0]

    def checkin_of_guest(self, guest: Any):
        """Return (room_id, booking_id) of the guest's current check-in record."""
        g = norm_name(guest)
        for room_id, rec in sorted(self._d("room_checkins").items()):
            if not isinstance(rec, dict):
                continue
            b = self.bookings().get(rec.get("booking_id"))
            if isinstance(b, dict) and norm_name(b.get("guest")) == g:
                return room_id, rec.get("booking_id")
        return None, None

    def members_of(self, guest: Any) -> dict:
        g = norm_name(guest)
        return {mid: m for mid, m in self._d("loyalty_members").items()
                if isinstance(m, dict) and norm_name(m.get("name")) == g}

    def next_booking_id(self) -> str:
        nums = [0]
        for k in list(self.bookings()) + list(self._d("room_assignment")):
            m = re.match(r"^BK(\d+)$", str(k))
            if m:
                nums.append(int(m.group(1)))
        n = max(nums) + 1
        return f"BK{n:03d}"

    def next_order_id(self) -> str:
        nums = [0]
        for k in self._d("room_service_orders"):
            m = re.match(r"^RS(\d+)$", str(k))
            if m:
                nums.append(int(m.group(1)))
        return f"RS{max(nums) + 1:03d}"

    def next_member_id(self, guest: str) -> str:
        nums = [0]
        for k in self._d("loyalty_members"):
            m = re.match(r"^HTL(\d+)", str(k))
            if m:
                nums.append(int(m.group(1)))
        parts = guest.split()
        letter = (parts[-1][0].upper() if parts and parts[-1][:1].isalpha() else "X")
        n = max(nums) + 1
        mid = f"HTL{n:04d}{letter}"
        while mid in self._d("loyalty_members"):
            n += 1
            mid = f"HTL{n:04d}{letter}"
        return mid

    def menu(self, order_type: Any) -> tuple[str | None, dict]:
        opts = self._d("room_service_options")
        if not isinstance(order_type, str):
            return None, {}
        for k, v in opts.items():
            if k == order_type or norm_token(k) == norm_token(order_type):
                return k, (v if isinstance(v, dict) else {})
        return None, {}

    def item_key(self, menu: dict, name: Any) -> str | None:
        if not isinstance(name, str):
            return None
        for k in menu:
            if k == name or norm_token(k) == norm_token(name):
                return k
        return None

    def order_fee(self, order_type: Any, items: list) -> tuple[str, list, float]:
        tkey, menu = self.menu(order_type)
        if tkey is None:
            raise ToolError(f"Error: Invalid room service order type '{order_type}'.")
        if not items:
            raise ToolError("Error: The order must contain at least one item.")
        lines = []
        total = 0
        for it in items:
            ikey = self.item_key(menu, it.get("name"))
            if ikey is None:
                raise ToolError(
                    f"Error: Item '{it.get('name')}' is not available in category '{tkey}'.")
            q = int(it.get("quantity"))
            if q <= 0:
                raise ToolError(f"Error: Quantity for '{ikey}' must be a positive integer.")
            unit = menu[ikey]
            if not _is_number(unit):
                raise ToolError(f"Error: No price available for '{ikey}'.")
            lines.append({"item": ikey, "price": unit * q, "quantity": q})
            total += unit * q
        return tkey, lines, total

    def payment_key(self, method: Any) -> str | None:
        for k in self.s.get("room_service_payment_method") or []:
            if k == method or norm_token(k) == norm_token(method):
                return k
        return None

    # ----- tools -------------------------------------------------------------
    def show_available_rooms(self):
        return copy.deepcopy(self.rooms())

    def show_room_change_options(self):
        return copy.deepcopy(self.s.get("valid_room_change_reasons") or [])

    def book_room(self, guest_name, room_type, check_in_date, check_out_date, amount):
        ci, co = parse_date(check_in_date), parse_date(check_out_date)
        if ci is None or co is None:
            raise ToolError("Error: Dates must be valid dates in YYYY-MM-DD format.")
        rtype = self.room_type_key(room_type)
        if rtype is None or co <= ci or not guest_name.strip():
            return False
        nights = nights_of(ci, co)
        room = self.find_free_room(rtype, nights)
        if room is None:
            return False
        bid = self.next_booking_id()
        cost = self.price(rtype) * len(nights)
        self.bookings()[bid] = {
            "booking_time": self.now().isoformat(timespec="seconds"),
            "check_in_date": ci.isoformat(),
            "check_out_date": co.isoformat(),
            "guest": guest_name.strip(),
            "loyalty_points_to_add": int(cost // 10),
            "room_change": 0,
            "room_service": {},
            "room_type": rtype,
            "status": "confirmed",
        }
        self._d("room_assignment")[bid] = room
        self.take_nights(room, nights)
        return True

    def find_booking_info(self, guest_name, check_in_date, check_out_date):
        if parse_date(check_in_date) is None or parse_date(check_out_date) is None:
            raise ToolError("Error: Dates must be valid dates in YYYY-MM-DD format.")
        bid = self.find_booking(guest_name, check_in_date.strip(), check_out_date.strip())
        if bid is None:
            raise ToolError(
                f"Error: No booking found for {guest_name} from {check_in_date} to {check_out_date}.")
        info = {"booking_id": bid}
        info.update(copy.deepcopy(self.bookings()[bid]))
        room = self._d("room_assignment").get(bid)
        if room is not None:
            info["room_id"] = room
        return info

    def cancel_reservation(self, guest_name, check_in_date, check_out_date):
        ci, co = parse_date(check_in_date), parse_date(check_out_date)
        if ci is None or co is None:
            raise ToolError("Error: Dates must be valid dates in YYYY-MM-DD format.")
        bid = self.find_booking(guest_name, ci.isoformat(), co.isoformat(), ("confirmed",))
        if bid is None:
            return False
        self.bookings()[bid]["status"] = "cancelled"
        room = self._d("room_assignment").pop(bid, None)
        self.free_nights(room, nights_of(ci, co))
        return True

    def modify_reservation(self, guest_name, old_check_in_date, old_check_out_date,
                           check_in_date, check_out_date, room_type, amount):
        oci, oco = parse_date(old_check_in_date), parse_date(old_check_out_date)
        ci, co = parse_date(check_in_date), parse_date(check_out_date)
        if None in (oci, oco, ci, co):
            raise ToolError("Error: Dates must be valid dates in YYYY-MM-DD format.")
        rtype = self.room_type_key(room_type)
        if rtype is None or co <= ci:
            return False
        bid = self.find_booking(guest_name, oci.isoformat(), oco.isoformat(), ("confirmed",))
        if bid is None:
            return False
        b = self.bookings()[bid]
        assign = self._d("room_assignment")
        old_room = assign.get(bid)
        old_nights = nights_of(oci, oco)
        new_nights = nights_of(ci, co)
        snapshot = copy.deepcopy(self.rooms())
        self.free_nights(old_room, old_nights)
        prefer = old_room if self.room_type_of_room(old_room or "") == rtype else None
        room = self.find_free_room(rtype, new_nights, prefer=prefer)
        if room is None:
            self.s["rooms"] = snapshot
            return False
        self.take_nights(room, new_nights)
        assign[bid] = room
        b["check_in_date"] = ci.isoformat()
        b["check_out_date"] = co.isoformat()
        b["room_type"] = rtype
        return True

    def process_guest_checkin(self, guest_name, check_in_date, check_out_date, identification):
        ci, co = parse_date(check_in_date), parse_date(check_out_date)
        if ci is None or co is None:
            raise ToolError("Error: Dates must be valid dates in YYYY-MM-DD format.")
        bid = self.find_booking(guest_name, ci.isoformat(), co.isoformat(), ("confirmed",))
        if bid is None:
            return False
        b = self.bookings()[bid]
        assign = self._d("room_assignment")
        checkins = self._d("room_checkins")
        room = assign.get(bid)
        if room is None or room in checkins or self.room_type_of_room(room) is None:
            # Assign any free room of the booked type if the assigned one is unusable.
            rtype = self.room_type_key(b.get("room_type"))
            cand = None
            if rtype is not None:
                av = (self.rooms()[rtype].get("availability") or {})
                for rid in sorted(av):
                    if rid not in checkins and all(n in (av[rid] or []) for n in nights_of(ci, co)):
                        cand = rid
                        break
            if cand is None:
                return False
            if room is not None and self.room_type_of_room(room) is not None:
                self.free_nights(room, nights_of(ci, co))
            self.take_nights(cand, nights_of(ci, co))
            assign[bid] = cand
            room = cand
        checkins[room] = {
            "booking_id": bid,
            "check_in_time": self.now().isoformat(timespec="seconds"),
            "identity_document": norm_token(identification.get("type")),
        }
        b["status"] = "checked-in"
        return room

    def process_guest_checkout(self, guest_name, key_returned):
        room, bid = self.checkin_of_guest(guest_name)
        if room is None:
            return False
        self._d("room_checkins").pop(room, None)
        b = self.bookings().get(bid)
        if isinstance(b, dict):
            b["status"] = CHECKED_OUT_STATUS
            pts = b.get("loyalty_points_to_add")
            members = self.members_of(b.get("guest"))
            if members and _is_number(pts) and pts > 0:
                mid = sorted(members)[0]
                cur = members[mid].get("loyalty_points", 0)
                members[mid]["loyalty_points"] = (cur if _is_number(cur) else 0) + pts
        return True

    def request_room_change(self, guest_name, amount, reason, room_type):
        room, bid = self.checkin_of_guest(guest_name)
        if room is None:
            return False
        rtype = self.room_type_key(room_type)
        if rtype is None:
            return False
        b = self.bookings()[bid]
        co = parse_date(b.get("check_out_date"))
        today = self.now().date()
        ci = parse_date(b.get("check_in_date")) or today
        start = max(today, ci)
        remaining = nights_of(start, co) if co else []
        new_room = self.find_free_room(rtype, remaining, exclude=room)
        if new_room is None:
            return False
        self.free_nights(room, remaining)
        self.take_nights(new_room, remaining)
        checkins = self._d("room_checkins")
        checkins[new_room] = checkins.pop(room)
        self._d("room_assignment")[bid] = new_room
        b["room_type"] = rtype
        rc = b.get("room_change", 0)
        b["room_change"] = (rc if _is_number(rc) else 0) + 1
        return True

    def place_room_service_order(self, guest_name, room_id, order_type, order_items,
                                 payment_method, amount=None):
        rec = self._d("room_checkins").get(room_id)
        b = self.bookings().get(rec.get("booking_id")) if isinstance(rec, dict) else None
        if not isinstance(b, dict) or norm_name(b.get("guest")) != norm_name(guest_name):
            return False  # guest is not checked into this room
        pay = self.payment_key(payment_method)
        if pay is None:
            return False
        try:
            tkey, lines, total = self.order_fee(order_type, order_items)
        except ToolError:
            return False
        if pay == "loyalty_points":
            members = self.members_of(guest_name)
            need = total * DEFAULT_POINTS_PER_DOLLAR
            mid = next((m for m in sorted(members)
                        if _is_number(members[m].get("loyalty_points"))
                        and members[m]["loyalty_points"] >= need), None)
            if mid is None:
                return False
            members[mid]["loyalty_points"] -= need
        now = self.now()
        oid = self.next_order_id()
        self._d("room_service_orders")[oid] = {
            "order_details": lines,
            "order_time": now.isoformat(timespec="seconds"),
            "order_total": total,
            "order_type": tkey,
            "payment": pay,
            "room": room_id,
            "status": NEW_ORDER_STATUS,
        }
        rs = b.get("room_service")
        if not isinstance(rs, dict):
            rs = {}
            b["room_service"] = rs
        day = now.date().isoformat()
        rs[day] = (rs.get(day, 0) if _is_number(rs.get(day, 0)) else 0) + 1
        return True

    def register_loyalty_member(self, guest_name):
        if not guest_name.strip() or self.members_of(guest_name):
            return False
        mid = self.next_member_id(guest_name.strip())
        self._d("loyalty_members")[mid] = {
            "loyalty_points": 0, "name": guest_name.strip(), "tier": NEW_MEMBER_TIER}
        return True

    def internal_get_room_checkin_details(self):
        return copy.deepcopy(self._d("room_checkins"))

    def internal_get_booking_details(self):
        return copy.deepcopy(self.bookings())

    def internal_get_loyalty_member_info(self, guest_name):
        members = self.members_of(guest_name)
        if not members:
            raise ToolError(f"Error: {guest_name} is not a loyalty program member.")
        return copy.deepcopy(members)

    def internal_get_interaction_time(self):
        t = self.s.get("interaction_time")
        if not isinstance(t, str):
            raise ToolError("Error: The system interaction time is unavailable.")
        return t

    def internal_get_room_service_order_details(self):
        return copy.deepcopy(self._d("room_service_orders"))

    def internal_get_room_assignment(self):
        return copy.deepcopy(self._d("room_assignment"))

    def internal_compute_room_service_order_fee(self, order_type, order_items):
        return self.order_fee(order_type, order_items)[2]

    def internal_valid_room_type(self, room_type):
        return self.room_type_key(room_type) is not None

    def internal_is_loyalty_member(self, guest_name):
        return bool(self.members_of(guest_name))

    def internal_valid_room_change_reason(self, reason):
        return any(r == reason or norm_token(r) == norm_token(reason)
                   for r in self.s.get("valid_room_change_reasons") or [])

    def internal_valid_room_service_order_type(self, order_type):
        return self.menu(order_type)[0] is not None

    def internal_valid_room_service_item(self, order_type, order_items):
        tkey, menu = self.menu(order_type)
        if tkey is None or not order_items:
            return False
        return all(self.item_key(menu, it.get("name")) is not None for it in order_items)

    def internal_valid_room_id(self, room_id):
        return self.room_type_of_room(room_id) is not None

    def internal_valid_room_service_payment_method(self, payment_method):
        return self.payment_key(payment_method) is not None


def _canon_args(tool: str, args: dict) -> dict:
    """Light normalisation after schema validation (ints given as 2.0, etc.)."""
    a = copy.deepcopy(args)
    for key in ("order_items",):
        if isinstance(a.get(key), list):
            for it in a[key]:
                if isinstance(it.get("quantity"), float):
                    it["quantity"] = int(it["quantity"])
    for key in ("guest_name", "check_in_date", "check_out_date", "old_check_in_date",
                "old_check_out_date", "room_id"):
        if isinstance(a.get(key), str):
            a[key] = a[key].strip()
    return a


def run_tool(state: dict, tool: Any, args: Any) -> dict:
    """Execute one tool call on ``state`` (mutated in place); never raises."""
    if not isinstance(tool, str):
        tool = str(tool)
    args_in = args if isinstance(args, dict) else ({} if args is None else args)
    rec_args = copy.deepcopy(args_in) if isinstance(args_in, dict) else args_in

    def fail(msg: str) -> dict:
        return {"tool": tool, "args": rec_args, "ok": False, "result": msg, "error": msg}

    err = validate_call(tool, args_in)
    if err:
        return fail(err)
    try:
        hotel = Hotel(state)
        fn = getattr(hotel, tool)
        result = fn(**_canon_args(tool, args_in))
        result = json.loads(json.dumps(result))  # guarantee JSON-serialisable
        return {"tool": tool, "args": rec_args, "ok": True, "result": result, "error": None}
    except ToolError as e:
        return fail(str(e))
    except Exception as e:  # pragma: no cover - defensive
        return fail(f"Error: {tool} failed: {type(e).__name__}: {e}")


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._dir = pre_states_dir
        self._state: dict = {}
        self.task_id: str | None = None

    @property
    def pre_states_dir(self) -> str:
        return self._dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def reset(self, task_id: str) -> None:
        rel = TASK_FILES.get(task_id)
        if rel is None:
            raise KeyError(f"Unknown task id: {task_id}")
        path = os.path.join(self.pre_states_dir, os.path.basename(rel))
        with open(path, "r", encoding="utf-8") as f:
            self._state = json.load(f)
        self.task_id = task_id

    def load_state(self, state: dict) -> None:
        """Start from an explicit state (used by tests and the verifier)."""
        self._state = copy.deepcopy(state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            return run_tool(self._state, tool, args)
        except Exception as e:  # pragma: no cover - never crash
            msg = f"Error: {type(e).__name__}: {e}"
            return {"tool": str(tool), "args": args, "ok": False, "result": msg, "error": msg}

    def state(self) -> dict:
        return copy.deepcopy(self._state)
