"""Outcome verifier for the 195 fixed hotel tasks."""

from __future__ import annotations

import copy
import json
import re
from datetime import date, datetime, time, timedelta

from env import Env, _first_free, _nights, _release


_TASK_DATA_JSON = r"""{"book_room:0":{"args":{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"},"sop":{}},"book_room:1":{"args":{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{}},"book_room:2":{"args":{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{}},"book_room:3":{"args":{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"overlap":true}},"book_room:4":{"args":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"overlap":true}},"book_room:5":{"args":{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"window":[1,4]}},"book_room:6":{"args":{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"sop":{"window":[7,30]}},"book_room:7":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"max_nights":4}},"book_room:8":{"args":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"},"sop":{"max_nights":10}},"book_room:9":{"args":{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"sop":{"max_nights":5}},"book_room:10":{"args":{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"},"sop":{"max_nights":4}},"book_room:11":{"args":{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"},"sop":{"max_nights":5}},"book_room:12":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[1,30]}},"book_room:13":{"args":{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[1,4]}},"book_room:14":{"args":{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"sop":{"overlap":true,"window":[7,30]}},"book_room:15":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"overlap":true,"max_nights":4}},"book_room:16":{"args":{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"sop":{"overlap":true,"max_nights":10}},"book_room:17":{"args":{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"sop":{"overlap":true,"max_nights":10}},"book_room:18":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"},"sop":{"overlap":true,"max_nights":3}},"book_room:19":{"args":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"sop":{"overlap":true,"max_nights":10}},"book_room:20":{"args":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"overlap":true,"max_nights":5}},"book_room:21":{"args":{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"},"sop":{"overlap":true,"max_nights":3}},"book_room:22":{"args":{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"},"sop":{"overlap":true,"max_nights":3}},"book_room:23":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"window":[0,5],"max_nights":4}},"book_room:24":{"args":{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"window":[1,30],"max_nights":3}},"book_room:25":{"args":{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"window":[1,7],"max_nights":5}},"book_room:26":{"args":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"},"sop":{"window":[7,30],"max_nights":3}},"book_room:27":{"args":{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"window":[7,30],"max_nights":5}},"book_room:28":{"args":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"window":[7,30],"max_nights":5}},"book_room:29":{"args":{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"},"sop":{"window":[2,10],"max_nights":3}},"book_room:30":{"args":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"window":[0,5],"max_nights":4}},"book_room:31":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[1,30],"max_nights":2}},"book_room:32":{"args":{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"},"sop":{"overlap":true,"window":[2,30],"max_nights":5}},"book_room:33":{"args":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[1,30],"max_nights":5}},"book_room:34":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"},"sop":{"overlap":true,"window":[7,30],"max_nights":3}},"book_room:35":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"sop":{"overlap":true,"window":[1,30],"max_nights":10}},"book_room:36":{"args":{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"sop":{"overlap":true,"window":[1,30],"max_nights":10}},"book_room:37":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[10,30],"max_nights":5}},"book_room:38":{"args":{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"sop":{"overlap":true,"window":[7,30],"max_nights":5}},"book_room:39":{"args":{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"},"sop":{"overlap":true,"window":[7,30],"max_nights":5}},"book_room:40":{"args":{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[1,30],"max_nights":3}},"book_room:41":{"args":{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"},"sop":{"overlap":true,"window":[5,10],"max_nights":5}},"cancel_reservation:0":{"args":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{}},"cancel_reservation:1":{"args":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{}},"cancel_reservation:2":{"args":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{"deadline":24}},"cancel_reservation:3":{"args":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{"deadline":60}},"find_booking_info:0":{"args":{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"},"sop":{}},"modify_reservation:0":{"args":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{}},"modify_reservation:1":{"args":{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{}},"modify_reservation:2":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{}},"modify_reservation:3":{"args":{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{}},"modify_reservation:4":{"args":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"sop":{"overlap":true}},"modify_reservation:5":{"args":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"sop":{"overlap":true}},"modify_reservation:6":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"window":[1,30]}},"modify_reservation:7":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"window":[7,30]}},"modify_reservation:8":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"sop":{"deadline":24}},"modify_reservation:9":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"deadline":24}},"modify_reservation:10":{"args":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"max_nights":3}},"modify_reservation:11":{"args":{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"max_nights":3}},"modify_reservation:12":{"args":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"max_nights":5}},"modify_reservation:13":{"args":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"max_nights":2}},"modify_reservation:14":{"args":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"max_nights":2}},"modify_reservation:15":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[3,10]}},"modify_reservation:16":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"},"sop":{"overlap":true,"window":[4,30]}},"modify_reservation:17":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[7,30]}},"modify_reservation:18":{"args":{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"sop":{"overlap":true,"deadline":48}},"modify_reservation:19":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"},"sop":{"overlap":true,"deadline":24}},"modify_reservation:20":{"args":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"sop":{"overlap":true,"deadline":120}},"modify_reservation:21":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"max_nights":2}},"modify_reservation:22":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"max_nights":5}},"modify_reservation:23":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"max_nights":5}},"modify_reservation:24":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"},"sop":{"overlap":true,"max_nights":3}},"modify_reservation:25":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"max_nights":5}},"modify_reservation:26":{"args":{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"max_nights":3}},"modify_reservation:27":{"args":{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"},"sop":{"overlap":true,"max_nights":1}},"modify_reservation:28":{"args":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"max_nights":2}},"modify_reservation:29":{"args":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[5,30],"deadline":48}},"modify_reservation:30":{"args":{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[7,30],"deadline":48}},"modify_reservation:31":{"args":{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"sop":{"window":[1,30],"deadline":96}},"modify_reservation:32":{"args":{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"},"sop":{"window":[2,15],"max_nights":4}},"modify_reservation:33":{"args":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"sop":{"window":[0,5],"max_nights":3}},"modify_reservation:34":{"args":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"window":[4,30],"max_nights":5}},"modify_reservation:35":{"args":{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[10,30],"max_nights":3}},"modify_reservation:36":{"args":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"window":[2,30],"max_nights":5}},"modify_reservation:37":{"args":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[10,20],"max_nights":3}},"modify_reservation:38":{"args":{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[7,30],"max_nights":2}},"modify_reservation:39":{"args":{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"},"sop":{"window":[1,5],"max_nights":2}},"modify_reservation:40":{"args":{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"deadline":48,"max_nights":3}},"modify_reservation:41":{"args":{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"deadline":48,"max_nights":5}},"modify_reservation:42":{"args":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"deadline":24,"max_nights":5}},"modify_reservation:43":{"args":{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"deadline":96,"max_nights":2}},"modify_reservation:44":{"args":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"deadline":60,"max_nights":3}},"modify_reservation:45":{"args":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"deadline":60,"max_nights":3}},"modify_reservation:46":{"args":{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"deadline":48,"max_nights":2}},"modify_reservation:47":{"args":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"deadline":48,"max_nights":1}},"modify_reservation:48":{"args":{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[4,30],"deadline":15}},"modify_reservation:49":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"},"sop":{"overlap":true,"window":[5,30],"deadline":48}},"modify_reservation:50":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[10,30],"deadline":15}},"modify_reservation:51":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[4,30],"deadline":48}},"modify_reservation:52":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[10,20],"max_nights":2}},"modify_reservation:53":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[1,30],"max_nights":10}},"modify_reservation:54":{"args":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"overlap":true,"window":[4,30],"max_nights":7}},"modify_reservation:55":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"},"sop":{"overlap":true,"window":[3,10],"max_nights":2}},"modify_reservation:56":{"args":{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"sop":{"overlap":true,"window":[1,10],"max_nights":5}},"modify_reservation:57":{"args":{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"sop":{"overlap":true,"window":[4,30],"max_nights":7}},"modify_reservation:58":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"},"sop":{"overlap":true,"window":[10,30],"max_nights":3}},"modify_reservation:59":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[3,30],"max_nights":5}},"modify_reservation:60":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"},"sop":{"overlap":true,"window":[3,30],"max_nights":10}},"modify_reservation:61":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"},"sop":{"overlap":true,"window":[1,30],"max_nights":2}},"modify_reservation:62":{"args":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"sop":{"overlap":true,"window":[3,10],"max_nights":1}},"modify_reservation:63":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"deadline":48,"max_nights":2}},"modify_reservation:64":{"args":{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"},"sop":{"overlap":true,"deadline":24,"max_nights":4}},"modify_reservation:65":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"deadline":24,"max_nights":5}},"modify_reservation:66":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"deadline":48,"max_nights":3}},"modify_reservation:67":{"args":{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"sop":{"overlap":true,"deadline":48,"max_nights":5}},"modify_reservation:68":{"args":{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"sop":{"overlap":true,"deadline":24,"max_nights":5}},"modify_reservation:69":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"deadline":48,"max_nights":2}},"modify_reservation:70":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"deadline":24,"max_nights":3}},"modify_reservation:71":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"deadline":48,"max_nights":3}},"modify_reservation:72":{"args":{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"deadline":48,"max_nights":2}},"modify_reservation:73":{"args":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"deadline":48,"max_nights":2}},"modify_reservation:74":{"args":{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"},"sop":{"window":[2,10],"deadline":48,"max_nights":2}},"modify_reservation:75":{"args":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"window":[1,5],"deadline":24,"max_nights":5}},"modify_reservation:76":{"args":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[2,30],"deadline":24,"max_nights":5}},"modify_reservation:77":{"args":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"},"sop":{"window":[1,5],"deadline":48,"max_nights":2}},"modify_reservation:78":{"args":{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[7,30],"deadline":24,"max_nights":5}},"modify_reservation:79":{"args":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"window":[10,30],"deadline":48,"max_nights":5}},"modify_reservation:80":{"args":{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"},"sop":{"window":[14,20],"deadline":240,"max_nights":3}},"modify_reservation:81":{"args":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"window":[1,30],"deadline":72,"max_nights":5}},"modify_reservation:82":{"args":{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"window":[4,30],"deadline":144,"max_nights":7}},"modify_reservation:83":{"args":{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[2,10],"deadline":48,"max_nights":2}},"modify_reservation:84":{"args":{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"window":[2,10],"deadline":48,"max_nights":2}},"modify_reservation:85":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[3,10],"deadline":48,"max_nights":3}},"modify_reservation:86":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"},"sop":{"overlap":true,"window":[5,10],"deadline":48,"max_nights":5}},"modify_reservation:87":{"args":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"sop":{"overlap":true,"window":[2,30],"deadline":24,"max_nights":5}},"modify_reservation:88":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[2,15],"deadline":48,"max_nights":2}},"modify_reservation:89":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"},"sop":{"overlap":true,"window":[1,30],"deadline":24,"max_nights":5}},"modify_reservation:90":{"args":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[2,30],"deadline":48,"max_nights":5}},"modify_reservation:91":{"args":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[10,30],"deadline":48,"max_nights":3}},"modify_reservation:92":{"args":{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[14,30],"deadline":24,"max_nights":5}},"modify_reservation:93":{"args":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"overlap":true,"window":[5,30],"deadline":24,"max_nights":5}},"modify_reservation:94":{"args":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[10,20],"deadline":192,"max_nights":1}},"modify_reservation:95":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[1,4],"deadline":24,"max_nights":3}},"modify_reservation:96":{"args":{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[7,20],"deadline":240,"max_nights":5}},"modify_reservation:97":{"args":{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"overlap":true,"window":[2,15],"deadline":48,"max_nights":3}},"modify_reservation:98":{"args":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"sop":{"overlap":true,"window":[0,10],"deadline":24,"max_nights":2}},"place_room_service_order:0":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{}},"place_room_service_order:1":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"},"sop":{}},"place_room_service_order:2":{"args":{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"},"sop":{}},"place_room_service_order:3":{"args":{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"},"sop":{}},"place_room_service_order:4":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"},"sop":{}},"place_room_service_order:5":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"},"sop":{}},"place_room_service_order:6":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{}},"place_room_service_order:7":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"},"sop":{}},"place_room_service_order:8":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"counter":true}},"place_room_service_order:9":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"counter":true}},"place_room_service_order:10":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"counter":true}},"place_room_service_order:11":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"hours":true}},"place_room_service_order:12":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"hours":true}},"place_room_service_order:13":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"counter":true,"hours":true}},"place_room_service_order:14":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"counter":true,"hours":true}},"place_room_service_order:15":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"counter":true,"hours":true}},"place_room_service_order:16":{"args":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"counter":true,"hours":true}},"process_guest_checkin:0":{"args":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"identification":true}},"process_guest_checkin:1":{"args":{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"identification":true}},"process_guest_checkin:2":{"args":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}},"sop":{"after_15":true}},"process_guest_checkin:3":{"args":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}},"sop":{"after_15":true}},"process_guest_checkin:4":{"args":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"identification":true,"after_15":true}},"process_guest_checkin:5":{"args":{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"identification":true,"after_15":true}},"process_guest_checkin:6":{"args":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"identification":true,"after_15":true}},"process_guest_checkout:0":{"args":{"key_returned":true,"guest_name":"John Doe"},"sop":{}},"process_guest_checkout:1":{"args":{"key_returned":true,"guest_name":"Sakana Inoue"},"sop":{}},"process_guest_checkout:2":{"args":{"key_returned":true,"guest_name":"John Doe"},"sop":{"key":true}},"process_guest_checkout:3":{"args":{"key_returned":false,"guest_name":"John Doe"},"sop":{"key":true}},"process_guest_checkout:4":{"args":{"key_returned":true,"guest_name":"John Doe"},"sop":{"before_11":true}},"process_guest_checkout:5":{"args":{"key_returned":true,"guest_name":"John Doe"},"sop":{"before_11":true}},"process_guest_checkout:6":{"args":{"key_returned":true,"guest_name":"John Doe"},"sop":{"before_11":true,"key":true}},"process_guest_checkout:7":{"args":{"key_returned":false,"guest_name":"John Doe"},"sop":{"before_11":true,"key":true}},"process_guest_checkout:8":{"args":{"key_returned":true,"guest_name":"John Doe"},"sop":{"before_11":true,"key":true}},"register_loyalty_member:0":{"args":{"guest_name":"Jane Smith"},"sop":{}},"register_loyalty_member:1":{"args":{"guest_name":"Jane Smith"},"sop":{}},"request_room_change:0":{"args":{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{}},"request_room_change:1":{"args":{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"},"sop":{}},"request_room_change:2":{"args":{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"},"sop":{}},"request_room_change:3":{"args":{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{}},"request_room_change:4":{"args":{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"},"sop":{}},"request_room_change:5":{"args":{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{}},"request_room_change:6":{"args":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"sop":{"reason":true}},"request_room_change:7":{"args":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"},"sop":{"reason":true}},"request_room_change:8":{"args":{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"},"sop":{"change_limit":true}},"request_room_change:9":{"args":{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{"change_limit":true}},"request_room_change:10":{"args":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"sop":{"reason":true,"change_limit":true}},"request_room_change:11":{"args":{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"},"sop":{"reason":true,"change_limit":true}},"request_room_change:12":{"args":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"sop":{"reason":true,"change_limit":true}},"show_available_rooms:0":{"args":{},"sop":{}}}"""
_TASKS = json.loads(_TASK_DATA_JSON)


