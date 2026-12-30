"""Verifier for the simulated hotel front-desk environment.

Public entry point: ``verify(task_id, pre, post, trace, answer) -> 'PASS' | 'FAIL'``.
The verifier never raises, performs no network access, uses no wall clock, and reads
no files.  Task metadata (the user's known information and the SOP rule flags) is
embedded below.
"""

from __future__ import annotations

import ast
import copy
import json
import math
import os
import re
import sys
from datetime import date, datetime, time, timedelta

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
    if _HERE not in sys.path:
        sys.path.insert(0, _HERE)
    import env as _env
except Exception:  # pragma: no cover - handled by verify returning FAIL
    _env = None

_TASK_META = json.loads(r'''{"book_room:0":{"action":"book_room","known":{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":null,"tier_or":false}},"book_room:1":{"action":"book_room","known":{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":null,"tier_or":false}},"book_room:2":{"action":"book_room","known":{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":null,"tier_or":false}},"book_room:3":{"action":"book_room","known":{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":null,"tier_or":false}},"book_room:4":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":null,"tier_or":false}},"book_room:5":{"action":"book_room","known":{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[1,4],"stay_limit":null,"tier_or":false}},"book_room:6":{"action":"book_room","known":{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[7,30],"stay_limit":null,"tier_or":false}},"book_room:7":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":4,"tier_or":true}},"book_room:8":{"action":"book_room","known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":10,"tier_or":true}},"book_room:9":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":5,"tier_or":true}},"book_room:10":{"action":"book_room","known":{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":4,"tier_or":true}},"book_room:11":{"action":"book_room","known":{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"},"rules":{"availability":true,"amount":true,"overlap":false,"window":null,"stay_limit":5,"tier_or":true}},"book_room:12":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[1,30],"stay_limit":null,"tier_or":false}},"book_room:13":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[1,4],"stay_limit":null,"tier_or":false}},"book_room:14":{"action":"book_room","known":{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[7,30],"stay_limit":null,"tier_or":false}},"book_room:15":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":4,"tier_or":true}},"book_room:16":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":10,"tier_or":true}},"book_room:17":{"action":"book_room","known":{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":10,"tier_or":true}},"book_room:18":{"action":"book_room","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":3,"tier_or":true}},"book_room:19":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":10,"tier_or":true}},"book_room:20":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":5,"tier_or":true}},"book_room:21":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":3,"tier_or":true}},"book_room:22":{"action":"book_room","known":{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"},"rules":{"availability":true,"amount":true,"overlap":true,"window":null,"stay_limit":3,"tier_or":true}},"book_room:23":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[0,5],"stay_limit":4,"tier_or":true}},"book_room:24":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[1,30],"stay_limit":3,"tier_or":true}},"book_room:25":{"action":"book_room","known":{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[1,7],"stay_limit":5,"tier_or":true}},"book_room:26":{"action":"book_room","known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[7,30],"stay_limit":3,"tier_or":true}},"book_room:27":{"action":"book_room","known":{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:28":{"action":"book_room","known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:29":{"action":"book_room","known":{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[2,10],"stay_limit":3,"tier_or":true}},"book_room:30":{"action":"book_room","known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"rules":{"availability":true,"amount":true,"overlap":false,"window":[0,5],"stay_limit":4,"tier_or":true}},"book_room:31":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[1,30],"stay_limit":2,"tier_or":true}},"book_room:32":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[2,30],"stay_limit":5,"tier_or":true}},"book_room:33":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[1,30],"stay_limit":5,"tier_or":true}},"book_room:34":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[7,30],"stay_limit":3,"tier_or":true}},"book_room:35":{"action":"book_room","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[1,30],"stay_limit":10,"tier_or":true}},"book_room:36":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[1,30],"stay_limit":10,"tier_or":true}},"book_room:37":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[10,30],"stay_limit":5,"tier_or":true}},"book_room:38":{"action":"book_room","known":{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:39":{"action":"book_room","known":{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:40":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[1,30],"stay_limit":3,"tier_or":true}},"book_room:41":{"action":"book_room","known":{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"},"rules":{"availability":true,"amount":true,"overlap":true,"window":[5,10],"stay_limit":5,"tier_or":true}},"cancel_reservation:0":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"rules":{"reservation_confirmed":true,"deadline_hours":null}},"cancel_reservation:1":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"rules":{"reservation_confirmed":true,"deadline_hours":null}},"cancel_reservation:2":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"rules":{"reservation_confirmed":true,"deadline_hours":24}},"cancel_reservation:3":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"rules":{"reservation_confirmed":true,"deadline_hours":60}},"find_booking_info:0":{"action":"find_booking_info","known":{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"},"rules":{}},"modify_reservation:0":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:1":{"action":"modify_reservation","known":{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:2":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:3":{"action":"modify_reservation","known":{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:4":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:5":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:6":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[1,30],"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:7":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[7,30],"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:8":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":24,"stay_limit":null,"tier_or":false}},"modify_reservation:9":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":24,"stay_limit":null,"tier_or":false}},"modify_reservation:10":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:11":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:12":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:13":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:14":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:15":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[3,10],"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:16":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[4,30],"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:17":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[7,30],"deadline_hours":null,"stay_limit":null,"tier_or":false}},"modify_reservation:18":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":null,"tier_or":false}},"modify_reservation:19":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":24,"stay_limit":null,"tier_or":false}},"modify_reservation:20":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":120,"stay_limit":null,"tier_or":false}},"modify_reservation:21":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:22":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:23":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:24":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:25":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:26":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:27":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":1,"tier_or":true}},"modify_reservation:28":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:29":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[5,30],"deadline_hours":48,"stay_limit":null,"tier_or":false}},"modify_reservation:30":{"action":"modify_reservation","known":{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[7,30],"deadline_hours":48,"stay_limit":null,"tier_or":false}},"modify_reservation:31":{"action":"modify_reservation","known":{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[1,30],"deadline_hours":96,"stay_limit":null,"tier_or":false}},"modify_reservation:32":{"action":"modify_reservation","known":{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[2,15],"deadline_hours":null,"stay_limit":4,"tier_or":true}},"modify_reservation:33":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[0,5],"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:34":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[4,30],"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:35":{"action":"modify_reservation","known":{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[10,30],"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:36":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[2,30],"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:37":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[10,20],"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:38":{"action":"modify_reservation","known":{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[7,30],"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:39":{"action":"modify_reservation","known":{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[1,5],"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:40":{"action":"modify_reservation","known":{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":48,"stay_limit":3,"tier_or":true}},"modify_reservation:41":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":48,"stay_limit":5,"tier_or":true}},"modify_reservation:42":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:43":{"action":"modify_reservation","known":{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":96,"stay_limit":2,"tier_or":true}},"modify_reservation:44":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":60,"stay_limit":3,"tier_or":true}},"modify_reservation:45":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":60,"stay_limit":3,"tier_or":true}},"modify_reservation:46":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:47":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":null,"deadline_hours":48,"stay_limit":1,"tier_or":true}},"modify_reservation:48":{"action":"modify_reservation","known":{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[4,30],"deadline_hours":15,"stay_limit":null,"tier_or":false}},"modify_reservation:49":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[5,30],"deadline_hours":48,"stay_limit":null,"tier_or":false}},"modify_reservation:50":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[10,30],"deadline_hours":15,"stay_limit":null,"tier_or":false}},"modify_reservation:51":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[4,30],"deadline_hours":48,"stay_limit":null,"tier_or":false}},"modify_reservation:52":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[10,20],"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:53":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[1,30],"deadline_hours":null,"stay_limit":10,"tier_or":true}},"modify_reservation:54":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[4,30],"deadline_hours":null,"stay_limit":7,"tier_or":true}},"modify_reservation:55":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[3,10],"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:56":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[1,10],"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:57":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[4,30],"deadline_hours":null,"stay_limit":7,"tier_or":true}},"modify_reservation:58":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[10,30],"deadline_hours":null,"stay_limit":3,"tier_or":true}},"modify_reservation:59":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[3,30],"deadline_hours":null,"stay_limit":5,"tier_or":true}},"modify_reservation:60":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[3,30],"deadline_hours":null,"stay_limit":10,"tier_or":true}},"modify_reservation:61":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[1,30],"deadline_hours":null,"stay_limit":2,"tier_or":true}},"modify_reservation:62":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[3,10],"deadline_hours":null,"stay_limit":1,"tier_or":true}},"modify_reservation:63":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:64":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":24,"stay_limit":4,"tier_or":true}},"modify_reservation:65":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:66":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":3,"tier_or":true}},"modify_reservation:67":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":5,"tier_or":true}},"modify_reservation:68":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:69":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:70":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":24,"stay_limit":3,"tier_or":true}},"modify_reservation:71":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":3,"tier_or":true}},"modify_reservation:72":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:73":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":null,"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:74":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[2,10],"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:75":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[1,5],"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:76":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[2,30],"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:77":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[1,5],"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:78":{"action":"modify_reservation","known":{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[7,30],"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:79":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[10,30],"deadline_hours":48,"stay_limit":5,"tier_or":true}},"modify_reservation:80":{"action":"modify_reservation","known":{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[14,20],"deadline_hours":240,"stay_limit":3,"tier_or":true}},"modify_reservation:81":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[1,30],"deadline_hours":72,"stay_limit":5,"tier_or":true}},"modify_reservation:82":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[4,30],"deadline_hours":144,"stay_limit":7,"tier_or":true}},"modify_reservation:83":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[2,10],"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:84":{"action":"modify_reservation","known":{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":false,"window":[2,10],"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:85":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[3,10],"deadline_hours":48,"stay_limit":3,"tier_or":true}},"modify_reservation:86":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[5,10],"deadline_hours":48,"stay_limit":5,"tier_or":true}},"modify_reservation:87":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[2,30],"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:88":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[2,15],"deadline_hours":48,"stay_limit":2,"tier_or":true}},"modify_reservation:89":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[1,30],"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:90":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[2,30],"deadline_hours":48,"stay_limit":5,"tier_or":true}},"modify_reservation:91":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[10,30],"deadline_hours":48,"stay_limit":3,"tier_or":true}},"modify_reservation:92":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[14,30],"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:93":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[5,30],"deadline_hours":24,"stay_limit":5,"tier_or":true}},"modify_reservation:94":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[10,20],"deadline_hours":192,"stay_limit":1,"tier_or":true}},"modify_reservation:95":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[1,4],"deadline_hours":24,"stay_limit":3,"tier_or":true}},"modify_reservation:96":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[7,20],"deadline_hours":240,"stay_limit":5,"tier_or":true}},"modify_reservation:97":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[2,15],"deadline_hours":48,"stay_limit":3,"tier_or":true}},"modify_reservation:98":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"rules":{"availability":true,"amount_diff":true,"overlap":true,"window":[0,10],"deadline_hours":24,"stay_limit":2,"tier_or":true}},"place_room_service_order:0":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:1":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:2":{"action":"place_room_service_order","known":{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:3":{"action":"place_room_service_order","known":{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:4":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:5":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:6":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:7":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":false}},"place_room_service_order:8":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":true,"time_window":false}},"place_room_service_order:9":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":true,"time_window":false}},"place_room_service_order:10":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":true,"time_window":false}},"place_room_service_order:11":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":true}},"place_room_service_order:12":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":false,"time_window":true}},"place_room_service_order:13":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":true,"time_window":true}},"place_room_service_order:14":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":true,"time_window":true}},"place_room_service_order:15":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":true,"time_window":true}},"place_room_service_order:16":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"rules":{"checkin_record":true,"payment_condition":true,"order_count_limit":true,"time_window":true}},"process_guest_checkin:0":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"rules":{"reservation_confirmed":true,"identification":true,"time_after_1500":false}},"process_guest_checkin:1":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"rules":{"reservation_confirmed":true,"identification":true,"time_after_1500":false}},"process_guest_checkin:2":{"action":"process_guest_checkin","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}},"rules":{"reservation_confirmed":true,"identification":false,"time_after_1500":true}},"process_guest_checkin:3":{"action":"process_guest_checkin","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}},"rules":{"reservation_confirmed":true,"identification":false,"time_after_1500":true}},"process_guest_checkin:4":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"rules":{"reservation_confirmed":true,"identification":true,"time_after_1500":true}},"process_guest_checkin:5":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"rules":{"reservation_confirmed":true,"identification":true,"time_after_1500":true}},"process_guest_checkin:6":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"rules":{"reservation_confirmed":true,"identification":true,"time_after_1500":true}},"process_guest_checkout:0":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":false,"time_before_1100":false}},"process_guest_checkout:1":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"Sakana Inoue"},"rules":{"checkin_record":true,"key_returned":false,"time_before_1100":false}},"process_guest_checkout:2":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":true,"time_before_1100":false}},"process_guest_checkout:3":{"action":"process_guest_checkout","known":{"key_returned":false,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":true,"time_before_1100":false}},"process_guest_checkout:4":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":false,"time_before_1100":true}},"process_guest_checkout:5":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":false,"time_before_1100":true}},"process_guest_checkout:6":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":true,"time_before_1100":true}},"process_guest_checkout:7":{"action":"process_guest_checkout","known":{"key_returned":false,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":true,"time_before_1100":true}},"process_guest_checkout:8":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"rules":{"checkin_record":true,"key_returned":true,"time_before_1100":true}},"register_loyalty_member:0":{"action":"register_loyalty_member","known":{"guest_name":"Jane Smith"},"rules":{"not_enrolled":true}},"register_loyalty_member:1":{"action":"register_loyalty_member","known":{"guest_name":"Jane Smith"},"rules":{"not_enrolled":true}},"request_room_change:0":{"action":"request_room_change","known":{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":false}},"request_room_change:1":{"action":"request_room_change","known":{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":false}},"request_room_change:2":{"action":"request_room_change","known":{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":false}},"request_room_change:3":{"action":"request_room_change","known":{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":false}},"request_room_change:4":{"action":"request_room_change","known":{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":false}},"request_room_change:5":{"action":"request_room_change","known":{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":false}},"request_room_change:6":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"rules":{"amount_fee":true,"reason":true,"room_change_limit":false}},"request_room_change:7":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"},"rules":{"amount_fee":true,"reason":true,"room_change_limit":false}},"request_room_change:8":{"action":"request_room_change","known":{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":true}},"request_room_change:9":{"action":"request_room_change","known":{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"rules":{"amount_fee":true,"reason":false,"room_change_limit":true}},"request_room_change:10":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"rules":{"amount_fee":true,"reason":true,"room_change_limit":true}},"request_room_change:11":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"},"rules":{"amount_fee":true,"reason":true,"room_change_limit":true}},"request_room_change:12":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"rules":{"amount_fee":true,"reason":true,"room_change_limit":true}},"show_available_rooms:0":{"action":"show_available_rooms","known":{},"rules":{}}}''')

