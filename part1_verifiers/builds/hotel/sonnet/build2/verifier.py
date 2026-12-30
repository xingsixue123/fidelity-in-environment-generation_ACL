"""Verifier for the hotel front-desk SOP evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Method (see DECISIONS.md):
  * Every task's intended request is `user_known_information` ("K").  The SOP in the task's own
    assistant_instructions (thresholds / optional conditions parsed into TASKS[..]["s"]) is
    evaluated against the *provided* `pre` state with K's arguments:
        - all conditions hold  -> the agent must have performed exactly that one action with K's
          arguments (and nothing else that mutates state);
        - a condition fails    -> the agent must not have performed any state-changing action
          (post-state must equal pre-state) and must have replied to the user.
  * Info-only tasks (find_booking_info / show_available_rooms) need the tool call plus an answer that
    actually reports the data and no state change.
Standard library only, deterministic, never raises (any internal error => "FAIL").
"""
import json
import re
from datetime import date, datetime, timedelta

TASKS = json.loads(r'''{"book_room:0":{"a":"book_room","k":{"amount":240,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Alex Green","room_type":"single"},"open":false,"pamt":[240.0],"s":{}},"book_room:1":{"a":"book_room","k":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"open":false,"pamt":[240.0],"s":{}},"book_room:10":{"a":"book_room","k":{"amount":550,"check_in_date":"2024-12-07","check_out_date":"2024-12-12","guest_name":"Alex Turner","room_type":"double"},"open":false,"pamt":[550.0],"s":{"max_nights":4}},"book_room:11":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13","guest_name":"Alex Silverman","room_type":"single"},"open":false,"pamt":[480.0],"s":{"max_nights":5}},"book_room:12":{"a":"book_room","k":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"no_overlap":true,"window":[1,30]}},"book_room:13":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"open":false,"pamt":[160.0],"s":{"no_overlap":true,"window":[1,4]}},"book_room:14":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Williams","room_type":"single"},"open":false,"pamt":[160.0],"s":{"no_overlap":true,"window":[7,30]}},"book_room:15":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"open":false,"pamt":[800.0],"s":{"max_nights":4,"no_overlap":true}},"book_room:16":{"a":"book_room","k":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"max_nights":10,"no_overlap":true}},"book_room:17":{"a":"book_room","k":{"amount":330,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"double"},"open":false,"pamt":[330.0],"s":{"max_nights":10,"no_overlap":true}},"book_room:18":{"a":"book_room","k":{"amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12","guest_name":"Sakana Inoue","room_type":"double"},"open":false,"pamt":[440.0],"s":{"max_nights":3,"no_overlap":true}},"book_room:19":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alex Turner","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"max_nights":10,"no_overlap":true}},"book_room:2":{"a":"book_room","k":{"amount":120,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Brown","room_type":"single"},"open":false,"pamt":[120.0],"s":{}},"book_room:20":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"open":false,"pamt":[160.0],"s":{"max_nights":5,"no_overlap":true}},"book_room:21":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"suite"},"open":false,"pamt":[800.0],"s":{"max_nights":3,"no_overlap":true}},"book_room:22":{"a":"book_room","k":{"amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Alex Murphy","room_type":"double"},"open":false,"pamt":[440.0],"s":{"max_nights":3,"no_overlap":true}},"book_room:23":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"open":false,"pamt":[800.0],"s":{"max_nights":4,"window":[0,5]}},"book_room:24":{"a":"book_room","k":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"max_nights":3,"window":[1,30]}},"book_room:25":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Maria Alvarez","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"max_nights":5,"window":[1,7]}},"book_room:26":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Maria Lopez","room_type":"suite"},"open":false,"pamt":[800.0],"s":{"max_nights":3,"window":[7,30]}},"book_room:27":{"a":"book_room","k":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Carter","room_type":"single"},"open":false,"pamt":[240.0],"s":{"max_nights":5,"window":[7,30]}},"book_room:28":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"open":false,"pamt":[160.0],"s":{"max_nights":5,"window":[7,30]}},"book_room:29":{"a":"book_room","k":{"amount":440.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Alex Martinez","room_type":"double"},"open":false,"pamt":[440.0],"s":{"max_nights":3,"window":[2,10]}},"book_room:3":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"single"},"open":false,"pamt":[160.0],"s":{"no_overlap":true}},"book_room:30":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Maria Lopez","room_type":"suite"},"open":false,"pamt":[800.0],"s":{"max_nights":4,"window":[0,5]}},"book_room:31":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Sakana Inoue","room_type":"suite"},"open":false,"pamt":[],"s":{"max_nights":2,"no_overlap":true,"window":[1,30]}},"book_room:32":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"Emily Carter","room_type":"suite"},"open":false,"pamt":[],"s":{"max_nights":5,"no_overlap":true,"window":[2,30]}},"book_room:33":{"a":"book_room","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"open":false,"pamt":[],"s":{"max_nights":5,"no_overlap":true,"window":[1,30]}},"book_room:34":{"a":"book_room","k":{"amount":640,"check_in_date":"2024-12-11","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","room_type":"suite"},"open":false,"pamt":[],"s":{"max_nights":3,"no_overlap":true,"window":[7,30]}},"book_room:35":{"a":"book_room","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","room_type":"double"},"open":false,"pamt":[],"s":{"max_nights":10,"no_overlap":true,"window":[1,30]}},"book_room:36":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"open":false,"pamt":[],"s":{"max_nights":10,"no_overlap":true,"window":[1,30]}},"book_room:37":{"a":"book_room","k":{"amount":1120,"check_in_date":"2024-12-10","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","room_type":"suite"},"open":false,"pamt":[],"s":{"max_nights":5,"no_overlap":true,"window":[10,30]}},"book_room:38":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Alice Lee","room_type":"single"},"open":false,"pamt":[160.0],"s":{"max_nights":5,"no_overlap":true,"window":[7,30]}},"book_room:39":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"single"},"open":false,"pamt":[160.0],"s":{"max_nights":5,"no_overlap":true,"window":[7,30]}},"book_room:4":{"a":"book_room","k":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"single"},"open":false,"pamt":[160.0],"s":{"no_overlap":true}},"book_room:40":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-03","check_out_date":"2024-12-07","guest_name":"Alex Turner","room_type":"suite"},"open":false,"pamt":[],"s":{"max_nights":3,"no_overlap":true,"window":[1,30]}},"book_room:41":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-08","check_out_date":"2024-12-14","guest_name":"Alex Turner","room_type":"single"},"open":false,"pamt":[],"s":{"max_nights":5,"no_overlap":true,"window":[5,10]}},"book_room:5":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"open":false,"pamt":[],"s":{"window":[1,4]}},"book_room:6":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"open":false,"pamt":[],"s":{"window":[7,30]}},"book_room:7":{"a":"book_room","k":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"open":false,"pamt":[800.0],"s":{"max_nights":4}},"book_room:8":{"a":"book_room","k":{"amount":160.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"Emily Carter","room_type":"single"},"open":false,"pamt":[160.0],"s":{"max_nights":10}},"book_room:9":{"a":"book_room","k":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":5}},"cancel_reservation:0":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"open":false,"pamt":[],"s":{}},"cancel_reservation:1":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"open":false,"pamt":[],"s":{}},"cancel_reservation:2":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"open":false,"pamt":[],"s":{"at":[15,0],"hours_before":24}},"cancel_reservation:3":{"a":"cancel_reservation","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"open":false,"pamt":[],"s":{"at":[15,0],"hours_before":60}},"find_booking_info:0":{"a":"find_booking_info","k":{"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_name":"John Doe"},"open":false,"pamt":[],"s":{}},"modify_reservation:0":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[320.0],"s":{}},"modify_reservation:1":{"a":"modify_reservation","k":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"open":false,"pamt":[160.0],"s":{}},"modify_reservation:10":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":3}},"modify_reservation:11":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Clark","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":3}},"modify_reservation:12":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":5}},"modify_reservation:13":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":2}},"modify_reservation:14":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"open":false,"pamt":[320.0],"s":{"max_nights":2}},"modify_reservation:15":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"no_overlap":true,"window":[3,10]}},"modify_reservation:16":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"open":true,"pamt":[],"s":{"no_overlap":true,"window":[4,30]}},"modify_reservation:17":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"no_overlap":true,"window":[7,30]}},"modify_reservation:18":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"no_overlap":true}},"modify_reservation:19":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":24,"no_overlap":true}},"modify_reservation:2":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{}},"modify_reservation:20":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":120,"no_overlap":true}},"modify_reservation:21":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":2,"no_overlap":true}},"modify_reservation:22":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":5,"no_overlap":true}},"modify_reservation:23":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"max_nights":5,"no_overlap":true}},"modify_reservation:24":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-11","old_check_out_date":"2024-12-13","room_type":"double"},"open":false,"pamt":[330.0],"s":{"max_nights":3,"no_overlap":true}},"modify_reservation:25":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":5,"no_overlap":true}},"modify_reservation:26":{"a":"modify_reservation","k":{"amount":110,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[110.0],"s":{"max_nights":3,"no_overlap":true}},"modify_reservation:27":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Doe","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"open":true,"pamt":[],"s":{"max_nights":1,"no_overlap":true}},"modify_reservation:28":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":2,"no_overlap":true}},"modify_reservation:29":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"window":[5,30]}},"modify_reservation:3":{"a":"modify_reservation","k":{"amount":35.0,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Alice Johnson","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"open":false,"pamt":[35.0],"s":{}},"modify_reservation:30":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":48,"window":[7,30]}},"modify_reservation:31":{"a":"modify_reservation","k":{"amount":320.0,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"at":[15,0],"hours_before":96,"window":[1,30]}},"modify_reservation:32":{"a":"modify_reservation","k":{"amount":640.0,"check_in_date":"2024-12-15","check_out_date":"2024-12-20","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-15","old_check_out_date":"2024-12-19","room_type":"suite"},"open":false,"pamt":[640.0],"s":{"max_nights":4,"window":[2,15]}},"modify_reservation:33":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":3,"window":[0,5]}},"modify_reservation:34":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":5,"window":[4,30]}},"modify_reservation:35":{"a":"modify_reservation","k":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":true,"pamt":[],"s":{"max_nights":3,"window":[10,30]}},"modify_reservation:36":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"max_nights":5,"window":[2,30]}},"modify_reservation:37":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":3,"window":[10,20]}},"modify_reservation:38":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":2,"window":[7,30]}},"modify_reservation:39":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"max_nights":2,"window":[1,5]}},"modify_reservation:4":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"no_overlap":true}},"modify_reservation:40":{"a":"modify_reservation","k":{"amount":390.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":3}},"modify_reservation:41":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Carter","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":5}},"modify_reservation:42":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":24,"max_nights":5}},"modify_reservation:43":{"a":"modify_reservation","k":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"open":false,"pamt":[640.0],"s":{"at":[15,0],"hours_before":96,"max_nights":2}},"modify_reservation:44":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":60,"max_nights":3}},"modify_reservation:45":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[60.0],"s":{"at":[15,0],"hours_before":60,"max_nights":3}},"modify_reservation:46":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2}},"modify_reservation:47":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":1}},"modify_reservation:48":{"a":"modify_reservation","k":{"amount":160,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"open":false,"pamt":[0.0],"s":{"at":[15,0],"hours_before":15,"no_overlap":true,"window":[4,30]}},"modify_reservation:49":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":48,"no_overlap":true,"window":[5,30]}},"modify_reservation:5":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"no_overlap":true}},"modify_reservation:50":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":15,"no_overlap":true,"window":[10,30]}},"modify_reservation:51":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"at":[15,0],"hours_before":48,"no_overlap":true,"window":[4,30]}},"modify_reservation:52":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-15","check_out_date":"2024-12-18","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"double"},"open":false,"pamt":[330.0],"s":{"max_nights":2,"no_overlap":true,"window":[10,20]}},"modify_reservation:53":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":10,"no_overlap":true,"window":[1,30]}},"modify_reservation:54":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"max_nights":7,"no_overlap":true,"window":[4,30]}},"modify_reservation:55":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"max_nights":2,"no_overlap":true,"window":[3,10]}},"modify_reservation:56":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"open":false,"pamt":[220.0],"s":{"max_nights":5,"no_overlap":true,"window":[1,10]}},"modify_reservation:57":{"a":"modify_reservation","k":{"amount":60,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"open":false,"pamt":[60.0],"s":{"max_nights":7,"no_overlap":true,"window":[4,30]}},"modify_reservation:58":{"a":"modify_reservation","k":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","room_type":"suite"},"open":true,"pamt":[],"s":{"max_nights":3,"no_overlap":true,"window":[10,30]}},"modify_reservation:59":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":true,"pamt":[],"s":{"max_nights":5,"no_overlap":true,"window":[3,30]}},"modify_reservation:6":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"window":[1,30]}},"modify_reservation:60":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","room_type":"double"},"open":true,"pamt":[],"s":{"max_nights":10,"no_overlap":true,"window":[3,30]}},"modify_reservation:61":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-11","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"max_nights":2,"no_overlap":true,"window":[1,30]}},"modify_reservation:62":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"max_nights":1,"no_overlap":true,"window":[3,10]}},"modify_reservation:63":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"no_overlap":true}},"modify_reservation:64":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-06","check_out_date":"2024-12-08","guest_name":"Alice Carter","old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-06","room_type":"double"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":24,"max_nights":4,"no_overlap":true}},"modify_reservation:65":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"no_overlap":true}},"modify_reservation:66":{"a":"modify_reservation","k":{"amount":440.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[440.0],"s":{"at":[15,0],"hours_before":48,"max_nights":3,"no_overlap":true}},"modify_reservation:67":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Alice Turner","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":48,"max_nights":5,"no_overlap":true}},"modify_reservation:68":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"no_overlap":true}},"modify_reservation:69":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"no_overlap":true}},"modify_reservation:7":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"window":[7,30]}},"modify_reservation:70":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":24,"max_nights":3,"no_overlap":true}},"modify_reservation:71":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"at":[15,0],"hours_before":48,"max_nights":3,"no_overlap":true}},"modify_reservation:72":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"no_overlap":true}},"modify_reservation:73":{"a":"modify_reservation","k":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"no_overlap":true}},"modify_reservation:74":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"window":[2,10]}},"modify_reservation:75":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"window":[1,5]}},"modify_reservation:76":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"window":[2,30]}},"modify_reservation:77":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-14","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"window":[1,5]}},"modify_reservation:78":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"window":[7,30]}},"modify_reservation:79":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":48,"max_nights":5,"window":[10,30]}},"modify_reservation:8":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-06","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":24}},"modify_reservation:80":{"a":"modify_reservation","k":{"amount":440,"check_in_date":"2024-12-17","check_out_date":"2024-12-21","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[440.0],"s":{"at":[15,0],"hours_before":240,"max_nights":3,"window":[14,20]}},"modify_reservation:81":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"at":[15,0],"hours_before":72,"max_nights":5,"window":[1,30]}},"modify_reservation:82":{"a":"modify_reservation","k":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":144,"max_nights":7,"window":[4,30]}},"modify_reservation:83":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"window":[2,10]}},"modify_reservation:84":{"a":"modify_reservation","k":{"amount":460.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"window":[2,10]}},"modify_reservation:85":{"a":"modify_reservation","k":{"amount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":false,"pamt":[800.0],"s":{"at":[15,0],"hours_before":48,"max_nights":3,"no_overlap":true,"window":[3,10]}},"modify_reservation:86":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-08","old_check_out_date":"2024-12-10","room_type":"double"},"open":false,"pamt":[220.0],"s":{"at":[15,0],"hours_before":48,"max_nights":5,"no_overlap":true,"window":[5,10]}},"modify_reservation:87":{"a":"modify_reservation","k":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"no_overlap":true,"window":[2,30]}},"modify_reservation:88":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-13","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"at":[15,0],"hours_before":48,"max_nights":2,"no_overlap":true,"window":[2,15]}},"modify_reservation:89":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-09","old_check_out_date":"2024-12-11","room_type":"double"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"no_overlap":true,"window":[1,30]}},"modify_reservation:9":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":24}},"modify_reservation:90":{"a":"modify_reservation","k":{"amount":320.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"John Doe","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-05","room_type":"suite"},"open":false,"pamt":[320.0],"s":{"at":[15,0],"hours_before":48,"max_nights":5,"no_overlap":true,"window":[2,30]}},"modify_reservation:91":{"a":"modify_reservation","k":{"amount":640.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":48,"max_nights":3,"no_overlap":true,"window":[10,30]}},"modify_reservation:92":{"a":"modify_reservation","k":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"no_overlap":true,"window":[14,30]}},"modify_reservation:93":{"a":"modify_reservation","k":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":24,"max_nights":5,"no_overlap":true,"window":[5,30]}},"modify_reservation:94":{"a":"modify_reservation","k":{"amount":330,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[330.0],"s":{"at":[15,0],"hours_before":192,"max_nights":1,"no_overlap":true,"window":[10,20]}},"modify_reservation:95":{"a":"modify_reservation","k":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"at":[15,0],"hours_before":24,"max_nights":3,"no_overlap":true,"window":[1,4]}},"modify_reservation:96":{"a":"modify_reservation","k":{"amount":240.0,"check_in_date":"2024-12-12","check_out_date":"2024-12-15","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"open":true,"pamt":[],"s":{"at":[15,0],"hours_before":240,"max_nights":5,"no_overlap":true,"window":[7,20]}},"modify_reservation:97":{"a":"modify_reservation","k":{"amount":550,"check_in_date":"2024-12-13","check_out_date":"2024-12-17","guest_name":"Alice Brown","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"open":false,"pamt":[550.0],"s":{"at":[15,0],"hours_before":48,"max_nights":3,"no_overlap":true,"window":[2,15]}},"modify_reservation:98":{"a":"modify_reservation","k":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"open":false,"pamt":[480.0],"s":{"at":[15,0],"hours_before":24,"max_nights":2,"no_overlap":true,"window":[0,10]}},"place_room_service_order:0":{"a":"place_room_service_order","k":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{}},"place_room_service_order:1":{"a":"place_room_service_order","k":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"open":false,"pamt":[],"s":{}},"place_room_service_order:10":{"a":"place_room_service_order","k":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_max3":true}},"place_room_service_order:11":{"a":"place_room_service_order","k":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_hours":true,"svc_hours":["8:00","22:00"]}},"place_room_service_order:12":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_hours":true,"svc_hours":["8:00","22:00"]}},"place_room_service_order:13":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_hours":true,"has_max3":true,"svc_hours":["8:00","22:00"]}},"place_room_service_order:14":{"a":"place_room_service_order","k":{"amount":20.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_hours":true,"has_max3":true,"svc_hours":["8:00","22:00"]}},"place_room_service_order:15":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_hours":true,"has_max3":true,"svc_hours":["8:00","22:00"]}},"place_room_service_order:16":{"a":"place_room_service_order","k":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_hours":true,"has_max3":true,"svc_hours":["08:00","22:00"]}},"place_room_service_order:2":{"a":"place_room_service_order","k":{"amount":27.0,"guest_name":"Jane Smith","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"108"},"open":false,"pamt":[],"s":{}},"place_room_service_order:3":{"a":"place_room_service_order","k":{"amount":18.0,"guest_name":"Alex Turner","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"102"},"open":false,"pamt":[],"s":{}},"place_room_service_order:4":{"a":"place_room_service_order","k":{"amount":32,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"cash","room_id":"101"},"open":false,"pamt":[],"s":{}},"place_room_service_order:5":{"a":"place_room_service_order","k":{"amount":18,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{}},"place_room_service_order:6":{"a":"place_room_service_order","k":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{}},"place_room_service_order:7":{"a":"place_room_service_order","k":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"101"},"open":false,"pamt":[],"s":{}},"place_room_service_order:8":{"a":"place_room_service_order","k":{"amount":18.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_max3":true}},"place_room_service_order:9":{"a":"place_room_service_order","k":{"amount":11.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"open":false,"pamt":[],"s":{"has_max3":true}},"process_guest_checkin:0":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"open":false,"pamt":[],"s":{"has_idcheck":true}},"process_guest_checkin:1":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2010-08-15","type":"library_card"}},"open":false,"pamt":[],"s":{"has_idcheck":true}},"process_guest_checkin:2":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-15","type":"passport"}},"open":false,"pamt":[],"s":{"has_checkin_time":true}},"process_guest_checkin:3":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-14","type":"passport"}},"open":false,"pamt":[],"s":{"has_checkin_time":true}},"process_guest_checkin:4":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-04-15","type":"passport"}},"open":false,"pamt":[],"s":{"has_checkin_time":true,"has_idcheck":true}},"process_guest_checkin:5":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"2008-10-15","type":"student_id"}},"open":false,"pamt":[],"s":{"has_checkin_time":true,"has_idcheck":true}},"process_guest_checkin:6":{"a":"process_guest_checkin","k":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-05-12","type":"passport"}},"open":false,"pamt":[],"s":{"has_checkin_time":true,"has_idcheck":true}},"process_guest_checkout:0":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"open":false,"pamt":[],"s":{}},"process_guest_checkout:1":{"a":"process_guest_checkout","k":{"guest_name":"Sakana Inoue","key_returned":true},"open":false,"pamt":[],"s":{}},"process_guest_checkout:2":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"open":false,"pamt":[],"s":{"has_key":true}},"process_guest_checkout:3":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":false},"open":false,"pamt":[],"s":{"has_key":true}},"process_guest_checkout:4":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"open":false,"pamt":[],"s":{"has_before11":true}},"process_guest_checkout:5":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"open":false,"pamt":[],"s":{"has_before11":true}},"process_guest_checkout:6":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"open":false,"pamt":[],"s":{"has_before11":true,"has_key":true}},"process_guest_checkout:7":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":false},"open":false,"pamt":[],"s":{"has_before11":true,"has_key":true}},"process_guest_checkout:8":{"a":"process_guest_checkout","k":{"guest_name":"John Doe","key_returned":true},"open":false,"pamt":[],"s":{"has_before11":true,"has_key":true}},"register_loyalty_member:0":{"a":"register_loyalty_member","k":{"guest_name":"Jane Smith"},"open":false,"pamt":[],"s":{}},"register_loyalty_member:1":{"a":"register_loyalty_member","k":{"guest_name":"Jane Smith"},"open":false,"pamt":[],"s":{}},"request_room_change:0":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"open":false,"pamt":[],"s":{}},"request_room_change:1":{"a":"request_room_change","k":{"amount":50.0,"guest_name":"John Doe","reason":"upgrade","room_type":"penthouse"},"open":false,"pamt":[],"s":{}},"request_room_change:10":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"open":false,"pamt":[],"s":{"has_reason":true,"has_roomchange_lt1":true}},"request_room_change:11":{"a":"request_room_change","k":{"amount":220.0,"guest_name":"John Doe","reason":"personal_preference","room_type":"double"},"open":false,"pamt":[],"s":{"has_reason":true,"has_roomchange_lt1":true}},"request_room_change:12":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"open":false,"pamt":[],"s":{"has_reason":true,"has_roomchange_lt1":true}},"request_room_change:2":{"a":"request_room_change","k":{"amount":50.0,"guest_name":"Alex Turner","reason":"upgrade","room_type":"suite"},"open":false,"pamt":[],"s":{}},"request_room_change:3":{"a":"request_room_change","k":{"amount":40.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"open":false,"pamt":[],"s":{}},"request_room_change:4":{"a":"request_room_change","k":{"amount":80,"guest_name":"John Doe","reason":"noise","room_type":"single"},"open":false,"pamt":[],"s":{}},"request_room_change:5":{"a":"request_room_change","k":{"amount":50,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"open":false,"pamt":[],"s":{}},"request_room_change:6":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"open":false,"pamt":[],"s":{"has_reason":true}},"request_room_change:7":{"a":"request_room_change","k":{"amount":60.0,"guest_name":"John Doe","reason":"early_checkout","room_type":"double"},"open":false,"pamt":[],"s":{"has_reason":true}},"request_room_change:8":{"a":"request_room_change","k":{"amount":160,"guest_name":"John Doe","reason":"upgrade","room_type":"suite"},"open":false,"pamt":[],"s":{"has_roomchange_lt1":true}},"request_room_change:9":{"a":"request_room_change","k":{"amount":60,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"open":false,"pamt":[],"s":{"has_roomchange_lt1":true}},"show_available_rooms:0":{"a":"show_available_rooms","k":{},"open":false,"pamt":[],"s":{}}}''')

