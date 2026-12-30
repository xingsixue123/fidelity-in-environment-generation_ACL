"""Simulated hotel front-desk environment for SOP-following evaluation.

All state changes are deterministic and driven solely by pre-state files and the
interaction_time stored in each pre-state (no wall-clock time).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from datetime import date, datetime, time, timedelta

DEFAULT_PRE_STATES = "<data>/pre_states"

ALLOWED_ID_TYPES = ("driver_license", "passport", "state_id", "military_id")


class _ToolError(Exception):
    """A bad call / missing data error that should be returned with ok=False."""


TOOL_SCHEMAS = {'show_available_rooms': {'type': 'object',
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

TASK_STATE_FILES = {'book_room:0': 'state_000.json',
 'book_room:1': 'state_001.json',
 'book_room:2': 'state_000.json',
 'book_room:3': 'state_002.json',
 'book_room:4': 'state_003.json',
 'book_room:5': 'state_000.json',
 'book_room:6': 'state_002.json',
 'book_room:7': 'state_000.json',
 'book_room:8': 'state_000.json',
 'book_room:9': 'state_004.json',
 'book_room:10': 'state_005.json',
 'book_room:11': 'state_006.json',
 'book_room:12': 'state_000.json',
 'book_room:13': 'state_000.json',
 'book_room:14': 'state_002.json',
 'book_room:15': 'state_000.json',
 'book_room:16': 'state_000.json',
 'book_room:17': 'state_007.json',
 'book_room:18': 'state_008.json',
 'book_room:19': 'state_009.json',
 'book_room:20': 'state_010.json',
 'book_room:21': 'state_000.json',
 'book_room:22': 'state_011.json',
 'book_room:23': 'state_000.json',
 'book_room:24': 'state_002.json',
 'book_room:25': 'state_012.json',
 'book_room:26': 'state_013.json',
 'book_room:27': 'state_000.json',
 'book_room:28': 'state_014.json',
 'book_room:29': 'state_015.json',
 'book_room:30': 'state_016.json',
 'book_room:31': 'state_000.json',
 'book_room:32': 'state_017.json',
 'book_room:33': 'state_018.json',
 'book_room:34': 'state_019.json',
 'book_room:35': 'state_000.json',
 'book_room:36': 'state_020.json',
 'book_room:37': 'state_021.json',
 'book_room:38': 'state_022.json',
 'book_room:39': 'state_023.json',
 'book_room:40': 'state_000.json',
 'book_room:41': 'state_024.json',
 'cancel_reservation:0': 'state_000.json',
 'cancel_reservation:1': 'state_025.json',
 'cancel_reservation:2': 'state_026.json',
 'cancel_reservation:3': 'state_026.json',
 'find_booking_info:0': 'state_000.json',
 'modify_reservation:0': 'state_000.json',
 'modify_reservation:1': 'state_027.json',
 'modify_reservation:2': 'state_025.json',
 'modify_reservation:3': 'state_028.json',
 'modify_reservation:4': 'state_029.json',
 'modify_reservation:5': 'state_030.json',
 'modify_reservation:6': 'state_000.json',
 'modify_reservation:7': 'state_031.json',
 'modify_reservation:8': 'state_032.json',
 'modify_reservation:9': 'state_033.json',
 'modify_reservation:10': 'state_034.json',
 'modify_reservation:11': 'state_035.json',
 'modify_reservation:12': 'state_036.json',
 'modify_reservation:13': 'state_037.json',
 'modify_reservation:14': 'state_038.json',
 'modify_reservation:15': 'state_039.json',
 'modify_reservation:16': 'state_040.json',
 'modify_reservation:17': 'state_041.json',
 'modify_reservation:18': 'state_042.json',
 'modify_reservation:19': 'state_043.json',
 'modify_reservation:20': 'state_044.json',
 'modify_reservation:21': 'state_045.json',
 'modify_reservation:22': 'state_046.json',
 'modify_reservation:23': 'state_047.json',
 'modify_reservation:24': 'state_048.json',
 'modify_reservation:25': 'state_049.json',
 'modify_reservation:26': 'state_050.json',
 'modify_reservation:27': 'state_051.json',
 'modify_reservation:28': 'state_052.json',
 'modify_reservation:29': 'state_053.json',
 'modify_reservation:30': 'state_054.json',
 'modify_reservation:31': 'state_055.json',
 'modify_reservation:32': 'state_056.json',
 'modify_reservation:33': 'state_000.json',
 'modify_reservation:34': 'state_057.json',
 'modify_reservation:35': 'state_058.json',
 'modify_reservation:36': 'state_059.json',
 'modify_reservation:37': 'state_060.json',
 'modify_reservation:38': 'state_061.json',
 'modify_reservation:39': 'state_062.json',
 'modify_reservation:40': 'state_063.json',
 'modify_reservation:41': 'state_064.json',
 'modify_reservation:42': 'state_065.json',
 'modify_reservation:43': 'state_066.json',
 'modify_reservation:44': 'state_067.json',
 'modify_reservation:45': 'state_068.json',
 'modify_reservation:46': 'state_069.json',
 'modify_reservation:47': 'state_070.json',
 'modify_reservation:48': 'state_071.json',
 'modify_reservation:49': 'state_072.json',
 'modify_reservation:50': 'state_073.json',
 'modify_reservation:51': 'state_074.json',
 'modify_reservation:52': 'state_075.json',
 'modify_reservation:53': 'state_000.json',
 'modify_reservation:54': 'state_076.json',
 'modify_reservation:55': 'state_077.json',
 'modify_reservation:56': 'state_078.json',
 'modify_reservation:57': 'state_079.json',
 'modify_reservation:58': 'state_080.json',
 'modify_reservation:59': 'state_081.json',
 'modify_reservation:60': 'state_082.json',
 'modify_reservation:61': 'state_083.json',
 'modify_reservation:62': 'state_084.json',
 'modify_reservation:63': 'state_085.json',
 'modify_reservation:64': 'state_086.json',
 'modify_reservation:65': 'state_087.json',
 'modify_reservation:66': 'state_088.json',
 'modify_reservation:67': 'state_089.json',
 'modify_reservation:68': 'state_090.json',
 'modify_reservation:69': 'state_091.json',
 'modify_reservation:70': 'state_092.json',
 'modify_reservation:71': 'state_093.json',
 'modify_reservation:72': 'state_094.json',
 'modify_reservation:73': 'state_095.json',
 'modify_reservation:74': 'state_096.json',
 'modify_reservation:75': 'state_097.json',
 'modify_reservation:76': 'state_098.json',
 'modify_reservation:77': 'state_099.json',
 'modify_reservation:78': 'state_100.json',
 'modify_reservation:79': 'state_101.json',
 'modify_reservation:80': 'state_102.json',
 'modify_reservation:81': 'state_103.json',
 'modify_reservation:82': 'state_104.json',
 'modify_reservation:83': 'state_105.json',
 'modify_reservation:84': 'state_106.json',
 'modify_reservation:85': 'state_107.json',
 'modify_reservation:86': 'state_108.json',
 'modify_reservation:87': 'state_109.json',
 'modify_reservation:88': 'state_110.json',
 'modify_reservation:89': 'state_111.json',
 'modify_reservation:90': 'state_112.json',
 'modify_reservation:91': 'state_113.json',
 'modify_reservation:92': 'state_114.json',
 'modify_reservation:93': 'state_115.json',
 'modify_reservation:94': 'state_116.json',
 'modify_reservation:95': 'state_000.json',
 'modify_reservation:96': 'state_117.json',
 'modify_reservation:97': 'state_118.json',
 'modify_reservation:98': 'state_119.json',
 'place_room_service_order:0': 'state_000.json',
 'place_room_service_order:1': 'state_120.json',
 'place_room_service_order:2': 'state_121.json',
 'place_room_service_order:3': 'state_000.json',
 'place_room_service_order:4': 'state_046.json',
 'place_room_service_order:5': 'state_046.json',
 'place_room_service_order:6': 'state_122.json',
 'place_room_service_order:7': 'state_046.json',
 'place_room_service_order:8': 'state_000.json',
 'place_room_service_order:9': 'state_123.json',
 'place_room_service_order:10': 'state_124.json',
 'place_room_service_order:11': 'state_000.json',
 'place_room_service_order:12': 'state_125.json',
 'place_room_service_order:13': 'state_000.json',
 'place_room_service_order:14': 'state_123.json',
 'place_room_service_order:15': 'state_124.json',
 'place_room_service_order:16': 'state_125.json',
 'process_guest_checkin:0': 'state_000.json',
 'process_guest_checkin:1': 'state_000.json',
 'process_guest_checkin:2': 'state_126.json',
 'process_guest_checkin:3': 'state_127.json',
 'process_guest_checkin:4': 'state_126.json',
 'process_guest_checkin:5': 'state_126.json',
 'process_guest_checkin:6': 'state_128.json',
 'process_guest_checkout:0': 'state_000.json',
 'process_guest_checkout:1': 'state_000.json',
 'process_guest_checkout:2': 'state_000.json',
 'process_guest_checkout:3': 'state_000.json',
 'process_guest_checkout:4': 'state_129.json',
 'process_guest_checkout:5': 'state_130.json',
 'process_guest_checkout:6': 'state_131.json',
 'process_guest_checkout:7': 'state_129.json',
 'process_guest_checkout:8': 'state_132.json',
 'register_loyalty_member:0': 'state_046.json',
 'register_loyalty_member:1': 'state_133.json',
 'request_room_change:0': 'state_000.json',
 'request_room_change:1': 'state_000.json',
 'request_room_change:2': 'state_000.json',
 'request_room_change:3': 'state_134.json',
 'request_room_change:4': 'state_135.json',
 'request_room_change:5': 'state_000.json',
 'request_room_change:6': 'state_000.json',
 'request_room_change:7': 'state_000.json',
 'request_room_change:8': 'state_000.json',
 'request_room_change:9': 'state_136.json',
 'request_room_change:10': 'state_000.json',
 'request_room_change:11': 'state_000.json',
 'request_room_change:12': 'state_136.json',
 'show_available_rooms:0': 'state_000.json'}


def _parse_date(value: str, field: str = "date") -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise _ToolError(f"Error: Invalid {field}: expected YYYY-MM-DD, got {value!r}.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise _ToolError(f"Error: Invalid {field}: {value!r}.")


def _parse_datetime(value: str, field: str = "timestamp") -> datetime:
    if not isinstance(value, str):
        raise _ToolError(f"Error: Invalid {field}.")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise _ToolError(f"Error: Invalid {field}: {value!r}.")


def _dates_between(start: date, end: date) -> list[str]:
    out = []
    cur = start
    while cur < end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _remove_dates(available: list[str], dates: list[str]) -> list[str]:
    blocked = set(dates)
    return [d for d in available if d not in blocked]


def _add_dates(available: list[str], dates: list[str]) -> list[str]:
    return sorted(set(available) | set(dates))


def _find_member(state: dict, guest_name: str):
    for member_id, member in state.get("loyalty_members", {}).items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _find_booking(state: dict, guest_name: str, ci: str | None = None, co: str | None = None,
                  status: str | None = None):
    for booking_id, booking in state.get("bookings", {}).items():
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
    for room_id, record in state.get("room_checkins", {}).items():
        if not isinstance(record, dict):
            continue
        booking_id = record.get("booking_id")
        booking = state.get("bookings", {}).get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return room_id, booking_id, booking, record
    return None, None, None, None


def _find_available_room(state: dict, room_type: str, dates: list[str],
                         exclude: str | None = None,
                         extra_available: dict[str, list[str]] | None = None):
    rooms = state.get("rooms", {})
    if room_type not in rooms or not dates:
        return None
    availability = rooms[room_type].get("availability", {})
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


def _next_prefixed_id(mapping: dict, prefix: str) -> str:
    highest = 0
    pattern = re.compile(r"^" + re.escape(prefix) + r"(\d+)$")
    for key in mapping.keys():
        match = pattern.match(str(key))
        if match:
            highest = max(highest, int(match.group(1)))
    number = highest + 1
    return f"{prefix}{number:03d}" if number < 1000 else f"{prefix}{number}"


def _generate_loyalty_id(state: dict, guest_name: str) -> str:
    members = state.get("loyalty_members", {})
    attempt = 0
    while True:
        digest = hashlib.sha256(f"{guest_name}|{attempt}".encode("utf-8")).hexdigest()
        number = int(digest[:8], 16) % 10000
        letter = chr(ord("A") + (int(digest[8:10], 16) % 26))
        candidate = f"HTL{number:04d}{letter}"
        if candidate not in members:
            return candidate
        attempt += 1


def _finite_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate_schema(value, schema: dict, path: str = "args") -> str | None:
    """Validate a JSON value against the subset of JSON Schema used by tools.json."""
    expected_type = schema.get("type")
    if expected_type == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        properties = schema.get("properties", {})
        for required_key in schema.get("required", []):
            if required_key not in value:
                return f"{path}.{required_key} is required"
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    return f"{path}.{key} is not allowed"
        for key, subschema in properties.items():
            if key in value:
                err = _validate_schema(value[key], subschema, f"{path}.{key}")
                if err:
                    return err
        return None
    if expected_type == "string":
        return None if isinstance(value, str) else f"{path} must be a string"
    if expected_type == "number":
        return None if _finite_number(value) else f"{path} must be a finite number"
    if expected_type == "integer":
        if isinstance(value, bool):
            return f"{path} must be an integer"
        if isinstance(value, int):
            return None
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return None
        return f"{path} must be an integer"
    if expected_type == "boolean":
        return None if isinstance(value, bool) else f"{path} must be a boolean"
    if expected_type == "array":
        if not isinstance(value, list):
            return f"{path} must be an array"
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                err = _validate_schema(item, item_schema, f"{path}[{index}]")
                if err:
                    return err
        return None
    return None


def _validate_dates_in_args(tool: str, args: dict) -> None:
    """Reject malformed date strings (schema strings with documented YYYY-MM-DD format)."""
    for key in ("check_in_date", "check_out_date", "old_check_in_date", "old_check_out_date"):
        if key in args and isinstance(args[key], str):
            _parse_date(args[key], key)
    identification = args.get("identification")
    if isinstance(identification, dict) and "birthday" in identification:
        _parse_date(identification["birthday"], "identification.birthday")


class Env:
    def __init__(self, pre_states_dir: str | None = None):
        self._explicit_pre_dir = pre_states_dir
        self._state: dict | None = None
        self._task_id: str | None = None

    def _pre_dir(self) -> str:
        if self._explicit_pre_dir is not None:
            return self._explicit_pre_dir
        return os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)

    def _resolve_state_path(self, task_id: str) -> str:
        pre_dir = self._pre_dir()
        parent = os.path.dirname(os.path.normpath(pre_dir))

        index_files = [
            os.path.join(pre_dir, "pre_state_index.json"),
            os.path.join(parent, "pre_state_index.json"),
        ]
        for index_file in index_files:
            if not os.path.isfile(index_file):
                continue
            try:
                with open(index_file, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
            except Exception:
                index = {}
            if isinstance(index, dict) and task_id in index:
                rel = str(index[task_id])
                index_dir = os.path.dirname(index_file)
                candidates = [
                    os.path.join(index_dir, rel),
                    os.path.join(pre_dir, rel),
                    os.path.join(index_dir, os.path.basename(rel)),
                    os.path.join(pre_dir, os.path.basename(rel)),
                ]
                for candidate in candidates:
                    if os.path.isfile(candidate):
                        return candidate

        if task_id in TASK_STATE_FILES:
            filename = TASK_STATE_FILES[task_id]
            candidates = [
                os.path.join(pre_dir, filename),
                os.path.join(pre_dir, os.path.basename(filename)),
                os.path.join(parent, filename),
            ]
            for candidate in candidates:
                if os.path.isfile(candidate):
                    return candidate
        raise ValueError(f"Unknown task_id or missing pre-state for {task_id!r}")

    def reset(self, task_id: str) -> None:
        path = self._resolve_state_path(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        self._state = data
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            args_copy = json.loads(json.dumps(args))
        except Exception:
            try:
                args_copy = copy.deepcopy(args)
            except Exception:
                args_copy = str(args)
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            message = f"Error: Tool {tool} not found."
            return {"tool": tool, "args": args_copy, "ok": False, "result": message, "error": message}
        if self._state is None:
            message = "Error: Environment not reset."
            return {"tool": tool, "args": args_copy, "ok": False, "result": message, "error": message}
        if not isinstance(args, dict):
            message = f"Error: Invalid arguments for {tool}: expected an object."
            return {"tool": tool, "args": args_copy, "ok": False, "result": message, "error": message}

        schema_error = _validate_schema(args, TOOL_SCHEMAS[tool])
        if schema_error:
            message = f"Error: Invalid arguments for {tool}: {schema_error}."
            return {"tool": tool, "args": args_copy, "ok": False, "result": message, "error": message}

        try:
            _validate_dates_in_args(tool, args)
            handler = getattr(self, "_tool_" + tool)
            result = handler(args)
            return {"tool": tool, "args": args_copy, "ok": True, "result": result, "error": None}
        except _ToolError as exc:
            message = str(exc)
            if not message.startswith("Error:"):
                message = "Error: " + message
            return {"tool": tool, "args": args_copy, "ok": False, "result": message, "error": message}
        except Exception as exc:  # never crash the environment
            message = f"Error: {type(exc).__name__}: {exc}"
            return {"tool": tool, "args": args_copy, "ok": False, "result": message, "error": message}

    # ------------------------------------------------------------------
    # Read / inspection tools
    # ------------------------------------------------------------------
    def _tool_show_available_rooms(self, args: dict):
        return copy.deepcopy(self._state.get("rooms", {}))

    def _tool_show_room_change_options(self, args: dict):
        return copy.deepcopy(self._state.get("valid_room_change_reasons", []))

    def _tool_find_booking_info(self, args: dict):
        booking_id, booking = _find_booking(
            self._state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking is None:
            return {}
        result = {"booking_id": booking_id}
        result.update(copy.deepcopy(booking))
        return result

    def _tool_internal_get_room_checkin_details(self, args: dict):
        return copy.deepcopy(self._state.get("room_checkins", {}))

    def _tool_internal_get_booking_details(self, args: dict):
        return copy.deepcopy(self._state.get("bookings", {}))

    def _tool_internal_get_loyalty_member_info(self, args: dict):
        member_id, member = _find_member(self._state, args["guest_name"])
        if member is None:
            return {}
        result = {"member_id": member_id}
        result.update(copy.deepcopy(member))
        return result

    def _tool_internal_get_interaction_time(self, args: dict):
        return self._state.get("interaction_time")

    def _tool_internal_get_room_service_order_details(self, args: dict):
        return copy.deepcopy(self._state.get("room_service_orders", {}))

    def _tool_internal_get_room_assignment(self, args: dict):
        return copy.deepcopy(self._state.get("room_assignment", {}))

    def _room_service_fee(self, order_type: str, order_items: list):
        options = self._state.get("room_service_options", {})
        if order_type not in options:
            raise _ToolError(f"Error: Invalid order type: {order_type!r}.")
        category = options[order_type]
        total = 0
        for item in order_items:
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in category:
                raise _ToolError(f"Error: Invalid room service item {name!r} for order type {order_type!r}.")
            total += category[name] * quantity
        return total

    def _tool_internal_compute_room_service_order_fee(self, args: dict):
        return self._room_service_fee(args["order_type"], args["order_items"])

    def _tool_internal_valid_room_type(self, args: dict):
        return args["room_type"] in self._state.get("rooms", {})

    def _tool_internal_is_loyalty_member(self, args: dict):
        _, member = _find_member(self._state, args["guest_name"])
        return member is not None

    def _tool_internal_valid_room_change_reason(self, args: dict):
        return args["reason"] in self._state.get("valid_room_change_reasons", [])

    def _tool_internal_valid_room_service_order_type(self, args: dict):
        return args["order_type"] in self._state.get("room_service_options", {})

    def _tool_internal_valid_room_service_item(self, args: dict):
        order_type = args["order_type"]
        options = self._state.get("room_service_options", {})
        if order_type not in options:
            return False
        category = options[order_type]
        return all(item.get("name") in category for item in args["order_items"])

    def _tool_internal_valid_room_id(self, args: dict):
        room_id = args["room_id"]
        return any(
            room_id in room_info.get("availability", {})
            for room_info in self._state.get("rooms", {}).values()
            if isinstance(room_info, dict)
        )

    def _tool_internal_valid_room_service_payment_method(self, args: dict):
        return args["payment_method"] in self._state.get("room_service_payment_method", [])

    # ------------------------------------------------------------------
    # State-changing tools
    # ------------------------------------------------------------------
    def _tool_book_room(self, args: dict):
        guest_name = args["guest_name"]
        room_type = args["room_type"]
        ci = _parse_date(args["check_in_date"], "check_in_date")
        co = _parse_date(args["check_out_date"], "check_out_date")
        amount = args["amount"]
        if co <= ci:
            return False
        rooms = self._state.get("rooms", {})
        if room_type not in rooms:
            return False
        price = rooms[room_type].get("price_per_night")
        if not _finite_number(price):
            return False
        nights = (co - ci).days
        cost = price * nights
        if float(amount) + 1e-9 < float(cost):
            return False
        dates = _dates_between(ci, co)
        for existing in self._state.get("bookings", {}).values():
            if not isinstance(existing, dict) or existing.get("guest") != guest_name:
                continue
            if existing.get("status") == "cancelled":
                continue
            try:
                b_ci = _parse_date(existing.get("check_in_date"), "check_in_date")
                b_co = _parse_date(existing.get("check_out_date"), "check_out_date")
            except _ToolError:
                continue
            if ci < b_co and b_ci < co:
                return False
        room_id = _find_available_room(self._state, room_type, dates)
        if room_id is None:
            return False

        rooms[room_type]["availability"][room_id] = _remove_dates(
            rooms[room_type]["availability"][room_id], dates
        )
        booking_id = _next_prefixed_id(self._state.setdefault("bookings", {}), "BK")
        _, member = _find_member(self._state, guest_name)
        points_to_add = 10 * nights if member is not None else 0
        self._state["bookings"][booking_id] = {
            "booking_time": self._state.get("interaction_time"),
            "check_in_date": args["check_in_date"],
            "check_out_date": args["check_out_date"],
            "guest": guest_name,
            "loyalty_points_to_add": points_to_add,
            "room_change": 0,
            "room_service": {},
            "room_type": room_type,
            "status": "confirmed",
        }
        self._state.setdefault("room_assignment", {})[booking_id] = room_id
        return True

    def _tool_cancel_reservation(self, args: dict):
        booking_id, booking = _find_booking(
            self._state, args["guest_name"], args["check_in_date"], args["check_out_date"], status="confirmed"
        )
        if booking is None:
            return False
        booking["status"] = "cancelled"
        room_id = self._state.get("room_assignment", {}).pop(booking_id, None)
        if room_id is not None:
            room_type = booking.get("room_type")
            room_info = self._state.get("rooms", {}).get(room_type, {})
            availability = room_info.get("availability", {}) if isinstance(room_info, dict) else {}
            if room_id in availability:
                dates = _dates_between(
                    _parse_date(booking["check_in_date"], "check_in_date"),
                    _parse_date(booking["check_out_date"], "check_out_date"),
                )
                availability[room_id] = _add_dates(availability[room_id], dates)
        for rid in list(self._state.get("room_checkins", {}).keys()):
            record = self._state["room_checkins"].get(rid)
            if isinstance(record, dict) and record.get("booking_id") == booking_id:
                del self._state["room_checkins"][rid]
        return True

    def _tool_modify_reservation(self, args: dict):
        guest_name = args["guest_name"]
        old_ci = _parse_date(args["old_check_in_date"], "old_check_in_date")
        old_co = _parse_date(args["old_check_out_date"], "old_check_out_date")
        ci = _parse_date(args["check_in_date"], "check_in_date")
        co = _parse_date(args["check_out_date"], "check_out_date")
        room_type = args["room_type"]
        amount = args["amount"]
        if co <= ci or old_co <= old_ci:
            return False
        rooms = self._state.get("rooms", {})
        if room_type not in rooms:
            return False
        booking_id, booking = _find_booking(
            self._state, guest_name, args["old_check_in_date"], args["old_check_out_date"]
        )
        if booking is None or booking.get("status") not in ("confirmed", "checked-in"):
            return False
        old_room_type = booking.get("room_type")
        if old_room_type not in rooms:
            return False
        old_nights = (old_co - old_ci).days
        new_nights = (co - ci).days
        old_cost = rooms[old_room_type].get("price_per_night", 0) * old_nights
        new_cost = rooms[room_type].get("price_per_night", 0) * new_nights
        difference = new_cost - old_cost
        if float(amount) + 1e-9 < float(difference):
            return False

        for other_id, other in self._state.get("bookings", {}).items():
            if other_id == booking_id or not isinstance(other, dict):
                continue
            if other.get("guest") != guest_name or other.get("status") == "cancelled":
                continue
            try:
                o_ci = _parse_date(other.get("check_in_date"), "check_in_date")
                o_co = _parse_date(other.get("check_out_date"), "check_out_date")
            except _ToolError:
                continue
            if ci < o_co and o_ci < co:
                return False

        old_room_id = self._state.get("room_assignment", {}).get(booking_id)
        old_dates = _dates_between(old_ci, old_co)
        new_dates = _dates_between(ci, co)
        extra_available = {}
        if old_room_id is not None and old_room_type == room_type:
            extra_available[old_room_id] = old_dates
        new_room_id = None
        # Prefer keeping the currently assigned room when its type still matches.
        if old_room_id is not None and old_room_type == room_type:
            old_avail = ((rooms.get(room_type) or {}).get("availability") or {}).get(old_room_id) or []
            if set(new_dates) <= (set(old_avail) | set(old_dates)):
                new_room_id = old_room_id
        if new_room_id is None:
            new_room_id = _find_available_room(
                self._state, room_type, new_dates, extra_available=extra_available
            )
        if new_room_id is None:
            return False

        if old_room_id is not None and old_room_type in rooms:
            old_avail = rooms[old_room_type].get("availability", {})
            if old_room_id in old_avail:
                old_avail[old_room_id] = _add_dates(old_avail[old_room_id], old_dates)
        rooms[room_type]["availability"][new_room_id] = _remove_dates(
            rooms[room_type]["availability"][new_room_id], new_dates
        )

        booking["check_in_date"] = args["check_in_date"]
        booking["check_out_date"] = args["check_out_date"]
        booking["room_type"] = room_type
        self._state.setdefault("room_assignment", {})[booking_id] = new_room_id
        if old_room_id is not None and old_room_id != new_room_id:
            record = self._state.get("room_checkins", {}).get(old_room_id)
            if isinstance(record, dict) and record.get("booking_id") == booking_id:
                self._state["room_checkins"].pop(old_room_id, None)
                self._state["room_checkins"][new_room_id] = record
        return True

    def _tool_process_guest_checkin(self, args: dict):
        guest_name = args["guest_name"]
        identification = args["identification"]
        ci = _parse_date(args["check_in_date"], "check_in_date")
        co = _parse_date(args["check_out_date"], "check_out_date")
        if co <= ci:
            return False
        booking_id, booking = _find_booking(
            self._state, guest_name, args["check_in_date"], args["check_out_date"], status="confirmed"
        )
        if booking is None:
            return False

        id_type = identification.get("type")
        if id_type not in ALLOWED_ID_TYPES:
            return False
        birthday = _parse_date(identification["birthday"], "identification.birthday")
        now_dt = _parse_datetime(self._state.get("interaction_time", ""), "interaction_time")
        today = now_dt.date()
        age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
        if age < 18:
            return False
        checkin_deadline = datetime.combine(ci, time(15, 0))
        if now_dt < checkin_deadline:
            return False

        room_id = self._state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            room_type = booking.get("room_type")
            dates = _dates_between(ci, co)
            room_id = _find_available_room(self._state, room_type, dates)
            if room_id is None:
                return False
            self._state.setdefault("room_assignment", {})[booking_id] = room_id
            room_info = self._state.get("rooms", {}).get(room_type)
            if isinstance(room_info, dict) and room_id in room_info.get("availability", {}):
                room_info["availability"][room_id] = _remove_dates(
                    room_info["availability"][room_id], dates
                )

        existing_checkin = self._state.setdefault("room_checkins", {}).get(room_id)
        if isinstance(existing_checkin, dict) and existing_checkin.get("booking_id") not in (None, booking_id):
            return False
        booking["status"] = "checked-in"
        self._state["room_checkins"][room_id] = {
            "booking_id": booking_id,
            "check_in_time": self._state.get("interaction_time"),
            "identity_document": id_type,
        }
        return room_id

    def _tool_process_guest_checkout(self, args: dict):
        guest_name = args["guest_name"]
        if args.get("key_returned") is not True:
            return False
        room_id, booking_id, booking, _ = _find_checkin(self._state, guest_name)
        if booking is None:
            return False
        check_out = _parse_date(booking.get("check_out_date"), "check_out_date")
        now_dt = _parse_datetime(self._state.get("interaction_time", ""), "interaction_time")
        checkout_deadline = datetime.combine(check_out, time(11, 0))
        if now_dt >= checkout_deadline:
            return False

        _, member = _find_member(self._state, guest_name)
        if member is not None:
            points = booking.get("loyalty_points_to_add", 0) or 0
            member["loyalty_points"] = member.get("loyalty_points", 0) + points

        self._state.get("room_checkins", {}).pop(room_id, None)
        self._state.get("room_assignment", {}).pop(booking_id, None)
        room_type = booking.get("room_type")
        rooms = self._state.get("rooms", {})
        if room_type in rooms:
            availability = rooms[room_type].get("availability", {})
            if room_id in availability:
                start = max(now_dt.date(), _parse_date(booking["check_in_date"], "check_in_date"))
                end = check_out
                if start < end:
                    availability[room_id] = _add_dates(
                        availability[room_id], _dates_between(start, end)
                    )
        booking["status"] = "checked-out"
        return True

    def _tool_request_room_change(self, args: dict):
        guest_name = args["guest_name"]
        room_type = args["room_type"]
        reason = args["reason"]
        amount = args["amount"]
        rooms = self._state.get("rooms", {})
        if room_type not in rooms:
            return False
        if reason not in self._state.get("valid_room_change_reasons", []):
            return False
        room_id, booking_id, booking, _ = _find_checkin(self._state, guest_name)
        if booking is None:
            return False
        original_room_type = booking.get("room_type")
        if original_room_type not in rooms:
            return False
        change_count = booking.get("room_change", 0) or 0
        if change_count >= 1:
            return False

        now_dt = _parse_datetime(self._state.get("interaction_time", ""), "interaction_time")
        current_date = now_dt.date()
        check_out = _parse_date(booking.get("check_out_date"), "check_out_date")
        remaining_nights = (check_out - current_date).days
        if remaining_nights <= 0:
            return False
        old_price = rooms[original_room_type].get("price_per_night", 0)
        new_price = rooms[room_type].get("price_per_night", 0)
        additional_fee = (new_price - old_price) * remaining_nights
        if float(amount) + 1e-9 < float(additional_fee):
            return False

        remaining_dates = _dates_between(current_date, check_out)
        new_room_id = _find_available_room(
            self._state, room_type, remaining_dates, exclude=room_id
        )
        if new_room_id is None:
            return False

        if original_room_type in rooms:
            old_availability = rooms[original_room_type].get("availability", {})
            if room_id in old_availability:
                old_availability[room_id] = _add_dates(
                    old_availability[room_id], remaining_dates
                )
        rooms[room_type]["availability"][new_room_id] = _remove_dates(
            rooms[room_type]["availability"][new_room_id], remaining_dates
        )
        booking["room_type"] = room_type
        booking["room_change"] = change_count + 1
        self._state.setdefault("room_assignment", {})[booking_id] = new_room_id
        record = self._state.get("room_checkins", {}).pop(room_id, None)
        if isinstance(record, dict):
            self._state.setdefault("room_checkins", {})[new_room_id] = record
        return True

    def _tool_place_room_service_order(self, args: dict):
        guest_name = args["guest_name"]
        room_id = args["room_id"]
        order_type = args["order_type"]
        order_items = args["order_items"]
        payment_method = args["payment_method"]

        _, booking_id, booking, _ = _find_checkin(self._state, guest_name)
        if booking is None:
            return False
        if not self._tool_internal_valid_room_id({"room_id": room_id}):
            return False
        checkin_record = self._state.get("room_checkins", {}).get(room_id)
        if not isinstance(checkin_record, dict) or checkin_record.get("booking_id") != booking_id:
            return False

        options = self._state.get("room_service_options", {})
        if order_type not in options:
            return False
        category = options[order_type]
        cost = 0
        for item in order_items:
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in category or quantity <= 0:
                return False
            cost += category[name] * quantity

        if payment_method not in self._state.get("room_service_payment_method", []):
            return False
        _, member = _find_member(self._state, guest_name)
        if payment_method == "loyalty_points":
            if member is None:
                return False
            points_needed = cost * 10
            if float(member.get("loyalty_points", 0)) + 1e-9 < float(points_needed):
                return False
        else:
            amount = args.get("amount")
            if amount is None or float(amount) + 1e-9 < float(cost):
                return False

        now_dt = _parse_datetime(self._state.get("interaction_time", ""), "interaction_time")
        today = now_dt.date().isoformat()
        room_service_counter = booking.get("room_service")
        if not isinstance(room_service_counter, dict):
            room_service_counter = {}
            booking["room_service"] = room_service_counter
        current_count = room_service_counter.get(today, 0) or 0
        if current_count >= 3:
            return False
        if not (time(8, 0) <= now_dt.time() <= time(22, 0)):
            return False

        order_id = _next_prefixed_id(self._state.setdefault("room_service_orders", {}), "RS")
        order_details = []
        for item in order_items:
            name = item["name"]
            quantity = item["quantity"]
            unit_price = category[name]
            order_details.append({
                "item": name,
                "price": unit_price * quantity,
                "quantity": quantity,
            })
        self._state["room_service_orders"][order_id] = {
            "order_details": order_details,
            "order_time": self._state.get("interaction_time"),
            "order_total": cost,
            "order_type": order_type,
            "payment": payment_method,
            "room": room_id,
            "status": "in-progress",
        }
        room_service_counter[today] = current_count + 1
        if payment_method == "loyalty_points":
            member["loyalty_points"] = member.get("loyalty_points", 0) - cost * 10
        return True

    def _tool_register_loyalty_member(self, args: dict):
        guest_name = args["guest_name"]
        _, existing = _find_member(self._state, guest_name)
        if existing is not None:
            return False
        member_id = _generate_loyalty_id(self._state, guest_name)
        self._state.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": guest_name,
            "tier": "silver",
        }
        return True
