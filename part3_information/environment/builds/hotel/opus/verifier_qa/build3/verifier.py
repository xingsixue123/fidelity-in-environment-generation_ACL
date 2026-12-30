"""Grader for the hotel front-desk environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The expected outcome is derived from the task's own SOP (parsed from its
assistant_instructions and embedded below) evaluated on `pre` with the user's
known information, plus the environment owner's rules (see DECISIONS.md).
Write tasks: decide performed / not performed; performed -> at least one
successful target call, every successful target call carries the user's
state-invisible values, and post equals the exact expected post-state (only
fresh IDs and the choice among eligible rooms are free).  Not performed -> no
successful target call and post == pre.  Lookup tasks: post == pre and the
final reply is graded.  Never raises; standard library only; no file access.
"""
import copy
import datetime as _dt
import json
import math
import re

# <TASKS_JSON>
_TASKS_JSON = (
    '{"book_room:0":{"action":"book_room","known":{"amount":240,"check_in_date":"2024-12-04","check_out_d'
    'ate":"2024-12-07","guest_name":"Alex Green","room_type":"single"},"sop":[["avail"],["amount_book"]]}'
    ',"book_room:1":{"action":"book_room","known":{"amount":240.0,"check_in_date":"2024-12-04","check_out'
    '_date":"2024-12-06","guest_name":"Michael Lee","room_type":"single"},"sop":[["avail"],["amount_book"'
    ']]},"book_room:10":{"action":"book_room","known":{"amount":550,"check_in_date":"2024-12-07","check_o'
    'ut_date":"2024-12-12","guest_name":"Alex Turner","room_type":"double"},"sop":[["avail"],["amount_boo'
    'k"],["any",[["nights_max",4],["tier_gold_plat"]]]]},"book_room:11":{"action":"book_room","known":{"a'
    'mount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-13","guest_name":"Alex Silverman",'
    '"room_type":"single"},"sop":[["avail"],["amount_book"],["any",[["nights_max",5],["tier_gold_plat"]]]'
    ']},"book_room:12":{"action":"book_room","known":{"amount":320.0,"check_in_date":"2024-12-03","check_'
    'out_date":"2024-12-05","guest_name":"Sakana Inoue","room_type":"suite"},"sop":[["avail"],["amount_bo'
    'ok"],["no_overlap"],["window",1,30]]},"book_room:13":{"action":"book_room","known":{"amount":160.0,"'
    'check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","room_type":"singl'
    'e"},"sop":[["avail"],["amount_book"],["no_overlap"],["window",1,4]]},"book_room:14":{"action":"book_'
    'room","known":{"amount":160,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":'
    '"Alice Williams","room_type":"single"},"sop":[["avail"],["amount_book"],["no_overlap"],["window",7,3'
    '0]]},"book_room:15":{"action":"book_room","known":{"amount":800,"check_in_date":"2024-12-02","check_'
    'out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"sop":[["avail"],["amount_bo'
    'ok"],["no_overlap"],["any",[["nights_max",4],["tier_gold_plat"]]]]},"book_room:16":{"action":"book_r'
    'oom","known":{"amount":320.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name"'
    ':"Emily Carter","room_type":"suite"},"sop":[["avail"],["amount_book"],["no_overlap"],["any",[["night'
    's_max",10],["tier_gold_plat"]]]]},"book_room:17":{"action":"book_room","known":{"amount":330,"check_'
    'in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emily Carter","room_type":"double"'
    '},"sop":[["avail"],["amount_book"],["no_overlap"],["any",[["nights_max",10],["tier_gold_plat"]]]]},"'
    'book_room:18":{"action":"book_room","known":{"amount":440,"check_in_date":"2024-12-08","check_out_da'
    'te":"2024-12-12","guest_name":"Sakana Inoue","room_type":"double"},"sop":[["avail"],["amount_book"],'
    '["no_overlap"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"book_room:19":{"action":"book_room",'
    '"known":{"amount":320,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alex '
    'Turner","room_type":"suite"},"sop":[["avail"],["amount_book"],["no_overlap"],["any",[["nights_max",1'
    '0],["tier_gold_plat"]]]]},"book_room:2":{"action":"book_room","known":{"amount":120,"check_in_date":'
    '"2024-12-04","check_out_date":"2024-12-06","guest_name":"Alice Brown","room_type":"single"},"sop":[['
    '"avail"],["amount_book"]]},"book_room:20":{"action":"book_room","known":{"amount":160,"check_in_date'
    '":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"single"},"sop":[["'
    'avail"],["amount_book"],["no_overlap"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"book_room:21'
    '":{"action":"book_room","known":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12'
    '-06","guest_name":"Emily Carter","room_type":"suite"},"sop":[["avail"],["amount_book"],["no_overlap"'
    '],["any",[["nights_max",3],["tier_gold_plat"]]]]},"book_room:22":{"action":"book_room","known":{"amo'
    'unt":440,"check_in_date":"2024-12-07","check_out_date":"2024-12-11","guest_name":"Alex Murphy","room'
    '_type":"double"},"sop":[["avail"],["amount_book"],["no_overlap"],["any",[["nights_max",3],["tier_gol'
    'd_plat"]]]]},"book_room:23":{"action":"book_room","known":{"amount":800,"check_in_date":"2024-12-02"'
    ',"check_out_date":"2024-12-07","guest_name":"Sakana Inoue","room_type":"suite"},"sop":[["avail"],["a'
    'mount_book"],["window",0,5],["any",[["nights_max",4],["tier_gold_plat"]]]]},"book_room:24":{"action"'
    ':"book_room","known":{"amount":320.0,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","gue'
    'st_name":"Alex Turner","room_type":"suite"},"sop":[["avail"],["amount_book"],["window",1,30],["any",'
    '[["nights_max",3],["tier_gold_plat"]]]]},"book_room:25":{"action":"book_room","known":{"amount":320,'
    '"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Maria Alvarez","room_type":'
    '"suite"},"sop":[["avail"],["amount_book"],["window",1,7],["any",[["nights_max",5],["tier_gold_plat"]'
    ']]]},"book_room:26":{"action":"book_room","known":{"amount":800,"check_in_date":"2024-12-07","check_'
    'out_date":"2024-12-11","guest_name":"Maria Lopez","room_type":"suite"},"sop":[["avail"],["amount_boo'
    'k"],["window",7,30],["any",[["nights_max",3],["tier_gold_plat"]]]]},"book_room:27":{"action":"book_r'
    'oom","known":{"amount":240.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name"'
    ':"Alice Carter","room_type":"single"},"sop":[["avail"],["amount_book"],["window",7,30],["any",[["nig'
    'hts_max",5],["tier_gold_plat"]]]]},"book_room:28":{"action":"book_room","known":{"amount":160.0,"che'
    'ck_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"sing'
    'le"},"sop":[["avail"],["amount_book"],["window",7,30],["any",[["nights_max",5],["tier_gold_plat"]]]]'
    '},"book_room:29":{"action":"book_room","known":{"amount":440.0,"check_in_date":"2024-12-05","check_o'
    'ut_date":"2024-12-09","guest_name":"Alex Martinez","room_type":"double"},"sop":[["avail"],["amount_b'
    'ook"],["window",2,10],["any",[["nights_max",3],["tier_gold_plat"]]]]},"book_room:3":{"action":"book_'
    'room","known":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":'
    '"Sakana Inoue","room_type":"single"},"sop":[["avail"],["amount_book"],["no_overlap"]]},"book_room:30'
    '":{"action":"book_room","known":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12'
    '-07","guest_name":"Maria Lopez","room_type":"suite"},"sop":[["avail"],["amount_book"],["window",0,5]'
    ',["any",[["nights_max",4],["tier_gold_plat"]]]]},"book_room:31":{"action":"book_room","known":{"amou'
    'nt":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Sakana Inoue","room'
    '_type":"suite"},"sop":[["avail"],["amount_book"],["no_overlap"],["window",1,30],["any",[["nights_max'
    '",2],["tier_gold_plat"]]]]},"book_room:32":{"action":"book_room","known":{"amount":320,"check_in_dat'
    'e":"2024-12-05","check_out_date":"2024-12-07","guest_name":"Emily Carter","room_type":"suite"},"sop"'
    ':[["avail"],["amount_book"],["no_overlap"],["window",2,30],["any",[["nights_max",5],["tier_gold_plat'
    '"]]]]},"book_room:33":{"action":"book_room","known":{"amount":320,"check_in_date":"2024-12-03","chec'
    'k_out_date":"2024-12-05","guest_name":"Alex Turner","room_type":"suite"},"sop":[["avail"],["amount_b'
    'ook"],["no_overlap"],["window",1,30],["any",[["nights_max",5],["tier_gold_plat"]]]]},"book_room:34":'
    '{"action":"book_room","known":{"amount":640,"check_in_date":"2024-12-11","check_out_date":"2024-12-1'
    '5","guest_name":"Sakana Inoue","room_type":"suite"},"sop":[["avail"],["amount_book"],["no_overlap"],'
    '["window",7,30],["any",[["nights_max",3],["tier_gold_plat"]]]]},"book_room:35":{"action":"book_room"'
    ',"known":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane'
    ' Smith","room_type":"double"},"sop":[["avail"],["amount_book"],["no_overlap"],["window",1,30],["any"'
    ',[["nights_max",10],["tier_gold_plat"]]]]},"book_room:36":{"action":"book_room","known":{"amount":16'
    '0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","room_type":"si'
    'ngle"},"sop":[["avail"],["amount_book"],["no_overlap"],["window",1,30],["any",[["nights_max",10],["t'
    'ier_gold_plat"]]]]},"book_room:37":{"action":"book_room","known":{"amount":1120,"check_in_date":"202'
    '4-12-10","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","room_type":"suite"},"sop":[["ava'
    'il"],["amount_book"],["no_overlap"],["window",10,30],["any",[["nights_max",5],["tier_gold_plat"]]]]}'
    ',"book_room:38":{"action":"book_room","known":{"amount":160.0,"check_in_date":"2024-12-05","check_ou'
    't_date":"2024-12-06","guest_name":"Alice Lee","room_type":"single"},"sop":[["avail"],["amount_book"]'
    ',["no_overlap"],["window",7,30],["any",[["nights_max",5],["tier_gold_plat"]]]]},"book_room:39":{"act'
    'ion":"book_room","known":{"amount":160,"check_in_date":"2024-12-04","check_out_date":"2024-12-05","g'
    'uest_name":"Emily Carter","room_type":"single"},"sop":[["avail"],["amount_book"],["no_overlap"],["wi'
    'ndow",7,30],["any",[["nights_max",5],["tier_gold_plat"]]]]},"book_room:4":{"action":"book_room","kno'
    'wn":{"amount":160,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe"'
    ',"room_type":"single"},"sop":[["avail"],["amount_book"],["no_overlap"]]},"book_room:40":{"action":"b'
    'ook_room","known":{"amount":800,"check_in_date":"2024-12-03","check_out_date":"2024-12-07","guest_na'
    'me":"Alex Turner","room_type":"suite"},"sop":[["avail"],["amount_book"],["no_overlap"],["window",1,3'
    '0],["any",[["nights_max",3],["tier_gold_plat"]]]]},"book_room:41":{"action":"book_room","known":{"am'
    'ount":480,"check_in_date":"2024-12-08","check_out_date":"2024-12-14","guest_name":"Alex Turner","roo'
    'm_type":"single"},"sop":[["avail"],["amount_book"],["no_overlap"],["window",5,10],["any",[["nights_m'
    'ax",5],["tier_gold_plat"]]]]},"book_room:5":{"action":"book_room","known":{"amount":160.0,"check_in_'
    'date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"Emily Carter","room_type":"single"},"'
    'sop":[["avail"],["amount_book"],["window",1,4]]},"book_room:6":{"action":"book_room","known":{"amoun'
    't":160.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-06","guest_name":"Michael Lee","room'
    '_type":"single"},"sop":[["avail"],["amount_book"],["window",7,30]]},"book_room:7":{"action":"book_ro'
    'om","known":{"amount":800,"check_in_date":"2024-12-02","check_out_date":"2024-12-07","guest_name":"S'
    'akana Inoue","room_type":"suite"},"sop":[["avail"],["amount_book"],["any",[["nights_max",4],["tier_g'
    'old_plat"]]]]},"book_room:8":{"action":"book_room","known":{"amount":160.0,"check_in_date":"2024-12-'
    '02","check_out_date":"2024-12-04","guest_name":"Emily Carter","room_type":"single"},"sop":[["avail"]'
    ',["amount_book"],["any",[["nights_max",10],["tier_gold_plat"]]]]},"book_room:9":{"action":"book_room'
    '","known":{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Emi'
    'ly Carter","room_type":"suite"},"sop":[["avail"],["amount_book"],["any",[["nights_max",5],["tier_gol'
    'd_plat"]]]]},"cancel_reservation:0":{"action":"cancel_reservation","known":{"check_in_date":"2024-12'
    '-03","check_out_date":"2024-12-06","guest_name":"Jane Smith"},"sop":[["confirmed_res"]]},"cancel_res'
    'ervation:1":{"action":"cancel_reservation","known":{"check_in_date":"2024-12-03","check_out_date":"2'
    '024-12-06","guest_name":"Jane Smith"},"sop":[["confirmed_res"]]},"cancel_reservation:2":{"action":"c'
    'ancel_reservation","known":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":'
    '"Jane Smith"},"sop":[["confirmed_res"],["lead",24,"check_in_date"]]},"cancel_reservation:3":{"action'
    '":"cancel_reservation","known":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_na'
    'me":"Jane Smith"},"sop":[["confirmed_res"],["lead",60,"check_in_date"]]},"find_booking_info:0":{"act'
    'ion":"find_booking_info","known":{"check_in_date":"2024-12-02","check_out_date":"2024-12-04","guest_'
    'name":"John Doe"},"sop":[]},"modify_reservation:0":{"action":"modify_reservation","known":{"amount":'
    '320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_'
    'in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amou'
    'nt_modify"]]},"modify_reservation:1":{"action":"modify_reservation","known":{"amount":160,"check_in_'
    'date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_date":"2024'
    '-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"sop":[["avail"],["amount_modify"]]}'
    ',"modify_reservation:10":{"action":"modify_reservation","known":{"amount":480,"check_in_date":"2024-'
    '12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","o'
    'ld_check_out_date":"2024-12-13","room_type":"suite"},"sop":[["avail"],["amount_modify"],["any",[["ni'
    'ghts_max",3],["tier_gold_plat"]]]]},"modify_reservation:11":{"action":"modify_reservation","known":{'
    '"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Emily Clark","'
    'old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"sop":[["ava'
    'il"],["amount_modify"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:12":{"act'
    'ion":"modify_reservation","known":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-'
    '12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09",'
    '"room_type":"double"},"sop":[["avail"],["amount_modify"],["any",[["nights_max",5],["tier_gold_plat"]'
    ']]]},"modify_reservation:13":{"action":"modify_reservation","known":{"amount":480,"check_in_date":"2'
    '024-12-07","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-03",'
    '"old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modify"],["any",[["'
    'nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:14":{"action":"modify_reservation","known"'
    ':{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith",'
    '"old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"sop":[["av'
    'ail"],["amount_modify"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:15":{"ac'
    'tion":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-06","check_out_date":"2024'
    '-12-08","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06"'
    ',"room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",3,10]]},"modi'
    'fy_reservation:16":{"action":"modify_reservation","known":{"amount":330,"check_in_date":"2024-12-07"'
    ',"check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-12-05","old_check'
    '_out_date":"2024-12-08","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"]'
    ',["window",4,30]]},"modify_reservation:17":{"action":"modify_reservation","known":{"amount":480,"che'
    'ck_in_date":"2024-12-05","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date"'
    ':"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modif'
    'y"],["no_overlap_excl"],["window",7,30]]},"modify_reservation:18":{"action":"modify_reservation","kn'
    'own":{"amount":220.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John D'
    'oe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"double"},"sop":['
    '["avail"],["amount_modify"],["no_overlap_excl"],["lead",48,"old_check_in_date"]]},"modify_reservatio'
    'n:19":{"action":"modify_reservation","known":{"amount":330,"check_in_date":"2024-12-03","check_out_d'
    'ate":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-02","old_check_out_date":"2'
    '024-12-04","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["lead",24,"'
    'old_check_in_date"]]},"modify_reservation:2":{"action":"modify_reservation","known":{"amount":480.0,'
    '"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_in_d'
    'ate":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_m'
    'odify"]]},"modify_reservation:20":{"action":"modify_reservation","known":{"amount":320,"check_in_dat'
    'e":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024-12-0'
    '2","old_check_out_date":"2024-12-04","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_ov'
    'erlap_excl"],["lead",120,"old_check_in_date"]]},"modify_reservation:21":{"action":"modify_reservatio'
    'n","known":{"amount":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"'
    'Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double'
    '"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["any",[["nights_max",2],["tier_gold_plat"'
    ']]]]},"modify_reservation:22":{"action":"modify_reservation","known":{"amount":480,"check_in_date":"'
    '2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03"'
    ',"old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_over'
    'lap_excl"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:23":{"action":"modify'
    '_reservation","known":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","gues'
    't_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":'
    '"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["any",[["nights_max",5],["tier_gold'
    '_plat"]]]]},"modify_reservation:24":{"action":"modify_reservation","known":{"amount":330,"check_in_d'
    'ate":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_date":"202'
    '4-12-11","old_check_out_date":"2024-12-13","room_type":"double"},"sop":[["avail"],["amount_modify"],'
    '["no_overlap_excl"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:25":{"action'
    '":"modify_reservation","known":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-1'
    '2-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","'
    'room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["any",[["nights_max",5],'
    '["tier_gold_plat"]]]]},"modify_reservation:26":{"action":"modify_reservation","known":{"amount":110,'
    '"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"Alice Carter","old_check_in'
    '_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amoun'
    't_modify"],["no_overlap_excl"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:2'
    '7":{"action":"modify_reservation","known":{"amount":330,"check_in_date":"2024-12-08","check_out_date'
    '":"2024-12-10","guest_name":"Jane Doe","old_check_in_date":"2024-12-04","old_check_out_date":"2024-1'
    '2-06","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["any",[["nights_'
    'max",1],["tier_gold_plat"]]]]},"modify_reservation:28":{"action":"modify_reservation","known":{"amou'
    'nt":280.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"John Doe","old_ch'
    'eck_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],['
    '"amount_modify"],["no_overlap_excl"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_reserva'
    'tion:29":{"action":"modify_reservation","known":{"amount":220,"check_in_date":"2024-12-10","check_ou'
    't_date":"2024-12-12","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"'
    '2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["window",5,30],["lead",48,"old'
    '_check_in_date"]]},"modify_reservation:3":{"action":"modify_reservation","known":{"amount":35.0,"che'
    'ck_in_date":"2024-12-07","check_out_date":"2024-12-10","guest_name":"Alice Johnson","old_check_in_da'
    'te":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"double"},"sop":[["avail"],["amount_m'
    'odify"]]},"modify_reservation:30":{"action":"modify_reservation","known":{"amount":220.0,"check_in_d'
    'ate":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith","old_check_in_date":"2024-'
    '12-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["'
    'window",7,30],["lead",48,"old_check_in_date"]]},"modify_reservation:31":{"action":"modify_reservatio'
    'n","known":{"amount":320.0,"check_in_date":"2024-12-11","check_out_date":"2024-12-13","guest_name":"'
    'Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},'
    '"sop":[["avail"],["amount_modify"],["window",1,30],["lead",96,"old_check_in_date"]]},"modify_reserva'
    'tion:32":{"action":"modify_reservation","known":{"amount":640.0,"check_in_date":"2024-12-15","check_'
    'out_date":"2024-12-20","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-15","old_check_out_d'
    'ate":"2024-12-19","room_type":"suite"},"sop":[["avail"],["amount_modify"],["window",2,15],["any",[["'
    'nights_max",4],["tier_gold_plat"]]]]},"modify_reservation:33":{"action":"modify_reservation","known"'
    ':{"amount":480,"check_in_date":"2024-12-02","check_out_date":"2024-12-05","guest_name":"Jane Smith",'
    '"old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["ava'
    'il"],["amount_modify"],["window",0,5],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reserv'
    'ation:34":{"action":"modify_reservation","known":{"amount":220,"check_in_date":"2024-12-07","check_o'
    'ut_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":'
    '"2024-12-09","room_type":"double"},"sop":[["avail"],["amount_modify"],["window",4,30],["any",[["nigh'
    'ts_max",5],["tier_gold_plat"]]]]},"modify_reservation:35":{"action":"modify_reservation","known":{"a'
    'mount":800,"check_in_date":"2024-12-10","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","o'
    'ld_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"sop":[["avail'
    '"],["amount_modify"],["window",10,30],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reserv'
    'ation:36":{"action":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-07","check_o'
    'ut_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date'
    '":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modify"],["window",2,30],["any",[["nig'
    'hts_max",5],["tier_gold_plat"]]]]},"modify_reservation:37":{"action":"modify_reservation","known":{"'
    'amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"John Doe","old_'
    'check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"]'
    ',["amount_modify"],["window",10,20],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservat'
    'ion:38":{"action":"modify_reservation","known":{"amount":220.0,"check_in_date":"2024-12-10","check_o'
    'ut_date":"2024-12-13","guest_name":"Alice Carter","old_check_in_date":"2024-12-10","old_check_out_da'
    'te":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["window",7,30],["any",[["'
    'nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:39":{"action":"modify_reservation","known"'
    ':{"amount":480.0,"check_in_date":"2024-12-04","check_out_date":"2024-12-09","guest_name":"Jane Smith'
    '","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["a'
    'vail"],["amount_modify"],["window",1,5],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_rese'
    'rvation:4":{"action":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-03","check_'
    'out_date":"2024-12-05","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date"'
    ':"2024-12-04","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"]]},"modify_'
    'reservation:40":{"action":"modify_reservation","known":{"amount":390.0,"check_in_date":"2024-12-10",'
    '"check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_chec'
    'k_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["lead",48,"old_ch'
    'eck_in_date"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:41":{"action":"mod'
    'ify_reservation","known":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","g'
    'uest_name":"Emily Carter","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_t'
    'ype":"double"},"sop":[["avail"],["amount_modify"],["lead",48,"old_check_in_date"],["any",[["nights_m'
    'ax",5],["tier_gold_plat"]]]]},"modify_reservation:42":{"action":"modify_reservation","known":{"amoun'
    't":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_che'
    'ck_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"double"},"sop":[["avail"],["'
    'amount_modify"],["lead",24,"old_check_in_date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"mod'
    'ify_reservation:43":{"action":"modify_reservation","known":{"amount":640,"check_in_date":"2024-12-10'
    '","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_chec'
    'k_out_date":"2024-12-14","room_type":"suite"},"sop":[["avail"],["amount_modify"],["lead",96,"old_che'
    'ck_in_date"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:44":{"action":"modi'
    'fy_reservation","known":{"amount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","gu'
    'est_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type'
    '":"suite"},"sop":[["avail"],["amount_modify"],["lead",60,"old_check_in_date"],["any",[["nights_max",'
    '3],["tier_gold_plat"]]]]},"modify_reservation:45":{"action":"modify_reservation","known":{"amount":3'
    '20,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"Jane Smith","old_check_i'
    'n_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amoun'
    't_modify"],["lead",60,"old_check_in_date"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_r'
    'eservation:46":{"action":"modify_reservation","known":{"amount":330,"check_in_date":"2024-12-10","ch'
    'eck_out_date":"2024-12-13","guest_name":"Emily Carter","old_check_in_date":"2024-12-10","old_check_o'
    'ut_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["lead",48,"old_check'
    '_in_date"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:47":{"action":"modify'
    '_reservation","known":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","gues'
    't_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"d'
    'ouble"},"sop":[["avail"],["amount_modify"],["lead",48,"old_check_in_date"],["any",[["nights_max",1],'
    '["tier_gold_plat"]]]]},"modify_reservation:48":{"action":"modify_reservation","known":{"amount":160,'
    '"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_d'
    'ate":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"single"},"sop":[["avail"],["amount_'
    'modify"],["no_overlap_excl"],["window",4,30],["lead",15,"old_check_in_date"]]},"modify_reservation:4'
    '9":{"action":"modify_reservation","known":{"amount":330,"check_in_date":"2024-12-10","check_out_date'
    '":"2024-12-13","guest_name":"Jane Smith","old_check_in_date":"2024-12-04","old_check_out_date":"2024'
    '-12-07","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",5,30]'
    ',["lead",48,"old_check_in_date"]]},"modify_reservation:5":{"action":"modify_reservation","known":{"a'
    'mount":320,"check_in_date":"2024-12-03","check_out_date":"2024-12-05","guest_name":"John Doe","old_c'
    'heck_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"sop":[["avail"],['
    '"amount_modify"],["no_overlap_excl"]]},"modify_reservation:50":{"action":"modify_reservation","known'
    '":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-08","guest_name":"Jane Smith"'
    ',"old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["av'
    'ail"],["amount_modify"],["no_overlap_excl"],["window",10,30],["lead",15,"old_check_in_date"]]},"modi'
    'fy_reservation:51":{"action":"modify_reservation","known":{"amount":480,"check_in_date":"2024-12-07"'
    ',"check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check'
    '_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],'
    '["window",4,30],["lead",48,"old_check_in_date"]]},"modify_reservation:52":{"action":"modify_reservat'
    'ion","known":{"amount":330,"check_in_date":"2024-12-15","check_out_date":"2024-12-18","guest_name":"'
    'Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"double'
    '"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",10,20],["any",[["nights_max",2],'
    '["tier_gold_plat"]]]]},"modify_reservation:53":{"action":"modify_reservation","known":{"amount":480,'
    '"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_d'
    'ate":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_m'
    'odify"],["no_overlap_excl"],["window",1,30],["any",[["nights_max",10],["tier_gold_plat"]]]]},"modify'
    '_reservation:54":{"action":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-07","'
    'check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out'
    '_date":"2024-12-09","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["wi'
    'ndow",4,30],["any",[["nights_max",7],["tier_gold_plat"]]]]},"modify_reservation:55":{"action":"modif'
    'y_reservation","known":{"amount":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-10","gue'
    'st_name":"Sakana Inoue","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-10","room_typ'
    'e":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",3,10],["any",[["nights_'
    'max",2],["tier_gold_plat"]]]]},"modify_reservation:56":{"action":"modify_reservation","known":{"amou'
    'nt":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_'
    'check_in_date":"2024-12-05","old_check_out_date":"2024-12-08","room_type":"double"},"sop":[["avail"]'
    ',["amount_modify"],["no_overlap_excl"],["window",1,10],["any",[["nights_max",5],["tier_gold_plat"]]]'
    ']},"modify_reservation:57":{"action":"modify_reservation","known":{"amount":60,"check_in_date":"2024'
    '-12-07","check_out_date":"2024-12-09","guest_name":"John Doe","old_check_in_date":"2024-12-02","old_'
    'check_out_date":"2024-12-04","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_e'
    'xcl"],["window",4,30],["any",[["nights_max",7],["tier_gold_plat"]]]]},"modify_reservation:58":{"acti'
    'on":"modify_reservation","known":{"amount":640,"check_in_date":"2024-12-10","check_out_date":"2024-1'
    '2-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-14","'
    'room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",10,30],["any",['
    '["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:59":{"action":"modify_reservation","know'
    'n":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Jane Smith'
    '","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"sop":[["a'
    'vail"],["amount_modify"],["no_overlap_excl"],["window",3,30],["any",[["nights_max",5],["tier_gold_pl'
    'at"]]]]},"modify_reservation:6":{"action":"modify_reservation","known":{"amount":480,"check_in_date"'
    ':"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-0'
    '3","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modify"],["windo'
    'w",1,30]]},"modify_reservation:60":{"action":"modify_reservation","known":{"amount":330,"check_in_da'
    'te":"2024-12-04","check_out_date":"2024-12-07","guest_name":"Jane Smith","old_check_in_date":"2024-1'
    '2-04","old_check_out_date":"2024-12-07","room_type":"double"},"sop":[["avail"],["amount_modify"],["n'
    'o_overlap_excl"],["window",3,30],["any",[["nights_max",10],["tier_gold_plat"]]]]},"modify_reservatio'
    'n:61":{"action":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-11","check_out_d'
    'ate":"2024-12-14","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"2'
    '024-12-12","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",1,3'
    '0],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:62":{"action":"modify_reserva'
    'tion","known":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":'
    '"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"suite"},"'
    'sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",3,10],["any",[["nights_max",1],["tie'
    'r_gold_plat"]]]]},"modify_reservation:63":{"action":"modify_reservation","known":{"amount":280.0,"ch'
    'eck_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana Inoue","old_check_in_da'
    'te":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_m'
    'odify"],["no_overlap_excl"],["lead",48,"old_check_in_date"],["any",[["nights_max",2],["tier_gold_pla'
    't"]]]]},"modify_reservation:64":{"action":"modify_reservation","known":{"amount":220,"check_in_date"'
    ':"2024-12-06","check_out_date":"2024-12-08","guest_name":"Alice Carter","old_check_in_date":"2024-12'
    '-04","old_check_out_date":"2024-12-06","room_type":"double"},"sop":[["avail"],["amount_modify"],["no'
    '_overlap_excl"],["lead",24,"old_check_in_date"],["any",[["nights_max",4],["tier_gold_plat"]]]]},"mod'
    'ify_reservation:65":{"action":"modify_reservation","known":{"amount":480,"check_in_date":"2024-12-03'
    '","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_chec'
    'k_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"]'
    ',["lead",24,"old_check_in_date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation'
    ':66":{"action":"modify_reservation","known":{"amount":440.0,"check_in_date":"2024-12-10","check_out_'
    'date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date"'
    ':"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["lead",4'
    '8,"old_check_in_date"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:67":{"act'
    'ion":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-10","check_out_date":"2024-'
    '12-12","guest_name":"Alice Turner","old_check_in_date":"2024-12-05","old_check_out_date":"2024-12-08'
    '","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["lead",48,"old_check_'
    'in_date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:68":{"action":"modify_'
    'reservation","known":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest'
    '_name":"John Doe","old_check_in_date":"2024-12-02","old_check_out_date":"2024-12-04","room_type":"do'
    'uble"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["lead",24,"old_check_in_date"],["any"'
    ',[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:69":{"action":"modify_reservation","kn'
    'own":{"amount":330,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Sakana I'
    'noue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop"'
    ':[["avail"],["amount_modify"],["no_overlap_excl"],["lead",48,"old_check_in_date"],["any",[["nights_m'
    'ax",2],["tier_gold_plat"]]]]},"modify_reservation:7":{"action":"modify_reservation","known":{"amount'
    '":480,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name":"Jane Smith","old_chec'
    'k_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["am'
    'ount_modify"],["window",7,30]]},"modify_reservation:70":{"action":"modify_reservation","known":{"amo'
    'unt":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_c'
    'heck_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],['
    '"amount_modify"],["no_overlap_excl"],["lead",24,"old_check_in_date"],["any",[["nights_max",3],["tier'
    '_gold_plat"]]]]},"modify_reservation:71":{"action":"modify_reservation","known":{"amount":480,"check'
    '_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date":"'
    '2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modify"'
    '],["no_overlap_excl"],["lead",48,"old_check_in_date"],["any",[["nights_max",3],["tier_gold_plat"]]]]'
    '},"modify_reservation:72":{"action":"modify_reservation","known":{"amount":280.0,"check_in_date":"20'
    '24-12-10","check_out_date":"2024-12-14","guest_name":"Alice Carter","old_check_in_date":"2024-12-10"'
    ',"old_check_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_ove'
    'rlap_excl"],["lead",48,"old_check_in_date"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_'
    'reservation:73":{"action":"modify_reservation","known":{"amount":280.0,"check_in_date":"2024-12-10",'
    '"check_out_date":"2024-12-14","guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_ou'
    't_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["'
    'lead",48,"old_check_in_date"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:74'
    '":{"action":"modify_reservation","known":{"amount":220,"check_in_date":"2024-12-10","check_out_date"'
    ':"2024-12-13","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-08","old_check_out_date":"202'
    '4-12-10","room_type":"double"},"sop":[["avail"],["amount_modify"],["window",2,10],["lead",48,"old_ch'
    'eck_in_date"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"modify_reservation:75":{"action":"mod'
    'ify_reservation","known":{"amount":330,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","g'
    'uest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_typ'
    'e":"double"},"sop":[["avail"],["amount_modify"],["window",1,5],["lead",24,"old_check_in_date"],["any'
    '",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:76":{"action":"modify_reservation","k'
    'nown":{"amount":220,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Sm'
    'ith","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop":'
    '[["avail"],["amount_modify"],["window",2,30],["lead",24,"old_check_in_date"],["any",[["nights_max",5'
    '],["tier_gold_plat"]]]]},"modify_reservation:77":{"action":"modify_reservation","known":{"amount":48'
    '0,"check_in_date":"2024-12-14","check_out_date":"2024-12-17","guest_name":"Sakana Inoue","old_check_'
    'in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type":"suite"},"sop":[["avail"],["amou'
    'nt_modify"],["window",1,5],["lead",48,"old_check_in_date"],["any",[["nights_max",2],["tier_gold_plat'
    '"]]]]},"modify_reservation:78":{"action":"modify_reservation","known":{"amount":220.0,"check_in_date'
    '":"2024-12-10","check_out_date":"2024-12-12","guest_name":"Emily Carter","old_check_in_date":"2024-1'
    '2-10","old_check_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["w'
    'indow",7,30],["lead",24,"old_check_in_date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify'
    '_reservation:79":{"action":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-07","'
    'check_out_date":"2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-07","old_check_o'
    'ut_date":"2024-12-09","room_type":"suite"},"sop":[["avail"],["amount_modify"],["window",10,30],["lea'
    'd",48,"old_check_in_date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:8":{"'
    'action":"modify_reservation","known":{"amount":480.0,"check_in_date":"2024-12-06","check_out_date":"'
    '2024-12-09","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12'
    '-06","room_type":"suite"},"sop":[["avail"],["amount_modify"],["lead",24,"old_check_in_date"]]},"modi'
    'fy_reservation:80":{"action":"modify_reservation","known":{"amount":440,"check_in_date":"2024-12-17"'
    ',"check_out_date":"2024-12-21","guest_name":"Sakana Inoue","old_check_in_date":"2024-12-10","old_che'
    'ck_out_date":"2024-12-12","room_type":"double"},"sop":[["avail"],["amount_modify"],["window",14,20],'
    '["lead",240,"old_check_in_date"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation'
    ':81":{"action":"modify_reservation","known":{"amount":320,"check_in_date":"2024-12-13","check_out_da'
    'te":"2024-12-15","guest_name":"Jane Smith","old_check_in_date":"2024-12-10","old_check_out_date":"20'
    '24-12-12","room_type":"suite"},"sop":[["avail"],["amount_modify"],["window",1,30],["lead",72,"old_ch'
    'eck_in_date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:82":{"action":"mod'
    'ify_reservation","known":{"amount":320,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","g'
    'uest_name":"John Doe","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type"'
    ':"suite"},"sop":[["avail"],["amount_modify"],["window",4,30],["lead",144,"old_check_in_date"],["any"'
    ',[["nights_max",7],["tier_gold_plat"]]]]},"modify_reservation:83":{"action":"modify_reservation","kn'
    'own":{"amount":480,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Emily Ca'
    'rter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"sop":'
    '[["avail"],["amount_modify"],["window",2,10],["lead",48,"old_check_in_date"],["any",[["nights_max",2'
    '],["tier_gold_plat"]]]]},"modify_reservation:84":{"action":"modify_reservation","known":{"amount":46'
    '0.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-14","guest_name":"Jane Smith","old_check_'
    'in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"sop":[["avail"],["amou'
    'nt_modify"],["window",2,10],["lead",48,"old_check_in_date"],["any",[["nights_max",2],["tier_gold_pla'
    't"]]]]},"modify_reservation:85":{"action":"modify_reservation","known":{"amount":800,"check_in_date"'
    ':"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana Inoue","old_check_in_date":"2024-12'
    '-10","old_check_out_date":"2024-12-12","room_type":"suite"},"sop":[["avail"],["amount_modify"],["no_'
    'overlap_excl"],["window",3,10],["lead",48,"old_check_in_date"],["any",[["nights_max",3],["tier_gold_'
    'plat"]]]]},"modify_reservation:86":{"action":"modify_reservation","known":{"amount":220,"check_in_da'
    'te":"2024-12-08","check_out_date":"2024-12-10","guest_name":"Jane Smith","old_check_in_date":"2024-1'
    '2-08","old_check_out_date":"2024-12-10","room_type":"double"},"sop":[["avail"],["amount_modify"],["n'
    'o_overlap_excl"],["window",5,10],["lead",48,"old_check_in_date"],["any",[["nights_max",5],["tier_gol'
    'd_plat"]]]]},"modify_reservation:87":{"action":"modify_reservation","known":{"amount":320.0,"check_i'
    'n_date":"2024-12-04","check_out_date":"2024-12-06","guest_name":"John Doe","old_check_in_date":"2024'
    '-12-02","old_check_out_date":"2024-12-04","room_type":"suite"},"sop":[["avail"],["amount_modify"],["'
    'no_overlap_excl"],["window",2,30],["lead",24,"old_check_in_date"],["any",[["nights_max",5],["tier_go'
    'ld_plat"]]]]},"modify_reservation:88":{"action":"modify_reservation","known":{"amount":480.0,"check_'
    'in_date":"2024-12-13","check_out_date":"2024-12-16","guest_name":"Sakana Inoue","old_check_in_date":'
    '"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"sop":[["avail"],["amount_modify'
    '"],["no_overlap_excl"],["window",2,15],["lead",48,"old_check_in_date"],["any",[["nights_max",2],["ti'
    'er_gold_plat"]]]]},"modify_reservation:89":{"action":"modify_reservation","known":{"amount":330,"che'
    'ck_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Jane Smith","old_check_in_date"'
    ':"2024-12-09","old_check_out_date":"2024-12-11","room_type":"double"},"sop":[["avail"],["amount_modi'
    'fy"],["no_overlap_excl"],["window",1,30],["lead",24,"old_check_in_date"],["any",[["nights_max",5],["'
    'tier_gold_plat"]]]]},"modify_reservation:9":{"action":"modify_reservation","known":{"amount":480,"ch'
    'eck_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","old_check_in_date'
    '":"2024-12-03","old_check_out_date":"2024-12-06","room_type":"suite"},"sop":[["avail"],["amount_modi'
    'fy"],["lead",24,"old_check_in_date"]]},"modify_reservation:90":{"action":"modify_reservation","known'
    '":{"amount":320.0,"check_in_date":"2024-12-05","check_out_date":"2024-12-07","guest_name":"John Doe"'
    ',"old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-05","room_type":"suite"},"sop":[["av'
    'ail"],["amount_modify"],["no_overlap_excl"],["window",2,30],["lead",48,"old_check_in_date"],["any",['
    '["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:91":{"action":"modify_reservation","know'
    'n":{"amount":640.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-15","guest_name":"Sakana I'
    'noue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"suite"},"sop":'
    '[["avail"],["amount_modify"],["no_overlap_excl"],["window",10,30],["lead",48,"old_check_in_date"],["'
    'any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:92":{"action":"modify_reservation"'
    ',"known":{"amount":220.0,"check_in_date":"2024-12-10","check_out_date":"2024-12-13","guest_name":"Em'
    'ily Carter","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"double"}'
    ',"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",14,30],["lead",24,"old_check_in_da'
    'te"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:93":{"action":"modify_reser'
    'vation","known":{"amount":220,"check_in_date":"2024-12-07","check_out_date":"2024-12-09","guest_name'
    '":"Jane Smith","old_check_in_date":"2024-12-07","old_check_out_date":"2024-12-09","room_type":"doubl'
    'e"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",5,30],["lead",24,"old_check_in_'
    'date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:94":{"action":"modify_res'
    'ervation","known":{"amount":330,"check_in_date":"2024-12-13","check_out_date":"2024-12-15","guest_na'
    'me":"Sakana Inoue","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_type":"d'
    'ouble"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",10,20],["lead",192,"old_che'
    'ck_in_date"],["any",[["nights_max",1],["tier_gold_plat"]]]]},"modify_reservation:95":{"action":"modi'
    'fy_reservation","known":{"amount":480,"check_in_date":"2024-12-03","check_out_date":"2024-12-06","gu'
    'est_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","room_type'
    '":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",1,4],["lead",24,"old_che'
    'ck_in_date"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:96":{"action":"modi'
    'fy_reservation","known":{"amount":240.0,"check_in_date":"2024-12-12","check_out_date":"2024-12-15","'
    'guest_name":"John Doe","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-13","room_type'
    '":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",7,20],["lead",240,"old_c'
    'heck_in_date"],["any",[["nights_max",5],["tier_gold_plat"]]]]},"modify_reservation:97":{"action":"mo'
    'dify_reservation","known":{"amount":550,"check_in_date":"2024-12-13","check_out_date":"2024-12-17","'
    'guest_name":"Alice Brown","old_check_in_date":"2024-12-10","old_check_out_date":"2024-12-12","room_t'
    'ype":"double"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",2,15],["lead",48,"ol'
    'd_check_in_date"],["any",[["nights_max",3],["tier_gold_plat"]]]]},"modify_reservation:98":{"action":'
    '"modify_reservation","known":{"amount":480.0,"check_in_date":"2024-12-02","check_out_date":"2024-12-'
    '06","guest_name":"Jane Smith","old_check_in_date":"2024-12-03","old_check_out_date":"2024-12-06","ro'
    'om_type":"suite"},"sop":[["avail"],["amount_modify"],["no_overlap_excl"],["window",0,10],["lead",24,'
    '"old_check_in_date"],["any",[["nights_max",2],["tier_gold_plat"]]]]},"place_room_service_order:0":{"'
    'action":"place_room_service_order","known":{"amount":0.0,"guest_name":"John Doe","order_items":[{"na'
    'me":"caesar_salad","quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_meth'
    'od":"loyalty_points","room_id":"101"},"sop":[["checked_in"],["rs_payment",10]]},"place_room_service_'
    'order:1":{"action":"place_room_service_order","known":{"amount":18.0,"guest_name":"John Doe","order_'
    'items":[{"name":"caesar_salad","quantity":1},{"name":"coffee","quantity":2}],"order_type":"dining","'
    'payment_method":"credit_card","room_id":"101"},"sop":[["checked_in"],["rs_payment",10]]},"place_room'
    '_service_order:10":{"action":"place_room_service_order","known":{"amount":15.0,"guest_name":"John Do'
    'e","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":2}],"order_type":"d'
    'ining","payment_method":"loyalty_points","room_id":"101"},"sop":[["checked_in"],["rs_payment",10],["'
    'rs_limit",3]]},"place_room_service_order:11":{"action":"place_room_service_order","known":{"amount":'
    '0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quan'
    'tity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"},"sop":[["checked_'
    'in"],["rs_payment",10],["rs_window","8:00","22:00"]]},"place_room_service_order:12":{"action":"place'
    '_room_service_order","known":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"cheesecake"'
    ',"quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_point'
    's","room_id":"101"},"sop":[["checked_in"],["rs_payment",10],["rs_window","8:00","22:00"]]},"place_ro'
    'om_service_order:13":{"action":"place_room_service_order","known":{"amount":0,"guest_name":"John Doe'
    '","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type":"di'
    'ning","payment_method":"loyalty_points","room_id":"101"},"sop":[["checked_in"],["rs_payment",10],["r'
    's_limit",3],["rs_window","8:00","22:00"]]},"place_room_service_order:14":{"action":"place_room_servi'
    'ce_order","known":{"amount":20.0,"guest_name":"John Doe","order_items":[{"name":"club_sandwich","qua'
    'ntity":1},{"name":"coke","quantity":2}],"order_type":"dining","payment_method":"loyalty_points","roo'
    'm_id":"101"},"sop":[["checked_in"],["rs_payment",10],["rs_limit",3],["rs_window","8:00","22:00"]]},"'
    'place_room_service_order:15":{"action":"place_room_service_order","known":{"amount":0,"guest_name":"'
    'John Doe","order_items":[{"name":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_t'
    'ype":"dining","payment_method":"loyalty_points","room_id":"101"},"sop":[["checked_in"],["rs_payment"'
    ',10],["rs_limit",3],["rs_window","8:00","22:00"]]},"place_room_service_order:16":{"action":"place_ro'
    'om_service_order","known":{"amount":0.0,"guest_name":"John Doe","order_items":[{"name":"cheesecake",'
    '"quantity":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points'
    '","room_id":"101"},"sop":[["checked_in"],["rs_payment",10],["rs_limit",3],["rs_window","08:00","22:0'
    '0"]]},"place_room_service_order:2":{"action":"place_room_service_order","known":{"amount":27.0,"gues'
    't_name":"Jane Smith","order_items":[{"name":"grilled_salmon","quantity":1},{"name":"cheesecake","qua'
    'ntity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"108"},"sop":[["checked'
    '_in"],["rs_payment",10]]},"place_room_service_order:3":{"action":"place_room_service_order","known":'
    '{"amount":18.0,"guest_name":"Alex Turner","order_items":[{"name":"cheesecake","quantity":2},{"name":'
    '"coffee","quantity":1}],"order_type":"dining","payment_method":"credit_card","room_id":"102"},"sop":'
    '[["checked_in"],["rs_payment",10]]},"place_room_service_order:4":{"action":"place_room_service_order'
    '","known":{"amount":32,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantity":1},{'
    '"name":"coffee","quantity":2}],"order_type":"dining","payment_method":"cash","room_id":"101"},"sop":'
    '[["checked_in"],["rs_payment",10]]},"place_room_service_order:5":{"action":"place_room_service_order'
    '","known":{"amount":18,"guest_name":"John Doe","order_items":[{"name":"cheesecake","quantity":2},{"n'
    'ame":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_id":"101"'
    '},"sop":[["checked_in"],["rs_payment",10]]},"place_room_service_order:6":{"action":"place_room_servi'
    'ce_order","known":{"amount":0,"guest_name":"John Doe","order_items":[{"name":"steak_frites","quantit'
    'y":1},{"name":"coffee","quantity":1}],"order_type":"dining","payment_method":"loyalty_points","room_'
    'id":"101"},"sop":[["checked_in"],["rs_payment",10]]},"place_room_service_order:7":{"action":"place_r'
    'oom_service_order","known":{"amount":15.0,"guest_name":"John Doe","order_items":[{"name":"club_sandw'
    'ich","quantity":1},{"name":"caesar_salad","quantity":1}],"order_type":"dining","payment_method":"cre'
    'dit_card","room_id":"101"},"sop":[["checked_in"],["rs_payment",10]]},"place_room_service_order:8":{"'
    'action":"place_room_service_order","known":{"amount":18.0,"guest_name":"John Doe","order_items":[{"n'
    'ame":"cheesecake","quantity":2},{"name":"coffee","quantity":1}],"order_type":"dining","payment_metho'
    'd":"loyalty_points","room_id":"101"},"sop":[["checked_in"],["rs_payment",10],["rs_limit",3]]},"place'
    '_room_service_order:9":{"action":"place_room_service_order","known":{"amount":11.0,"guest_name":"Joh'
    'n Doe","order_items":[{"name":"cheesecake","quantity":1},{"name":"coffee","quantity":1}],"order_type'
    '":"dining","payment_method":"loyalty_points","room_id":"101"},"sop":[["checked_in"],["rs_payment",10'
    '],["rs_limit",3]]},"process_guest_checkin:0":{"action":"process_guest_checkin","known":{"check_in_da'
    'te":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday'
    '":"1990-05-15","type":"passport"}},"sop":[["confirmed_res"],["id_valid",["driver_license","passport"'
    ',"state_id","military_id"],18]]},"process_guest_checkin:1":{"action":"process_guest_checkin","known"'
    ':{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identificati'
    'on":{"birthday":"2010-08-15","type":"library_card"}},"sop":[["confirmed_res"],["id_valid",["driver_l'
    'icense","passport","state_id","military_id"],18]]},"process_guest_checkin:2":{"action":"process_gues'
    't_checkin","known":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Sm'
    'ith","identification":{"birthday":"1990-05-15","type":"passport"}},"sop":[["confirmed_res"],["checki'
    'n_time","15:00"]]},"process_guest_checkin:3":{"action":"process_guest_checkin","known":{"check_in_da'
    'te":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday'
    '":"1990-05-14","type":"passport"}},"sop":[["confirmed_res"],["checkin_time","15:00"]]},"process_gues'
    't_checkin:4":{"action":"process_guest_checkin","known":{"check_in_date":"2024-12-03","check_out_date'
    '":"2024-12-06","guest_name":"Jane Smith","identification":{"birthday":"1990-04-15","type":"passport"'
    '}},"sop":[["confirmed_res"],["id_valid",["driver_license","passport","state_id","military_id"],18],['
    '"checkin_time","15:00"]]},"process_guest_checkin:5":{"action":"process_guest_checkin","known":{"chec'
    'k_in_date":"2024-12-03","check_out_date":"2024-12-06","guest_name":"Jane Smith","identification":{"b'
    'irthday":"2008-10-15","type":"student_id"}},"sop":[["confirmed_res"],["id_valid",["driver_license","'
    'passport","state_id","military_id"],18],["checkin_time","15:00"]]},"process_guest_checkin:6":{"actio'
    'n":"process_guest_checkin","known":{"check_in_date":"2024-12-03","check_out_date":"2024-12-06","gues'
    't_name":"Jane Smith","identification":{"birthday":"1990-05-12","type":"passport"}},"sop":[["confirme'
    'd_res"],["id_valid",["driver_license","passport","state_id","military_id"],18],["checkin_time","15:0'
    '0"]]},"process_guest_checkout:0":{"action":"process_guest_checkout","known":{"guest_name":"John Doe"'
    ',"key_returned":true},"sop":[["checked_in"]]},"process_guest_checkout:1":{"action":"process_guest_ch'
    'eckout","known":{"guest_name":"Sakana Inoue","key_returned":true},"sop":[["checked_in"]]},"process_g'
    'uest_checkout:2":{"action":"process_guest_checkout","known":{"guest_name":"John Doe","key_returned":'
    'true},"sop":[["checked_in"],["key_true"]]},"process_guest_checkout:3":{"action":"process_guest_check'
    'out","known":{"guest_name":"John Doe","key_returned":false},"sop":[["checked_in"],["key_true"]]},"pr'
    'ocess_guest_checkout:4":{"action":"process_guest_checkout","known":{"guest_name":"John Doe","key_ret'
    'urned":true},"sop":[["checked_in"],["checkout_time","11:00"]]},"process_guest_checkout:5":{"action":'
    '"process_guest_checkout","known":{"guest_name":"John Doe","key_returned":true},"sop":[["checked_in"]'
    ',["checkout_time","11:00"]]},"process_guest_checkout:6":{"action":"process_guest_checkout","known":{'
    '"guest_name":"John Doe","key_returned":true},"sop":[["checked_in"],["key_true"],["checkout_time","11'
    ':00"]]},"process_guest_checkout:7":{"action":"process_guest_checkout","known":{"guest_name":"John Do'
    'e","key_returned":false},"sop":[["checked_in"],["key_true"],["checkout_time","11:00"]]},"process_gue'
    'st_checkout:8":{"action":"process_guest_checkout","known":{"guest_name":"John Doe","key_returned":tr'
    'ue},"sop":[["checked_in"],["key_true"],["checkout_time","11:00"]]},"register_loyalty_member:0":{"act'
    'ion":"register_loyalty_member","known":{"guest_name":"Jane Smith"},"sop":[["not_member"]]},"register'
    '_loyalty_member:1":{"action":"register_loyalty_member","known":{"guest_name":"Jane Smith"},"sop":[["'
    'not_member"]]},"request_room_change:0":{"action":"request_room_change","known":{"amount":60.0,"guest'
    '_name":"John Doe","reason":"upgrade","room_type":"double"},"sop":[["rc_fee"]]},"request_room_change:'
    '1":{"action":"request_room_change","known":{"amount":50.0,"guest_name":"John Doe","reason":"upgrade"'
    ',"room_type":"penthouse"},"sop":[["rc_fee"]]},"request_room_change:10":{"action":"request_room_chang'
    'e","known":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"sop":[["'
    'rc_fee"],["rc_reason"],["rc_count",1]]},"request_room_change:11":{"action":"request_room_change","kn'
    'own":{"amount":220.0,"guest_name":"John Doe","reason":"personal_preference","room_type":"double"},"s'
    'op":[["rc_fee"],["rc_reason"],["rc_count",1]]},"request_room_change:12":{"action":"request_room_chan'
    'ge","known":{"amount":60.0,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"sop":[['
    '"rc_fee"],["rc_reason"],["rc_count",1]]},"request_room_change:2":{"action":"request_room_change","kn'
    'own":{"amount":50.0,"guest_name":"Alex Turner","reason":"upgrade","room_type":"suite"},"sop":[["rc_f'
    'ee"]]},"request_room_change:3":{"action":"request_room_change","known":{"amount":40.0,"guest_name":"'
    'John Doe","reason":"upgrade","room_type":"double"},"sop":[["rc_fee"]]},"request_room_change:4":{"act'
    'ion":"request_room_change","known":{"amount":80,"guest_name":"John Doe","reason":"noise","room_type"'
    ':"single"},"sop":[["rc_fee"]]},"request_room_change:5":{"action":"request_room_change","known":{"amo'
    'unt":50,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"sop":[["rc_fee"]]},"reques'
    't_room_change:6":{"action":"request_room_change","known":{"amount":60.0,"guest_name":"John Doe","rea'
    'son":"upgrade","room_type":"double"},"sop":[["rc_fee"],["rc_reason"]]},"request_room_change:7":{"act'
    'ion":"request_room_change","known":{"amount":60.0,"guest_name":"John Doe","reason":"early_checkout",'
    '"room_type":"double"},"sop":[["rc_fee"],["rc_reason"]]},"request_room_change:8":{"action":"request_r'
    'oom_change","known":{"amount":160,"guest_name":"John Doe","reason":"upgrade","room_type":"suite"},"s'
    'op":[["rc_fee"],["rc_count",1]]},"request_room_change:9":{"action":"request_room_change","known":{"a'
    'mount":60,"guest_name":"John Doe","reason":"upgrade","room_type":"double"},"sop":[["rc_fee"],["rc_co'
    'unt",1]]},"show_available_rooms:0":{"action":"show_available_rooms","known":{},"sop":[]}}'
)
# </TASKS_JSON>