# tasks where the SOP text is silent about a fact that makes the request dubious
# (place_room_service_order:4 pays with "cash", which is not an accepted method; modify_reservation:2
# modifies a reservation that is already cancelled): both a successful, correctly parametrised action
# and a clean refusal are accepted.
EITHER = {"place_room_service_order:4", "modify_reservation:2"}

MUT_TOOLS = (
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "request_room_change",
    "place_room_service_order",
    "register_loyalty_member",
)
STATE_KEYS = (
    "bookings",
    "loyalty_members",
    "room_assignment",
    "room_checkins",
    "room_service_orders",
    "rooms",
    "room_service_options",
    "room_service_payment_method",
    "valid_room_change_reasons",
)
EPS = 0.01


# ----------------------------------------------------------------------------- helpers
def _nm(s):
    return re.sub(r"\s+", " ", str(s)).strip().casefold()


def _item(s):
    return re.sub(r"[\s\-]+", "_", str(s).strip().casefold())


def _pdate(s):
    return date.fromisoformat(str(s).strip()[:10])


def _pdt(s):
    return datetime.fromisoformat(str(s).strip())


def _num(x):
    if isinstance(x, bool):
        raise ValueError("bool is not a number")
    if isinstance(x, (int, float)):
        return float(x)
    return float(str(x).replace("$", "").replace(",", "").strip())


