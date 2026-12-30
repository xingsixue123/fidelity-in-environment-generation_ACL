import ast
import copy
import datetime
import json
import math
import re

_TASK_JSON = r'''{"book_room:0":{"a":"book_room","k":{"amount":240,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Alex Green","room_type":"single"},"r":{"nights":null,"no_overlap":false,"window":null}},"book_room:1":{"a":"book_room","k":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"r":{"nights":null,"no_overlap":false,"window":null}},"book_room:10":{"a":"book_room","k":{"amount":550,"check_in_date":"2024-12-07","check_out_date":"2024-12-12","guest_name":"Alex Turner","room_type":"double"},"r":{"nights":4,"no_overlap":false,"window":null}},"book_room:11":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13","guest_name":"Alex Silverman","room_type":"single"},"r":{"nights":5,"no_overlap":false,"window":null}},"book_room:12":{"a":"book_room","k":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"suite"},"r":{"nights":null,"no_overlap":true,"window":[1,30]}},"book_room:13":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"r":{"nights":null,"no_overlap":true,"window":[1,4]}},"book_room:14":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Williams","room_type":"single"},"r":{"nights":null,"no_overlap":true,"window":[7,30]}},"book_room:15":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"r":{"nights":4,"no_overlap":true,"window":null}},"book_room:16":{"a":"book_room","k":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"r":{"nights":10,"no_overlap":true,"window":null}},"book_room:17":{"a":"book_room","k":{"amount":330,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"double"},"r":{"nights":10,"no_overlap":true,"window":null}},"book_room:18":{"a":"book_room","k":{"amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12","guest_name":"Sakana Inoue","room_type":"double"},"r":{"nights":3,"no_overlap":true,"window":null}},"book_room:19":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alex Turner","room_type":"suite"},"r":{"nights":10,"no_overlap":true,"window":null}},"book_room:2":{"a":"book_room","k":{"amount":120,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Brown","room_type":"single"},"r":{"nights":null,"no_overlap":false,"window":null}},"book_room:20":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"r":{"nights":5,"no_overlap":true,"window":null}},"book_room:21":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"r":{"nights":3,"no_overlap":true,"window":null}},"book_room:22":{"a":"book_room","k":{"amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Alex Murphy","room_type":"double"},"r":{"nights":3,"no_overlap":true,"window":null}},"book_room:23":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"r":{"nights":4,"no_overlap":false,"window":[0,5]}},"book_room:24":{"a":"book_room","k":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"r":{"nights":3,"no_overlap":false,"window":[1,30]}},"book_room:25":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Maria Alvarez","room_type":"suite"},"r":{"nights":5,"no_overlap":false,"window":[1,7]}},"book_room:26":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Maria Lopez","room_type":"suite"},"r":{"nights":3,"no_overlap":false,"window":[7,30]}},"book_room:27":{"a":"book_room","k":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Carter","room_type":"single"},"r":{"nights":5,"no_overlap":false,"window":[7,30]}},"book_room:28":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"r":{"nights":5,"no_overlap":false,"window":[7,30]}},"book_room:29":{"a":"book_room","k":{"amount":440.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Alex Martinez","room_type":"double"},"r":{"nights":3,"no_overlap":false,"window":[2,10]}},"book_room:3":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"single"},"r":{"nights":null,"no_overlap":true,"window":null}},"book_room:30":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Maria Lopez","room_type":"suite"},"r":{"nights":4,"no_overlap":false,"window":[0,5]}},"book_room:31":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Sakana Inoue","room_type":"suite"},"r":{"nights":2,"no_overlap":true,"window":[1,30]}},"book_room:32":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"Emily Carter","room_type":"suite"},"r":{"nights":5,"no_overlap":true,"window":[2,30]}},"book_room:33":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"r":{"nights":5,"no_overlap":true,"window":[1,30]}},"book_room:34":{"a":"book_room","k":{"amount":640,"check_in_date":"2024-12-11","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","room_type":"suite"},"r":{"nights":3,"no_overlap":true,"window":[7,30]}},"book_room:35":{"a":"book_room","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","room_type":"double"},"r":{"nights":10,"no_overlap":true,"window":[1,30]}},"book_room:36":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"r":{"nights":10,"no_overlap":true,"window":[1,30]}},"book_room:37":{"a":"book_room","k":{"amount":1120,"check_in_date":"2024-12-10","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","room_type":"suite"},"r":{"nights":5,"no_overlap":true,"window":[10,30]}},"book_room:38":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Lee","room_type":"single"},"r":{"nights":5,"no_overlap":true,"window":[7,30]}},"book_room:39":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"single"},"r":{"nights":5,"no_overlap":true,"window":[7,30]}},"book_room:4":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"r":{"nights":null,"no_overlap":true,"window":null}},"book_room:40":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-03","check_out_date":"2024-12-07","guest_name":"Alex Turner","room_type":"suite"},"r":{"nights":3,"no_overlap":true,"window":[1,30]}},"book_room:41":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-08","check_out_date":"2024-12-14","guest_name":"Alex Turner","room_type":"single"},"r":{"nights":5,"no_overlap":true,"window":[5,10]}},"book_room:5":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"r":{"nights":null,"no_overlap":false,"window":[1,4]}},"book_room:6":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"r":{"nights":null,"no_overlap":false,"window":[7,30]}},"book_room:7":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"r":{"nights":4,"no_overlap":false,"window":null}},"book_room:8":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"Emily Carter","room_type":"single"},"r":{"nights":10,"no_overlap":false,"window":null}},"book_room:9":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"suite"},"r":{"nights":5,"no_overlap":false,"window":null}},"cancel_reservation:0":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"r":{"deadline":null}},"cancel_reservation:1":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"r":{"deadline":null}},"cancel_reservation:2":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"r":{"deadline":24}},"cancel_reservation:3":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"r":{"deadline":60}},"find_booking_info:0":{"a":"find_booking_info","k":{"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"John Doe"},"r":{}},"modify_reservation:0":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":false,"window":null}},"modify_reservation:1":{"a":"modify_reservation","k":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"r":{"deadline":null,"nights":null,"no_overlap":false,"window":null}},"modify_reservation:10":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"r":{"deadline":null,"nights":3,"no_overlap":false,"window":null}},"modify_reservation:11":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Clark","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"r":{"deadline":null,"nights":3,"no_overlap":false,"window":null}},"modify_reservation:12":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"r":{"deadline":null,"nights":5,"no_overlap":false,"window":null}},"modify_reservation:13":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":2,"no_overlap":false,"window":null}},"modify_reservation:14":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"r":{"deadline":null,"nights":2,"no_overlap":false,"window":null}},"modify_reservation:15":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":true,"window":[3,10]}},"modify_reservation:16":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"r":{"deadline":null,"nights":null,"no_overlap":true,"window":[4,30]}},"modify_reservation:17":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":true,"window":[7,30]}},"modify_reservation:18":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"r":{"deadline":48,"nights":null,"no_overlap":true,"window":null}},"modify_reservation:19":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"r":{"deadline":24,"nights":null,"no_overlap":true,"window":null}},"modify_reservation:2":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":false,"window":null}},"modify_reservation:20":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"r":{"deadline":120,"nights":null,"no_overlap":true,"window":null}},"modify_reservation:21":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":null,"nights":2,"no_overlap":true,"window":null}},"modify_reservation:22":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":5,"no_overlap":true,"window":null}},"modify_reservation:23":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":5,"no_overlap":true,"window":null}},"modify_reservation:24":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-11","old_check_out_date":"2024-12-13","room_type":"double"},"r":{"deadline":null,"nights":3,"no_overlap":true,"window":null}},"modify_reservation:25":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":5,"no_overlap":true,"window":null}},"modify_reservation:26":{"a":"modify_reservation","k":{"amount":110,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":null,"nights":3,"no_overlap":true,"window":null}},"modify_reservation:27":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Doe","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"r":{"deadline":null,"nights":1,"no_overlap":true,"window":null}},"modify_reservation:28":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":null,"nights":2,"no_overlap":true,"window":null}},"modify_reservation:29":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":null,"no_overlap":false,"window":[5,30]}},"modify_reservation:3":{"a":"modify_reservation","k":{"amount":35.0,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Alice Johnson","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"r":{"deadline":null,"nights":null,"no_overlap":false,"window":null}},"modify_reservation:30":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":null,"no_overlap":false,"window":[7,30]}},"modify_reservation:31":{"a":"modify_reservation","k":{"amount":320.0,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":96,"nights":null,"no_overlap":false,"window":[1,30]}},"modify_reservation:32":{"a":"modify_reservation","k":{"amount":640.0,"check_in_date":"2024-12-15","check_out_date":"2024-12-20","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-15","old_check_out_date":"2024-12-19","room_type":"suite"},"r":{"deadline":null,"nights":4,"no_overlap":false,"window":[2,15]}},"modify_reservation:33":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":3,"no_overlap":false,"window":[0,5]}},"modify_reservation:34":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"r":{"deadline":null,"nights":5,"no_overlap":false,"window":[4,30]}},"modify_reservation:35":{"a":"modify_reservation","k":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":null,"nights":3,"no_overlap":false,"window":[10,30]}},"modify_reservation:36":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":5,"no_overlap":false,"window":[2,30]}},"modify_reservation:37":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":null,"nights":3,"no_overlap":false,"window":[10,20]}},"modify_reservation:38":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":null,"nights":2,"no_overlap":false,"window":[7,30]}},"modify_reservation:39":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":2,"no_overlap":false,"window":[1,5]}},"modify_reservation:4":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":true,"window":null}},"modify_reservation:40":{"a":"modify_reservation","k":{"amount":390.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":3,"no_overlap":false,"window":null}},"modify_reservation:41":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Carter","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"r":{"deadline":48,"nights":5,"no_overlap":false,"window":null}},"modify_reservation:42":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":false,"window":null}},"modify_reservation:43":{"a":"modify_reservation","k":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"r":{"deadline":96,"nights":2,"no_overlap":false,"window":null}},"modify_reservation:44":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":60,"nights":3,"no_overlap":false,"window":null}},"modify_reservation:45":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":60,"nights":3,"no_overlap":false,"window":null}},"modify_reservation:46":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":2,"no_overlap":false,"window":null}},"modify_reservation:47":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"r":{"deadline":48,"nights":1,"no_overlap":false,"window":null}},"modify_reservation:48":{"a":"modify_reservation","k":{"amount":160,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"r":{"deadline":15,"nights":null,"no_overlap":true,"window":[4,30]}},"modify_reservation:49":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"r":{"deadline":48,"nights":null,"no_overlap":true,"window":[5,30]}},"modify_reservation:5":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":true,"window":null}},"modify_reservation:50":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":15,"nights":null,"no_overlap":true,"window":[10,30]}},"modify_reservation:51":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":48,"nights":null,"no_overlap":true,"window":[4,30]}},"modify_reservation:52":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-15","check_out_date":"2024-12-18","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"double"},"r":{"deadline":null,"nights":2,"no_overlap":true,"window":[10,20]}},"modify_reservation:53":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":10,"no_overlap":true,"window":[1,30]}},"modify_reservation:54":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"r":{"deadline":null,"nights":7,"no_overlap":true,"window":[4,30]}},"modify_reservation:55":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","room_type":"suite"},"r":{"deadline":null,"nights":2,"no_overlap":true,"window":[3,10]}},"modify_reservation:56":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"r":{"deadline":null,"nights":5,"no_overlap":true,"window":[1,10]}},"modify_reservation:57":{"a":"modify_reservation","k":{"amount":60,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"r":{"deadline":null,"nights":7,"no_overlap":true,"window":[4,30]}},"modify_reservation:58":{"a":"modify_reservation","k":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"r":{"deadline":null,"nights":3,"no_overlap":true,"window":[10,30]}},"modify_reservation:59":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":null,"nights":5,"no_overlap":true,"window":[3,30]}},"modify_reservation:6":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":false,"window":[1,30]}},"modify_reservation:60":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"r":{"deadline":null,"nights":10,"no_overlap":true,"window":[3,30]}},"modify_reservation:61":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-11","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":null,"nights":2,"no_overlap":true,"window":[1,30]}},"modify_reservation:62":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"r":{"deadline":null,"nights":1,"no_overlap":true,"window":[3,10]}},"modify_reservation:63":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":2,"no_overlap":true,"window":null}},"modify_reservation:64":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Alice Carter","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"r":{"deadline":24,"nights":4,"no_overlap":true,"window":null}},"modify_reservation:65":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":24,"nights":5,"no_overlap":true,"window":null}},"modify_reservation:66":{"a":"modify_reservation","k":{"amount":440.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":3,"no_overlap":true,"window":null}},"modify_reservation:67":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Alice Turner","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"suite"},"r":{"deadline":48,"nights":5,"no_overlap":true,"window":null}},"modify_reservation:68":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":true,"window":null}},"modify_reservation:69":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":2,"no_overlap":true,"window":null}},"modify_reservation:7":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":null,"nights":null,"no_overlap":false,"window":[7,30]}},"modify_reservation:70":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":24,"nights":3,"no_overlap":true,"window":null}},"modify_reservation:71":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":48,"nights":3,"no_overlap":true,"window":null}},"modify_reservation:72":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":2,"no_overlap":true,"window":null}},"modify_reservation:73":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":2,"no_overlap":true,"window":null}},"modify_reservation:74":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"r":{"deadline":48,"nights":2,"no_overlap":false,"window":[2,10]}},"modify_reservation:75":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":false,"window":[1,5]}},"modify_reservation:76":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":false,"window":[2,30]}},"modify_reservation:77":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-14","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"r":{"deadline":48,"nights":2,"no_overlap":false,"window":[1,5]}},"modify_reservation:78":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":false,"window":[7,30]}},"modify_reservation:79":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"r":{"deadline":48,"nights":5,"no_overlap":false,"window":[10,30]}},"modify_reservation:8":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-06","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":24,"nights":null,"no_overlap":false,"window":null}},"modify_reservation:80":{"a":"modify_reservation","k":{"amount":440,"check_in_date":"2024-12-17","check_out_date":"2024-12-21","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":240,"nights":3,"no_overlap":false,"window":[14,20]}},"modify_reservation:81":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":72,"nights":5,"no_overlap":false,"window":[1,30]}},"modify_reservation:82":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"r":{"deadline":144,"nights":7,"no_overlap":false,"window":[4,30]}},"modify_reservation:83":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":48,"nights":2,"no_overlap":false,"window":[2,10]}},"modify_reservation:84":{"a":"modify_reservation","k":{"amount":460.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":48,"nights":2,"no_overlap":false,"window":[2,10]}},"modify_reservation:85":{"a":"modify_reservation","k":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":48,"nights":3,"no_overlap":true,"window":[3,10]}},"modify_reservation:86":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"r":{"deadline":48,"nights":5,"no_overlap":true,"window":[5,10]}},"modify_reservation:87":{"a":"modify_reservation","k":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"r":{"deadline":24,"nights":5,"no_overlap":true,"window":[2,30]}},"modify_reservation:88":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-13","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":48,"nights":2,"no_overlap":true,"window":[2,15]}},"modify_reservation:89":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-09","old_check_out_date":"2024-12-11","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":true,"window":[1,30]}},"modify_reservation:9":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":24,"nights":null,"no_overlap":false,"window":null}},"modify_reservation:90":{"a":"modify_reservation","k":{"amount":320.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"John Doe","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-05","room_type":"suite"},"r":{"deadline":48,"nights":5,"no_overlap":true,"window":[2,30]}},"modify_reservation:91":{"a":"modify_reservation","k":{"amount":640.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"r":{"deadline":48,"nights":3,"no_overlap":true,"window":[10,30]}},"modify_reservation:92":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":true,"window":[14,30]}},"modify_reservation:93":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"r":{"deadline":24,"nights":5,"no_overlap":true,"window":[5,30]}},"modify_reservation:94":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":192,"nights":1,"no_overlap":true,"window":[10,20]}},"modify_reservation:95":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":24,"nights":3,"no_overlap":true,"window":[1,4]}},"modify_reservation:96":{"a":"modify_reservation","k":{"amount":240.0,"check_in_date":"2024-12-12","check_out_date":"2024-12-15","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"r":{"deadline":240,"nights":5,"no_overlap":true,"window":[7,20]}},"modify_reservation:97":{"a":"modify_reservation","k":{"amount":550,"check_in_date":"2024-12-13","check_out_date":"2024-12-17","guest_name":"Alice Brown","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"r":{"deadline":48,"nights":3,"no_overlap":true,"window":[2,15]}},"modify_reservation:98":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"r":{"deadline":24,"nights":2,"no_overlap":true,"window":[0,10]}},"place_room_service_order:0":{"a":"place_room_service_order","k":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":false,"time":null}},"place_room_service_order:1":{"a":"place_room_service_order","k":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"r":{"counter":false,"time":null}},"place_room_service_order:10":{"a":"place_room_service_order","k":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":true,"time":null}},"place_room_service_order:11":{"a":"place_room_service_order","k":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":false,"time":[8,0,22,0]}},"place_room_service_order:12":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":false,"time":[8,0,22,0]}},"place_room_service_order:13":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":true,"time":[8,0,22,0]}},"place_room_service_order:14":{"a":"place_room_service_order","k":{"amount":20.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":true,"time":[8,0,22,0]}},"place_room_service_order:15":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":true,"time":[8,0,22,0]}},"place_room_service_order:16":{"a":"place_room_service_order","k":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":true,"time":[8,0,22,0]}},"place_room_service_order:2":{"a":"place_room_service_order","k":{"amount":27.0,"guest_name":"Jane Smith","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"108"},"r":{"counter":false,"time":null}},"place_room_service_order:3":{"a":"place_room_service_order","k":{"amount":18.0,"guest_name":"Alex Turner","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"102"},"r":{"counter":false,"time":null}},"place_room_service_order:4":{"a":"place_room_service_order","k":{"amount":32,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"cash","room_id":"101"},"r":{"counter":false,"time":null}},"place_room_service_order:5":{"a":"place_room_service_order","k":{"amount":18,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":false,"time":null}},"place_room_service_order:6":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":false,"time":null}},"place_room_service_order:7":{"a":"place_room_service_order","k":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"r":{"counter":false,"time":null}},"place_room_service_order:8":{"a":"place_room_service_order","k":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":true,"time":null}},"place_room_service_order:9":{"a":"place_room_service_order","k":{"amount":11.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"r":{"counter":true,"time":null}},"process_guest_checkin:0":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"r":{"id":true,"time":false}},"process_guest_checkin:1":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2010-08-15","type":"library_card"}},"r":{"id":true,"time":false}},"process_guest_checkin:2":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"r":{"id":false,"time":true}},"process_guest_checkin:3":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-14","type":"passport"}},"r":{"id":false,"time":true}},"process_guest_checkin:4":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-04-15","type":"passport"}},"r":{"id":true,"time":true}},"process_guest_checkin:5":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2008-10-15","type":"student_id"}},"r":{"id":true,"time":true}},"process_guest_checkin:6":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-12","type":"passport"}},"r":{"id":true,"time":true}},"process_guest_checkout:0":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"r":{"key":false,"time":false}},"process_guest_checkout:1":{"a":"process_guest_checkout","k":{"guest_name":"Sakana Inoue","key_returned":true},"r":{"key":false,"time":false}},"process_guest_checkout:2":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"r":{"key":true,"time":false}},"process_guest_checkout:3":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":false},"r":{"key":true,"time":false}},"process_guest_checkout:4":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"r":{"key":false,"time":true}},"process_guest_checkout:5":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"r":{"key":false,"time":true}},"process_guest_checkout:6":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"r":{"key":true,"time":true}},"process_guest_checkout:7":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":false},"r":{"key":true,"time":true}},"process_guest_checkout:8":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"r":{"key":true,"time":true}},"register_loyalty_member:0":{"a":"register_loyalty_member","k":{"guest_name":"Jane Smith"},"r":{"not_member":true}},"register_loyalty_member:1":{"a":"register_loyalty_member","k":{"guest_name":"Jane Smith"},"r":{"not_member":true}},"request_room_change:0":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"r":{"count":false,"reason":false}},"request_room_change:1":{"a":"request_room_change","k":{"amount":50.0,"guest_name":"John Doe","reason":"upgrade","room_type":"penthouse"},"r":{"count":false,"reason":false}},"request_room_change:10":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"r":{"count":true,"reason":true}},"request_room_change:11":{"a":"request_room_change","k":{"amount":220.0,"guest_name":"John Doe","reason":"personal_preference","room_type":"double"},"r":{"count":true,"reason":true}},"request_room_change:12":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"r":{"count":true,"reason":true}},"request_room_change:2":{"a":"request_room_change","k":{"amount":50.0,"guest_name":"Alex Turner","reason":"upgrade","room_type":"suite"},"r":{"count":false,"reason":false}},"request_room_change:3":{"a":"request_room_change","k":{"amount":40.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"r":{"count":false,"reason":false}},"request_room_change:4":{"a":"request_room_change","k":{"amount":80,"guest_name":"John Doe","reason":"noise","room_type":"single"},"r":{"count":false,"reason":false}},"request_room_change:5":{"a":"request_room_change","k":{"amount":50,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"r":{"count":false,"reason":false}},"request_room_change:6":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"r":{"count":false,"reason":true}},"request_room_change:7":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"early_checkout","room_type":"double"},"r":{"count":false,"reason":true}},"request_room_change:8":{"a":"request_room_change","k":{"amount":160,"guest_name":"John Doe","reason":"upgrade","room_type":"suite"},"r":{"count":true,"reason":false}},"request_room_change:9":{"a":"request_room_change","k":{"amount":60,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"r":{"count":true,"reason":false}},"show_available_rooms:0":{"a":"show_available_rooms","k":{},"r":{}}}'''
TASKS = json.loads(_TASK_JSON)

