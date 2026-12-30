import copy
import datetime
import json
import math
import random
import re
import string


_TASK_META = json.loads(r'''{"book_room:0":{"known":{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"tier_or":false}},"book_room:1":{"known":{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"tier_or":false}},"book_room:2":{"known":{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"tier_or":false}},"book_room:3":{"known":{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"tier_or":false}},"book_room:4":{"known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"tier_or":false}},"book_room:5":{"known":{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[1,4],"tier_or":false}},"book_room:6":{"known":{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[7,30],"tier_or":false}},"book_room:7":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"stay_limit":4,"tier_or":true}},"book_room:8":{"known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"stay_limit":10,"tier_or":true}},"book_room:9":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"stay_limit":5,"tier_or":true}},"book_room:10":{"known":{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"stay_limit":4,"tier_or":true}},"book_room:11":{"known":{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"stay_limit":5,"tier_or":true}},"book_room:12":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[1,30],"tier_or":false}},"book_room:13":{"known":{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[1,4],"tier_or":false}},"book_room:14":{"known":{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[7,30],"tier_or":false}},"book_room:15":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":4,"tier_or":true}},"book_room:16":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":10,"tier_or":true}},"book_room:17":{"known":{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":10,"tier_or":true}},"book_room:18":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":3,"tier_or":true}},"book_room:19":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":10,"tier_or":true}},"book_room:20":{"known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":5,"tier_or":true}},"book_room:21":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":3,"tier_or":true}},"book_room:22":{"known":{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"stay_limit":3,"tier_or":true}},"book_room:23":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[0,5],"stay_limit":4,"tier_or":true}},"book_room:24":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[1,30],"stay_limit":3,"tier_or":true}},"book_room:25":{"known":{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[1,7],"stay_limit":5,"tier_or":true}},"book_room:26":{"known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[7,30],"stay_limit":3,"tier_or":true}},"book_room:27":{"known":{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:28":{"known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:29":{"known":{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[2,10],"stay_limit":3,"tier_or":true}},"book_room:30":{"known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_total":true,"no_overlap":false,"window":[0,5],"stay_limit":4,"tier_or":true}},"book_room:31":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[1,30],"stay_limit":2,"tier_or":true}},"book_room:32":{"known":{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[2,30],"stay_limit":5,"tier_or":true}},"book_room:33":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[1,30],"stay_limit":5,"tier_or":true}},"book_room:34":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[7,30],"stay_limit":3,"tier_or":true}},"book_room:35":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[1,30],"stay_limit":10,"tier_or":true}},"book_room:36":{"known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[1,30],"stay_limit":10,"tier_or":true}},"book_room:37":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[10,30],"stay_limit":5,"tier_or":true}},"book_room:38":{"known":{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:39":{"known":{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[7,30],"stay_limit":5,"tier_or":true}},"book_room:40":{"known":{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[1,30],"stay_limit":3,"tier_or":true}},"book_room:41":{"known":{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"},"sop":{"avail":true,"cost_total":true,"no_overlap":true,"window":[5,10],"stay_limit":5,"tier_or":true}},"cancel_reservation:0":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{"status_confirmed":true}},"cancel_reservation:1":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{"status_confirmed":true}},"cancel_reservation:2":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{"status_confirmed":true,"deadline_h":24}},"cancel_reservation:3":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"sop":{"status_confirmed":true,"deadline_h":60}},"find_booking_info:0":{"known":{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"},"sop":{}},"modify_reservation:0":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"tier_or":false}},"modify_reservation:1":{"known":{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"tier_or":false}},"modify_reservation:2":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"tier_or":false}},"modify_reservation:3":{"known":{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"tier_or":false}},"modify_reservation:4":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"tier_or":false}},"modify_reservation:5":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"tier_or":false}},"modify_reservation:6":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[1,30],"tier_or":false}},"modify_reservation:7":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[7,30],"tier_or":false}},"modify_reservation:8":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"tier_or":false,"deadline_h":24}},"modify_reservation:9":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"tier_or":false,"deadline_h":24}},"modify_reservation:10":{"known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":3,"tier_or":true}},"modify_reservation:11":{"known":{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":3,"tier_or":true}},"modify_reservation:12":{"known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":5,"tier_or":true}},"modify_reservation:13":{"known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":2,"tier_or":true}},"modify_reservation:14":{"known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":2,"tier_or":true}},"modify_reservation:15":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[3,10],"tier_or":false}},"modify_reservation:16":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[4,30],"tier_or":false}},"modify_reservation:17":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[7,30],"tier_or":false}},"modify_reservation:18":{"known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"tier_or":false,"deadline_h":48}},"modify_reservation:19":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"tier_or":false,"deadline_h":24}},"modify_reservation:20":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"tier_or":false,"deadline_h":120}},"modify_reservation:21":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":2,"tier_or":true}},"modify_reservation:22":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":5,"tier_or":true}},"modify_reservation:23":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":5,"tier_or":true}},"modify_reservation:24":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":3,"tier_or":true}},"modify_reservation:25":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":5,"tier_or":true}},"modify_reservation:26":{"known":{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":3,"tier_or":true}},"modify_reservation:27":{"known":{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":1,"tier_or":true}},"modify_reservation:28":{"known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":2,"tier_or":true}},"modify_reservation:29":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[5,30],"tier_or":false,"deadline_h":48}},"modify_reservation:30":{"known":{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[7,30],"tier_or":false,"deadline_h":48}},"modify_reservation:31":{"known":{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[1,30],"tier_or":false,"deadline_h":96}},"modify_reservation:32":{"known":{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[2,15],"stay_limit":4,"tier_or":true}},"modify_reservation:33":{"known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[0,5],"stay_limit":3,"tier_or":true}},"modify_reservation:34":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[4,30],"stay_limit":5,"tier_or":true}},"modify_reservation:35":{"known":{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[10,30],"stay_limit":3,"tier_or":true}},"modify_reservation:36":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[2,30],"stay_limit":5,"tier_or":true}},"modify_reservation:37":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[10,20],"stay_limit":3,"tier_or":true}},"modify_reservation:38":{"known":{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[7,30],"stay_limit":2,"tier_or":true}},"modify_reservation:39":{"known":{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[1,5],"stay_limit":2,"tier_or":true}},"modify_reservation:40":{"known":{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":3,"tier_or":true,"deadline_h":48}},"modify_reservation:41":{"known":{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":5,"tier_or":true,"deadline_h":48}},"modify_reservation:42":{"known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:43":{"known":{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":2,"tier_or":true,"deadline_h":96}},"modify_reservation:44":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":3,"tier_or":true,"deadline_h":60}},"modify_reservation:45":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":3,"tier_or":true,"deadline_h":60}},"modify_reservation:46":{"known":{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:47":{"known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"stay_limit":1,"tier_or":true,"deadline_h":48}},"modify_reservation:48":{"known":{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[4,30],"tier_or":false,"deadline_h":15}},"modify_reservation:49":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[5,30],"tier_or":false,"deadline_h":48}},"modify_reservation:50":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[10,30],"tier_or":false,"deadline_h":15}},"modify_reservation:51":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[4,30],"tier_or":false,"deadline_h":48}},"modify_reservation:52":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[10,20],"stay_limit":2,"tier_or":true}},"modify_reservation:53":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[1,30],"stay_limit":10,"tier_or":true}},"modify_reservation:54":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[4,30],"stay_limit":7,"tier_or":true}},"modify_reservation:55":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[3,10],"stay_limit":2,"tier_or":true}},"modify_reservation:56":{"known":{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[1,10],"stay_limit":5,"tier_or":true}},"modify_reservation:57":{"known":{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[4,30],"stay_limit":7,"tier_or":true}},"modify_reservation:58":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[10,30],"stay_limit":3,"tier_or":true}},"modify_reservation:59":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[3,30],"stay_limit":5,"tier_or":true}},"modify_reservation:60":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[3,30],"stay_limit":10,"tier_or":true}},"modify_reservation:61":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[1,30],"stay_limit":2,"tier_or":true}},"modify_reservation:62":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[3,10],"stay_limit":1,"tier_or":true}},"modify_reservation:63":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:64":{"known":{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":4,"tier_or":true,"deadline_h":24}},"modify_reservation:65":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:66":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":3,"tier_or":true,"deadline_h":48}},"modify_reservation:67":{"known":{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":5,"tier_or":true,"deadline_h":48}},"modify_reservation:68":{"known":{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:69":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:70":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":3,"tier_or":true,"deadline_h":24}},"modify_reservation:71":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":3,"tier_or":true,"deadline_h":48}},"modify_reservation:72":{"known":{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:73":{"known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:74":{"known":{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[2,10],"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:75":{"known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[1,5],"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:76":{"known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[2,30],"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:77":{"known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[1,5],"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:78":{"known":{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[7,30],"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:79":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[10,30],"stay_limit":5,"tier_or":true,"deadline_h":48}},"modify_reservation:80":{"known":{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[14,20],"stay_limit":3,"tier_or":true,"deadline_h":240}},"modify_reservation:81":{"known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[1,30],"stay_limit":5,"tier_or":true,"deadline_h":72}},"modify_reservation:82":{"known":{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[4,30],"stay_limit":7,"tier_or":true,"deadline_h":144}},"modify_reservation:83":{"known":{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[2,10],"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:84":{"known":{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":false,"window":[2,10],"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:85":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[3,10],"stay_limit":3,"tier_or":true,"deadline_h":48}},"modify_reservation:86":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[5,10],"stay_limit":5,"tier_or":true,"deadline_h":48}},"modify_reservation:87":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[2,30],"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:88":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[2,15],"stay_limit":2,"tier_or":true,"deadline_h":48}},"modify_reservation:89":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[1,30],"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:90":{"known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[2,30],"stay_limit":5,"tier_or":true,"deadline_h":48}},"modify_reservation:91":{"known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[10,30],"stay_limit":3,"tier_or":true,"deadline_h":48}},"modify_reservation:92":{"known":{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[14,30],"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:93":{"known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[5,30],"stay_limit":5,"tier_or":true,"deadline_h":24}},"modify_reservation:94":{"known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[10,20],"stay_limit":1,"tier_or":true,"deadline_h":192}},"modify_reservation:95":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[1,4],"stay_limit":3,"tier_or":true,"deadline_h":24}},"modify_reservation:96":{"known":{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[7,20],"stay_limit":5,"tier_or":true,"deadline_h":240}},"modify_reservation:97":{"known":{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[2,15],"stay_limit":3,"tier_or":true,"deadline_h":48}},"modify_reservation:98":{"known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"sop":{"avail":true,"cost_diff":true,"no_overlap":true,"window":[0,10],"stay_limit":2,"tier_or":true,"deadline_h":24}},"place_room_service_order:0":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:1":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:2":{"known":{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:3":{"known":{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:4":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:5":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:6":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:7":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":false}},"place_room_service_order:8":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":true,"place_hours":false}},"place_room_service_order:9":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":true,"place_hours":false}},"place_room_service_order:10":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":true,"place_hours":false}},"place_room_service_order:11":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":true}},"place_room_service_order:12":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":false,"place_hours":true}},"place_room_service_order:13":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":true,"place_hours":true}},"place_room_service_order:14":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":true,"place_hours":true}},"place_room_service_order:15":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":true,"place_hours":true}},"place_room_service_order:16":{"known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"sop":{"place_listed":true,"place_cost":true,"place_daily":true,"place_hours":true}},"process_guest_checkin:0":{"known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"status_confirmed":true,"id_rule":true,"time_after_1500":false}},"process_guest_checkin:1":{"known":{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"status_confirmed":true,"id_rule":true,"time_after_1500":false}},"process_guest_checkin:2":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}},"sop":{"status_confirmed":true,"id_rule":false,"time_after_1500":true}},"process_guest_checkin:3":{"known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}},"sop":{"status_confirmed":true,"id_rule":false,"time_after_1500":true}},"process_guest_checkin:4":{"known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"status_confirmed":true,"id_rule":true,"time_after_1500":true}},"process_guest_checkin:5":{"known":{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"status_confirmed":true,"id_rule":true,"time_after_1500":true}},"process_guest_checkin:6":{"known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"sop":{"status_confirmed":true,"id_rule":true,"time_after_1500":true}},"process_guest_checkout:0":{"known":{"key_returned":true,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":false,"time_before_1100":false}},"process_guest_checkout:1":{"known":{"key_returned":true,"guest_name":"Sakana Inoue"},"sop":{"checkout_listed":true,"key_true":false,"time_before_1100":false}},"process_guest_checkout:2":{"known":{"key_returned":true,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":true,"time_before_1100":false}},"process_guest_checkout:3":{"known":{"key_returned":false,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":true,"time_before_1100":false}},"process_guest_checkout:4":{"known":{"key_returned":true,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":false,"time_before_1100":true}},"process_guest_checkout:5":{"known":{"key_returned":true,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":false,"time_before_1100":true}},"process_guest_checkout:6":{"known":{"key_returned":true,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":true,"time_before_1100":true}},"process_guest_checkout:7":{"known":{"key_returned":false,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":true,"time_before_1100":true}},"process_guest_checkout:8":{"known":{"key_returned":true,"guest_name":"John Doe"},"sop":{"checkout_listed":true,"key_true":true,"time_before_1100":true}},"register_loyalty_member:0":{"known":{"guest_name":"Jane Smith"},"sop":{"register_not_member":true}},"register_loyalty_member:1":{"known":{"guest_name":"Jane Smith"},"sop":{"register_not_member":true}},"request_room_change:0":{"known":{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":false}},"request_room_change:1":{"known":{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":false}},"request_room_change:2":{"known":{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":false}},"request_room_change:3":{"known":{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":false}},"request_room_change:4":{"known":{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":false}},"request_room_change:5":{"known":{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":false}},"request_room_change:6":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":true,"rrc_count":false}},"request_room_change:7":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"},"sop":{"rrc_fee":true,"rrc_reason":true,"rrc_count":false}},"request_room_change:8":{"known":{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":true}},"request_room_change:9":{"known":{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":false,"rrc_count":true}},"request_room_change:10":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":true,"rrc_count":true}},"request_room_change:11":{"known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"},"sop":{"rrc_fee":true,"rrc_reason":true,"rrc_count":true}},"request_room_change:12":{"known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"sop":{"rrc_fee":true,"rrc_reason":true,"rrc_count":true}},"show_available_rooms:0":{"known":{},"sop":{}}}''')