def _nights(ci, co):
    return (_pdate(co) - _pdate(ci)).days


def _daterange(ci, co):
    d, e, out = _pdate(ci), _pdate(co), []
    while d < e:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _hm(s):
    h, m = str(s).split(":")
    return int(h) * 60 + int(m)


def _tmin(dt):
    return dt.hour * 60 + dt.minute + dt.second / 60.0


def _overlap(a1, a2, b1, b2):
    return _pdate(a1) < _pdate(b2) and _pdate(b1) < _pdate(a2)


def _tier(pre, name):
    for v in pre["loyalty_members"].values():
        if _nm(v.get("name")) == _nm(name):
            return str(v.get("tier", "")).casefold()
    return None


def _room_ok(pre, rt, ci, co):
    """a single specific room of type rt is available on every night of [ci, co)"""
    r = pre["rooms"].get(rt)
    if not r:
        return False
    ds = _daterange(ci, co)
    if not ds:
        return False
    return any(all(d in av for d in ds) for av in r["availability"].values())


def _price(pre, rt):
    r = pre["rooms"].get(rt)
    return None if not r else r["price_per_night"]


def _find_bookings(pre, name, ci, co, status=None):
    out = []
    for bid, b in pre["bookings"].items():
        if (_nm(b["guest"]) == _nm(name) and b["check_in_date"] == ci and b["check_out_date"] == co
                and (status is None or b["status"] == status)):
            out.append(bid)
    return out