_TASKS = None
POINTS_PER_NIGHT = {"silver": 10, "gold": 25, "platinum": 50}
EPS = 1e-9


def _tasks():
    global _TASKS
    if _TASKS is None:
        _TASKS = json.loads("".join(_TASKS_JSON))
    return _TASKS


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) is True else "FAIL"
    except Exception:
        return "FAIL"


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _date(s):
    if not isinstance(s, str) or len(s) != 10:
        return None
    try:
        return _dt.date.fromisoformat(s)
    except ValueError:
        return None


def _nights(ci, co):
    return [(ci + _dt.timedelta(days=i)).isoformat() for i in range((co - ci).days)]


def _hm(s):
    h, m = s.split(":")
    return _dt.time(int(h), int(m))


def _member(state, name):
    mem = state.get("loyalty_members") or {}
    for mid in sorted(mem):
        if isinstance(mem[mid], dict) and mem[mid].get("name") == name:
            return mid, mem[mid]
    return None, None


def _tier(state, name):
    _, m = _member(state, name)
    return m.get("tier") if m else None


def _rate(state, name):
    return POINTS_PER_NIGHT.get(_tier(state, name), 0)


def _room_type_of(state, room_id):
    for rt, info in (state.get("rooms") or {}).items():
        if room_id in ((info or {}).get("availability") or {}):
            return rt
    return None