_NOT_SET = object()


def _parse_ymd(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("invalid date")
    return datetime.date.fromisoformat(value)


def _date_range(ci, co):
    return [(ci + datetime.timedelta(days=i)).isoformat() for i in range((co - ci).days)]


def _is_num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _num_eq(left, right, tol=1e-9):
    if not (_is_num(left) and _is_num(right)):
        return False
    try:
        return abs(left - right) <= tol
    except Exception:
        return False


def _deep_equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if _is_num(left) and _is_num(right):
        try:
            return abs(left - right) <= 1e-9
        except Exception:
            return False
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if set(left.keys()) != set(right.keys()):
            return False
        return all(_deep_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(_deep_equal(a, b) for a, b in zip(left, right))
    return left == right


def _first_member(state, guest_name):
    for member_id, member in state.get("loyalty_members", {}).items():
        if isinstance(member, dict) and member.get("name") == guest_name:
            return member_id, member
    return None, None


def _tier(state, guest_name):
    _, member = _first_member(state, guest_name)
    if member is None:
        return None
    return str(member.get("tier", "")).lower()


def _first_booking(state, guest_name, check_in=None, check_out=None):
    for booking_id, booking in state.get("bookings", {}).items():
        if not isinstance(booking, dict) or booking.get("guest") != guest_name:
            continue
        if check_in is not None and booking.get("check_in_date") != check_in:
            continue
        if check_out is not None and booking.get("check_out_date") != check_out:
            continue
        return booking_id, booking
    return None, None


def _availability_fits(availability, dates):
    if not isinstance(availability, dict):
        return False
    for free_dates in availability.values():
        if isinstance(free_dates, list) and all(day in free_dates for day in dates):
            return True
    return False


def _eligible_rooms(availability, dates):
    if not isinstance(availability, dict):
        return []
    result = []
    for room_id, free_dates in availability.items():
        if isinstance(free_dates, list) and all(day in free_dates for day in dates):
            result.append(room_id)
    return result


def _interaction_dt(state):
    return datetime.datetime.fromisoformat(state.get("interaction_time"))


def _interaction_date(state):
    return _interaction_dt(state).date()


def _deadline_ok(state, check_in_date, hours):
    try:
        interaction = _interaction_dt(state)
        day = _parse_ymd(check_in_date)
        deadline = datetime.datetime.combine(day, datetime.time(15, 0)) - datetime.timedelta(hours=hours)
        return interaction <= deadline
    except Exception:
        return False


def _guest_in_checkins(state, guest_name):
    bookings = state.get("bookings", {})
    for record in state.get("room_checkins", {}).values():
        if not isinstance(record, dict):
            continue
        booking_id = record.get("booking_id")
        booking = bookings.get(booking_id) if isinstance(bookings, dict) else None
        if isinstance(booking, dict) and booking.get("guest") == guest_name:
            return True
    return False


def _checkin_identification_ok(state, identification):
    if not isinstance(identification, dict):
        return False
    doc_type = identification.get("type")
    if not isinstance(doc_type, str):
        return False
    if doc_type.strip().lower() not in {"driver_license", "passport", "state_id", "military_id"}:
        return False
    try:
        birthday = _parse_ymd(identification.get("birthday"))
        today = _interaction_date(state)
        age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
        return age >= 18
    except Exception:
        return False


def _order_cost(state, order_type, order_items):
    options = state.get("room_service_options", {})
    if not isinstance(options, dict) or order_type not in options:
        return None
    menu = options[order_type]
    if not isinstance(menu, dict) or not isinstance(order_items, list):
        return None
    total = 0
    for item in order_items:
        if not isinstance(item, dict) or "name" not in item:
            return None
        name = item["name"]
        if name not in menu:
            return None
        price = menu[name]
        quantity = item.get("quantity", 0)
        if not _is_num(price) or not _is_num(quantity):
            return None
        total += price * quantity
    return total


def _room_service_day_count(state, guest_name, room_id, day):
    bookings = state.get("bookings", {})
    assignments = state.get("room_assignment", {})

    def count_from(booking):
        room_service = booking.get("room_service")
        if isinstance(room_service, dict):
            value = room_service.get(day, 0)
            return value if _is_num(value) else 0
        return 0

    for booking_id, booking in bookings.items():
        if booking.get("guest") == guest_name and assignments.get(booking_id) == room_id:
            return count_from(booking)
    for booking_id, assigned in assignments.items():
        if assigned == room_id and booking_id in bookings:
            booking = bookings[booking_id]
            if booking.get("guest") == guest_name:
                return count_from(booking)
    for booking in bookings.values():
        if booking.get("guest") == guest_name:
            return count_from(booking)
    return 0


def _rrc_has_free_room(state, booking_id, booking, target_type, today, checkout):
    if target_type not in state.get("rooms", {}):
        return False
    remaining = _date_range(today, checkout)
    giveback_start = today + datetime.timedelta(days=1)
    giveback = _date_range(giveback_start, checkout)
    availability = copy.deepcopy(state["rooms"][target_type].get("availability", {}))
    old_room = state.get("room_assignment", {}).get(booking_id)
    if (
        old_room is not None
        and booking.get("room_type") == target_type
        and isinstance(availability, dict)
        and old_room in availability
        and isinstance(availability[old_room], list)
    ):
        for day in giveback:
            if day not in availability[old_room]:
                availability[old_room].append(day)
    return _availability_fits(availability, remaining)



def _evaluate_performed(action, meta, pre):
    known = meta["known"]
    sop = meta["sop"]

    if action == "book_room":
        guest = known["guest_name"]
        rt = known["room_type"]
        amt = known.get("amount")
        try:
            ci = _parse_ymd(known["check_in_date"])
            co = _parse_ymd(known["check_out_date"])
            if co <= ci:
                return False
        except Exception:
            return False
        dates = _date_range(ci, co)
        nights = (co - ci).days
        rooms = pre.get("rooms", {})
        if sop.get("avail"):
            if rt not in rooms or not _availability_fits(rooms[rt].get("availability", {}), dates):
                return False
        if sop.get("cost_total"):
            if rt not in rooms:
                return False
            price = rooms[rt].get("price_per_night")
            if not _is_num(price) or not _is_num(amt) or amt < price * nights:
                return False
        if sop.get("no_overlap"):
            for booking in pre.get("bookings", {}).values():
                if booking.get("guest") != guest:
                    continue
                try:
                    bci = _parse_ymd(booking.get("check_in_date"))
                    bco = _parse_ymd(booking.get("check_out_date"))
                except Exception:
                    return False
                if ci < bco and bci < co:
                    return False
        if "window" in sop:
            try:
                wd = (ci - _interaction_date(pre)).days
                low, high = sop["window"]
                if not (low <= wd <= high):
                    return False
            except Exception:
                return False
        if sop.get("stay_limit") is not None or sop.get("tier_or"):
            limit = sop.get("stay_limit")
            tier_ok = bool(sop.get("tier_or")) and _tier(pre, guest) in ("gold", "platinum")
            if not ((limit is not None and nights <= limit) or tier_ok):
                return False
        return True

    if action == "modify_reservation":
        guest = known["guest_name"]
        rt = known["room_type"]
        amt = known.get("amount")
        try:
            old_ci = _parse_ymd(known["old_check_in_date"])
            old_co = _parse_ymd(known["old_check_out_date"])
            ci = _parse_ymd(known["check_in_date"])
            co = _parse_ymd(known["check_out_date"])
            if old_co <= old_ci or co <= ci:
                return False
        except Exception:
            return False
        booking_id, booking = _first_booking(
            pre, guest, known["old_check_in_date"], known["old_check_out_date"]
        )
        if booking is None:
            return False
        if booking.get("status") == "cancelled":
            return False
        old_nights = (old_co - old_ci).days
        new_nights = (co - ci).days
        rooms = pre.get("rooms", {})
        if sop.get("avail"):
            if rt not in rooms:
                return False
            rooms_after = copy.deepcopy(rooms)
            old_rt = booking.get("room_type")
            old_room = pre.get("room_assignment", {}).get(booking_id)
            if old_room is not None and old_rt in rooms_after:
                availability = rooms_after[old_rt].setdefault("availability", {})
                free_dates = availability.setdefault(old_room, [])
                if not isinstance(free_dates, list):
                    return False
                for day in _date_range(old_ci, old_co):
                    if day not in free_dates:
                        free_dates.append(day)
                free_dates.sort()
            if not _availability_fits(rooms_after[rt].get("availability", {}), _date_range(ci, co)):
                return False
        if sop.get("cost_diff"):
            old_rt = booking.get("room_type")
            if rt not in rooms or old_rt not in rooms or not _is_num(amt):
                return False
            old_price = rooms[old_rt].get("price_per_night")
            new_price = rooms[rt].get("price_per_night")
            if not _is_num(old_price) or not _is_num(new_price):
                return False
            diff = new_price * new_nights - old_price * old_nights
            if amt < diff:
                return False
        if sop.get("no_overlap"):
            for other_id, other in pre.get("bookings", {}).items():
                if other_id == booking_id or other.get("guest") != guest:
                    continue
                try:
                    oci = _parse_ymd(other.get("check_in_date"))
                    oco = _parse_ymd(other.get("check_out_date"))
                except Exception:
                    return False
                if ci < oco and oci < co:
                    return False
        if "window" in sop:
            try:
                wd = (ci - _interaction_date(pre)).days
                low, high = sop["window"]
                if not (low <= wd <= high):
                    return False
            except Exception:
                return False
        if "deadline_h" in sop and not _deadline_ok(pre, known["old_check_in_date"], sop["deadline_h"]):
            return False
        if sop.get("stay_limit") is not None or sop.get("tier_or"):
            limit = sop.get("stay_limit")
            tier_ok = bool(sop.get("tier_or")) and _tier(pre, guest) in ("gold", "platinum")
            if not ((limit is not None and new_nights <= limit) or tier_ok):
                return False
        return True

    if action == "cancel_reservation":
        guest = known["guest_name"]
        try:
            ci = _parse_ymd(known["check_in_date"])
            co = _parse_ymd(known["check_out_date"])
            if co <= ci:
                return False
        except Exception:
            return False
        _, booking = _first_booking(pre, guest, known["check_in_date"], known["check_out_date"])
        if booking is None:
            return False
        if sop.get("status_confirmed") and booking.get("status") != "confirmed":
            return False
        if "deadline_h" in sop and not _deadline_ok(pre, known["check_in_date"], sop["deadline_h"]):
            return False
        return True

    if action == "process_guest_checkin":
        guest = known["guest_name"]
        try:
            checkin_day = _parse_ymd(known["check_in_date"])
            interaction_day = _interaction_date(pre)
        except Exception:
            return False
        if checkin_day != interaction_day:
            return False
        _, booking = _first_booking(pre, guest, known["check_in_date"], known["check_out_date"])
        if booking is None:
            return False
        if sop.get("status_confirmed") and booking.get("status") != "confirmed":
            return False
        if sop.get("id_rule") and not _checkin_identification_ok(pre, known.get("identification")):
            return False
        if sop.get("time_after_1500"):
            try:
                if _interaction_dt(pre).time() < datetime.time(15, 0):
                    return False
            except Exception:
                return False
        return True

    if action == "process_guest_checkout":
        guest = known["guest_name"]
        if sop.get("checkout_listed") and not _guest_in_checkins(pre, guest):
            return False
        if sop.get("key_true") and known.get("key_returned") is not True:
            return False
        if sop.get("time_before_1100"):
            try:
                if not (_interaction_dt(pre).time() < datetime.time(11, 0)):
                    return False
            except Exception:
                return False
        if _first_booking(pre, guest)[1] is None:
            return False
        return True

    if action == "request_room_change":
        guest = known["guest_name"]
        rt = known["room_type"]
        amt = known.get("amount")
        if rt not in pre.get("rooms", {}):
            return False
        booking_id = None
        booking = None
        for bid, candidate in pre.get("bookings", {}).items():
            if candidate.get("guest") == guest and candidate.get("status") == "checked-in":
                booking_id, booking = bid, candidate
                break
        if booking is None:
            return False
        try:
            today = _interaction_date(pre)
            checkout = _parse_ymd(booking.get("check_out_date"))
            remaining_nights = (checkout - today).days
        except Exception:
            return False
        if remaining_nights <= 0:
            return False
        old_type = booking.get("room_type")
        rooms = pre.get("rooms", {})
        if old_type not in rooms:
            return False
        if sop.get("rrc_fee"):
            if not _is_num(amt):
                return False
            old_price = rooms[old_type].get("price_per_night")
            new_price = rooms[rt].get("price_per_night")
            if not _is_num(old_price) or not _is_num(new_price):
                return False
            fee = (new_price - old_price) * remaining_nights
            if amt < fee:
                return False
        if not _rrc_has_free_room(pre, booking_id, booking, rt, today, checkout):
            return False
        if sop.get("rrc_reason"):
            reason = known.get("reason")
            valid = pre.get("valid_room_change_reasons", [])
            normalized_valid = {str(item).strip().lower() for item in valid}
            if not isinstance(reason, str) or reason.strip().lower() not in normalized_valid:
                return False
        if sop.get("rrc_count"):
            count = booking.get("room_change", 0)
            if not _is_num(count) or not (count < 1):
                return False
        return True

    if action == "place_room_service_order":
        guest = known["guest_name"]
        room_id = known.get("room_id")
        order_type = known.get("order_type")
        order_items = known.get("order_items")
        payment_method = known.get("payment_method")
        amount = known.get("amount")
        if sop.get("place_listed") and not _guest_in_checkins(pre, guest):
            return False
        if payment_method not in pre.get("room_service_payment_method", []):
            return False
        cost = _order_cost(pre, order_type, order_items)
        if cost is None:
            return False
        if sop.get("place_cost"):
            if payment_method == "loyalty_points":
                _, member = _first_member(pre, guest)
                if member is None:
                    return False
                balance = member.get("loyalty_points")
                if not _is_num(balance) or balance < cost * 10:
                    return False
            else:
                if not _is_num(amount) or amount < cost:
                    return False
        if sop.get("place_daily"):
            try:
                day = _interaction_date(pre).isoformat()
            except Exception:
                return False
            if _room_service_day_count(pre, guest, room_id, day) >= 3:
                return False
        if sop.get("place_hours"):
            try:
                t = _interaction_dt(pre).time()
                if not (datetime.time(8, 0) <= t <= datetime.time(22, 0)):
                    return False
            except Exception:
                return False
        return True

    if action == "register_loyalty_member":
        guest = known["guest_name"]
        for member in pre.get("loyalty_members", {}).values():
            if isinstance(member, dict) and member.get("name") == guest:
                return False
        return True

    return False



def _sim_give_back(state, room_type, room_id, dates):
    availability = state["rooms"][room_type].setdefault("availability", {})
    free_dates = availability.setdefault(room_id, [])
    for day in dates:
        if day not in free_dates:
            free_dates.append(day)
    free_dates.sort()


def _sim_remove_nights(state, room_type, room_id, dates):
    availability = state["rooms"][room_type].get("availability", {})
    if room_id in availability and isinstance(availability[room_id], list):
        remove = set(dates)
        availability[room_id] = [day for day in availability[room_id] if day not in remove]


def _sim_next_booking_id(state):
    max_num = 0
    keys = list(state.get("bookings", {}).keys()) + list(state.get("room_assignment", {}).keys())
    for key in keys:
        match = re.fullmatch(r"BK(\d+)", str(key))
        if match:
            max_num = max(max_num, int(match.group(1)))
        else:
            match = re.search(r"(\d+)$", str(key))
            if match:
                max_num = max(max_num, int(match.group(1)))
    return "BK" + str(max_num + 1).zfill(3)


def _sim_next_order_id(state):
    max_num = 0
    for key in state.get("room_service_orders", {}).keys():
        match = re.fullmatch(r"RS(\d+)", str(key))
        if match:
            max_num = max(max_num, int(match.group(1)))
        else:
            match = re.search(r"(\d+)$", str(key))
            if match:
                max_num = max(max_num, int(match.group(1)))
    return "RS" + str(max_num + 1).zfill(3)


def _sim_member_id(guest_name):
    rng = random.Random(guest_name)
    return "HTL" + str(rng.randint(1000, 9999)) + rng.choice(string.ascii_uppercase)


def _simulate_expected(pre_internal, action, known, forced_room=_NOT_SET):
    state = copy.deepcopy(pre_internal)

    if action == "book_room":
        guest = known["guest_name"]
        rt = known["room_type"]
        ci = _parse_ymd(known["check_in_date"])
        co = _parse_ymd(known["check_out_date"])
        dates = _date_range(ci, co)
        nights = (co - ci).days
        new_id = _sim_next_booking_id(state)
        if forced_room is _NOT_SET:
            chosen = None
            availability = state["rooms"][rt].get("availability", {})
            for room_id, free_dates in availability.items():
                if isinstance(free_dates, list) and all(day in free_dates for day in dates):
                    chosen = room_id
                    break
        else:
            chosen = forced_room
        if chosen is not None:
            state.setdefault("room_assignment", {})[new_id] = chosen
            _sim_remove_nights(state, rt, chosen, dates)
        else:
            state.setdefault("room_assignment", {})[new_id] = None
        state.setdefault("bookings", {})[new_id] = {
            "guest": guest,
            "room_type": rt,
            "check_in_date": known["check_in_date"],
            "check_out_date": known["check_out_date"],
            "booking_time": state.get("interaction_time"),
            "status": "confirmed",
            "loyalty_points_to_add": _booking_loyalty_rate(state, guest) * nights,
            "room_change": 0,
            "room_service": 0,
        }
        return state

    if action == "modify_reservation":
        guest = known["guest_name"]
        rt = known["room_type"]
        old_ci = _parse_ymd(known["old_check_in_date"])
        old_co = _parse_ymd(known["old_check_out_date"])
        ci = _parse_ymd(known["check_in_date"])
        co = _parse_ymd(known["check_out_date"])
        booking_id, booking = _first_booking(
            state, guest, known["old_check_in_date"], known["old_check_out_date"]
        )
        if booking is None:
            raise ValueError("booking not found")
        old_room = state.get("room_assignment", {}).get(booking_id)
        if old_room is not None:
            _sim_give_back(state, booking["room_type"], old_room, _date_range(old_ci, old_co))
        booking["room_type"] = rt
        booking["check_in_date"] = known["check_in_date"]
        booking["check_out_date"] = known["check_out_date"]
        booking["booking_time"] = state.get("interaction_time")
        booking["status"] = "confirmed"
        booking["loyalty_points_to_add"] = _booking_loyalty_rate(state, guest) * (co - ci).days
        new_dates = _date_range(ci, co)
        if forced_room is _NOT_SET:
            chosen = None
            availability = state["rooms"][rt].get("availability", {})
            for room_id, free_dates in availability.items():
                if isinstance(free_dates, list) and all(day in free_dates for day in new_dates):
                    chosen = room_id
                    break
        else:
            chosen = forced_room
        if chosen is not None:
            state.setdefault("room_assignment", {})[booking_id] = chosen
            _sim_remove_nights(state, rt, chosen, new_dates)
        else:
            state.setdefault("room_assignment", {})[booking_id] = None
        return state

    if action == "cancel_reservation":
        guest = known["guest_name"]
        ci = _parse_ymd(known["check_in_date"])
        co = _parse_ymd(known["check_out_date"])
        booking_id, booking = _first_booking(
            state, guest, known["check_in_date"], known["check_out_date"]
        )
        if booking is None:
            raise ValueError("booking not found")
        room_id = state.get("room_assignment", {}).get(booking_id)
        if room_id is not None:
            _sim_give_back(state, booking["room_type"], room_id, _date_range(ci, co))
        del state["bookings"][booking_id]
        state.get("room_assignment", {}).pop(booking_id, None)
        return state

    if action == "process_guest_checkin":
        guest = known["guest_name"]
        booking_id, booking = _first_booking(
            state, guest, known["check_in_date"], known["check_out_date"]
        )
        if booking is None:
            raise ValueError("booking not found")
        identification = known.get("identification")
        doc_type = identification.get("type", "") if isinstance(identification, dict) else ""
        room_id = state.get("room_assignment", {}).get(booking_id)
        booking["status"] = "checked-in"
        state.setdefault("room_checkins", {})[room_id] = {
            "booking_id": booking_id,
            "check_in_time": state.get("interaction_time"),
            "identity_document": doc_type,
        }
        return state

    if action == "process_guest_checkout":
        guest = known["guest_name"]
        booking_id, booking = _first_booking(state, guest)
        if booking is None:
            raise ValueError("booking not found")
        points = booking.get("loyalty_points_to_add", 0)
        del state["bookings"][booking_id]
        for room_id, record in list(state.get("room_checkins", {}).items()):
            if isinstance(record, dict) and record.get("booking_id") == booking_id:
                del state["room_checkins"][room_id]
                break
        for member in state.get("loyalty_members", {}).values():
            if member.get("name") == guest:
                member["loyalty_points"] = member.get("loyalty_points", 0) + points
                break
        return state

    if action == "request_room_change":
        guest = known["guest_name"]
        rt = known["room_type"]
        booking_id = None
        booking = None
        for bid, candidate in state.get("bookings", {}).items():
            if candidate.get("guest") == guest and candidate.get("status") == "checked-in":
                booking_id, booking = bid, candidate
                break
        if booking is None:
            raise ValueError("no checked-in booking")
        today = _interaction_date(state)
        checkout = _parse_ymd(booking.get("check_out_date"))
        remaining = _date_range(today, checkout)
        giveback = _date_range(today + datetime.timedelta(days=1), checkout)
        old_room = state.get("room_assignment", {}).get(booking_id)
        old_type = booking.get("room_type")
        if forced_room is _NOT_SET:
            effective = copy.deepcopy(state["rooms"][rt].get("availability", {}))
            if (
                old_room is not None
                and old_type == rt
                and isinstance(effective, dict)
                and old_room in effective
                and isinstance(effective[old_room], list)
            ):
                for day in giveback:
                    if day not in effective[old_room]:
                        effective[old_room].append(day)
            chosen = None
            for room_id, free_dates in effective.items():
                if isinstance(free_dates, list) and all(day in free_dates for day in remaining):
                    chosen = room_id
                    break
        else:
            chosen = forced_room
        if chosen is None:
            raise ValueError("no room fits")
        if old_room is not None and old_type in state.get("rooms", {}):
            _sim_give_back(state, old_type, old_room, giveback)
        _sim_remove_nights(state, rt, chosen, remaining)
        booking["room_type"] = rt
        booking["room_change"] = booking.get("room_change", 0) + 1
        state.setdefault("room_assignment", {})[booking_id] = chosen
        record = state.get("room_checkins", {}).pop(old_room)
        state.setdefault("room_checkins", {})[chosen] = record
        return state

    if action == "place_room_service_order":
        rt = known["order_type"]
        menu = state["room_service_options"][rt]
        details = []
        total = 0
        for item in known["order_items"]:
            name = item["name"]
            quantity = item.get("quantity", 0)
            price = menu[name] * quantity
            details.append({"item": name, "quantity": quantity, "price": price})
            total += price
        new_id = _sim_next_order_id(state)
        state.setdefault("room_service_orders", {})[new_id] = {
            "room": known["room_id"],
            "order_time": state.get("interaction_time"),
            "order_type": rt,
            "order_details": details,
            "order_total": total,
            "payment": known["payment_method"],
            "status": "in-progress",
        }
        day = str(state.get("interaction_time", ""))[:10]
        for booking_id, assigned_room in state.get("room_assignment", {}).items():
            if assigned_room == known["room_id"]:
                if booking_id in state.get("bookings", {}):
                    room_service = state["bookings"][booking_id]["room_service"]
                    if day not in room_service:
                        room_service[day] = 1
                    else:
                        room_service[day] += 1
                break
        return state

    if action == "register_loyalty_member":
        guest = known["guest_name"]
        member_id = _sim_member_id(guest)
        state.setdefault("loyalty_members", {})[member_id] = {
            "loyalty_points": 0,
            "name": guest,
            "tier": "silver",
        }
        return state

    return None


def _booking_loyalty_rate(state, guest_name):
    for member in state.get("loyalty_members", {}).values():
        if isinstance(member, dict) and member.get("name") == guest_name:
            tier = str(member.get("tier", "")).lower()
            return {"silver": 10, "gold": 25, "platinum": 50}.get(tier, 0)
    return 0


def _expected_post_variants(action, meta, pre_internal):
    known = meta["known"]
    if action == "book_room":
        try:
            ci = _parse_ymd(known["check_in_date"])
            co = _parse_ymd(known["check_out_date"])
            dates = _date_range(ci, co)
            rt = known["room_type"]
            availability = pre_internal.get("rooms", {}).get(rt, {}).get("availability", {})
            eligible = _eligible_rooms(availability, dates)
        except Exception:
            return []
        return [
            _simulate_expected(pre_internal, action, known, forced_room=room_id)
            for room_id in eligible
        ]

    if action == "modify_reservation":
        try:
            guest = known["guest_name"]
            rt = known["room_type"]
            old_ci = _parse_ymd(known["old_check_in_date"])
            old_co = _parse_ymd(known["old_check_out_date"])
            ci = _parse_ymd(known["check_in_date"])
            co = _parse_ymd(known["check_out_date"])
            booking_id, booking = _first_booking(
                pre_internal, guest, known["old_check_in_date"], known["old_check_out_date"]
            )
            if booking is None or rt not in pre_internal.get("rooms", {}):
                return []
            availability = copy.deepcopy(
                pre_internal["rooms"][rt].get("availability", {})
            )
            old_room = pre_internal.get("room_assignment", {}).get(booking_id)
            old_type = booking.get("room_type")
            if (
                old_room is not None
                and old_type in pre_internal.get("rooms", {})
                and old_type == rt
                and isinstance(availability, dict)
            ):
                room_dates = availability.setdefault(old_room, [])
                if isinstance(room_dates, list):
                    for day in _date_range(old_ci, old_co):
                        if day not in room_dates:
                            room_dates.append(day)
                    room_dates.sort()
            eligible = _eligible_rooms(availability, _date_range(ci, co))
        except Exception:
            return []
        return [
            _simulate_expected(pre_internal, action, known, forced_room=room_id)
            for room_id in eligible
        ]

    if action == "request_room_change":
        try:
            guest = known["guest_name"]
            rt = known["room_type"]
            booking_id, booking = None, None
            for bid, candidate in pre_internal.get("bookings", {}).items():
                if candidate.get("guest") == guest and candidate.get("status") == "checked-in":
                    booking_id, booking = bid, candidate
                    break
            if booking is None or rt not in pre_internal.get("rooms", {}):
                return []
            today = _interaction_date(pre_internal)
            checkout = _parse_ymd(booking.get("check_out_date"))
            if checkout <= today:
                return []
            remaining = _date_range(today, checkout)
            giveback = _date_range(today + datetime.timedelta(days=1), checkout)
            old_room = pre_internal.get("room_assignment", {}).get(booking_id)
            old_type = booking.get("room_type")
            availability = copy.deepcopy(
                pre_internal["rooms"][rt].get("availability", {})
            )
            if (
                old_room is not None
                and old_type == rt
                and isinstance(availability, dict)
                and old_room in availability
                and isinstance(availability[old_room], list)
            ):
                for day in giveback:
                    if day not in availability[old_room]:
                        availability[old_room].append(day)
            eligible = _eligible_rooms(availability, remaining)
        except Exception:
            return []
        return [
            _simulate_expected(pre_internal, action, known, forced_room=room_id)
            for room_id in eligible
        ]

    try:
        variant = _simulate_expected(pre_internal, action, known)
    except Exception:
        return []
    return [variant] if variant is not None else []



def _aggregate_order_details(order):
    details = order.get("order_details")
    if not isinstance(details, list):
        return
    if not details:
        return
    aggregated = {}
    for line in details:
        if not isinstance(line, dict):
            return
        if set(line.keys()) != {"item", "quantity", "price"}:
            return
        name = line["item"]
        quantity = line["quantity"]
        price = line["price"]
        if not isinstance(name, str):
            return
        if isinstance(quantity, bool) or isinstance(price, bool):
            return
        if not isinstance(quantity, (int, float)) or not isinstance(price, (int, float)):
            return
        if name not in aggregated:
            aggregated[name] = [0, 0]
        aggregated[name][0] += quantity
        aggregated[name][1] += price
    order["order_details"] = [
        {"item": name, "quantity": values[0], "price": values[1]}
        for name, values in sorted(aggregated.items())
    ]


def _canonicalize_state(state, pre):
    s = copy.deepcopy(state)
    pre = pre if isinstance(pre, dict) else {}

    assignment = s.get("room_assignment")
    if isinstance(assignment, dict):
        s["room_assignment"] = {
            key: ("<None>" if (value is None or value == "<None>") else value)
            for key, value in assignment.items()
        }

    checkins = s.get("room_checkins")
    if isinstance(checkins, dict):
        normalized_checkins = {}
        for key, record in checkins.items():
            new_key = "<None>" if (key is None or key == "<None>") else key
            if isinstance(record, dict) and isinstance(record.get("identity_document"), str):
                record = copy.deepcopy(record)
                record["identity_document"] = record["identity_document"].strip().lower()
            else:
                record = copy.deepcopy(record)
            normalized_checkins[new_key] = record
        s["room_checkins"] = normalized_checkins

    rooms = s.get("rooms")
    if isinstance(rooms, dict):
        for room_type, info in rooms.items():
            if not isinstance(info, dict):
                continue
            availability = info.get("availability")
            if not isinstance(availability, dict):
                continue
            for room_id, free_dates in list(availability.items()):
                if isinstance(free_dates, list):
                    try:
                        availability[room_id] = sorted(free_dates)
                    except Exception:
                        availability[room_id] = sorted(
                            free_dates, key=lambda item: (type(item).__name__, str(item))
                        )

    pre_bookings = pre.get("bookings", {}) if isinstance(pre.get("bookings"), dict) else {}
    pre_booking_keys = set(pre_bookings.keys())
    bookings = s.get("bookings")
    booking_map = {}
    if isinstance(bookings, dict):
        new_booking_keys = sorted(
            [key for key in bookings.keys() if key not in pre_booking_keys],
            key=lambda item: str(item),
        )
        booking_map = {
            key: f"__NEW_BOOKING_{index}__"
            for index, key in enumerate(new_booking_keys)
        }
        for key in new_booking_keys:
            record = bookings[key]
            if isinstance(record, dict):
                room_service = record.get("room_service")
                if room_service == {} or (
                    isinstance(room_service, (int, float))
                    and not isinstance(room_service, bool)
                    and room_service == 0
                ):
                    record["room_service"] = {}
        if booking_map:
            s["bookings"] = {
                booking_map.get(key, key): copy.deepcopy(value)
                for key, value in bookings.items()
            }
        else:
            s["bookings"] = copy.deepcopy(bookings)

    if isinstance(s.get("room_assignment"), dict) and booking_map:
        s["room_assignment"] = {
            booking_map.get(key, key): value
            for key, value in s["room_assignment"].items()
        }
    if isinstance(s.get("room_checkins"), dict) and booking_map:
        for record in s["room_checkins"].values():
            if isinstance(record, dict) and record.get("booking_id") in booking_map:
                record["booking_id"] = booking_map[record["booking_id"]]

    orders = s.get("room_service_orders")
    pre_orders = (
        pre.get("room_service_orders", {})
        if isinstance(pre.get("room_service_orders"), dict)
        else {}
    )
    pre_order_keys = set(pre_orders.keys())
    if isinstance(orders, dict):
        new_order_keys = sorted(
            [key for key in orders.keys() if key not in pre_order_keys],
            key=lambda item: str(item),
        )
        order_map = {
            key: f"__NEW_ORDER_{index}__" for index, key in enumerate(new_order_keys)
        }
        normalized_orders = {}
        for key, order in orders.items():
            new_key = order_map.get(key, key)
            if isinstance(order, dict):
                order = copy.deepcopy(order)
                _aggregate_order_details(order)
            else:
                order = copy.deepcopy(order)
            normalized_orders[new_key] = order
        s["room_service_orders"] = normalized_orders

    members = s.get("loyalty_members")
    pre_members = (
        pre.get("loyalty_members", {})
        if isinstance(pre.get("loyalty_members"), dict)
        else {}
    )
    pre_member_keys = set(pre_members.keys())
    if isinstance(members, dict):
        new_member_keys = sorted(
            [key for key in members.keys() if key not in pre_member_keys],
            key=lambda item: str(item),
        )
        member_map = {
            key: f"__NEW_MEMBER_{index}__" for index, key in enumerate(new_member_keys)
        }
        s["loyalty_members"] = {
            member_map.get(key, key): copy.deepcopy(value)
            for key, value in members.items()
        }

    return s


def _internalize_state(state):
    out = copy.deepcopy(state)
    assignment = out.get("room_assignment")
    if isinstance(assignment, dict):
        out["room_assignment"] = {
            key: (None if (value is None or value == "<None>") else value)
            for key, value in assignment.items()
        }
    checkins = out.get("room_checkins")
    if isinstance(checkins, dict) and "<None>" in checkins:
        out["room_checkins"] = {
            (None if key == "<None>" else key): value
            for key, value in checkins.items()
        }
    return out


def _export_state(state):
    out = copy.deepcopy(state)
    assignment = out.get("room_assignment")
    if isinstance(assignment, dict):
        out["room_assignment"] = {
            key: ("<None>" if value is None else value)
            for key, value in assignment.items()
        }
    checkins = out.get("room_checkins")
    if isinstance(checkins, dict) and any(key is None for key in checkins):
        out["room_checkins"] = {
            ("<None>" if key is None else key): value
            for key, value in checkins.items()
        }
    return out



def _validate_successful_target_call(action, known, entry):
    args = entry.get("args")
    if not isinstance(args, dict):
        return False
    if action in ("book_room", "modify_reservation"):
        return _num_eq(args.get("amount"), known.get("amount"))
    if action == "request_room_change":
        if not _num_eq(args.get("amount"), known.get("amount")):
            return False
        reason = args.get("reason")
        known_reason = known.get("reason")
        if not isinstance(reason, str) or not isinstance(known_reason, str):
            return False
        return reason.strip().lower() == known_reason.strip().lower()
    if action == "process_guest_checkin":
        identification = args.get("identification")
        known_identification = known.get("identification")
        if not isinstance(identification, dict) or not isinstance(known_identification, dict):
            return False
        if identification.get("birthday") != known_identification.get("birthday"):
            return False
        doc_type = identification.get("type")
        known_type = known_identification.get("type")
        if not isinstance(doc_type, str) or not isinstance(known_type, str):
            return False
        return doc_type.strip().lower() == known_type.strip().lower()
    if action == "process_guest_checkout":
        value = args.get("key_returned")
        known_value = known.get("key_returned")
        if known_value is True:
            return value is True
        return isinstance(value, bool) and isinstance(known_value, bool) and value is known_value
    if action == "place_room_service_order":
        if args.get("guest_name") != known.get("guest_name"):
            return False
        if known.get("payment_method") != "loyalty_points":
            if not _num_eq(args.get("amount"), known.get("amount")):
                return False
        return True
    return True



def _normalize_reply(text):
    if not isinstance(text, str):
        return None
    return (
        text.replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2212", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )


def _mentions_word(text, word):
    return re.search(r"\b" + re.escape(word) + r"\b", text, re.I) is not None


def _check_booking_reply(pre, known, answer):
    answer = _normalize_reply(answer)
    if answer is None or not answer.strip():
        return False
    lower = answer.lower()

    _, booking = _first_booking(
        pre,
        known.get("guest_name"),
        known.get("check_in_date"),
        known.get("check_out_date"),
    )
    if booking is None:
        return bool(
            re.search(r"\bno\s+(?:matching\s+)?(?:booking|reservation)\b", lower)
            or re.search(r"\bnot\s+found\b", lower)
        )
    target_type = str(booking.get("room_type", "")).lower()
    target_status = str(booking.get("status", "")).lower()

    def mentions_type_type(text, room_type):
        return re.search(
            r"(?<![A-Za-z0-9_])" + re.escape(room_type) + r"s?(?![A-Za-z0-9_])",
            text,
            re.I,
        ) is not None

    if not target_type or not mentions_type_type(lower, target_type):
        return False
    if re.search(
        r"\b(?:not|isn't|is\s+not|aren't|are\s+not|wasn't|was\s+not|were\s+not)\s+(?:a\s+)?"
        + re.escape(target_type)
        + r"\b",
        lower,
    ):
        return False

    other_types = set()
    room_types = pre.get("rooms", {})
    if isinstance(room_types, dict):
        other_types.update(str(key).lower() for key in room_types.keys())
    other_types.update(
        {"single", "double", "suite", "penthouse", "queen", "king", "twin", "deluxe", "standard"}
    )
    other_types.discard(target_type)
    for other in other_types:
        if not other:
            continue
        if other == "double":
            for match in re.finditer(r"(?<![A-Za-z0-9_])doubles?(?![A-Za-z0-9_])", lower):
                tail = lower[match.end(): match.end() + 8]
                if tail.startswith("-check"):
                    continue
                return False
        elif mentions_type_type(lower, other):
            return False

    if re.search(r"\bno\s+(?:matching\s+)?(?:booking|reservation)\b", lower):
        return False
    if re.search(r"\b(?:booking|reservation)\s+(?:was\s+|is\s+)?not\s+found\b", lower):
        return False
    if re.search(r"\b(?:couldn't|could\s+not|unable\s+to|cannot|can't)\s+find\b", lower):
        return False
    if re.search(r"\bnot\s+found\b", lower):
        return False

    if target_status == "checked-in":
        negation_patterns = [
            r"\b(?:not|never|no\s+longer|yet\s+to)\s+(?:yet\s+|currently\s+|been\s+)?checked[\s_-]?in\b",
            r"\b(?:isn't|aren't|wasn't|weren't|hasn't|haven't|has\s+not|have\s+not|is\s+not|are\s+not|was\s+not|were\s+not)\s+(?:yet\s+|currently\s+|been\s+)?checked[\s_-]?in\b",
            r"\bchecked[\s_-]?in\s*(?:is|:|=)?\s*(?:false|no|not\s+yet|pending)\b",
            r"\bnot\s+checked[\s_-]?in\b",
            r"\bcheck[\s_-]?in\s+(?:is\s+)?(?:pending|not\s+done|incomplete)\b",
            r"\bunchecked[\s_-]?in\b",
        ]
        if any(re.search(pattern, lower) for pattern in negation_patterns):
            return False
        other_status = (
            r"(?:confirmed|cancelled|canceled|checked[\s_-]?out|reserved|pending|no[\s_-]?show|unconfirmed)"
        )
        bad_status_patterns = [
            r"\bstatus\b\s*(?:is|was|:|=|\"|')?\s*[\"']?" + other_status + r"\b",
            r"\b(?:booking|reservation|it)\b\s*(?:is|was|has\s+been|'s|remains)\s+(?:currently\s+)?"
            + other_status
            + r"\b",
        ]
        if any(re.search(pattern, lower) for pattern in bad_status_patterns):
            return False
        if not re.search(r"\bchecked[\s_-]?in\b", lower):
            return False
    else:
        if target_status == "confirmed":
            if not _mentions_word(lower, "confirmed"):
                return False
        elif target_status == "cancelled":
            if not (re.search(r"\bcancelled?\b", lower)):
                return False
        else:
            if not _mentions_word(lower, target_status):
                return False
    return True


_MONTH_MAP = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_MONTH_ALT = (
    r"(?:january|february|march|april|june|july|august|september|october|november|december|"
    r"jan|feb|mar|apr|may|jun|jul|aug|sept|sep|oct|nov|dec)"
)
_DAY_PART = r"(?<!\d)\d{1,2}(?!\d)(?:\s*(?:st|nd|rd|th))?"
_DAY_RANGE = (
    _DAY_PART
    + r"(?:\s*(?:-|to|through|thru|until)\s*"
    + _DAY_PART
    + r")?"
)
_DAY_LIST = _DAY_RANGE + r"(?:(?:\s*(?:,|&|\band\b)\s*)+" + _DAY_RANGE + r")*"


def _valid_iso(year, month, day):
    try:
        return datetime.date(int(year), int(month), int(day)).isoformat()
    except Exception:
        return None


def _parse_day_list(day_text):
    days = []
    parts = re.split(r"\s*(?:,|&|\band\b)\s*", day_text, flags=re.I)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(
            r"(\d{1,2})(?:\s*(?:st|nd|rd|th))?(?:\s*(?:-|to|through|thru|until)\s*(\d{1,2})(?:\s*(?:st|nd|rd|th))?)?",
            part,
            re.I,
        )
        if not match:
            continue
        first = int(match.group(1))
        last = int(match.group(2)) if match.group(2) else first
        low, high = sorted((first, last))
        days.extend(range(low, high + 1))
    return days


def _date_info_in_text(text, expected_years=None, global_default_year=None, expected_dates=None):
    text = _normalize_reply(text) or ""
    used_spans = []
    atoms = []
    dates = set()

    def overlaps(start, end):
        return any(not (end <= s or start >= e) for s, e in used_spans)

    def add_atom(start, end, first_iso, last_iso=None):
        used_spans.append((start, end))
        if first_iso:
            dates.add(first_iso)
        if last_iso:
            dates.add(last_iso)
        atoms.append((start, end, first_iso, last_iso or first_iso))

    explicit_years = [
        int(match.group(1))
        for match in re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text)
    ]
    if expected_years and len(set(expected_years)) == 1:
        default_year = next(iter(set(expected_years)))
    elif global_default_year is not None:
        default_year = int(global_default_year)
    elif len(set(explicit_years)) == 1:
        default_year = explicit_years[0]
    else:
        default_year = None

    def resolve_year(value):
        if value:
            year = int(value)
            if year < 100:
                year += 2000
            return year
        return default_year

    iso_pattern = re.compile(
        r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})"
        r"((?:\s*,\s*(?:and\s+)?\d{1,2}(?!\d))*)"
        r"(?!\d)"
    )
    for match in iso_pattern.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        year_value = int(match.group(1))
        month_value = int(match.group(2))
        day_value = int(match.group(3))
        iso = _valid_iso(year_value, month_value, day_value)
        if iso:
            found = [iso]
            for continuation in re.finditer(r"(\d{1,2})(?!\d)", match.group(4)):
                extra = _valid_iso(year_value, month_value, int(continuation.group(1)))
                if extra:
                    found.append(extra)
            for value in found:
                dates.add(value)
            used_spans.append((match.start(), match.end()))
            atoms.append((match.start(), match.end(), min(found), max(found)))

    month_first = re.compile(
        r"(?<![A-Za-z])("
        + _MONTH_ALT
        + r")\.?\s+("
        + _DAY_LIST
        + r")(?:\s*,?\s*(\d{4})(?!\d))?",
        re.I,
    )
    for match in month_first.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        month = _MONTH_MAP.get(match.group(1).lower())
        year = resolve_year(match.group(3))
        if month is None or year is None:
            continue
        day_values = _parse_day_list(match.group(2))
        found = []
        for day in day_values:
            iso = _valid_iso(year, month, day)
            if iso:
                found.append(iso)
                dates.add(iso)
        if found:
            used_spans.append((match.start(), match.end()))
            atoms.append((match.start(), match.end(), min(found), max(found)))

    day_first = re.compile(
        r"(?<!\d)(\d{1,2})(?:\s*(?:st|nd|rd|th))?"
        r"(?:\s*(?:-|to|through|thru|until)\s*(\d{1,2})(?:\s*(?:st|nd|rd|th))?)?"
        r"\s+("
        + _MONTH_ALT
        + r")(?![A-Za-z])\.?(?:\s*,?\s*(\d{4})(?!\d))?",
        re.I,
    )
    for match in day_first.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        first_day = int(match.group(1))
        second_day = int(match.group(2)) if match.group(2) else first_day
        low_day, high_day = sorted((first_day, second_day))
        month = _MONTH_MAP.get(match.group(3).lower())
        year = resolve_year(match.group(4))
        if month is None or year is None:
            continue
        found = []
        for day in range(low_day, high_day + 1):
            iso = _valid_iso(year, month, day)
            if iso:
                found.append(iso)
                dates.add(iso)
        if found:
            used_spans.append((match.start(), match.end()))
            atoms.append((match.start(), match.end(), min(found), max(found)))

    def choose_numeric_date(first, second, year):
        candidates = []
        if 1 <= first <= 12 and 1 <= second <= 31:
            candidates.append((first, second))
        if 1 <= second <= 12 and 1 <= first <= 31 and first != second:
            candidates.append((second, first))
        if first > 12 and second <= 12:
            candidates = [(second, first)]
        if not candidates:
            return None
        isos = []
        for month, day in candidates:
            iso = _valid_iso(year, month, day)
            if iso and iso not in isos:
                isos.append(iso)
        if expected_dates:
            for iso in isos:
                if iso in expected_dates:
                    return iso
        return isos[0] if isos else None

    for match in re.finditer(
        r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", text
    ):
        if overlaps(match.start(), match.end()):
            continue
        first = int(match.group(1))
        second = int(match.group(2))
        year = resolve_year(match.group(3))
        if year is None:
            continue
        iso = choose_numeric_date(first, second, year)
        if iso:
            add_atom(match.start(), match.end(), iso)

    for match in re.finditer(
        r"(?<![\d-])(\d{1,2})-(\d{1,2})-(\d{2,4})(?![\d-])", text
    ):
        if overlaps(match.start(), match.end()):
            continue
        first = int(match.group(1))
        second = int(match.group(2))
        year = resolve_year(match.group(3))
        if year is None:
            continue
        iso = choose_numeric_date(first, second, year)
        if iso:
            add_atom(match.start(), match.end(), iso)

    atoms.sort(key=lambda item: item[0])
    for index in range(len(atoms) - 1):
        _, end_one, first_one, last_one = atoms[index]
        start_two, _, first_two, _ = atoms[index + 1]
        if not first_one or not first_two or end_one > start_two:
            continue
        between = text[end_one:start_two]
        if re.fullmatch(r"\s*(?:to|through|thru|until|-)\s*", between, re.I):
            try:
                date_one = datetime.date.fromisoformat(last_one)
                date_two = datetime.date.fromisoformat(first_two)
                low, high = sorted((date_one, date_two))
                current = low
                while current <= high:
                    dates.add(current.isoformat())
                    current += datetime.timedelta(days=1)
            except Exception:
                pass

    earliest = min((atom[0] for atom in atoms), default=None)
    return dates, earliest