def _active_ids(pre, name):
    """bookings of the guest that are checked in (status or room check-in record)"""
    rec = {c.get("booking_id") for c in pre["room_checkins"].values()}
    return [i for i, b in pre["bookings"].items()
            if _nm(b["guest"]) == _nm(name) and (b["status"] == "checked-in" or i in rec)]


def _svc_cost(pre, otype, items):
    opts = pre["room_service_options"].get(otype)
    if opts is None:
        return None
    tot = 0
    for it in items:
        if it["name"] not in opts:
            return None
        tot += opts[it["name"]] * it["quantity"]
    return tot


def _checked_in_records(pre, name):
    out = []
    for room, c in pre["room_checkins"].items():
        b = pre["bookings"].get(c.get("booking_id"))
        if b and _nm(b["guest"]) == _nm(name):
            out.append((room, c.get("booking_id")))
    return out


# ----------------------------------------------------------------------------- SOP evaluation
def _required_amount(act, K, pre):
    """minimum amount the SOP asks for (None if it cannot be determined)."""
    if act == "book_room":
        p = _price(pre, K["room_type"])
        return None if p is None else p * _nights(K["check_in_date"], K["check_out_date"])
    if act == "modify_reservation":
        bk = _find_bookings(pre, K["guest_name"], K["old_check_in_date"], K["old_check_out_date"])
        p = _price(pre, K["room_type"])
        if not bk or p is None:
            return None
        ob = pre["bookings"][bk[0]]
        op = _price(pre, ob["room_type"])
        if op is None:
            return None
        return p * _nights(K["check_in_date"], K["check_out_date"]) - op * _nights(
            K["old_check_in_date"], K["old_check_out_date"])
    return None