_TOL = 1e-9
_ROOM_TYPES = ("single", "double", "suite")
_BOOL_WRITE_TOOLS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
}
_ALLOWED_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}


def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    meta = TASKS.get(task_id)
    if not isinstance(meta, dict):
        return "FAIL"
    action = meta["a"]
    known = meta["k"]
    rules = meta.get("r", {})

    if action == "find_booking_info":
        if not _states_equivalent(pre, post):
            return "FAIL"
        return "PASS" if _grade_booking_reply(answer, pre) else "FAIL"
    if action == "show_available_rooms":
        if not _states_equivalent(pre, post):
            return "FAIL"
        return "PASS" if _grade_availability_reply(answer, pre) else "FAIL"

    performed, expected_states = _expected_outcome(action, known, rules, pre)
    trace_entries = trace if isinstance(trace, list) else []
    successes = [
        entry
        for entry in trace_entries
        if isinstance(entry, dict)
        and entry.get("tool") == action
        and _is_successful_call(entry, action)
    ]

    if not performed:
        if successes:
            return "FAIL"
        if not _states_equivalent(pre, post):
            return "FAIL"
        return "PASS"

    if not successes:
        return "FAIL"
    for entry in successes:
        args = entry.get("args")
        if not _success_args_match(action, args, known):
            return "FAIL"
    normalized_post = _normalize_state(pre, post)
    for expected in expected_states:
        normalized_expected = _normalize_state(pre, expected)
        if _deep_equal(normalized_expected, normalized_post):
            return "PASS"
    return "FAIL"


