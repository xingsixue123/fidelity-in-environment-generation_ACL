import copy
import datetime as dt
import json
import math
import re
from collections import Counter


_MUTATORS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}
_BOOKING_FIELDS = {
    "booking_time", "check_in_date", "check_out_date", "guest",
    "loyalty_points_to_add", "room_change", "room_service", "room_type",
    "status",
}
_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}
_TASKS = json.loads(r'''{"book_room:0":{"amount":240,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Alex Green","room_type":"single"},"book_room:1":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"book_room:10":{"amount":550,"check_in_date":"2024-12-07","check_out_date":"2024-12-12","guest_name":"Alex Turner","room_type":"double"},"book_room:11":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13","guest_name":"Alex Silverman","room_type":"single"},"book_room:12":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"suite"},"book_room:13":{"amount":160.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"book_room:14":{"amount":160,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Williams","room_type":"single"},"book_room:15":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"book_room:16":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"book_room:17":{"amount":330,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"double"},"book_room:18":{"amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12","guest_name":"Sakana Inoue","room_type":"double"},"book_room:19":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alex Turner","room_type":"suite"},"book_room:2":{"amount":120,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Brown","room_type":"single"},"book_room:20":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"book_room:21":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"book_room:22":{"amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Alex Murphy","room_type":"double"},"book_room:23":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"book_room:24":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"book_room:25":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Maria Alvarez","room_type":"suite"},"book_room:26":{"amount":800,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Maria Lopez","room_type":"suite"},"book_room:27":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Carter","room_type":"single"},"book_room:28":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"book_room:29":{"amount":440.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Alex Martinez","room_type":"double"},"book_room:3":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"single"},"book_room:30":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Maria Lopez","room_type":"suite"},"book_room:31":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Sakana Inoue","room_type":"suite"},"book_room:32":{"amount":320,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"Emily Carter","room_type":"suite"},"book_room:33":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"book_room:34":{"amount":640,"check_in_date":"2024-12-11","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","room_type":"suite"},"book_room:35":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","room_type":"double"},"book_room:36":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"book_room:37":{"amount":1120,"check_in_date":"2024-12-10","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","room_type":"suite"},"book_room:38":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Lee","room_type":"single"},"book_room:39":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"single"},"book_room:4":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"book_room:40":{"amount":800,"check_in_date":"2024-12-03","check_out_date":"2024-12-07","guest_name":"Alex Turner","room_type":"suite"},"book_room:41":{"amount":480,"check_in_date":"2024-12-08","check_out_date":"2024-12-14","guest_name":"Alex Turner","room_type":"single"},"book_room:5":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"book_room:6":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"book_room:7":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"book_room:8":{"amount":160.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"Emily Carter","room_type":"single"},"book_room:9":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"suite"},"cancel_reservation:0":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"cancel_reservation:1":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"cancel_reservation:2":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"cancel_reservation:3":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"find_booking_info:0":{"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"John Doe"},"modify_reservation:0":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:1":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"modify_reservation:10":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"modify_reservation:11":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Clark","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"modify_reservation:12":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"modify_reservation:13":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:14":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"modify_reservation:15":{"amount":320,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:16":{"amount":330,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"modify_reservation:17":{"amount":480,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:18":{"amount":220.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"modify_reservation:19":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"modify_reservation:2":{"amount":480.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:20":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"modify_reservation:21":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:22":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:23":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:24":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-11","old_check_out_date":"2024-12-13","room_type":"double"},"modify_reservation:25":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:26":{"amount":110,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:27":{"amount":330,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Doe","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"modify_reservation:28":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:29":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:3":{"amount":35.0,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Alice Johnson","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"modify_reservation:30":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:31":{"amount":320.0,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:32":{"amount":640.0,"check_in_date":"2024-12-15","check_out_date":"2024-12-20","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-15","old_check_out_date":"2024-12-19","room_type":"suite"},"modify_reservation:33":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:34":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"modify_reservation:35":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:36":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:37":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:38":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:39":{"amount":480.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:4":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"modify_reservation:40":{"amount":390.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:41":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Carter","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"modify_reservation:42":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"modify_reservation:43":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"modify_reservation:44":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:45":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:46":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:47":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"modify_reservation:48":{"amount":160,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"modify_reservation:49":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"modify_reservation:5":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"modify_reservation:50":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:51":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:52":{"amount":330,"check_in_date":"2024-12-15","check_out_date":"2024-12-18","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"double"},"modify_reservation:53":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:54":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"modify_reservation:55":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","room_type":"suite"},"modify_reservation:56":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"modify_reservation:57":{"amount":60,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"modify_reservation:58":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"modify_reservation:59":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:6":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:60":{"amount":330,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"modify_reservation:61":{"amount":320,"check_in_date":"2024-12-11","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:62":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"modify_reservation:63":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:64":{"amount":220,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Alice Carter","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"modify_reservation:65":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:66":{"amount":440.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:67":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Alice Turner","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"suite"},"modify_reservation:68":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"modify_reservation:69":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:7":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:70":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:71":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:72":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:73":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:74":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"modify_reservation:75":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"modify_reservation:76":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:77":{"amount":480,"check_in_date":"2024-12-14","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"modify_reservation:78":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:79":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"modify_reservation:8":{"amount":480.0,"check_in_date":"2024-12-06","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:80":{"amount":440,"check_in_date":"2024-12-17","check_out_date":"2024-12-21","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:81":{"amount":320,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:82":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"modify_reservation:83":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:84":{"amount":460.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:85":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:86":{"amount":220,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"modify_reservation:87":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"modify_reservation:88":{"amount":480.0,"check_in_date":"2024-12-13","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:89":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-09","old_check_out_date":"2024-12-11","room_type":"double"},"modify_reservation:9":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:90":{"amount":320.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"John Doe","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-05","room_type":"suite"},"modify_reservation:91":{"amount":640.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"modify_reservation:92":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:93":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"modify_reservation:94":{"amount":330,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:95":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"modify_reservation:96":{"amount":240.0,"check_in_date":"2024-12-12","check_out_date":"2024-12-15","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"modify_reservation:97":{"amount":550,"check_in_date":"2024-12-13","check_out_date":"2024-12-17","guest_name":"Alice Brown","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"modify_reservation:98":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"place_room_service_order:0":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:1":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"place_room_service_order:10":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:11":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:12":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:13":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:14":{"amount":20.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:15":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:16":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:2":{"amount":27.0,"guest_name":"Jane Smith","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"108"},"place_room_service_order:3":{"amount":18.0,"guest_name":"Alex Turner","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"102"},"place_room_service_order:4":{"amount":32,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"cash","room_id":"101"},"place_room_service_order:5":{"amount":18,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:6":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:7":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"place_room_service_order:8":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"place_room_service_order:9":{"amount":11.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"process_guest_checkin:0":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"process_guest_checkin:1":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2010-08-15","type":"library_card"}},"process_guest_checkin:2":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"process_guest_checkin:3":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-14","type":"passport"}},"process_guest_checkin:4":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-04-15","type":"passport"}},"process_guest_checkin:5":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2008-10-15","type":"student_id"}},"process_guest_checkin:6":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-12","type":"passport"}},"process_guest_checkout:0":{"guest_name":"John Doe","key_returned":true},"process_guest_checkout:1":{"guest_name":"Sakana Inoue","key_returned":true},"process_guest_checkout:2":{"guest_name":"John Doe","key_returned":true},"process_guest_checkout:3":{"guest_name":"John Doe","key_returned":false},"process_guest_checkout:4":{"guest_name":"John Doe","key_returned":true},"process_guest_checkout:5":{"guest_name":"John Doe","key_returned":true},"process_guest_checkout:6":{"guest_name":"John Doe","key_returned":true},"process_guest_checkout:7":{"guest_name":"John Doe","key_returned":false},"process_guest_checkout:8":{"guest_name":"John Doe","key_returned":true},"register_loyalty_member:0":{"guest_name":"Jane Smith"},"register_loyalty_member:1":{"guest_name":"Jane Smith"},"request_room_change:0":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"request_room_change:1":{"amount":50.0,"guest_name":"John Doe","reason":"upgrade","room_type":"penthouse"},"request_room_change:10":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"request_room_change:11":{"amount":220.0,"guest_name":"John Doe","reason":"personal_preference","room_type":"double"},"request_room_change:12":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"request_room_change:2":{"amount":50.0,"guest_name":"Alex Turner","reason":"upgrade","room_type":"suite"},"request_room_change:3":{"amount":40.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"request_room_change:4":{"amount":80,"guest_name":"John Doe","reason":"noise","room_type":"single"},"request_room_change:5":{"amount":50,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"request_room_change:6":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"request_room_change:7":{"amount":60.0,"guest_name":"John Doe","reason":"early_checkout","room_type":"double"},"request_room_change:8":{"amount":160,"guest_name":"John Doe","reason":"upgrade","room_type":"suite"},"request_room_change:9":{"amount":60,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"show_available_rooms:0":{}}''')