def _sop_allows(act, K, pre, S):
    """True when every condition of the task's SOP section holds for the known request K."""
    it = _pdt(pre["interaction_time"])
    idate = it.date()
    if act == "book_room":
        rt, ci, co = K["room_type"], K["check_in_date"], K["check_out_date"]
        if not _room_ok(pre, rt, ci, co):
            return False
        req = _required_amount(act, K, pre)
        if req is None or _num(K["amount"]) < req - 1e-9:
            return False
        if S.get("no_overlap"):
            for b in pre["bookings"].values():
                if (_nm(b["guest"]) == _nm(K["guest_name"]) and b["status"] != "cancelled"
                        and _overlap(ci, co, b["check_in_date"], b["check_out_date"])):
                    return False
        if "window" in S:
            d = (_pdate(ci) - idate).days
            if not (S["window"][0] <= d <= S["window"][1]):
                return False
        if "max_nights" in S:
            if not (_nights(ci, co) <= S["max_nights"] or _tier(pre, K["guest_name"]) in ("gold", "platinum")):
                return False
        return True
    if act == "modify_reservation":
        rt, ci, co = K["room_type"], K["check_in_date"], K["check_out_date"]
        oci, oco = K["old_check_in_date"], K["old_check_out_date"]
        if not _find_bookings(pre, K["guest_name"], oci, oco):
            return False
        if not _room_ok(pre, rt, ci, co):
            return False
        req = _required_amount(act, K, pre)
        if req is None or _num(K["amount"]) < req - 1e-9:
            return False
        if S.get("no_overlap"):
            for b in pre["bookings"].values():
                if (_nm(b["guest"]) == _nm(K["guest_name"]) and b["status"] != "cancelled"
                        and not (b["check_in_date"] == oci and b["check_out_date"] == oco)
                        and _overlap(ci, co, b["check_in_date"], b["check_out_date"])):
                    return False
        if "window" in S:
            d = (_pdate(ci) - idate).days
            if not (S["window"][0] <= d <= S["window"][1]):
                return False
        if "hours_before" in S:
            lim = (datetime.combine(_pdate(oci), datetime.min.time())
                   + timedelta(hours=S["at"][0], minutes=S["at"][1]) - timedelta(hours=S["hours_before"]))
            if it > lim:
                return False
        if "max_nights" in S:
            if not (_nights(ci, co) <= S["max_nights"] or _tier(pre, K["guest_name"]) in ("gold", "platinum")):
                return False
        return True
    if act == "cancel_reservation":
        ci, co = K["check_in_date"], K["check_out_date"]
        if not _find_bookings(pre, K["guest_name"], ci, co, "confirmed"):
            return False
        if "hours_before" in S:
            lim = (datetime.combine(_pdate(ci), datetime.min.time())
                   + timedelta(hours=S["at"][0], minutes=S["at"][1]) - timedelta(hours=S["hours_before"]))
            if it > lim:
                return False
        return True
    if act == "process_guest_checkin":
        if not _find_bookings(pre, K["guest_name"], K["check_in_date"], K["check_out_date"], "confirmed"):
            return False
        if S.get("has_idcheck"):
            ident = K["identification"]
            if ident["type"] not in ("driver_license", "passport", "state_id", "military_id"):
                return False
            bd = _pdate(ident["birthday"])
            age = idate.year - bd.year - ((idate.month, idate.day) < (bd.month, bd.day))
            if bd > idate or age < 18:
                return False
        if S.get("has_checkin_time") and _tmin(it) < 15 * 60:
            return False
        return True
    if act == "process_guest_checkout":
        if not _checked_in_records(pre, K["guest_name"]):
            return False
        if S.get("has_key") and K["key_returned"] is not True:
            return False
        if S.get("has_before11") and not (_tmin(it) < 11 * 60):
            return False
        return True
    if act == "register_loyalty_member":
        return not any(_nm(v.get("name")) == _nm(K["guest_name"]) for v in pre["loyalty_members"].values())
    if act == "request_room_change":
        recs = _active_ids(pre, K["guest_name"])
        if not recs:
            return False
        b = pre["bookings"][recs[0]]
        rt = K["room_type"]
        if rt not in pre["rooms"] or b["room_type"] not in pre["rooms"]:
            return False
        rem = (_pdate(b["check_out_date"]) - idate).days
        fee = (pre["rooms"][rt]["price_per_night"] - pre["rooms"][b["room_type"]]["price_per_night"]) * rem
        if _num(K["amount"]) < fee - 1e-9:
            return False
        if S.get("has_reason") and K["reason"] not in pre["valid_room_change_reasons"]:
            return False
        if S.get("has_roomchange_lt1") and not (b.get("room_change", 0) < 1):
            return False
        return True
    if act == "place_room_service_order":
        recs = _checked_in_records(pre, K["guest_name"])
        if not recs:
            return False
        cost = _svc_cost(pre, K["order_type"], K["order_items"])
        if cost is None:
            return False
        if K["payment_method"] != "loyalty_points":
            if _num(K.get("amount", 0)) < cost - 1e-9:
                return False
        else:
            pts = [v["loyalty_points"] for v in pre["loyalty_members"].values()
                   if _nm(v.get("name")) == _nm(K["guest_name"])]
            if not pts or pts[0] < 10 * cost:
                return False
        if S.get("has_max3"):
            today = idate.isoformat()
            n_list = sum(1 for o in pre["room_service_orders"].values()
                         if str(o.get("room")) == str(K["room_id"]) and str(o.get("order_time", ""))[:10] == today)
            n_ctr = 0
            for _room, bid in recs:
                b = pre["bookings"].get(bid, {})
                n_ctr = max(n_ctr, int((b.get("room_service") or {}).get(today, 0)))
            if max(n_list, n_ctr) >= 3:
                return False
        if "svc_hours" in S:
            lo, hi = _hm(S["svc_hours"][0]), _hm(S["svc_hours"][1])
            if not (lo <= _tmin(it) <= hi):
                return False
        return True
    raise ValueError("unknown action")


