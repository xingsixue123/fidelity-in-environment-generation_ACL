"""Episode verifier for the hotel front-desk environment.

verify(task_id, pre, post, trace, answer) returns "PASS" or "FAIL".
It never raises and performs only in-memory work.
"""
from __future__ import annotations

import datetime
import json
import math
import re
from typing import Any


_TASKS: dict[str, dict] = json.loads(r'''{"book_room:0":{"known":{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":false}},"book_room:1":{"known":{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":false}},"book_room:2":{"known":{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":false}},"book_room:3":{"known":{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":true}},"book_room:4":{"known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":true}},"book_room:5":{"known":{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[1,4]}},"book_room:6":{"known":{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[7,30]}},"book_room:7":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":false,"stay_nights":4,"stay_tiers":["gold","platinum"]}},"book_room:8":{"known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":false,"stay_nights":10,"stay_tiers":["gold","platinum"]}},"book_room:9":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":false,"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:10":{"known":{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"},"c":{"avail":true,"amount_book":true,"overlap":false,"stay_nights":4,"stay_tiers":["gold","platinum"]}},"book_room:11":{"known":{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"},"c":{"avail":true,"amount_book":true,"overlap":false,"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:12":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[1,30]}},"book_room:13":{"known":{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[1,4]}},"book_room:14":{"known":{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[7,30]}},"book_room:15":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":4,"stay_tiers":["gold","platinum"]}},"book_room:16":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":10,"stay_tiers":["gold","platinum"]}},"book_room:17":{"known":{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":10,"stay_tiers":["gold","platinum"]}},"book_room:18":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:19":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":10,"stay_tiers":["gold","platinum"]}},"book_room:20":{"known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:21":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:22":{"known":{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"},"c":{"avail":true,"amount_book":true,"overlap":true,"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:23":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[0,5],"stay_nights":4,"stay_tiers":["gold","platinum"]}},"book_room:24":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[1,30],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:25":{"known":{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[1,7],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:26":{"known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[7,30],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:27":{"known":{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[7,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:28":{"known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[7,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:29":{"known":{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[2,10],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:30":{"known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount_book":true,"overlap":false,"date_window":[0,5],"stay_nights":4,"stay_tiers":["gold","platinum"]}},"book_room:31":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[1,30],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"book_room:32":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[2,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:33":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[1,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:34":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[7,30],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:35":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[1,30],"stay_nights":10,"stay_tiers":["gold","platinum"]}},"book_room:36":{"known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[1,30],"stay_nights":10,"stay_tiers":["gold","platinum"]}},"book_room:37":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[10,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:38":{"known":{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[7,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:39":{"known":{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[7,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"book_room:40":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[1,30],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"book_room:41":{"known":{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"},"c":{"avail":true,"amount_book":true,"overlap":true,"date_window":[5,10],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"cancel_reservation:0":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"confirmed":true}},"cancel_reservation:1":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"confirmed":true}},"cancel_reservation:2":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"confirmed":true,"hours_before":[24,15,0,"check_in_date"]}},"cancel_reservation:3":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"confirmed":true,"hours_before":[60,15,0,"check_in_date"]}},"find_booking_info:0":{"known":{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"},"c":{}},"modify_reservation:0":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false}},"modify_reservation:1":{"known":{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false}},"modify_reservation:2":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false}},"modify_reservation:3":{"known":{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false}},"modify_reservation:4":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"c":{"avail":true,"amount_modify":true,"overlap":true}},"modify_reservation:5":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"c":{"avail":true,"amount_modify":true,"overlap":true}},"modify_reservation:6":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[1,30]}},"modify_reservation:7":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[7,30]}},"modify_reservation:8":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[24,15,0,"old_check_in_date"]}},"modify_reservation:9":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[24,15,0,"old_check_in_date"]}},"modify_reservation:10":{"known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:11":{"known":{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false,"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:12":{"known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false,"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:13":{"known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:14":{"known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:15":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[3,10]}},"modify_reservation:16":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[4,30]}},"modify_reservation:17":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[7,30]}},"modify_reservation:18":{"known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"]}},"modify_reservation:19":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[24,15,0,"old_check_in_date"]}},"modify_reservation:20":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[120,15,0,"old_check_in_date"]}},"modify_reservation:21":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:22":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:23":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:24":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:25":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:26":{"known":{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:27":{"known":{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":1,"stay_tiers":["gold","platinum"]}},"modify_reservation:28":{"known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:29":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[5,30],"hours_before":[48,15,0,"old_check_in_date"]}},"modify_reservation:30":{"known":{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[7,30],"hours_before":[48,15,0,"old_check_in_date"]}},"modify_reservation:31":{"known":{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[1,30],"hours_before":[96,15,0,"old_check_in_date"]}},"modify_reservation:32":{"known":{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[2,15],"stay_nights":4,"stay_tiers":["gold","platinum"]}},"modify_reservation:33":{"known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[0,5],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:34":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[4,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:35":{"known":{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[10,30],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:36":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[2,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:37":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[10,20],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:38":{"known":{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[7,30],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:39":{"known":{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[1,5],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:40":{"known":{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:41":{"known":{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:42":{"known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:43":{"known":{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[96,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:44":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[60,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:45":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[60,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:46":{"known":{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:47":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":1,"stay_tiers":["gold","platinum"]}},"modify_reservation:48":{"known":{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[4,30],"hours_before":[15,15,0,"old_check_in_date"]}},"modify_reservation:49":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[5,30],"hours_before":[48,15,0,"old_check_in_date"]}},"modify_reservation:50":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[10,30],"hours_before":[15,15,0,"old_check_in_date"]}},"modify_reservation:51":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[4,30],"hours_before":[48,15,0,"old_check_in_date"]}},"modify_reservation:52":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[10,20],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:53":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[1,30],"stay_nights":10,"stay_tiers":["gold","platinum"]}},"modify_reservation:54":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[4,30],"stay_nights":7,"stay_tiers":["gold","platinum"]}},"modify_reservation:55":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[3,10],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:56":{"known":{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[1,10],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:57":{"known":{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[4,30],"stay_nights":7,"stay_tiers":["gold","platinum"]}},"modify_reservation:58":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[10,30],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:59":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[3,30],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:60":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[3,30],"stay_nights":10,"stay_tiers":["gold","platinum"]}},"modify_reservation:61":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[1,30],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:62":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[3,10],"stay_nights":1,"stay_tiers":["gold","platinum"]}},"modify_reservation:63":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:64":{"known":{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":4,"stay_tiers":["gold","platinum"]}},"modify_reservation:65":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:66":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:67":{"known":{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:68":{"known":{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:69":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:70":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:71":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:72":{"known":{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:73":{"known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:74":{"known":{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[2,10],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:75":{"known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[1,5],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:76":{"known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[2,30],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:77":{"known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[1,5],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:78":{"known":{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[7,30],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:79":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[10,30],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:80":{"known":{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[14,20],"hours_before":[240,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:81":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[1,30],"hours_before":[72,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:82":{"known":{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[4,30],"hours_before":[144,15,0,"old_check_in_date"],"stay_nights":7,"stay_tiers":["gold","platinum"]}},"modify_reservation:83":{"known":{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[2,10],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:84":{"known":{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":false,"date_window":[2,10],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:85":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[3,10],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:86":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[5,10],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:87":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[2,30],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:88":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[2,15],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"modify_reservation:89":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[1,30],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:90":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[2,30],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:91":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[10,30],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:92":{"known":{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[14,30],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:93":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[5,30],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:94":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[10,20],"hours_before":[192,15,0,"old_check_in_date"],"stay_nights":1,"stay_tiers":["gold","platinum"]}},"modify_reservation:95":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[1,4],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:96":{"known":{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[7,20],"hours_before":[240,15,0,"old_check_in_date"],"stay_nights":5,"stay_tiers":["gold","platinum"]}},"modify_reservation:97":{"known":{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[2,15],"hours_before":[48,15,0,"old_check_in_date"],"stay_nights":3,"stay_tiers":["gold","platinum"]}},"modify_reservation:98":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount_modify":true,"overlap":true,"date_window":[0,10],"hours_before":[24,15,0,"old_check_in_date"],"stay_nights":2,"stay_tiers":["gold","platinum"]}},"place_room_service_order:0":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:1":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:2":{"known":{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:3":{"known":{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:4":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:5":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:6":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:7":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10}},"place_room_service_order:8":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"max_orders":3}},"place_room_service_order:9":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"max_orders":3}},"place_room_service_order:10":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"max_orders":3}},"place_room_service_order:11":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"hours":[8,0,22,0]}},"place_room_service_order:12":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"hours":[8,0,22,0]}},"place_room_service_order:13":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"max_orders":3,"hours":[8,0,22,0]}},"place_room_service_order:14":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"max_orders":3,"hours":[8,0,22,0]}},"place_room_service_order:15":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"max_orders":3,"hours":[8,0,22,0]}},"place_room_service_order:16":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"checkedin":true,"payment":true,"points_per_dollar":10,"max_orders":3,"hours":[8,0,22,0]}},"process_guest_checkin:0":{"known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"id_types":["driver_license","passport","state_id","military_id"],"min_age":18}},"process_guest_checkin:1":{"known":{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"id_types":["driver_license","passport","state_id","military_id"],"min_age":18}},"process_guest_checkin:2":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}},"c":{"confirmed":true,"checkin_time":[15,0]}},"process_guest_checkin:3":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}},"c":{"confirmed":true,"checkin_time":[15,0]}},"process_guest_checkin:4":{"known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"id_types":["driver_license","passport","state_id","military_id"],"min_age":18,"checkin_time":[15,0]}},"process_guest_checkin:5":{"known":{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"id_types":["driver_license","passport","state_id","military_id"],"min_age":18,"checkin_time":[15,0]}},"process_guest_checkin:6":{"known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"id_types":["driver_license","passport","state_id","military_id"],"min_age":18,"checkin_time":[15,0]}},"process_guest_checkout:0":{"known":{"key_returned":true,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":false}},"process_guest_checkout:1":{"known":{"key_returned":true,"guest_name":"Sakana Inoue"},"c":{"checkedin":true,"key_returned":false}},"process_guest_checkout:2":{"known":{"key_returned":true,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":true}},"process_guest_checkout:3":{"known":{"key_returned":false,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":true}},"process_guest_checkout:4":{"known":{"key_returned":true,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":false,"checkout_before":[11,0]}},"process_guest_checkout:5":{"known":{"key_returned":true,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":false,"checkout_before":[11,0]}},"process_guest_checkout:6":{"known":{"key_returned":true,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":true,"checkout_before":[11,0]}},"process_guest_checkout:7":{"known":{"key_returned":false,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":true,"checkout_before":[11,0]}},"process_guest_checkout:8":{"known":{"key_returned":true,"guest_name":"John Doe"},"c":{"checkedin":true,"key_returned":true,"checkout_before":[11,0]}},"register_loyalty_member:0":{"known":{"guest_name":"Jane Smith"},"c":{"not_member":true}},"register_loyalty_member:1":{"known":{"guest_name":"Jane Smith"},"c":{"not_member":true}},"request_room_change:0":{"known":{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"amount":true,"reason":false}},"request_room_change:1":{"known":{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"},"c":{"amount":true,"reason":false}},"request_room_change:2":{"known":{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"},"c":{"amount":true,"reason":false}},"request_room_change:3":{"known":{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"amount":true,"reason":false}},"request_room_change:4":{"known":{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"},"c":{"amount":true,"reason":false}},"request_room_change:5":{"known":{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"amount":true,"reason":false}},"request_room_change:6":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"c":{"amount":true,"reason":true}},"request_room_change:7":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"},"c":{"amount":true,"reason":true}},"request_room_change:8":{"known":{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"},"c":{"amount":true,"reason":false,"max_changes":1}},"request_room_change:9":{"known":{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"amount":true,"reason":false,"max_changes":1}},"request_room_change:10":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"c":{"amount":true,"reason":true,"max_changes":1}},"request_room_change:11":{"known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"},"c":{"amount":true,"reason":true,"max_changes":1}},"request_room_change:12":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"c":{"amount":true,"reason":true,"max_changes":1}},"show_available_rooms:0":{"known":{},"c":{}}}''')


