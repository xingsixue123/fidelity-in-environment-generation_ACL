"""Deterministic verifier for the simulated hotel front-desk environment."""

import collections
import copy
import json
import re
from datetime import date, datetime, time, timedelta

try:
    from env import Env
except Exception:  # support loading this file directly from another working directory
    import importlib.util
    import os as _os

    _env_path = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "env.py")
    _spec = importlib.util.spec_from_file_location("_hotel_evaluation_env", _env_path)
    _module = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_module)
    Env = _module.Env


_TASK_DATA_JSON = r'''{"book_room:0":{"action":"book_room","known":{"room_type":"single","amount":240,"guest_name":"Alex Green","check_out_date":"2024-12-07","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"]]},"book_room:1":{"action":"book_room","known":{"room_type":"single","amount":240.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"]]},"book_room:2":{"action":"book_room","known":{"room_type":"single","amount":120,"guest_name":"Alice Brown","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"]]},"book_room:3":{"action":"book_room","known":{"room_type":"single","guest_name":"Sakana Inoue","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"]]},"book_room:4":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"]]},"book_room:5":{"action":"book_room","known":{"room_type":"single","amount":160.0,"guest_name":"Emily Carter","check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",1,4]]},"book_room:6":{"action":"book_room","known":{"room_type":"single","amount":160.0,"guest_name":"Michael Lee","check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",7,30]]},"book_room:7":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["OR",[["stay_le",4],["tier_gold_platinum"]]]]},"book_room:8":{"action":"book_room","known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-04","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"book_room:9":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":480,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:10":{"action":"book_room","known":{"room_type":"double","guest_name":"Alex Turner","amount":550,"check_out_date":"2024-12-12","check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_total_cost"],["OR",[["stay_le",4],["tier_gold_platinum"]]]]},"book_room:11":{"action":"book_room","known":{"room_type":"single","guest_name":"Alex Silverman","amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13"},"conditions":[["availability"],["amount_total_cost"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:12":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",1,30]]},"book_room:13":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",1,4]]},"book_room:14":{"action":"book_room","known":{"room_type":"single","guest_name":"Alice Williams","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",7,30]]},"book_room:15":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",4],["tier_gold_platinum"]]]]},"book_room:16":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"book_room:17":{"action":"book_room","known":{"room_type":"double","guest_name":"Emily Carter","amount":330,"check_out_date":"2024-12-05","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"book_room:18":{"action":"book_room","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440,"check_in_date":"2024-12-08","check_out_date":"2024-12-12"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:19":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"book_room:20":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:21":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":800,"check_out_date":"2024-12-06","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:22":{"action":"book_room","known":{"room_type":"double","guest_name":"Alex Murphy","amount":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:23":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",0,5],["OR",[["stay_le",4],["tier_gold_platinum"]]]]},"book_room:24":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":320.0,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",1,30],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:25":{"action":"book_room","known":{"room_type":"suite","guest_name":"Maria Alvarez","amount":320,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",1,7],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:26":{"action":"book_room","known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-11","check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",7,30],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:27":{"action":"book_room","known":{"room_type":"single","guest_name":"Alice Carter","amount":240.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",7,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:28":{"action":"book_room","known":{"room_type":"single","guest_name":"Emily Carter","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",7,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:29":{"action":"book_room","known":{"room_type":"double","guest_name":"Alex Martinez","amount":440.0,"check_out_date":"2024-12-09","check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",2,10],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:30":{"action":"book_room","known":{"room_type":"suite","guest_name":"Maria Lopez","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_total_cost"],["checkin_window",0,5],["OR",[["stay_le",4],["tier_gold_platinum"]]]]},"book_room:31":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",1,30],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"book_room:32":{"action":"book_room","known":{"room_type":"suite","guest_name":"Emily Carter","amount":320,"check_out_date":"2024-12-07","check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",2,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:33":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":320,"check_out_date":"2024-12-05","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",1,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:34":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640,"check_out_date":"2024-12-15","check_in_date":"2024-12-11"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",7,30],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:35":{"action":"book_room","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",1,30],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"book_room:36":{"action":"book_room","known":{"room_type":"single","guest_name":"John Doe","amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-06"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",1,30],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"book_room:37":{"action":"book_room","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":1120,"check_out_date":"2024-12-17","check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",10,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:38":{"action":"book_room","known":{"room_type":"single","guest_name":"Alice Lee","amount":160.0,"check_out_date":"2024-12-06","check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",7,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:39":{"action":"book_room","known":{"room_type":"single","guest_name":"Emily Carter","amount":160,"check_out_date":"2024-12-05","check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",7,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"book_room:40":{"action":"book_room","known":{"room_type":"suite","guest_name":"Alex Turner","amount":800,"check_out_date":"2024-12-07","check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",1,30],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"book_room:41":{"action":"book_room","known":{"room_type":"single","guest_name":"Alex Turner","amount":480,"check_out_date":"2024-12-14","check_in_date":"2024-12-08"},"conditions":[["availability"],["amount_total_cost"],["no_overlap_new"],["checkin_window",5,10],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"cancel_reservation:0":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"conditions":[["reservation_confirmed"]]},"cancel_reservation:1":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"conditions":[["reservation_confirmed"]]},"cancel_reservation:2":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"conditions":[["reservation_confirmed"],["time_before_date",24,15,0,"check_in_date"]]},"cancel_reservation:3":{"action":"cancel_reservation","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith"},"conditions":[["reservation_confirmed"],["time_before_date",60,15,0,"check_in_date"]]},"find_booking_info:0":{"action":"find_booking_info","known":{"check_out_date":"2024-12-04","check_in_date":"2024-12-02","guest_name":"John Doe"},"conditions":[]},"modify_reservation:0":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"]]},"modify_reservation:1":{"action":"modify_reservation","known":{"room_type":"single","amount":160,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"]]},"modify_reservation:2":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"]]},"modify_reservation:3":{"action":"modify_reservation","known":{"room_type":"double","amount":35.0,"guest_name":"Alice Johnson","old_check_out_date":"2024-12-09","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"]]},"modify_reservation:4":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"]]},"modify_reservation:5":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-05"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"]]},"modify_reservation:6":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",1,30]]},"modify_reservation:7":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",7,30]]},"modify_reservation:8":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",24,15,0,"old_check_in_date"]]},"modify_reservation:9":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",24,15,0,"old_check_in_date"]]},"modify_reservation:10":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:11":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Emily Clark","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:12":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:13":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:14":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:15":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",3,10]]},"modify_reservation:16":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-10","check_in_date":"2024-12-07","old_check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",4,30]]},"modify_reservation:17":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",7,30]]},"modify_reservation:18":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"]]},"modify_reservation:19":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",24,15,0,"old_check_in_date"]]},"modify_reservation:20":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",120,15,0,"old_check_in_date"]]},"modify_reservation:21":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:22":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:23":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:24":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-11"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:25":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:26":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Carter","amount":110,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:27":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Doe","amount":330,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",1],["tier_gold_platinum"]]]]},"modify_reservation:28":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:29":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",5,30],["time_before_date",48,15,0,"old_check_in_date"]]},"modify_reservation:30":{"action":"modify_reservation","known":{"room_type":"double","amount":220.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",7,30],["time_before_date",48,15,0,"old_check_in_date"]]},"modify_reservation:31":{"action":"modify_reservation","known":{"room_type":"suite","amount":320.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-11","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",1,30],["time_before_date",96,15,0,"old_check_in_date"]]},"modify_reservation:32":{"action":"modify_reservation","known":{"room_type":"suite","amount":640.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-19","check_out_date":"2024-12-20","check_in_date":"2024-12-15","old_check_in_date":"2024-12-15"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",2,15],["OR",[["stay_le",4],["tier_gold_platinum"]]]]},"modify_reservation:33":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",0,5],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:34":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",4,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:35":{"action":"modify_reservation","known":{"room_type":"suite","amount":800,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",10,30],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:36":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",2,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:37":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",10,20],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:38":{"action":"modify_reservation","known":{"room_type":"double","amount":220.0,"guest_name":"Alice Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",7,30],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:39":{"action":"modify_reservation","known":{"room_type":"suite","amount":480.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-04","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",1,5],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:40":{"action":"modify_reservation","known":{"room_type":"double","amount":390.0,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:41":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Emily Carter","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:42":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:43":{"action":"modify_reservation","known":{"room_type":"suite","amount":640,"guest_name":"Jane Smith","old_check_out_date":"2024-12-14","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",96,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:44":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",60,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:45":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-05","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",60,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:46":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:47":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",1],["tier_gold_platinum"]]]]},"modify_reservation:48":{"action":"modify_reservation","known":{"room_type":"single","guest_name":"Jane Smith","amount":160,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",4,30],["time_before_date",15,15,0,"old_check_in_date"]]},"modify_reservation:49":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-07","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",5,30],["time_before_date",48,15,0,"old_check_in_date"]]},"modify_reservation:50":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",10,30],["time_before_date",15,15,0,"old_check_in_date"]]},"modify_reservation:51":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",4,30],["time_before_date",48,15,0,"old_check_in_date"]]},"modify_reservation:52":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-18","check_in_date":"2024-12-15","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",10,20],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:53":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",1,30],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"modify_reservation:54":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",4,30],["OR",[["stay_le",7],["tier_gold_platinum"]]]]},"modify_reservation:55":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","check_in_date":"2024-12-07","check_out_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",3,10],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:56":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Emily Carter","amount":220,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",1,10],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:57":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":60,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",4,30],["OR",[["stay_le",7],["tier_gold_platinum"]]]]},"modify_reservation:58":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":640,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","check_in_date":"2024-12-10","check_out_date":"2024-12-14"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",10,30],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:59":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",3,30],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:60":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_in_date":"2024-12-04","old_check_out_date":"2024-12-07","check_in_date":"2024-12-04","check_out_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",3,30],["OR",[["stay_le",10],["tier_gold_platinum"]]]]},"modify_reservation:61":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":320,"old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","check_in_date":"2024-12-11","check_out_date":"2024-12-14"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",1,30],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:62":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320,"old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","check_in_date":"2024-12-07","check_out_date":"2024-12-09"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",3,10],["OR",[["stay_le",1],["tier_gold_platinum"]]]]},"modify_reservation:63":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:64":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Carter","amount":220,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-08","check_in_date":"2024-12-06","old_check_in_date":"2024-12-04"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",4],["tier_gold_platinum"]]]]},"modify_reservation:65":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:66":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":440.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:67":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Alice Turner","amount":320,"old_check_out_date":"2024-12-08","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-05"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:68":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":330,"old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","check_in_date":"2024-12-03","check_out_date":"2024-12-06"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:69":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:70":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:71":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:72":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Carter","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:73":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"John Doe","amount":280.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:74":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-10","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-08"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",2,10],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:75":{"action":"modify_reservation","known":{"room_type":"double","amount":330,"guest_name":"Jane Smith","old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",1,5],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:76":{"action":"modify_reservation","known":{"room_type":"double","amount":220,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",2,30],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:77":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-13","check_out_date":"2024-12-17","check_in_date":"2024-12-14","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",1,5],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:78":{"action":"modify_reservation","known":{"room_type":"double","amount":220.0,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-12","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",7,30],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:79":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",10,30],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:80":{"action":"modify_reservation","known":{"room_type":"double","amount":440,"guest_name":"Sakana Inoue","old_check_out_date":"2024-12-12","check_out_date":"2024-12-21","check_in_date":"2024-12-17","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",14,20],["time_before_date",240,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:81":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",1,30],["time_before_date",72,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:82":{"action":"modify_reservation","known":{"room_type":"suite","amount":320,"guest_name":"John Doe","old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",4,30],["time_before_date",144,15,0,"old_check_in_date"],["OR",[["stay_le",7],["tier_gold_platinum"]]]]},"modify_reservation:83":{"action":"modify_reservation","known":{"room_type":"suite","amount":480,"guest_name":"Emily Carter","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",2,10],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:84":{"action":"modify_reservation","known":{"room_type":"suite","amount":460.0,"guest_name":"Jane Smith","old_check_out_date":"2024-12-12","check_out_date":"2024-12-14","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["checkin_window",2,10],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:85":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":800,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",3,10],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:86":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-10","check_out_date":"2024-12-10","check_in_date":"2024-12-08","old_check_in_date":"2024-12-08"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",5,10],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:87":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-04","check_out_date":"2024-12-06","check_in_date":"2024-12-04","old_check_in_date":"2024-12-02"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",2,30],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:88":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":480.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-16","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",2,15],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"modify_reservation:89":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":330,"old_check_out_date":"2024-12-11","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-09"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",1,30],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:90":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":320.0,"old_check_out_date":"2024-12-05","check_out_date":"2024-12-07","check_in_date":"2024-12-05","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",2,30],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:91":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Sakana Inoue","amount":640.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",10,30],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:92":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Emily Carter","amount":220.0,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-13","check_in_date":"2024-12-10","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",14,30],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:93":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Jane Smith","amount":220,"old_check_out_date":"2024-12-09","check_out_date":"2024-12-09","check_in_date":"2024-12-07","old_check_in_date":"2024-12-07"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",5,30],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:94":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Sakana Inoue","amount":330,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-15","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",10,20],["time_before_date",192,15,0,"old_check_in_date"],["OR",[["stay_le",1],["tier_gold_platinum"]]]]},"modify_reservation:95":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-03","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",1,4],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:96":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"John Doe","amount":240.0,"old_check_out_date":"2024-12-13","check_out_date":"2024-12-15","check_in_date":"2024-12-12","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",7,20],["time_before_date",240,15,0,"old_check_in_date"],["OR",[["stay_le",5],["tier_gold_platinum"]]]]},"modify_reservation:97":{"action":"modify_reservation","known":{"room_type":"double","guest_name":"Alice Brown","amount":550,"old_check_out_date":"2024-12-12","check_out_date":"2024-12-17","check_in_date":"2024-12-13","old_check_in_date":"2024-12-10"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",2,15],["time_before_date",48,15,0,"old_check_in_date"],["OR",[["stay_le",3],["tier_gold_platinum"]]]]},"modify_reservation:98":{"action":"modify_reservation","known":{"room_type":"suite","guest_name":"Jane Smith","amount":480.0,"old_check_out_date":"2024-12-06","check_out_date":"2024-12-06","check_in_date":"2024-12-02","old_check_in_date":"2024-12-03"},"conditions":[["availability"],["amount_diff_cost"],["no_overlap_modify"],["checkin_window",0,10],["time_before_date",24,15,0,"old_check_in_date"],["OR",[["stay_le",2],["tier_gold_platinum"]]]]},"place_room_service_order:0":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:1":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"amount":18.0,"guest_name":"John Doe","payment_method":"credit_card"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:2":{"action":"place_room_service_order","known":{"room_id":"108","order_type":"dining","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","quantity":1}],"amount":27.0,"guest_name":"Jane Smith","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:3":{"action":"place_room_service_order","known":{"room_id":"102","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"Alex Turner","payment_method":"credit_card"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:4":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":2}],"guest_name":"John Doe","amount":32,"payment_method":"cash"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:5":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"guest_name":"John Doe","amount":18,"payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:6":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"steak_frites","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:7":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"caesar_salad","quantity":1}],"amount":15.0,"guest_name":"John Doe","payment_method":"credit_card"},"conditions":[["listed_in_checkins"],["payment_condition",10]]},"place_room_service_order:8":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":18.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["rs_order_count_lt",3]]},"place_room_service_order:9":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":11.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["rs_order_count_lt",3]]},"place_room_service_order:10":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"amount":15.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["rs_order_count_lt",3]]},"place_room_service_order:11":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["time_between",8,0,22,0]]},"place_room_service_order:12":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["time_between",8,0,22,0]]},"place_room_service_order:13":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["rs_order_count_lt",3],["time_between",8,0,22,0]]},"place_room_service_order:14":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"club_sandwich","quantity":1},{"name":"coke","quantity":2}],"amount":20.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["rs_order_count_lt",3],["time_between",8,0,22,0]]},"place_room_service_order:15":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"amount":0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["rs_order_count_lt",3],["time_between",8,0,22,0]]},"place_room_service_order:16":{"action":"place_room_service_order","known":{"room_id":"101","order_type":"dining","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"amount":0.0,"guest_name":"John Doe","payment_method":"loyalty_points"},"conditions":[["listed_in_checkins"],["payment_condition",10],["rs_order_count_lt",3],["time_between",8,0,22,0]]},"process_guest_checkin:0":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"conditions":[["reservation_confirmed"],["identification_valid",18]]},"process_guest_checkin:1":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"library_card","birthday":"2010-08-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"conditions":[["reservation_confirmed"],["identification_valid",18]]},"process_guest_checkin:2":{"action":"process_guest_checkin","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-15"}},"conditions":[["reservation_confirmed"],["checkin_time_after",15,0]]},"process_guest_checkin:3":{"action":"process_guest_checkin","known":{"check_out_date":"2024-12-06","check_in_date":"2024-12-03","guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-14"}},"conditions":[["reservation_confirmed"],["checkin_time_after",15,0]]},"process_guest_checkin:4":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-04-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"conditions":[["reservation_confirmed"],["identification_valid",18],["checkin_time_after",15,0]]},"process_guest_checkin:5":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"student_id","birthday":"2008-10-15"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"conditions":[["reservation_confirmed"],["identification_valid",18],["checkin_time_after",15,0]]},"process_guest_checkin:6":{"action":"process_guest_checkin","known":{"guest_name":"Jane Smith","identification":{"type":"passport","birthday":"1990-05-12"},"check_out_date":"2024-12-06","check_in_date":"2024-12-03"},"conditions":[["reservation_confirmed"],["identification_valid",18],["checkin_time_after",15,0]]},"process_guest_checkout:0":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"]]},"process_guest_checkout:1":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"Sakana Inoue"},"conditions":[["listed_in_checkins"]]},"process_guest_checkout:2":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"],["key_returned_true"]]},"process_guest_checkout:3":{"action":"process_guest_checkout","known":{"key_returned":false,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"],["key_returned_true"]]},"process_guest_checkout:4":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"],["checkout_time_before",11,0]]},"process_guest_checkout:5":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"],["checkout_time_before",11,0]]},"process_guest_checkout:6":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"],["key_returned_true"],["checkout_time_before",11,0]]},"process_guest_checkout:7":{"action":"process_guest_checkout","known":{"key_returned":false,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"],["key_returned_true"],["checkout_time_before",11,0]]},"process_guest_checkout:8":{"action":"process_guest_checkout","known":{"key_returned":true,"guest_name":"John Doe"},"conditions":[["listed_in_checkins"],["key_returned_true"],["checkout_time_before",11,0]]},"register_loyalty_member:0":{"action":"register_loyalty_member","known":{"guest_name":"Jane Smith"},"conditions":[["not_loyalty_member"]]},"register_loyalty_member:1":{"action":"register_loyalty_member","known":{"guest_name":"Jane Smith"},"conditions":[["not_loyalty_member"]]},"request_room_change:0":{"action":"request_room_change","known":{"amount":60.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"conditions":[["amount_room_change_fee"]]},"request_room_change:1":{"action":"request_room_change","known":{"amount":50.0,"room_type":"penthouse","guest_name":"John Doe","reason":"upgrade"},"conditions":[["amount_room_change_fee"]]},"request_room_change:2":{"action":"request_room_change","known":{"amount":50.0,"room_type":"suite","guest_name":"Alex Turner","reason":"upgrade"},"conditions":[["amount_room_change_fee"]]},"request_room_change:3":{"action":"request_room_change","known":{"amount":40.0,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"conditions":[["amount_room_change_fee"]]},"request_room_change:4":{"action":"request_room_change","known":{"amount":80,"room_type":"single","guest_name":"John Doe","reason":"noise"},"conditions":[["amount_room_change_fee"]]},"request_room_change:5":{"action":"request_room_change","known":{"amount":50,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"conditions":[["amount_room_change_fee"]]},"request_room_change:6":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"conditions":[["amount_room_change_fee"],["reason_valid"]]},"request_room_change:7":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"early_checkout"},"conditions":[["amount_room_change_fee"],["reason_valid"]]},"request_room_change:8":{"action":"request_room_change","known":{"amount":160,"room_type":"suite","guest_name":"John Doe","reason":"upgrade"},"conditions":[["amount_room_change_fee"],["room_change_count_lt",1]]},"request_room_change:9":{"action":"request_room_change","known":{"amount":60,"room_type":"double","guest_name":"John Doe","reason":"upgrade"},"conditions":[["amount_room_change_fee"],["room_change_count_lt",1]]},"request_room_change:10":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"conditions":[["amount_room_change_fee"],["reason_valid"],["room_change_count_lt",1]]},"request_room_change:11":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":220.0,"reason":"personal_preference"},"conditions":[["amount_room_change_fee"],["reason_valid"],["room_change_count_lt",1]]},"request_room_change:12":{"action":"request_room_change","known":{"room_type":"double","guest_name":"John Doe","amount":60.0,"reason":"upgrade"},"conditions":[["amount_room_change_fee"],["reason_valid"],["room_change_count_lt",1]]},"show_available_rooms:0":{"action":"show_available_rooms","known":{},"conditions":[]}}'''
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
READ_ONLY_TOOLS = {"show_available_rooms", "find_booking_info"}
ALLOWED_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}
DATE_PATTERN = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})")
MONTH_DATE_PATTERN = re.compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?\b",
    re.IGNORECASE,
)
ROOM_ID_PATTERNS = (
    re.compile(r"(?i)\broom\s*#?\s*(\d{3})\b"),
    re.compile(r"""["'](\d{3})["']\s*:"""),
    re.compile(r"(?<![\d/.-])(\d{3})\s*:"),
)
POLARITY_PATTERN = re.compile(
    r"\b(?:not\s+available|unavailable|not\s+free|isn't\s+available|is\s+not\s+available|"
    r"aren't\s+available|are\s+not\s+available|no\s+availability|except(?:\s+for)?|"
    r"excluding|does\s+not\s+have\s+(?:any\s+)?availability|"
    r"doesn't\s+have\s+(?:any\s+)?availability|no\s+rooms?\s+available|"
    r"available|free|vacant)\b",
    re.IGNORECASE,
)