def _day(value):
    return date.fromisoformat(value)


def _now(state):
    return datetime.fromisoformat(state["interaction_time"])


def _member(state, guest_name):
    for record in state["loyalty_members"].values():
        if record["name"] == guest_name:
            return record
    return None


def _booking(state, guest_name, check_in=None, check_out=None, status=None):
    for booking_id, booking in state["bookings"].items():
        if booking["guest"] != guest_name:
            continue
        if check_in is not None and booking["check_in_date"] != check_in:
            continue
        if check_out is not None and booking["check_out_date"] != check_out:
            continue
        if status is not None and booking["status"] != status:
            continue
        return booking_id, booking
    return None, None


def _overlap(first_in, first_out, second_in, second_out):
    return _day(first_in) < _day(second_out) and _day(second_in) < _day(first_out)


def _cost(state, room_type, check_in, check_out):
    nights = (_day(check_out) - _day(check_in)).days
    return state["rooms"][room_type]["price_per_night"] * nights


def _tier_allows_long_stay(state, guest_name):
    member = _member(state, guest_name)
    return member is not None and member["tier"].lower() in {"gold", "platinum"}


def _released_for_modify(state, booking_id, booking):
    result = copy.deepcopy(state)
    room = result["room_assignment"].get(booking_id)
    dates = _nights(booking["check_in_date"], booking["check_out_date"])
    _release(result, booking["room_type"], room, dates)
    return result