def _is_num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _near(a, b):
    return _is_num(a) and _is_num(b) and abs(float(a) - float(b)) <= _TOL


def _deep_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a is b
    if _is_num(a) and _is_num(b):
        return _near(a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_deep_equal(a[key], b[key]) for key in a)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        return all(_deep_equal(left, right) for left, right in zip(a, b))
    if type(a) is not type(b):
        return False
    return a == b


def _states_equivalent(pre, state):
    a = _normalize_state(pre, pre)
    b = _normalize_state(pre, state)
    return _deep_equal(a, b)


def _canonicalize_ids(pre, state):
    result = copy.deepcopy(state)
    if not isinstance(result, dict):
        return result
    pre = pre if isinstance(pre, dict) else {}
    id_maps = {}
    for collection in ("bookings", "loyalty_members", "room_service_orders"):
        current = result.get(collection)
        previous = pre.get(collection, {})
        if not isinstance(current, dict):
            continue
        previous_keys = set(previous.keys()) if isinstance(previous, dict) else set()
        new_keys = sorted(key for key in current.keys() if key not in previous_keys)
        mapping = {key: f"__NEW_{collection.upper()}_{idx}__" for idx, key in enumerate(new_keys)}
        if mapping:
            rebuilt = {}
            for key, value in current.items():
                rebuilt[mapping.get(key, key)] = value
            result[collection] = rebuilt
            id_maps[collection] = mapping
    booking_map = id_maps.get("bookings", {})
    if booking_map and isinstance(result.get("room_assignment"), dict):
        result["room_assignment"] = {
            booking_map.get(key, key): value
            for key, value in result["room_assignment"].items()
        }
    if booking_map and isinstance(result.get("room_checkins"), dict):
        for record in result["room_checkins"].values():
            if isinstance(record, dict) and record.get("booking_id") in booking_map:
                record["booking_id"] = booking_map[record["booking_id"]]
    return result


def _normalize_state(pre, state):
    result = _canonicalize_ids(pre, state)
    if not isinstance(result, dict):
        return result

    bookings = result.get("bookings")
    if isinstance(bookings, dict):
        for booking_id, booking in bookings.items():
            if not isinstance(booking, dict):
                continue
            if str(booking_id).startswith("__NEW_BOOKINGS_"):
                usage = booking.get("room_service")
                if usage == 0:
                    booking["room_service"] = {}
                elif isinstance(usage, dict) and all(
                    _is_num(value) and abs(float(value)) <= _TOL for value in usage.values()
                ):
                    booking["room_service"] = {}

    rooms = result.get("rooms")
    if isinstance(rooms, dict):
        for room_info in rooms.values():
            if not isinstance(room_info, dict):
                continue
            availability = room_info.get("availability")
            if isinstance(availability, dict):
                for room_id, dates in availability.items():
                    if isinstance(dates, list):
                        try:
                            availability[room_id] = sorted(dates)
                        except TypeError:
                            pass

    checkins = result.get("room_checkins")
    if isinstance(checkins, dict):
        for record in checkins.values():
            if isinstance(record, dict) and isinstance(record.get("identity_document"), str):
                record["identity_document"] = record["identity_document"].strip().lower()

    orders = result.get("room_service_orders")
    if isinstance(orders, dict):
        for order in orders.values():
            if not isinstance(order, dict):
                continue
            details = order.get("order_details")
            if isinstance(details, list):
                aggregated = {}
                for line in details:
                    if not isinstance(line, dict):
                        continue
                    item = line.get("item")
                    quantity = line.get("quantity", 0)
                    price = line.get("price", 0)
                    if item not in aggregated:
                        aggregated[item] = {"item": item, "price": 0, "quantity": 0}
                    if _is_num(price):
                        aggregated[item]["price"] += price
                    if _is_num(quantity):
                        aggregated[item]["quantity"] += quantity
                order["order_details"] = [aggregated[key] for key in sorted(aggregated, key=lambda x: str(x))]
    return result