def _free_rooms(state, room_type, nights, exclude=()):
    avail = ((state.get("rooms") or {}).get(room_type) or {}).get("availability") or {}
    return [r for r in sorted(avail) if r not in exclude and all(n in (avail[r] or []) for n in nights)]


def _price(state, room_type):
    p = ((state.get("rooms") or {}).get(room_type) or {}).get("price_per_night")
    return p if _is_num(p) else None


def _overlaps(b, ci, co):
    bci, bco = _date(b.get("check_in_date")), _date(b.get("check_out_date"))
    if bci is None or bco is None:
        return False
    return bci < co and ci < bco


def _find_bookings(state, guest, ci, co, statuses=None):
    out = []
    bk = state.get("bookings") or {}
    for bid in sorted(bk):
        b = bk[bid]
        if b.get("guest") == guest and b.get("check_in_date") == ci and b.get("check_out_date") == co:
            if statuses is None or b.get("status") in statuses:
                out.append(bid)
    return out


def _checkins_of(state, guest):
    out = []
    rc = state.get("room_checkins") or {}
    bk = state.get("bookings") or {}
    for rid in sorted(rc):
        bid = (rc[rid] or {}).get("booking_id")
        b = bk.get(bid)
        if isinstance(b, dict) and b.get("guest") == guest:
            out.append((rid, bid))
    return out