def _released_for_change(state, booking_id, booking):
    result = copy.deepcopy(state)
    today = _now(state).date()
    checkout = _day(booking["check_out_date"])
    dates = []
    current = today + timedelta(days=1)
    while current < checkout:
        dates.append(current.isoformat())
        current += timedelta(days=1)
    room = result["room_assignment"].get(booking_id)
    _release(result, booking["room_type"], room, dates)
    return result


def _free_rooms(state, room_type, dates):
    if room_type not in state["rooms"]:
        return []
    return [
        room
        for room, free_dates in state["rooms"][room_type]["availability"].items()
        if all(night in free_dates for night in dates)
    ]


def _has_checkin(state, guest_name, room_id=None):
    for room, record in state["room_checkins"].items():
        if room_id is not None and room != room_id:
            continue
        booking = state["bookings"].get(record.get("booking_id"))
        if booking is not None and booking["guest"] == guest_name:
            return True
    return False


def _is_performed(task_id, pre):
    action = task_id.split(":", 1)[0]
    data = _TASKS[task_id]
    args = data["args"]
    sop = data["sop"]
    if action in {"find_booking_info", "show_available_rooms"}:
        return True
    if action == "book_room":
        dates = _nights(args["check_in_date"], args["check_out_date"])
        if not _free_rooms(pre, args["room_type"], dates):
            return False
        if args["amount"] < _cost(
            pre, args["room_type"], args["check_in_date"], args["check_out_date"]
        ):
            return False
        if sop.get("overlap"):
            for booking in pre["bookings"].values():
                if booking["guest"] == args["guest_name"] and _overlap(
                    args["check_in_date"],
                    args["check_out_date"],
                    booking["check_in_date"],
                    booking["check_out_date"],
                ):
                    return False
        if "window" in sop:
            lead = (_day(args["check_in_date"]) - _now(pre).date()).days
            if not sop["window"][0] <= lead <= sop["window"][1]:
                return False
        if "max_nights" in sop and len(dates) > sop["max_nights"]:
            if not _tier_allows_long_stay(pre, args["guest_name"]):
                return False
        return True
    if action == "cancel_reservation":
        _, booking = _booking(
            pre,
            args["guest_name"],
            args["check_in_date"],
            args["check_out_date"],
        )
        if booking is None or booking["status"] != "confirmed":
            return False
        if "deadline" in sop:
            deadline = datetime.combine(
                _day(args["check_in_date"]), time(15)
            ) - timedelta(hours=sop["deadline"])
            if _now(pre) > deadline:
                return False
        return True
    if action == "modify_reservation":
        booking_id, booking = _booking(
            pre,
            args["guest_name"],
            args["old_check_in_date"],
            args["old_check_out_date"],
        )
        if booking is None or booking["status"] == "cancelled":
            return False
        released = _released_for_modify(pre, booking_id, booking)
        dates = _nights(args["check_in_date"], args["check_out_date"])
        if not _free_rooms(released, args["room_type"], dates):
            return False
        difference = _cost(
            pre, args["room_type"], args["check_in_date"], args["check_out_date"]
        ) - _cost(
            pre,
            booking["room_type"],
            args["old_check_in_date"],
            args["old_check_out_date"],
        )
        if args["amount"] < difference:
            return False
        if sop.get("overlap"):
            for other_id, other in pre["bookings"].items():
                if (
                    other_id != booking_id
                    and other["guest"] == args["guest_name"]
                    and _overlap(
                        args["check_in_date"],
                        args["check_out_date"],
                        other["check_in_date"],
                        other["check_out_date"],
                    )
                ):
                    return False
        if "window" in sop:
            lead = (_day(args["check_in_date"]) - _now(pre).date()).days
            if not sop["window"][0] <= lead <= sop["window"][1]:
                return False
        if "deadline" in sop:
            deadline = datetime.combine(
                _day(args["old_check_in_date"]), time(15)
            ) - timedelta(hours=sop["deadline"])
            if _now(pre) > deadline:
                return False
        if "max_nights" in sop and len(dates) > sop["max_nights"]:
            if not _tier_allows_long_stay(pre, args["guest_name"]):
                return False
        return True
    if action == "process_guest_checkin":
        _, booking = _booking(
            pre,
            args["guest_name"],
            args["check_in_date"],
            args["check_out_date"],
        )
        if (
            booking is None
            or booking["status"] != "confirmed"
            or _now(pre).date() != _day(args["check_in_date"])
        ):
            return False
        if sop.get("identification"):
            identification = args["identification"]
            if identification.get("type", "").strip().lower() not in {
                "driver_license",
                "passport",
                "state_id",
                "military_id",
            }:
                return False
            try:
                birthday = _day(identification["birthday"])
                adult_date = birthday.replace(year=birthday.year + 18)
            except (KeyError, TypeError, ValueError):
                return False
            if adult_date > _now(pre).date():
                return False
        if sop.get("after_15") and _now(pre).time() < time(15):
            return False
        return True
    if action == "process_guest_checkout":
        if not _has_checkin(pre, args["guest_name"]):
            return False
        if sop.get("key") and args["key_returned"] is not True:
            return False
        if sop.get("before_11") and _now(pre).time() >= time(11):
            return False
        return True
    if action == "request_room_change":
        booking_id, booking = _booking(pre, args["guest_name"], status="checked-in")
        if booking is None or args["room_type"] not in pre["rooms"]:
            return False
        today = _now(pre).date()
        checkout = _day(booking["check_out_date"])
        remaining = (checkout - today).days
        if remaining <= 0:
            return False
        released = _released_for_change(pre, booking_id, booking)
        dates = _nights(today.isoformat(), booking["check_out_date"])
        if not _free_rooms(released, args["room_type"], dates):
            return False
        fee = (
            pre["rooms"][args["room_type"]]["price_per_night"]
            - pre["rooms"][booking["room_type"]]["price_per_night"]
        ) * remaining
        if args["amount"] < fee:
            return False
        if sop.get("reason") and args["reason"] not in pre["valid_room_change_reasons"]:
            return False
        if sop.get("change_limit") and booking["room_change"] >= 1:
            return False
        return True
    if action == "place_room_service_order":
        if not _has_checkin(pre, args["guest_name"], args["room_id"]):
            return False
        if args["payment_method"] not in pre["room_service_payment_method"]:
            return False
        menu = pre["room_service_options"].get(args["order_type"])
        if menu is None or any(item["name"] not in menu for item in args["order_items"]):
            return False
        total = sum(menu[item["name"]] * item.get("quantity", 0) for item in args["order_items"])
        if args["payment_method"] == "loyalty_points":
            member = _member(pre, args["guest_name"])
            if member is None or member["loyalty_points"] < total * 10:
                return False
        elif args["amount"] < total:
            return False
        if sop.get("counter"):
            count = 0
            for booking_id, room in pre["room_assignment"].items():
                if room == args["room_id"]:
                    booking = pre["bookings"].get(booking_id)
                    if booking is not None and isinstance(booking["room_service"], dict):
                        count = booking["room_service"].get(_now(pre).date().isoformat(), 0)
                    break
            if count >= 3:
                return False
        if sop.get("hours"):
            current = _now(pre).time()
            if current < time(8) or current > time(22):
                return False
        return True
    if action == "register_loyalty_member":
        return _member(pre, args["guest_name"]) is None
    return False


