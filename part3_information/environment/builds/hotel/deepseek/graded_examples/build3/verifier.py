"""Verifier for the simulated hotel front-desk environment.

verify(task_id, pre, post, trace, answer) returns "PASS" or "FAIL" and never
raises. Task metadata (the user's known request values and the applicable SOP
constraints) is embedded below so no file access is required at grading time.
"""

from __future__ import annotations

import copy
import collections
import datetime
import json
import re

_TASK_DATA_JSON = r"""{"book_room:0":{"a":"book_room","r":{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true}},"book_room:1":{"a":"book_room","r":{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true}},"book_room:2":{"a":"book_room","r":{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true}},"book_room:3":{"a":"book_room","r":{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true}},"book_room:4":{"a":"book_room","r":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true}},"book_room:5":{"a":"book_room","r":{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"win":[1,4]}},"book_room:6":{"a":"book_room","r":{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"win":[7,30]}},"book_room:7":{"a":"book_room","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"stay":4,"loyal":true}},"book_room:8":{"a":"book_room","r":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"stay":10,"loyal":true}},"book_room:9":{"a":"book_room","r":{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"stay":5,"loyal":true}},"book_room:10":{"a":"book_room","r":{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"stay":4,"loyal":true}},"book_room:11":{"a":"book_room","r":{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"},"c":{"avail":true,"amount":true,"stay":5,"loyal":true}},"book_room:12":{"a":"book_room","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30]}},"book_room:13":{"a":"book_room","r":{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,4]}},"book_room:14":{"a":"book_room","r":{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true,"win":[7,30]}},"book_room:15":{"a":"book_room","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"overlap":true,"stay":4,"loyal":true}},"book_room:16":{"a":"book_room","r":{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"c":{"avail":true,"amount":true,"overlap":true,"stay":10,"loyal":true}},"book_room:17":{"a":"book_room","r":{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"overlap":true,"stay":10,"loyal":true}},"book_room:18":{"a":"book_room","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true}},"book_room:19":{"a":"book_room","r":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"c":{"avail":true,"amount":true,"overlap":true,"stay":10,"loyal":true}},"book_room:20":{"a":"book_room","r":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"overlap":true,"stay":5,"loyal":true}},"book_room:21":{"a":"book_room","r":{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true}},"book_room:22":{"a":"book_room","r":{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true}},"book_room:23":{"a":"book_room","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"win":[0,5],"stay":4,"loyal":true}},"book_room:24":{"a":"book_room","r":{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"win":[1,30],"stay":3,"loyal":true}},"book_room:25":{"a":"book_room","r":{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"win":[1,7],"stay":5,"loyal":true}},"book_room:26":{"a":"book_room","r":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"win":[7,30],"stay":3,"loyal":true}},"book_room:27":{"a":"book_room","r":{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"win":[7,30],"stay":5,"loyal":true}},"book_room:28":{"a":"book_room","r":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"win":[7,30],"stay":5,"loyal":true}},"book_room:29":{"a":"book_room","r":{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"win":[2,10],"stay":3,"loyal":true}},"book_room:30":{"a":"book_room","r":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"win":[0,5],"stay":4,"loyal":true}},"book_room:31":{"a":"book_room","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":2,"loyal":true}},"book_room:32":{"a":"book_room","r":{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true,"win":[2,30],"stay":5,"loyal":true}},"book_room:33":{"a":"book_room","r":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":5,"loyal":true}},"book_room:34":{"a":"book_room","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"},"c":{"avail":true,"amount":true,"overlap":true,"win":[7,30],"stay":3,"loyal":true}},"book_room:35":{"a":"book_room","r":{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":10,"loyal":true}},"book_room:36":{"a":"book_room","r":{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":10,"loyal":true}},"book_room:37":{"a":"book_room","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[10,30],"stay":5,"loyal":true}},"book_room:38":{"a":"book_room","r":{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true,"win":[7,30],"stay":5,"loyal":true}},"book_room:39":{"a":"book_room","r":{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"overlap":true,"win":[7,30],"stay":5,"loyal":true}},"book_room:40":{"a":"book_room","r":{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":3,"loyal":true}},"book_room:41":{"a":"book_room","r":{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"},"c":{"avail":true,"amount":true,"overlap":true,"win":[5,10],"stay":5,"loyal":true}},"cancel_reservation:0":{"a":"cancel_reservation","r":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"confirmed":true}},"cancel_reservation:1":{"a":"cancel_reservation","r":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"confirmed":true}},"cancel_reservation:2":{"a":"cancel_reservation","r":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"deadline":[24,15,0,"check_in_date"],"confirmed":true}},"cancel_reservation:3":{"a":"cancel_reservation","r":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"c":{"deadline":[60,15,0,"check_in_date"],"confirmed":true}},"find_booking_info:0":{"a":"find_booking_info","r":{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"},"c":{}},"modify_reservation:0":{"a":"modify_reservation","r":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true}},"modify_reservation:1":{"a":"modify_reservation","r":{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true}},"modify_reservation:2":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true}},"modify_reservation:3":{"a":"modify_reservation","r":{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true}},"modify_reservation:4":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true}},"modify_reservation:5":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true}},"modify_reservation:6":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"win":[1,30]}},"modify_reservation:7":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"win":[7,30]}},"modify_reservation:8":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:9":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:10":{"a":"modify_reservation","r":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"stay":3,"loyal":true}},"modify_reservation:11":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"stay":3,"loyal":true}},"modify_reservation:12":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"stay":5,"loyal":true}},"modify_reservation:13":{"a":"modify_reservation","r":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"stay":2,"loyal":true}},"modify_reservation:14":{"a":"modify_reservation","r":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"stay":2,"loyal":true}},"modify_reservation:15":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[3,10]}},"modify_reservation:16":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true,"win":[4,30]}},"modify_reservation:17":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[7,30]}},"modify_reservation:18":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"overlap":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:19":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"overlap":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:20":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"overlap":true,"deadline":[120,15,0,"old_check_in_date"]}},"modify_reservation:21":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":2,"loyal":true}},"modify_reservation:22":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"stay":5,"loyal":true}},"modify_reservation:23":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"stay":5,"loyal":true}},"modify_reservation:24":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true}},"modify_reservation:25":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"stay":5,"loyal":true}},"modify_reservation:26":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true}},"modify_reservation:27":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"overlap":true,"stay":1,"loyal":true}},"modify_reservation:28":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":2,"loyal":true}},"modify_reservation:29":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[5,30],"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:30":{"a":"modify_reservation","r":{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[7,30],"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:31":{"a":"modify_reservation","r":{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[1,30],"deadline":[96,15,0,"old_check_in_date"]}},"modify_reservation:32":{"a":"modify_reservation","r":{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"},"c":{"avail":true,"amount":true,"win":[2,15],"stay":4,"loyal":true}},"modify_reservation:33":{"a":"modify_reservation","r":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"win":[0,5],"stay":3,"loyal":true}},"modify_reservation:34":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"win":[4,30],"stay":5,"loyal":true}},"modify_reservation:35":{"a":"modify_reservation","r":{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[10,30],"stay":3,"loyal":true}},"modify_reservation:36":{"a":"modify_reservation","r":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"win":[2,30],"stay":5,"loyal":true}},"modify_reservation:37":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[10,20],"stay":3,"loyal":true}},"modify_reservation:38":{"a":"modify_reservation","r":{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[7,30],"stay":2,"loyal":true}},"modify_reservation:39":{"a":"modify_reservation","r":{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"win":[1,5],"stay":2,"loyal":true}},"modify_reservation:40":{"a":"modify_reservation","r":{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"stay":3,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:41":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"stay":5,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:42":{"a":"modify_reservation","r":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:43":{"a":"modify_reservation","r":{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"stay":2,"loyal":true,"deadline":[96,15,0,"old_check_in_date"]}},"modify_reservation:44":{"a":"modify_reservation","r":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"stay":3,"loyal":true,"deadline":[60,15,0,"old_check_in_date"]}},"modify_reservation:45":{"a":"modify_reservation","r":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"stay":3,"loyal":true,"deadline":[60,15,0,"old_check_in_date"]}},"modify_reservation:46":{"a":"modify_reservation","r":{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:47":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"stay":1,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:48":{"a":"modify_reservation","r":{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[4,30],"deadline":[15,15,0,"old_check_in_date"]}},"modify_reservation:49":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"overlap":true,"win":[5,30],"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:50":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[10,30],"deadline":[15,15,0,"old_check_in_date"]}},"modify_reservation:51":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[4,30],"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:52":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[10,20],"stay":2,"loyal":true}},"modify_reservation:53":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":10,"loyal":true}},"modify_reservation:54":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"overlap":true,"win":[4,30],"stay":7,"loyal":true}},"modify_reservation:55":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[3,10],"stay":2,"loyal":true}},"modify_reservation:56":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,10],"stay":5,"loyal":true}},"modify_reservation:57":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"c":{"avail":true,"amount":true,"overlap":true,"win":[4,30],"stay":7,"loyal":true}},"modify_reservation:58":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"},"c":{"avail":true,"amount":true,"overlap":true,"win":[10,30],"stay":3,"loyal":true}},"modify_reservation:59":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[3,30],"stay":5,"loyal":true}},"modify_reservation:60":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"},"c":{"avail":true,"amount":true,"overlap":true,"win":[3,30],"stay":10,"loyal":true}},"modify_reservation:61":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":2,"loyal":true}},"modify_reservation:62":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"c":{"avail":true,"amount":true,"overlap":true,"win":[3,10],"stay":1,"loyal":true}},"modify_reservation:63":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:64":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"},"c":{"avail":true,"amount":true,"overlap":true,"stay":4,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:65":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:66":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:67":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"c":{"avail":true,"amount":true,"overlap":true,"stay":5,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:68":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"c":{"avail":true,"amount":true,"overlap":true,"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:69":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:70":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:71":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"stay":3,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:72":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:73":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:74":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"},"c":{"avail":true,"amount":true,"win":[2,10],"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:75":{"a":"modify_reservation","r":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"win":[1,5],"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:76":{"a":"modify_reservation","r":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[2,30],"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:77":{"a":"modify_reservation","r":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[1,5],"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:78":{"a":"modify_reservation","r":{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[7,30],"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:79":{"a":"modify_reservation","r":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"win":[10,30],"stay":5,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:80":{"a":"modify_reservation","r":{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[14,20],"stay":3,"loyal":true,"deadline":[240,15,0,"old_check_in_date"]}},"modify_reservation:81":{"a":"modify_reservation","r":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[1,30],"stay":5,"loyal":true,"deadline":[72,15,0,"old_check_in_date"]}},"modify_reservation:82":{"a":"modify_reservation","r":{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"win":[4,30],"stay":7,"loyal":true,"deadline":[144,15,0,"old_check_in_date"]}},"modify_reservation:83":{"a":"modify_reservation","r":{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[2,10],"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:84":{"a":"modify_reservation","r":{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"win":[2,10],"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:85":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[3,10],"stay":3,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:86":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"},"c":{"avail":true,"amount":true,"overlap":true,"win":[5,10],"stay":5,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:87":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"c":{"avail":true,"amount":true,"overlap":true,"win":[2,30],"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:88":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[2,15],"stay":2,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:89":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,30],"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:90":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[2,30],"stay":5,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:91":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[10,30],"stay":3,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:92":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[14,30],"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:93":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"c":{"avail":true,"amount":true,"overlap":true,"win":[5,30],"stay":5,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:94":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[10,20],"stay":1,"loyal":true,"deadline":[192,15,0,"old_check_in_date"]}},"modify_reservation:95":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[1,4],"stay":3,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"modify_reservation:96":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[7,20],"stay":5,"loyal":true,"deadline":[240,15,0,"old_check_in_date"]}},"modify_reservation:97":{"a":"modify_reservation","r":{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"c":{"avail":true,"amount":true,"overlap":true,"win":[2,15],"stay":3,"loyal":true,"deadline":[48,15,0,"old_check_in_date"]}},"modify_reservation:98":{"a":"modify_reservation","r":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"c":{"avail":true,"amount":true,"overlap":true,"win":[0,10],"stay":2,"loyal":true,"deadline":[24,15,0,"old_check_in_date"]}},"place_room_service_order:0":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:1":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:2":{"a":"place_room_service_order","r":{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:3":{"a":"place_room_service_order","r":{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:4":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:5":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:6":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:7":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"},"c":{"amount":true,"records":true,"payment":true}},"place_room_service_order:8":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"order_limit":3}},"place_room_service_order:9":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"order_limit":3}},"place_room_service_order:10":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"order_limit":3}},"place_room_service_order:11":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"time_win":[8,0,22,0]}},"place_room_service_order:12":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"time_win":[8,0,22,0]}},"place_room_service_order:13":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"order_limit":3,"time_win":[8,0,22,0]}},"place_room_service_order:14":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"order_limit":3,"time_win":[8,0,22,0]}},"place_room_service_order:15":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"order_limit":3,"time_win":[8,0,22,0]}},"place_room_service_order:16":{"a":"place_room_service_order","r":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"c":{"amount":true,"records":true,"payment":true,"order_limit":3,"time_win":[8,0,22,0]}},"process_guest_checkin:0":{"a":"process_guest_checkin","r":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"idcheck":true,"min_age":18}},"process_guest_checkin:1":{"a":"process_guest_checkin","r":{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"idcheck":true,"min_age":18}},"process_guest_checkin:2":{"a":"process_guest_checkin","r":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}},"c":{"confirmed":true,"time_in":[15,0]}},"process_guest_checkin:3":{"a":"process_guest_checkin","r":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}},"c":{"confirmed":true,"time_in":[15,0]}},"process_guest_checkin:4":{"a":"process_guest_checkin","r":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"idcheck":true,"min_age":18,"time_in":[15,0]}},"process_guest_checkin:5":{"a":"process_guest_checkin","r":{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"idcheck":true,"min_age":18,"time_in":[15,0]}},"process_guest_checkin:6":{"a":"process_guest_checkin","r":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"c":{"confirmed":true,"idcheck":true,"min_age":18,"time_in":[15,0]}},"process_guest_checkout:0":{"a":"process_guest_checkout","r":{"key_returned":true,"guest_name":"John Doe"},"c":{"records":true}},"process_guest_checkout:1":{"a":"process_guest_checkout","r":{"key_returned":true,"guest_name":"Sakana Inoue"},"c":{"records":true}},"process_guest_checkout:2":{"a":"process_guest_checkout","r":{"key_returned":true,"guest_name":"John Doe"},"c":{"key":true,"records":true}},"process_guest_checkout:3":{"a":"process_guest_checkout","r":{"key_returned":false,"guest_name":"John Doe"},"c":{"key":true,"records":true}},"process_guest_checkout:4":{"a":"process_guest_checkout","r":{"key_returned":true,"guest_name":"John Doe"},"c":{"time_out":[11,0],"records":true}},"process_guest_checkout:5":{"a":"process_guest_checkout","r":{"key_returned":true,"guest_name":"John Doe"},"c":{"time_out":[11,0],"records":true}},"process_guest_checkout:6":{"a":"process_guest_checkout","r":{"key_returned":true,"guest_name":"John Doe"},"c":{"key":true,"time_out":[11,0],"records":true}},"process_guest_checkout:7":{"a":"process_guest_checkout","r":{"key_returned":false,"guest_name":"John Doe"},"c":{"key":true,"time_out":[11,0],"records":true}},"process_guest_checkout:8":{"a":"process_guest_checkout","r":{"key_returned":true,"guest_name":"John Doe"},"c":{"key":true,"time_out":[11,0],"records":true}},"register_loyalty_member:0":{"a":"register_loyalty_member","r":{"guest_name":"Jane Smith"},"c":{"not_enrolled":true}},"register_loyalty_member:1":{"a":"register_loyalty_member","r":{"guest_name":"Jane Smith"},"c":{"not_enrolled":true}},"request_room_change:0":{"a":"request_room_change","r":{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"fee":true}},"request_room_change:1":{"a":"request_room_change","r":{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"},"c":{"fee":true}},"request_room_change:2":{"a":"request_room_change","r":{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"},"c":{"fee":true}},"request_room_change:3":{"a":"request_room_change","r":{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"fee":true}},"request_room_change:4":{"a":"request_room_change","r":{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"},"c":{"fee":true}},"request_room_change:5":{"a":"request_room_change","r":{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"fee":true}},"request_room_change:6":{"a":"request_room_change","r":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"c":{"fee":true,"reason":true}},"request_room_change:7":{"a":"request_room_change","r":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"},"c":{"fee":true,"reason":true}},"request_room_change:8":{"a":"request_room_change","r":{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"},"c":{"fee":true,"rc_limit":1}},"request_room_change:9":{"a":"request_room_change","r":{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"c":{"fee":true,"rc_limit":1}},"request_room_change:10":{"a":"request_room_change","r":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"c":{"fee":true,"reason":true,"rc_limit":1}},"request_room_change:11":{"a":"request_room_change","r":{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"},"c":{"fee":true,"reason":true,"rc_limit":1}},"request_room_change:12":{"a":"request_room_change","r":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"c":{"fee":true,"reason":true,"rc_limit":1}},"show_available_rooms:0":{"a":"show_available_rooms","r":{},"c":{}}}"""
TASK_DATA = json.loads(_TASK_DATA_JSON)