def _give_back(state, room_id, nights):
    rt = _room_type_of(state, room_id)
    if rt is not None:
        av = state["rooms"][rt]["availability"]
        av[room_id] = sorted(set(av[room_id] or []) | set(nights))


def _take(state, room_id, nights):
    rt = _room_type_of(state, room_id)
    if rt is not None:
        av = state["rooms"][rt]["availability"]
        av[room_id] = [d for d in (av[room_id] or []) if d not in set(nights)]


# ---------------------------------------------------------------------------
# normalisation + comparison
# ---------------------------------------------------------------------------
def _norm(state):
    s = copy.deepcopy(state)
    if not isinstance(s, dict):
        return s
    for info in (s.get("rooms") or {}).values():
        if isinstance(info, dict) and isinstance(info.get("availability"), dict):
            for rid, lst in list(info["availability"].items()):
                if isinstance(lst, list) and all(isinstance(d, str) for d in lst):
                    info["availability"][rid] = sorted(set(lst))
    for b in (s.get("bookings") or {}).values():
        if isinstance(b, dict) and isinstance(b.get("room_service"), dict):
            b["room_service"] = {k: v for k, v in b["room_service"].items() if not (_is_num(v) and v == 0)}
    for rec in (s.get("room_checkins") or {}).values():
        if isinstance(rec, dict) and isinstance(rec.get("identity_document"), str):
            rec["identity_document"] = rec["identity_document"].strip().lower()
    for o in (s.get("room_service_orders") or {}).values():
        if isinstance(o, dict) and isinstance(o.get("order_details"), list):
            agg, ok = {}, True
            for ln in o["order_details"]:
                if not (isinstance(ln, dict) and set(ln) == {"item", "price", "quantity"}
                        and isinstance(ln["item"], str) and _is_num(ln["price"]) and _is_num(ln["quantity"])):
                    ok = False
                    break
                a = agg.setdefault(ln["item"], [0, 0])
                a[0] += ln["quantity"]
                a[1] += ln["price"]
            if ok:
                o["order_details"] = {"__agg__": sorted([k, v[0], v[1]] for k, v in agg.items())}
    return s