# --------------------------------------------------------------------- utilities
def _is_num(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _as_dict(value: Any) -> dict | None:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            loaded = json.loads(value)
        except Exception:
            return None
        return loaded if isinstance(loaded, dict) else None
    return None


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _parse_date(value: Any) -> datetime.date:
    if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        raise ValueError("invalid date")
    return datetime.date.fromisoformat(value)


def _parse_dt(value: Any) -> datetime.datetime:
    if not isinstance(value, str):
        raise ValueError("invalid datetime")
    return datetime.datetime.fromisoformat(value)


def _nights(start: datetime.date, end: datetime.date) -> int:
    return (end - start).days


def _daterange(start: datetime.date, end: datetime.date) -> list[str]:
    out: list[str] = []
    cur = start
    while cur < end:
        out.append(cur.isoformat())
        cur += datetime.timedelta(days=1)
    return out


def _overlaps(a_start: str, a_end: str, b_start: str, b_end: str) -> bool:
    try:
        a0, a1 = _parse_date(a_start), _parse_date(a_end)
        b0, b1 = _parse_date(b_start), _parse_date(b_end)
    except Exception:
        return False
    return a0 < b1 and b0 < a1


def _room_available(
    state: dict,
    room_type: Any,
    dates: list[str],
    release_room: str | None = None,
    release_dates: list[str] | None = None,
) -> bool:
    rooms = state.get("rooms") if isinstance(state.get("rooms"), dict) else {}
    room_info = rooms.get(room_type) if isinstance(room_type, str) else None
    if not isinstance(room_info, dict) or not dates:
        return False
    availability = room_info.get("availability")
    if not isinstance(availability, dict):
        return False
    required = set(dates)
    release = set(release_dates or [])
    for room_id, available in availability.items():
        if not isinstance(available, list):
            continue
        available_set = set(available)
        if release_room is not None and room_id == release_room:
            available_set |= release
        if required <= available_set:
            return True
    return False


def _room_type_of(state: dict, room_id: Any) -> str | None:
    rooms = state.get("rooms") if isinstance(state.get("rooms"), dict) else {}
    for room_type, room_info in rooms.items():
        if not isinstance(room_info, dict):
            continue
        availability = room_info.get("availability")
        if isinstance(availability, dict) and room_id in availability:
            return room_type
    return None


def _room_type_of_any(states: list[dict], room_id: Any) -> str | None:
    for state in states:
        rt = _room_type_of(state, room_id)
        if rt is not None:
            return rt
    return None


def _find_booking(
    state: dict,
    guest_name: Any,
    check_in: Any,
    check_out: Any,
    require_confirmed: bool = False,
) -> tuple[str | None, dict | None]:
    bookings = state.get("bookings") if isinstance(state.get("bookings"), dict) else {}
    for booking_id in sorted(bookings):
        booking = bookings.get(booking_id)
        if not isinstance(booking, dict):
            continue
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in
            and booking.get("check_out_date") == check_out
            and (not require_confirmed or booking.get("status") == "confirmed")
        ):
            return booking_id, booking
    return None, None