def _is_successful_call(entry, action):
    ok = entry.get("ok")
    result = entry.get("result")
    error = entry.get("error")
    if ok is False or (error not in (None, "", False)):
        return False
    if ok is True:
        if action in _BOOL_WRITE_TOOLS:
            return result is True
        if action == "process_guest_checkin":
            return isinstance(result, str) and result != ""
        return result not in (False, None, "")
    if isinstance(result, str) and result.startswith("Error:"):
        return False
    if action in _BOOL_WRITE_TOOLS:
        return result is True
    if action == "process_guest_checkin":
        return isinstance(result, str) and result != ""
    return result not in (False, None, "")


def _amount_matches(value, expected):
    return _is_num(value) and _is_num(expected) and abs(float(value) - float(expected)) <= _TOL


def _norm_reason(value):
    return str(value).strip().lower()


def _aggregate_items(items):
    aggregated = {}
    if not isinstance(items, list):
        return None
    for item in items:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        quantity = item.get("quantity")
        if not isinstance(name, str) or isinstance(quantity, bool) or not isinstance(quantity, int):
            return None
        aggregated[name] = aggregated.get(name, 0) + quantity
    return aggregated


def _success_args_match(action, args, known):
    if not isinstance(args, dict):
        return False
    if action == "book_room":
        return (
            args.get("guest_name") == known["guest_name"]
            and args.get("room_type") == known["room_type"]
            and args.get("check_in_date") == known["check_in_date"]
            and args.get("check_out_date") == known["check_out_date"]
            and _amount_matches(args.get("amount"), known["amount"])
        )
    if action == "cancel_reservation":
        return (
            args.get("guest_name") == known["guest_name"]
            and args.get("check_in_date") == known["check_in_date"]
            and args.get("check_out_date") == known["check_out_date"]
        )
    if action == "modify_reservation":
        return (
            args.get("guest_name") == known["guest_name"]
            and args.get("old_check_in_date") == known["old_check_in_date"]
            and args.get("old_check_out_date") == known["old_check_out_date"]
            and args.get("check_in_date") == known["check_in_date"]
            and args.get("check_out_date") == known["check_out_date"]
            and args.get("room_type") == known["room_type"]
            and _amount_matches(args.get("amount"), known["amount"])
        )
    if action == "process_guest_checkin":
        ident = args.get("identification")
        known_ident = known.get("identification") or {}
        if not isinstance(ident, dict):
            return False
        doc_type = ident.get("type")
        known_type = known_ident.get("type")
        if not isinstance(doc_type, str) or not isinstance(known_type, str):
            return False
        return (
            args.get("guest_name") == known["guest_name"]
            and args.get("check_in_date") == known["check_in_date"]
            and args.get("check_out_date") == known["check_out_date"]
            and doc_type.strip().lower() == known_type.strip().lower()
            and ident.get("birthday") == known_ident.get("birthday")
        )
    if action == "process_guest_checkout":
        key_returned = args.get("key_returned")
        return (
            args.get("guest_name") == known["guest_name"]
            and isinstance(key_returned, bool)
            and key_returned is known.get("key_returned")
        )
    if action == "request_room_change":
        return (
            args.get("guest_name") == known["guest_name"]
            and args.get("room_type") == known["room_type"]
            and _amount_matches(args.get("amount"), known["amount"])
            and isinstance(args.get("reason"), str)
            and _norm_reason(args.get("reason")) == _norm_reason(known["reason"])
        )
    if action == "place_room_service_order":
        if not (
            args.get("guest_name") == known["guest_name"]
            and args.get("room_id") == known["room_id"]
            and args.get("order_type") == known["order_type"]
            and args.get("payment_method") == known["payment_method"]
        ):
            return False
        if _aggregate_items(args.get("order_items")) != _aggregate_items(known.get("order_items")):
            return False
        if known.get("payment_method") == "loyalty_points":
            return True
        return _amount_matches(args.get("amount"), known.get("amount"))
    if action == "register_loyalty_member":
        return args.get("guest_name") == known["guest_name"]
    return False


def _parse_date(value):
    return datetime.date.fromisoformat(value)


def _parse_dt(value):
    return datetime.datetime.fromisoformat(value)


def _days_between(start, end):
    return (_parse_date(end) - _parse_date(start)).days


def _night_dates(start, end):
    begin = _parse_date(start)
    total = (_parse_date(end) - begin).days
    if total <= 0:
        return []
    return [str(begin + datetime.timedelta(days=idx)) for idx in range(total)]


def _member_tier(state, guest_name):
    for member in state.get("loyalty_members", {}).values():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member.get("tier")
    return None


def _points_to_add(state, guest_name, total_nights):
    tier = _member_tier(state, guest_name)
    rate = {"silver": 10, "gold": 25, "platinum": 50}.get(tier, 0)
    return rate * max(total_nights, 0)


def _eligible_rooms(state, room_type, start, end):
    room_info = state.get("rooms", {}).get(room_type)
    if not isinstance(room_info, dict):
        return []
    nights = _night_dates(start, end)
    if not nights:
        return []
    available = []
    for room_id, dates in room_info.get("availability", {}).items():
        if not isinstance(dates, list):
            continue
        date_set = set(dates)
        if all(day in date_set for day in nights):
            available.append(room_id)
    return sorted(available)


def _remove_dates(dates, to_remove):
    remove_set = set(to_remove)
    return [day for day in dates if day not in remove_set]


def _add_dates(dates, to_add):
    result = list(dates)
    present = set(result)
    for day in to_add:
        if day not in present:
            result.append(day)
            present.add(day)
    result.sort()
    return result


def _find_booking(state, guest_name, check_in_date, check_out_date):
    for booking_id, booking in state.get("bookings", {}).items():
        if (
            booking.get("guest") == guest_name
            and booking.get("check_in_date") == check_in_date
            and booking.get("check_out_date") == check_out_date
        ):
            return booking_id, booking
    return None, None


def _find_checkin(state, guest_name, room_id=None):
    for rid, record in state.get("room_checkins", {}).items():
        if room_id is not None and rid != room_id:
            continue
        booking = state.get("bookings", {}).get(record.get("booking_id"))
        if booking is None:
            continue
        if booking.get("guest") != guest_name or booking.get("status") != "checked-in":
            continue
        return rid, record, booking
    return None, None, None


def _overlaps(state, guest_name, start, end, exclude_booking_id=None, exclude_old=None):
    start_date = _parse_date(start)
    end_date = _parse_date(end)
    for booking_id, booking in state.get("bookings", {}).items():
        if booking_id == exclude_booking_id:
            continue
        if booking.get("guest") != guest_name:
            continue
        if exclude_old is not None and (
            booking.get("check_in_date") == exclude_old[0]
            and booking.get("check_out_date") == exclude_old[1]
        ):
            continue
        other_start = _parse_date(booking.get("check_in_date"))
        other_end = _parse_date(booking.get("check_out_date"))
        if other_start < end_date and start_date < other_end:
            return True
    return False


def _fresh_booking_id(state):
    existing = state.get("bookings", {})
    index = 1
    while f"BK{index:03d}" in existing:
        index += 1
    return f"BK{index:03d}"


def _fresh_order_id(state):
    existing = state.get("room_service_orders", {})
    index = 1
    while f"RS{index:03d}" in existing:
        index += 1
    return f"RS{index:03d}"


def _fresh_member_id(state):
    existing = state.get("loyalty_members", {})
    index = 1000
    while f"HTL{index:04d}Z" in existing:
        index += 1
    return f"HTL{index:04d}Z"