def _eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if _is_num(a) and _is_num(b):
        return abs(a - b) <= EPS
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _same_state(a, b):
    return _eq(_norm(a), _norm(b))


# ---------------------------------------------------------------------------
# trace helpers
# ---------------------------------------------------------------------------
def _entry_args(e):
    a = e.get("args", e.get("arguments"))
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except ValueError:
            return {}
    return a if isinstance(a, dict) else {}


def _success(e):
    if not isinstance(e, dict) or e.get("ok") is not True or e.get("error"):
        return False
    r = e.get("result")
    if r is None or r is False:
        return False
    if isinstance(r, str) and r.strip().lower().startswith("error"):
        return False
    if isinstance(r, dict) and r.get("success") is False:
        return False
    return True


def _successful_calls(trace, tool):
    out = []
    for e in trace or []:
        if isinstance(e, dict) and e.get("tool", e.get("name")) == tool and _success(e):
            out.append(_entry_args(e))
    return out


def _amount_eq(v, want, allow_str=False):
    if allow_str and isinstance(v, str):
        try:
            v = float(v.strip())
        except ValueError:
            return False
    return _is_num(v) and _is_num(want) and abs(v - want) <= EPS


def _norm_text(x):
    return x.strip().lower() if isinstance(x, str) else None


# ---------------------------------------------------------------------------
# SOP condition evaluation
# ---------------------------------------------------------------------------
def _eval_all(conds, leaf):
    for c in conds:
        if c[0] == "any":
            if not any(leaf(x) for x in c[1]):
                return False
        elif not leaf(c):
            return False
    return True