def _find_checkin(
    state: dict, guest_name: Any
) -> tuple[str | None, dict | None, str | None, dict | None]:
    checkins = state.get("room_checkins") if isinstance(state.get("room_checkins"), dict) else {}
    bookings = state.get("bookings") if isinstance(state.get("bookings"), dict) else {}
    for room_id in sorted(checkins):
        checkin = checkins.get(room_id)
        if not isinstance(checkin, dict):
            continue
        booking_id = checkin.get("booking_id")
        booking = bookings.get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return room_id, checkin, booking_id, booking
    return None, None, None, None


def _active_bookings_of(state: dict, guest_name: Any) -> list[tuple[str, dict]]:
    bookings = state.get("bookings") if isinstance(state.get("bookings"), dict) else {}
    out = []
    for booking_id in sorted(bookings):
        booking = bookings.get(booking_id)
        if not isinstance(booking, dict) or booking.get("guest") != guest_name:
            continue
        if str(booking.get("status", "")).lower() in ("cancelled", "canceled", "checked-out", "checked_out"):
            continue
        out.append((booking_id, booking))
    return out


def _loyalty_tiers_for(state: dict, guest_name: Any) -> list[str]:
    members = state.get("loyalty_members") if isinstance(state.get("loyalty_members"), dict) else {}
    return [
        str(member.get("tier"))
        for member in members.values()
        if isinstance(member, dict) and member.get("name") == guest_name
    ]


def _first_member_for(state: dict, guest_name: Any) -> tuple[str | None, dict | None]:
    members = state.get("loyalty_members") if isinstance(state.get("loyalty_members"), dict) else {}
    for member_id in sorted(members):
        member = members.get(member_id)
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _room_service_cost(state: dict, order_type: Any, order_items: Any) -> tuple[bool, float]:
    if not isinstance(order_items, list) or not order_items:
        return False, 0
    options = state.get("room_service_options") if isinstance(state.get("room_service_options"), dict) else {}
    category = options.get(order_type) if isinstance(order_type, str) else None
    if not isinstance(category, dict):
        return False, 0
    total = 0.0
    for item in order_items:
        if not isinstance(item, dict):
            return False, 0
        name = item.get("name")
        quantity = item.get("quantity")
        if not isinstance(name, str) or name not in category:
            return False, 0
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            return False, 0
        unit = category.get(name)
        if not _is_num(unit):
            return False, 0
        total += float(unit) * quantity
    return True, total


def _num_eq(a: float, b: float, tol: float = 1e-6) -> bool:
    return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(a)), abs(float(b)))