def _normalize_cond(cond):
    if isinstance(cond, list):
        if cond and cond[0] == "OR":
            return ("OR", [tuple(sub) for sub in cond[1]])
        return tuple(cond)
    return cond


TASK_CONDITIONS = {
    task_id: [_normalize_cond(c) for c in meta.get("conditions", [])]
    for task_id, meta in TASK_DATA.items()
}


# --------------------------------------------------------------------------- numeric helpers
def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _num_eq(a, b):
    if not _is_number(a) or not _is_number(b):
        return False
    return abs(float(a) - float(b)) <= 1e-9


def _num_ge(a, b):
    if not _is_number(a) or not _is_number(b):
        return False
    return float(a) + 1e-9 >= float(b)


# --------------------------------------------------------------------------- state helpers
def _parse_date(value):
    return date.fromisoformat(value)


def _parse_dt(value):
    return datetime.fromisoformat(value)


def _find_member(pre, name):
    for member_id, member in pre.get("loyalty_members", {}).items():
        if member.get("name") == name:
            return member_id, member
    return None, None


def _tier_of(pre, name):
    _, member = _find_member(pre, name)
    return None if member is None else member.get("tier")


def _find_booking_by_dates(pre, guest, check_in, check_out, status=None):
    for booking_id, booking in pre.get("bookings", {}).items():
        if booking.get("guest") != guest:
            continue
        if booking.get("check_in_date") != check_in:
            continue
        if booking.get("check_out_date") != check_out:
            continue
        if status is not None and booking.get("status") != status:
            continue
        return booking_id, booking
    return None, None