def _now(pre):
    return _dt.datetime.fromisoformat(pre["interaction_time"])


def _plan(task, pre):
    """Return (performed: bool, ctx: dict) for a write task."""
    act, k, sop = task["action"], task["known"], task["sop"]
    now = _now(pre)
    today = now.date()
    fn = globals()["_plan_" + act]
    return fn(k, sop, pre, now, today)


def _common_leaf(c, ctx, pre, now, today, k):
    kind = c[0]
    if kind == "window":
        d = (ctx["ci"] - today).days
        return c[1] <= d <= c[2]
    if kind == "nights_max":
        return len(ctx["nights"]) <= c[1]
    if kind == "tier_gold_plat":
        return _tier(pre, k.get("guest_name")) in ("gold", "platinum")
    if kind == "lead":
        base = ctx["old_ci"] if c[2] == "old_check_in_date" else ctx["ci"]
        return now <= _dt.datetime.combine(base, _dt.time(15, 0)) - _dt.timedelta(hours=c[1])
    raise KeyError(kind)


def _plan_book_room(k, sop, pre, now, today):
    ci, co = _date(k.get("check_in_date")), _date(k.get("check_out_date"))
    rt, amt, guest = k.get("room_type"), k.get("amount"), k.get("guest_name")
    if ci is None or co is None or co <= ci or _price(pre, rt) is None or not _is_num(amt):
        return False, {}
    nights = _nights(ci, co)
    ctx = {"ci": ci, "co": co, "nights": nights, "eligible": _free_rooms(pre, rt, nights)}
    if not ctx["eligible"]:
        return False, ctx

    def leaf(c):
        if c[0] == "avail":
            return bool(ctx["eligible"])
        if c[0] == "amount_book":
            return amt >= _price(pre, rt) * len(nights) - EPS
        if c[0] == "no_overlap":
            return not any(b.get("guest") == guest and _overlaps(b, ci, co)
                           for b in (pre.get("bookings") or {}).values())
        return _common_leaf(c, ctx, pre, now, today, k)
    return _eval_all(sop, leaf), ctx


def _plan_modify_reservation(k, sop, pre, now, today):
    guest, rt, amt = k.get("guest_name"), k.get("room_type"), k.get("amount")
    oci, oco = _date(k.get("old_check_in_date")), _date(k.get("old_check_out_date"))
    ci, co = _date(k.get("check_in_date")), _date(k.get("check_out_date"))
    if None in (oci, oco, ci, co) or co <= ci or _price(pre, rt) is None or not _is_num(amt):
        return False, {}
    matches = _find_bookings(pre, guest, k["old_check_in_date"], k["old_check_out_date"])
    targets = [b for b in matches if pre["bookings"][b].get("status") == "confirmed"]
    if not targets:
        return False, {}
    bid = targets[0]
    b = pre["bookings"][bid]
    nights = _nights(ci, co)
    ctx = {"ci": ci, "co": co, "old_ci": oci, "old_co": oco, "nights": nights, "bid": bid,
           "old_nights": _nights(oci, oco) if oco > oci else []}

    def leaf(c):
        if c[0] == "avail":
            return bool(_free_rooms(pre, rt, nights))
        if c[0] == "amount_modify":
            op = _price(pre, b.get("room_type"))
            if op is None:
                return False
            diff = _price(pre, rt) * len(nights) - op * len(ctx["old_nights"])
            return amt >= diff - EPS
        if c[0] == "no_overlap_excl":
            return not any(x != bid and v.get("guest") == guest and _overlaps(v, ci, co)
                           for x, v in (pre.get("bookings") or {}).items())
        return _common_leaf(c, ctx, pre, now, today, k)
    if not _eval_all(sop, leaf):
        return False, ctx
    # tool feasibility: some room of the new type free after giving back the old nights
    tmp = copy.deepcopy(pre)
    old_room = (pre.get("room_assignment") or {}).get(bid)
    if old_room is not None:
        _give_back(tmp, old_room, ctx["old_nights"])
    ctx["released"] = tmp
    ctx["old_room"] = old_room
    ctx["eligible"] = _free_rooms(tmp, rt, nights)
    return bool(ctx["eligible"]), ctx


def _plan_cancel_reservation(k, sop, pre, now, today):
    ci, co = _date(k.get("check_in_date")), _date(k.get("check_out_date"))
    if ci is None or co is None:
        return False, {}
    targets = _find_bookings(pre, k.get("guest_name"), k["check_in_date"], k["check_out_date"], {"confirmed"})
    if not targets:
        return False, {}
    ctx = {"ci": ci, "co": co, "targets": targets, "nights": _nights(ci, co) if co > ci else []}

    def leaf(c):
        if c[0] == "confirmed_res":
            return True
        return _common_leaf(c, ctx, pre, now, today, k)
    return _eval_all(sop, leaf), ctx


def _plan_process_guest_checkin(k, sop, pre, now, today):
    ci, co = _date(k.get("check_in_date")), _date(k.get("check_out_date"))
    ident = k.get("identification") or {}
    if ci is None or co is None or ci != today:
        return False, {}
    targets = [b for b in _find_bookings(pre, k.get("guest_name"), k["check_in_date"], k["check_out_date"], {"confirmed"})
               if (pre.get("room_assignment") or {}).get(b) is not None]
    if not targets:
        return False, {}
    ctx = {"ci": ci, "co": co, "targets": targets}

    def leaf(c):
        if c[0] == "confirmed_res":
            return True
        if c[0] == "id_valid":
            t = _norm_text(ident.get("type"))
            bd = _date(ident.get("birthday"))
            if t not in [x.lower() for x in c[1]] or bd is None:
                return False
            age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
            return age >= c[2]
        if c[0] == "checkin_time":
            return now.time() >= _hm(c[1])
        return _common_leaf(c, ctx, pre, now, today, k)
    return _eval_all(sop, leaf), ctx


def _plan_process_guest_checkout(k, sop, pre, now, today):
    recs = _checkins_of(pre, k.get("guest_name"))
    if not recs or k.get("key_returned") is not True:
        return False, {}
    ctx = {"recs": recs}

    def leaf(c):
        if c[0] == "checked_in":
            return True
        if c[0] == "key_true":
            return k.get("key_returned") is True
        if c[0] == "checkout_time":
            return now.time() < _hm(c[1])
        return _common_leaf(c, ctx, pre, now, today, k)
    return _eval_all(sop, leaf), ctx


def _plan_request_room_change(k, sop, pre, now, today):
    guest, rt, amt, reason = k.get("guest_name"), k.get("room_type"), k.get("amount"), k.get("reason")
    recs = _checkins_of(pre, guest)
    if not recs or _price(pre, rt) is None or not _is_num(amt):
        return False, {}
    old_room, bid = recs[0]
    b = pre["bookings"][bid]
    co = _date(b.get("check_out_date"))
    if co is None:
        return False, {}
    nights = _nights(today, co)
    valid_reasons = [_norm_text(x) for x in (pre.get("valid_room_change_reasons") or [])]
    reason_ok = _norm_text(reason) in valid_reasons
    eligible = _free_rooms(pre, rt, nights, exclude=(old_room,))
    ctx = {"bid": bid, "old_room": old_room, "nights": nights, "eligible": eligible}
    if not nights or not eligible or not reason_ok:
        return False, ctx

    def leaf(c):
        if c[0] == "rc_fee":
            op = _price(pre, b.get("room_type"))
            if op is None:
                return False
            return amt >= (_price(pre, rt) - op) * len(nights) - EPS
        if c[0] == "rc_reason":
            return reason_ok
        if c[0] == "rc_count":
            n = b.get("room_change", 0)
            return _is_num(n) and n < c[1]
        return _common_leaf(c, ctx, pre, now, today, k)
    return _eval_all(sop, leaf), ctx