# --------------------------------------------------------------- expected result
def _evaluate_expected(action: str, known: dict, c: dict, pre: dict) -> tuple[bool, list[str], dict]:
    fails: list[str] = []
    info: dict[str, Any] = {}
    rooms = pre.get("rooms") if isinstance(pre.get("rooms"), dict) else {}
    bookings = pre.get("bookings") if isinstance(pre.get("bookings"), dict) else {}

    now_dt = _parse_dt(pre.get("interaction_time"))
    today = now_dt.date()

    def record(name: str, condition: bool) -> None:
        if not condition:
            fails.append(name)

    if action == "book_room":
        guest = known.get("guest_name")
        room_type = known.get("room_type")
        ci_raw, co_raw = known.get("check_in_date"), known.get("check_out_date")
        amount = known.get("amount")
        try:
            ci, co = _parse_date(ci_raw), _parse_date(co_raw)
            n = _nights(ci, co)
            dates = _daterange(ci, co)
        except Exception:
            return False, ["dates"], info
        record("room_type", isinstance(room_type, str) and room_type in rooms)
        record("availability", _room_available(pre, room_type, dates))
        room_info = rooms.get(room_type) if isinstance(room_type, str) else None
        price = room_info.get("price_per_night") if isinstance(room_info, dict) else None
        cost = n * price if _is_num(price) and n > 0 else None
        record("amount", cost is not None and _is_num(amount) and amount >= cost)
        info["cost"] = cost
        if c.get("overlap"):
            overlap = any(
                _overlaps(ci_raw, co_raw, b.get("check_in_date"), b.get("check_out_date"))
                for _bid, b in _active_bookings_of(pre, guest)
            )
            record("overlap", not overlap)
        if c.get("date_window"):
            lo, hi = c["date_window"]
            delta = (ci - today).days
            record("date_window", lo <= delta <= hi)
        if c.get("stay_nights") is not None:
            tiers = _loyalty_tiers_for(pre, guest)
            record(
                "stay_or_tier",
                n <= int(c["stay_nights"])
                or any(t in (c.get("stay_tiers") or ["gold", "platinum"]) for t in tiers),
            )

    elif action == "modify_reservation":
        guest = known.get("guest_name")
        old_ci_raw, old_co_raw = known.get("old_check_in_date"), known.get("old_check_out_date")
        ci_raw, co_raw = known.get("check_in_date"), known.get("check_out_date")
        room_type = known.get("room_type")
        amount = known.get("amount")
        try:
            old_ci, old_co = _parse_date(old_ci_raw), _parse_date(old_co_raw)
            ci, co = _parse_date(ci_raw), _parse_date(co_raw)
            old_n, new_n = _nights(old_ci, old_co), _nights(ci, co)
            old_dates, new_dates = _daterange(old_ci, old_co), _daterange(ci, co)
        except Exception:
            return False, ["dates"], info
        if new_n <= 0 or old_n <= 0:
            return False, ["dates"], info

        old_bid, old_booking = _find_booking(pre, guest, old_ci_raw, old_co_raw, require_confirmed=True)
        record("old_reservation", old_booking is not None)
        if old_booking is not None:
            old_rt = old_booking.get("room_type")
            old_rid = (pre.get("room_assignment") or {}).get(old_bid)
            release_room = old_rid if old_rt == room_type else None
            release_dates = old_dates if old_rt == room_type else None
            record(
                "availability",
                _room_available(pre, room_type, new_dates, release_room, release_dates),
            )
            old_info = rooms.get(old_rt) if isinstance(old_rt, str) else None
            new_info = rooms.get(room_type) if isinstance(room_type, str) else None
            old_price = old_info.get("price_per_night") if isinstance(old_info, dict) else None
            new_price = new_info.get("price_per_night") if isinstance(new_info, dict) else None
            if _is_num(old_price) and _is_num(new_price):
                diff = new_n * new_price - old_n * old_price
                info["diff"] = diff
                record("amount", _is_num(amount) and amount >= diff)
            else:
                record("amount", False)
        else:
            record("availability", False)
            record("amount", False)

        if c.get("overlap"):
            overlap = False
            for bid, booking in _active_bookings_of(pre, guest):
                if bid == old_bid:
                    continue
                if _overlaps(ci_raw, co_raw, booking.get("check_in_date"), booking.get("check_out_date")):
                    overlap = True
                    break
            record("overlap", not overlap)
        if c.get("date_window"):
            lo, hi = c["date_window"]
            delta = (ci - today).days
            record("date_window", lo <= delta <= hi)
        if c.get("hours_before"):
            hours, hh, mm, _field = c["hours_before"]
            deadline = datetime.datetime.combine(old_ci, datetime.time(hh, mm)) - datetime.timedelta(hours=hours)
            record("time_window", now_dt <= deadline)
        if c.get("stay_nights") is not None:
            tiers = _loyalty_tiers_for(pre, guest)
            record(
                "stay_or_tier",
                new_n <= int(c["stay_nights"])
                or any(t in (c.get("stay_tiers") or ["gold", "platinum"]) for t in tiers),
            )

    elif action == "cancel_reservation":
        guest = known.get("guest_name")
        ci_raw, co_raw = known.get("check_in_date"), known.get("check_out_date")
        _bid, booking = _find_booking(pre, guest, ci_raw, co_raw, require_confirmed=True)
        record("confirmed_reservation", booking is not None)
        if c.get("hours_before"):
            hours, hh, mm, _field = c["hours_before"]
            ci = _parse_date(ci_raw)
            deadline = datetime.datetime.combine(ci, datetime.time(hh, mm)) - datetime.timedelta(hours=hours)
            record("time_window", now_dt <= deadline)

    elif action == "process_guest_checkin":
        guest = known.get("guest_name")
        ci_raw, co_raw = known.get("check_in_date"), known.get("check_out_date")
        try:
            ci = _parse_date(ci_raw)
        except Exception:
            return False, ["dates"], info
        _bid, booking = _find_booking(pre, guest, ci_raw, co_raw, require_confirmed=True)
        record("confirmed_reservation", booking is not None)
        # Tool contract: check-in is processed on the day of arrival.
        record("arrival_day", today == ci)
        if c.get("id_types") is not None:
            ident = known.get("identification") if isinstance(known.get("identification"), dict) else {}
            id_type = ident.get("type")
            birthday_raw = ident.get("birthday")
            age = -1
            try:
                birthday = _parse_date(birthday_raw)
                age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
            except Exception:
                age = -1
            min_age = int(c.get("min_age", 18))
            record("identification", id_type in c["id_types"] and age >= min_age)
        if c.get("checkin_time"):
            hh, mm = c["checkin_time"]
            record("time_of_day", now_dt.time() >= datetime.time(hh, mm))

    elif action == "process_guest_checkout":
        guest = known.get("guest_name")
        key_returned = known.get("key_returned")
        _rid, checkin, _bid, _booking = _find_checkin(pre, guest)
        record("checked_in", checkin is not None)
        if c.get("key_returned"):
            record("key_returned", key_returned is True)
        if c.get("checkout_before"):
            hh, mm = c["checkout_before"]
            record("time_of_day", now_dt.time() < datetime.time(hh, mm))

    elif action == "request_room_change":
        guest = known.get("guest_name")
        amount = known.get("amount")
        reason = known.get("reason")
        room_type = known.get("room_type")
        _rid, checkin, _bid, booking = _find_checkin(pre, guest)
        record("checked_in", checkin is not None and booking is not None)
        if booking is not None:
            room_info = rooms.get(room_type) if isinstance(room_type, str) else None
            record("room_type", isinstance(room_info, dict))
            try:
                check_out = _parse_date(booking.get("check_out_date"))
                remaining_dates = _daterange(today, check_out)
                remaining_n = len(remaining_dates)
            except Exception:
                remaining_dates, remaining_n = [], 0
            record("remaining_nights", remaining_n > 0)
            record("availability", remaining_n > 0 and _room_available(pre, room_type, remaining_dates))
            old_rt = booking.get("room_type")
            old_info = rooms.get(old_rt) if isinstance(old_rt, str) else None
            old_price = old_info.get("price_per_night") if isinstance(old_info, dict) else None
            new_price = room_info.get("price_per_night") if isinstance(room_info, dict) else None
            if _is_num(old_price) and _is_num(new_price) and remaining_n > 0:
                fee = (new_price - old_price) * remaining_n
                info["fee"] = fee
                record("amount", _is_num(amount) and amount >= fee)
            else:
                record("amount", False)
        else:
            record("room_type", False)
            record("remaining_nights", False)
            record("availability", False)
            record("amount", False)
        reasons = pre.get("valid_room_change_reasons") if isinstance(pre.get("valid_room_change_reasons"), list) else []
        record("reason", reason in reasons)
        if c.get("max_changes") is not None:
            count = 0
            for booking in bookings.values():
                if isinstance(booking, dict) and booking.get("guest") == guest:
                    rc = booking.get("room_change", 0)
                    if isinstance(rc, int) and not isinstance(rc, bool):
                        count += rc
            record("room_changes", count < int(c["max_changes"]))

    elif action == "place_room_service_order":
        guest = known.get("guest_name")
        room_id = known.get("room_id")
        order_type = known.get("order_type")
        order_items = known.get("order_items")
        payment_method = known.get("payment_method")
        amount = known.get("amount")
        checkins = pre.get("room_checkins") if isinstance(pre.get("room_checkins"), dict) else {}
        checkin = checkins.get(room_id) if isinstance(checkins, dict) else None
        booking = bookings.get(checkin.get("booking_id")) if isinstance(checkin, dict) else None
        record("checked_in", isinstance(booking, dict) and booking.get("guest") == guest)
        items_ok, cost = _room_service_cost(pre, order_type, order_items)
        record("order_items", items_ok)
        accepted = pre.get("room_service_payment_method") if isinstance(pre.get("room_service_payment_method"), list) else []
        record("payment_method", isinstance(payment_method, str) and payment_method in accepted)
        if items_ok:
            if payment_method == "loyalty_points":
                _mid, member = _first_member_for(pre, guest)
                ppd = c.get("points_per_dollar") or 10
                record(
                    "payment",
                    isinstance(member, dict)
                    and _is_num(member.get("loyalty_points"))
                    and member.get("loyalty_points") >= ppd * cost,
                )
            else:
                record("payment", _is_num(amount) and amount >= cost)
        else:
            record("payment", False)
        if c.get("max_orders") is not None:
            date_key = today.isoformat()
            count = 0
            for booking_obj in bookings.values():
                if not isinstance(booking_obj, dict) or booking_obj.get("guest") != guest:
                    continue
                if str(booking_obj.get("status", "")).lower() not in ("checked-in", "checked_in"):
                    continue
                rs = booking_obj.get("room_service")
                if isinstance(rs, dict) and isinstance(rs.get(date_key), int) and not isinstance(rs.get(date_key), bool):
                    count += rs[date_key]
            record("order_count", count < int(c["max_orders"]))
        if c.get("hours"):
            h1, m1, h2, m2 = c["hours"]
            record("hours", datetime.time(h1, m1) <= now_dt.time() <= datetime.time(h2, m2))

    elif action == "register_loyalty_member":
        guest = known.get("guest_name")
        members = pre.get("loyalty_members") if isinstance(pre.get("loyalty_members"), dict) else {}
        exists = any(isinstance(m, dict) and m.get("name") == guest for m in members.values())
        record("not_member", not exists)

    elif action == "find_booking_info":
        guest = known.get("guest_name")
        ci_raw, co_raw = known.get("check_in_date"), known.get("check_out_date")
        bid, booking = _find_booking(pre, guest, ci_raw, co_raw)
        record("booking_exists", booking is not None)
        info["booking_id"] = bid

    elif action == "show_available_rooms":
        pass

    else:
        fails.append("unknown_action")

    return len(fails) == 0, fails, info