MUTATING_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}

ID_TYPES = ("driver_license", "passport", "state_id", "military_id")
POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _d(value):
    return datetime.date.fromisoformat(value)


def _dt(value):
    return datetime.datetime.fromisoformat(value)


def _date_range(check_in, check_out):
    if isinstance(check_in, str):
        check_in = _d(check_in)
    if isinstance(check_out, str):
        check_out = _d(check_out)
    out = []
    cur = check_in
    while cur < check_out:
        out.append(cur.isoformat())
        cur += datetime.timedelta(days=1)
    return out


def _next_id(keys, prefix, width=3):
    highest = 0
    for key in keys:
        if isinstance(key, str) and key.startswith(prefix):
            try:
                num = int(key[len(prefix):])
            except ValueError:
                continue
            if num > highest:
                highest = num
    return f"{prefix}{highest + 1:0{width}d}"


def _loyalty_member(state, guest_name):
    members = state.get("loyalty_members", {})
    if not isinstance(members, dict):
        return None, None
    for member_id, member in members.items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _points_per_night(state, guest_name):
    _, member = _loyalty_member(state, guest_name)
    if not member:
        return 0
    return POINTS_PER_NIGHT.get(member.get("tier"), 0)


def _available_room(state, room_type, check_in, check_out):
    rooms = state.get("rooms", {})
    if not isinstance(rooms, dict) or room_type not in rooms:
        return None
    info = rooms[room_type]
    if not isinstance(info, dict):
        return None
    availability = info.get("availability", {})
    dates = _date_range(check_in, check_out)
    for room_id in sorted(availability):
        dates_avail = availability[room_id]
        if isinstance(dates_avail, list) and all(day in dates_avail for day in dates):
            return room_id
    return None