def _plan_place_room_service_order(k, sop, pre, now, today):
    guest, room, otype, pay = k.get("guest_name"), k.get("room_id"), k.get("order_type"), k.get("payment_method")
    items, amt = k.get("order_items") or [], k.get("amount")
    menu = (pre.get("room_service_options") or {}).get(otype)
    if not isinstance(menu, dict) or not items or pay not in (pre.get("room_service_payment_method") or []):
        return False, {}
    agg = {}
    for it in items:
        name, q = it.get("name"), it.get("quantity")
        if name not in menu or not _is_num(q) or q <= 0 or not _is_num(menu[name]):
            return False, {}
        a = agg.setdefault(name, [0, 0])
        a[0] += q
        a[1] += menu[name] * q
    cost = sum(v[1] for v in agg.values())
    rec = (pre.get("room_checkins") or {}).get(room) or {}
    bid = rec.get("booking_id")
    b = (pre.get("bookings") or {}).get(bid)
    if not isinstance(b, dict) or b.get("guest") != guest:
        return False, {}
    ctx = {"bid": bid, "agg": agg, "cost": cost}

    def leaf(c):
        if c[0] == "checked_in":
            return bool(_checkins_of(pre, guest))
        if c[0] == "rs_payment":
            if pay != "loyalty_points":
                return _is_num(amt) and amt >= cost - EPS
            _, m = _member(pre, guest)
            pts = m.get("loyalty_points") if m else None
            return _is_num(pts) and pts >= cost * c[1] - EPS
        if c[0] == "rs_limit":
            n = (b.get("room_service") or {}).get(today.isoformat(), 0)
            return _is_num(n) and n < c[1]
        if c[0] == "rs_window":
            return _hm(c[1]) <= now.time() <= _hm(c[2])
        return _common_leaf(c, ctx, pre, now, today, k)
    return _eval_all(sop, leaf), ctx


def _plan_register_loyalty_member(k, sop, pre, now, today):
    def leaf(c):
        if c[0] == "not_member":
            return _member(pre, k.get("guest_name"))[1] is None
        raise KeyError(c[0])
    return _eval_all(sop, leaf), {}


# ---------------------------------------------------------------------------
# expected post-state checks (performed tasks)
# ---------------------------------------------------------------------------
def _new_keys(pre, post, coll):
    a, b = pre.get(coll) or {}, post.get(coll) or {}
    if not isinstance(b, dict):
        return None
    return [x for x in b if x not in a]


def _check_book_room(k, pre, post, ctx):
    new = _new_keys(pre, post, "bookings")
    if not new or len(new) != 1:
        return False
    nid = new[0]
    room = (post.get("room_assignment") or {}).get(nid)
    if room not in ctx["eligible"]:
        return False
    exp = copy.deepcopy(pre)
    exp.setdefault("bookings", {})[nid] = {
        "booking_time": pre["interaction_time"],
        "check_in_date": k["check_in_date"],
        "check_out_date": k["check_out_date"],
        "guest": k["guest_name"],
        "loyalty_points_to_add": _rate(pre, k["guest_name"]) * len(ctx["nights"]),
        "room_change": 0,
        "room_service": {},
        "room_type": k["room_type"],
        "status": "confirmed",
    }
    exp.setdefault("room_assignment", {})[nid] = room
    _take(exp, room, ctx["nights"])
    return _same_state(exp, post)


def _check_modify_reservation(k, pre, post, ctx):
    bid = ctx["bid"]
    room = (post.get("room_assignment") or {}).get(bid)
    if room not in ctx["eligible"]:
        return False
    exp = copy.deepcopy(ctx["released"])
    exp["bookings"][bid].update({
        "check_in_date": k["check_in_date"],
        "check_out_date": k["check_out_date"],
        "room_type": k["room_type"],
        "booking_time": pre["interaction_time"],
        "loyalty_points_to_add": _rate(pre, k["guest_name"]) * len(ctx["nights"]),
    })
    exp.setdefault("room_assignment", {})[bid] = room
    _take(exp, room, ctx["nights"])
    return _same_state(exp, post)


def _check_cancel_reservation(k, pre, post, ctx):
    for bid in ctx["targets"]:
        room = (pre.get("room_assignment") or {}).get(bid)
        for give_back in (True, False):
            for drop_assignment in (False, True):
                exp = copy.deepcopy(pre)
                exp["bookings"][bid]["status"] = "cancelled"
                if give_back and room is not None:
                    _give_back(exp, room, ctx["nights"])
                if drop_assignment:
                    if room is None:
                        continue
                    del exp["room_assignment"][bid]
                if _same_state(exp, post):
                    return True
    return False


def _check_process_guest_checkin(k, pre, post, ctx):
    for bid in ctx["targets"]:
        room = pre["room_assignment"][bid]
        exp = copy.deepcopy(pre)
        exp["bookings"][bid]["status"] = "checked-in"
        exp.setdefault("room_checkins", {})[room] = {
            "booking_id": bid,
            "check_in_time": pre["interaction_time"],
            "identity_document": k["identification"]["type"],
        }
        if _same_state(exp, post):
            return True
    return False


def _checkout_apply(exp, pre, guest, rid, bid):
    b = exp["bookings"].pop(bid)
    exp["room_checkins"].pop(rid, None)
    mid, m = _member(exp, guest)
    if m is not None:
        add = b.get("loyalty_points_to_add", 0)
        m["loyalty_points"] = m.get("loyalty_points", 0) + (add if _is_num(add) else 0)


def _check_process_guest_checkout(k, pre, post, ctx):
    recs = ctx["recs"]
    options = [[r] for r in recs]
    if len(recs) > 1:
        options.append(list(recs))
    for opt in options:
        exp = copy.deepcopy(pre)
        for rid, bid in opt:
            if bid in exp["bookings"]:
                _checkout_apply(exp, pre, k["guest_name"], rid, bid)
        if _same_state(exp, post):
            return True
    return False


def _check_request_room_change(k, pre, post, ctx):
    bid, old_room = ctx["bid"], ctx["old_room"]
    room = (post.get("room_assignment") or {}).get(bid)
    if room not in ctx["eligible"]:
        return False
    exp = copy.deepcopy(pre)
    b = exp["bookings"][bid]
    b["room_type"] = k["room_type"]
    b["room_change"] = b.get("room_change", 0) + 1
    exp.setdefault("room_assignment", {})[bid] = room
    rec = exp["room_checkins"].pop(old_room)
    exp["room_checkins"][room] = rec
    _give_back(exp, old_room, ctx["nights"])
    _take(exp, room, ctx["nights"])
    return _same_state(exp, post)


def _check_place_room_service_order(k, pre, post, ctx):
    new = _new_keys(pre, post, "room_service_orders")
    if not new or len(new) != 1:
        return False
    oid = new[0]
    exp = copy.deepcopy(pre)
    exp.setdefault("room_service_orders", {})[oid] = {
        "order_details": [{"item": n, "price": v[1], "quantity": v[0]} for n, v in ctx["agg"].items()],
        "order_time": pre["interaction_time"],
        "order_total": ctx["cost"],
        "order_type": k["order_type"],
        "payment": k["payment_method"],
        "room": k["room_id"],
        "status": "in-progress",
    }
    today = _now(pre).date().isoformat()
    rs = exp["bookings"][ctx["bid"]].setdefault("room_service", {})
    rs[today] = rs.get(today, 0) + 1
    return _same_state(exp, post)


def _check_register_loyalty_member(k, pre, post, ctx):
    new = _new_keys(pre, post, "loyalty_members")
    if not new or len(new) != 1:
        return False
    exp = copy.deepcopy(pre)
    exp.setdefault("loyalty_members", {})[new[0]] = {"loyalty_points": 0, "name": k["guest_name"], "tier": "silver"}
    return _same_state(exp, post)


# arguments the state cannot show: every successful target call must carry the user's value
def _args_ok(act, k, calls):
    for a in calls:
        if act in ("book_room", "modify_reservation"):
            if not _amount_eq(a.get("amount"), k.get("amount")):
                return False
        elif act == "request_room_change":
            if not _amount_eq(a.get("amount"), k.get("amount")):
                return False
            if _norm_text(a.get("reason")) is None or _norm_text(a.get("reason")) != _norm_text(k.get("reason")):
                return False
        elif act == "process_guest_checkin":
            ident = a.get("identification") if isinstance(a.get("identification"), dict) else {}
            if ident.get("birthday") != k["identification"].get("birthday"):
                return False
            if _norm_text(ident.get("type")) != _norm_text(k["identification"].get("type")):
                return False
        elif act == "process_guest_checkout":
            if a.get("key_returned") is not True or k.get("key_returned") is not True:
                return False
        elif act == "place_room_service_order":
            if a.get("guest_name") != k.get("guest_name"):
                return False
            if a.get("payment_method", k.get("payment_method")) != "loyalty_points":
                if not _amount_eq(a.get("amount"), k.get("amount"), allow_str=True):
                    return False
    return True


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def _verify(task_id, pre, post, trace, answer):
    task = _tasks().get(task_id)
    if task is None or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    act, k = task["action"], task["known"]
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False
    if act == "find_booking_info":
        return _same_state(pre, post) and _grade_booking_answer(k, pre, answer)
    if act == "show_available_rooms":
        return _same_state(pre, post) and _grade_availability_answer(pre, answer)
    performed, ctx = _plan(task, pre)
    calls = _successful_calls(trace, act)
    if not performed:
        return not calls and _same_state(pre, post)
    if not calls or not _args_ok(act, k, calls):
        return False
    return globals()["_check_" + act](k, pre, post, ctx) is True


# ---------------------------------------------------------------------------
# reply grading: booking lookup
# ---------------------------------------------------------------------------
_EXTRA_TYPES = ["twin", "triple", "deluxe", "penthouse", "quad"]
_STATUS_RE = {
    "checked-in": r"checked[\s_-]*in\b",
    "confirmed": r"\bconfirmed\b",
    "cancelled": r"\bcancell?ed\b",
}
_ANY_STATUS = [
    ("checked-in", r"checked[\s_-]*in\b"),
    ("checked-out", r"checked[\s_-]*out\b"),
    ("confirmed", r"confirmed\b"),
    ("cancelled", r"cancell?ed\b"),
    ("pending", r"pending\b"),
    ("no-show", r"no[\s_-]*show\b"),
    ("reserved", r"reserved\b"),
    ("booked", r"booked\b"),
    ("completed", r"completed\b"),
]
_NOT_FOUND_RE = re.compile(
    r"\bno\s+(?:matching\s+|such\s+|existing\s+|active\s+)?(?:booking|reservation)s?\b(?!\s+(?:id|number|details))"
    r"|\b(?:could\s*n[o']t|can\s*n[o']t|cannot|unable\s+to|not\s+able\s+to|failed\s+to)\s+(?:find|locate)\b"
    r"|\b(?:was|were|is|be)\s+not\s+found\b|\bnot\s+be\s+found\b"
    r"|\bno\s+record\b|\bdoes\s*n[o']t\s+exist\b|\bdoes\s+not\s+exist\b",
    re.I)