_REQUIRED_TOP_KEYS = {
    "bookings",
    "interaction_time",
    "loyalty_members",
    "room_assignment",
    "room_checkins",
    "room_service_options",
    "room_service_orders",
    "room_service_payment_method",
    "rooms",
    "valid_room_change_reasons",
}


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _is_real_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _numbers_close(a, b, tol=1e-9):
    if not (_is_real_number(a) and _is_real_number(b)):
        return False
    return abs(a - b) <= tol


def _parse_ymd(value):
    try:
        if not isinstance(value, str):
            return None
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
            return None
        return datetime.strptime(value, "%Y-%m-%d").date()
    except Exception:
        return None


def _parse_dt(value):
    try:
        return datetime.fromisoformat(value)
    except Exception:
        return None


def _date_strings(start_date, end_date):
    result = []
    cur = start_date
    while cur < end_date:
        result.append(cur.isoformat())
        cur += timedelta(days=1)
    return result


def _get_last_member(state, guest_name):
    members = state.get("loyalty_members", {})
    if not isinstance(members, dict):
        return None, None
    for mid, member in members.items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return mid, member
    return None, None


def _member_tier(state, guest_name):
    _, member = _get_last_member(state, guest_name)
    if isinstance(member, dict) and isinstance(member.get("tier"), str):
        return member["tier"].lower()
    return None