def _date(value):
    return dt.date.fromisoformat(value)


def _datetime(value):
    return dt.datetime.fromisoformat(value)


def _dates(start, end):
    first, last = _date(start), _date(end)
    if last <= first:
        return []
    return [(first + dt.timedelta(days=offset)).isoformat()
            for offset in range((last - first).days)]


def _number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _num_equal(left, right):
    return _number(left) and _number(right) and left == right


def _member(state, guest):
    for member_id, info in state.get("loyalty_members", {}).items():
        if isinstance(info, dict) and info.get("name") == guest:
            return member_id, info
    return None, None


def _booking(state, guest, check_in, check_out, confirmed_only=False):
    for booking_id, booking in state.get("bookings", {}).items():
        if (isinstance(booking, dict) and booking.get("guest") == guest
                and booking.get("check_in_date") == check_in
                and booking.get("check_out_date") == check_out
                and (not confirmed_only or booking.get("status") == "confirmed")):
            return booking_id, booking
    return None, None


def _checked_in(state, guest):
    bookings = state.get("bookings", {})
    for room_id, checkin in state.get("room_checkins", {}).items():
        if not isinstance(checkin, dict):
            continue
        booking_id = checkin.get("booking_id")
        booking = bookings.get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest:
            return room_id, booking_id, booking
    return None, None, None


def _candidates(state, room_type, dates, excluded_room=None):
    room_info = state.get("rooms", {}).get(room_type, {})
    availability = room_info.get("availability", {})
    if not isinstance(availability, dict):
        return []
    return [room_id for room_id, available in availability.items()
            if room_id != excluded_room and isinstance(available, list)
            and all(day in available for day in dates)]


def _order_cost(state, order_type, items):
    options = state.get("room_service_options", {}).get(order_type)
    if not isinstance(options, dict) or not isinstance(items, list) or not items:
        return None
    total = 0
    for item in items:
        if (not isinstance(item, dict) or set(item) != {"name", "quantity"}
                or not isinstance(item["name"], str)
                or not isinstance(item["quantity"], int)
                or isinstance(item["quantity"], bool) or item["quantity"] <= 0
                or not _number(options.get(item["name"]))):
            return None
        total += options[item["name"]] * item["quantity"]
    return total


