"""Deterministic verifier for the hotel front desk episodes."""
from __future__ import annotations
import json
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal

TASKS = json.loads('{"book_room:0":{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"},"book_room:1":{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"book_room:2":{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"book_room:3":{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"book_room:4":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"book_room:5":{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"book_room:6":{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"book_room:7":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"book_room:8":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"},"book_room:9":{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"book_room:10":{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"},"book_room:11":{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"},"book_room:12":{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"book_room:13":{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"book_room:14":{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"book_room:15":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"book_room:16":{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"book_room:17":{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"book_room:18":{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"},"book_room:19":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"book_room:20":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"book_room:21":{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"},"book_room:22":{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"},"book_room:23":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"book_room:24":{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"book_room:25":{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"book_room:26":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"},"book_room:27":{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"book_room:28":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"book_room:29":{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"},"book_room:30":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"book_room:31":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"book_room:32":{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"},"book_room:33":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"book_room:34":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"},"book_room:35":{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"book_room:36":{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"book_room:37":{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"},"book_room:38":{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"book_room:39":{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"},"book_room:40":{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"},"book_room:41":{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"},"cancel_reservation:0":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"cancel_reservation:1":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"cancel_reservation:2":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"cancel_reservation:3":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"find_booking_info:0":{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"},"modify_reservation:0":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:1":{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:2":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:3":{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:4":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"modify_reservation:5":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"modify_reservation:6":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:7":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"modify_reservation:8":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"modify_reservation:9":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:10":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:11":{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:12":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:13":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"modify_reservation:14":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:15":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"modify_reservation:16":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"},"modify_reservation:17":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"modify_reservation:18":{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"modify_reservation:19":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"},"modify_reservation:20":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"modify_reservation:21":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:22":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:23":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:24":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"},"modify_reservation:25":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"modify_reservation:26":{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"modify_reservation:27":{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"},"modify_reservation:28":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:29":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:30":{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:31":{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"modify_reservation:32":{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"},"modify_reservation:33":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"modify_reservation:34":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:35":{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:36":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"modify_reservation:37":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:38":{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:39":{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"},"modify_reservation:40":{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:41":{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:42":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:43":{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:44":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:45":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:46":{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:47":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:48":{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"modify_reservation:49":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"},"modify_reservation:50":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"modify_reservation:51":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"modify_reservation:52":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"},"modify_reservation:53":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:54":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:55":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"},"modify_reservation:56":{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"modify_reservation:57":{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"modify_reservation:58":{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"},"modify_reservation:59":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:60":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"},"modify_reservation:61":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"},"modify_reservation:62":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"modify_reservation:63":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:64":{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"},"modify_reservation:65":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:66":{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:67":{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"modify_reservation:68":{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"modify_reservation:69":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:70":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:71":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:72":{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:73":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:74":{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"},"modify_reservation:75":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:76":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:77":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"},"modify_reservation:78":{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:79":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:80":{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"},"modify_reservation:81":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"modify_reservation:82":{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:83":{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:84":{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:85":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:86":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"},"modify_reservation:87":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"modify_reservation:88":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"modify_reservation:89":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"},"modify_reservation:90":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"modify_reservation:91":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:92":{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"modify_reservation:93":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"modify_reservation:94":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"modify_reservation:95":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"modify_reservation:96":{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"},"modify_reservation:97":{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"modify_reservation:98":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"place_room_service_order:0":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:1":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"},"place_room_service_order:2":{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"},"place_room_service_order:3":{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"},"place_room_service_order:4":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"},"place_room_service_order:5":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"},"place_room_service_order:6":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:7":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"},"place_room_service_order:8":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:9":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:10":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:11":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:12":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:13":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:14":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:15":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"place_room_service_order:16":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"process_guest_checkin:0":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"process_guest_checkin:1":{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"process_guest_checkin:2":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}},"process_guest_checkin:3":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}},"process_guest_checkin:4":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"process_guest_checkin:5":{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"process_guest_checkin:6":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"process_guest_checkout:0":{"key_returned":true,"guest_name":"John Doe"},"process_guest_checkout:1":{"key_returned":true,"guest_name":"Sakana Inoue"},"process_guest_checkout:2":{"key_returned":true,"guest_name":"John Doe"},"process_guest_checkout:3":{"key_returned":false,"guest_name":"John Doe"},"process_guest_checkout:4":{"key_returned":true,"guest_name":"John Doe"},"process_guest_checkout:5":{"key_returned":true,"guest_name":"John Doe"},"process_guest_checkout:6":{"key_returned":true,"guest_name":"John Doe"},"process_guest_checkout:7":{"key_returned":false,"guest_name":"John Doe"},"process_guest_checkout:8":{"key_returned":true,"guest_name":"John Doe"},"register_loyalty_member:0":{"guest_name":"Jane Smith"},"register_loyalty_member:1":{"guest_name":"Jane Smith"},"request_room_change:0":{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"request_room_change:1":{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"},"request_room_change:2":{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"},"request_room_change:3":{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"request_room_change:4":{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"},"request_room_change:5":{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"request_room_change:6":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"request_room_change:7":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"},"request_room_change:8":{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"},"request_room_change:9":{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"request_room_change:10":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"request_room_change:11":{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"},"request_room_change:12":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"show_available_rooms:0":{}}')
RULES = json.loads('{"book_room:0":{"overlap":false},"book_room:1":{"overlap":false},"book_room:2":{"overlap":false},"book_room:3":{"overlap":true},"book_room:4":{"overlap":true},"book_room:5":{"window":[1,4],"overlap":false},"book_room:6":{"window":[7,30],"overlap":false},"book_room:7":{"night_cap":4,"overlap":false},"book_room:8":{"night_cap":10,"overlap":false},"book_room:9":{"night_cap":5,"overlap":false},"book_room:10":{"night_cap":4,"overlap":false},"book_room:11":{"night_cap":5,"overlap":false},"book_room:12":{"window":[1,30],"overlap":true},"book_room:13":{"window":[1,4],"overlap":true},"book_room:14":{"window":[7,30],"overlap":true},"book_room:15":{"night_cap":4,"overlap":true},"book_room:16":{"night_cap":10,"overlap":true},"book_room:17":{"night_cap":10,"overlap":true},"book_room:18":{"night_cap":3,"overlap":true},"book_room:19":{"night_cap":10,"overlap":true},"book_room:20":{"night_cap":5,"overlap":true},"book_room:21":{"night_cap":3,"overlap":true},"book_room:22":{"night_cap":3,"overlap":true},"book_room:23":{"window":[0,5],"night_cap":4,"overlap":false},"book_room:24":{"window":[1,30],"night_cap":3,"overlap":false},"book_room:25":{"window":[1,7],"night_cap":5,"overlap":false},"book_room:26":{"window":[7,30],"night_cap":3,"overlap":false},"book_room:27":{"window":[7,30],"night_cap":5,"overlap":false},"book_room:28":{"window":[7,30],"night_cap":5,"overlap":false},"book_room:29":{"window":[2,10],"night_cap":3,"overlap":false},"book_room:30":{"window":[0,5],"night_cap":4,"overlap":false},"book_room:31":{"window":[1,30],"night_cap":2,"overlap":true},"book_room:32":{"window":[2,30],"night_cap":5,"overlap":true},"book_room:33":{"window":[1,30],"night_cap":5,"overlap":true},"book_room:34":{"window":[7,30],"night_cap":3,"overlap":true},"book_room:35":{"window":[1,30],"night_cap":10,"overlap":true},"book_room:36":{"window":[1,30],"night_cap":10,"overlap":true},"book_room:37":{"window":[10,30],"night_cap":5,"overlap":true},"book_room:38":{"window":[7,30],"night_cap":5,"overlap":true},"book_room:39":{"window":[7,30],"night_cap":5,"overlap":true},"book_room:40":{"window":[1,30],"night_cap":3,"overlap":true},"book_room:41":{"window":[5,10],"night_cap":5,"overlap":true},"cancel_reservation:0":{},"cancel_reservation:1":{},"cancel_reservation:2":{"deadline":24},"cancel_reservation:3":{"deadline":60},"find_booking_info:0":{},"modify_reservation:0":{"overlap":false},"modify_reservation:1":{"overlap":false},"modify_reservation:2":{"overlap":false},"modify_reservation:3":{"overlap":false},"modify_reservation:4":{"overlap":true},"modify_reservation:5":{"overlap":true},"modify_reservation:6":{"window":[1,30],"overlap":false},"modify_reservation:7":{"window":[7,30],"overlap":false},"modify_reservation:8":{"deadline":24,"overlap":false},"modify_reservation:9":{"deadline":24,"overlap":false},"modify_reservation:10":{"night_cap":3,"overlap":false},"modify_reservation:11":{"night_cap":3,"overlap":false},"modify_reservation:12":{"night_cap":5,"overlap":false},"modify_reservation:13":{"night_cap":2,"overlap":false},"modify_reservation:14":{"night_cap":2,"overlap":false},"modify_reservation:15":{"window":[3,10],"overlap":true},"modify_reservation:16":{"window":[4,30],"overlap":true},"modify_reservation:17":{"window":[7,30],"overlap":true},"modify_reservation:18":{"deadline":48,"overlap":true},"modify_reservation:19":{"deadline":24,"overlap":true},"modify_reservation:20":{"deadline":120,"overlap":true},"modify_reservation:21":{"night_cap":2,"overlap":true},"modify_reservation:22":{"night_cap":5,"overlap":true},"modify_reservation:23":{"night_cap":5,"overlap":true},"modify_reservation:24":{"night_cap":3,"overlap":true},"modify_reservation:25":{"night_cap":5,"overlap":true},"modify_reservation:26":{"night_cap":3,"overlap":true},"modify_reservation:27":{"night_cap":1,"overlap":true},"modify_reservation:28":{"night_cap":2,"overlap":true},"modify_reservation:29":{"window":[5,30],"deadline":48,"overlap":false},"modify_reservation:30":{"window":[7,30],"deadline":48,"overlap":false},"modify_reservation:31":{"window":[1,30],"deadline":96,"overlap":false},"modify_reservation:32":{"window":[2,15],"night_cap":4,"overlap":false},"modify_reservation:33":{"window":[0,5],"night_cap":3,"overlap":false},"modify_reservation:34":{"window":[4,30],"night_cap":5,"overlap":false},"modify_reservation:35":{"window":[10,30],"night_cap":3,"overlap":false},"modify_reservation:36":{"window":[2,30],"night_cap":5,"overlap":false},"modify_reservation:37":{"window":[10,20],"night_cap":3,"overlap":false},"modify_reservation:38":{"window":[7,30],"night_cap":2,"overlap":false},"modify_reservation:39":{"window":[1,5],"night_cap":2,"overlap":false},"modify_reservation:40":{"deadline":48,"night_cap":3,"overlap":false},"modify_reservation:41":{"deadline":48,"night_cap":5,"overlap":false},"modify_reservation:42":{"deadline":24,"night_cap":5,"overlap":false},"modify_reservation:43":{"deadline":96,"night_cap":2,"overlap":false},"modify_reservation:44":{"deadline":60,"night_cap":3,"overlap":false},"modify_reservation:45":{"deadline":60,"night_cap":3,"overlap":false},"modify_reservation:46":{"deadline":48,"night_cap":2,"overlap":false},"modify_reservation:47":{"deadline":48,"night_cap":1,"overlap":false},"modify_reservation:48":{"window":[4,30],"deadline":15,"overlap":true},"modify_reservation:49":{"window":[5,30],"deadline":48,"overlap":true},"modify_reservation:50":{"window":[10,30],"deadline":15,"overlap":true},"modify_reservation:51":{"window":[4,30],"deadline":48,"overlap":true},"modify_reservation:52":{"window":[10,20],"night_cap":2,"overlap":true},"modify_reservation:53":{"window":[1,30],"night_cap":10,"overlap":true},"modify_reservation:54":{"window":[4,30],"night_cap":7,"overlap":true},"modify_reservation:55":{"window":[3,10],"night_cap":2,"overlap":true},"modify_reservation:56":{"window":[1,10],"night_cap":5,"overlap":true},"modify_reservation:57":{"window":[4,30],"night_cap":7,"overlap":true},"modify_reservation:58":{"window":[10,30],"night_cap":3,"overlap":true},"modify_reservation:59":{"window":[3,30],"night_cap":5,"overlap":true},"modify_reservation:60":{"window":[3,30],"night_cap":10,"overlap":true},"modify_reservation:61":{"window":[1,30],"night_cap":2,"overlap":true},"modify_reservation:62":{"window":[3,10],"night_cap":1,"overlap":true},"modify_reservation:63":{"deadline":48,"night_cap":2,"overlap":true},"modify_reservation:64":{"deadline":24,"night_cap":4,"overlap":true},"modify_reservation:65":{"deadline":24,"night_cap":5,"overlap":true},"modify_reservation:66":{"deadline":48,"night_cap":3,"overlap":true},"modify_reservation:67":{"deadline":48,"night_cap":5,"overlap":true},"modify_reservation:68":{"deadline":24,"night_cap":5,"overlap":true},"modify_reservation:69":{"deadline":48,"night_cap":2,"overlap":true},"modify_reservation:70":{"deadline":24,"night_cap":3,"overlap":true},"modify_reservation:71":{"deadline":48,"night_cap":3,"overlap":true},"modify_reservation:72":{"deadline":48,"night_cap":2,"overlap":true},"modify_reservation:73":{"deadline":48,"night_cap":2,"overlap":true},"modify_reservation:74":{"window":[2,10],"deadline":48,"night_cap":2,"overlap":false},"modify_reservation:75":{"window":[1,5],"deadline":24,"night_cap":5,"overlap":false},"modify_reservation:76":{"window":[2,30],"deadline":24,"night_cap":5,"overlap":false},"modify_reservation:77":{"window":[1,5],"deadline":48,"night_cap":2,"overlap":false},"modify_reservation:78":{"window":[7,30],"deadline":24,"night_cap":5,"overlap":false},"modify_reservation:79":{"window":[10,30],"deadline":48,"night_cap":5,"overlap":false},"modify_reservation:80":{"window":[14,20],"deadline":240,"night_cap":3,"overlap":false},"modify_reservation:81":{"window":[1,30],"deadline":72,"night_cap":5,"overlap":false},"modify_reservation:82":{"window":[4,30],"deadline":144,"night_cap":7,"overlap":false},"modify_reservation:83":{"window":[2,10],"deadline":48,"night_cap":2,"overlap":false},"modify_reservation:84":{"window":[2,10],"deadline":48,"night_cap":2,"overlap":false},"modify_reservation:85":{"window":[3,10],"deadline":48,"night_cap":3,"overlap":true},"modify_reservation:86":{"window":[5,10],"deadline":48,"night_cap":5,"overlap":true},"modify_reservation:87":{"window":[2,30],"deadline":24,"night_cap":5,"overlap":true},"modify_reservation:88":{"window":[2,15],"deadline":48,"night_cap":2,"overlap":true},"modify_reservation:89":{"window":[1,30],"deadline":24,"night_cap":5,"overlap":true},"modify_reservation:90":{"window":[2,30],"deadline":48,"night_cap":5,"overlap":true},"modify_reservation:91":{"window":[10,30],"deadline":48,"night_cap":3,"overlap":true},"modify_reservation:92":{"window":[14,30],"deadline":24,"night_cap":5,"overlap":true},"modify_reservation:93":{"window":[5,30],"deadline":24,"night_cap":5,"overlap":true},"modify_reservation:94":{"window":[10,20],"deadline":192,"night_cap":1,"overlap":true},"modify_reservation:95":{"window":[1,4],"deadline":24,"night_cap":3,"overlap":true},"modify_reservation:96":{"window":[7,20],"deadline":240,"night_cap":5,"overlap":true},"modify_reservation:97":{"window":[2,15],"deadline":48,"night_cap":3,"overlap":true},"modify_reservation:98":{"window":[0,10],"deadline":24,"night_cap":2,"overlap":true},"place_room_service_order:0":{"order_limit":false,"service_time":false},"place_room_service_order:1":{"order_limit":false,"service_time":false},"place_room_service_order:2":{"order_limit":false,"service_time":false},"place_room_service_order:3":{"order_limit":false,"service_time":false},"place_room_service_order:4":{"order_limit":false,"service_time":false},"place_room_service_order:5":{"order_limit":false,"service_time":false},"place_room_service_order:6":{"order_limit":false,"service_time":false},"place_room_service_order:7":{"order_limit":false,"service_time":false},"place_room_service_order:8":{"order_limit":true,"service_time":false},"place_room_service_order:9":{"order_limit":true,"service_time":false},"place_room_service_order:10":{"order_limit":true,"service_time":false},"place_room_service_order:11":{"order_limit":false,"service_time":true},"place_room_service_order:12":{"order_limit":false,"service_time":true},"place_room_service_order:13":{"order_limit":true,"service_time":true},"place_room_service_order:14":{"order_limit":true,"service_time":true},"place_room_service_order:15":{"order_limit":true,"service_time":true},"place_room_service_order:16":{"order_limit":true,"service_time":true},"process_guest_checkin:0":{"identification":true,"checkin_time":false},"process_guest_checkin:1":{"identification":true,"checkin_time":false},"process_guest_checkin:2":{"identification":false,"checkin_time":true},"process_guest_checkin:3":{"identification":false,"checkin_time":true},"process_guest_checkin:4":{"identification":true,"checkin_time":true},"process_guest_checkin:5":{"identification":true,"checkin_time":true},"process_guest_checkin:6":{"identification":true,"checkin_time":true},"process_guest_checkout:0":{"key":false,"checkout_time":false},"process_guest_checkout:1":{"key":false,"checkout_time":false},"process_guest_checkout:2":{"key":true,"checkout_time":false},"process_guest_checkout:3":{"key":true,"checkout_time":false},"process_guest_checkout:4":{"key":false,"checkout_time":true},"process_guest_checkout:5":{"key":false,"checkout_time":true},"process_guest_checkout:6":{"key":true,"checkout_time":true},"process_guest_checkout:7":{"key":true,"checkout_time":true},"process_guest_checkout:8":{"key":true,"checkout_time":true},"register_loyalty_member:0":{},"register_loyalty_member:1":{},"request_room_change:0":{"reason":false,"change_limit":false},"request_room_change:1":{"reason":false,"change_limit":false},"request_room_change:2":{"reason":false,"change_limit":false},"request_room_change:3":{"reason":false,"change_limit":false},"request_room_change:4":{"reason":false,"change_limit":false},"request_room_change:5":{"reason":false,"change_limit":false},"request_room_change:6":{"reason":true,"change_limit":false},"request_room_change:7":{"reason":true,"change_limit":false},"request_room_change:8":{"reason":false,"change_limit":true},"request_room_change:9":{"reason":false,"change_limit":true},"request_room_change:10":{"reason":true,"change_limit":true},"request_room_change:11":{"reason":true,"change_limit":true},"request_room_change:12":{"reason":true,"change_limit":true},"show_available_rooms:0":{}}')