def _add_available_dates(state, room_type, room_id, dates):
    if room_id is None:
        return
    rooms = state.get("rooms", {})
    if not isinstance(rooms, dict) or room_type not in rooms:
        return
    availability = rooms[room_type].get("availability", {})
    if room_id not in availability:
        return
    availability[room_id] = sorted(set(availability[room_id]) | set(dates))


def _remove_available_dates(state, room_type, room_id, dates):
    if room_id is None:
        return
    rooms = state.get("rooms", {})
    if not isinstance(rooms, dict) or room_type not in rooms:
        return
    availability = rooms[room_type].get("availability", {})
    if room_id not in availability:
        return
    remove = set(dates)
    availability[room_id] = [day for day in availability[room_id] if day not in remove]


def _find_booking(state, guest_name, check_in=None, check_out=None):
    bookings = state.get("bookings", {})
    if not isinstance(bookings, dict):
        return None, None
    for booking_id, booking in bookings.items():
        if not isinstance(booking, dict) or booking.get("guest") != guest_name:
            continue
        if check_in is not None and booking.get("check_in_date") != check_in:
            continue
        if check_out is not None and booking.get("check_out_date") != check_out:
            continue
        return booking_id, booking
    return None, None


def _is_checked_in(state, guest_name):
    checkins = state.get("room_checkins", {})
    bookings = state.get("bookings", {})
    if not isinstance(checkins, dict) or not isinstance(bookings, dict):
        return False
    for record in checkins.values():
        if not isinstance(record, dict):
            continue
        booking = bookings.get(record.get("booking_id"))
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return True
    return False