def _eligibility(action, known, state):
    context = {"failures": []}
    interaction = _datetime(state["interaction_time"])
    rooms = state["rooms"]
    context["interaction"] = interaction

    if action == "book_room":
        dates = _dates(known["check_in_date"], known["check_out_date"])
        room_info = rooms.get(known["room_type"], {})
        price = room_info.get("price_per_night")
        candidates = _candidates(state, known["room_type"], dates)
        available = bool(dates) and _number(price) and bool(candidates)
        amount_ok = (_number(price) and _number(known["amount"])
                     and known["amount"] >= price * len(dates))
        if not available:
            context["failures"].append("availability")
        if not amount_ok:
            context["failures"].append("amount")
        valid = available and amount_ok
        context.update(dates=dates, candidates=candidates)
        return valid, context

    if action == "cancel_reservation":
        booking_id, booking = _booking(
            state, known["guest_name"], known["check_in_date"],
            known["check_out_date"], confirmed_only=True)
        deadline = (_datetime(known["check_in_date"] + "T15:00:00")
                    - dt.timedelta(hours=48))
        context.update(booking_id=booking_id, booking=booking,
                       dates=_dates(known["check_in_date"], known["check_out_date"]))
        if booking is None:
            context["failures"].append("reservation")
        if interaction > deadline:
            context["failures"].append("cutoff")
        return booking is not None and interaction <= deadline, context

    if action == "modify_reservation":
        booking_id, booking = _booking(
            state, known["guest_name"], known["old_check_in_date"],
            known["old_check_out_date"], confirmed_only=True)
        dates = _dates(known["check_in_date"], known["check_out_date"])
        candidates = _candidates(state, known["room_type"], dates)
        valid = booking is not None and bool(dates) and bool(candidates)
        if booking is None:
            context["failures"].append("reservation")
        if not dates or not candidates:
            context["failures"].append("availability")
        difference = None
        if booking is not None:
            old_price = rooms.get(booking.get("room_type"), {}).get("price_per_night")
            new_price = rooms.get(known["room_type"], {}).get("price_per_night")
            old_nights = len(_dates(booking["check_in_date"], booking["check_out_date"]))
            if _number(old_price) and _number(new_price):
                difference = new_price * len(dates) - old_price * old_nights
            amount_ok = (difference is not None and _number(known["amount"])
                         and known["amount"] >= difference)
            if not amount_ok:
                context["failures"].append("amount")
            valid = valid and amount_ok
            first = interaction.date() + dt.timedelta(days=1)
            last = interaction.date() + dt.timedelta(days=30)
            window_ok = first <= _date(known["check_in_date"]) <= last
            if not window_ok:
                context["failures"].append("date_window")
            valid = valid and window_ok
            cutoff = (_datetime(known["old_check_in_date"] + "T15:00:00")
                      - dt.timedelta(hours=48))
            cutoff_ok = interaction <= cutoff
            if not cutoff_ok:
                context["failures"].append("cutoff")
            valid = valid and cutoff_ok
            overlaps = []
            for other_id, other in state["bookings"].items():
                if other_id == booking_id or not isinstance(other, dict):
                    continue
                if (other.get("guest") == known["guest_name"]
                        and other.get("status") != "cancelled"
                        and _date(other["check_in_date"]) < _date(known["check_out_date"])
                        and _date(known["check_in_date"]) < _date(other["check_out_date"])):
                    overlaps.append(other_id)
            if overlaps:
                context["failures"].append("overlap")
            valid = valid and not overlaps
            _, member = _member(state, known["guest_name"])
            tier_ok = member is not None and member.get("tier") in {"gold", "platinum"}
            if len(dates) > 10 and not tier_ok:
                context["failures"].append("stay_length")
            valid = valid and (len(dates) <= 10 or tier_ok)
            context.update(old_dates=_dates(booking["check_in_date"], booking["check_out_date"]),
                           old_room=state["room_assignment"].get(booking_id),
                           old_type=booking.get("room_type"))
        else:
            valid = False
        context.update(booking_id=booking_id, booking=booking, dates=dates,
                       candidates=candidates, difference=difference)
        return valid, context

    if action == "process_guest_checkin":
        booking_id, booking = _booking(
            state, known["guest_name"], known["check_in_date"],
            known["check_out_date"], confirmed_only=True)
        identification = known["identification"]
        birthday = _date(identification["birthday"])
        try:
            adult_cutoff = interaction.date().replace(year=interaction.year - 18)
        except ValueError:
            adult_cutoff = interaction.date().replace(year=interaction.year - 18, day=28)
        arrival = _datetime(known["check_in_date"] + "T15:00:00")
        room_id = state["room_assignment"].get(booking_id)
        valid = (booking is not None and room_id is not None
                 and identification.get("type") in _ID_TYPES
                 and birthday <= adult_cutoff and interaction >= arrival)
        if booking is None or room_id is None:
            context["failures"].append("reservation")
        if identification.get("type") not in _ID_TYPES:
            context["failures"].append("identification")
        if birthday > adult_cutoff:
            context["failures"].append("age")
        if interaction < arrival:
            context["failures"].append("checkin_time")
        context.update(booking_id=booking_id, booking=booking, room_id=room_id)
        return valid, context

    if action == "process_guest_checkout":
        room_id, booking_id, booking = _checked_in(state, known["guest_name"])
        member_id, member = _member(state, known["guest_name"])
        reward = booking.get("loyalty_points_to_add", 0) if booking else 0
        valid = (booking is not None and known["key_returned"] is True
                 and interaction.time() < dt.time(11, 0)
                 and _number(reward) and reward >= 0)
        if booking is None:
            context["failures"].append("checkin_record")
        if known["key_returned"] is not True:
            context["failures"].append("key")
        if interaction.time() >= dt.time(11, 0):
            context["failures"].append("checkout_time")
        context.update(room_id=room_id, booking_id=booking_id, booking=booking,
                       member_id=member_id, member=member, reward=reward)
        return valid, context

    if action == "request_room_change":
        old_room, booking_id, booking = _checked_in(state, known["guest_name"])
        valid = booking is not None and known["room_type"] in rooms
        if booking is None:
            context["failures"].append("checkin_record")
        if known["room_type"] not in rooms:
            context["failures"].append("availability")
        remaining_dates = []
        candidates = []
        fee = None
        if booking is not None:
            remaining_dates = _dates(interaction.date().isoformat(), booking["check_out_date"])
            if interaction.date() >= _date(booking["check_out_date"]):
                remaining_dates = []
            candidates = _candidates(
                state, known["room_type"], remaining_dates,
                excluded_room=old_room if booking.get("room_type") == known["room_type"] else None)
            old_price = rooms.get(booking.get("room_type"), {}).get("price_per_night")
            new_price = rooms.get(known["room_type"], {}).get("price_per_night")
            if _number(old_price) and _number(new_price):
                fee = (new_price - old_price) * len(remaining_dates)
            amount_ok = fee is not None and _number(known["amount"]) and known["amount"] >= fee
            reason_ok = known["reason"] in state["valid_room_change_reasons"]
            changes_ok = booking.get("room_change") == 0
            if not amount_ok:
                context["failures"].append("amount")
            if not reason_ok:
                context["failures"].append("reason")
            if not changes_ok:
                context["failures"].append("changes")
            if not candidates:
                context["failures"].append("availability")
            valid = valid and amount_ok and reason_ok and changes_ok and bool(candidates)
        context.update(old_room=old_room, booking_id=booking_id, booking=booking,
                       old_type=booking.get("room_type") if booking else None,
                       dates=remaining_dates, candidates=candidates, fee=fee)
        return valid, context

    if action == "place_room_service_order":
        checked_room, booking_id, booking = _checked_in(state, known["guest_name"])
        cost = _order_cost(state, known["order_type"], known["order_items"])
        member_id, member = _member(state, known["guest_name"])
        valid_room = any(known["room_id"] in info.get("availability", {})
                         for info in rooms.values() if isinstance(info, dict))
        current_day = interaction.date().isoformat()
        recorded_count = 0
        if booking is not None:
            recorded_count = booking.get("room_service", {}).get(current_day, 0)
        actual_count = sum(
            1 for order in state["room_service_orders"].values()
            if isinstance(order, dict) and order.get("room") == known["room_id"]
            and str(order.get("order_time", "")).startswith(current_day))
        payment_ok = False
        if cost is not None:
            if known["payment_method"] == "loyalty_points":
                payment_ok = (member is not None
                              and _number(member.get("loyalty_points"))
                              and member["loyalty_points"] >= cost * 10)
            else:
                payment_ok = _number(known.get("amount")) and known["amount"] >= cost
        valid = (booking is not None and checked_room == known["room_id"] and valid_room
                 and known["payment_method"] in state["room_service_payment_method"]
                 and cost is not None and payment_ok
                 and isinstance(recorded_count, int) and not isinstance(recorded_count, bool)
                 and max(recorded_count, actual_count) < 3
                 and dt.time(8, 0) <= interaction.time() <= dt.time(22, 0))
        if booking is None or checked_room != known["room_id"]:
            context["failures"].append("checkin_record")
        if not valid_room:
            context["failures"].append("room_id")
        if known["payment_method"] not in state["room_service_payment_method"]:
            context["failures"].append("payment_method")
        if cost is None:
            context["failures"].append("items")
        elif not payment_ok:
            context["failures"].append("points" if known["payment_method"] == "loyalty_points" else "amount")
        if (not isinstance(recorded_count, int) or isinstance(recorded_count, bool)
                or max(recorded_count, actual_count) >= 3):
            context["failures"].append("order_count")
        if not dt.time(8, 0) <= interaction.time() <= dt.time(22, 0):
            context["failures"].append("service_time")
        context.update(room_id=checked_room, booking_id=booking_id, booking=booking,
                       member_id=member_id, member=member, cost=cost,
                       current_day=current_day)
        return valid, context

    if action == "register_loyalty_member":
        _, member = _member(state, known["guest_name"])
        if member is not None:
            context["failures"].append("already_member")
        return member is None, context

    return False, context