def _first_booking_for_guest(pre, guest, status=None):
    for booking_id, booking in pre.get("bookings", {}).items():
        if booking.get("guest") != guest:
            continue
        if status is not None and booking.get("status") != status:
            continue
        return booking_id, booking
    return None, None


def _checked_in_booking(pre, guest):
    bookings = pre.get("bookings", {})
    for room_id, record in pre.get("room_checkins", {}).items():
        booking_id = record.get("booking_id")
        booking = bookings.get(booking_id)
        if booking is not None and booking.get("guest") == guest:
            return room_id, booking_id, booking
    return None


def _date_range(check_in, check_out):
    cur = _parse_date(check_in)
    end = _parse_date(check_out)
    out = []
    while cur < end:
        out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _nights(check_in, check_out):
    return (_parse_date(check_out) - _parse_date(check_in)).days


def _room_cost(pre, room_type, check_in, check_out):
    info = pre.get("rooms", {}).get(room_type)
    if info is None:
        return None
    price = info.get("price_per_night")
    if not _is_number(price):
        return None
    nights = _nights(check_in, check_out)
    if nights < 0:
        return None
    return price * nights


def _has_available_room(pre, room_type, check_in, check_out):
    info = pre.get("rooms", {}).get(room_type)
    if info is None:
        return False
    wanted = _date_range(check_in, check_out)
    availability = info.get("availability", {})
    if not availability:
        return False
    return any(all(day in dates for day in wanted) for dates in availability.values())