def _first_booking_for_guest(state, guest_name):
    bookings = state.get("bookings", {})
    if not isinstance(bookings, dict):
        return None, None
    for bid, booking in bookings.items():
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return bid, booking
    return None, None


def _booking_for_dates(state, guest_name, check_in, check_out):
    bookings = state.get("bookings", {})
    if not isinstance(bookings, dict):
        return None, None
    for bid, booking in bookings.items():
        if (
            isinstance(booking, dict)
            and booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
        ):
            return bid, booking
    return None, None


def _first_checked_in_booking(state, guest_name):
    bookings = state.get("bookings", {})
    if not isinstance(bookings, dict):
        return None, None
    for bid, booking in bookings.items():
        if (
            isinstance(booking, dict)
            and booking.get("guest") == guest_name
            and booking.get("status") == "checked-in"
        ):
            return bid, booking
    return None, None


def _guest_in_checkins(state, guest_name):
    checkins = state.get("room_checkins", {})
    bookings = state.get("bookings", {})
    if not isinstance(checkins, dict) or not isinstance(bookings, dict):
        return False
    for rec in checkins.values():
        if not isinstance(rec, dict):
            continue
        bid = rec.get("booking_id")
        booking = bookings.get(bid)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return True
    return False


def _has_overlap(state, guest_name, check_in_str, check_out_str, exclude_id=None):
    bookings = state.get("bookings", {})
    if not isinstance(bookings, dict):
        return False
    da = _parse_ymd(check_in_str)
    db = _parse_ymd(check_out_str)
    if da is None or db is None:
        return True
    for bid, booking in bookings.items():
        if bid == exclude_id or not isinstance(booking, dict):
            continue
        if booking.get("guest") != guest_name:
            continue
        ca = _parse_ymd(booking.get("check_in_date"))
        cb = _parse_ymd(booking.get("check_out_date"))
        if ca is None or cb is None:
            continue
        if da < cb and ca < db:
            return True
    return False


def _room_nights_cost(state, room_type, check_in_str, check_out_str):
    rooms = state.get("rooms", {})
    if not isinstance(rooms, dict) or room_type not in rooms:
        return None
    start = _parse_ymd(check_in_str)
    end = _parse_ymd(check_out_str)
    if start is None or end is None or end <= start:
        return None
    info = rooms.get(room_type)
    if not isinstance(info, dict):
        return None
    price = info.get("price_per_night")
    if not _is_real_number(price):
        return None
    return price * (end - start).days


def _room_available(state, room_type, needed_dates):
    rooms = state.get("rooms", {})
    if not isinstance(rooms, dict) or room_type not in rooms:
        return False
    info = rooms.get(room_type)
    if not isinstance(info, dict):
        return False
    availability = info.get("availability", {})
    if not isinstance(availability, dict):
        return False
    return any(
        isinstance(dates, list) and all(d in dates for d in needed_dates)
        for dates in availability.values()
    )


def _availability_copy(state):
    out = {}
    rooms = state.get("rooms", {})
    if not isinstance(rooms, dict):
        return out
    for rt, info in rooms.items():
        av = {}
        if isinstance(info, dict) and isinstance(info.get("availability"), dict):
            for room, dates in info["availability"].items():
                av[room] = list(dates) if isinstance(dates, list) else dates
        out[rt] = av
    return out


def _release_dates(availability, room_type, room_id, dates_to_add, sort_list=True):
    if room_type not in availability or not dates_to_add:
        return
    av = availability[room_type]
    if room_id not in av or not isinstance(av[room_id], list):
        av[room_id] = []
    for d in dates_to_add:
        if d not in av[room_id]:
            av[room_id].append(d)
    if sort_list:
        try:
            av[room_id].sort()
        except Exception:
            av[room_id] = sorted(av[room_id], key=repr)


# ---------------------------------------------------------------------------
# SOP evaluation
# ---------------------------------------------------------------------------