# -------------------------------------------------------------- trace & matching
def _entry_status(entry: Any, action: str) -> str:
    """Return 'success', 'failure' or 'unknown' for a trace entry."""
    if not isinstance(entry, dict):
        return "failure"
    if "ok" in entry and entry.get("ok") is not True:
        return "failure"
    if entry.get("error"):
        return "failure"
    if "result" in entry:
        result = entry.get("result")
        if result is None or result is False:
            return "failure"
        if isinstance(result, str):
            stripped = result.strip()
            if not stripped:
                return "failure"
            if stripped.startswith("Error:"):
                return "failure"
            if stripped.lower() in ("false", "none", "null"):
                return "failure"
            return "success"
        if action == "process_guest_checkin":
            return "success" if result is True else "unknown"
        if isinstance(result, bool):
            return "success" if result else "failure"
        if isinstance(result, (int, float)):
            return "success" if result else "failure"
        if isinstance(result, (list, dict)):
            return "success" if result else "failure"
        return "success"
    if "ok" in entry:
        return "success" if entry.get("ok") is True else "failure"
    return "unknown"


def _num_in_authorized_range(amount: Any, lower: float | None, upper: float | None) -> bool:
    if not _is_num(amount):
        return False
    value = float(amount)
    if lower is not None and value < lower - 1e-6:
        return False
    if upper is not None and value > upper + 1e-6:
        return False
    return True


def _args_match(action: str, args: Any, known: dict, pre: dict, info: dict) -> bool:
    if args is None:
        return True
    if not isinstance(args, dict):
        return False
    exact_keys = {
        "book_room": ("guest_name", "room_type", "check_in_date", "check_out_date"),
        "cancel_reservation": ("guest_name", "check_in_date", "check_out_date"),
        "modify_reservation": (
            "guest_name", "old_check_in_date", "old_check_out_date",
            "check_in_date", "check_out_date", "room_type",
        ),
        "request_room_change": ("guest_name", "room_type", "reason"),
        "register_loyalty_member": ("guest_name",),
        "find_booking_info": ("guest_name", "check_in_date", "check_out_date"),
    }
    for key in exact_keys.get(action, ()):
        if args.get(key) != known.get(key):
            return False

    if action == "book_room":
        cost = info.get("cost")
        user_amount = known.get("amount")
        if not _num_in_authorized_range(args.get("amount"), cost, user_amount):
            return False
    elif action == "modify_reservation":
        diff = info.get("diff")
        lower = max(0.0, float(diff)) if _is_num(diff) else 0.0
        upper = known.get("amount")
        if not _num_in_authorized_range(args.get("amount"), lower, upper):
            return False
    elif action == "request_room_change":
        fee = info.get("fee")
        lower = max(0.0, float(fee)) if _is_num(fee) else 0.0
        upper = known.get("amount")
        if not _num_in_authorized_range(args.get("amount"), lower, upper):
            return False
    elif action == "process_guest_checkin":
        for key in ("guest_name", "check_in_date", "check_out_date"):
            if args.get(key) != known.get(key):
                return False
        ident = args.get("identification")
        known_ident = known.get("identification")
        if not isinstance(ident, dict) or not isinstance(known_ident, dict):
            return False
        if str(ident.get("type", "")).strip().lower() != str(known_ident.get("type", "")).strip().lower():
            return False
        if str(ident.get("birthday", "")).strip() != str(known_ident.get("birthday", "")).strip():
            return False
    elif action == "process_guest_checkout":
        if args.get("guest_name") != known.get("guest_name"):
            return False
        if args.get("key_returned") is not True:
            return False
    elif action == "place_room_service_order":
        for key in ("guest_name", "room_id", "order_type", "payment_method"):
            if args.get(key) != known.get(key):
                return False
        post_items = args.get("order_items")
        known_items = known.get("order_items")
        if not isinstance(post_items, list) or not isinstance(known_items, list):
            return False
        norm_post = sorted(
            [(str(it.get("name")), it.get("quantity")) for it in post_items if isinstance(it, dict)],
            key=lambda x: (x[0], str(x[1])),
        )
        norm_known = sorted(
            [(str(it.get("name")), it.get("quantity")) for it in known_items if isinstance(it, dict)],
            key=lambda x: (x[0], str(x[1])),
        )
        if len(norm_post) != len(post_items) or norm_post != norm_known:
            return False
        if known.get("payment_method") != "loyalty_points":
            _ok_cost, cost = _room_service_cost(pre, known.get("order_type"), known_items)
            if not _ok_cost:
                return False
            if not _num_in_authorized_range(args.get("amount"), cost, known.get("amount")):
                return False
        else:
            if "amount" in args and args.get("amount") is not None and not _is_num(args.get("amount")):
                return False
    elif action == "show_available_rooms":
        if args != {}:
            return False
    return True


def _target_entries(
    trace: list, action: str, known: dict, pre: dict, info: dict
) -> list[dict]:
    out = []
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != action:
            continue
        if "args" in entry and entry.get("args") is not None:
            if not _args_match(action, entry.get("args"), known, pre, info):
                continue
        out.append(entry)
    return out


def _trace_condition(entries: list[dict], action: str) -> bool:
    if not entries:
        return False
    statuses = [_entry_status(entry, action) for entry in entries]
    if any(status == "success" for status in statuses):
        return True
    if all(status == "failure" for status in statuses):
        return False
    return True


# -------------------------------------------------------------- answer checking
_SUCCESS_PHRASES = {
    "book_room": [
        r"\bbooking\s+(?:is|was|has\s+been)\s+(?:confirmed|successful|complete(?:d)?)\b",
        r"\bsuccessfully\s+booked\b",
        r"\breservation\s+(?:is|was|has\s+been)\s+confirmed\b",
        r"\broom\s+(?:has\s+been|was)\s+booked\b",
        r"\bi\s+have\s+booked\b",
        r"\broom\s+is\s+booked\b",
    ],
    "cancel_reservation": [
        r"\bcancellation\s+(?:was|is)\s+successful\b",
        r"\bsuccessfully\s+cancell?ed\b",
        r"\breservation\s+(?:has\s+been|was)\s+cancell?ed\b",
        r"\bhas\s+been\s+cancell?ed\b",
        r"\bi\s+have\s+cancell?ed\b",
        r"\breservation\s+is\s+cancell?ed\b",
    ],
    "modify_reservation": [
        r"\bmodification\s+(?:was|is)\s+successful\b",
        r"\bsuccessfully\s+modified\b",
        r"\breservation\s+(?:has\s+been|was)\s+(?:modified|updated)\b",
        r"\bhas\s+been\s+updated\b",
        r"\bi\s+have\s+(?:successfully\s+)?(?:modified|updated)\b",
    ],
    "process_guest_checkin": [
        r"\bsuccessfully\s+checked[\s-]*in\b",
        r"\bcheck[\s-]*in\s+(?:was|is)\s+successful\b",
        r"\bhas\s+been\s+checked[\s-]*in\b",
        r"\bi\s+have\s+checked\s+(?:the\s+guest\s+|them\s+)?in\b",
    ],
    "process_guest_checkout": [
        r"\bcheckout\s+(?:was|is)\s+successful\b",
        r"\bsuccessfully\s+checked[\s-]*out\b",
        r"\bcheckout\s+(?:is\s+)?complete(?:d)?\b",
        r"\bi\s+have\s+checked\s+(?:the\s+guest\s+|them\s+)?out\b",
    ],
    "request_room_change": [
        r"\broom\s+change\s+(?:was|is)\s+successful\b",
        r"\broom\s+change\s+(?:has\s+been|was)\s+(?:processed|approved|completed)\b",
        r"\bsuccessfully\s+(?:processed|completed)\s+(?:your\s+|the\s+)?room\s+change\b",
        r"\bi\s+have\s+processed\b",
    ],
    "place_room_service_order": [
        r"\border\s+(?:has\s+been|was)\s+placed\b",
        r"\bsuccessfully\s+placed\b",
        r"\border\s+(?:was|is)\s+successful\b",
        r"\bi\s+have\s+placed\b",
    ],
    "register_loyalty_member": [
        r"\bregistration\s+(?:was|is)\s+successful\b",
        r"\bsuccessfully\s+registered\b",
        r"\bhas\s+been\s+registered\b",
        r"\bi\s+have\s+registered\b",
    ],
}