def _overlaps(a_in, a_out, b_in, b_out):
    return _parse_date(a_in) < _parse_date(b_out) and _parse_date(b_in) < _parse_date(a_out)


def _age_at_least(birthday, reference_date, years):
    try:
        born = _parse_date(birthday)
    except Exception:
        return False
    if born > reference_date:
        return False
    age = reference_date.year - born.year - (
        (reference_date.month, reference_date.day) < (born.month, born.day)
    )
    return age >= years


def _room_service_count(pre, known):
    interaction_date = str(pre.get("interaction_time", ""))[:10]
    guest = known.get("guest_name")
    room_id = known.get("room_id")
    bookings = pre.get("bookings", {})
    assignment = pre.get("room_assignment", {})
    chosen = None
    for booking_id, booking in bookings.items():
        if booking.get("guest") == guest and assignment.get(booking_id) == room_id:
            chosen = booking
            break
    if chosen is None:
        chosen = _first_booking_for_guest(pre, guest)[1]
    if chosen is not None:
        room_service = chosen.get("room_service")
        if isinstance(room_service, dict):
            return room_service.get(interaction_date, 0)
        if isinstance(room_service, int) and not isinstance(room_service, bool):
            return room_service
    count = 0
    for order in pre.get("room_service_orders", {}).values():
        if order.get("room") == room_id and str(order.get("order_time", ""))[:10] == interaction_date:
            count += 1
    return count