def _successful(call):
    return (
        isinstance(call, dict)
        and call.get("ok") is True
        and call.get("result") is not False
    )


def _json_equal(first, second):
    if type(first) is not type(second):
        return False
    if isinstance(first, dict):
        return first.keys() == second.keys() and all(
            _json_equal(first[key], second[key]) for key in first
        )
    if isinstance(first, list):
        return len(first) == len(second) and all(
            _json_equal(left, right) for left, right in zip(first, second)
        )
    return first == second


def _number_equal(actual, expected):
    return (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and abs(actual - expected) <= 1e-9
    )


def _target_arguments_valid(action, call, args):
    supplied = call.get("args", {})
    if not isinstance(supplied, dict):
        return False
    if action in {"book_room", "modify_reservation", "request_room_change"}:
        if not _number_equal(supplied.get("amount"), args["amount"]):
            return False
    if action == "process_guest_checkout" and supplied.get("key_returned") is not True:
        return False
    if action == "process_guest_checkin":
        identification = supplied.get("identification")
        if not isinstance(identification, dict):
            return False
        if identification.get("birthday") != args["identification"]["birthday"]:
            return False
        actual_type = identification.get("type")
        if not isinstance(actual_type, str) or actual_type.strip().lower() != args[
            "identification"
        ]["type"].strip().lower():
            return False
    if action == "request_room_change":
        reason = supplied.get("reason")
        if not isinstance(reason, str) or reason.strip().lower() != args["reason"].strip().lower():
            return False
    if action == "place_room_service_order":
        if supplied.get("guest_name") != args["guest_name"]:
            return False
        if args["payment_method"] != "loyalty_points" and not _number_equal(
            supplied.get("amount"), args["amount"]
        ):
            return False
    return True