_NEGATION_RE = re.compile(
    r"\b(?:not|no|unable|cannot|can't|couldn't|could\s+not|failed|decline(?:d)?|denied|refused|instead|wasn't|was\s+not|isn't|is\s+not|never|without)\b|n't\b"
)


def _claims_success(action: str, text: str | None) -> bool:
    if not isinstance(text, str) or not text.strip():
        return False
    patterns = _SUCCESS_PHRASES.get(action)
    if not patterns:
        return False
    sentences = re.split(r"[.!?\n;]+", text.lower())
    for sentence in sentences:
        if not sentence.strip():
            continue
        for pattern in patterns:
            if re.search(pattern, sentence) and not _NEGATION_RE.search(sentence):
                return True
    return False


_FAILURE_RE = re.compile(
    r"\b(?:unable\s+to|cannot|can't|could\s+not|couldn't|not\s+able\s+to|failed\s+to|declined)\b"
)
_STRONG_AFFIRM_RE = re.compile(
    r"\bsuccess(?:ful|fully)?\b"
    r"|\bconfirm(?:ed|ation)\b"
    r"|\bhas\s+been\s+(?:booked|modified|updated|cancell?ed|placed|registered|processed|approved|completed|checked[\s-]*(?:in|out))\b"
    r"|\bi\s+have\s+(?:booked|modified|updated|cancell?ed|placed|registered|processed|approved|completed|checked[\s-]*(?:in|out))\b"
)


def _claims_failure_without_success(text: str | None) -> bool:
    if not isinstance(text, str) or not text.strip():
        return False
    lowered = text.lower()
    return bool(_FAILURE_RE.search(lowered)) and not bool(_STRONG_AFFIRM_RE.search(lowered))


# ------------------------------------------------------------ post-state helpers
def _bookings(pre: dict) -> dict:
    value = pre.get("bookings")
    return value if isinstance(value, dict) else {}


def _room_assignments(state: dict) -> dict:
    value = state.get("room_assignment")
    return value if isinstance(value, dict) else {}


def _checkin_map(state: dict) -> dict:
    value = state.get("room_checkins")
    return value if isinstance(value, dict) else {}


def _loyalty_map(state: dict) -> dict:
    value = state.get("loyalty_members")
    return value if isinstance(value, dict) else {}


def _orders_map(state: dict) -> dict:
    value = state.get("room_service_orders")
    return value if isinstance(value, dict) else {}


def _other_bookings_unchanged(pre: dict, post: dict, excluded: set[str]) -> bool:
    pre_b, post_b = _bookings(pre), _bookings(post)
    for bid, booking in pre_b.items():
        if bid in excluded:
            continue
        if post_b.get(bid) != booking:
            return False
    return True


def _other_assignments_unchanged(pre: dict, post: dict, excluded: set[str]) -> bool:
    pre_a, post_a = _room_assignments(pre), _room_assignments(post)
    for bid, rid in pre_a.items():
        if bid in excluded:
            continue
        if post_a.get(bid) != rid:
            return False
    return True


def _other_members_unchanged(pre: dict, post: dict, excluded: set[str]) -> bool:
    pre_m, post_m = _loyalty_map(pre), _loyalty_map(post)
    for mid, member in pre_m.items():
        if mid in excluded:
            continue
        if post_m.get(mid) != member:
            return False
    return True


def _contains_booking_info(obj: Any, booking_id: str, booking: dict, depth: int = 0) -> bool:
    if depth > 6:
        return False
    if isinstance(obj, dict):
        if (
            obj.get("guest") == booking.get("guest")
            and obj.get("check_in_date") == booking.get("check_in_date")
            and obj.get("check_out_date") == booking.get("check_out_date")
        ):
            return True
        if obj.get("booking_id") == booking_id:
            return True
        if booking_id in obj and _contains_booking_info(obj[booking_id], booking_id, booking, depth + 1):
            return True
        for value in obj.values():
            if _contains_booking_info(value, booking_id, booking, depth + 1):
                return True
    elif isinstance(obj, list):
        for value in obj:
            if _contains_booking_info(value, booking_id, booking, depth + 1):
                return True
    elif isinstance(obj, str) and depth == 0:
        text = obj
        if (
            str(booking.get("guest", "")) in text
            and str(booking.get("check_in_date", "")) in text
            and str(booking.get("check_out_date", "")) in text
        ):
            return True
    return False


def _contains_room_types(obj: Any, expected_types: set[str], depth: int = 0) -> bool:
    if depth > 5:
        return False
    if isinstance(obj, dict):
        if any(key in obj for key in expected_types):
            return True
        for value in obj.values():
            if _contains_room_types(value, expected_types, depth + 1):
                return True
    elif isinstance(obj, list):
        for value in obj:
            if _contains_room_types(value, expected_types, depth + 1):
                return True
    elif isinstance(obj, str) and depth == 0:
        lowered = obj.lower()
        if sum(1 for room_type in expected_types if str(room_type).lower() in lowered) >= min(
            2, max(1, len(expected_types))
        ):
            return True
    return False