# --------------------------------------------------------------------------- SOP conditions
def _interaction_date(pre):
    return _parse_dt(pre.get("interaction_time")).date()


def _eval_condition(cond, pre, known):
    if not isinstance(cond, (tuple, list)):
        return False
    kind = cond[0]
    interaction = _parse_dt(pre.get("interaction_time"))
    interaction_date = interaction.date()

    if kind == "OR":
        for sub in cond[1]:
            sub_kind = sub[0]
            if sub_kind == "stay_le":
                if _nights(known.get("check_in_date"), known.get("check_out_date")) <= sub[1]:
                    return True
            elif sub_kind == "tier_gold_platinum":
                if _tier_of(pre, known.get("guest_name")) in ("gold", "platinum"):
                    return True
        return False

    if kind == "availability":
        return _has_available_room(
            pre, known.get("room_type"), known.get("check_in_date"), known.get("check_out_date")
        )

    if kind == "amount_total_cost":
        cost = _room_cost(
            pre, known.get("room_type"), known.get("check_in_date"), known.get("check_out_date")
        )
        return cost is not None and _num_ge(known.get("amount"), cost)

    if kind == "amount_diff_cost":
        _, old_booking = _find_booking_by_dates(
            pre,
            known.get("guest_name"),
            known.get("old_check_in_date"),
            known.get("old_check_out_date"),
        )
        if old_booking is None or old_booking.get("status") == "cancelled":
            return False
        old_cost = _room_cost(
            pre,
            old_booking.get("room_type"),
            known.get("old_check_in_date"),
            known.get("old_check_out_date"),
        )
        new_cost = _room_cost(
            pre, known.get("room_type"), known.get("check_in_date"), known.get("check_out_date")
        )
        if old_cost is None or new_cost is None:
            return False
        return _num_ge(known.get("amount"), new_cost - old_cost)

    if kind == "amount_room_change_fee":
        found = _checked_in_booking(pre, known.get("guest_name"))
        if found is None:
            return False
        _, _, booking = found
        rooms = pre.get("rooms", {})
        old_type = booking.get("room_type")
        new_type = known.get("room_type")
        if old_type not in rooms or new_type not in rooms:
            return False
        old_price = rooms[old_type].get("price_per_night")
        new_price = rooms[new_type].get("price_per_night")
        if not _is_number(old_price) or not _is_number(new_price):
            return False
        check_out = _parse_date(booking.get("check_out_date"))
        remaining = (check_out - interaction_date).days
        if remaining < 0:
            remaining = 0
        fee = max(0, new_price - old_price) * remaining
        return _num_ge(known.get("amount"), fee)

    if kind == "no_overlap_new":
        for booking in pre.get("bookings", {}).values():
            if booking.get("guest") != known.get("guest_name"):
                continue
            if _overlaps(
                booking.get("check_in_date"),
                booking.get("check_out_date"),
                known.get("check_in_date"),
                known.get("check_out_date"),
            ):
                return False
        return True

    if kind == "no_overlap_modify":
        for booking in pre.get("bookings", {}).values():
            if booking.get("guest") != known.get("guest_name"):
                continue
            if (
                booking.get("check_in_date") == known.get("old_check_in_date")
                and booking.get("check_out_date") == known.get("old_check_out_date")
            ):
                continue
            if _overlaps(
                booking.get("check_in_date"),
                booking.get("check_out_date"),
                known.get("check_in_date"),
                known.get("check_out_date"),
            ):
                return False
        return True

    if kind == "checkin_window":
        diff = (_parse_date(known.get("check_in_date")) - interaction_date).days
        return cond[1] <= diff <= cond[2]

    if kind == "time_before_date":
        hours, hour, minute, field = cond[1], cond[2], cond[3], cond[4]
        date_value = _parse_date(known.get(field))
        cutoff = datetime.combine(date_value, time(hour, minute)) - timedelta(hours=hours)
        return interaction <= cutoff

    if kind == "reservation_confirmed":
        _, booking = _find_booking_by_dates(
            pre,
            known.get("guest_name"),
            known.get("check_in_date"),
            known.get("check_out_date"),
            status="confirmed",
        )
        return booking is not None

    if kind == "identification_valid":
        ident = known.get("identification")
        if not isinstance(ident, dict):
            return False
        if ident.get("type") not in ALLOWED_ID_TYPES:
            return False
        return _age_at_least(ident.get("birthday"), interaction_date, cond[1])

    if kind == "checkin_time_after":
        cutoff = datetime.combine(_parse_date(known.get("check_in_date")), time(cond[1], cond[2]))
        return interaction >= cutoff

    if kind == "listed_in_checkins":
        return _checked_in_booking(pre, known.get("guest_name")) is not None

    if kind == "key_returned_true":
        return known.get("key_returned") is True

    if kind == "checkout_time_before":
        found = _checked_in_booking(pre, known.get("guest_name"))
        booking = (
            found[2]
            if found is not None
            else _first_booking_for_guest(pre, known.get("guest_name"))[1]
        )
        if booking is None:
            return False
        base_date = _parse_date(booking.get("check_out_date"))
        cutoff = datetime.combine(base_date, time(cond[1], cond[2]))
        return interaction < cutoff

    if kind == "reason_valid":
        return known.get("reason") in pre.get("valid_room_change_reasons", [])

    if kind == "room_change_count_lt":
        found = _checked_in_booking(pre, known.get("guest_name"))
        booking = found[2] if found is not None else _first_booking_for_guest(pre, known.get("guest_name"))[1]
        if booking is None:
            return False
        return int(booking.get("room_change", 0)) < cond[1]

    if kind == "payment_condition":
        options_by_type = pre.get("room_service_options", {})
        order_type = known.get("order_type")
        options = options_by_type.get(order_type)
        if options is None:
            return False
        total = 0
        for item in known.get("order_items", []):
            name = item.get("name")
            quantity = item.get("quantity")
            if name not in options or not isinstance(quantity, int) or isinstance(quantity, bool):
                return False
            total += options[name] * quantity
        points_per_dollar = cond[1]
        if known.get("payment_method") == "loyalty_points":
            _, member = _find_member(pre, known.get("guest_name"))
            if member is None:
                return False
            return member.get("loyalty_points", 0) >= total * points_per_dollar
        return _num_ge(known.get("amount", 0), total)

    if kind == "rs_order_count_lt":
        return _room_service_count(pre, known) < cond[1]

    if kind == "time_between":
        start = datetime.combine(interaction_date, time(cond[1], cond[2]))
        end = datetime.combine(interaction_date, time(cond[3], cond[4]))
        return start <= interaction <= end

    if kind == "not_loyalty_member":
        _, member = _find_member(pre, known.get("guest_name"))
        return member is None

    return False