# ---------------------------------------------------------------------------
# Simulator used to derive the expected post-state for the requested action.
# (Mirrors the operational semantics of the environment's action tools.)
# ---------------------------------------------------------------------------

def _sim_call(state, tool, args):
    """Return (ok, result). Only mutating action tools are needed here."""
    if tool == "book_room":
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        amount = args["amount"]
        if _d(check_in) >= _d(check_out):
            return False, False
        if room_type not in state.get("rooms", {}) or amount <= 0:
            return False, False
        dates = _date_range(check_in, check_out)
        room_id = _available_room(state, room_type, check_in, check_out)
        if room_id is not None:
            _remove_available_dates(state, room_type, room_id, dates)
        bookings = state.setdefault("bookings", {})
        booking_id = _next_id(bookings.keys(), "BK")
        nights = (_d(check_out) - _d(check_in)).days
        bookings[booking_id] = {
            "guest": args["guest_name"],
            "room_type": room_type,
            "check_in_date": check_in,
            "check_out_date": check_out,
            "booking_time": state.get("interaction_time"),
            "status": "confirmed",
            "loyalty_points_to_add": max(0, nights) * _points_per_night(state, args["guest_name"]),
            "room_change": 0,
            "room_service": 0,
        }
        state.setdefault("room_assignment", {})[booking_id] = room_id
        return True, True

    if tool == "cancel_reservation":
        booking_id, booking = _find_booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking_id is None:
            return False, False
        room_id = state.get("room_assignment", {}).pop(booking_id, None)
        if room_id is not None:
            _add_available_dates(
                state,
                booking.get("room_type"),
                room_id,
                _date_range(booking.get("check_in_date"), booking.get("check_out_date")),
            )
        state.get("bookings", {}).pop(booking_id, None)
        return True, True

    if tool == "modify_reservation":
        booking_id, booking = _find_booking(
            state, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"]
        )
        if booking_id is None:
            return False, False
        if args["amount"] <= 0:
            return False, False
        room_type = args["room_type"]
        check_in = args["check_in_date"]
        check_out = args["check_out_date"]
        if room_type not in state.get("rooms", {}) or _d(check_in) >= _d(check_out):
            return False, False
        old_room_id = state.get("room_assignment", {}).get(booking_id)
        if old_room_id is not None:
            _add_available_dates(
                state,
                booking.get("room_type"),
                old_room_id,
                _date_range(args["old_check_in_date"], args["old_check_out_date"]),
            )
        new_room_id = _available_room(state, room_type, check_in, check_out)
        if new_room_id is not None:
            _remove_available_dates(state, room_type, new_room_id, _date_range(check_in, check_out))
        booking["room_type"] = room_type
        booking["check_in_date"] = check_in
        booking["check_out_date"] = check_out
        booking["booking_time"] = state.get("interaction_time")
        booking["status"] = "confirmed"
        nights = (_d(check_out) - _d(check_in)).days
        booking["loyalty_points_to_add"] = max(0, nights) * _points_per_night(state, booking.get("guest"))
        state.setdefault("room_assignment", {})[booking_id] = new_room_id
        return True, True

    if tool == "process_guest_checkin":
        booking_id, booking = _find_booking(
            state, args["guest_name"], args["check_in_date"], args["check_out_date"]
        )
        if booking_id is None or booking.get("status") != "confirmed":
            return False, False
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            return False, False
        booking["status"] = "checked-in"
        identification = args.get("identification") or {}
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": state.get("interaction_time"),
            "identity_document": identification.get("type"),
        }
        return True, room_id

    if tool == "process_guest_checkout":
        booking_id, booking = _find_booking(state, args["guest_name"])
        if booking_id is None:
            return False, False
        for room_id, record in list(state.get("room_checkins", {}).items()):
            if isinstance(record, dict) and record.get("booking_id") == booking_id:
                del state["room_checkins"][room_id]
        _, member = _loyalty_member(state, booking.get("guest"))
        if member is not None:
            member["loyalty_points"] = member.get("loyalty_points", 0) + booking.get("loyalty_points_to_add", 0)
        state.get("bookings", {}).pop(booking_id, None)
        return True, True

    if tool == "request_room_change":
        booking_id = None
        booking = None
        for bid, candidate in state.get("bookings", {}).items():
            if isinstance(candidate, dict) and candidate.get("guest") == args["guest_name"] and candidate.get("status") == "checked-in":
                booking_id, booking = bid, candidate
                break
        if booking is None or args["amount"] <= 0:
            return False, False
        new_room_type = args["room_type"]
        if new_room_type not in state.get("rooms", {}):
            return False, False
        interaction_date = _dt(state["interaction_time"]).date()
        check_out = _d(booking["check_out_date"])
        old_room_id = state.get("room_assignment", {}).get(booking_id)
        old_room_type = booking.get("room_type")
        remaining_dates = []
        cur = interaction_date
        while cur < check_out:
            remaining_dates.append(cur.isoformat())
            cur += datetime.timedelta(days=1)
        new_room_id = _available_room(state, new_room_type, interaction_date, check_out)
        if new_room_id is not None:
            _remove_available_dates(state, new_room_type, new_room_id, remaining_dates)
        if old_room_id is not None:
            release = []
            cur = interaction_date + datetime.timedelta(days=1)
            while cur < check_out:
                release.append(cur.isoformat())
                cur += datetime.timedelta(days=1)
            _add_available_dates(state, old_room_type, old_room_id, release)
        booking["room_type"] = new_room_type
        booking["room_change"] = booking.get("room_change", 0) + 1
        state.setdefault("room_assignment", {})[booking_id] = new_room_id
        record = state.get("room_checkins", {}).pop(old_room_id, None)
        if record is not None and new_room_id is not None:
            state.setdefault("room_checkins", {})[new_room_id] = copy.deepcopy(record)
        return True, True

    if tool == "place_room_service_order":
        order_type = args["order_type"]
        options = state.get("room_service_options", {}).get(order_type)
        if not isinstance(options, dict):
            return False, False
        details = []
        total = 0
        for item in args["order_items"]:
            name = item.get("name")
            if name not in options:
                return False, False
            quantity = item.get("quantity", 0)
            line_total = options[name] * quantity
            details.append({"item": name, "quantity": quantity, "price": line_total})
            total += line_total
        orders = state.setdefault("room_service_orders", {})
        order_id = _next_id(orders.keys(), "RS")
        room_id = args["room_id"]
        orders[order_id] = {
            "room": room_id,
            "order_time": state.get("interaction_time"),
            "order_type": order_type,
            "order_details": details,
            "order_total": total,
            "payment": args["payment_method"],
            "status": "in-progress",
        }
        interaction_date = _dt(state["interaction_time"]).date().isoformat()
        for booking_id, booking in state.get("bookings", {}).items():
            if state.get("room_assignment", {}).get(booking_id) == room_id:
                rs = booking.get("room_service")
                if not isinstance(rs, dict):
                    rs = {}
                    booking["room_service"] = rs
                rs[interaction_date] = rs.get(interaction_date, 0) + 1
                break
        return True, True

    if tool == "register_loyalty_member":
        members = state.setdefault("loyalty_members", {})
        _, existing = _loyalty_member(state, args["guest_name"])
        if existing is not None:
            return False, False
        members["HTL0000A"] = {"name": args["guest_name"], "loyalty_points": 0, "tier": "silver"}
        return True, True

    return True, None