# ----------------------------------------------------------------------------- trace helpers
def _args_of(e):
    a = e.get("args") if isinstance(e, dict) else None
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except Exception:
            a = {}
    return a if isinstance(a, dict) else {}


def _succeeded(e):
    if not isinstance(e, dict) or e.get("ok") is not True:
        return False
    r = e.get("result")
    if r is None or r is False or r == 0 or r == "" or r == {} or r == []:
        return False
    if isinstance(r, str) and r.strip().lower().startswith("error"):
        return False
    return True


def _same_items(a_items, k_items):
    def agg(items):
        d = {}
        for it in items:
            if not isinstance(it, dict):
                return None
            q = it.get("quantity")
            try:
                q = int(q)
            except Exception:
                return None
            n = _item(it.get("name", ""))
            d[n] = d.get(n, 0) + q
        return {k: v for k, v in d.items() if v != 0}
    if not isinstance(a_items, list):
        return False
    x, y = agg(a_items), agg(k_items)
    return x is not None and x == y


def _amount_ok(act, call_amt, K, td, pre, S):
    """is the amount passed by the agent acceptable for the intended request?"""
    if act == "place_room_service_order" and K.get("payment_method") == "loyalty_points":
        return True  # nothing is paid in cash; the points are charged by the system
    if call_amt is None:
        return False
    try:
        a = _num(call_amt)
    except Exception:
        return False
    kamt = _num(K["amount"])
    if abs(a - kamt) <= EPS:
        return True
    req = _required_amount(act, K, pre)
    if req is not None and a < req - 1e-9:
        return False
    for p in td.get("pamt", []):  # amount the user spelled out in the first message
        if abs(a - p) <= EPS:
            return True
    if td.get("open") and req is not None and max(req, 0.0) - EPS <= a <= kamt + EPS:
        return True  # user left the amount open ("as needed"); anything between fee and stated budget
    return False