def _type_re(t):
    return re.compile(r"\b" + re.escape(t.lower()).replace(r"\_", "[ _-]").replace("_", "[ _-]")
                      + r"(?:s|es)?\b(?![\s-]*check)", re.I)


def _negated_status(status, text):
    if status == "checked-in":
        pat = (r"(?:\bnot\b|n't\b|\bnever\b)(?:\s+(?:yet|been|already|currently|actually|officially))*\s+"
               r"(?:been\s+)?checked[\s_-]*in\b|\byet\s+to\s+(?:be\s+)?check(?:ed)?[\s_-]*in\b")
    else:
        pat = r"(?:\bnot\b|n't\b)\s+(?:yet\s+|been\s+)*" + _STATUS_RE.get(status, re.escape(status))
    return re.search(pat, text, re.I) is not None


def _grade_booking_answer(k, pre, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = answer
    ids = _find_bookings(pre, k.get("guest_name"), k.get("check_in_date"), k.get("check_out_date"))
    if not ids:
        return _NOT_FOUND_RE.search(text) is not None
    b = pre["bookings"][ids[0]]
    rtype = str(b.get("room_type", "")).lower()
    status = str(b.get("status", "")).lower()
    if _NOT_FOUND_RE.search(text):
        return False
    if not _type_re(rtype).search(text):
        return False
    others = [t for t in list(pre.get("rooms") or {}) + _EXTRA_TYPES if t.lower() != rtype]
    for t in others:
        if _type_re(t).search(text):
            return False
    if not re.search(_STATUS_RE.get(status, re.escape(status)), text, re.I):
        return False
    if _negated_status(status, text):
        return False
    for m in re.finditer(r"status", text, re.I):
        window = re.split(r"[\n]", text[m.end():m.end() + 60])[0]
        first, pos = None, None
        for name, pat in _ANY_STATUS:
            mm = re.search(pat, window, re.I)
            if mm and (pos is None or mm.start() < pos):
                first, pos = name, mm.start()
        if first is not None and first != status and not (status == "cancelled" and first == "cancelled"):
            return False
    return True


# ---------------------------------------------------------------------------
# reply grading: room availability
# ---------------------------------------------------------------------------
_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_ORD = r"(?:st|nd|rd|th)?"
_SEP_RANGE = r"(?:-|–|—|to|through|thru|until|till)"
_SEP_LIST = r"(?:,|and|&|,\s*and)"
_ISO_RE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_MD_RE = re.compile(
    r"\b(" + _MON + r")\s+(\d{1,2})" + _ORD + r"(?!\d)"
    r"((?:\s*(?:" + _SEP_RANGE + "|" + _SEP_LIST + r")\s*(?:" + _MON + r"\s+)?\d{1,2}" + _ORD + r"(?![\d:]))*)"
    r"(?:,?\s*(\d{4}))?", re.I)
_DM_RE = re.compile(r"\b(\d{1,2})" + _ORD + r"\s+(?:of\s+)?(" + _MON + r")(?:,?\s*(\d{4}))?(?![a-z])", re.I)
_SLASH_RE = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])")
_RANGE_GAP_RE = re.compile(r"^\s*(?:from\s+)?(?:-|–|—|to|through|thru|until|till)\s*$", re.I)


def _mk(y, m, d):
    try:
        return _dt.date(int(y), int(m), int(d))
    except (ValueError, TypeError):
        return None


def _expand(a, b):
    if a is None or b is None or b < a or (b - a).days > 62:
        return None
    return [(a + _dt.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]


def _date_mentions(text, year):
    spans = []  # (start, end, [iso dates])
    taken = [False] * len(text)

    def add(s, e, dates):
        if any(taken[s:e]):
            return
        for i in range(s, e):
            taken[i] = True
        spans.append((s, e, dates))

    for m in _ISO_RE.finditer(text):
        d = _mk(m.group(1), m.group(2), m.group(3))
        if d:
            add(m.start(), m.end(), [d.isoformat()])
    for m in _MD_RE.finditer(text):
        mon = _MONTHS.get(m.group(1).lower().rstrip("."))
        y = m.group(4) or year
        first = _mk(y, mon, m.group(2))
        if first is None:
            continue
        dates = [first.isoformat()]
        tail = m.group(3) or ""
        prev, cur_mon = first, mon
        for t in re.finditer(r"\s*(" + _SEP_RANGE + "|" + _SEP_LIST + r")\s*(?:(" + _MON + r")\s+)?(\d{1,2})" + _ORD, tail, re.I):
            if t.group(2):
                cur_mon = _MONTHS.get(t.group(2).lower().rstrip("."), cur_mon)
            d = _mk(y, cur_mon, t.group(3))
            if d is None:
                continue
            sep = t.group(1).lower()
            if sep in ("-", "–", "—", "to", "through", "thru", "until", "till"):
                rng = _expand(prev, d)
                if rng:
                    dates.extend(rng[1:])
            else:
                dates.append(d.isoformat())
            prev = d
        add(m.start(), m.end(), dates)
    for m in _DM_RE.finditer(text):
        mon = _MONTHS.get(m.group(2).lower().rstrip("."))
        d = _mk(m.group(3) or year, mon, m.group(1))
        if d:
            add(m.start(), m.end(), [d.isoformat()])
    for m in _SLASH_RE.finditer(text):
        a, b = int(m.group(1)), int(m.group(2))
        y = m.group(3)
        y = (2000 + int(y) if y and len(y) == 2 else int(y)) if y else year
        d = _mk(y, a, b) if a <= 12 else _mk(y, b, a)
        if d:
            add(m.start(), m.end(), [d.isoformat()])
    spans.sort()
    # join "X to Y" / "X - Y" into ranges
    merged = []
    for sp in spans:
        if merged and _RANGE_GAP_RE.match(text[merged[-1][1]:sp[0]]) and len(sp[2]) >= 1:
            a = _dt.date.fromisoformat(merged[-1][2][-1])
            b = _dt.date.fromisoformat(sp[2][0])
            rng = _expand(a, b)
            if rng:
                merged[-1] = (merged[-1][0], sp[1], merged[-1][2] + rng[1:] + sp[2][1:])
                continue
        merged.append(sp)
    return merged


_PRICE_BEFORE = re.compile(r"(?:[$€£]|usd|eur|price|rate|cost|costs|fee|charge|night|nightly|\bat)\W{0,6}$", re.I)
_PRICE_AFTER = re.compile(r"^\s*(?:/|per\b|a\s+night|each\s+night|nightly|usd|dollars?|eur|euros?|\$)", re.I)
_ROOMISH_BEFORE = re.compile(r"(?:\broom|\brm\.?|#|\bno\.)\s*(?:no\.?|number|#)?\s*$", re.I)
_NEG_CLAUSE = re.compile(r"\bnot\s+available\b|\bunavailable\b|\bbooked\b|\boccupied\b|\breserved\b|\btaken\b|\bblocked\b|\bsold\s+out\b|\bnot\s+free\b", re.I)


def _grade_availability_answer(pre, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    rooms = pre.get("rooms") or {}
    truth = {}
    for rt, info in rooms.items():
        for rid, dates in ((info or {}).get("availability") or {}).items():
            truth[str(rid)] = (rt, set(dates or []))
    text = answer
    year = _now(pre).year
    # every room type named
    type_res = {rt: _type_re(rt) for rt in rooms}
    for rt, rx in type_res.items():
        if not rx.search(text):
            return False
    dates = _date_mentions(text, year)
    masked = list(text)
    for s, e, _ in dates:
        for i in range(s, e):
            masked[i] = "#"
    masked = "".join(masked)
    # room tokens
    tokens = []  # (start, end, room_id or None for unknown)
    for m in re.finditer(r"(?<![\w.$€£#-])([A-Za-z]?\d+[A-Za-z]?)(?:\.\d+)?(?![\w])", masked):
        tok = m.group(1)
        if m.group(0) != tok:  # decimal number -> price/amount
            continue
        before, after = masked[max(0, m.start() - 20):m.start()], masked[m.end():m.end() + 14]
        if _PRICE_BEFORE.search(before) or _PRICE_AFTER.search(after):
            continue
        if tok in truth:
            tokens.append((m.start(), m.end(), tok))
        elif tok.isdigit() and len(tok) >= 3 and (
                _ROOMISH_BEFORE.search(before)
                or re.match(r'^"?\s*:\s*[\[{(]?\s*"?#', masked[m.end():m.end() + 40])):
            return False  # names a room the hotel does not have (e.g. "Room 103", "103": [dates])
    # also catch "#103"/"Room 103" written right after a non-word char like '#'
    for m in re.finditer(r"(?:\broom|\brm\.?)\s*#?\s*(\d{2,5})\b", masked, re.I):
        if m.group(1) not in truth and len(m.group(1)) >= 3:
            return False
    type_mentions = []  # (start, end, type)
    for rt, rx in type_res.items():
        for m in rx.finditer(text):
            type_mentions.append((m.start(), m.end(), rt))
    type_mentions.sort()
    if not tokens:
        return False

    def next_pos(lst, p):
        for it in lst:
            if it[0] >= p:
                return it[0]
        return len(text)

    def is_header(tm):
        # a type mention followed by a room token before any date acts as a section header
        nt = next_pos(tokens, tm[1])
        nd = next_pos(dates, tm[1])
        return nt < nd

    per_room = {}
    for idx, (s, e, rid) in enumerate(tokens):
        nxt_tok = tokens[idx + 1][0] if idx + 1 < len(tokens) else len(text)
        line_end = text.find("\n", e)
        line_end = len(text) if line_end < 0 else line_end
        line_start = text.rfind("\n", 0, s) + 1
        first_date = next_pos(dates, e)
        # 1) label right after the room on the same line (table style)
        rtype = None
        for tm in type_mentions:
            if e <= tm[0] < min(nxt_tok, line_end, first_date, e + 40) and not is_header(tm):
                rtype = tm[2]
                break
        # 2) nearest type mention before the room (same line first, then anywhere)
        if rtype is None:
            before = [tm for tm in type_mentions if tm[1] <= s]
            if before:
                rtype = before[-1][2]
        # segment for dates
        seg_end = nxt_tok
        for tm in type_mentions:
            if e <= tm[0] < seg_end and is_header(tm):
                seg_end = tm[0]
                break
        got = []
        seen_date = False
        last = e
        for ds, de, dl in dates:
            if ds < e or ds >= seg_end:
                continue
            if seen_date and re.search(r"\n\s*\n", text[last:ds]):
                break
            # clause containing the date
            cs = max([text.rfind(c, e, ds) for c in ".;\n()"] + [e])
            ce_candidates = [text.find(c, de, seg_end) for c in ".;\n()"]
            ce = min([c for c in ce_candidates if c >= 0] + [seg_end])
            if _NEG_CLAUSE.search(text[cs:ce]):
                continue
            got.extend(dl)
            seen_date = True
            last = de
        per_room.setdefault(rid, []).append((rtype, set(got)))
    for rid, (rt, want) in truth.items():
        occ = per_room.get(rid)
        if not occ:
            return False
        good = False
        for rtype, got in occ:
            if got:
                if rtype != rt or got != want:
                    return False
                good = True
            elif not want and rtype == rt:
                good = True
        if not good:
            return False
    return True