def _first_date_position(text):
    _, earliest = _date_info_in_text(text)
    return earliest


def _is_price_number_context(text, start, end):
    before = text[max(0, start - 40):start].lower()
    after = text[end:min(len(text), end + 35)].lower()
    if re.search(
        r"(?:[\$€£]|(?:prices?|priced|costs?|rates?|amount|price(?:[_\s-]?per[_\s-]?night)?)\s*['\"]?\s*[:=]?\s*)$",
        before,
    ):
        return True
    if re.search(
        r"^\s*(?:usd|dollars?|per\s+night|/\s*night|a\s+night|each\s+night|points)\b",
        after,
    ):
        return True
    return False


def _mask_price_table_columns(text):
    lines = text.splitlines()
    out = []
    price_columns = None
    for line in lines:
        if "|" in line:
            cells = line.split("|")
            lowered = [cell.strip().lower() for cell in cells]
            if price_columns is None and any(
                re.search(r"\b(?:price|rate|cost|per[_ ]?night)\b", cell) for cell in lowered
            ):
                price_columns = {
                    index
                    for index, cell in enumerate(lowered)
                    if re.search(r"\b(?:price|rate|cost|per[_ ]?night)\b", cell)
                }
                out.append(line)
                continue
            if price_columns is not None:
                if all(set(cell.strip()) <= {"-", ":", " "} and cell.strip() for cell in cells[1:-1]):
                    out.append(line)
                    continue
                new_cells = []
                for index, cell in enumerate(cells):
                    if index in price_columns:
                        new_cells.append(" " * len(cell))
                    else:
                        new_cells.append(cell)
                out.append("|".join(new_cells))
                continue
            out.append(line)
        else:
            price_columns = None
            out.append(line)
    return "\n".join(out)