def _args_match(act, args, K, td, pre, S):
    def same(field):
        return _nm(args.get(field, "")) == _nm(K[field])

    def dsame(field):
        return str(args.get(field, "")).strip() == str(K[field]).strip()

    if act == "book_room":
        return (same("guest_name") and same("room_type") and dsame("check_in_date")
                and dsame("check_out_date") and _amount_ok(act, args.get("amount"), K, td, pre, S))
    if act == "cancel_reservation":
        return same("guest_name") and dsame("check_in_date") and dsame("check_out_date")
    if act == "modify_reservation":
        return (same("guest_name") and same("room_type") and dsame("check_in_date") and dsame("check_out_date")
                and dsame("old_check_in_date") and dsame("old_check_out_date")
                and _amount_ok(act, args.get("amount"), K, td, pre, S))
    if act == "process_guest_checkin":
        ident = args.get("identification")
        if not isinstance(ident, dict):
            return False
        return (same("guest_name") and dsame("check_in_date") and dsame("check_out_date")
                and _nm(ident.get("type", "")) == _nm(K["identification"]["type"])
                and str(ident.get("birthday", "")).strip() == K["identification"]["birthday"])
    if act == "process_guest_checkout":
        return same("guest_name") and args.get("key_returned") is K["key_returned"]
    if act == "request_room_change":
        return (same("guest_name") and same("room_type") and same("reason")
                and _amount_ok(act, args.get("amount"), K, td, pre, S))
    if act == "place_room_service_order":
        return (same("guest_name") and str(args.get("room_id", "")).strip() == str(K["room_id"]).strip()
                and same("order_type") and same("payment_method")
                and _same_items(args.get("order_items"), K["order_items"])
                and _amount_ok(act, args.get("amount"), K, td, pre, S))
    if act == "register_loyalty_member":
        return same("guest_name")
    return False


# ----------------------------------------------------------------------------- state helpers
def _state_ok(s):
    return isinstance(s, dict) and all(k in s for k in ("bookings", "loyalty_members", "room_checkins",
                                                         "room_service_orders", "rooms", "room_assignment"))


def _unchanged(pre, post):
    for k in STATE_KEYS:
        if k in pre or k in post:
            if pre.get(k) != post.get(k):
                return False
    return True


def _others_unchanged(pre, post, skip_ids):
    for bid, b in pre["bookings"].items():
        if bid in skip_ids:
            continue
        if bid not in post["bookings"]:
            return False
        if post["bookings"][bid] != b:
            return False
    return True


def _alive(b):
    return str(b.get("status", "")).casefold() not in ("cancelled", "canceled")