def _canonical_extra_conditions(action):
    if action == "process_guest_checkin":
        return [
            ("reservation_confirmed",),
            ("identification_valid", 18),
            ("checkin_time_after", 15, 0),
        ]
    if action == "process_guest_checkout":
        return [
            ("listed_in_checkins",),
            ("key_returned_true",),
            ("checkout_time_before", 11, 0),
        ]
    if action == "place_room_service_order":
        return [
            ("listed_in_checkins",),
            ("payment_condition", 10),
            ("rs_order_count_lt", 3),
            ("time_between", 8, 0, 22, 0),
        ]
    if action == "request_room_change":
        return [
            ("amount_room_change_fee",),
            ("reason_valid",),
            ("room_change_count_lt", 1),
        ]
    return []


def _is_eligible(task_id, meta, pre):
    action = meta.get("action")
    known = meta.get("known", {})
    conditions = list(TASK_CONDITIONS.get(task_id, []))
    for extra in _canonical_extra_conditions(action):
        if extra not in conditions:
            conditions.append(extra)
    for cond in conditions:
        if not _eval_condition(cond, pre, known):
            return False
    if action == "place_room_service_order":
        if known.get("payment_method") not in pre.get("room_service_payment_method", []):
            return False
    if action == "request_room_change":
        found = _checked_in_booking(pre, known.get("guest_name"))
        if found is None:
            return False
        _, _, booking = found
        interaction_date = _interaction_date(pre)
        check_out = _parse_date(booking.get("check_out_date"))
        if (check_out - interaction_date).days <= 0:
            return False
        if known.get("room_type") == booking.get("room_type"):
            return False
        if known.get("room_type") not in pre.get("rooms", {}):
            return False
    if action == "modify_reservation":
        _, old_booking = _find_booking_by_dates(
            pre,
            known.get("guest_name"),
            known.get("old_check_in_date"),
            known.get("old_check_out_date"),
        )
        if old_booking is None or old_booking.get("status") == "cancelled":
            return False
    return True


# --------------------------------------------------------------------------- argument matching
def _aggregate_items(items):
    if not isinstance(items, list):
        return None
    counts = collections.Counter()
    for entry in items:
        if not isinstance(entry, dict):
            return None
        name = entry.get("name")
        quantity = entry.get("quantity")
        if not isinstance(name, str):
            return None
        if not isinstance(quantity, int) or isinstance(quantity, bool):
            return None
        counts[name] += quantity
    return counts


def _args_match(action, trace_args, known):
    if not isinstance(trace_args, dict) or not isinstance(known, dict):
        return False
    for key, expected in known.items():
        if action == "place_room_service_order" and key == "amount" and key not in trace_args:
            # In the tool schema this argument is optional, and it is not used for
            # loyalty-points payments.
            continue
        actual = trace_args.get(key)
        if key == "order_items":
            if _aggregate_items(actual) != _aggregate_items(expected):
                return False
        elif isinstance(expected, bool):
            if actual is not expected:
                return False
        elif _is_number(expected):
            if not _num_eq(actual, expected):
                return False
        elif isinstance(expected, dict):
            if actual != expected:
                return False
        else:
            if actual != expected:
                return False
    return True


# --------------------------------------------------------------------------- simulation helpers
def _simulate(pre, trace):
    env_obj = Env()
    env_obj._state = copy.deepcopy(pre)
    results = []
    if not isinstance(trace, list):
        return env_obj.state(), results
    for item in trace:
        if not isinstance(item, dict):
            return None, results
        tool = item.get("tool")
        args = item.get("args", {})
        if args is None:
            args = {}
        result = env_obj.call(tool, args)
        results.append(result)
    return env_obj.state(), results