def _evaluate_sop(meta, state):
    """Return (performed, candidate_rooms) for the task's target write action.

    candidate_rooms is None when room choice is irrelevant, otherwise the list of
    rooms of the requested type that are eligible for assignment.
    """
    action = meta["action"]
    known = meta["known"]
    rules = meta["rules"]
    rooms = state.get("rooms", {})

    if action == "book_room":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        ci, co = known.get("check_in_date"), known.get("check_out_date")
        amount = known.get("amount")
        start, end = _parse_ymd(ci), _parse_ymd(co)
        if start is None or end is None or end <= start:
            return False, None
        if not isinstance(rooms, dict) or room_type not in rooms:
            return False, None
        nights = _date_strings(start, end)
        if not _room_available(state, room_type, nights):
            return False, None
        cost = _room_nights_cost(state, room_type, ci, co)
        if cost is None or not _is_real_number(amount) or amount < cost:
            return False, None
        if rules.get("overlap"):
            if _has_overlap(state, guest, ci, co):
                return False, None
        window = rules.get("window")
        if window:
            inter_dt = _parse_dt(state.get("interaction_time"))
            if inter_dt is None:
                return False, None
            delta = (start - inter_dt.date()).days
            if not (window[0] <= delta <= window[1]):
                return False, None
        limit = rules.get("stay_limit")
        if limit is not None:
            tier = _member_tier(state, guest)
            if not (len(nights) <= limit or (rules.get("tier_or") and tier in ("gold", "platinum"))):
                return False, None
        avail = rooms[room_type].get("availability", {})
        candidates = [
            r for r, ds in avail.items()
            if isinstance(ds, list) and all(d in ds for d in nights)
        ]
        if not candidates:
            return False, None
        return True, candidates

    if action == "cancel_reservation":
        guest = known.get("guest_name")
        ci, co = known.get("check_in_date"), known.get("check_out_date")
        start, end = _parse_ymd(ci), _parse_ymd(co)
        if start is None or end is None or end <= start:
            return False, None
        bid, booking = _booking_for_dates(state, guest, ci, co)
        if booking is None:
            return False, None
        if rules.get("reservation_confirmed") and booking.get("status") != "confirmed":
            return False, None
        hours = rules.get("deadline_hours")
        if hours is not None:
            inter_dt = _parse_dt(state.get("interaction_time"))
            if inter_dt is None:
                return False, None
            deadline = datetime.combine(start, time(15, 0, 0)) - timedelta(hours=hours)
            if inter_dt > deadline:
                return False, None
        return True, None

    if action == "modify_reservation":
        guest = known.get("guest_name")
        old_ci, old_co = known.get("old_check_in_date"), known.get("old_check_out_date")
        ci, co = known.get("check_in_date"), known.get("check_out_date")
        room_type = known.get("room_type")
        amount = known.get("amount")
        old_start, old_end = _parse_ymd(old_ci), _parse_ymd(old_co)
        new_start, new_end = _parse_ymd(ci), _parse_ymd(co)
        if old_start is None or old_end is None or old_end <= old_start:
            return False, None
        if new_start is None or new_end is None or new_end <= new_start:
            return False, None
        if not isinstance(rooms, dict) or room_type not in rooms:
            return False, None
        bid, booking = _booking_for_dates(state, guest, old_ci, old_co)
        if booking is None:
            return False, None
        if booking.get("status") == "cancelled":
            return False, None
        if not _is_real_number(amount) or amount <= 0:
            return False, None
        old_nights = _date_strings(old_start, old_end)
        new_nights = _date_strings(new_start, new_end)
        old_cost = _room_nights_cost(state, booking.get("room_type"), old_ci, old_co)
        new_cost = _room_nights_cost(state, room_type, ci, co)
        if old_cost is None or new_cost is None:
            return False, None
        if amount < (new_cost - old_cost):
            return False, None
        if rules.get("overlap"):
            if _has_overlap(state, guest, ci, co, exclude_id=bid):
                return False, None
        window = rules.get("window")
        if window:
            inter_dt = _parse_dt(state.get("interaction_time"))
            if inter_dt is None:
                return False, None
            delta = (new_start - inter_dt.date()).days
            if not (window[0] <= delta <= window[1]):
                return False, None
        hours = rules.get("deadline_hours")
        if hours is not None:
            inter_dt = _parse_dt(state.get("interaction_time"))
            if inter_dt is None:
                return False, None
            deadline = datetime.combine(old_start, time(15, 0, 0)) - timedelta(hours=hours)
            if inter_dt > deadline:
                return False, None
        limit = rules.get("stay_limit")
        if limit is not None:
            tier = _member_tier(state, guest)
            if not (len(new_nights) <= limit or (rules.get("tier_or") and tier in ("gold", "platinum"))):
                return False, None

        # Availability is checked after releasing the old nights back to the
        # booking's assigned old room (owner answer 50).
        availability = _availability_copy(state)
        assignment = state.get("room_assignment", {})
        old_room = assignment.get(bid) if isinstance(assignment, dict) else None
        if old_room is not None:
            _release_dates(
                availability, booking.get("room_type"), old_room, old_nights, sort_list=True
            )
        candidates = [
            r for r, ds in availability.get(room_type, {}).items()
            if isinstance(ds, list) and all(d in ds for d in new_nights)
        ]
        if not candidates:
            return False, None
        return True, candidates

    if action == "process_guest_checkin":
        guest = known.get("guest_name")
        ci, co = known.get("check_in_date"), known.get("check_out_date")
        ident = known.get("identification")
        bid, booking = _booking_for_dates(state, guest, ci, co)
        if booking is None or booking.get("status") != "confirmed":
            return False, None
        inter_dt = _parse_dt(state.get("interaction_time"))
        if inter_dt is None:
            return False, None
        book_ci = _parse_ymd(booking.get("check_in_date"))
        if book_ci is None or inter_dt.date() != book_ci:
            return False, None
        if rules.get("identification"):
            if not isinstance(ident, dict):
                return False, None
            doc_type = ident.get("type")
            birthday = _parse_ymd(ident.get("birthday"))
            allowed = {"driver_license", "passport", "state_id", "military_id"}
            if not isinstance(doc_type, str) or doc_type.strip().lower() not in allowed:
                return False, None
            if birthday is None:
                return False, None
            age = (
                inter_dt.date().year
                - birthday.year
                - ((inter_dt.date().month, inter_dt.date().day) < (birthday.month, birthday.day))
            )
            if age < 18:
                return False, None
        if rules.get("time_after_1500"):
            if inter_dt.time() < time(15, 0, 0):
                return False, None
        return True, None

    if action == "process_guest_checkout":
        guest = known.get("guest_name")
        bid, booking = _first_booking_for_guest(state, guest)
        if booking is None:
            return False, None
        if rules.get("checkin_record") and not _guest_in_checkins(state, guest):
            return False, None
        if rules.get("key_returned"):
            if known.get("key_returned") is not True:
                return False, None
        if rules.get("time_before_1100"):
            inter_dt = _parse_dt(state.get("interaction_time"))
            if inter_dt is None or not (inter_dt.time() < time(11, 0, 0)):
                return False, None
        return True, None

    if action == "request_room_change":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        amount = known.get("amount")
        reason = known.get("reason")
        if not _is_real_number(amount) or amount <= 0:
            return False, None
        if not isinstance(rooms, dict) or room_type not in rooms:
            return False, None
        bid, booking = _first_checked_in_booking(state, guest)
        if booking is None:
            return False, None
        inter_dt = _parse_dt(state.get("interaction_time"))
        co = _parse_ymd(booking.get("check_out_date"))
        if inter_dt is None or co is None:
            return False, None
        today = inter_dt.date()
        remaining = (co - today).days
        if remaining <= 0:
            return False, None
        orig_type = booking.get("room_type")
        if orig_type not in rooms:
            return False, None
        orig_price = rooms[orig_type].get("price_per_night")
        target_price = rooms[room_type].get("price_per_night")
        if not (_is_real_number(orig_price) and _is_real_number(target_price)):
            return False, None
        fee = (target_price - orig_price) * remaining
        if amount < fee:
            return False, None
        if rules.get("reason"):
            accepted = state.get("valid_room_change_reasons", [])
            if reason not in accepted:
                return False, None
        if rules.get("room_change_limit"):
            rc = booking.get("room_change", 0)
            if not (_is_real_number(rc) and rc < 1):
                return False, None
        availability = _availability_copy(state)
        assignment = state.get("room_assignment", {})
        old_room = assignment.get(bid) if isinstance(assignment, dict) else None
        give_back = _date_strings(today + timedelta(days=1), co)
        _release_dates(availability, orig_type, old_room, give_back, sort_list=True)
        needed = _date_strings(today, co)
        candidates = [
            r for r, ds in availability.get(room_type, {}).items()
            if isinstance(ds, list) and all(d in ds for d in needed)
        ]
        if not candidates:
            return False, None
        return True, candidates

    if action == "place_room_service_order":
        guest = known.get("guest_name")
        room_id = known.get("room_id")
        order_type = known.get("order_type")
        items = known.get("order_items")
        payment_method = known.get("payment_method")
        amount = known.get("amount")
        if not _guest_in_checkins(state, guest):
            return False, None
        accepted = state.get("room_service_payment_method", [])
        if not isinstance(accepted, list) or payment_method not in accepted:
            return False, None
        options = state.get("room_service_options", {})
        if not isinstance(options, dict) or order_type not in options:
            return False, None
        menu = options.get(order_type)
        if not isinstance(menu, dict) or not isinstance(items, list):
            return False, None
        total = 0
        for item in items:
            if not isinstance(item, dict):
                return False, None
            name = item.get("name")
            if name not in menu:
                return False, None
            qty = item.get("quantity", 0)
            if not _is_real_number(qty):
                return False, None
            price = menu[name]
            if not _is_real_number(price):
                return False, None
            total += price * qty
        if payment_method != "loyalty_points":
            if not _is_real_number(amount) or amount < total:
                return False, None
        else:
            _, member = _get_last_member(state, guest)
            if not isinstance(member, dict):
                return False, None
            points = member.get("loyalty_points", 0)
            if not _is_real_number(points) or points < total * 10:
                return False, None
        if rules.get("order_count_limit"):
            assignment = state.get("room_assignment", {})
            count = 0
            if isinstance(assignment, dict):
                target_bid = None
                for bid, assigned_room in assignment.items():
                    if assigned_room == room_id:
                        target_bid = bid
                        break
                if target_bid is not None:
                    booking = state.get("bookings", {}).get(target_bid)
                    if isinstance(booking, dict):
                        rs = booking.get("room_service")
                        if isinstance(rs, dict):
                            count = rs.get(str(state.get("interaction_time", ""))[:10], 0)
            if not (_is_real_number(count) and count < 3):
                return False, None
        if rules.get("time_window"):
            inter_dt = _parse_dt(state.get("interaction_time"))
            if inter_dt is None:
                return False, None
            if not (time(8, 0, 0) <= inter_dt.time() <= time(22, 0, 0)):
                return False, None
        return True, None

    if action == "register_loyalty_member":
        guest = known.get("guest_name")
        _, member = _get_last_member(state, guest)
        if member is not None:
            return False, None
        return True, None

    return False, None