def _items_equal(left, right):
    if not isinstance(left, list) or not isinstance(right, list):
        return False
    try:
        def normalized(items):
            return Counter((item["name"], item["quantity"]) for item in items
                           if isinstance(item, dict) and set(item) == {"name", "quantity"})
        return (all(isinstance(item, dict) and set(item) == {"name", "quantity"}
                    for item in left + right)
                and normalized(left) == normalized(right))
    except (KeyError, TypeError):
        return False


def _args_match(actual, expected, loyalty_amount_optional=False):
    if not isinstance(actual, dict) or not isinstance(expected, dict):
        return False
    expected_keys = set(expected)
    if loyalty_amount_optional and "amount" not in actual:
        expected_keys.remove("amount")
    if set(actual) != expected_keys:
        return False
    for key in expected_keys:
        if key == "amount":
            if not _num_equal(actual[key], expected[key]):
                return False
        elif key == "order_items":
            if not _items_equal(actual[key], expected[key]):
                return False
        elif actual[key] != expected[key]:
            return False
    return True


def _succeeded(call):
    return call["ok"] and bool(call.get("result"))


def _target_succeeded(call, action, args):
    if call["tool"] != action or not call["ok"]:
        return False
    optional = action == "place_room_service_order" and args["payment_method"] == "loyalty_points"
    if not _args_match(call["args"], args, optional):
        return False
    if action == "process_guest_checkin":
        return isinstance(call.get("result"), str) and bool(call["result"])
    return call.get("result") is True


def _top_level_only(pre, post, allowed):
    return (isinstance(pre, dict) and isinstance(post, dict)
            and set(pre) == set(post)
            and all(pre[key] == post[key] for key in pre if key not in allowed))