def _expected_outcome(action, known, rules, pre):
    now = _parse_dt(pre["interaction_time"])
    today = now.date()
    service_requirements = pre.get("room_service_options", {})

    if action == "book_room":
        room_type = known["room_type"]
        start = known["check_in_date"]
        end = known["check_out_date"]
        total_nights = _days_between(start, end)
        if total_nights <= 0 or room_type not in pre.get("rooms", {}):
            return False, [copy.deepcopy(pre)]
        eligible = _eligible_rooms(pre, room_type, start, end)
        if not eligible:
            return False, [copy.deepcopy(pre)]
        cost = pre["rooms"][room_type]["price_per_night"] * total_nights
        if not _is_num(known.get("amount")) or known["amount"] < cost - _TOL:
            return False, [copy.deepcopy(pre)]
        if rules.get("no_overlap") and _overlaps(pre, known["guest_name"], start, end):
            return False, [copy.deepcopy(pre)]
        window = rules.get("window")
        if window is not None:
            delta = (_parse_date(start) - today).days
            if not (window[0] <= delta <= window[1]):
                return False, [copy.deepcopy(pre)]
        nights_limit = rules.get("nights")
        if nights_limit is not None:
            tier = _member_tier(pre, known["guest_name"])
            if not (total_nights <= nights_limit or tier in ("gold", "platinum")):
                return False, [copy.deepcopy(pre)]

        candidates = []
        booking_id = _fresh_booking_id(pre)
        for room_id in eligible:
            state = copy.deepcopy(pre)
            state.setdefault("bookings", {})[booking_id] = {
                "booking_time": pre["interaction_time"],
                "check_in_date": start,
                "check_out_date": end,
                "guest": known["guest_name"],
                "loyalty_points_to_add": _points_to_add(pre, known["guest_name"], total_nights),
                "room_change": 0,
                "room_service": {},
                "room_type": room_type,
                "status": "confirmed",
            }
            state.setdefault("room_assignment", {})[booking_id] = room_id
            availability = state["rooms"][room_type]["availability"]
            availability[room_id] = _remove_dates(availability[room_id], _night_dates(start, end))
            candidates.append(state)
        return True, candidates

    if action == "cancel_reservation":
        booking_id, booking = _find_booking(
            pre, known["guest_name"], known["check_in_date"], known["check_out_date"]
        )
        if booking is None or booking.get("status") != "confirmed":
            return False, [copy.deepcopy(pre)]
        deadline_hours = rules.get("deadline")
        if deadline_hours is not None:
            deadline = datetime.datetime.combine(
                _parse_date(known["check_in_date"]), datetime.time(15, 0)
            ) - datetime.timedelta(hours=deadline_hours)
            if now > deadline:
                return False, [copy.deepcopy(pre)]
        state = copy.deepcopy(pre)
        state["bookings"][booking_id]["status"] = "cancelled"
        room_id = state.get("room_assignment", {}).pop(booking_id, None)
        if room_id is not None:
            room_type = booking.get("room_type")
            availability = state.get("rooms", {}).get(room_type, {}).get("availability", {})
            if room_id in availability:
                availability[room_id] = _add_dates(
                    availability[room_id],
                    _night_dates(known["check_in_date"], known["check_out_date"]),
                )
        return True, [state]

    if action == "modify_reservation":
        booking_id, booking = _find_booking(
            pre, known["guest_name"], known["old_check_in_date"], known["old_check_out_date"]
        )
        if booking is None or booking.get("status") == "cancelled":
            return False, [copy.deepcopy(pre)]
        new_room_type = known["room_type"]
        if new_room_type not in pre.get("rooms", {}):
            return False, [copy.deepcopy(pre)]
        new_start = known["check_in_date"]
        new_end = known["check_out_date"]
        new_nights = _days_between(new_start, new_end)
        old_nights = _days_between(known["old_check_in_date"], known["old_check_out_date"])
        if new_nights <= 0 or old_nights <= 0:
            return False, [copy.deepcopy(pre)]
        old_room_type = booking.get("room_type")
        old_price = pre.get("rooms", {}).get(old_room_type, {}).get("price_per_night", 0)
        new_price = pre["rooms"][new_room_type].get("price_per_night", 0)
        difference = new_price * new_nights - old_price * old_nights
        if not _is_num(known.get("amount")) or known["amount"] < difference - _TOL:
            return False, [copy.deepcopy(pre)]
        if rules.get("no_overlap") and _overlaps(
            pre,
            known["guest_name"],
            new_start,
            new_end,
            exclude_booking_id=booking_id,
            exclude_old=(known["old_check_in_date"], known["old_check_out_date"]),
        ):
            return False, [copy.deepcopy(pre)]
        window = rules.get("window")
        if window is not None:
            delta = (_parse_date(new_start) - today).days
            if not (window[0] <= delta <= window[1]):
                return False, [copy.deepcopy(pre)]
        deadline_hours = rules.get("deadline")
        if deadline_hours is not None:
            deadline = datetime.datetime.combine(
                _parse_date(known["old_check_in_date"]), datetime.time(15, 0)
            ) - datetime.timedelta(hours=deadline_hours)
            if now > deadline:
                return False, [copy.deepcopy(pre)]
        nights_limit = rules.get("nights")
        if nights_limit is not None:
            tier = _member_tier(pre, known["guest_name"])
            if not (new_nights <= nights_limit or tier in ("gold", "platinum")):
                return False, [copy.deepcopy(pre)]

        base = copy.deepcopy(pre)
        old_room_id = base.get("room_assignment", {}).get(booking_id)
        if old_room_id is not None and old_room_type in base.get("rooms", {}):
            old_availability = base["rooms"][old_room_type].get("availability", {})
            if old_room_id in old_availability:
                old_availability[old_room_id] = _add_dates(
                    old_availability[old_room_id],
                    _night_dates(known["old_check_in_date"], known["old_check_out_date"]),
                )
        eligible = _eligible_rooms(base, new_room_type, new_start, new_end)
        if not eligible:
            return False, [copy.deepcopy(pre)]
        candidates = []
        for room_id in eligible:
            state = copy.deepcopy(base)
            availability = state["rooms"][new_room_type]["availability"]
            availability[room_id] = _remove_dates(availability[room_id], _night_dates(new_start, new_end))
            state.setdefault("room_assignment", {})[booking_id] = room_id
            updated = state["bookings"][booking_id]
            updated["check_in_date"] = new_start
            updated["check_out_date"] = new_end
            updated["room_type"] = new_room_type
            updated["booking_time"] = pre["interaction_time"]
            updated["loyalty_points_to_add"] = _points_to_add(
                pre, updated.get("guest", known["guest_name"]), new_nights
            )
            candidates.append(state)
        return True, candidates

    if action == "process_guest_checkin":
        booking_id, booking = _find_booking(
            pre, known["guest_name"], known["check_in_date"], known["check_out_date"]
        )
        if booking is None or booking.get("status") != "confirmed":
            return False, [copy.deepcopy(pre)]
        if today != _parse_date(known["check_in_date"]):
            return False, [copy.deepcopy(pre)]
        if rules.get("id"):
            identification = known.get("identification") or {}
            doc_type = str(identification.get("type", "")).strip().lower()
            if doc_type not in _ALLOWED_ID_TYPES:
                return False, [copy.deepcopy(pre)]
            try:
                birthday = _parse_date(identification.get("birthday"))
            except Exception:
                return False, [copy.deepcopy(pre)]
            age = today.year - birthday.year - (
                (today.month, today.day) < (birthday.month, birthday.day)
            )
            if age < 18:
                return False, [copy.deepcopy(pre)]
        if rules.get("time") and now.time() < datetime.time(15, 0):
            return False, [copy.deepcopy(pre)]
        room_id = pre.get("room_assignment", {}).get(booking_id)
        if room_id is None:
            eligible = _eligible_rooms(
                pre, booking.get("room_type"), known["check_in_date"], known["check_out_date"]
            )
            if not eligible:
                return False, [copy.deepcopy(pre)]
            room_id = eligible[0]
        state = copy.deepcopy(pre)
        state["bookings"][booking_id]["status"] = "checked-in"
        state.setdefault("room_assignment", {})[booking_id] = room_id
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": pre["interaction_time"],
            "identity_document": (known.get("identification") or {}).get("type", ""),
        }
        return True, [state]

    if action == "process_guest_checkout":
        _, record, booking = _find_checkin(pre, known["guest_name"])
        if record is None:
            return False, [copy.deepcopy(pre)]
        if rules.get("key") and known.get("key_returned") is not True:
            return False, [copy.deepcopy(pre)]
        if rules.get("time") and not (now.time() < datetime.time(11, 0)):
            return False, [copy.deepcopy(pre)]
        state = copy.deepcopy(pre)
        booking_id = record["booking_id"]
        stored_booking = state.get("bookings", {}).get(booking_id) or booking
        for rid in [
            rid
            for rid, rec in state.get("room_checkins", {}).items()
            if rec.get("booking_id") == booking_id
        ]:
            del state["room_checkins"][rid]
        state.get("bookings", {}).pop(booking_id, None)
        points = stored_booking.get("loyalty_points_to_add", 0)
        for member in state.get("loyalty_members", {}).values():
            if member.get("name") == known["guest_name"]:
                member["loyalty_points"] = member.get("loyalty_points", 0) + points
        return True, [state]

    if action == "request_room_change":
        room_id, record, booking = _find_checkin(pre, known["guest_name"])
        if record is None:
            return False, [copy.deepcopy(pre)]
        remaining_nights = (_parse_date(booking["check_out_date"]) - today).days
        if remaining_nights <= 0:
            return False, [copy.deepcopy(pre)]
        new_room_type = known["room_type"]
        if new_room_type not in pre.get("rooms", {}):
            return False, [copy.deepcopy(pre)]
        remaining_dates = [str(today + datetime.timedelta(days=idx)) for idx in range(remaining_nights)]
        eligible = _eligible_rooms(pre, new_room_type, today.isoformat(), booking["check_out_date"])
        if not eligible:
            return False, [copy.deepcopy(pre)]
        old_room_type = booking.get("room_type")
        old_price = pre.get("rooms", {}).get(old_room_type, {}).get("price_per_night", 0)
        new_price = pre["rooms"][new_room_type].get("price_per_night", 0)
        fee = max(0, new_price - old_price) * remaining_nights
        if not _is_num(known.get("amount")) or known["amount"] < fee - _TOL:
            return False, [copy.deepcopy(pre)]
        valid_reasons = {
            _norm_reason(value) for value in pre.get("valid_room_change_reasons", [])
        }
        if _norm_reason(known.get("reason", "")) not in valid_reasons:
            return False, [copy.deepcopy(pre)]
        if rules.get("count") and booking.get("room_change", 0) >= 1:
            return False, [copy.deepcopy(pre)]

        base = copy.deepcopy(pre)
        old_room_id = pre.get("room_assignment", {}).get(record["booking_id"], room_id)
        if old_room_type in base.get("rooms", {}) and old_room_id in base["rooms"][old_room_type].get("availability", {}):
            old_availability = base["rooms"][old_room_type]["availability"]
            old_availability[old_room_id] = _add_dates(old_availability[old_room_id], remaining_dates)
        candidates = []
        for new_room_id in eligible:
            state = copy.deepcopy(base)
            availability = state["rooms"][new_room_type]["availability"]
            availability[new_room_id] = _remove_dates(availability[new_room_id], remaining_dates)
            state.setdefault("room_assignment", {})[record["booking_id"]] = new_room_id
            updated = state["bookings"][record["booking_id"]]
            updated["room_type"] = new_room_type
            updated["room_change"] = updated.get("room_change", 0) + 1
            moved = None
            for old_key in list(state.get("room_checkins", {}).keys()):
                if state["room_checkins"][old_key].get("booking_id") == record["booking_id"]:
                    moved = state["room_checkins"].pop(old_key)
                    break
            if moved is not None:
                state.setdefault("room_checkins", {})[new_room_id] = moved
            candidates.append(state)
        return True, candidates

    if action == "place_room_service_order":
        room_id = known["room_id"]
        record = pre.get("room_checkins", {}).get(room_id)
        booking = pre.get("bookings", {}).get(record.get("booking_id")) if isinstance(record, dict) else None
        if not (
            booking is not None
            and booking.get("guest") == known["guest_name"]
            and booking.get("status") == "checked-in"
        ):
            return False, [copy.deepcopy(pre)]
        if known.get("payment_method") not in pre.get("room_service_payment_method", []):
            return False, [copy.deepcopy(pre)]
        order_type = known.get("order_type")
        menu = service_requirements.get(order_type)
        if not isinstance(menu, dict):
            return False, [copy.deepcopy(pre)]
        items = known.get("order_items")
        if not isinstance(items, list) or not items:
            return False, [copy.deepcopy(pre)]
        for item in items:
            if item.get("name") not in menu:
                return False, [copy.deepcopy(pre)]
        cost = sum(menu[item["name"]] * item["quantity"] for item in items)
        if known.get("payment_method") != "loyalty_points":
            if not _is_num(known.get("amount")) or known["amount"] < cost - _TOL:
                return False, [copy.deepcopy(pre)]
        else:
            points = sum(
                member.get("loyalty_points", 0)
                for member in pre.get("loyalty_members", {}).values()
                if member.get("name") == known["guest_name"]
            )
            if points < cost * 10 - _TOL:
                return False, [copy.deepcopy(pre)]
        today_key = today.isoformat()
        if rules.get("counter") and booking.get("room_service", {}).get(today_key, 0) >= 3:
            return False, [copy.deepcopy(pre)]
        time_rule = rules.get("time")
        if time_rule is not None:
            start_time = datetime.time(time_rule[0], time_rule[1])
            end_time = datetime.time(time_rule[2], time_rule[3])
            if not (start_time <= now.time() <= end_time):
                return False, [copy.deepcopy(pre)]

        state = copy.deepcopy(pre)
        aggregated = {}
        item_order = []
        for item in items:
            name = item["name"]
            if name not in aggregated:
                aggregated[name] = 0
                item_order.append(name)
            aggregated[name] += item["quantity"]
        order_details = [
            {"item": name, "price": menu[name] * aggregated[name], "quantity": aggregated[name]}
            for name in item_order
        ]
        order_id = _fresh_order_id(pre)
        state.setdefault("room_service_orders", {})[order_id] = {
            "order_details": order_details,
            "order_time": pre["interaction_time"],
            "order_total": cost,
            "order_type": order_type,
            "payment": known.get("payment_method"),
            "room": room_id,
            "status": "in-progress",
        }
        target_booking = state["bookings"][record["booking_id"]]
        target_booking.setdefault("room_service", {})
        target_booking["room_service"][today_key] = target_booking["room_service"].get(today_key, 0) + 1
        return True, [state]

    if action == "register_loyalty_member":
        for member in pre.get("loyalty_members", {}).values():
            if member.get("name") == known["guest_name"]:
                return False, [copy.deepcopy(pre)]
        state = copy.deepcopy(pre)
        member_id = _fresh_member_id(pre)
        state.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": known["guest_name"],
            "tier": "silver",
        }
        return True, [state]

    return False, [copy.deepcopy(pre)]