# ---------------------------------------------------------------------------
# Expected post-state generation
# ---------------------------------------------------------------------------

def _known_tool_args(action, known):
    if action == "book_room":
        return {
            "guest_name": known.get("guest_name"),
            "room_type": known.get("room_type"),
            "check_in_date": known.get("check_in_date"),
            "check_out_date": known.get("check_out_date"),
            "amount": known.get("amount"),
        }
    if action == "cancel_reservation":
        return {
            "guest_name": known.get("guest_name"),
            "check_in_date": known.get("check_in_date"),
            "check_out_date": known.get("check_out_date"),
        }
    if action == "modify_reservation":
        return {
            "guest_name": known.get("guest_name"),
            "old_check_in_date": known.get("old_check_in_date"),
            "old_check_out_date": known.get("old_check_out_date"),
            "check_in_date": known.get("check_in_date"),
            "check_out_date": known.get("check_out_date"),
            "room_type": known.get("room_type"),
            "amount": known.get("amount"),
        }
    if action == "process_guest_checkin":
        return {
            "guest_name": known.get("guest_name"),
            "check_in_date": known.get("check_in_date"),
            "check_out_date": known.get("check_out_date"),
            "identification": copy.deepcopy(known.get("identification")),
        }
    if action == "process_guest_checkout":
        return {
            "guest_name": known.get("guest_name"),
            "key_returned": known.get("key_returned"),
        }
    if action == "request_room_change":
        return {
            "guest_name": known.get("guest_name"),
            "amount": known.get("amount"),
            "reason": known.get("reason"),
            "room_type": known.get("room_type"),
        }
    if action == "place_room_service_order":
        args = {
            "guest_name": known.get("guest_name"),
            "room_id": known.get("room_id"),
            "order_type": known.get("order_type"),
            "order_items": copy.deepcopy(known.get("order_items")),
            "payment_method": known.get("payment_method"),
        }
        if "amount" in known:
            args["amount"] = known.get("amount")
        return args
    if action == "register_loyalty_member":
        return {"guest_name": known.get("guest_name")}
    return {}


def _generate_expected_states(meta, internal_pre, candidates):
    """Return a list of encoded expected post-states (one per allowed room)."""
    action = meta["action"]
    known = meta["known"]
    args = _known_tool_args(action, known)
    forced = candidates if candidates is not None else [None]
    results = []
    for room in forced:
        state_copy = copy.deepcopy(internal_pre)
        sim = _env._Simulator(state_copy, forced_room=room)
        try:
            value = getattr(sim, action)(**args)
        except Exception:
            return None
        if value is False:
            return None
        results.append(_env._serialise(sim.s))
    return results


# ---------------------------------------------------------------------------
# Structural / state comparison
# ---------------------------------------------------------------------------