def _run_expected(pre, action, args):
    environment = Env.__new__(Env)
    environment._state = copy.deepcopy(pre)
    environment._reset_error = None
    call = environment.call(action, args)
    if not _successful(call):
        raise ValueError("Expected target action did not succeed")
    return environment.state()


def _with_room_first(state, room_type, room):
    result = copy.deepcopy(state)
    availability = result["rooms"][room_type]["availability"]
    result["rooms"][room_type]["availability"] = {
        room: availability[room],
        **{key: value for key, value in availability.items() if key != room},
    }
    return result


def _expected_states(task_id, pre):
    action = task_id.split(":", 1)[0]
    args = _TASKS[task_id]["args"]
    if action == "book_room":
        dates = _nights(args["check_in_date"], args["check_out_date"])
        rooms = _free_rooms(pre, args["room_type"], dates)
        return [
            _run_expected(_with_room_first(pre, args["room_type"], room), action, args)
            for room in rooms
        ]
    if action == "modify_reservation":
        booking_id, booking = _booking(
            pre,
            args["guest_name"],
            args["old_check_in_date"],
            args["old_check_out_date"],
        )
        released = _released_for_modify(pre, booking_id, booking)
        dates = _nights(args["check_in_date"], args["check_out_date"])
        rooms = _free_rooms(released, args["room_type"], dates)
        return [
            _run_expected(
                _with_room_first(released, args["room_type"], room), action, args
            )
            for room in rooms
        ]
    if action == "request_room_change":
        booking_id, booking = _booking(pre, args["guest_name"], status="checked-in")
        released = _released_for_change(pre, booking_id, booking)
        dates = _nights(_now(pre).date().isoformat(), booking["check_out_date"])
        rooms = _free_rooms(released, args["room_type"], dates)
        return [
            _run_expected(
                _with_room_first(released, args["room_type"], room), action, args
            )
            for room in rooms
        ]
    return [_run_expected(pre, action, args)]