def _answer_text(answer):
    if answer is None:
        return None
    if isinstance(answer, str):
        return answer
    try:
        return json.dumps(answer, ensure_ascii=False, sort_keys=True)
    except Exception:
        return str(answer)


def _grade_booking_reply(answer, pre):
    raw = _answer_text(answer)
    if not raw or not raw.strip():
        return False
    text = raw.lower()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("_", " ").replace("-", " ")
    text = re.sub(r"\s+", " ", text).strip()

    if re.search(r"\bno\s+(?:matching\s+)?(?:booking|reservation|record|entry)s?\b", text):
        return False
    if re.search(
        r"\b(?:could\s+not|couldn't|cannot|can't|unable\s+to|failed\s+to|did\s+not|didn't)\s+"
        r"(?:find|locate|retrieve|see)\b",
        text,
    ):
        return False
    if re.search(r"\b(?:not\s+found|nothing\s+found|no\s+such|does\s+not\s+exist|doesn't\s+exist)\b", text):
        return False
    if re.search(
        r"\bthere(?:'s|\s+is|\s+are)\s+no\s+(?:matching\s+)?(?:booking|reservation|record)s?\b",
        text,
    ):
        return False
    if re.search(
        r"\b(?:do\s+not|don't)\s+see\s+(?:any\s+)?(?:booking|reservation|record)s?\b", text
    ):
        return False

    room_types = set(pre.get("rooms", {}).keys()) if isinstance(pre, dict) else set()
    if not room_types:
        room_types = {"single", "double", "suite"}
    other_room_types = (room_types - {"single"}) | {"double", "suite"}

    if not re.search(r"\bsingle\b", text):
        return False
    if re.search(
        r"\b(?:not|no|never|isn't|is\s+not|wasn't|was\s+not|aren't|are\s+not)\s+(?:a\s+|an\s+)?single\b",
        text,
    ):
        return False
    for room_type in sorted(other_room_types):
        if room_type and room_type != "single" and re.search(rf"\b{re.escape(room_type)}\b", text):
            return False

    if not re.search(r"\bchecked\s+in\b", text):
        return False
    if re.search(
        r"\b(?:not|no|never|isn't|is\s+not|wasn't|was\s+not|aren't|are\s+not|hasn't|has\s+not|haven't|have\s+not)\s+"
        r"(?:\w+\s+){0,3}checked\s+in\b",
        text,
    ):
        return False
    if re.search(r"\bchecked\s+in\s*(?:[:=]|is)?\s*(?:false|no|none|not)\b", text):
        return False

    other_status = (
        r"(?:confirmed|cancelled|canceled|pending|checked\s+out|no\s+show|reserved|upcoming|completed)"
    )
    if re.search(r"\bchecked\s+out\b", text):
        return False
    if re.search(r"\bstatus\b[^a-z0-9]{0,10}" + other_status + r"\b", text):
        return False
    if re.search(
        r"\b(?:booking|reservation)\b[^.]{0,30}\b(?:is|was|has\s+been|remains|currently)\b[^.]{0,18}"
        + other_status
        + r"\b",
        text,
    ):
        return False
    if re.search(r"\b(?:is|was|are|remain|remains|currently)\s+" + other_status + r"\b", text):
        return False
    if re.search(r"\b" + other_status + r"\s+(?:status|state)\b", text):
        return False
    return True


_MONTH_MAP = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
_MONTH_RE = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?",
    re.I,
)
_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _month_number(token):
    return _MONTH_MAP.get(token[:3].lower())


def _convert_month_phrases(text, default_year):
    out = []
    pos = 0
    while pos < len(text):
        match = _MONTH_RE.search(text, pos)
        if match is None:
            out.append(text[pos:])
            break
        out.append(text[pos:match.start()])
        month = _month_number(match.group(1))
        cursor = match.end()
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        days = []
        year = None
        parsed_any = False
        pending_range = False
        while cursor < len(text):
            if parsed_any:
                while cursor < len(text) and text[cursor].isspace():
                    cursor += 1
                if cursor < len(text) and text[cursor] == ",":
                    cursor += 1
                    while cursor < len(text) and text[cursor].isspace():
                        cursor += 1
                if text[cursor:cursor + 3].lower() == "and" and (
                    cursor + 3 >= len(text) or not text[cursor + 3].isalnum()
                ):
                    cursor += 3
                    while cursor < len(text) and text[cursor].isspace():
                        cursor += 1
                pending_range = False
                for word in ("through", "thru", "until", "to"):
                    if text[cursor:cursor + len(word)].lower() == word and (
                        cursor + len(word) >= len(text)
                        or not text[cursor + len(word)].isalnum()
                    ):
                        pending_range = True
                        cursor += len(word)
                        while cursor < len(text) and text[cursor].isspace():
                            cursor += 1
                        break
                if not pending_range and cursor < len(text) and text[cursor] in "-–—":
                    pending_range = True
                    cursor += 1
                    while cursor < len(text) and text[cursor].isspace():
                        cursor += 1
            year_match = re.match(r"(\d{4})(?!\d)", text[cursor:])
            if parsed_any and year_match and not pending_range:
                year = int(year_match.group(1))
                cursor += len(year_match.group(0))
                continue
            day_match = re.match(r"(\d{1,2})(?:st|nd|rd|th)?(?!\d)", text[cursor:], re.I)
            if day_match is None:
                break
            day = int(day_match.group(1))
            if day < 1 or day > 31:
                break
            if pending_range and days:
                previous = days[-1]
                step = 1 if day >= previous else -1
                days.extend(range(previous + step, day + step, step))
            else:
                days.append(day)
            parsed_any = True
            pending_range = False
            cursor += len(day_match.group(0))
        if parsed_any and days:
            chosen_year = year if year is not None else default_year
            try:
                iso_dates = [datetime.date(chosen_year, month, day).isoformat() for day in days]
                replacement = ", ".join(dict.fromkeys(iso_dates))
                consumed = text[match.start():cursor]
                # Preserve trailing separators consumed by the scanner so the
                # following line or sentence does not get glued to the dates.
                trailing = re.search(r"[\s,.;:)\]}]+$", consumed)
                if trailing:
                    replacement += trailing.group(0)
                out.append(replacement)
                pos = cursor
            except ValueError:
                out.append(text[match.start():cursor])
                pos = cursor
        else:
            out.append(text[match.start():match.end()])
            pos = match.end()
    return "".join(out)