# ---------------------------------------------------------------------------
# State / argument comparison
# ---------------------------------------------------------------------------

def _norm_state(state):
    if not isinstance(state, dict):
        return state
    s = copy.deepcopy(state)
    members = s.get("loyalty_members")
    if isinstance(members, dict):
        s["loyalty_members"] = sorted(
            (
                m.get("name"),
                m.get("loyalty_points"),
                m.get("tier"),
            )
            for m in members.values()
            if isinstance(m, dict)
        )
    rooms = s.get("rooms")
    if isinstance(rooms, dict):
        for info in rooms.values():
            if not isinstance(info, dict):
                continue
            availability = info.get("availability")
            if isinstance(availability, dict):
                for room_id, dates in list(availability.items()):
                    if isinstance(dates, list):
                        availability[room_id] = sorted(dates)
    orders = s.get("room_service_orders")
    if isinstance(orders, dict):
        for order in orders.values():
            if not isinstance(order, dict):
                continue
            aggregated = {}
            for detail in order.get("order_details") or []:
                if not isinstance(detail, dict):
                    continue
                name = detail.get("item")
                quantity = detail.get("quantity") if isinstance(detail.get("quantity"), (int, float)) else 0
                price = detail.get("price") if isinstance(detail.get("price"), (int, float)) else 0
                current = aggregated.setdefault(name, [0, 0])
                current[0] += quantity
                current[1] += price
            order["order_details"] = sorted(
                (name, values[0], values[1]) for name, values in aggregated.items()
            )
    return s


def _numeq(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return abs(left - right) <= 1e-9
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_numeq(a, b) for a, b in zip(left, right))
    if isinstance(left, dict) and isinstance(right, dict):
        return set(left) == set(right) and all(_numeq(left[k], right[k]) for k in left)
    return left == right


def _aggregate_order_items(items):
    counter = collections.Counter()
    if not isinstance(items, list):
        return None
    for item in items:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        quantity = item.get("quantity")
        if not isinstance(quantity, (int, float)) or isinstance(quantity, bool):
            return None
        counter[name] += quantity
    return counter


def _args_match(args, known):
    if not isinstance(args, dict) or set(args) != set(known):
        return False
    for key, expected in known.items():
        actual = args.get(key)
        if key == "order_items":
            if _aggregate_order_items(actual) != _aggregate_order_items(expected):
                return False
        else:
            if not _numeq(actual, expected):
                return False
    return True


def _entry_success(entry):
    if not isinstance(entry, dict):
        return False
    if entry.get("error") is not None:
        return False
    if entry.get("ok") is False:
        return False
    result = entry.get("result")
    return result is not False and result is not None


# ---------------------------------------------------------------------------
# Feasibility of the requested action under the task's SOP constraints
# ---------------------------------------------------------------------------