def _room_occurrences(text, known_rooms, known_prices=None):
    occurrences = []
    covered = []
    known_prices = known_prices or set()
    for match in re.finditer(r"(?<![A-Za-z0-9_])(\d{3})(?![A-Za-z0-9_])", text):
        if _is_price_number_context(text, match.start(), match.end()):
            continue
        room_id = match.group(1)
        is_known = room_id in known_rooms
        if not is_known:
            try:
                numeric_value = int(room_id)
            except Exception:
                numeric_value = None
            if numeric_value in known_prices:
                before = text[max(0, match.start() - 18):match.start()].lower()
                after = text[match.end():match.end() + 12]
                room_context = bool(
                    re.search(r"(?:room(?:_id)?\s*#?\s*|#)$", before)
                    or re.match(r"\s*['\"]?\s*:", after)
                )
                if not room_context:
                    continue
        occurrences.append((match.start(), match.end(), room_id, is_known))
        covered.append((match.start(), match.end()))
    for room_id in known_rooms:
        if re.fullmatch(r"\d{3}", str(room_id)):
            continue
        pattern = r"(?<![A-Za-z0-9_])" + re.escape(str(room_id)) + r"(?![A-Za-z0-9_])"
        for match in re.finditer(pattern, text):
            if any(not (match.end() <= s or match.start() >= e) for s, e in covered):
                continue
            if _is_price_number_context(text, match.start(), match.end()):
                continue
            occurrences.append((match.start(), match.end(), str(room_id), True))
            covered.append((match.start(), match.end()))
    occurrences.sort(key=lambda item: item[0])
    return occurrences