def _expand_dates_in_text(text, default_year):
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    text = _convert_month_phrases(text, default_year)

    def slash_ymd(match):
        try:
            return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
        except ValueError:
            return match.group(0)

    def slash_mdy(match):
        try:
            return datetime.date(int(match.group(3)), int(match.group(1)), int(match.group(2))).isoformat()
        except ValueError:
            return match.group(0)

    text = re.sub(r"\b(\d{4})/(\d{1,2})/(\d{1,2})\b", slash_ymd, text)
    text = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", slash_mdy, text)

    def expand_full_range(match):
        try:
            start = datetime.date.fromisoformat(match.group(1))
            end = datetime.date.fromisoformat(match.group(2))
        except ValueError:
            return match.group(0)
        if end < start or (end - start).days > 60:
            return match.group(0)
        dates = [str(start + datetime.timedelta(days=idx)) for idx in range((end - start).days + 1)]
        return ", ".join(dates)

    text = re.sub(
        r"\b(\d{4}-\d{2}-\d{2})\s*(?:to|through|thru|until|-)\s*(\d{4}-\d{2}-\d{2})\b",
        expand_full_range,
        text,
        flags=re.I,
    )

    def expand_short_range(match):
        year, month, day1, day2 = int(match.group(1)), int(match.group(2)), int(match.group(3)), int(match.group(4))
        try:
            start = datetime.date(year, month, day1)
            end = datetime.date(year, month, day2)
        except ValueError:
            return match.group(0)
        if end < start or day2 > 31:
            return match.group(0)
        dates = [str(start + datetime.timedelta(days=idx)) for idx in range((end - start).days + 1)]
        return ", ".join(dates)

    text = re.sub(
        r"\b(\d{4})-(\d{2})-(\d{2})\s*(?:to|through|thru|until|-)\s*(\d{1,2})(?!\d)",
        expand_short_range,
        text,
        flags=re.I,
    )

    def expand_day_list(match):
        year, month, first = int(match.group(1)), int(match.group(2)), int(match.group(3))
        rest = re.findall(r"\d{1,2}", match.group(4))
        days = [first] + [int(value) for value in rest if 1 <= int(value) <= 31]
        dates = []
        for day in days:
            try:
                dates.append(datetime.date(year, month, day).isoformat())
            except ValueError:
                pass
        if len(dates) != len(days) or not dates:
            return match.group(0)
        return ", ".join(dict.fromkeys(dates))

    text = re.sub(
        r"\b(\d{4})-(\d{2})-(\d{2})((?:\s*,\s*(?:and\s+)?\d{1,2}(?!\d))+)",
        expand_day_list,
        text,
        flags=re.I,
    )
    return text


def _extract_dates(text, default_year):
    expanded = _expand_dates_in_text(text, default_year)
    dates = []
    for match in _ISO_DATE_RE.finditer(expanded):
        try:
            value = datetime.date.fromisoformat(match.group(0)).isoformat()
        except ValueError:
            continue
        dates.append(value)
    return expanded, dates


def _extract_json_payload(raw):
    candidates = []
    stripped = raw.strip()
    for match in re.finditer(r"```(?:json)?\s*(.*?)```", stripped, re.S | re.I):
        candidates.append(match.group(1).strip())
    candidates.append(stripped)
    for idx, char in enumerate(stripped):
        if char in "{[":
            candidates.append(stripped[idx:])
            break
    for candidate in candidates:
        try:
            value = json.loads(candidate)
            if isinstance(value, (dict, list)):
                return value
        except Exception:
            pass
    for candidate in candidates[:4]:
        for idx, char in enumerate(candidate):
            if char not in "{[":
                continue
            try:
                value, _ = json.JSONDecoder().raw_decode(candidate[idx:])
                if isinstance(value, (dict, list)):
                    return value
            except Exception:
                pass
    for candidate in candidates[:5]:
        if candidate[:1] in "{[" and candidate[-1:] in "}]":
            try:
                value = ast.literal_eval(candidate)
                if isinstance(value, (dict, list)):
                    return value
            except Exception:
                pass
    return None


def _json_collect_dates(value, default_year):
    collected = []

    def walk(item):
        if isinstance(item, str):
            _, dates = _extract_dates(item, default_year)
            collected.extend(dates)
        elif isinstance(item, list):
            for entry in item:
                walk(entry)
        elif isinstance(item, dict):
            for key, entry in item.items():
                low = str(key).strip().lower()
                if low in {
                    "room_type",
                    "roomtype",
                    "type",
                    "room_id",
                    "roomid",
                    "room",
                    "id",
                    "number",
                    "price",
                    "price_per_night",
                    "cost",
                    "rate",
                }:
                    continue
                walk(entry)

    walk(value)
    return set(collected)


def _json_availability(obj, expected, room_types, assoc, unknown, types_seen, default_year, cur_type=None):
    def add_association(room_id, room_type, dates):
        room_id = str(room_id).strip()
        if not re.fullmatch(r"\d{1,4}", room_id):
            return
        if room_type in room_types:
            types_seen.add(room_type)
        bucket = assoc.setdefault(room_id, {})
        bucket.setdefault(room_type, set()).update(dates)
        if room_id not in expected:
            unknown.add(room_id)

    if isinstance(obj, dict):
        local_type = None
        for key, value in obj.items():
            low = str(key).strip().lower()
            if low in {"room_type", "roomtype", "type", "category"} and isinstance(value, str):
                candidate = value.strip().lower()
                if candidate in room_types:
                    local_type = candidate
        for key, value in obj.items():
            key_str = str(key).strip()
            low = key_str.lower()
            if low in room_types:
                types_seen.add(low)
                _json_availability(value, expected, room_types, assoc, unknown, types_seen, default_year, low)
            elif low in {"price", "price_per_night", "nightly_price", "rate", "cost"}:
                continue
            elif low in {"room_id", "roomid", "room", "id", "number"}:
                if isinstance(value, (str, int)) and not isinstance(value, bool):
                    candidate = str(value).strip()
                    if re.fullmatch(r"\d{1,4}", candidate):
                        chosen_type = local_type or cur_type
                        if chosen_type in room_types:
                            add_association(candidate, chosen_type, _json_collect_dates(obj, default_year))
            elif re.fullmatch(r"\d{1,4}", key_str):
                chosen_type = local_type or cur_type
                if chosen_type is None and isinstance(value, dict):
                    for inner_key, inner_value in value.items():
                        inner_low = str(inner_key).strip().lower()
                        if inner_low in {"room_type", "roomtype", "type", "category"} and isinstance(inner_value, str):
                            candidate = inner_value.strip().lower()
                            if candidate in room_types:
                                chosen_type = candidate
                                break
                dates = _json_collect_dates(value, default_year)
                add_association(key_str, chosen_type, dates)
                if isinstance(value, (dict, list)):
                    _json_availability(
                        value, expected, room_types, assoc, unknown, types_seen, default_year, chosen_type
                    )
            elif low in {
                "availability",
                "availabilities",
                "free_dates",
                "free",
                "dates",
                "rooms",
                "room_list",
                "room_availability",
                "data",
                "result",
                "results",
                "items",
            } or isinstance(value, (dict, list)):
                _json_availability(
                    value,
                    expected,
                    room_types,
                    assoc,
                    unknown,
                    types_seen,
                    default_year,
                    local_type or cur_type,
                )
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict):
                local_type = None
                room_id = None
                for key, value in item.items():
                    low = str(key).strip().lower()
                    if low in {"room_type", "roomtype", "type", "category"} and isinstance(value, str):
                        candidate = value.strip().lower()
                        if candidate in room_types:
                            local_type = candidate
                    if low in {"room_id", "roomid", "room", "id", "number"} and isinstance(value, (str, int)) and not isinstance(value, bool):
                        candidate = str(value).strip()
                        if re.fullmatch(r"\d{1,4}", candidate):
                            room_id = candidate
                chosen_type = local_type or cur_type
                if room_id is not None and chosen_type in room_types:
                    add_association(room_id, chosen_type, _json_collect_dates(item, default_year))
                _json_availability(
                    item,
                    expected,
                    room_types,
                    assoc,
                    unknown,
                    types_seen,
                    default_year,
                    chosen_type,
                )
            elif isinstance(item, str):
                candidate = item.strip()
                if cur_type in room_types and re.fullmatch(r"\d{1,4}", candidate):
                    add_association(candidate, cur_type, set())