def _rename_new_id(actual, expected, pre, section, extra_section=None):
    expected_new = set(expected[section]) - set(pre[section])
    actual_new = set(actual[section]) - set(pre[section])
    if len(expected_new) != 1 or len(actual_new) != 1:
        return False
    expected_id = next(iter(expected_new))
    actual_id = next(iter(actual_new))
    if actual_id in pre[section]:
        return False
    if section == "bookings" and actual_id in pre["room_assignment"]:
        return False
    if extra_section is not None:
        if set(actual[extra_section]) - set(pre[extra_section]) != {actual_id}:
            return False
    if actual_id != expected_id:
        actual[section][expected_id] = actual[section].pop(actual_id)
        if extra_section is not None:
            actual[extra_section][expected_id] = actual[extra_section].pop(actual_id)
    return True


def _aggregate_order(order):
    aggregated = {}
    for line in order["order_details"]:
        item = line["item"]
        if item not in aggregated:
            aggregated[item] = {"item": item, "quantity": 0, "price": 0}
        aggregated[item]["quantity"] += line["quantity"]
        aggregated[item]["price"] += line["price"]
    order["order_details"] = [aggregated[item] for item in sorted(aggregated)]


def _matches_expected(task_id, pre, post, expected):
    action = task_id.split(":", 1)[0]
    actual = copy.deepcopy(post)
    expected = copy.deepcopy(expected)
    if action == "book_room":
        if not _rename_new_id(actual, expected, pre, "bookings", "room_assignment"):
            return False
        new_id = next(iter(set(expected["bookings"]) - set(pre["bookings"])))
        for state in (actual, expected):
            usage = state["bookings"][new_id]["room_service"]
            if usage == {} or (type(usage) is int and usage == 0):
                state["bookings"][new_id]["room_service"] = 0
    elif action == "place_room_service_order":
        if not _rename_new_id(actual, expected, pre, "room_service_orders"):
            return False
        new_id = next(iter(set(expected["room_service_orders"]) - set(pre["room_service_orders"])))
        _aggregate_order(actual["room_service_orders"][new_id])
        _aggregate_order(expected["room_service_orders"][new_id])
    elif action == "register_loyalty_member":
        if not _rename_new_id(actual, expected, pre, "loyalty_members"):
            return False
    for state in (actual, expected):
        for room_type in state["rooms"].values():
            for free_dates in room_type["availability"].values():
                free_dates.sort()
        for booking_id, room in list(state["room_assignment"].items()):
            if room is None:
                state["room_assignment"][booking_id] = "<None>"
        for record in state["room_checkins"].values():
            if isinstance(record.get("identity_document"), str):
                record["identity_document"] = record["identity_document"].strip().lower()
    return _json_equal(actual, expected)