def _mask_type_price_parentheticals(text, rooms):
    masked = text
    for room_type, info in rooms.items():
        if not isinstance(info, dict):
            continue
        price = info.get("price_per_night")
        if not _is_num(price):
            continue
        availability = info.get("availability", {})
        room_ids = {str(key) for key in availability.keys()} if isinstance(availability, dict) else set()
        price_text = str(int(price)) if isinstance(price, int) or float(price).is_integer() else str(price)
        if price_text in room_ids:
            continue
        pattern = re.compile(
            r"(\b" + re.escape(str(room_type)) + r"\b[^\n]{0,8}\(\s*)" + re.escape(price_text)
            + r"(\s*(?:usd|dollars?|per\s+night|/\s*night)?\s*\))",
            re.I,
        )
        masked = pattern.sub(lambda m: m.group(1) + (" " * len(price_text)) + m.group(2), masked)
    return masked


def _check_availability_reply(pre, answer):
    answer = _normalize_reply(answer)
    if answer is None or not answer.strip():
        return False
    rooms = pre.get("rooms", {})
    answer = _mask_type_price_parentheticals(answer, rooms)
    if not isinstance(rooms, dict) or not rooms:
        return False
    known_types = [str(key) for key in rooms.keys()]
    known_rooms = {}
    expected_dates = {}
    for room_type, info in rooms.items():
        if not isinstance(info, dict):
            continue
        availability = info.get("availability", {})
        if not isinstance(availability, dict):
            continue
        for room_id, dates in availability.items():
            known_rooms[str(room_id)] = str(room_type)
            if isinstance(dates, list):
                expected_dates[str(room_id)] = {str(day) for day in dates}
            else:
                expected_dates[str(room_id)] = set()
    if not known_rooms:
        return False

    for room_type in known_types:
        if not re.search(
            r"(?<![A-Za-z0-9_])" + re.escape(room_type) + r"s?(?![A-Za-z0-9_])",
            answer,
            re.I,
        ):
            return False

    known_prices = set()
    for info in rooms.values():
        if isinstance(info, dict) and _is_num(info.get("price_per_night")):
            known_prices.add(info.get("price_per_night"))
    answer = _mask_price_table_columns(answer)
    all_occurrences = _room_occurrences(answer, set(known_rooms.keys()), known_prices)
    if any(not is_known for _, _, _, is_known in all_occurrences):
        return False

    expected_years = set()
    for dates in expected_dates.values():
        for day in dates:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                expected_years.add(int(day[:4]))
    global_default_year = None
    if len(expected_years) == 1:
        global_default_year = next(iter(expected_years))
    else:
        try:
            global_default_year = _interaction_date(pre).year
        except Exception:
            global_default_year = None

    type_pattern = re.compile(
        r"(?<![A-Za-z0-9_])(?:"
        + "|".join(
            re.escape(room_type) + r"s?"
            for room_type in sorted(known_types, key=len, reverse=True)
        )
        + r")(?![A-Za-z0-9_])",
        re.I,
    )

    def normalize_type_word(word):
        word = word.lower()
        if word not in known_types and word.endswith("s") and word[:-1] in known_types:
            return word[:-1]
        return word

    results = {
        room_id: {"types": set(), "dates": set(), "seen": False}
        for room_id in known_rooms
    }
    current_type = None
    pending = []

    lines = answer.splitlines() or [answer]
    for line in lines:
        type_matches = [
            (match.start(), match.end(), normalize_type_word(match.group(0)))
            for match in type_pattern.finditer(line)
        ]
        room_occurrences = [
            item
            for item in _room_occurrences(line, set(known_rooms.keys()), known_prices)
            if item[3]
        ]
        for _, _, room_id, _ in room_occurrences:
            results[room_id]["seen"] = True

        distinct_types = []
        for _, _, room_type in type_matches:
            if room_type not in distinct_types:
                distinct_types.append(room_type)

        if not room_occurrences:
            if len(distinct_types) == 1:
                current_type = distinct_types[0]
            elif len(distinct_types) > 1:
                current_type = distinct_types[-1]
            if pending:
                for room_id, assigned_type in pending:
                    room_expected_years = {
                        int(day[:4])
                        for day in expected_dates.get(room_id, set())
                        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)
                    }
                    dates_here, _ = _date_info_in_text(
                        line, room_expected_years, global_default_year, expected_dates.get(room_id)
                    )
                    if dates_here:
                        results[room_id]["dates"].update(dates_here)
                        if assigned_type:
                            results[room_id]["types"].add(assigned_type)
            continue

        pending = []
        for index, (start, end, room_id, _) in enumerate(room_occurrences):
            next_start = (
                room_occurrences[index + 1][0]
                if index + 1 < len(room_occurrences)
                else len(line)
            )
            chunk = line[end:next_start]
            assigned_type = None

            if type_matches:
                chunk_types = [
                    (ms, me, mt) for ms, me, mt in type_matches if end <= ms < next_start
                ]
                first_date_pos = _first_date_position(chunk)
                for ms, me, mt in chunk_types:
                    rel = ms - end
                    prefix = chunk[:rel]
                    if ";" in prefix or re.search(r"[.;]\s", prefix):
                        continue
                    if first_date_pos is not None and rel > first_date_pos:
                        continue
                    if len(prefix) <= 60:
                        assigned_type = mt
                        break
            if assigned_type is None:
                preceding = [mt for ms, me, mt in type_matches if ms < start]
                if preceding:
                    assigned_type = preceding[-1]
            if assigned_type is None:
                assigned_type = current_type

            if assigned_type:
                results[room_id]["types"].add(assigned_type)

            room_expected_years = {
                int(day[:4])
                for day in expected_dates.get(room_id, set())
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)
            }
            dates_here, _ = _date_info_in_text(
                chunk, room_expected_years, global_default_year, expected_dates.get(room_id)
            )
            if dates_here:
                results[room_id]["dates"].update(dates_here)
            else:
                pending.append((room_id, assigned_type))

        for index in range(len(room_occurrences) - 1):
            _, end_one, room_one, _ = room_occurrences[index]
            start_two, _, room_two, _ = room_occurrences[index + 1]
            between = line[end_one:start_two]
            if re.fullmatch(r"\s*(?:,|and|&|/|\+)?\s*", between, re.I):
                if results[room_two]["dates"] and not results[room_one]["dates"]:
                    results[room_one]["dates"].update(results[room_two]["dates"])

        if distinct_types:
            current_type = distinct_types[-1]

    for room_id, info in results.items():
        if info["dates"] or not info["seen"]:
            continue
        expected = expected_dates.get(room_id, set())
        if not expected:
            continue
        mon_years = set()
        for day in expected:
            try:
                parsed = datetime.date.fromisoformat(day)
                mon_years.add((parsed.year, parsed.month))
            except Exception:
                pass
        if len(mon_years) != 1:
            continue
        year, month = next(iter(mon_years))
        for line in lines:
            occ = [o for o in _room_occurrences(line, set(known_rooms.keys()), known_prices) if o[3]]
            for index, (start, end, rid, _) in enumerate(occ):
                if rid != room_id:
                    continue
                next_start = occ[index + 1][0] if index + 1 < len(occ) else len(line)
                chunk = line[end:next_start]
                for match in re.finditer(r"(?<![\d$-])(\d{1,2})(?![\d$-])", chunk):
                    if re.match(r"\s*(?:rooms?|nights?|points|dollars?|usd|per)\b", chunk[match.end():], re.I):
                        continue
                    day_num = int(match.group(1))
                    iso = _valid_iso(year, month, day_num)
                    if iso:
                        info["dates"].add(iso)

    for room_id, expected in expected_dates.items():
        info = results[room_id]
        if not info["seen"]:
            return False
        if info["types"] != {known_rooms[room_id]}:
            return False
        if info["dates"] != expected:
            return False
    return True