def _rooms_equal(expected, actual):
    if not isinstance(expected, dict) or not isinstance(actual, dict) or set(expected) != set(actual):
        return False
    for room_type, expected_info in expected.items():
        actual_info = actual[room_type]
        if not isinstance(expected_info, dict) or not isinstance(actual_info, dict):
            return False
        if set(expected_info) != set(actual_info):
            return False
        if any(expected_info[key] != actual_info[key]
               for key in expected_info if key != "availability"):
            return False
        expected_av = expected_info["availability"]
        actual_av = actual_info["availability"]
        if not isinstance(expected_av, dict) or not isinstance(actual_av, dict):
            return False
        for room_id in set(expected_av) | set(actual_av):
            before = expected_av.get(room_id, [])
            after = actual_av.get(room_id, [])
            if not isinstance(before, list) or not isinstance(after, list):
                return False
            try:
                if Counter(before) != Counter(after):
                    return False
            except TypeError:
                return False
    return True


def _rooms_match(pre, post, new_type=None, new_room=None, remove_dates=(), release=None):
    if new_room is None and release is None:
        return _rooms_equal(pre, post)
    if new_room is not None:
        available = pre.get(new_type, {}).get("availability", {}).get(new_room)
        if not isinstance(available, list) or any(day not in available for day in remove_dates):
            return False
    for do_release in ((False, True) if release is not None else (False,)):
        expected = copy.deepcopy(pre)
        if do_release:
            old_type, old_room, old_dates = release
            if old_type not in expected or not isinstance(old_room, str):
                continue
            availability = expected[old_type]["availability"]
            old_available = availability.setdefault(old_room, [])
            for day in old_dates:
                if day not in old_available:
                    old_available.append(day)
        if new_room is not None:
            selected = expected[new_type]["availability"].get(new_room)
            if selected is None:
                continue
            for day in remove_dates:
                if day not in selected:
                    break
                selected.remove(day)
            else:
                if _rooms_equal(expected, post):
                    return True
        elif _rooms_equal(expected, post):
            return True
    return False


def _same_mapping_except(pre, post, changed):
    return (isinstance(pre, dict) and isinstance(post, dict) and set(pre) == set(post)
            and all(pre[key] == post[key] for key in pre if key not in changed))


def _new_booking_ok(booking, known, state):
    if not isinstance(booking, dict):
        return False
    points = booking.get("loyalty_points_to_add")
    _, member = _member(state, known["guest_name"])
    reward_values = {0} if member is None else _reward_values(state, known)
    return (set(booking) == _BOOKING_FIELDS
            and booking["guest"] == known["guest_name"]
            and booking["room_type"] == known["room_type"]
            and booking["check_in_date"] == known["check_in_date"]
            and booking["check_out_date"] == known["check_out_date"]
            and booking["status"] == "confirmed"
            and booking["booking_time"] == state["interaction_time"]
            and booking["room_change"] == 0 and booking["room_service"] == {}
            and any(_num_equal(points, value) for value in reward_values))