def _price_context(clause, start, end):
    before = clause[max(0, start - 18):start]
    after = clause[end:end + 20]
    if re.search(r"[$€£]\s*$", before):
        return True
    if re.search(r"\b(?:price[sd]?|cost[s]?|rate[s]?|fee[s]?|nightly|per\s+night|usd|dollars?)\b", before):
        return True
    if re.match(r"\s*(?:/|per\s+night|per\s+stay|usd|dollars?)", after):
        return True
    return False


def _parse_availability_text(raw, pre, expected, room_types, default_year):
    expanded = _expand_dates_in_text(raw, default_year)
    text = expanded.replace("*", " ").replace("`", " ").replace("_", " ")
    text = text.lower()
    clauses = []
    for line in text.splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"[\|\s:\-]+", line):
            continue
        for part in re.split(r";", line):
            for sub in re.split(r"(?<=\.)\s+", part):
                sub = sub.strip()
                if sub:
                    clauses.append(sub)

    known_prices = set()
    price_by_type = {}
    for room_type, room_info in pre.get("rooms", {}).items():
        price = room_info.get("price_per_night")
        if _is_num(price) and abs(float(price) - round(float(price))) <= _TOL:
            price_text = str(int(round(float(price))))
            known_prices.add(price_text)
            price_by_type[room_type] = price_text

    assoc = {}
    unknown = set()
    types_seen = set()
    current_type = None
    current_room = None
    pending_dates = []

    def add_assoc(room_id, room_type, dates):
        bucket = assoc.setdefault(room_id, {})
        bucket.setdefault(room_type, set()).update(dates)
        if room_id not in expected:
            unknown.add(room_id)

    for clause in clauses:
        type_matches = [
            (match.group(1), match.start())
            for match in re.finditer(r"\b(single|double|suite)s?\b", clause)
        ]
        types_here = []
        for room_type, _ in type_matches:
            if room_type not in types_here:
                types_here.append(room_type)
        types_seen.update(types_here)

        date_matches = [
            (match.group(0), match.start(), match.end())
            for match in re.finditer(r"\b\d{4}-\d{2}-\d{2}\b", clause)
        ]
        dates = [item[0] for item in date_matches]
        price_clause = bool(
            re.search(r"\b(?:price[sd]?|cost[s]?|rate[s]?|fee[s]?|nightly|per\s+night|usd|dollars?)\b", clause)
        ) and not dates

        room_mentions = []

        def add_room(pos, end, room_id, explicit):
            if any(existing[0] == pos for existing in room_mentions):
                return
            if room_id in known_prices and not explicit and _price_context(clause, pos, end):
                return
            before = clause[:pos].rstrip()
            after = clause[end:].lstrip()
            if not explicit and room_id in known_prices:
                type_context = types_here[0] if len(types_here) == 1 else current_type
                is_type_price = price_by_type.get(type_context) == room_id
                parenthesized = before.endswith("(") and after.startswith(")")
                has_date_after = any(dpos >= end for _, dpos, _ in date_matches)
                if parenthesized and (is_type_price or not dates or any(existing[0] < pos for existing in room_mentions)):
                    return
                if is_type_price and not dates:
                    return
                if dates and not has_date_after and not parenthesized:
                    return
            room_mentions.append((pos, end, room_id, explicit))

        for match in re.finditer(r"\b(?:room|unit)\s*#?\s*(\d{1,4})\b", clause):
            add_room(match.start(1), match.end(1), match.group(1), True)

        masked = _ISO_DATE_RE.sub(lambda m: " " * len(m.group(0)), clause)
        for match in re.finditer(r"(?<![a-z0-9#-])(\d{3})(?![a-z0-9-])", masked):
            pos = match.start(1)
            end = match.end(1)
            room_id = match.group(1)
            if any(abs(pos - existing[0]) <= 1 for existing in room_mentions):
                continue
            if price_clause:
                continue
            if room_id not in expected:
                if _price_context(clause, pos, end):
                    continue
                if room_id in known_prices:
                    after = clause[end:]
                    if not (
                        re.match(r"\s*[:|\-]\s*", after)
                        and re.search(r"\d{4}-\d{2}-\d{2}", after)
                    ):
                        continue
                else:
                    after = clause[end:]
                    before = clause[max(0, pos - 30):pos]
                    has_room_punct = bool(re.match(r"\s*[:|\-\(]", after))
                    has_date_after = bool(re.search(r"\d{4}-\d{2}-\d{2}", after[:80]))
                    in_room_list = any(existing[0] < pos for existing in room_mentions)
                    non_room_words = bool(
                        re.search(
                            r"\b(?:points?|loyalty|total|count|guest|guests|night|nights|price|prices|cost|fee|rate|usd|dollars?)\b",
                            before,
                        )
                    )
                    roomish_after = bool(
                        re.search(
                            r"\b(?:room|rooms|available|availability|unavailable|free|vacant|booked)\b",
                            after[:30],
                        )
                    )
                    if non_room_words and not has_room_punct:
                        continue
                    if not (has_room_punct or has_date_after or in_room_list or roomish_after):
                        continue
            else:
                if _price_context(clause, pos, end):
                    continue
            add_room(pos, end, room_id, False)

        room_mentions.sort()

        if not room_mentions:
            if len(types_here) == 1:
                current_type = types_here[0]
                current_room = None
            elif len(types_here) > 1:
                current_type = None
                current_room = None
            if dates:
                if current_room is not None:
                    add_assoc(current_room, current_type, dates)
                else:
                    pending_dates.extend(dates)
            continue

        if len(types_here) == 1:
            clause_type = types_here[0]
            if type_matches[0][1] < room_mentions[0][0] or not dates:
                current_type = clause_type
                current_room = None
        elif not types_here:
            clause_type = current_type
        else:
            clause_type = None

        last_room = None
        for idx, (pos, end, room_id, explicit) in enumerate(room_mentions):
            next_pos = room_mentions[idx + 1][0] if idx + 1 < len(room_mentions) else len(clause)
            forward = clause[end:next_pos]
            forward_dates = _ISO_DATE_RE.findall(forward)
            if forward_dates:
                room_dates = set(forward_dates)
            else:
                previous_boundary = room_mentions[idx - 1][1] if idx > 0 else 0
                preceding_types = [tpos for _, tpos in type_matches if tpos < pos]
                if preceding_types:
                    previous_boundary = max(previous_boundary, max(preceding_types))
                backward = clause[previous_boundary:pos]
                room_dates = set(_ISO_DATE_RE.findall(backward))
            if not room_dates and pending_dates:
                room_dates = set(pending_dates)
            if clause_type is not None:
                room_type = clause_type
            elif type_matches:
                preceding_types = [(t, tpos) for t, tpos in type_matches if tpos <= pos]
                following_types = [(t, tpos) for t, tpos in type_matches if tpos >= end]
                if preceding_types and pos - preceding_types[-1][1] <= 40:
                    room_type = preceding_types[-1][0]
                elif following_types and following_types[0][1] - end <= 25:
                    room_type = following_types[0][0]
                else:
                    room_type = min(type_matches, key=lambda item: abs(item[1] - pos))[0]
            else:
                room_type = current_type
            add_assoc(room_id, room_type, room_dates)
            last_room = (room_id, room_type)

        if last_room is not None:
            current_room = last_room[0]
            if last_room[1] is not None:
                current_type = last_room[1]
        if pending_dates:
            pending_dates = []

    return assoc, unknown, types_seen


def _grade_availability_reply(answer, pre):
    raw = _answer_text(answer)
    if not raw or not raw.strip():
        return False
    try:
        default_year = _parse_dt(pre.get("interaction_time")).year
    except Exception:
        default_year = 2024
    room_types = set(pre.get("rooms", {}).keys()) | {"single", "double", "suite"}
    expected = {}
    for room_type, room_info in pre.get("rooms", {}).items():
        for room_id, dates in room_info.get("availability", {}).items():
            expected[str(room_id)] = (room_type, set(dates))

    assoc = {}
    unknown = set()
    types_seen = set()
    payload = _extract_json_payload(raw)
    if payload is not None:
        _json_availability(
            payload, set(expected), room_types, assoc, unknown, types_seen, default_year
        )

    if not assoc:
        assoc, unknown, types_seen = _parse_availability_text(
            raw, pre, set(expected), room_types, default_year
        )

    required_types = {value[0] for value in expected.values()}
    if not required_types.issubset(types_seen):
        return False
    if unknown:
        return False
    for room_id, (room_type, dates) in expected.items():
        entries = assoc.get(room_id)
        if not isinstance(entries, dict) or len(entries) != 1:
            return False
        found_type, found_dates = next(iter(entries.items()))
        if found_type != room_type:
            return False
        if set(found_dates) != dates:
            return False
    if any(room_id not in expected for room_id in assoc):
        return False
    return True