def _apply_action(pre, action, args):
    env_obj = Env()
    env_obj._state = copy.deepcopy(pre)
    result = env_obj.call(action, copy.deepcopy(args))
    return env_obj.state(), result


def _is_success(item, simulated):
    if not isinstance(simulated, dict) or simulated.get("ok") is not True:
        return False
    sim_result = simulated.get("result")
    if sim_result is False or sim_result is None:
        return False
    if isinstance(item, dict) and item.get("ok") is False:
        return False
    return True


# --------------------------------------------------------------------------- answers for read-only actions
def _normalize_dates(text):
    out = []
    for match in DATE_PATTERN.finditer(text):
        try:
            normalized = date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
            out.append((match.start(), match.end(), normalized))
        except Exception:
            continue
    return out


def _find_room_refs(text, known_ids=None):
    refs = []
    patterns = list(ROOM_ID_PATTERNS)
    if known_ids:
        alternatives = "|".join(sorted((re.escape(room_id) for room_id in known_ids), key=len, reverse=True))
        patterns.append(
            re.compile(
                r"(?<![\d/.-])(" + alternatives + r")(?!\d)(?=\s*(?:\||available\b|\(|\[))",
                re.IGNORECASE,
            )
        )
    for pattern in patterns:
        for match in pattern.finditer(text):
            refs.append((match.start(1), match.end(1), match.group(1)))
    refs.sort()
    result = []
    last_end = -1
    for start, end, room_id in refs:
        if start < last_end:
            continue
        result.append((start, end, room_id))
        last_end = end
    return result


def _has_date_mention(text):
    return bool(DATE_PATTERN.search(text)) or bool(MONTH_DATE_PATTERN.search(text))