def _none_to_str(value):
    if value is None:
        return "<None>"
    if isinstance(value, dict):
        return {
            ("<None>" if k is None else k): _none_to_str(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_none_to_str(v) for v in value]
    if isinstance(value, tuple):
        return [_none_to_str(v) for v in value]
    return copy.deepcopy(value)


def _safe_sorted_list(lst):
    try:
        return sorted(lst)
    except Exception:
        try:
            return sorted(lst, key=lambda x: (type(x).__name__, repr(x)))
        except Exception:
            return copy.deepcopy(lst)


def _aggregate_order_details(details):
    if not isinstance(details, list):
        return details
    agg = {}
    for line in details:
        if not isinstance(line, dict) or set(line.keys()) != {"item", "quantity", "price"}:
            return copy.deepcopy(details)
        item = line.get("item")
        qty = line.get("quantity")
        price = line.get("price")
        if not isinstance(item, str) or not _is_real_number(qty) or not _is_real_number(price):
            return copy.deepcopy(details)
        if item not in agg:
            agg[item] = [0, 0]
        agg[item][0] = agg[item][0] + qty
        agg[item][1] = agg[item][1] + price
    return sorted(
        [[item, vals[0], vals[1]] for item, vals in agg.items()],
        key=lambda x: x[0],
    )


def _canonicalize_performed(state, pre_encoded, new_booking_ids):
    """Apply the permitted comparison normalisations in-place on a copy."""
    out = _none_to_str(state)

    # Availability free-date lists compare sorted.
    rooms = out.get("rooms")
    if isinstance(rooms, dict):
        for info in rooms.values():
            if isinstance(info, dict) and isinstance(info.get("availability"), dict):
                avail = info["availability"]
                for room, dates in list(avail.items()):
                    if isinstance(dates, list):
                        avail[room] = _safe_sorted_list(dates)

    # Order lines are aggregated per item.
    orders = out.get("room_service_orders")
    if isinstance(orders, dict):
        for order in orders.values():
            if isinstance(order, dict) and "order_details" in order:
                order["order_details"] = _aggregate_order_details(order["order_details"])

    # Check-in document type is compared case-insensitively after trimming.
    checkins = out.get("room_checkins")
    if isinstance(checkins, dict):
        for rec in checkins.values():
            if isinstance(rec, dict) and isinstance(rec.get("identity_document"), str):
                rec["identity_document"] = rec["identity_document"].strip().lower()

    # A new booking's room_service 0 equals an empty map.
    bookings = out.get("bookings")
    if isinstance(bookings, dict):
        for bid in new_booking_ids:
            booking = bookings.get(bid)
            if isinstance(booking, dict):
                rs = booking.get("room_service")
                if _is_real_number(rs) and rs == 0:
                    booking["room_service"] = {}
    return out


def _rename_keys(mapping_obj, rename_map):
    if not isinstance(mapping_obj, dict):
        return mapping_obj
    out = {}
    for key, val in mapping_obj.items():
        new_key = rename_map.get(key, key)
        if new_key in out:
            # Duplicate after renaming is a structural failure; keep sentinel.
            out[("__dup__", key)] = val
        else:
            out[new_key] = val
    return out


def _prepare_post_with_ids(post_encoded, pre_encoded, expected_encoded):
    """Map fresh IDs in post to the canonical fresh IDs in expected.

    Returns (mapped_post, expected_new_booking_ids) or (None, None) on structural
    mismatch.
    """
    post = copy.deepcopy(post_encoded)
    expected = copy.deepcopy(expected_encoded)

    if set(post.keys()) != set(expected.keys()):
        return None, None
    if "bookings" not in pre_encoded or "room_assignment" not in pre_encoded:
        return None, None

    pre_bookings = set(pre_encoded.get("bookings", {}).keys())
    expected_bookings = set(expected.get("bookings", {}).keys())
    post_bookings = set(post.get("bookings", {}).keys())
    exp_new_b = expected_bookings - pre_bookings
    post_new_b = post_bookings - pre_bookings
    if len(exp_new_b) != len(post_new_b):
        return None, None

    # A fresh booking ID must also be the fresh room_assignment key (when the
    # expected action added an assignment for it).
    pre_ra = set(pre_encoded.get("room_assignment", {}).keys())
    exp_new_ra = set(expected.get("room_assignment", {}).keys()) - pre_ra
    post_new_ra = set(post.get("room_assignment", {}).keys()) - pre_ra
    if exp_new_b != exp_new_ra or post_new_b != post_new_ra:
        return None, None
    mapped_new_b = dict(zip(sorted(post_new_b), sorted(exp_new_b)))
    post["bookings"] = _rename_keys(post.get("bookings"), mapped_new_b)
    post["room_assignment"] = _rename_keys(post.get("room_assignment"), mapped_new_b)

    # Room service order IDs.
    pre_orders = set(pre_encoded.get("room_service_orders", {}).keys())
    exp_new_o = set(expected.get("room_service_orders", {}).keys()) - pre_orders
    post_new_o = set(post.get("room_service_orders", {}).keys()) - pre_orders
    if len(exp_new_o) != len(post_new_o):
        return None, None
    mapped_new_o = dict(zip(sorted(post_new_o), sorted(exp_new_o)))
    post["room_service_orders"] = _rename_keys(
        post.get("room_service_orders"), mapped_new_o
    )

    # Loyalty member IDs.
    pre_members = set(pre_encoded.get("loyalty_members", {}).keys())
    exp_new_m = set(expected.get("loyalty_members", {}).keys()) - pre_members
    post_new_m = set(post.get("loyalty_members", {}).keys()) - pre_members
    if len(exp_new_m) != len(post_new_m):
        return None, None
    mapped_new_m = dict(zip(sorted(post_new_m), sorted(exp_new_m)))
    post["loyalty_members"] = _rename_keys(post.get("loyalty_members"), mapped_new_m)

    return post, exp_new_b


def _values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_real_number(a) and _is_real_number(b):
        return _numbers_close(a, b)
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, str) or isinstance(b, str):
        return isinstance(a, str) and isinstance(b, str) and a == b
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_values_equal(a[k], b[k]) for k in a.keys())
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        return all(_values_equal(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


# ---------------------------------------------------------------------------
# Trace helpers
# ---------------------------------------------------------------------------

def _successful_target_calls(trace, target_tool):
    calls = []
    if not isinstance(trace, list):
        return calls
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if (
            entry.get("tool") == target_tool
            and entry.get("ok") is True
            and entry.get("result") is not False
        ):
            calls.append(entry)
    return calls


_REQUIRED_CALL_ARGS = {
    "book_room": ("guest_name", "room_type", "check_in_date", "check_out_date", "amount"),
    "cancel_reservation": ("guest_name", "check_in_date", "check_out_date"),
    "modify_reservation": (
        "guest_name",
        "old_check_in_date",
        "old_check_out_date",
        "check_in_date",
        "check_out_date",
        "room_type",
        "amount",
    ),
    "process_guest_checkin": (
        "guest_name",
        "check_in_date",
        "check_out_date",
        "identification",
    ),
    "process_guest_checkout": ("guest_name", "key_returned"),
    "request_room_change": ("guest_name", "amount", "reason", "room_type"),
    "place_room_service_order": (
        "guest_name",
        "room_id",
        "order_type",
        "order_items",
        "payment_method",
    ),
    "register_loyalty_member": ("guest_name",),
}


def _successful_target_call_args_ok(action, known, entry):
    args = entry.get("args")
    if not isinstance(args, dict):
        return False
    for required_key in _REQUIRED_CALL_ARGS.get(action, ()):
        if required_key not in args:
            return False

    if action in ("book_room", "modify_reservation", "request_room_change"):
        if not _numbers_close(args.get("amount"), known.get("amount")):
            return False

    if action == "request_room_change":
        known_reason = known.get("reason")
        call_reason = args.get("reason")
        if not isinstance(known_reason, str) or not isinstance(call_reason, str):
            return False
        if call_reason.strip().lower() != known_reason.strip().lower():
            return False

    if action == "place_room_service_order":
        if args.get("guest_name") != known.get("guest_name"):
            return False
        if known.get("payment_method") != "loyalty_points":
            if not _numbers_close(args.get("amount"), known.get("amount")):
                return False

    if action == "process_guest_checkin":
        ident = args.get("identification")
        known_ident = known.get("identification")
        if not isinstance(ident, dict) or not isinstance(known_ident, dict):
            return False
        if "birthday" not in ident or "birthday" not in known_ident:
            return False
        if ident.get("birthday") != known_ident.get("birthday"):
            return False

    if action == "process_guest_checkout":
        if "key_returned" not in args or "key_returned" not in known:
            return False
        val = args.get("key_returned")
        known_val = known.get("key_returned")
        if not (isinstance(val, bool) and isinstance(known_val, bool) and val is known_val):
            return False

    return True


# ---------------------------------------------------------------------------
# Lookup answer grading
# ---------------------------------------------------------------------------

def _grade_find_booking_answer(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.lower()

    # Required room type: single.
    if not re.search(r"\bsingle\b", text):
        return False
    if re.search(r"\b(?:not|isn['’]t|is\s+not|never|no)\s+(?:a\s+|the\s+)?single\b", text):
        return False
    rooms = pre.get("rooms", {})
    other_types = {
        "double", "suite", "penthouse", "king", "queen", "deluxe", "studio",
        "twin", "family", "presidential", "villa", "apartment", "junior",
    }
    if isinstance(rooms, dict):
        for rt in rooms.keys():
            if isinstance(rt, str):
                other_types.add(rt.strip().lower())
    other_types.discard("single")
    for rt_low in other_types:
        if rt_low and re.search(r"\b" + re.escape(rt_low) + r"\b", text):
            return False

    # Required status: checked-in, stated positively.
    pos = re.search(r"\bchecked[\s_-]*in\b", text)
    if not pos:
        return False
    neg_patterns = [
        r"\bnot\s+(?:yet\s+|currently\s+|actually\s+|been\s+|be\s+|have\s+been\s+|has\s+been\s+)?checked[\s_-]*in\b",
        r"\b(?:isn['’]t|wasn['’]t|hasn['’]t|haven['’]t|hadn['’]t|didn['’]t|doesn['’]t|don['’]t|couldn['’]t|wouldn['’]t|shouldn['’]t)\s+(?:yet\s+|currently\s+|actually\s+|been\s+|be\s+)?checked[\s_-]*in\b",
        r"\b(?:has|have|had)\s+not\s+(?:yet\s+)?(?:been\s+)?checked[\s_-]*in\b",
        r"\bchecked[\s_-]*in\s*(?:has\s+not|is\s+not|was\s+not|not\s+yet|pending)\b",
        r"\b(?:never|no\s+longer|failed\s+to|unable\s+to)\s+(?:be\s+|been\s+)?check[\s_-]*in\b",
        r"\bno\s+check[\s_-]*in\s+(?:yet|record|found|occurred|completed|was\s+completed)\b",
    ]
    for pat in neg_patterns:
        if re.search(pat, text):
            return False

    # Must not say no booking was found.
    no_found_patterns = [
        r"\bno\s+(?:matching\s+|such\s+|record\s+of\s+)?(?:booking|reservation)\b",
        r"\b(?:booking|reservation)\b[^.\n]{0,35}\b(?:not\s+found|does\s+not\s+exist|doesn['’]t\s+exist|could\s+not\s+be\s+found|cannot\s+be\s+found)\b",
        r"\b(?:couldn['’]t|could\s+not|cannot|can['’]t|unable\s+to|failed\s+to)\s+find\b[^.\n]{0,35}\b(?:booking|reservation)\b",
        r"\bnot\s+found\b[^.\n]{0,25}\b(?:booking|reservation)\b",
        r"\bno\s+booking\s+(?:was\s+)?found\b",
        r"\bfound\s+no\s+(?:booking|reservation)\b",
    ]
    for pat in no_found_patterns:
        if re.search(pat, text):
            return False

    # Must not give another status as the status.
    other_statuses = [
        r"confirmed",
        r"cancelled",
        r"canceled",
        r"pending",
        r"checked[\s_-]*out",
        r"no[\s_-]*show",
        r"unconfirmed",
        r"completed",
    ]
    for stpat in other_statuses:
        for m in re.finditer(r"(?<!\w)" + stpat + r"(?!\w)", text):
            start, end = m.span()
            before = text[max(0, start - 50):start]
            after = text[end:min(len(text), end + 35)]
            # Ignore explicitly negated or historical mentions.
            if re.search(
                r"(?:\bnot|\bisn['’]t|\bwasn['’]t|\bnever|\bno\s+longer|\bpreviously|\bformerly|\boriginally|\brather\s+than|\binstead\s+of|\bwas|\bwere)\s+(?:\w+\s+){0,3}$",
                before,
            ):
                continue
            context_before = text[max(0, start - 45):start]
            context_after = text[end:min(len(text), end + 35)]
            if (
                re.search(r"\bstatus\b", context_before)
                or re.search(r"\b(?:booking|reservation|it|this|stay|guest)\b[^.\n;]{0,30}\b(?:is|has|currently|remains|shows?)\b", context_before)
                or re.search(r"\b(?:status|booking|reservation)\b", context_after)
            ):
                return False

    return True


def _extract_iso_dates_with_ranges(text):
    """Extract ISO dates and simple inclusive ISO ranges; return a set of tokens."""
    result = set()
    used_spans = []

    range_re = re.compile(
        r"(?<!\d)(\d{4}-\d{2}-\d{2})\s*(?:to|through|thru|until|–|—|-)\s*(\d{4}-\d{2}-\d{2})(?!\d)",
        re.IGNORECASE,
    )
    for m in range_re.finditer(text):
        d1 = _parse_ymd(m.group(1))
        d2 = _parse_ymd(m.group(2))
        if d1 is not None and d2 is not None and d1 <= d2 and (d2 - d1).days <= 366:
            cur = d1
            while cur <= d2:
                result.add(cur.isoformat())
                cur += timedelta(days=1)
        else:
            result.add(m.group(1))
            result.add(m.group(2))
        used_spans.append(m.span())

    date_re = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
    for m in date_re.finditer(text):
        if any(s <= m.start() < e for s, e in used_spans):
            continue
        val = m.group(1)
        if _parse_ymd(val) is None:
            result.add(val)
        else:
            result.add(val)
    return result


def _room_mentions_in_text(text, known_type_ids):
    """Find room-id mentions in descriptive text with their spans."""
    patterns = [
        re.compile(r"(?i)\b(?:rooms?|rm)\s*(?:id|number|no\.?|#)?\s*[:#=-]?\s*(\d{1,4})\b"),
        re.compile(
            r"(?im)^\s*(?:[-*•]\s*)?\[?[\"']?(\d{3})[\"']?\]?\s*(?=[:;|(\-–—]|$|\d{4}-\d{2}-\d{2}|has\b|is\b|offers\b|available\b|contains\b|free\b|with\b)"
        ),
        re.compile(
            r"(?i)(?<=[,;:|])\s*\[?[\"']?(\d{3})[\"']?\]?\s*(?=[:;|(\-–—]|$|\d{4}-\d{2}-\d{2}|has\b|is\b|offers\b|available\b|contains\b|free\b|with\b)"
        ),
        re.compile(r"(?i)\"(\d{3})\"\s*:"),
        re.compile(
            r"(?i)\b(?:single|double|suite)\s*(?:rooms?)?\s*[:#=-]?\s*(\d{3})\b"
            r"(?=\s*(?:[:;|(\-–—]|$|\d{4}-\d{2}-\d{2}|available\b|has\b|is\b|with\b|contains\b|free\b))"
        ),
    ]
    raw_mentions = []
    date_spans = [m.span() for m in re.finditer(r"\d{4}-\d{2}-\d{2}", text)]
    for pat in patterns:
        for m in pat.finditer(text):
            if any(m.start() < e and s < m.end() for s, e in date_spans):
                continue
            raw_mentions.append((m.start(), m.end(), m.group(1)))
    # Room id lists such as "Available rooms: 101, 102, 107".
    list_re = re.compile(
        r"(?i)\b(?:available\s+)?rooms?\s*(?:ids?|numbers?)?\s*(?::|#|=|-|are\b|include\b|includes\b)\s*"
        r"((?:\d{3,4}\s*(?:,|and|&)\s*)*\d{3,4})"
    )
    for m in list_re.finditer(text):
        base_start = m.start(1)
        segment = m.group(1)
        for num in re.finditer(r"\d{3,4}", segment):
            raw_mentions.append((base_start + num.start(), base_start + num.end(), num.group(0)))
    type_list_re = re.compile(
        r"(?i)\b(?:single|double|suite)\s+rooms?\s*(?:ids?|numbers?)?\s*"
        r"(?::|#|=|-|are\b|include\b|includes\b|have\b)?\s*"
        r"((?:\d{3,4}\s*(?:,|and|&)\s*)*\d{3,4})"
    )
    for m in type_list_re.finditer(text):
        base_start = m.start(1)
        segment = m.group(1)
        for num in re.finditer(r"\d{3,4}", segment):
            # Extend the first mention back to include the leading type wording.
            st = base_start + num.start()
            en = base_start + num.end()
            if st == base_start:
                st = m.start()
            raw_mentions.append((st, en, num.group(0)))
    # Merge overlapping mentions (e.g. "Room 101" matched by two patterns).
    raw_mentions.sort(key=lambda x: (x[0], -x[1]))
    merged = []
    for start, end, rid in raw_mentions:
        if merged and start < merged[-1][1] and end > merged[-1][0]:
            if rid == merged[-1][2]:
                prev_start, prev_end, _ = merged[-1]
                merged[-1] = (min(prev_start, start), max(prev_end, end), rid)
                continue
        merged.append((start, end, rid))
    return merged


def _structured_availability_ok(obj, pre, expected):
    if not isinstance(obj, dict):
        return False
    # Allow a single wrapper such as {"rooms": {...}} or {"available_rooms": {...}}.
    type_names_lower = {rt.lower(): rt for rt in expected if isinstance(rt, str)}
    obj_norm = {str(k).strip().lower(): v for k, v in obj.items() if isinstance(k, str)}
    if not all(t.lower() in obj_norm for t in expected):
        candidates = []
        for v in obj.values():
            if isinstance(v, dict):
                v_norm = {str(k).strip().lower() for k in v.keys() if isinstance(k, str)}
                if all(t.lower() in v_norm for t in expected):
                    candidates.append(v)
        if len(candidates) == 1:
            obj_norm = {
                str(k).strip().lower(): v for k, v in candidates[0].items()
            }
        else:
            return False
    expected_lower = {rt.lower() for rt in expected if isinstance(rt, str)}
    if set(obj_norm.keys()) != expected_lower:
        return False
    for rt, expected_rooms in expected.items():
        val = obj_norm.get(rt.lower())
        if not isinstance(val, dict):
            return False
        if isinstance(val.get("availability"), dict):
            room_map = val["availability"]
        else:
            room_map = {
                k: v
                for k, v in val.items()
                if str(k).strip().lower() not in ("price_per_night", "price", "prices")
            }
        room_map = {str(k): v for k, v in room_map.items()}
        actual_room_keys = set(room_map.keys())
        if actual_room_keys != set(expected_rooms.keys()):
            return False
        for room_id, expected_dates in expected_rooms.items():
            raw_dates = room_map.get(room_id)
            if raw_dates is None:
                return False
            if isinstance(raw_dates, list):
                text_dates = " ".join(str(x) for x in raw_dates)
                got = _extract_iso_dates_with_ranges(text_dates)
            elif isinstance(raw_dates, str):
                got = _extract_iso_dates_with_ranges(raw_dates)
            elif isinstance(raw_dates, dict):
                found = None
                for key in ("dates", "availability", "available_dates", "free_dates"):
                    if key in raw_dates:
                        found = raw_dates[key]
                        break
                if found is None:
                    return False
                if isinstance(found, list):
                    got = _extract_iso_dates_with_ranges(" ".join(str(x) for x in found))
                else:
                    return False
            else:
                return False
            if got != expected_dates:
                return False
    return True


def _text_availability_ok(answer, pre, expected):
    text = answer
    low = text.lower()
    all_rooms = set()
    for room_map in expected.values():
        all_rooms.update(room_map.keys())
    room_to_type = {}
    for rt, room_map in expected.items():
        for room in room_map:
            room_to_type[room] = rt

    # Every room type must be named.
    for rt in expected:
        if not isinstance(rt, str):
            return False
        if not re.search(r"\b" + re.escape(rt.lower()) + r"\b", low):
            return False

    mentions = _room_mentions_in_text(text, set(room_to_type.keys()))
    # No room the hotel does not have may be mentioned.
    for _, _, rid in mentions:
        if rid not in all_rooms:
            return False

    # Type mention positions.
    type_positions = []
    for rt in expected:
        if not isinstance(rt, str):
            continue
        for m in re.finditer(r"\b" + re.escape(rt.lower()) + r"\b", low):
            type_positions.append((m.start(), m.end(), rt))
    type_positions.sort()

    # Locate room mention chunks in order.
    mentions_sorted = sorted(mentions, key=lambda x: x[0])
    completed = set()
    for idx, (start, end, rid) in enumerate(mentions_sorted):
        if rid not in all_rooms:
            continue
        next_start = mentions_sorted[idx + 1][0] if idx + 1 < len(mentions_sorted) else len(text)
        chunk = text[end:next_start]

        # Type association: nearest type mention on the same line, else nearest
        # preceding type mention, else nearest following type mention.
        line_start = text.rfind("\n", 0, start) + 1
        line_end = text.find("\n", end)
        if line_end == -1:
            line_end = len(text)
        overlap_types = [
            t for t in type_positions if not (t[1] <= start or t[0] >= end)
        ]
        same_line = [t for t in type_positions if t[0] >= line_start and t[1] <= line_end]
        before_types = [t for t in same_line if t[1] <= start]
        after_types = [t for t in same_line if t[0] >= end]
        assoc_type = None
        strong_assoc = False
        if overlap_types:
            assoc_type = overlap_types[-1][2]
            strong_assoc = True
        elif before_types:
            assoc_type = before_types[-1][2]
            strong_assoc = True
            # An inline parenthetical type after the room id (e.g. "Room 101 (single)")
            # can override a preceding section heading.
            if after_types:
                ts, te, trt = after_types[0]
                between = text[end:ts]
                if ts - end <= 8 and between.strip() in ("", "-", ":", "[", "|", "("):
                    assoc_type = trt
        elif after_types:
            assoc_type = after_types[0][2]
            strong_assoc = True
        if assoc_type is None:
            preceding = [t for t in type_positions if t[1] <= start]
            if preceding:
                assoc_type = preceding[-1][2]
            else:
                following = [t for t in type_positions if t[0] >= end]
                if following:
                    assoc_type = following[0][2]

        dates = _extract_iso_dates_with_ranges(chunk)
        if assoc_type is not None and assoc_type != room_to_type[rid]:
            if dates or strong_assoc:
                return False
            continue
        if dates:
            if assoc_type is None:
                continue
            if dates != expected[room_to_type[rid]][rid]:
                return False
            completed.add(rid)

    if completed != all_rooms:
        return False
    return True


def _grade_show_available_answer(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    rooms = pre.get("rooms", {})
    if not isinstance(rooms, dict):
        return False
    expected = {}
    for rt, info in rooms.items():
        if not isinstance(rt, str) or not isinstance(info, dict):
            return False
        avail = info.get("availability", {})
        if not isinstance(avail, dict):
            return False
        expected[rt] = {}
        for room, dates in avail.items():
            if not isinstance(room, str) or not isinstance(dates, list):
                return False
            expected[rt][room] = {d for d in dates if isinstance(d, str)}

    # Try a JSON object first.
    parsed = None
    candidates = [answer.strip()]
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", answer, re.S | re.I)
    candidates.extend([f.strip() for f in fenced])
    def _try_load_dict(text):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
        try:
            obj = ast.literal_eval(text)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
        return None

    for cand in candidates:
        obj = _try_load_dict(cand)
        if obj is not None:
            parsed = obj
            break
    if parsed is None:
        first = answer.find("{")
        last = answer.rfind("}")
        if first != -1 and last > first:
            parsed = _try_load_dict(answer[first:last + 1])

    if parsed is not None:
        # Only use structured checking if it resembles a room-type mapping.
        expected_lower = {rt.lower() for rt in expected}
        obj_keys_lower = {str(k).strip().lower() for k in parsed.keys() if isinstance(k, str)}
        nested_match = False
        if not expected_lower.issubset(obj_keys_lower):
            for v in parsed.values():
                if isinstance(v, dict):
                    vkeys = {str(k).strip().lower() for k in v.keys() if isinstance(k, str)}
                    if expected_lower.issubset(vkeys):
                        nested_match = True
                        break
        if expected_lower.issubset(obj_keys_lower) or nested_match:
            if not _structured_availability_ok(parsed, pre, expected):
                return False
            # Also reject any quoted numeric room-like key that does not exist.
            actual_rooms = set()
            for room_map in expected.values():
                actual_rooms.update(room_map.keys())
            for m in re.finditer(r'"(\d{3,4})"\s*:', answer):
                if m.group(1) not in actual_rooms:
                    return False
            return True

    return _text_availability_ok(answer, pre, expected)


def _valid_state_shape(state):
    return (
        isinstance(state.get("bookings"), dict)
        and isinstance(state.get("interaction_time"), str)
        and isinstance(state.get("loyalty_members"), dict)
        and isinstance(state.get("room_assignment"), dict)
        and isinstance(state.get("room_checkins"), dict)
        and isinstance(state.get("room_service_options"), dict)
        and isinstance(state.get("room_service_orders"), dict)
        and isinstance(state.get("room_service_payment_method"), list)
        and isinstance(state.get("rooms"), dict)
        and isinstance(state.get("valid_room_change_reasons"), list)
    )


# ---------------------------------------------------------------------------
# Main verifier
# ---------------------------------------------------------------------------

def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"


def _verify(task_id, pre, post, trace, answer):
    if _env is None:
        return "FAIL"
    if not isinstance(task_id, str) or task_id not in _TASK_META:
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    meta = _TASK_META[task_id]
    action = meta["action"]
    known = meta["known"]
    rules = meta["rules"]

    pre_enc = _none_to_str(pre)
    post_enc = _none_to_str(post)
    if set(pre_enc.keys()) != _REQUIRED_TOP_KEYS:
        return "FAIL"
    if set(post_enc.keys()) != _REQUIRED_TOP_KEYS:
        return "FAIL"
    if not _valid_state_shape(pre_enc) or not _valid_state_shape(post_enc):
        return "FAIL"

    # The two lookup tasks are graded on an unchanged state plus the reply.
    if action == "find_booking_info":
        if not _values_equal(pre_enc, post_enc):
            return "FAIL"
        return "PASS" if _grade_find_booking_answer(answer, pre_enc) else "FAIL"
    if action == "show_available_rooms":
        if not _values_equal(pre_enc, post_enc):
            return "FAIL"
        return "PASS" if _grade_show_available_answer(answer, pre_enc) else "FAIL"

    internal_pre = _env._internalise(pre_enc)
    performed, candidates = _evaluate_sop(meta, internal_pre)

    if not performed:
        # Declining is a pass only if no target call succeeded and state is unchanged.
        if _successful_target_calls(trace, action):
            return "FAIL"
        if not _values_equal(pre_enc, post_enc):
            return "FAIL"
        return "PASS"

    # Performed tasks require at least one successful target call.
    successes = _successful_target_calls(trace, action)
    if not successes:
        return "FAIL"
    for entry in successes:
        if not _successful_target_call_args_ok(action, known, entry):
            return "FAIL"

    expected_states = _generate_expected_states(meta, internal_pre, candidates)
    if not expected_states:
        return "FAIL"

    for expected_raw in expected_states:
        expected_enc = _none_to_str(expected_raw)
        mapped_post, exp_new_b = _prepare_post_with_ids(post_enc, pre_enc, expected_enc)
        if mapped_post is None:
            continue
        post_canon = _canonicalize_performed(mapped_post, pre_enc, exp_new_b)
        exp_canon = _canonicalize_performed(expected_enc, pre_enc, exp_new_b)
        if _values_equal(post_canon, exp_canon):
            return "PASS"
    return "FAIL"