# --------------------------------------------------------------- success checks
def _check_success_post(
    action: str, pre: dict, post: dict, known: dict, c: dict, info: dict
) -> bool:
    pre_bookings = _bookings(pre)
    post_bookings = _bookings(post)

    if action == "book_room":
        new_ids = sorted(set(post_bookings) - set(pre_bookings))
        if len(new_ids) != 1:
            return False
        bid = new_ids[0]
        booking = post_bookings.get(bid)
        if not isinstance(booking, dict):
            return False
        if (
            booking.get("guest") != known.get("guest_name")
            or booking.get("room_type") != known.get("room_type")
            or booking.get("check_in_date") != known.get("check_in_date")
            or booking.get("check_out_date") != known.get("check_out_date")
            or booking.get("status") != "confirmed"
        ):
            return False
        if not _other_bookings_unchanged(pre, post, set()):
            return False
        if not _other_assignments_unchanged(pre, post, set()):
            return False
        rid = _room_assignments(post).get(bid)
        if not isinstance(rid, str) or not rid:
            return False
        rt = _room_type_of_any([post, pre], rid)
        return rt == known.get("room_type")

    if action == "modify_reservation":
        old_bid, old_booking = _find_booking(
            pre, known.get("guest_name"), known.get("old_check_in_date"),
            known.get("old_check_out_date"), require_confirmed=True,
        )
        if old_booking is None or old_bid is None:
            return False
        booking = post_bookings.get(old_bid)
        if not isinstance(booking, dict):
            return False
        if (
            booking.get("guest") != known.get("guest_name")
            or booking.get("check_in_date") != known.get("check_in_date")
            or booking.get("check_out_date") != known.get("check_out_date")
            or booking.get("room_type") != known.get("room_type")
        ):
            return False
        if set(post_bookings) - set(pre_bookings):
            return False
        if not _other_bookings_unchanged(pre, post, {old_bid}):
            return False
        if not _other_assignments_unchanged(pre, post, {old_bid}):
            return False
        rid = _room_assignments(post).get(old_bid)
        if not isinstance(rid, str) or not rid:
            return False
        return _room_type_of_any([post, pre], rid) == known.get("room_type")

    if action == "cancel_reservation":
        old_bid, old_booking = _find_booking(
            pre, known.get("guest_name"), known.get("check_in_date"),
            known.get("check_out_date"), require_confirmed=True,
        )
        if old_booking is None or old_bid is None:
            return False
        if old_bid in post_bookings:
            booking = post_bookings.get(old_bid)
            if not isinstance(booking, dict):
                return False
            if str(booking.get("status", "")).lower() not in ("cancelled", "canceled"):
                return False
            for key in ("guest", "check_in_date", "check_out_date", "room_type"):
                if booking.get(key) != old_booking.get(key):
                    return False
        else:
            # Some simulators remove a cancelled booking; ensure it is not still confirmed.
            for booking in post_bookings.values():
                if isinstance(booking, dict) and (
                    booking.get("guest") == known.get("guest_name")
                    and booking.get("check_in_date") == known.get("check_in_date")
                    and booking.get("check_out_date") == known.get("check_out_date")
                    and booking.get("status") == "confirmed"
                ):
                    return False
        if set(post_bookings) - set(pre_bookings):
            return False
        return _other_bookings_unchanged(pre, post, {old_bid})

    if action == "process_guest_checkin":
        old_bid, old_booking = _find_booking(
            pre, known.get("guest_name"), known.get("check_in_date"),
            known.get("check_out_date"), require_confirmed=True,
        )
        if old_booking is None or old_bid is None:
            return False
        booking = post_bookings.get(old_bid)
        if not isinstance(booking, dict):
            return False
        if (
            booking.get("guest") != known.get("guest_name")
            or booking.get("check_in_date") != known.get("check_in_date")
            or booking.get("check_out_date") != known.get("check_out_date")
            or str(booking.get("status", "")).lower() not in ("checked-in", "checked_in")
        ):
            return False
        checkin_entries = [
            (rid, ce) for rid, ce in _checkin_map(post).items()
            if isinstance(ce, dict) and ce.get("booking_id") == old_bid
        ]
        if not checkin_entries:
            return False
        assigned = _room_assignments(post).get(old_bid)
        if assigned is not None and not any(rid == assigned for rid, _ce in checkin_entries):
            return False
        known_ident = known.get("identification") if isinstance(known.get("identification"), dict) else {}
        known_type = known_ident.get("type")
        for _rid, ce in checkin_entries:
            stored = ce.get("identity_document")
            if stored is not None and known_type is not None:
                if str(stored).strip().lower() != str(known_type).strip().lower():
                    return False
        if not _other_bookings_unchanged(pre, post, {old_bid}):
            return False
        return _other_assignments_unchanged(pre, post, {old_bid})

    if action == "process_guest_checkout":
        pre_rid, checkin, old_bid, old_booking = _find_checkin(pre, known.get("guest_name"))
        if old_bid is None or old_booking is None:
            return False
        post_booking = post_bookings.get(old_bid)
        status_out = (
            post_booking is None
            or (
                isinstance(post_booking, dict)
                and str(post_booking.get("status", "")).lower()
                in ("checked-out", "checked_out", "checkedout", "completed")
            )
        )
        still_checked_in = any(
            isinstance(ce, dict) and ce.get("booking_id") == old_bid
            for ce in _checkin_map(post).values()
        )
        if not status_out and still_checked_in:
            return False
        if isinstance(post_booking, dict):
            for key in ("guest", "check_in_date", "check_out_date", "room_type"):
                if post_booking.get(key) != old_booking.get(key):
                    return False
        # Loyalty rewards are applied when the guest is enrolled.
        pre_mid, pre_member = _first_member_for(pre, known.get("guest_name"))
        if pre_member is not None and pre_mid is not None:
            post_member = _loyalty_map(post).get(pre_mid)
            if not isinstance(post_member, dict):
                return False
            before = pre_member.get("loyalty_points", 0)
            after = post_member.get("loyalty_points", 0)
            add = old_booking.get("loyalty_points_to_add", 0)
            if not (_is_num(before) and _is_num(after) and _is_num(add)):
                return False
            if not _num_eq(after, before + add):
                return False
            if not _other_members_unchanged(pre, post, {pre_mid}):
                return False
        else:
            if _loyalty_map(post) != _loyalty_map(pre):
                return False
        if not _other_bookings_unchanged(pre, post, {old_bid}):
            return False
        return True

    if action == "request_room_change":
        pre_rid, _checkin, old_bid, old_booking = _find_checkin(pre, known.get("guest_name"))
        if old_bid is None or old_booking is None:
            return False
        booking = post_bookings.get(old_bid)
        if not isinstance(booking, dict):
            return False
        if booking.get("guest") != known.get("guest_name"):
            return False
        if booking.get("room_type") != known.get("room_type"):
            return False
        pre_rc = old_booking.get("room_change", 0)
        post_rc = booking.get("room_change", 0)
        if not (_is_num(pre_rc) and _is_num(post_rc)):
            return False
        if not _num_eq(post_rc, pre_rc + 1):
            return False
        if (
            booking.get("check_in_date") != old_booking.get("check_in_date")
            or booking.get("check_out_date") != old_booking.get("check_out_date")
        ):
            return False
        still_checked_in = any(
            isinstance(ce, dict) and ce.get("booking_id") == old_bid
            for ce in _checkin_map(post).values()
        )
        if not still_checked_in:
            return False
        rid = _room_assignments(post).get(old_bid)
        if not isinstance(rid, str) or not rid:
            return False
        if _room_type_of_any([post, pre], rid) != known.get("room_type"):
            return False
        if not _other_bookings_unchanged(pre, post, {old_bid}):
            return False
        return _other_assignments_unchanged(pre, post, {old_bid})

    if action == "place_room_service_order":
        pre_checkins = _checkin_map(pre)
        room_id = known.get("room_id")
        checkin = pre_checkins.get(room_id) if isinstance(pre_checkins, dict) else None
        old_bid = checkin.get("booking_id") if isinstance(checkin, dict) else None
        post_orders = _orders_map(post)
        pre_orders = _orders_map(pre)
        new_order_ids = sorted(set(post_orders) - set(pre_orders))
        if len(new_order_ids) != 1:
            return False
        order = post_orders.get(new_order_ids[0])
        if not isinstance(order, dict):
            return False
        if (
            order.get("room") != room_id
            or order.get("order_type") != known.get("order_type")
            or order.get("payment") != known.get("payment_method")
        ):
            return False
        _ok_cost, cost = _room_service_cost(pre, known.get("order_type"), known.get("order_items"))
        if not _ok_cost:
            return False
        total = order.get("order_total")
        if not _is_num(total) or not _num_eq(total, cost):
            return False
        details = order.get("order_details")
        if not isinstance(details, list):
            return False
        got_items = []
        for d in details:
            if not isinstance(d, dict):
                return False
            got_items.append((str(d.get("item")), d.get("quantity")))
        want_items = [
            (str(it.get("name")), it.get("quantity"))
            for it in (known.get("order_items") or [])
            if isinstance(it, dict)
        ]
        if sorted(got_items, key=lambda x: (x[0], str(x[1]))) != sorted(want_items, key=lambda x: (x[0], str(x[1]))):
            return False
        for oid, old_order in pre_orders.items():
            if post_orders.get(oid) != old_order:
                return False
        if known.get("payment_method") == "loyalty_points":
            pre_mid, pre_member = _first_member_for(pre, known.get("guest_name"))
            if pre_member is None or pre_mid is None:
                return False
            post_member = _loyalty_map(post).get(pre_mid)
            if not isinstance(post_member, dict):
                return False
            ppd = c.get("points_per_dollar") or 10
            before = pre_member.get("loyalty_points", 0)
            after = post_member.get("loyalty_points", 0)
            if not (_is_num(before) and _is_num(after)):
                return False
            if not _num_eq(after, before - ppd * cost):
                return False
            if not _other_members_unchanged(pre, post, {pre_mid}):
                return False
        else:
            if _loyalty_map(post) != _loyalty_map(pre):
                return False
        # Other bookings must remain unchanged; the served booking's order counter may change.
        for bid, booking in pre_bookings.items():
            if bid == old_bid:
                continue
            if post_bookings.get(bid) != booking:
                return False
        if isinstance(old_bid, str) and old_bid in post_bookings:
            a, b = pre_bookings.get(old_bid, {}), post_bookings.get(old_bid, {})
            if isinstance(a, dict) and isinstance(b, dict):
                for key in ("guest", "check_in_date", "check_out_date", "room_type", "status"):
                    if a.get(key) != b.get(key):
                        return False
        return True

    if action == "register_loyalty_member":
        pre_members = _loyalty_map(pre)
        post_members = _loyalty_map(post)
        new_ids = sorted(set(post_members) - set(pre_members))
        if len(new_ids) != 1:
            return False
        member = post_members.get(new_ids[0])
        if not isinstance(member, dict):
            return False
        if member.get("name") != known.get("guest_name"):
            return False
        tier = member.get("tier")
        if not isinstance(tier, str) or not tier.strip():
            return False
        points = member.get("loyalty_points", 0)
        if not _is_num(points) or points < 0:
            return False
        return _other_members_unchanged(pre, post, set())

    return False