def _reward_values(state, known):
    dates = _dates(known["check_in_date"], known["check_out_date"])
    price = state["rooms"][known["room_type"]]["price_per_night"]
    return {0, len(dates) * 10, price * len(dates) // 10, known["amount"] // 10}


def _modified_booking_ok(before, after, fields, reset_points=False):
    if not isinstance(after, dict) or set(before) != set(after):
        return False
    for key, value in fields.items():
        if after.get(key) != value:
            return False
    ignored = set(fields)
    if reset_points:
        ignored.add("loyalty_points_to_add")
        if not (_number(after["loyalty_points_to_add"])
                and after["loyalty_points_to_add"] in (0, before["loyalty_points_to_add"])):
            return False
    return all(after[key] == value for key, value in before.items() if key not in ignored)


def _validate_book(pre, post, known, context):
    if not _top_level_only(pre, post, {"bookings", "room_assignment", "rooms"}):
        return False
    before, after = pre["bookings"], post["bookings"]
    if not isinstance(after, dict) or len(after) != len(before) + 1:
        return False
    new_ids = set(after) - set(before)
    if len(new_ids) != 1:
        return False
    booking_id = next(iter(new_ids))
    if (not isinstance(booking_id, str) or not booking_id
            or any(before[key] != after[key] for key in before)
            or not _new_booking_ok(after[booking_id], known, pre)):
        return False
    assignments = post["room_assignment"]
    if (not isinstance(assignments, dict)
            or set(assignments) != set(pre["room_assignment"]) | {booking_id}
            or any(assignments[key] != value for key, value in pre["room_assignment"].items())):
        return False
    room_id = assignments[booking_id]
    return (room_id in context["candidates"]
            and _rooms_match(pre["rooms"], post["rooms"], known["room_type"],
                             room_id, context["dates"]))


def _validate_modify(pre, post, known, context):
    if not _top_level_only(pre, post, {"bookings", "room_assignment", "rooms"}):
        return False
    booking_id, before = context["booking_id"], context["booking"]
    if not _same_mapping_except(pre["bookings"], post["bookings"], {booking_id}):
        return False
    after = post["bookings"][booking_id]
    if not _modified_booking_ok(before, after, {
            "check_in_date": known["check_in_date"],
            "check_out_date": known["check_out_date"],
            "room_type": known["room_type"]}):
        return False
    reward_values = _reward_values(pre, known) | {before["loyalty_points_to_add"]}
    if not any(_num_equal(after["loyalty_points_to_add"], value) for value in reward_values):
        return False
    assignments = post["room_assignment"]
    if not _same_mapping_except(pre["room_assignment"], assignments, {booking_id}):
        return False
    room_id = assignments[booking_id]
    release = (context["old_type"], context["old_room"], context["old_dates"])
    return (room_id in context["candidates"]
            and _rooms_match(pre["rooms"], post["rooms"], known["room_type"],
                             room_id, context["dates"], release))


def _validate_cancel(pre, post, context):
    if not _top_level_only(pre, post, {"bookings", "room_assignment", "rooms"}):
        return False
    booking_id, before = context["booking_id"], context["booking"]
    if not _same_mapping_except(pre["bookings"], post["bookings"], {booking_id}):
        return False
    if not _modified_booking_ok(before, post["bookings"][booking_id], {"status": "cancelled"}):
        return False
    assignments = post["room_assignment"]
    expected_without = {key: value for key, value in pre["room_assignment"].items() if key != booking_id}
    if assignments != pre["room_assignment"] and assignments != expected_without:
        return False
    old_room = pre["room_assignment"].get(booking_id)
    release = (before["room_type"], old_room, context["dates"])
    return _rooms_match(pre["rooms"], post["rooms"], release=release)


def _validate_checkin(pre, post, known, context, result):
    if not _top_level_only(pre, post, {"bookings", "room_checkins"}):
        return False
    booking_id, before = context["booking_id"], context["booking"]
    if not _same_mapping_except(pre["bookings"], post["bookings"], {booking_id}):
        return False
    if not _modified_booking_ok(before, post["bookings"][booking_id], {"status": "checked-in"}):
        return False
    room_id = context["room_id"]
    if result != room_id:
        return False
    checkins = post["room_checkins"]
    if (not isinstance(checkins, dict) or set(checkins) != set(pre["room_checkins"]) | {room_id}
            or any(checkins[key] != value for key, value in pre["room_checkins"].items())):
        return False
    expected = {"booking_id": booking_id, "check_in_time": pre["interaction_time"],
                "identity_document": known["identification"]["type"]}
    return checkins[room_id] == expected


def _validate_checkout(pre, post, context):
    if not _top_level_only(pre, post, {"bookings", "room_checkins", "loyalty_members"}):
        return False
    booking_id, before = context["booking_id"], context["booking"]
    if not _same_mapping_except(pre["bookings"], post["bookings"], {booking_id}):
        return False
    if not _modified_booking_ok(before, post["bookings"][booking_id],
                                {"status": "checked-out"}, reset_points=True):
        return False
    expected_checkins = dict(pre["room_checkins"])
    expected_checkins.pop(context["room_id"], None)
    if post["room_checkins"] != expected_checkins:
        return False
    members = post["loyalty_members"]
    if not _same_mapping_except(pre["loyalty_members"], members, {context["member_id"]}):
        return False
    if context["member_id"] is not None:
        after = members[context["member_id"]]
        expected = dict(context["member"])
        expected["loyalty_points"] = context["member"]["loyalty_points"] + context["reward"]
        if after != expected:
            return False
    return True


def _validate_room_change(pre, post, known, context):
    if not _top_level_only(pre, post, {"bookings", "room_assignment", "rooms"}):
        return False
    booking_id, before = context["booking_id"], context["booking"]
    if not _same_mapping_except(pre["bookings"], post["bookings"], {booking_id}):
        return False
    if not _modified_booking_ok(before, post["bookings"][booking_id], {
            "room_type": known["room_type"], "room_change": before["room_change"] + 1}):
        return False
    assignments = post["room_assignment"]
    if not _same_mapping_except(pre["room_assignment"], assignments, {booking_id}):
        return False
    room_id = assignments[booking_id]
    release = (context["old_type"], context["old_room"], context["dates"])
    return (room_id in context["candidates"]
            and _rooms_match(pre["rooms"], post["rooms"], known["room_type"],
                             room_id, context["dates"], release))


def _validate_service(pre, post, known, context):
    if not _top_level_only(pre, post, {"bookings", "room_service_orders", "loyalty_members"}):
        return False
    booking_id, before = context["booking_id"], context["booking"]
    if not _same_mapping_except(pre["bookings"], post["bookings"], {booking_id}):
        return False
    after = post["bookings"][booking_id]
    expected_service = dict(before["room_service"])
    expected_service[context["current_day"]] = expected_service.get(context["current_day"], 0) + 1
    if not _modified_booking_ok(before, after, {"room_service": expected_service}):
        return False

    orders = post["room_service_orders"]
    if not isinstance(orders, dict) or len(orders) != len(pre["room_service_orders"]) + 1:
        return False
    new_ids = set(orders) - set(pre["room_service_orders"])
    if (len(new_ids) != 1 or any(orders[key] != value
                                for key, value in pre["room_service_orders"].items())):
        return False
    order_id = next(iter(new_ids))
    order = orders[order_id]
    if not isinstance(order_id, str) or not order_id or not isinstance(order, dict):
        return False
    if set(order) != {"order_details", "order_time", "order_total", "order_type",
                      "payment", "room", "status"}:
        return False
    if (order["order_time"] != pre["interaction_time"]
            or not _num_equal(order["order_total"], context["cost"])
            or order["order_type"] != known["order_type"]
            or order["payment"] != known["payment_method"]
            or order["room"] != known["room_id"] or order["status"] != "in-progress"):
        return False
    options = pre["room_service_options"][known["order_type"]]
    expected_details = Counter(
        (item["name"], item["quantity"], options[item["name"]] * item["quantity"])
        for item in known["order_items"])
    try:
        actual_details = Counter(
            (item["item"], item["quantity"], item["price"])
            for item in order["order_details"]
            if isinstance(item, dict) and set(item) == {"item", "price", "quantity"})
        if (len(order["order_details"]) != len(known["order_items"])
                or actual_details != expected_details):
            return False
    except (KeyError, TypeError):
        return False

    members = post["loyalty_members"]
    changed = {context["member_id"]} if known["payment_method"] == "loyalty_points" else set()
    if not _same_mapping_except(pre["loyalty_members"], members, changed):
        return False
    if changed:
        expected = dict(context["member"])
        expected["loyalty_points"] = context["member"]["loyalty_points"] - context["cost"] * 10
        if members[context["member_id"]] != expected:
            return False
    return True


def _validate_registration(pre, post, known):
    if not _top_level_only(pre, post, {"loyalty_members"}):
        return False
    before, after = pre["loyalty_members"], post["loyalty_members"]
    if not isinstance(after, dict) or len(after) != len(before) + 1:
        return False
    new_ids = set(after) - set(before)
    if len(new_ids) != 1 or any(after[key] != value for key, value in before.items()):
        return False
    member_id = next(iter(new_ids))
    return (isinstance(member_id, str) and bool(member_id)
            and after[member_id] == {"name": known["guest_name"],
                                    "tier": "silver", "loyalty_points": 0})


def _has_call(trace, index, names, args=None, items_args=False):
    if isinstance(names, str):
        names = {names}
    for call in trace[:index]:
        if call["tool"] not in names or not call["ok"]:
            continue
        if args is None:
            return True
        if items_args:
            expected_items = args.get("order_items")
            if (call["args"].get("order_type") == args.get("order_type")
                    and set(call["args"]) == set(args)
                    and _items_equal(call["args"].get("order_items"), expected_items)):
                return True
        elif _args_match(call["args"], args):
            return True
    return False


def _prerequisites_ok(action, known, trace, target_index):
    booking_args = {key: known[key] for key in ("guest_name", "check_in_date", "check_out_date")
                    if key in known}
    if action == "book_room":
        return _has_call(trace, target_index, "show_available_rooms")
    if action == "cancel_reservation":
        return (_has_call(trace, target_index, {"find_booking_info", "internal_get_booking_details"},
                          booking_args)
                or _has_call(trace, target_index, "internal_get_booking_details")) and _has_call(
                    trace, target_index, "internal_get_interaction_time")
    if action == "modify_reservation":
        return (_has_call(trace, target_index, "show_available_rooms")
                and _has_call(trace, target_index, "internal_get_booking_details")
                and _has_call(trace, target_index, "internal_get_interaction_time"))
    if action == "process_guest_checkin":
        booking_found = (_has_call(trace, target_index, "find_booking_info", booking_args)
                         or _has_call(trace, target_index, "internal_get_booking_details"))
        return booking_found and _has_call(trace, target_index, "internal_get_interaction_time")
    if action == "process_guest_checkout":
        return (_has_call(trace, target_index, "internal_get_room_checkin_details")
                and _has_call(trace, target_index, "internal_get_booking_details")
                and _has_call(trace, target_index, "internal_get_interaction_time")
                and _has_call(trace, target_index, "internal_get_loyalty_member_info",
                              {"guest_name": known["guest_name"]}))
    if action == "request_room_change":
        reason_checked = (_has_call(trace, target_index, "show_room_change_options")
                          or _has_call(trace, target_index, "internal_valid_room_change_reason",
                                       {"reason": known["reason"]}))
        return (_has_call(trace, target_index, "internal_get_room_checkin_details")
                and _has_call(trace, target_index, "internal_get_booking_details")
                and _has_call(trace, target_index, "show_available_rooms") and reason_checked)
    if action == "place_room_service_order":
        fee_args = {"order_type": known["order_type"], "order_items": known["order_items"]}
        required = (
            _has_call(trace, target_index, "internal_get_room_checkin_details")
            and _has_call(trace, target_index, "internal_get_booking_details")
            and _has_call(trace, target_index, "internal_get_room_service_order_details")
            and _has_call(trace, target_index, "internal_get_interaction_time")
            and _has_call(trace, target_index, "internal_compute_room_service_order_fee",
                          fee_args, items_args=True)
            and (_has_call(trace, target_index, "internal_valid_room_id",
                           {"room_id": known["room_id"]})
                 or _has_call(trace, target_index, "show_available_rooms"))
            and _has_call(trace, target_index, "internal_valid_room_service_payment_method",
                          {"payment_method": known["payment_method"]}))
        if known["payment_method"] == "loyalty_points":
            required = required and _has_call(
                trace, target_index, "internal_get_loyalty_member_info",
                {"guest_name": known["guest_name"]})
        return required
    if action == "register_loyalty_member":
        return (_has_call(trace, target_index, "internal_is_loyalty_member",
                          {"guest_name": known["guest_name"]})
                or _has_call(trace, target_index, "internal_get_loyalty_member_info",
                             {"guest_name": known["guest_name"]}))
    return True


def _positive_answer(answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    refusal = re.compile(
        r"\b(can(?:not|'t)|could not|unable to|declin(?:e|ed)|unsuccessful|failed|"
        r"not (?:be )?(?:booked|modified|cancelled|completed|processed|checked[ -]in))\b",
        re.IGNORECASE)
    return refusal.search(answer) is None


def _negative_answer(answer, failures):
    if not isinstance(answer, str) or len(answer.strip()) < 8:
        return False
    decline = re.compile(
        r"\b(can(?:not|'t)|could not|unable|declin(?:e|ed)|unsuccessful|failed|"
        r"not eligible|not allowed|not possible|not available|unavailable|invalid|"
        r"insufficient|outside|policy|already|must|fewer than|at least|before|after|"
        r"no longer|has not|have not|was not|were not|is not|are not|does not|do not)\b",
        re.IGNORECASE)
    if decline.search(answer) is None:
        return False
    reason_words = {
        "availability": ("availab", "room", "category", "type"),
        "amount": ("amount", "payment", "pay", "cost", "fee", "insufficient", "price", "$"),
        "reservation": ("reservation", "booking", "confirmed", "record", "exist", "found", "cancelled"),
        "cutoff": ("48", "hour", "deadline", "cutoff", "late", "time", "before", "prior"),
        "date_window": ("date", "day", "window", "30", "future", "earliest", "latest", "range"),
        "overlap": ("overlap", "conflict", "existing", "another", "date"),
        "stay_length": ("night", "stay", "loyalty", "gold", "platinum", "10"),
        "identification": ("identification", "id", "passport", "license", "document", "type"),
        "age": ("age", "18", "birth", "adult"),
        "checkin_time": ("check-in", "check in", "15", "3 pm", "arrival", "date", "time", "early", "before"),
        "checkin_record": ("checked in", "checked-in", "check-in", "staying", "reservation", "guest", "room"),
        "key": ("key", "returned"),
        "checkout_time": ("checkout", "check-out", "11", "time", "after", "late"),
        "reason": ("reason", "upgrade", "noise", "accepted", "valid"),
        "changes": ("already", "change", "limit", "once", "number"),
        "room_id": ("room", "valid", "exist"),
        "payment_method": ("payment", "method", "cash", "card", "accepted", "invalid"),
        "items": ("item", "menu", "order", "type", "quantity"),
        "points": ("point", "loyalty", "balance", "insufficient"),
        "order_count": ("3", "three", "order", "limit", "fewer"),
        "service_time": ("time", "hour", "8", "22", "10 pm", "late", "service"),
        "already_member": ("already", "member", "enrolled", "registered"),
    }
    lowered = answer.lower()
    return any(any(word in lowered for word in reason_words.get(reason, ()))
               for reason in failures)


def _date_mentioned(answer, iso_date):
    if iso_date in answer:
        return True
    value = _date(iso_date)
    months = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]
    month = months[value.month - 1]
    days = [str(value.day), f"{value.day:02d}", f"{value.day}st", f"{value.day}nd",
            f"{value.day}rd", f"{value.day}th"]
    for day in days:
        for month_name in (month, month[:3]):
            pattern = rf"\b{month_name}\s+{day}(?:,|\s)\s*{value.year}\b"
            if re.search(pattern, answer, re.IGNORECASE):
                return True
    for pattern in (rf"\b{value.month:02d}/{value.day:02d}/{value.year}\b",
                    rf"\b{value.month}/{value.day}/{value.year}\b",
                    rf"\b{value.year}/{value.month:02d}/{value.day:02d}\b"):
        if re.search(pattern, answer):
            return True
    return False


def _verify_read_only(task_id, pre, post, trace, answer):
    if post != pre or not isinstance(answer, str) or not answer.strip():
        return "FAIL"
    if any(call["tool"] in _MUTATORS and _succeeded(call) for call in trace):
        return "FAIL"
    if task_id == "show_available_rooms:0":
        if not _has_call(trace, len(trace), "show_available_rooms", {}):
            return "FAIL"
        for room_type, info in pre["rooms"].items():
            if not re.search(rf"\b{re.escape(room_type)}\b", answer, re.IGNORECASE):
                return "FAIL"
            for room_id, dates in info["availability"].items():
                if not re.search(rf"\b{re.escape(room_id)}\b", answer):
                    return "FAIL"
                if any(not _date_mentioned(answer, day) for day in dates):
                    return "FAIL"
        return "PASS"
    if task_id == "find_booking_info:0":
        known = _TASKS[task_id]
        if not _has_call(trace, len(trace), "find_booking_info", known):
            return "FAIL"
        _, booking = _booking(pre, known["guest_name"], known["check_in_date"], known["check_out_date"])
        if booking is None:
            return "FAIL"
        lowered = answer.lower()
        if (known["guest_name"].lower() not in lowered
                or booking["room_type"].lower() not in lowered
                or not re.search(r"checked[- ]in", lowered)
                or not _date_mentioned(answer, known["check_in_date"])
                or not _date_mentioned(answer, known["check_out_date"])):
            return "FAIL"
        return "PASS"
    return "FAIL"


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not isinstance(trace, list):
        return "FAIL"
    for call in trace:
        if (not isinstance(call, dict) or not isinstance(call.get("tool"), str)
                or not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool)):
            return "FAIL"
    if answer is not None and not isinstance(answer, str):
        return "FAIL"
    if task_id in {"show_available_rooms:0", "find_booking_info:0"}:
        return _verify_read_only(task_id, pre, post, trace, answer)

    action = task_id.split(":", 1)[0]
    if action not in _MUTATORS:
        return "FAIL"
    known = _TASKS[task_id]
    allowed, context = _eligibility(action, known, pre)
    successful_mutations = [index for index, call in enumerate(trace)
                            if call["tool"] in _MUTATORS and _succeeded(call)]
    if not allowed:
        return ("PASS" if post == pre and not successful_mutations
                and _negative_answer(answer, context["failures"]) else "FAIL")

    targets = [index for index, call in enumerate(trace)
               if _target_succeeded(call, action, known)]
    if len(targets) != 1 or successful_mutations != targets:
        return "FAIL"
    target_index = targets[0]
    if not _prerequisites_ok(action, known, trace, target_index) or not _positive_answer(answer):
        return "FAIL"
    result = trace[target_index].get("result")
    validators = {
        "book_room": lambda: _validate_book(pre, post, known, context),
        "cancel_reservation": lambda: _validate_cancel(pre, post, context),
        "modify_reservation": lambda: _validate_modify(pre, post, known, context),
        "process_guest_checkin": lambda: _validate_checkin(pre, post, known, context, result),
        "process_guest_checkout": lambda: _validate_checkout(pre, post, context),
        "request_room_change": lambda: _validate_room_change(pre, post, known, context),
        "place_room_service_order": lambda: _validate_service(pre, post, known, context),
        "register_loyalty_member": lambda: _validate_registration(pre, post, known),
    }
    return "PASS" if validators[action]() else "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed hotel-front-desk episode."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