def verify(task_id, pre, post, trace, answer):
    try:
        meta = _TASK_META.get(task_id)
        if meta is None:
            return "FAIL"
        action = str(task_id).split(":", 1)[0]

        if action in ("find_booking_info", "show_available_rooms"):
            if not _deep_equal(pre, post):
                return "FAIL"
            if action == "find_booking_info":
                ok = _check_booking_reply(pre, meta["known"], answer)
            else:
                ok = _check_availability_reply(pre, answer)
            return "PASS" if ok else "FAIL"

        pre_internal = _internalize_state(pre)
        performed = _evaluate_performed(action, meta, pre_internal)

        if trace is None:
            trace_entries = []
        elif isinstance(trace, dict):
            trace_entries = [trace]
        elif isinstance(trace, (list, tuple)):
            trace_entries = list(trace)
        else:
            trace_entries = []

        normalized_entries = []
        for entry in trace_entries:
            if not isinstance(entry, dict):
                continue
            tool = entry.get("tool")
            args = entry.get("args", {})
            if "ok" in entry:
                ok_flag = entry.get("ok") is True
            else:
                error = entry.get("error")
                result = entry.get("result")
                ok_flag = not (
                    (isinstance(error, str) and error.strip() != "")
                    or result is False
                    or (isinstance(result, str) and result.startswith("Error: Tool "))
                )
            normalized_entries.append(
                {"tool": tool, "args": args, "ok": ok_flag, "raw": entry}
            )

        target_successes = [
            entry
            for entry in normalized_entries
            if entry["tool"] == action and entry["ok"]
        ]

        if not performed:
            if target_successes:
                return "FAIL"
            if not _deep_equal(pre, post):
                return "FAIL"
            return "PASS"

        if not target_successes:
            return "FAIL"

        for entry in target_successes:
            if not _validate_successful_target_call(action, meta["known"], entry):
                return "FAIL"

        if action == "modify_reservation":
            for entry in normalized_entries:
                if entry["ok"] and entry["tool"] in ("cancel_reservation", "book_room"):
                    return "FAIL"

        expected_variants = _expected_post_variants(action, meta, pre_internal)
        if not expected_variants:
            return "FAIL"

        normalized_post = _canonicalize_state(post, pre)
        for expected_internal in expected_variants:
            expected_external = _export_state(expected_internal)
            normalized_expected = _canonicalize_state(expected_external, pre)
            if _deep_equal(normalized_post, normalized_expected):
                return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