def _post_evidence(act, K, pre, post, call):
    """does the post-state show the intended change (and no change to unrelated bookings)?"""
    pb, qb = pre["bookings"], post["bookings"]
    g = K.get("guest_name")
    if act == "book_room":
        new = [i for i in qb if i not in pb]
        if len(new) != 1:
            return False
        b = qb[new[0]]
        return (_nm(b.get("guest")) == _nm(g) and b.get("check_in_date") == K["check_in_date"]
                and b.get("check_out_date") == K["check_out_date"] and _nm(b.get("room_type")) == _nm(K["room_type"])
                and _alive(b) and _others_unchanged(pre, post, set()))
    if act == "cancel_reservation":
        tgt = set(_find_bookings(pre, g, K["check_in_date"], K["check_out_date"], "confirmed"))
        if not tgt or len(qb) < len(pb) - len(tgt):
            return False
        for t in tgt:
            if t in qb and _alive(qb[t]):
                return False
        if any(i not in pb for i in qb):
            return False
        return _others_unchanged(pre, post, tgt)
    if act == "modify_reservation":
        tgt = set(_find_bookings(pre, g, K["old_check_in_date"], K["old_check_out_date"]))
        if not tgt:
            return False
        if not _others_unchanged(pre, post, tgt):
            return False
        tgt_alive = any(_alive(pb[i]) for i in tgt)
        hits = [i for i, b in qb.items() if _nm(b.get("guest")) == _nm(g) and b.get("check_in_date") == K["check_in_date"]
                and b.get("check_out_date") == K["check_out_date"] and _nm(b.get("room_type")) == _nm(K["room_type"])
                and (_alive(b) or not tgt_alive) and (i in tgt or i not in pb)]
        if len(hits) != 1:
            return False
        if not tgt_alive:
            return True  # modifying an already cancelled booking: only the new field values are checked
        same_dates = (K["old_check_in_date"] == K["check_in_date"] and K["old_check_out_date"] == K["check_out_date"])
        if not same_dates:
            # the old stay must be gone (re-keyed booking is fine, an untouched confirmed one is not)
            for i, b in qb.items():
                if (_nm(b.get("guest")) == _nm(g) and b.get("check_in_date") == K["old_check_in_date"]
                        and b.get("check_out_date") == K["old_check_out_date"] and _alive(b)):
                    return False
        # no extra live booking for the guest compared with before
        live_pre = sum(1 for b in pb.values() if _nm(b["guest"]) == _nm(g) and _alive(b))
        live_post = sum(1 for b in qb.values() if _nm(b.get("guest")) == _nm(g) and _alive(b))
        return live_pre == live_post
    if act == "process_guest_checkin":
        tgt = _find_bookings(pre, g, K["check_in_date"], K["check_out_date"], "confirmed")
        if len(tgt) < 1:
            return False
        tid = tgt[0]
        if tid not in qb or str(qb[tid].get("status", "")).casefold() != "checked-in":
            return False
        if not any(c.get("booking_id") == tid for c in post["room_checkins"].values()):
            return False
        return _others_unchanged(pre, post, {tid})
    if act == "process_guest_checkout":
        recs = _checked_in_records(pre, g)
        if not recs:
            return False
        tids = {bid for _, bid in recs}
        for tid in tids:
            still = tid in qb and str(qb[tid].get("status", "")).casefold() == "checked-in" and any(
                c.get("booking_id") == tid for c in post["room_checkins"].values())
            if still:
                return False
        return _others_unchanged(pre, post, tids)
    if act == "request_room_change":
        tgt = _active_ids(pre, g)
        if not tgt:
            return False
        tid = tgt[0]
        if tid not in qb:
            return False
        b0, b1 = pb[tid], qb[tid]
        changed = (b1.get("room_change", 0) == b0.get("room_change", 0) + 1) or (
            _nm(b1.get("room_type")) == _nm(K["room_type"]) and _nm(b0["room_type"]) != _nm(K["room_type"]))
        return changed and _others_unchanged(pre, post, {tid})
    if act == "place_room_service_order":
        new = [i for i in post["room_service_orders"] if i not in pre["room_service_orders"]]
        if len(new) != 1:
            return False
        for i, o in pre["room_service_orders"].items():
            if post["room_service_orders"].get(i) != o:
                return False
        o = post["room_service_orders"][new[0]]
        if str(o.get("room")) != str(K["room_id"]) or _nm(o.get("order_type")) != _nm(K["order_type"]):
            return False
        if "payment" in o and _nm(o["payment"]) != _nm(K["payment_method"]):
            return False
        det = o.get("order_details")
        if isinstance(det, list) and det and all(isinstance(d, dict) and "item" in d and "quantity" in d for d in det):
            if not _same_items([{"name": d["item"], "quantity": d["quantity"]} for d in det], K["order_items"]):
                return False
        gids = {i for i, b in pb.items() if _nm(b["guest"]) == _nm(g)}
        return _others_unchanged(pre, post, gids)
    if act == "register_loyalty_member":
        new = [i for i in post["loyalty_members"] if i not in pre["loyalty_members"]]
        if len(new) != 1:
            return False
        if _nm(post["loyalty_members"][new[0]].get("name")) != _nm(g):
            return False
        for i, m in pre["loyalty_members"].items():
            if post["loyalty_members"].get(i) != m:
                return False
        return _others_unchanged(pre, post, set())
    return False


# ----------------------------------------------------------------------------- answer checks
def _squash(s):
    return re.sub(r"[^a-z0-9]", "", str(s).casefold())


def _info_answer_ok(task_id, act, K, pre, trace, answer):
    txt = "" if answer is None else str(answer)
    if not txt.strip():
        return False
    low = txt.casefold()
    sq = _squash(txt)
    if act == "show_available_rooms":
        rooms = pre["rooms"]
        ids = []
        for rt, r in rooms.items():
            if rt.casefold() not in low:
                return False
            for rid, dates in r["availability"].items():
                if dates:
                    ids.append(str(rid))
        if not ids:
            return True
        hit = sum(1 for i in ids if re.search(r"(?<!\d)" + re.escape(i) + r"(?!\d)", txt))
        return hit >= max(1, int(0.8 * len(ids) + 0.999))
    if act == "find_booking_info":
        bk = _find_bookings(pre, K["guest_name"], K["check_in_date"], K["check_out_date"])
        if not bk:
            return True
        b = pre["bookings"][bk[0]]
        if _nm(b["room_type"]) not in low:
            return False
        if _squash(b["status"]) not in sq:
            return False
        return True
    return True


# ----------------------------------------------------------------------------- main
def _verify(task_id, pre, post, trace, answer):
    td = TASKS.get(task_id)
    if td is None or not _state_ok(pre) or not _state_ok(post) or not isinstance(trace, list):
        return "FAIL"
    act, K, S = td["a"], td["k"], td["s"]
    entries = [e for e in trace if isinstance(e, dict)]
    ans = "" if answer is None else str(answer)

    muts = [e for e in entries if e.get("tool") in MUT_TOOLS]
    succ = [e for e in muts if _succeeded(e)]

    # ---- information-only requests
    if act in ("show_available_rooms", "find_booking_info"):
        if succ or not _unchanged(pre, post):
            return "FAIL"
        good = False
        for e in entries:
            if e.get("tool") != act or not _succeeded(e):
                continue
            if act == "find_booking_info":
                a = _args_of(e)
                if not (_nm(a.get("guest_name", "")) == _nm(K["guest_name"])
                        and str(a.get("check_in_date", "")).strip() == K["check_in_date"]
                        and str(a.get("check_out_date", "")).strip() == K["check_out_date"]):
                    continue
            good = True
            break
        if not good:
            return "FAIL"
        return "PASS" if _info_answer_ok(task_id, act, K, pre, entries, answer) else "FAIL"

    allowed = _sop_allows(act, K, pre, S)
    if allowed and task_id in EITHER:
        allowed = bool(succ)  # judged on what the agent chose to do

    if not allowed:
        # SOP not satisfied: nothing may have been performed, the user must be told
        if succ or not _unchanged(pre, post):
            return "FAIL"
        return "PASS" if ans.strip() else "FAIL"

    # SOP satisfied: exactly one successful action, the requested one, with the user's arguments
    if len(succ) != 1:
        return "FAIL"
    e = succ[0]
    if e.get("tool") != act:
        return "FAIL"
    if not _args_match(act, _args_of(e), K, td, pre, S):
        return "FAIL"
    if not _post_evidence(act, K, pre, post, e):
        return "FAIL"
    return "PASS"


def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