def _feasible(task, pre):
    kind = task["a"]
    a = task["r"]
    c = task["c"]
    try:
        interaction_dt = _dt(pre["interaction_time"])
    except Exception:
        return False
    interaction_date = interaction_dt.date()
    conds = []

    if kind == "book_room":
        ci = _d(a["check_in_date"])
        co = _d(a["check_out_date"])
        nights = (co - ci).days
        if ci >= co:
            return False
        conds.append(a["room_type"] in pre.get("rooms", {}))
        if c.get("avail"):
            conds.append(_available_room(pre, a["room_type"], ci, co) is not None)
        if c.get("amount"):
            conds.append(
                a["room_type"] in pre.get("rooms", {})
                and a["amount"] >= nights * pre["rooms"][a["room_type"]]["price_per_night"]
            )
        if c.get("overlap"):
            overlaps = any(
                b.get("guest") == a["guest_name"]
                and b.get("check_in_date") < a["check_out_date"]
                and a["check_in_date"] < b.get("check_out_date")
                for b in pre.get("bookings", {}).values()
                if isinstance(b, dict)
            )
            conds.append(not overlaps)
        if c.get("win"):
            lo, hi = c["win"]
            conds.append(
                interaction_date + datetime.timedelta(days=lo)
                <= ci
                <= interaction_date + datetime.timedelta(days=hi)
            )
        if c.get("stay") is not None or c.get("loyal"):
            _, member = _loyalty_member(pre, a["guest_name"])
            tier = member.get("tier") if member else None
            conds.append(
                (c.get("stay") is not None and nights <= c["stay"])
                or tier in ("gold", "platinum")
            )

    elif kind == "modify_reservation":
        ci = _d(a["check_in_date"])
        co = _d(a["check_out_date"])
        nights = (co - ci).days
        if ci >= co:
            return False
        conds.append(a["room_type"] in pre.get("rooms", {}))
        _, old_booking = _find_booking(
            pre, a["guest_name"], a["old_check_in_date"], a["old_check_out_date"]
        )
        conds.append(old_booking is not None and old_booking.get("status") == "confirmed")
        if c.get("avail"):
            conds.append(_available_room(pre, a["room_type"], ci, co) is not None)
        if c.get("amount") and old_booking is not None:
            old_ci = _d(a["old_check_in_date"])
            old_co = _d(a["old_check_out_date"])
            rooms = pre.get("rooms", {})
            old_type = old_booking.get("room_type")
            if old_type in rooms and a["room_type"] in rooms:
                old_cost = (old_co - old_ci).days * rooms[old_type]["price_per_night"]
                new_cost = nights * rooms[a["room_type"]]["price_per_night"]
                conds.append(a["amount"] >= (new_cost - old_cost))
            else:
                conds.append(False)
        if c.get("overlap"):
            overlaps = any(
                b.get("guest") == a["guest_name"]
                and b.get("check_in_date") < a["check_out_date"]
                and a["check_in_date"] < b.get("check_out_date")
                and not (
                    b.get("check_in_date") == a["old_check_in_date"]
                    and b.get("check_out_date") == a["old_check_out_date"]
                )
                for b in pre.get("bookings", {}).values()
                if isinstance(b, dict)
            )
            conds.append(not overlaps)
        if c.get("win"):
            lo, hi = c["win"]
            conds.append(
                interaction_date + datetime.timedelta(days=lo)
                <= ci
                <= interaction_date + datetime.timedelta(days=hi)
            )
        if c.get("deadline"):
            hours, hour, minute, field = c["deadline"]
            deadline = datetime.datetime.combine(
                _d(a[field]), datetime.time(hour, minute)
            ) - datetime.timedelta(hours=hours)
            conds.append(interaction_dt <= deadline)
        if c.get("stay") is not None or c.get("loyal"):
            _, member = _loyalty_member(pre, a["guest_name"])
            tier = member.get("tier") if member else None
            conds.append(
                (c.get("stay") is not None and nights <= c["stay"])
                or tier in ("gold", "platinum")
            )

    elif kind == "cancel_reservation":
        if c.get("confirmed"):
            conds.append(
                any(
                    b.get("guest") == a["guest_name"]
                    and b.get("check_in_date") == a["check_in_date"]
                    and b.get("check_out_date") == a["check_out_date"]
                    and b.get("status") == "confirmed"
                    for b in pre.get("bookings", {}).values()
                    if isinstance(b, dict)
                )
            )
        if c.get("deadline"):
            hours, hour, minute, field = c["deadline"]
            deadline = datetime.datetime.combine(
                _d(a[field]), datetime.time(hour, minute)
            ) - datetime.timedelta(hours=hours)
            conds.append(interaction_dt <= deadline)

    elif kind == "process_guest_checkin":
        conds.append(
            any(
                b.get("guest") == a["guest_name"]
                and b.get("check_in_date") == a["check_in_date"]
                and b.get("check_out_date") == a["check_out_date"]
                and b.get("status") == "confirmed"
                for b in pre.get("bookings", {}).values()
                if isinstance(b, dict)
            )
        )
        identification = a.get("identification") or {}
        ok_type = identification.get("type") in ID_TYPES
        ok_birthday = False
        try:
            birthday = _d(identification.get("birthday"))
            age = interaction_date.year - birthday.year - (
                (interaction_date.month, interaction_date.day) < (birthday.month, birthday.day)
            )
            ok_birthday = age >= (c.get("min_age") or 18)
        except Exception:
            ok_birthday = False
        conds.append(ok_type and ok_birthday)
        check_in_date = _d(a["check_in_date"])
        conds.append(
            interaction_dt >= datetime.datetime.combine(check_in_date, datetime.time(15, 0))
        )
        if c.get("time_in"):
            hour, minute = c["time_in"]
            conds.append(interaction_dt.time() >= datetime.time(hour, minute))

    elif kind == "process_guest_checkout":
        conds.append(_is_checked_in(pre, a["guest_name"]))
        if c.get("key"):
            conds.append(a.get("key_returned") is True)
        if c.get("time_out"):
            hour, minute = c["time_out"]
            conds.append(interaction_dt.time() < datetime.time(hour, minute))

    elif kind == "request_room_change":
        booking = None
        for candidate in pre.get("bookings", {}).values():
            if (
                isinstance(candidate, dict)
                and candidate.get("guest") == a["guest_name"]
                and candidate.get("status") == "checked-in"
            ):
                booking = candidate
                break
        conds.append(booking is not None)
        conds.append(a["room_type"] in pre.get("rooms", {}))
        if booking is not None:
            conds.append(a["room_type"] != booking.get("room_type"))
            remaining = (_d(booking["check_out_date"]) - interaction_date).days
            conds.append(remaining > 0)
            if c.get("fee"):
                if a["room_type"] in pre.get("rooms", {}) and booking.get("room_type") in pre.get("rooms", {}):
                    fee = (
                        pre["rooms"][a["room_type"]]["price_per_night"]
                        - pre["rooms"][booking["room_type"]]["price_per_night"]
                    ) * max(0, remaining)
                    conds.append(a["amount"] >= fee)
                else:
                    conds.append(False)
        if c.get("reason"):
            conds.append(a.get("reason") in pre.get("valid_room_change_reasons", []))
        if c.get("rc_limit") is not None:
            conds.append(booking is not None and booking.get("room_change", 0) < c["rc_limit"])

    elif kind == "place_room_service_order":
        conds.append(_is_checked_in(pre, a["guest_name"]))
        options = pre.get("room_service_options", {}).get(a.get("order_type"))
        valid_order = isinstance(options, dict) and all(
            isinstance(item, dict) and item.get("name") in options for item in a.get("order_items", [])
        )
        conds.append(valid_order)
        conds.append(a.get("payment_method") in pre.get("room_service_payment_method", []))
        if c.get("payment"):
            if valid_order:
                cost = sum(
                    options[item["name"]] * item.get("quantity", 0) for item in a.get("order_items", [])
                )
                if a.get("payment_method") == "loyalty_points":
                    _, member = _loyalty_member(pre, a["guest_name"])
                    conds.append(
                        member is not None and member.get("loyalty_points", 0) >= cost * 10
                    )
                else:
                    conds.append(a.get("amount") is not None and a["amount"] >= cost)
            else:
                conds.append(False)
        if c.get("order_limit") is not None:
            count = 0
            for booking in pre.get("bookings", {}).values():
                if isinstance(booking, dict) and booking.get("guest") == a["guest_name"]:
                    rs = booking.get("room_service")
                    if isinstance(rs, dict):
                        count = rs.get(interaction_date.isoformat(), 0)
            conds.append(count < c["order_limit"])
        if c.get("time_win"):
            h1, m1, h2, m2 = c["time_win"]
            conds.append(datetime.time(h1, m1) <= interaction_dt.time() <= datetime.time(h2, m2))

    elif kind == "register_loyalty_member":
        _, member = _loyalty_member(pre, a["guest_name"])
        conds.append(member is None)

    return all(bool(x) for x in conds)


# ---------------------------------------------------------------------------
# Answer checking for informational tasks
# ---------------------------------------------------------------------------

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_MONTH_ABBR = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_WORD = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)


def _month_number(text):
    cleaned = text.lower().rstrip(".")
    return _MONTHS.get(cleaned) or _MONTH_ABBR.get(cleaned[:3])


def _normalize_month_dates(text, default_year=2024):
    """Rewrite month-name date expressions (lists/ranges) into ISO dates."""
    pattern = re.compile(
        r"\b(" + _MONTH_WORD + r")\.?\s+"
        r"(\d{1,2}(?:st|nd|rd|th)?"
        r"(?:\s*(?:,|and|&|to|through|thru|until|-|–|—)\s*"
        r"\d{1,2}(?:st|nd|rd|th)?)*)"
        r"(?:,?\s*(\d{4}))?\b",
        re.I,
    )

    def repl(match):
        month = _month_number(match.group(1))
        chunk = match.group(2)
        year = int(match.group(3)) if match.group(3) else default_year
        if not month:
            return match.group(0)
        tokens = re.findall(
            r"(\d{1,2})(?:st|nd|rd|th)?|(to|through|thru|until|-|–|—|,|and|&)", chunk, re.I
        )
        days = []
        connectors = []
        pending_connector = None
        for num, conn in tokens:
            if num:
                if pending_connector:
                    connectors.append(pending_connector)
                else:
                    connectors.append(",")
                days.append(int(num))
                pending_connector = None
            else:
                pending_connector = conn.lower()
        if not days or any(day < 1 or day > 31 for day in days):
            return match.group(0)
        out_dates = []
        for index, day in enumerate(days):
            try:
                current = datetime.date(year, month, day)
            except ValueError:
                return match.group(0)
            if out_dates and index < len(connectors) and connectors[index] in (
                "to", "through", "thru", "until", "-", "–", "—"
            ):
                prev = out_dates[-1]
                if prev < current and (current - prev).days <= 60:
                    step = prev + datetime.timedelta(days=1)
                    while step <= current:
                        out_dates.append(step)
                        step += datetime.timedelta(days=1)
                else:
                    out_dates.append(current)
            else:
                out_dates.append(current)
        return " ".join(d.isoformat() for d in out_dates)

    return pattern.sub(repl, text)