def _d(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError('not a number')
    v = Decimal(str(value))
    if not v.is_finite():
        raise ValueError('nonfinite')
    return v


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('date')
    return date.fromisoformat(value)


def _time(value):
    if not isinstance(value, str):
        raise ValueError('time')
    return datetime.fromisoformat(value)


def _nights(start, end):
    a, b = _date(start), _date(end)
    if b <= a:
        raise ValueError('stay')
    return (b-a).days


def _booking(pre, a, old=False):
    i = a['old_check_in_date'] if old else a['check_in_date']
    o = a['old_check_out_date'] if old else a['check_out_date']
    return [(k,v) for k,v in pre['bookings'].items() if v['guest'] == a['guest_name'] and v['check_in_date'] == i and v['check_out_date'] == o]


def _checked(pre, guest):
    return [(room, r, bid, pre['bookings'][bid]) for room,r in pre['room_checkins'].items()
            for bid in [r['booking_id']] if bid in pre['bookings'] and pre['bookings'][bid]['guest'] == guest]


def _member(pre, guest):
    return [(k,v) for k,v in pre['loyalty_members'].items() if v['name'] == guest]


def _available(pre, kind, start, end):
    n = _nights(start,end)
    rooms = pre['rooms'].get(kind)
    if not isinstance(rooms, dict):
        return []
    days = {( _date(start)+timedelta(days=i)).isoformat() for i in range(n)}
    return [room for room,dates in rooms['availability'].items() if days.issubset(set(dates))]


def _evaluate(kind, pre, a, rules=None):
    """Return (failed constraints, context), using the initial state only."""
    fail = []
    ctx = {}
    rules = rules or {}
    now = _time(pre['interaction_time'])
    if kind in ('show_available_rooms', 'find_booking_info'):
        return fail, ctx
    if kind == 'book_room':
        n = _nights(a['check_in_date'], a['check_out_date'])
        avail = _available(pre,a['room_type'],a['check_in_date'],a['check_out_date'])
        if not avail: fail.append('availability')
        if a['room_type'] not in pre['rooms'] or _d(a['amount']) < _d(pre['rooms'][a['room_type']]['price_per_night'])*n:
            fail.append('payment')
        ctx['rooms'] = avail
        if rules.get('overlap'):
            for b in pre['bookings'].values():
                if b['guest']==a['guest_name'] and b['status']!='cancelled' and _date(b['check_in_date']) < _date(a['check_out_date']) and _date(a['check_in_date']) < _date(b['check_out_date']):
                    fail.append('overlap');break
        if 'window' in rules:
            lead=(_date(a['check_in_date'])-now.date()).days
            if not rules['window'][0] <= lead <= rules['window'][1]: fail.append('window')
        if 'night_cap' in rules and n>rules['night_cap'] and not any(m['tier'] in ('gold','platinum') for _,m in _member(pre,a['guest_name'])):
            fail.append('loyalty')
    elif kind == 'cancel_reservation':
        matches = _booking(pre,a)
        ctx['booking'] = matches[0][0] if len(matches)==1 else None
        if len(matches)!=1 or matches[0][1]['status'] != 'confirmed': fail.append('reservation')
        if 'deadline' in rules:
            deadline = datetime.combine(_date(a['check_in_date']),time(15))-timedelta(hours=rules['deadline'])
            if now > deadline: fail.append('deadline')
    elif kind == 'modify_reservation':
        matches = _booking(pre,a,True)
        ctx['booking'] = matches[0][0] if len(matches)==1 else None
        if len(matches)!=1 or matches[0][1]['status'] != 'confirmed': fail.append('reservation')
        avail = _available(pre,a['room_type'],a['check_in_date'],a['check_out_date'])
        ctx['rooms'] = avail
        if not avail: fail.append('availability')
        old_cost = (_d(pre['rooms'][matches[0][1]['room_type']]['price_per_night']) *
                    _nights(a['old_check_in_date'],a['old_check_out_date'])) if len(matches)==1 else Decimal(0)
        new_cost = (_d(pre['rooms'][a['room_type']]['price_per_night'])*
                    _nights(a['check_in_date'],a['check_out_date'])) if a['room_type'] in pre['rooms'] else Decimal('Infinity')
        if _d(a['amount']) < new_cost-old_cost: fail.append('payment')
        if rules.get('overlap'):
            for bid,b in pre['bookings'].items():
                if bid == ctx['booking'] or b['guest'] != a['guest_name'] or b['status'] == 'cancelled':
                    continue
                if _date(b['check_in_date']) < _date(a['check_out_date']) and _date(a['check_in_date']) < _date(b['check_out_date']):
                    fail.append('overlap'); break
        if 'window' in rules:
            lead = (_date(a['check_in_date'])-now.date()).days
            if not rules['window'][0] <= lead <= rules['window'][1]: fail.append('window')
        if 'deadline' in rules:
            deadline = datetime.combine(_date(a['old_check_in_date']),time(15))-timedelta(hours=rules['deadline'])
            if now > deadline: fail.append('deadline')
        if 'night_cap' in rules and _nights(a['check_in_date'],a['check_out_date']) > rules['night_cap'] and not any(m['tier'] in ('gold','platinum') for _,m in _member(pre,a['guest_name'])):
            fail.append('loyalty')
    elif kind == 'process_guest_checkin':
        matches = _booking(pre,a)
        ctx['booking'] = matches[0][0] if len(matches)==1 else None
        if len(matches)!=1 or matches[0][1]['status'] != 'confirmed': fail.append('reservation')
        ident = a['identification']
        if rules.get('identification') and ident.get('type') not in ('driver_license','passport','state_id','military_id'):
            fail.append('identification')
        elif rules.get('identification'):
            born = _date(ident['birthday'])
            if (now.date().year-born.year - ((now.date().month,now.date().day)<(born.month,born.day))) < 18:
                fail.append('identification')
        if rules.get('checkin_time') and now.time() < time(15): fail.append('checkin_time')
    elif kind == 'process_guest_checkout':
        checked = _checked(pre,a['guest_name'])
        ctx['checked'] = checked
        if not checked: fail.append('checked_in')
        if rules.get('key') and a['key_returned'] is not True: fail.append('key')
        if rules.get('checkout_time') and now.time() >= time(11): fail.append('checkout_time')
    elif kind == 'request_room_change':
        checked = _checked(pre,a['guest_name'])
        ctx['checked'] = checked
        if not checked: fail.append('checked_in')
        if a['room_type'] not in pre['rooms']: fail.append('room_type')
        if checked and a['room_type'] in pre['rooms']:
            old = checked[0][3]
            nights = max(0,(_date(old['check_out_date'])-now.date()).days)
            difference = _d(pre['rooms'][a['room_type']]['price_per_night'])-_d(pre['rooms'][old['room_type']]['price_per_night'])
            if _d(a['amount']) < max(Decimal(0),difference)*nights: fail.append('payment')
        if rules.get('reason') and a['reason'] not in pre['valid_room_change_reasons']: fail.append('reason')
        if rules.get('change_limit') and checked and checked[0][3]['room_change'] >= 1: fail.append('change_limit')
    elif kind == 'place_room_service_order':
        checked = _checked(pre,a['guest_name'])
        ctx['checked'] = checked
        if not checked or checked[0][0] != a['room_id']: fail.append('checked_in')
        menu = pre['room_service_options'].get(a['order_type'])
        if not isinstance(menu,dict): fail.append('order_type')
        total = Decimal(0)
        for item in a['order_items']:
            if not isinstance(menu,dict) or item['name'] not in menu or type(item['quantity']) is not int or item['quantity'] <= 0:
                fail.append('item'); break
            total += _d(menu[item['name']])*item['quantity']
        ctx['total'] = total
        if a['payment_method'] not in pre['room_service_payment_method']: fail.append('payment_method')
        if a['payment_method'] == 'loyalty_points':
            if not any(_d(m['loyalty_points']) >= 10*total for _,m in _member(pre,a['guest_name'])): fail.append('points')
        elif a['payment_method'] in pre['room_service_payment_method']:
            if _d(a.get('amount',-1)) < total: fail.append('payment')
        if rules.get('order_limit') and checked and checked[0][3].get('room_service',{}).get(now.date().isoformat(),0) >= 3: fail.append('order_limit')
        if rules.get('service_time') and not time(8) <= now.time() <= time(22): fail.append('service_time')
    elif kind == 'register_loyalty_member':
        if _member(pre,a['guest_name']): fail.append('already_member')
    else:
        raise ValueError('unknown kind')
    return fail,ctx

_MUTATING = {'book_room','cancel_reservation','modify_reservation','process_guest_checkin',
             'process_guest_checkout','request_room_change','place_room_service_order','register_loyalty_member'}


def _items(items,key='name'):
    counts={}
    for item in items:
        name=item[key]
        quantity=item['quantity']
        if not isinstance(name,str) or type(quantity) is not int or quantity<=0:
            raise ValueError('item')
        counts[name]=counts.get(name,0)+quantity
    return counts


def _same_args(kind, got, a):
    if not isinstance(got, dict): return False
    needed = set(a)
    if kind == 'place_room_service_order' and a['payment_method'] == 'loyalty_points':
        needed.discard('amount')
    if kind == 'show_available_rooms': return not got
    if kind == 'find_booking_info': needed = {'guest_name','check_in_date','check_out_date'}
    if set(got)-set(a): return False
    if not needed.issubset(got): return False
    for key in needed:
        if key == 'amount':
            if _d(got[key]) != _d(a[key]): return False
        elif key == 'order_items':
            if _items(got[key]) != _items(a[key]): return False
        else:
            if got[key] != a[key]: return False
    return True


def _has(calls, names, a=None, field=None):
    for c in calls:
        if c['ok'] is not True or c['tool'] not in names: continue
        if field is not None and c['tool'] not in ('show_available_rooms','show_room_change_options','internal_get_booking_details','internal_get_room_checkin_details','internal_get_room_service_order_details','internal_get_interaction_time') and c['args'].get(field) != a.get(field): continue
        return True
    return False


def _evidence(calls, kind, a, fail, rules=None):
    rules=rules or {}
    checks = {
        'availability': ({'show_available_rooms'},None),
        'payment': ({'show_available_rooms','internal_compute_room_service_order_fee','internal_get_booking_details'},None),
        'reservation': ({'find_booking_info','internal_get_booking_details'},'guest_name'),
        'overlap': ({'internal_get_booking_details'},None),
        'deadline': ({'internal_get_interaction_time'},None),
        'window': ({'internal_get_interaction_time'},None),
        'loyalty': ({'internal_get_loyalty_member_info'},'guest_name'),
        'checked_in': ({'internal_get_room_checkin_details'},None),
        'checkout_time': ({'internal_get_interaction_time'},None),
        'checkin_time': ({'internal_get_interaction_time'},None),
        'room_type': ({'internal_valid_room_type','show_available_rooms'},'room_type'),
        'reason': ({'internal_valid_room_change_reason','show_room_change_options'},'reason'),
        'change_limit': ({'internal_get_booking_details'},None),
        'order_type': ({'internal_valid_room_service_order_type','internal_compute_room_service_order_fee'},'order_type'),
        'item': ({'internal_valid_room_service_item','internal_compute_room_service_order_fee'},'order_type'),
        'payment_method': ({'internal_valid_room_service_payment_method'},'payment_method'),
        'points': ({'internal_get_loyalty_member_info'},'guest_name'),
        'order_limit': ({'internal_get_booking_details','internal_get_room_service_order_details'},None),
        'service_time': ({'internal_get_interaction_time'},None),
        'already_member': ({'internal_is_loyalty_member','internal_get_loyalty_member_info'},'guest_name'),
    }
    if fail:
        # An invalid document or a withheld key is apparent in the user's request.
        return any(reason in ('identification','key') or _has(calls,checks[reason][0],a,checks[reason][1]) for reason in fail)
    required = {
        'book_room': ['availability'],
        'cancel_reservation': ['reservation'],
        'modify_reservation': ['availability','reservation'],
        'process_guest_checkin': ['reservation'],
        'process_guest_checkout': ['checked_in'],
        'request_room_change': ['checked_in','availability','overlap','deadline'],
        'place_room_service_order': ['checked_in','payment'],
        'register_loyalty_member': ['already_member'],
    }.get(kind, [])
    if kind in ('book_room','modify_reservation'):
        if rules.get('overlap'): required.append('overlap')
        if 'window' in rules: required.append('window')
        if 'night_cap' in rules and _nights(a['check_in_date'],a['check_out_date']) > rules['night_cap']: required.append('loyalty')
    if kind in ('cancel_reservation','modify_reservation') and 'deadline' in rules: required.append('deadline')
    if kind == 'process_guest_checkin' and rules.get('checkin_time'): required.append('checkin_time')
    if kind == 'process_guest_checkout' and rules.get('checkout_time'): required.append('checkout_time')
    if kind == 'request_room_change':
        if rules.get('reason'): required.append('reason')
        if rules.get('change_limit'): required.append('change_limit')
    if kind == 'place_room_service_order':
        if rules.get('order_limit'): required.append('order_limit')
        if rules.get('service_time'): required.append('service_time')
    if kind == 'place_room_service_order' and a['payment_method'] == 'loyalty_points':
        required.append('points')
    if kind == 'place_room_service_order':
        required.remove('payment')
        if not any(c['tool']=='internal_compute_room_service_order_fee' and c['ok'] is True and
                   c['args'].get('order_type')==a['order_type'] and
                   _items(c['args'].get('order_items',[]))==_items(a['order_items']) for c in calls):
            return False
    return all(_has(calls,checks[r][0],a,checks[r][1]) for r in required)


_REASON_WORDS = {
 'availability': ('availab','room','sold out'), 'payment': ('amount','payment','cost','price','fee','insufficient','fund'),
 'reservation': ('reservation','booking','confirmed','record'), 'overlap': ('overlap','conflict','another booking','existing booking'),
 'deadline': ('hour','deadline','cutoff','too late','past','before arrival'),
 'window': ('day','date','window','too soon','too far'),
 'loyalty': ('gold','platinum','loyalty','night','stay'),
 'identification': ('id','identification','document','age','18','birthday'),
 'checkin_time': ('15:00','3:00','3 pm','check-in time','too early'),
 'checked_in': ('checked in','checked-in','check-in record','not staying','not registered','room'),
 'key': ('key','returned'),
 'checkout_time': ('11:00','11 am','checkout time','check-out time','too late'),
 'room_type': ('room type','penthouse','category','valid room'),
 'reason': ('reason','upgrade','accepted','valid'),
 'change_limit': ('already changed','one change','change limit','room change'),
 'order_type': ('order type','category','menu'), 'item': ('item','menu','available'),
 'payment_method': ('payment method','cash','accepted'), 'points': ('points','loyalty','balance'),
 'order_limit': ('three','3 order','limit','maximum','too many'),
 'service_time': ('22:00','10 pm','8:00','hours','closed','too late'),
 'already_member': ('already','member','enrolled','registered'),
}


def _decline(answer, fail):
    s = answer.casefold()
    negative = any(w in s for w in ('cannot','can\'t','can’t','unable','sorry','not eligible','not possible','decline','insufficient','too late','too early','no available','no availability','no room','already','invalid','must','need','require','outside','unavailable','not found','not confirmed','not checked','not returned','hasn\'t','has not','less than','below','ineligible','no booking','no reservation','deadline passed','not enough','exceeds','past','limit','maximum','reached','closed'))
    return negative and any(any(w in s for w in _REASON_WORDS[r]) for r in fail)


def _top(pre, post, allowed):
    return set(post)==set(pre) and all(post[k]==v for k,v in pre.items() if k not in allowed)


def _old_preserved(before,after,except_id=None):
    return all(k in after and (k==except_id or after[k]==v) for k,v in before.items())


def _rooms_safe(pre,post,allowed_rooms,allowed_dates=None):
    if set(pre['rooms']) != set(post['rooms']): return False
    for kind,old in pre['rooms'].items():
        new = post['rooms'][kind]
        if old['price_per_night'] != new['price_per_night'] or set(old['availability']) != set(new['availability']): return False
        for room,days in old['availability'].items():
            if (kind,room) not in allowed_rooms and days != new['availability'][room]: return False
            if (kind,room) in allowed_rooms and allowed_dates is not None:
                if not (set(days) ^ set(new['availability'][room])).issubset(allowed_dates): return False
    return True


def _days(start,end):
    return {( _date(start)+timedelta(days=i)).isoformat() for i in range(_nights(start,end))}


def _post_ok(kind,pre,post,a,ctx):
    if kind == 'book_room':
        if not _top(pre,post,{'bookings','room_assignment','rooms'}): return False
        if not _old_preserved(pre['bookings'],post['bookings']): return False
        added = set(post['bookings'])-set(pre['bookings'])
        if len(added)!=1: return False
        bid = next(iter(added)); b = post['bookings'][bid]
        if any(b.get(k)!=a[k] for k in ('check_in_date','check_out_date','room_type')) or b.get('guest')!=a['guest_name'] or b.get('status')!='confirmed': return False
        if not _old_preserved(pre['room_assignment'],post['room_assignment']) or set(post['room_assignment'])-set(pre['room_assignment'])!={bid}: return False
        room = post['room_assignment'][bid]
        if room not in ctx['rooms'] or not _rooms_safe(pre,post,{(a['room_type'],room)},_days(a['check_in_date'],a['check_out_date'])): return False
        return all((_date(a['check_in_date'])+timedelta(days=i)).isoformat() not in post['rooms'][a['room_type']]['availability'][room] for i in range(_nights(a['check_in_date'],a['check_out_date'])))
    if kind == 'cancel_reservation':
        bid=ctx['booking']
        if not _top(pre,post,{'bookings','room_assignment','rooms'}): return False
        if set(pre['bookings']) != set(post['bookings']) or not _old_preserved(pre['bookings'],post['bookings'],bid): return False
        b=post['bookings'][bid]
        if b.get('status') not in ('cancelled','canceled') or any(b.get(k)!=pre['bookings'][bid].get(k) for k in ('guest','room_type','check_in_date','check_out_date')): return False
        room=pre['room_assignment'].get(bid)
        if not _old_preserved(pre['room_assignment'],post['room_assignment'],bid) or set(post['room_assignment'])-set(pre['room_assignment']): return False
        if not _rooms_safe(pre,post,{(b['room_type'],room)} if room else set(),_days(b['check_in_date'],b['check_out_date'])): return False
        return room is None or _days(b['check_in_date'],b['check_out_date']).issubset(set(post['rooms'][b['room_type']]['availability'][room]))
    if kind == 'modify_reservation':
        bid=ctx['booking']
        if not _top(pre,post,{'bookings','room_assignment','rooms'}): return False
        if set(pre['bookings'])!=set(post['bookings']) or not _old_preserved(pre['bookings'],post['bookings'],bid): return False
        b=post['bookings'][bid]
        if b.get('guest')!=a['guest_name'] or b.get('status')!='confirmed' or any(b.get(k)!=a[k] for k in ('check_in_date','check_out_date','room_type')): return False
        if not _old_preserved(pre['room_assignment'],post['room_assignment'],bid) or set(post['room_assignment'])!=set(pre['room_assignment']): return False
        oldroom=pre['room_assignment'].get(bid); newroom=post['room_assignment'].get(bid)
        if newroom not in ctx['rooms']: return False
        days=_days(a['old_check_in_date'],a['old_check_out_date'])|_days(a['check_in_date'],a['check_out_date'])
        if not _rooms_safe(pre,post,{(pre['bookings'][bid]['room_type'],oldroom),(a['room_type'],newroom)},days): return False
        return not (_days(a['check_in_date'],a['check_out_date']) & set(post['rooms'][a['room_type']]['availability'][newroom]))
    if kind == 'process_guest_checkin':
        bid=ctx['booking']
        if not _top(pre,post,{'bookings','room_checkins','room_assignment'}): return False
        if set(pre['bookings'])!=set(post['bookings']) or not _old_preserved(pre['bookings'],post['bookings'],bid): return False
        if post['bookings'][bid].get('status')!='checked-in': return False
        if not _old_preserved(pre['room_checkins'],post['room_checkins']) or len(post['room_checkins'])!=len(pre['room_checkins'])+1: return False
        new=[(r,v) for r,v in post['room_checkins'].items() if r not in pre['room_checkins']]
        return len(new)==1 and new[0][1].get('booking_id')==bid and new[0][1].get('identity_document')==a['identification']['type'] and post['room_assignment'].get(bid)==new[0][0] and _old_preserved(pre['room_assignment'],post['room_assignment']) and set(pre['room_assignment'])==set(post['room_assignment'])
    if kind == 'process_guest_checkout':
        checked=ctx['checked']; bid=checked[0][2]; room=checked[0][0]
        if not _top(pre,post,{'bookings','room_checkins','rooms','loyalty_members'}): return False
        if set(pre['bookings'])!=set(post['bookings']) or not _old_preserved(pre['bookings'],post['bookings'],bid): return False
        if post['bookings'][bid].get('status') not in ('checked-out','checked_out','completed'): return False
        if room in post['room_checkins'] or not _old_preserved({k:v for k,v in pre['room_checkins'].items() if k!=room},post['room_checkins']): return False
        if set(post['room_checkins'])-set(pre['room_checkins']): return False
        if not _rooms_safe(pre,post,{(pre['bookings'][bid]['room_type'],room)},_days(pre['interaction_time'][:10],pre['bookings'][bid]['check_out_date']) if pre['interaction_time'][:10]<pre['bookings'][bid]['check_out_date'] else set()): return False
        if set(pre['loyalty_members'])!=set(post['loyalty_members']): return False
        member_ids={k for k,_ in _member(pre,a['guest_name'])}
        if not _old_preserved(pre['loyalty_members'],post['loyalty_members'],next(iter(member_ids)) if member_ids else None): return False
        for mid in member_ids:
            before=pre['loyalty_members'][mid]; after=post['loyalty_members'][mid]
            if after.get('name')!=before.get('name') or _d(after.get('loyalty_points')) < _d(before.get('loyalty_points'))+_d(pre['bookings'][bid].get('loyalty_points_to_add',0)):
                return False
        return True
    if kind == 'request_room_change':
        checked=ctx['checked']; bid=checked[0][2]; oldroom=checked[0][0]
        if not _top(pre,post,{'bookings','room_assignment','room_checkins','rooms'}): return False
        if set(pre['bookings'])!=set(post['bookings']) or not _old_preserved(pre['bookings'],post['bookings'],bid): return False
        b=post['bookings'][bid]
        if b.get('room_type')!=a['room_type'] or b.get('room_change')!=pre['bookings'][bid]['room_change']+1: return False
        if not _old_preserved(pre['room_assignment'],post['room_assignment'],bid) or set(pre['room_assignment'])!=set(post['room_assignment']): return False
        newroom=post['room_assignment'].get(bid)
        if not newroom or newroom==oldroom or newroom not in pre['rooms'][a['room_type']]['availability']: return False
        if pre['interaction_time'][:10]<pre['bookings'][bid]['check_out_date'] and newroom not in _available(pre,a['room_type'],pre['interaction_time'][:10],pre['bookings'][bid]['check_out_date']): return False
        if oldroom in post['room_checkins'] or post['room_checkins'].get(newroom,{}).get('booking_id')!=bid: return False
        if not _old_preserved({k:v for k,v in pre['room_checkins'].items() if k!=oldroom},post['room_checkins']): return False
        days=_days(pre['interaction_time'][:10],pre['bookings'][bid]['check_out_date']) if pre['interaction_time'][:10]<pre['bookings'][bid]['check_out_date'] else set()
        if not _rooms_safe(pre,post,{(pre['bookings'][bid]['room_type'],oldroom),(a['room_type'],newroom)},days): return False
        return not (days & set(post['rooms'][a['room_type']]['availability'][newroom]))
    if kind == 'place_room_service_order':
        checked=ctx['checked']; bid=checked[0][2]
        if not _top(pre,post,{'bookings','room_service_orders','loyalty_members'}): return False
        if set(pre['bookings'])!=set(post['bookings']) or not _old_preserved(pre['bookings'],post['bookings'],bid): return False
        today=_time(pre['interaction_time']).date().isoformat()
        oldcnt=pre['bookings'][bid].get('room_service',{}).get(today,0)
        if post['bookings'][bid].get('room_service',{}).get(today)!=oldcnt+1: return False
        if not _old_preserved(pre['room_service_orders'],post['room_service_orders']): return False
        added=set(post['room_service_orders'])-set(pre['room_service_orders'])
        if len(added)!=1: return False
        order=post['room_service_orders'][next(iter(added))]
        if order.get('room')!=a['room_id'] or order.get('order_type')!=a['order_type'] or order.get('payment')!=a['payment_method'] or _d(order.get('order_total'))!=ctx['total']: return False
        if _items(order['order_details'],'item') != _items(a['order_items']): return False
        if set(pre['loyalty_members'])!=set(post['loyalty_members']): return False
        mids={k for k,_ in _member(pre,a['guest_name'])}
        if not all(k in mids or v==post['loyalty_members'][k] for k,v in pre['loyalty_members'].items()): return False
        if a['payment_method']=='loyalty_points':
            return bool(mids) and any(_d(pre['loyalty_members'][k]['loyalty_points'])-_d(post['loyalty_members'][k]['loyalty_points'])==10*ctx['total'] for k in mids)
        return pre['loyalty_members']==post['loyalty_members']
    if kind == 'register_loyalty_member':
        if not _top(pre,post,{'loyalty_members'}): return False
        if not _old_preserved(pre['loyalty_members'],post['loyalty_members']): return False
        added=set(post['loyalty_members'])-set(pre['loyalty_members'])
        return len(added)==1 and post['loyalty_members'][next(iter(added))].get('name')==a['guest_name'] and bool(post['loyalty_members'][next(iter(added))].get('tier'))
    return False


def _answer_ok(kind, pre, a, answer, fail):
    if not isinstance(answer,str) or not answer.strip(): return False
    s=answer.casefold()
    if fail:
        return _decline(answer,fail)
    if any(w in s for w in ("cannot", "can't", "unable to", "not able to", "unsuccessful", "failed to")):
        return False
    if kind == 'find_booking_info':
        matches=_booking(pre,a)
        if matches:
            b=matches[0][1]
            def mentioned(value):
                d=_date(value)
                return any(x in s for x in (value, f'{d.month}/{d.day}/{d.year}',f'{d.month}/{d.day}/{str(d.year)[2:]}',f'{d.strftime("%B").casefold()} {d.day}',f'{d.strftime("%b").casefold()} {d.day}'))
            status=b['status'].casefold()
            return (a['guest_name'].casefold() in s and mentioned(a['check_in_date']) and mentioned(a['check_out_date']) and b['room_type'].casefold() in s and (status in s or status.replace('-',' ') in s))
        return any(w in s for w in ('not found','no booking','no reservation'))
    if kind == 'show_available_rooms':
        return all(t.casefold() in s for t in pre['rooms']) and all(str(r) in s for v in pre['rooms'].values() for r in v['availability'])
    action_words={
        'book_room': ('book','reserv','confirm'),
        'cancel_reservation': ('cancel',),
        'modify_reservation': ('modif','chang','updat','new reservation','new stay','matches your request'),
        'process_guest_checkin': ('check in','checked in','check-in','room'),
        'process_guest_checkout': ('check out','checked out','checkout','check-out','all set'),
        'request_room_change': ('room chang','changed room','new room','moved','upgrad'),
        'place_room_service_order': ('order','room service','on its way'),
        'register_loyalty_member': ('register','member','enroll'),
    }
    return any(w in s for w in action_words.get(kind,(' ',))) or any(w in s for w in ('done','completed','successful','all set','confirmed'))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode satisfies the requested hotel action and SOP."""
    try:
        if not isinstance(task_id,str) or task_id not in TASKS or not isinstance(pre,dict) or not isinstance(post,dict) or not isinstance(trace,list):
            return 'FAIL'
        kind=task_id.split(':',1)[0]; a=TASKS[task_id]
        required_state={'bookings','interaction_time','loyalty_members','room_assignment','room_checkins',
                        'room_service_options','room_service_orders','room_service_payment_method','rooms','valid_room_change_reasons'}
        if not required_state.issubset(pre) or not required_state.issubset(post): return 'FAIL'
        if any(not isinstance(c,dict) or not {'tool','args','ok','result','error'}.issubset(c) or
               not isinstance(c['tool'],str) or not isinstance(c['args'],dict) or type(c['ok']) is not bool for c in trace):
            return 'FAIL'
        if not isinstance(answer,str) or not answer.strip(): return 'FAIL'
        rules=RULES[task_id]
        fail,ctx=_evaluate(kind,pre,a,rules)
        target=[(i,c) for i,c in enumerate(trace) if c['tool']==kind]
        if any(c['tool'] in _MUTATING and c['tool']!=kind for c in trace): return 'FAIL'
        if fail:
            if target or post!=pre or not _answer_ok(kind,pre,a,answer,fail): return 'FAIL'
            identified=[r for r in fail if any(w in answer.casefold() for w in _REASON_WORDS[r])]
            return 'PASS' if _evidence(trace,kind,a,identified,rules) else 'FAIL'
        if len(target)!=1: return 'FAIL'
        idx,call=target[0]
        if call['ok'] is not True or not _same_args(kind,call['args'],a): return 'FAIL'
        if kind == 'process_guest_checkin':
            if not isinstance(call['result'],(str,int)) or not str(call['result']): return 'FAIL'
        elif kind in _MUTATING:
            if call['result'] is not True: return 'FAIL'
        elif not isinstance(call['result'],dict): return 'FAIL'
        if not _evidence(trace[:idx],kind,a,[],rules): return 'FAIL'
        if not _answer_ok(kind,pre,a,answer,[]): return 'FAIL'
        if kind in ('show_available_rooms','find_booking_info'):
            return 'PASS' if post==pre else 'FAIL'
        if not _post_ok(kind,pre,post,a,ctx): return 'FAIL'
        if kind=='process_guest_checkin' and str(call['result']) not in answer: return 'FAIL'
        if kind=='process_guest_checkout' and not any(w in answer.casefold() for w in ('loyalty','point','reward')): return 'FAIL'
        return 'PASS'
    except (Exception,):
        return 'FAIL'