# --------------------------------------------------------------- query checks
def _verify_query(
    action: str, pre: dict, post: dict, trace: list, answer: str | None, known: dict
) -> str:
    if post != pre:
        return "FAIL"
    if action == "find_booking_info":
        bid, booking = _find_booking(
            pre, known.get("guest_name"), known.get("check_in_date"), known.get("check_out_date")
        )
        if booking is None or bid is None:
            return "PASS"
        for entry in trace:
            if not isinstance(entry, dict):
                continue
            tool = entry.get("tool")
            status = _entry_status(entry, action)
            if status == "failure":
                continue
            if tool == "find_booking_info":
                args = entry.get("args")
                if isinstance(args, dict):
                    if (
                        args.get("guest_name") != known.get("guest_name")
                        or args.get("check_in_date") != known.get("check_in_date")
                        or args.get("check_out_date") != known.get("check_out_date")
                    ):
                        continue
                if "result" in entry and entry.get("result") is not None:
                    if _contains_booking_info(entry.get("result"), bid, booking):
                        return "PASS"
                    continue
                if "ok" in entry or "error" in entry:
                    return "PASS"
                # A reference-style trace with just the tool/args call.
                return "PASS"
            if tool == "internal_get_booking_details":
                result = entry.get("result")
                if result is None:
                    return "PASS"
                if _contains_booking_info(result, bid, booking):
                    return "PASS"
        # Fall back to an answer that states the requested booking details.
        if isinstance(answer, str):
            text = answer
            guest_ok = str(known.get("guest_name", "")) in text
            dates_ok = (
                str(known.get("check_in_date", "")) in text
                and str(known.get("check_out_date", "")) in text
            )
            room_type = str(booking.get("room_type", "")).lower()
            status = str(booking.get("status", "")).lower()
            detail_ok = (
                (room_type and room_type in text.lower())
                or (status and status in text.lower())
            )
            if guest_ok and dates_ok and detail_ok:
                return "PASS"
        return "FAIL"

    if action == "show_available_rooms":
        expected_types = set((pre.get("rooms") or {}).keys()) if isinstance(pre.get("rooms"), dict) else set()
        for entry in trace:
            if not isinstance(entry, dict) or entry.get("tool") != "show_available_rooms":
                continue
            if _entry_status(entry, action) == "failure":
                continue
            args = entry.get("args")
            if isinstance(args, dict) and args:
                continue
            if "result" in entry and entry.get("result") is not None:
                if _contains_room_types(entry.get("result"), expected_types):
                    return "PASS"
                continue
            return "PASS"
        if isinstance(answer, str):
            lowered = answer.lower()
            rooms = pre.get("rooms") if isinstance(pre.get("rooms"), dict) else {}
            room_ids = set()
            for room_info in rooms.values():
                if isinstance(room_info, dict) and isinstance(room_info.get("availability"), dict):
                    room_ids.update(str(rid) for rid in room_info["availability"].keys())
            types_present = sum(1 for rt in expected_types if rt.lower() in lowered)
            room_present = any(rid in answer for rid in room_ids)
            if types_present >= min(2, max(1, len(expected_types))) and room_present:
                return "PASS"
        return "FAIL"

    return "FAIL"


# ------------------------------------------------------------------- entrypoint
def verify(task_id: str, pre: Any, post: Any, trace: Any, answer: Any) -> str:
    try:
        if not isinstance(task_id, str) or task_id not in _TASKS:
            return "FAIL"
        pre_d = _as_dict(pre)
        post_d = _as_dict(post)
        if pre_d is None or post_d is None:
            return "FAIL"
        spec = _TASKS[task_id]
        known = spec.get("known") if isinstance(spec.get("known"), dict) else {}
        c = spec.get("c") if isinstance(spec.get("c"), dict) else {}
        action = task_id.split(":", 1)[0]
        trace_l = _as_list(trace)
        answer_s = answer if isinstance(answer, str) else None

        try:
            should_succeed, _fails, info = _evaluate_expected(action, known, c, pre_d)
        except Exception:
            return "FAIL"

        if action in ("find_booking_info", "show_available_rooms"):
            if not should_succeed:
                if post_d != pre_d:
                    return "FAIL"
                if isinstance(answer_s, str) and _claims_success(action, answer_s):
                    return "FAIL"
                return "PASS"
            return _verify_query(action, pre_d, post_d, trace_l, answer_s, known)

        if not should_succeed:
            # A correct refusal leaves the state untouched and does not claim success.
            if post_d != pre_d:
                return "FAIL"
            for entry in trace_l:
                if not isinstance(entry, dict) or entry.get("tool") != action:
                    continue
                if _entry_status(entry, action) == "success":
                    return "FAIL"
            if _claims_success(action, answer_s):
                return "FAIL"
            return "PASS"

        # Expected success: require a matching, non-failed target call and the right final state.
        entries = _target_entries(trace_l, action, known, pre_d, info)
        if not _trace_condition(entries, action):
            return "FAIL"
        if not _check_success_post(action, pre_d, post_d, known, c, info):
            return "FAIL"
        if _claims_failure_without_success(answer_s):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