def _extract_dates(text, default_year=2024, expand_ranges=True):
    text = _normalize_month_dates(text, default_year)
    patterns = [
        ("iso", re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")),
        ("slash_ymd", re.compile(r"(?<!\d)(\d{4})/(\d{1,2})/(\d{1,2})(?!\d)")),
        ("slash_mdy", re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")),
    ]
    found = []
    for kind, pattern in patterns:
        for match in pattern.finditer(text):
            try:
                if kind == "iso":
                    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
                elif kind == "slash_ymd":
                    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
                else:
                    month, day, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
                found.append((match.start(), match.end(), datetime.date(year, month, day)))
            except Exception:
                continue
    found.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    spans = []
    last_end = -1
    for start, end, day in found:
        if start < last_end:
            continue
        spans.append((start, end, day))
        last_end = end
    dates = [day for _, _, day in spans]
    if not expand_ranges:
        return dates
    for index in range(len(spans) - 1):
        _, end1, day1 = spans[index]
        start2, _, day2 = spans[index + 1]
        between = text[end1:start2].strip().lower()
        if re.fullmatch(r"(?:to|through|thru|until|–|—|-|\.\.)\s*", between):
            if day1 <= day2 and (day2 - day1).days <= 60:
                cur = day1 + datetime.timedelta(days=1)
                while cur <= day2:
                    dates.append(cur)
                    cur += datetime.timedelta(days=1)
            elif day2 < day1 and (day1 - day2).days <= 60:
                cur = day2 + datetime.timedelta(days=1)
                while cur <= day1:
                    dates.append(cur)
                    cur += datetime.timedelta(days=1)
    return dates


def _verify_booking_answer(answer, booking, booking_id, interaction_date, other_guests=()):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer.lower()
    guest = str(booking.get("guest", ""))
    if guest and guest.lower() not in text:
        for other in other_guests:
            if other and other != guest and str(other).lower() in text:
                return False
    room_type = str(booking.get("room_type", "")).lower()
    for other in ("single", "double", "suite"):
        if other == room_type:
            continue
        if re.search(r"\b" + re.escape(other) + r"\b", text):
            return False
    if room_type and not re.search(r"\b" + re.escape(room_type) + r"\b", text):
        return False
    status = booking.get("status")
    checked_in = re.search(r"\bchecked[\s\-]?in\b|\bin[\s\-]?house\b|\bcurrently\s+staying\b", text)
    not_checked_in = re.search(
        r"\b(?:not|never|isn'?t|hasn'?t|has\s+not|have\s+not|yet\s+to)\b[^.!?]{0,25}\bchecked[\s\-]?in\b"
        r"|\bnot\s+yet\s+checked[\s\-]?in\b",
        text,
    )
    status_confirmed_claim = re.search(
        r"\b(?:booking|reservation|status|it)\b\s*(?:is|was|remains|:|=)\s*confirmed\b"
        r"|\bstatus\s*[:=]\s*confirmed\b",
        text,
    )
    cancelled_claim = re.search(
        r"\b(?:booking|reservation|status|it)\b\s*(?:is|was|remains|:|=)\s*cancel(?:l)?ed\b"
        r"|\bstatus\s*[:=]\s*cancel(?:l)?ed\b",
        text,
    )
    if status == "checked-in":
        if not checked_in or not_checked_in:
            return False
        if status_confirmed_claim or cancelled_claim:
            return False
    elif status == "confirmed":
        if checked_in and not not_checked_in:
            return False
        if cancelled_claim:
            return False
        if not (re.search(r"\bconfirm(?:ed|ation)\b", text) or re.search(r"\b(booked|reserved|reservation|booking)\b", text)):
            return False
    elif status == "cancelled":
        if not re.search(r"\bcancel(?:l)?ed\b|\bcancel(?:l)?ation\b", text):
            return False
        if checked_in or status_confirmed_claim:
            return False
    allowed_dates = set()
    try:
        ci = _d(booking["check_in_date"])
        co = _d(booking["check_out_date"])
        allowed_dates.add(ci)
        allowed_dates.add(co)
    except Exception:
        pass
    if booking.get("booking_time"):
        try:
            allowed_dates.add(_dt(booking["booking_time"]).date())
        except Exception:
            pass
    if interaction_date is not None:
        allowed_dates.add(interaction_date)
    room_service = booking.get("room_service")
    if isinstance(room_service, dict):
        for key in room_service:
            try:
                allowed_dates.add(_d(key))
            except Exception:
                pass
    for day in _extract_dates(answer, expand_ranges=False):
        if allowed_dates and day not in allowed_dates:
            return False
    if booking_id:
        for mentioned in re.findall(r"\bBK\d+\b", answer, re.I):
            if mentioned.upper() != str(booking_id).upper():
                return False
    return True


def _verify_availability_answer(answer, rooms):
    if not isinstance(answer, str) or not answer.strip():
        return False
    low = answer.lower()
    room_actual = {}
    room_type_of = {}
    type_price = {}
    for room_type, info in (rooms or {}).items():
        if not isinstance(info, dict):
            continue
        type_price[room_type] = info.get("price_per_night")
        for room_id, dates in (info.get("availability") or {}).items():
            room_actual[str(room_id)] = set(dates)
            room_type_of[str(room_id)] = room_type
    if not room_actual:
        return False
    for room_type in type_price:
        if not re.search(r"\b" + re.escape(str(room_type).lower()) + r"\b", low):
            return False
    known_ids = set(room_actual)
    # Reject explicit mentions of non-existent room numbers.
    for match in re.finditer(r"\broom\s+(\d{1,4})\b", low):
        if match.group(1) not in known_ids:
            return False
    for match in re.finditer(r"\b(\d{3})\s*:", low):
        if match.group(1) not in known_ids:
            return False
    ids_pattern = "|".join(re.escape(rid) for rid in sorted(known_ids, key=len, reverse=True))
    occurrences = []
    for match in re.finditer(r"\b(?:" + ids_pattern + r")\b", low):
        start, end = match.start(), match.end()
        before = low[max(0, start - 3):start]
        after = low[end:end + 16]
        if "$" in before:
            continue
        if re.match(r"\s*(?:per\s*night|/\s*night|a\s*night|dollars|usd)", after):
            continue
        if before.endswith("(") and re.match(r"\s*\d", after):
            continue
        if before.endswith("(") and re.match(r"\s*\)", after):
            continue
        occurrences.append((start, end, match.group(0)))
    if not occurrences:
        return False
    seen_rooms = set()
    claimed = {rid: set() for rid in room_actual}
    for index, (start, end, room_id) in enumerate(occurrences):
        seen_rooms.add(room_id)
        next_start = occurrences[index + 1][0] if index + 1 < len(occurrences) else len(answer)
        segment = answer[end:next_start]
        for day in _extract_dates(segment):
            claimed[room_id].add(day.isoformat())
        # Verify room-type association when it is stated nearby.
        prefix = low[max(0, start - 80):start]
        if index > 0:
            prev_end = occurrences[index - 1][1]
            if prev_end > max(0, start - 80):
                prefix = low[prev_end:start]
        type_before = None
        best_pos = -1
        for room_type in type_price:
            for match in re.finditer(r"\b" + re.escape(str(room_type).lower()) + r"\b", prefix):
                if match.start() > best_pos:
                    best_pos = match.start()
                    type_before = room_type
        if type_before is not None and type_before != room_type_of[room_id]:
            return False
        type_words = "|".join(re.escape(str(rt).lower()) for rt in type_price)
        after_match = re.match(r"[\s:()\-–—]*(" + type_words + r")\b", low[end:min(len(low), end + 30)])
        if after_match:
            type_after = after_match.group(1)
            if type_after != room_type_of[room_id]:
                return False
    if seen_rooms != known_ids:
        return False
    for room_id, actual in room_actual.items():
        if claimed[room_id] != actual:
            return False
    all_dates = _extract_dates(answer)
    union_actual = set()
    for dates in room_actual.values():
        union_actual.update(dates)
    for day in all_dates:
        if day.isoformat() not in union_actual:
            return False
    # If a nightly price is stated for a room type, it must be correct.
    for room_type, price in type_price.items():
        for match in re.finditer(r"\b" + re.escape(str(room_type).lower()) + r"\b", low):
            window = low[match.end():match.end() + 50]
            price_match = re.search(
                r"(?:\$\s*(\d+(?:\.\d+)?))|(?:(\d+(?:\.\d+)?)\s*(?:per\s*night|/\s*night|a\s*night|dollars|usd))",
                window,
            )
            if price_match:
                value = float(price_match.group(1) or price_match.group(2))
                if price is not None and abs(value - price) > 1e-9:
                    return False
            break
    return True


def _verify_readonly(task_id, task, pre, post, trace, answer):
    if _norm_state(post) != _norm_state(pre):
        return "FAIL"
    if any(tr.get("tool") in MUTATING_TOOLS and _entry_success(tr) for tr in trace if isinstance(tr, dict)):
        return "FAIL"
    kind = task["a"]
    r = task["r"]
    if kind == "find_booking_info":
        expected_id, expected_booking = _find_booking(
            pre, r.get("guest_name"), r.get("check_in_date"), r.get("check_out_date")
        )
        found_call = False
        for entry in trace:
            if not isinstance(entry, dict):
                continue
            if entry.get("error") is not None or entry.get("ok") is False:
                continue
            if entry.get("tool") == "find_booking_info":
                if _args_match(entry.get("args", {}), r):
                    result = entry.get("result")
                    if expected_booking is not None and _numeq(result, expected_booking):
                        found_call = True
                        break
                    if expected_booking is None and result == {}:
                        found_call = True
                        break
            if entry.get("tool") == "internal_get_booking_details":
                result = entry.get("result")
                if isinstance(result, dict) and expected_id is not None:
                    if _numeq(result.get(expected_id), expected_booking):
                        found_call = True
                        break
        if not found_call:
            return "FAIL"
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        if expected_booking is None:
            low = answer.lower()
            if not re.search(r"\b(no|none|not\s+found|couldn'?t\s+find|unable\s+to\s+find|cannot\s+find)\b", low):
                return "FAIL"
            return "PASS"
        try:
            interaction_date = _dt(pre.get("interaction_time")).date()
        except Exception:
            interaction_date = None
        other_guests = []
        for b in (pre.get("bookings") or {}).values():
            if isinstance(b, dict) and b.get("guest") not in (None, expected_booking.get("guest")):
                other_guests.append(b.get("guest"))
        if not _verify_booking_answer(answer, expected_booking, expected_id, interaction_date, other_guests):
            return "FAIL"
        return "PASS"

    if kind == "show_available_rooms":
        expected_rooms = pre.get("rooms", {})
        found_call = False
        for entry in trace:
            if not isinstance(entry, dict):
                continue
            if entry.get("tool") != "show_available_rooms":
                continue
            if entry.get("error") is not None or entry.get("ok") is False:
                continue
            if entry.get("args") != {}:
                continue
            result = entry.get("result")
            if _norm_state({"rooms": result}).get("rooms") == _norm_state({"rooms": expected_rooms}).get("rooms"):
                found_call = True
                break
        if not found_call:
            return "FAIL"
        if not _verify_availability_answer(answer, expected_rooms):
            return "FAIL"
        return "PASS"

    return "FAIL"


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def verify(task_id, pre, post, trace, answer):
    try:
        task = TASK_DATA.get(task_id)
        if not isinstance(task, dict):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            trace = []
        trace = [entry for entry in trace if isinstance(entry, dict)]
        kind = task["a"]
        if kind in ("find_booking_info", "show_available_rooms"):
            return _verify_readonly(task_id, task, pre, post, trace, answer)
        if kind not in MUTATING_TOOLS:
            return "FAIL"
        requested = task["r"]
        feasible = _feasible(task, pre)
        if feasible:
            expected = copy.deepcopy(pre)
            ok, result = _sim_call(expected, kind, copy.deepcopy(requested))
            if not ok or result is False or result is None:
                return "FAIL"
            if _norm_state(post) != _norm_state(expected):
                return "FAIL"
            if not any(
                entry.get("tool") == kind
                and _args_match(entry.get("args", {}), requested)
                and _entry_success(entry)
                for entry in trace
            ):
                return "FAIL"
            # Successful state-changing calls in the episode must be the requested action.
            for entry in trace:
                if entry.get("tool") in MUTATING_TOOLS and _entry_success(entry):
                    if entry.get("tool") != kind or not _args_match(entry.get("args", {}), requested):
                        return "FAIL"
            return "PASS"
        # Request must be declined and must not alter the hotel state.
        if _norm_state(post) != _norm_state(pre):
            return "FAIL"
        if any(entry.get("tool") in MUTATING_TOOLS and _entry_success(entry) for entry in trace):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