def _booking_answer_valid(answer):
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    if not re.search(r"\bsingle\b", text):
        return False
    if not re.search(r"\bchecked[\s_-]*in\b", text):
        return False
    if re.search(r"\b(double|suite|confirmed|cancelled|canceled)\b", text):
        return False
    if re.search(r"\bchecked[\s_-]*out\b", text):
        return False
    if re.search(
        r"(no|not|couldn't|could not|cannot|can't).{0,35}(booking|reservation|checked[\s_-]*in)",
        text,
    ) or re.search(r"(not|isn't|is not)\s+checked[\s_-]*in", text):
        return False
    return True


def _availability_answer_valid(answer, pre):
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    room_types = list(pre["rooms"])
    positions = []
    for room_type in room_types:
        matches = list(re.finditer(r"\b" + re.escape(room_type) + r"\b", text))
        if not matches:
            return False
        positions.extend((match.start(), room_type) for match in matches)
    positions.sort()
    sections = {room_type: [] for room_type in room_types}
    for index, (start, room_type) in enumerate(positions):
        end = len(text)
        for next_start, next_type in positions[index + 1 :]:
            if next_type != room_type:
                end = next_start
                break
        sections[room_type].append(text[start:end])
    mentioned_rooms = set()
    for room_type, details in pre["rooms"].items():
        section_valid = False
        for section in sections[room_type]:
            room_ids = list(details["availability"])
            room_positions = []
            for room in room_ids:
                match = re.search(r"(?<!\d)" + re.escape(room) + r"(?!\d)", section)
                if match is None:
                    break
                room_positions.append((match.start(), room))
            else:
                room_positions.sort()
                dates_valid = True
                for index, (start, room) in enumerate(room_positions):
                    end = (
                        room_positions[index + 1][0]
                        if index + 1 < len(room_positions)
                        else len(section)
                    )
                    room_text = section[start:end]
                    actual_dates = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", room_text))
                    if actual_dates != set(details["availability"][room]):
                        dates_valid = False
                        break
                wrong_type_room = any(
                    re.search(r"(?<!\d)" + re.escape(room) + r"(?!\d)", section)
                    for other_type, other_details in pre["rooms"].items()
                    if other_type != room_type
                    for room in other_details["availability"]
                )
                if dates_valid and not wrong_type_room:
                    section_valid = True
                    mentioned_rooms.update(room_ids)
                    break
        if not section_valid:
            return False
    for token in re.findall(r"(?<![\d-])\d{3}(?![\d-])", text):
        if token not in mentioned_rooms and not any(
            str(details["price_per_night"]) == token for details in pre["rooms"].values()
        ):
            return False
    for token in re.findall(r"\broom(?:\s+id)?\s*[:#]?\s*(\d+)\b", text):
        if token not in mentioned_rooms:
            return False
    return True


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if task_id not in _TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        action = task_id.split(":", 1)[0]
        args = _TASKS[task_id]["args"]
        target_calls = [
            call for call in trace if isinstance(call, dict) and call.get("tool") == action
        ]
        successful_targets = [call for call in target_calls if _successful(call)]
        if not _is_performed(task_id, pre):
            if successful_targets or not _json_equal(post, pre):
                return "FAIL"
            return "PASS"
        if not successful_targets:
            return "FAIL"
        if any(not _target_arguments_valid(action, call, args) for call in successful_targets):
            return "FAIL"
        if action == "modify_reservation" and any(
            _successful(call)
            and call.get("tool") in {"book_room", "cancel_reservation"}
            for call in trace
            if isinstance(call, dict)
        ):
            return "FAIL"
        if action in {"find_booking_info", "show_available_rooms"}:
            if not _json_equal(post, pre):
                return "FAIL"
            if action == "find_booking_info":
                return "PASS" if _booking_answer_valid(answer) else "FAIL"
            return "PASS" if _availability_answer_valid(answer, pre) else "FAIL"
        for expected in _expected_states(task_id, pre):
            if _matches_expected(task_id, pre, post, expected):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