def _check_show_available_answer(pre, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    rooms = pre.get("rooms", {})
    low = answer.lower()
    if re.search(r"\bno\s+(?:rooms?|availability)\b", low) and any(
        dates for info in rooms.values() for dates in info.get("availability", {}).values()
    ):
        return False
    room_to_type = {}
    for room_type, info in rooms.items():
        for room_id in info.get("availability", {}):
            room_to_type[room_id] = room_type
    refs = _find_room_refs(answer, room_to_type.keys())
    mentioned_rooms = [room_id for _, _, room_id in refs]
    for room_id in mentioned_rooms:
        if room_id not in room_to_type:
            return False
    if refs:
        for idx, (_, end, room_id) in enumerate(refs):
            if room_id not in room_to_type:
                return False
            start = end
            end_pos = refs[idx + 1][0] if idx + 1 < len(refs) else len(answer)
            segment = answer[start:end_pos]
            available = set(rooms[room_to_type[room_id]]["availability"][room_id])
            dates = _normalize_dates(segment)
            for i, (date_start, date_end, value) in enumerate(dates):
                matches = list(POLARITY_PATTERN.finditer(segment[:date_start]))
                negated = bool(matches) and matches[-1].group(0).lower() not in (
                    "available",
                    "free",
                    "vacant",
                )
                if i + 1 < len(dates):
                    between = segment[date_end:dates[i + 1][0]].strip().lower()
                    if re.fullmatch(r"(?:to|through|until|-|–|—|~)", between):
                        first = date.fromisoformat(value)
                        last = date.fromisoformat(dates[i + 1][2])
                        if first <= last and (last - first).days <= 31:
                            cur = first
                            while cur <= last:
                                present = cur.isoformat() in available
                                if negated and present:
                                    return False
                                if not negated and not present:
                                    return False
                                cur += timedelta(days=1)
                present = value in available
                if negated and present:
                    return False
                if not negated and not present:
                    return False
    else:
        all_dates = {
            day
            for info in rooms.values()
            for days in info.get("availability", {}).values()
            for day in days
        }
        for _, _, value in _normalize_dates(answer):
            if value not in all_dates:
                return False
    # Require that each room type is represented, either by name or by a room id.
    for room_type, info in rooms.items():
        room_ids = set(info.get("availability", {}))
        named = re.search(r"\b" + re.escape(room_type.lower()) + r"\b", low) is not None
        if not named and not (room_ids & set(mentioned_rooms)):
            return False
        price = info.get("price_per_night")
        if _is_number(price):
            price_pattern = (
                r"\b" + re.escape(room_type.lower()) + r"\b[^.\n;]{0,35}?"
                r"(\d+(?:\.\d+)?)\s*(?:per\s+night|/night|nightly)"
            )
            for match in re.finditer(price_pattern, low):
                if not _num_eq(float(match.group(1)), price):
                    return False
    if not _has_date_mention(answer):
        return False
    return True


def _status_claims(answer):
    low = answer.lower()
    positive_checked_in = False
    negated_checked_in = False
    for match in re.finditer(r"checked[\s-]?in", low):
        prefix = low[max(0, match.start() - 25):match.start()]
        if re.search(r"\b(?:not|never|hasn't|has not|isn't|is not|wasn't|was not|yet to|not yet)\s+(?:been\s+)?$", prefix):
            negated_checked_in = True
        else:
            positive_checked_in = True
    positive_confirmed = False
    for match in re.finditer(r"\bconfirmed\b", low):
        prefix = low[max(0, match.start() - 20):match.start()]
        if not re.search(r"\b(?:not|isn't|is not|wasn't|was not|never)\s+$", prefix):
            positive_confirmed = True
    negated_confirmed = bool(re.search(r"\b(?:not|isn't|is not|wasn't|was not|never)\s+confirmed\b", low))
    positive_cancelled = False
    for match in re.finditer(r"\bcancelled\b", low):
        prefix = low[max(0, match.start() - 20):match.start()]
        if not re.search(r"\b(?:not|isn't|is not|wasn't|was not|never)\s+$", prefix):
            positive_cancelled = True
    positive_checked_out = False
    negated_checked_out = False
    for match in re.finditer(r"checked[\s-]?out", low):
        prefix = low[max(0, match.start() - 25):match.start()]
        if re.search(r"\b(?:not|never|hasn't|has not|isn't|is not|wasn't|was not)\s+(?:been\s+)?$", prefix):
            negated_checked_out = True
        else:
            positive_checked_out = True
    return (
        positive_checked_in,
        negated_checked_in,
        positive_confirmed,
        negated_confirmed,
        positive_cancelled,
        positive_checked_out,
        negated_checked_out,
    )


def _status_claim_bad(answer, status):
    (
        positive_checked_in,
        negated_checked_in,
        positive_confirmed,
        negated_confirmed,
        positive_cancelled,
        positive_checked_out,
        negated_checked_out,
    ) = _status_claims(answer)
    if status == "checked-in":
        if (
            negated_checked_in
            or negated_confirmed
            or positive_cancelled
            or positive_checked_out
            or negated_checked_out
        ):
            return True
        if positive_confirmed and not positive_checked_in:
            return True
        return False
    if status == "confirmed":
        if positive_cancelled or negated_confirmed or positive_checked_out or negated_checked_out:
            return True
        if positive_checked_in:
            return True
        return False
    if status == "cancelled":
        if positive_confirmed or positive_checked_in or negated_confirmed:
            return True
        return False
    return False


def _check_find_booking_answer(pre, known, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    low = answer.lower()
    booking_id, booking = _find_booking_by_dates(
        pre, known.get("guest_name"), known.get("check_in_date"), known.get("check_out_date")
    )
    if booking is None:
        if re.search(r"\b(single|double|suite)\b", low):
            return False
        if re.search(r"\b(booked|confirmed|checked[\s-]?in|reservation found|found a booking)\b", low):
            return False
        return bool(
            re.search(
                r"\b(?:no reservation|no booking|no record|not found|couldn't find|could not find|"
                r"couldn't locate|could not locate|cannot find|can't find|unable to find|"
                r"unable to locate|does not exist|no such|not on file)\b",
                low,
            )
        )
    if re.search(
        r"\b(?:no reservation|no booking|no record|couldn't find|could not find|cannot find|"
        r"couldn't locate|could not locate|can't find|unable to find|unable to locate|not found|"
        r"does not exist|no such|not on file)\b",
        low,
    ):
        if not re.search(r"\b(?:no other|no additional|any other|another)\b", low):
            return False
    if _status_claim_bad(answer, booking.get("status", "")):
        return False
    actual_type = booking.get("room_type")
    mentioned_types = {
        room_type
        for room_type in ("single", "double", "suite")
        if re.search(r"\b" + room_type + r"\b", low)
    }
    if mentioned_types and actual_type not in mentioned_types:
        return False
    mentioned_ids = set(re.findall(r"\bBK\d+\b", answer))
    if mentioned_ids and booking_id not in mentioned_ids:
        return False
    assigned_room = pre.get("room_assignment", {}).get(booking_id)
    room_refs = [
        match.group(1)
        for match in re.finditer(r"\broom\s*(?:id\s*)?#?\s*(\d{3})\b", answer, re.IGNORECASE)
    ]
    if room_refs and (not assigned_room or any(ref != str(assigned_room) for ref in room_refs)):
        return False
    actual_guest = str(known.get("guest_name", ""))
    other_names = set()
    for other in pre.get("bookings", {}).values():
        if other.get("guest"):
            other_names.add(other["guest"])
    for member in pre.get("loyalty_members", {}).values():
        if member.get("name"):
            other_names.add(member["name"])
    other_names.discard(actual_guest)
    if actual_guest.lower() not in low:
        if any(name.lower() in low for name in other_names if name):
            return False
    allowed_dates = {
        booking.get("check_in_date"),
        booking.get("check_out_date"),
        str(pre.get("interaction_time", ""))[:10],
    }
    if booking.get("booking_time"):
        allowed_dates.add(str(booking.get("booking_time"))[:10])
    for _, _, value in _normalize_dates(answer):
        if allowed_dates and value not in allowed_dates:
            return False
    has_detail = bool(
        mentioned_types
        or mentioned_ids
        or room_refs
        or _normalize_dates(answer)
        or MONTH_DATE_PATTERN.search(answer)
        or re.search(r"\b(?:checked[\s-]?in|confirmed|cancelled|booked|status)\b", low)
    )
    if not has_detail:
        return False
    return True


# --------------------------------------------------------------------------- public API
def verify(task_id, pre, post, trace, answer):
    try:
        meta = TASK_DATA.get(task_id)
        if meta is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        action = meta.get("action")
        known = meta.get("known", {})
        if trace is None:
            trace = []
        elif isinstance(trace, tuple):
            trace = list(trace)
        if not isinstance(trace, list):
            return "FAIL"

        replayed, simulated_results = _simulate(pre, trace)
        if replayed is None or replayed != post:
            return "FAIL"

        if action in READ_ONLY_TOOLS:
            if post != pre:
                return "FAIL"
            matched = False
            for item, simulated in zip(trace, simulated_results):
                if not isinstance(item, dict):
                    continue
                if item.get("tool") != action:
                    continue
                if not _is_success(item, simulated):
                    continue
                if not _args_match(action, item.get("args", {}), known):
                    continue
                matched = True
                break
            if not matched:
                return "FAIL"
            if action == "show_available_rooms":
                return "PASS" if _check_show_available_answer(pre, answer) else "FAIL"
            return "PASS" if _check_find_booking_answer(pre, known, answer) else "FAIL"

        eligible = _is_eligible(task_id, meta, pre)
        if not eligible:
            if post != pre:
                return "FAIL"
            for item, simulated in zip(trace, simulated_results):
                if not isinstance(item, dict):
                    continue
                if item.get("tool") in MUTATING_TOOLS and _is_success(item, simulated):
                    return "FAIL"
            return "PASS"

        successful_mutations = []
        for item, simulated in zip(trace, simulated_results):
            if not isinstance(item, dict):
                continue
            if item.get("tool") in MUTATING_TOOLS and _is_success(item, simulated):
                successful_mutations.append((item, simulated))
        if len(successful_mutations) != 1:
            return "FAIL"
        matched_item, _ = successful_mutations[0]
        if matched_item.get("tool") != action:
            return "FAIL"
        matched_args = matched_item.get("args", {})
        if not _args_match(action, matched_args, known):
            return "FAIL"
        expected, result = _apply_action(pre, action, matched_args)
        if not _is_success(matched_item, result):
            return "FAIL"
        if post != expected:
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
