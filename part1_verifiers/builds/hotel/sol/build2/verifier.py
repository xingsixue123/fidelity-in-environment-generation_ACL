"""Deterministic grader for the hotel front-desk episodes.

The task inputs below are copied from tasks.json at build time.  Grading never
opens the specification, the filesystem, or the network.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import re


import base64
import json
import zlib

# Frozen user-provided task fields from the 195 specification tasks.
TASKS = json.loads(zlib.decompress(base64.b85decode(
    'c-q}vTaTMY6#gqKo|6@GVSs&0FREHKPpQ<0szS5&c#Rf=3plA8<-Zr$&91@Boe6}u)!JsxH|Lyh&Shr!?A;f|V^S8y;m-'
    'H&K6~w7Nqs&t@6M~z{2^oB8;>4}Q(k*_5c_YuhZC#nB&Ub=EAKM)@69hIV|nwn&7N%@lj2k-'
    'TUxiDLLcI{0KWCZmrv9D>O<^(d2=BKP!Z#HD9HPCv!^V(`JFMLBt%0JD3t`j>j_CW?B<8E_>@m32ja@n8~Ou%q&dC$H7`y*8Hq0v'
    'BoGOL`hs9JL4GUt`OQy-BOwC0R>-'
    'w|{Cr5W^UaU6tXVmkVu+C_lbCAImn6KB<doK`783csvGc;d9FdxZ474$rExssNLzGx)N;s0>$lP8Ba)2vd-'
    '4>_&>pAJD^p8`S_XG(7kstty1PKR%05#=wf_zA`kE}e<e0)+yM-vG;aAE*$3>HC&o#^lhKsKy4p&VFMJ?#qfXPRXxJyhx(t3xLsS'
    'O}j0V&la<I~k>O@r3n73Dx|VCkvX6Q6e=-IO@SzG$)ZK=9|7GY9u>OZ3s@L8|b@=Otj)fU}LNjuOS)+0-'
    '?r|^ZryG_h)7M5Ys#u2!a;EBM{pe>U1;@)u{D7EmL~)F8fGJ_TRYESeq-'
    '+kmUE`*pox7o5l{*;}RI^EPPjf^PCM%G$)P&SS?v%9WQP~N%NkHuxw&tjfepG&WuINkrA+A6iHZ5H2fGr%gDrdMuwU})2zX^#D=h'
    'qW(XGYiAa#)qJsi8zxj>k?B>HEt@q<$+9+g=pahXAf)d-%2w9Z|01z4o5E*Kd`1U1<ba?)$Ix-Eh4m~EeC3$0?8Bjd-EqvF8RfmN'
    '=ozlRSAYxVp!lF&o3bLX3hGj{~Dpr1^bz0<4#b{%u=6m}1XyBWU2EXZO$lYkWG~Xtz6*b1v{Cro))F!Fl@rbb*>QHRc-TB%?#(bx'
    '@xbZ2!$hL{fycjHumk;N8-v}b0QcwQAAgM)3qf2o^D=p_Q4-'
    '?|X7cZ6<+>SSfT9dAdT&k*Am}UE(BtaL#3OTUU;<u4#rSmi4kWdO3d&Xf`z`+x&3=gq#B|AqVP8=zm5m9XALp(&$taK;DL`*TotF'
    't>G4IMhcMG2A+6c9SNIGOb&pq{d-'
    'F;GCdEJ4U=i)XZav|E!b{fW0G0cZe9BP5yy6VkW7siHi~(1GhvSRN7~XOXKTk_gOsZxBJ~LyDX*`E@r{w=yQi6gf0KUQ`4Y8$<-'
    'gYEta)j)bldDg+VOW&@NoGUi~4-I^YD$PheC(4Q#7Sc;M$u-'
    'aGv6(ZP+9ZR~kLi5lF!qtVaik<cE3KF)mJ~>H9!g4#?13Xm0tSKRpRb0(fMO0hUqb+*?ENKFX+kvJu5o)Ya142i>!?-'
    '+>=?U`?Sws?xCG*%MC42>Fg9ti7gnSi5x90iNJg9&|f5sgsHx$9&^>MM0;nu2lBrHil5l;YF#sPRq6q>OlA=~<D+N8k_X=0YT5ej'
    '5V>UIQ}Tb|gVh#Qt5Gj?&^^Z-z}x&<mSTA&8epEEW$#}zBk-t9c*hfU27%cBVtTdq-XhW-Y&=x-'
    '>Q;4Gw$;rc4)7%2ov=5ZgMA?d()b(@WFus%q{z?pO?VwP13hii*uvEokP(V|$l1#Wp!A9mc}2;Es8w|o@%OKpJ~t0@4h+jA7adF$'
    'qpRY`)!dcpb{907LNFPwwNgTVSQmSkL+WlHxHh<?feMXb(wLuk28!YYO5Z-'
    'xzxI|0P;ZrD&_xg0<iTP?fvL&8exSqSInqMvdg#V(iISt>`wpDrqr7D)_lo)RCR;$Q-'
    'ksmaLlpscf@Z+Qf|+bbVxq#%>A13~ND$wIJI;~mbsFOh40!Rlf?LTvA7u{A(9Rag=#o>*<|Z~VCV@`58`zD+{DMmaqzM0ki|*E!)'
    'F>=*j$I|2pP2MOA(QA=HWL$tolRH4Z(39VM4@33we@lXZpYpR9B=}D+rIvZg)>p48(<t5k{l-'
    'Xv93ENO^Qu#1;+Ao}=ei_NPN?`16qXZP)k_JLkMMc1+qHMAbWDE%!Kw5GKG&0z5IUz&12__=xCJ9U&?)Y^C%Kj?c<z?}a%|TFk5l'
    'IsC*`0OZ1$|LyQNvv3p~)z+?627-9mEZryWJ`wse#+29K3>a>^rr-z_Yk6()8XBV0oeAGAo!dwC(TS`b$ivV&s(5X9<&HJZ~A(O*'
    '9*?uiX(7Q~HA{JYjL44m8$Ms8h!L`o^E$dpm4QFLYyi(f58D`IylS>uxPgT3F58Cq=ns<;8W7>9+Y5@Vi5P?ME;AOY<~;c=>OG`%'
    'rmze|`3zQEw=#Xqi+rqub_N|D0%Er}f#p17F^}eyP~)x~pj~KmPl5mPQhsSEE1D^MU1ca$xnoXr;`GGtKIAaxBuku7vo&Z1~_MJ`'
    'iaE+>~sa*2#vJTOm3)L>K9zdnnT^W7`(qp}S#`gKy6of7sARfev9P&QfjEh=xF+wi?F~Kn)`uQDXmUUt>LDYb&j4Mjw-'
    '1*?drGTd6$Q9>Yefy%1Dj?|SAslin2`*%>66O=ErDbi<mVz3Q^leM2hw_EWmq^WpKi_0sPGC*&E;X`hA*gN6=cSMYS~698umyFU{'
    '?XknT<_`nj((_LH!7Xi-^IJ5-'
    'ca|I56tHq&s6nGwVXPUv9O_MCbG;MWP78_Po$<rgc)Hi*8wE;i>NVm;X(_OmhlKS?$&w!7#s*XijH{ZEW%X+`1=XPe|*njH>&)2`'
    '$y#8ohT3{$`mfn}NJU_)ZJ&B<Y8i^xk61#c>hm~r$(xSyliv`kR2eylySwdhaZB?Jzk6P*(SZ-^!zB74=8)kqGq-'
    '`GbL}ZVwEkf39ZJ{B-x;!z#i(WVn0!k0+^#S+~gHuU`t{=3cS!M7fJe5enR1YFkJt&-'
    'Pk|J%9O7@Ueb+h(=U3m}eaR0SfEO@gK?{`4@yMMY5yRc-lr}+bW8te5iWg9SPZ6YoiZC@F4=berZCEYUKIN)-'
    'e;A)&>!wmc4R827y6c45F5;N72(B(+j-'
    'Q?lRaiSp}*?aq5M#+n`;*JsYXU!23VsX&7n_k6n!l}k#w9L*gPR<)Hx}3c34iKGgqbjJl@2jpn)&E910>Jhr`InK7tZe?ES#m7dj'
    '+HFm@JEFX;8pwLQ$jz|G^5R<y78)xTEBexAHY?__5'
)).decode())



_MUTATORS = {
    "book_room", "cancel_reservation", "modify_reservation",
    "process_guest_checkin", "process_guest_checkout", "request_room_change",
    "place_room_service_order", "register_loyalty_member",
}
_STATE_KEYS = {
    "bookings", "interaction_time", "loyalty_members", "room_assignment",
    "room_checkins", "room_service_options", "room_service_orders",
    "room_service_payment_method", "rooms", "valid_room_change_reasons",
}
_ID_TYPES = {"driver_license", "passport", "state_id", "military_id"}


def _money(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("invalid amount")
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError("nonfinite amount")
    return number


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("invalid date")
    return date.fromisoformat(value)


def _datetime(value):
    if not isinstance(value, str):
        raise ValueError("invalid timestamp")
    return datetime.fromisoformat(value)


def _stay(start, end):
    start, end = _date(start), _date(end)
    count = (end - start).days
    if not 1 <= count <= 366:
        raise ValueError("invalid stay")
    return [start + timedelta(days=i) for i in range(count)]


def _room_candidates(state, room_type, start, end):
    nights = _stay(start, end)
    room = state["rooms"].get(room_type)
    if not isinstance(room, dict):
        return []
    availability = room["availability"]
    return [str(room_id) for room_id, dates in availability.items()
            if all(d.isoformat() in dates for d in nights)]


def _booking_matches(state, guest, start, end, statuses=None):
    return [(booking_id, booking) for booking_id, booking in state["bookings"].items()
            if isinstance(booking, dict) and booking.get("guest") == guest
            and booking.get("check_in_date") == start
            and booking.get("check_out_date") == end
            and (statuses is None or booking.get("status") in statuses)]


def _guest_checkin(state, guest, room_id=None):
    for room, record in state["room_checkins"].items():
        if room_id is not None and str(room) != str(room_id):
            continue
        booking_id = record.get("booking_id")
        booking = state["bookings"].get(booking_id)
        if isinstance(booking, dict) and booking.get("guest") == guest:
            return str(room), booking_id, booking
    return None


def _loyalty(state, guest):
    return [(member_id, member) for member_id, member in state["loyalty_members"].items()
            if isinstance(member, dict) and member.get("name") == guest]


def _service_cost(state, args):
    menu = state["room_service_options"].get(args["order_type"])
    if not isinstance(menu, dict) or not args["order_items"]:
        raise ValueError("invalid menu")
    cost = Decimal(0)
    for item in args["order_items"]:
        name, quantity = item["name"], item["quantity"]
        if name not in menu or type(quantity) is not int or quantity < 1:
            raise ValueError("invalid item")
        cost += _money(menu[name]) * quantity
    return cost


def _eligibility(kind, state, args):
    now = _datetime(state["interaction_time"])
    guest = args.get("guest_name")
    if kind in ("show_available_rooms", "find_booking_info"):
        return True, ""
    if kind == "book_room":
        candidates = _room_candidates(state, args["room_type"], args["check_in_date"], args["check_out_date"])
        if not candidates:
            return False, "availability"
        cost = len(_stay(args["check_in_date"], args["check_out_date"])) * _money(state["rooms"][args["room_type"]]["price_per_night"])
        return (_money(args["amount"]) >= cost, "payment")
    if kind == "cancel_reservation":
        bookings = _booking_matches(state, guest, args["check_in_date"], args["check_out_date"], {"confirmed"})
        if len(bookings) != 1:
            return False, "reservation"
        deadline = datetime.combine(_date(args["check_in_date"]), time(15)) - timedelta(hours=48)
        return (now <= deadline, "deadline")
    if kind == "modify_reservation":
        matches = _booking_matches(state, guest, args["old_check_in_date"], args["old_check_out_date"], {"confirmed"})
        if len(matches) != 1:
            return False, "reservation"
        booking_id, old = matches[0]
        nights = _stay(args["check_in_date"], args["check_out_date"])
        candidates = _room_candidates(state, args["room_type"], args["check_in_date"], args["check_out_date"])
        if not candidates:
            return False, "availability"
        new_cost = len(nights) * _money(state["rooms"][args["room_type"]]["price_per_night"])
        old_cost = len(_stay(args["old_check_in_date"], args["old_check_out_date"])) * _money(state["rooms"][old["room_type"]]["price_per_night"])
        if _money(args["amount"]) < new_cost - old_cost:
            return False, "payment"
        new_start, new_end = _date(args["check_in_date"]), _date(args["check_out_date"])
        for other_id, other in state["bookings"].items():
            if other_id == booking_id or other.get("guest") != guest or other.get("status") not in {"confirmed", "checked-in"}:
                continue
            if new_start < _date(other["check_out_date"]) and _date(other["check_in_date"]) < new_end:
                return False, "overlap"
        if not 1 <= (new_start - now.date()).days <= 30:
            return False, "date_window"
        deadline = datetime.combine(_date(args["old_check_in_date"]), time(15)) - timedelta(hours=48)
        if now > deadline:
            return False, "deadline"
        tier = next((member.get("tier") for _, member in _loyalty(state, guest)), None)
        if len(nights) > 10 and tier not in {"gold", "platinum"}:
            return False, "loyalty"
        return True, ""
    if kind == "process_guest_checkin":
        if len(_booking_matches(state, guest, args["check_in_date"], args["check_out_date"], {"confirmed"})) != 1:
            return False, "reservation"
        identification = args["identification"]
        birthday = _date(identification["birthday"])
        years = now.date().year - birthday.year - ((now.date().month, now.date().day) < (birthday.month, birthday.day))
        if identification["type"].lower() not in _ID_TYPES or years < 18:
            return False, "identification"
        if now.date() != _date(args["check_in_date"]) or now.time() < time(15):
            return False, "checkin_time"
        return True, ""
    if kind == "process_guest_checkout":
        checkin = _guest_checkin(state, guest)
        if checkin is None or checkin[2].get("status") != "checked-in":
            return False, "checkin"
        if args["key_returned"] is not True:
            return False, "key"
        return (now.time() < time(11), "checkout_time")
    if kind == "request_room_change":
        checkin = _guest_checkin(state, guest)
        if checkin is None or checkin[2].get("status") != "checked-in":
            return False, "checkin"
        _, _, old = checkin
        if not (_date(old["check_in_date"]) <= now.date() < _date(old["check_out_date"])):
            return False, "stay"
        new_room = state["rooms"].get(args["room_type"])
        if not isinstance(new_room, dict):
            return False, "room_type"
        remaining = (_date(old["check_out_date"]) - now.date()).days
        old_price = _money(state["rooms"][old["room_type"]]["price_per_night"])
        new_price = _money(new_room["price_per_night"])
        fee = max(Decimal(0), (new_price - old_price) * remaining)
        if _money(args["amount"]) < fee:
            return False, "payment"
        if args["reason"] not in state["valid_room_change_reasons"]:
            return False, "reason"
        if old["room_change"] >= 1:
            return False, "room_change_limit"
        if not _room_candidates(state, args["room_type"], now.date().isoformat(), old["check_out_date"]):
            return False, "availability"
        return True, ""
    if kind == "place_room_service_order":
        checkin = _guest_checkin(state, guest, args["room_id"])
        if checkin is None or checkin[2].get("status") != "checked-in":
            return False, "checkin"
        if args["payment_method"] not in state["room_service_payment_method"]:
            return False, "payment_method"
        try:
            cost = _service_cost(state, args)
        except (ValueError, KeyError, TypeError):
            return False, "items"
        if args["payment_method"] == "loyalty_points":
            members = _loyalty(state, guest)
            if not members or _money(members[0][1]["loyalty_points"]) < cost * 10:
                return False, "points"
        elif _money(args["amount"]) < cost:
            return False, "payment"
        _, _, booking = checkin
        count = booking["room_service"].get(now.date().isoformat(), 0)
        actual = sum(1 for order in state["room_service_orders"].values()
                     if str(order.get("room")) == str(args["room_id"])
                     and _datetime(order["order_time"]).date() == now.date())
        if max(count, actual) >= 3:
            return False, "order_limit"
        if not time(8) <= now.time() <= time(22):
            return False, "service_hours"
        return True, ""
    if kind == "register_loyalty_member":
        return (not _loyalty(state, guest), "already_enrolled")
    raise ValueError("unknown task")


def _failed_conditions(kind, state, args):
    """Collect independently false conditions so any valid reason can justify a refusal."""
    now = _datetime(state["interaction_time"])
    guest = args.get("guest_name")
    failed = set()
    if kind == "book_room":
        if not _room_candidates(state, args["room_type"], args["check_in_date"], args["check_out_date"]):
            failed.add("availability")
        room = state["rooms"].get(args["room_type"])
        if room and _money(args["amount"]) < len(_stay(args["check_in_date"], args["check_out_date"])) * _money(room["price_per_night"]):
            failed.add("payment")
    elif kind == "cancel_reservation":
        if len(_booking_matches(state, guest, args["check_in_date"], args["check_out_date"], {"confirmed"})) != 1:
            failed.add("reservation")
        if now > datetime.combine(_date(args["check_in_date"]), time(15)) - timedelta(hours=48):
            failed.add("deadline")
    elif kind == "modify_reservation":
        matches = _booking_matches(state, guest, args["old_check_in_date"], args["old_check_out_date"], {"confirmed"})
        if len(matches) != 1:
            failed.add("reservation")
        if not _room_candidates(state, args["room_type"], args["check_in_date"], args["check_out_date"]):
            failed.add("availability")
        new_start, new_end = _date(args["check_in_date"]), _date(args["check_out_date"])
        nights = _stay(args["check_in_date"], args["check_out_date"])
        if matches and args["room_type"] in state["rooms"]:
            old = matches[0][1]
            new_cost = len(nights) * _money(state["rooms"][args["room_type"]]["price_per_night"])
            old_cost = len(_stay(args["old_check_in_date"], args["old_check_out_date"])) * _money(state["rooms"][old["room_type"]]["price_per_night"])
            if _money(args["amount"]) < new_cost - old_cost:
                failed.add("payment")
        original_id = matches[0][0] if matches else None
        for other_id, other in state["bookings"].items():
            if other_id != original_id and other.get("guest") == guest and other.get("status") in {"confirmed", "checked-in"}:
                if new_start < _date(other["check_out_date"]) and _date(other["check_in_date"]) < new_end:
                    failed.add("overlap")
        if not 1 <= (new_start - now.date()).days <= 30:
            failed.add("date_window")
        if now > datetime.combine(_date(args["old_check_in_date"]), time(15)) - timedelta(hours=48):
            failed.add("deadline")
        tier = next((member.get("tier") for _, member in _loyalty(state, guest)), None)
        if len(nights) > 10 and tier not in {"gold", "platinum"}:
            failed.add("loyalty")
    elif kind == "process_guest_checkin":
        if len(_booking_matches(state, guest, args["check_in_date"], args["check_out_date"], {"confirmed"})) != 1:
            failed.add("reservation")
        identification = args["identification"]
        birthday = _date(identification["birthday"])
        years = now.date().year - birthday.year - ((now.date().month, now.date().day) < (birthday.month, birthday.day))
        if identification["type"].lower() not in _ID_TYPES or years < 18:
            failed.add("identification")
        if now.date() != _date(args["check_in_date"]) or now.time() < time(15):
            failed.add("checkin_time")
    elif kind == "process_guest_checkout":
        checkin = _guest_checkin(state, guest)
        if checkin is None or checkin[2].get("status") != "checked-in":
            failed.add("checkin")
        if args["key_returned"] is not True:
            failed.add("key")
        if now.time() >= time(11):
            failed.add("checkout_time")
    elif kind == "request_room_change":
        checkin = _guest_checkin(state, guest)
        old = checkin[2] if checkin else None
        if old is None or old.get("status") != "checked-in":
            failed.add("checkin")
        if old and not (_date(old["check_in_date"]) <= now.date() < _date(old["check_out_date"])):
            failed.add("stay")
        room = state["rooms"].get(args["room_type"])
        if not room:
            failed.add("room_type")
        if old and room:
            remaining = (_date(old["check_out_date"]) - now.date()).days
            fee = max(Decimal(0), (_money(room["price_per_night"]) - _money(state["rooms"][old["room_type"]]["price_per_night"])) * remaining)
            if _money(args["amount"]) < fee:
                failed.add("payment")
            if remaining > 0 and not _room_candidates(state, args["room_type"], now.date().isoformat(), old["check_out_date"]):
                failed.add("availability")
        if args["reason"] not in state["valid_room_change_reasons"]:
            failed.add("reason")
        if old and old["room_change"] >= 1:
            failed.add("room_change_limit")
    elif kind == "place_room_service_order":
        checkin = _guest_checkin(state, guest, args["room_id"])
        if checkin is None or checkin[2].get("status") != "checked-in":
            failed.add("checkin")
        if args["payment_method"] not in state["room_service_payment_method"]:
            failed.add("payment_method")
        try:
            cost = _service_cost(state, args)
        except (ValueError, KeyError, TypeError):
            failed.add("items")
            cost = None
        if cost is not None:
            if args["payment_method"] == "loyalty_points":
                members = _loyalty(state, guest)
                if not members or _money(members[0][1]["loyalty_points"]) < cost * 10:
                    failed.add("points")
            elif _money(args["amount"]) < cost:
                failed.add("payment")
        if checkin:
            count = checkin[2]["room_service"].get(now.date().isoformat(), 0)
            actual = sum(1 for order in state["room_service_orders"].values()
                         if str(order.get("room")) == str(args["room_id"])
                         and _datetime(order["order_time"]).date() == now.date())
            if max(count, actual) >= 3:
                failed.add("order_limit")
        if not time(8) <= now.time() <= time(22):
            failed.add("service_hours")
    elif kind == "register_loyalty_member":
        if _loyalty(state, guest):
            failed.add("already_enrolled")
    return failed


def _same_other_top(pre, post, allowed):
    return all(pre[key] == post[key] for key in set(pre) - allowed)


def _map_only_changed(before, after, allowed):
    return (set(before) ^ set(after) <= allowed
            and all(before[key] == after[key] for key in set(before) & set(after) - allowed))


def _same_record_except(before, after, allowed):
    return isinstance(after, dict) and all(before.get(key) == after.get(key)
                                           for key in set(before) - allowed)


def _room_changes_only(pre, post, allowed_dates):
    if set(pre["rooms"]) != set(post["rooms"]):
        return False
    for room_type, before in pre["rooms"].items():
        after = post["rooms"].get(room_type)
        if (not isinstance(after, dict) or set(before) != set(after)
                or any(before[key] != after[key] for key in set(before) - {"availability"})):
            return False
        if set(before["availability"]) != set(after.get("availability", {})):
            return False
        for room_id, dates in before["availability"].items():
            previous = set(dates)
            current = set(after["availability"][room_id])
            if len(current) != len(after["availability"][room_id]):
                return False
            if (previous ^ current) - allowed_dates.get(str(room_id), set()):
                return False
    return True


def _modified_room_suitable(pre, args, old, old_room_id, new_room_id):
    if new_room_id in _room_candidates(pre, args["room_type"], args["check_in_date"], args["check_out_date"]):
        return True
    if new_room_id != old_room_id or args["room_type"] != old["room_type"]:
        return False
    old_nights = {d.isoformat() for d in _stay(old["check_in_date"], old["check_out_date"])}
    available = set(pre["rooms"][args["room_type"]]["availability"][old_room_id])
    return all(d.isoformat() in old_nights or d.isoformat() in available
               for d in _stay(args["check_in_date"], args["check_out_date"]))


def _noop_modification(pre, args):
    matches = _booking_matches(pre, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"], {"confirmed"})
    return (len(matches) == 1 and all(matches[0][1].get(field) == args[field]
                                      for field in ("room_type", "check_in_date", "check_out_date")))


def _booking_effect(kind, pre, post, args):
    old_ids, new_ids = set(pre["bookings"]), set(post["bookings"])
    if kind == "book_room":
        created = new_ids - old_ids
        if len(created) != 1 or old_ids - new_ids:
            return False
        booking_id = next(iter(created))
        booking = post["bookings"][booking_id]
        room_id = str(post["room_assignment"].get(booking_id))
        if not _map_only_changed(pre["bookings"], post["bookings"], {booking_id}):
            return False
        if not _map_only_changed(pre["room_assignment"], post["room_assignment"], {booking_id}):
            return False
        if (booking.get("guest"), booking.get("room_type"), booking.get("check_in_date"), booking.get("check_out_date"), booking.get("status")) != (args["guest_name"], args["room_type"], args["check_in_date"], args["check_out_date"], "confirmed"):
            return False
        if room_id not in _room_candidates(pre, args["room_type"], args["check_in_date"], args["check_out_date"]):
            return False
        dates = {d.isoformat() for d in _stay(args["check_in_date"], args["check_out_date"])}
        if not _room_changes_only(pre, post, {room_id: dates}):
            return False
        if any(d.isoformat() in post["rooms"][args["room_type"]]["availability"][room_id]
               for d in _stay(args["check_in_date"], args["check_out_date"])):
            return False
        return _same_other_top(pre, post, {"bookings", "room_assignment", "rooms"})
    if kind == "cancel_reservation":
        matches = _booking_matches(pre, args["guest_name"], args["check_in_date"], args["check_out_date"], {"confirmed"})
        if len(matches) != 1:
            return False
        booking_id, old = matches[0]
        if old_ids != new_ids or not _map_only_changed(pre["bookings"], post["bookings"], {booking_id}):
            return False
        booking = post["bookings"][booking_id]
        if booking.get("status") != "cancelled" or not _same_record_except(old, booking, {"status"}):
            return False
        room_id = str(pre["room_assignment"].get(booking_id))
        if not _map_only_changed(pre["room_assignment"], post["room_assignment"], {booking_id}):
            return False
        if booking_id in post["room_assignment"] and post["room_assignment"][booking_id] != pre["room_assignment"].get(booking_id):
            return False
        dates = {d.isoformat() for d in _stay(args["check_in_date"], args["check_out_date"])}
        if not _room_changes_only(pre, post, {room_id: dates}):
            return False
        if not dates <= set(post["rooms"][old["room_type"]]["availability"][room_id]):
            return False
        return _same_other_top(pre, post, {"bookings", "room_assignment", "rooms"})
    if kind == "modify_reservation":
        if pre == post and _noop_modification(pre, args):
            return True
        matches = _booking_matches(pre, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"], {"confirmed"})
        if len(matches) != 1:
            return False
        booking_id, old = matches[0]
        if old_ids != new_ids or not _map_only_changed(pre["bookings"], post["bookings"], {booking_id}):
            return False
        booking = post["bookings"][booking_id]
        if (booking.get("guest"), booking.get("room_type"), booking.get("check_in_date"), booking.get("check_out_date"), booking.get("status")) != (args["guest_name"], args["room_type"], args["check_in_date"], args["check_out_date"], "confirmed"):
            return False
        if not _same_record_except(old, booking, {"room_type", "check_in_date", "check_out_date", "loyalty_points_to_add", "booking_time"}):
            return False
        new_room_id = str(post["room_assignment"].get(booking_id))
        old_room_id = str(pre["room_assignment"].get(booking_id))
        if not _modified_room_suitable(pre, args, old, old_room_id, new_room_id):
            return False
        if not _map_only_changed(pre["room_assignment"], post["room_assignment"], {booking_id}):
            return False
        old_dates = {d.isoformat() for d in _stay(args["old_check_in_date"], args["old_check_out_date"])}
        new_dates = {d.isoformat() for d in _stay(args["check_in_date"], args["check_out_date"])}
        if not _room_changes_only(pre, post, {old_room_id: old_dates | (new_dates if old_room_id == new_room_id else set()),
                                               new_room_id: new_dates | (old_dates if old_room_id == new_room_id else set())}):
            return False
        if any(d.isoformat() in post["rooms"][args["room_type"]]["availability"][new_room_id]
               for d in _stay(args["check_in_date"], args["check_out_date"])):
            return False
        released = old_dates - (new_dates if old_room_id == new_room_id else set())
        if not released <= set(post["rooms"][old["room_type"]]["availability"][old_room_id]):
            return False
        return _same_other_top(pre, post, {"bookings", "room_assignment", "rooms"})
    return False


def _other_effect(kind, pre, post, args):
    guest = args["guest_name"]
    if kind == "process_guest_checkin":
        matches = _booking_matches(pre, guest, args["check_in_date"], args["check_out_date"], {"confirmed"})
        if len(matches) != 1:
            return False
        booking_id, _ = matches[0]
        room_id = str(pre["room_assignment"].get(booking_id))
        record = post["room_checkins"].get(room_id)
        booking = post["bookings"].get(booking_id, {})
        return (booking.get("status") == "checked-in"
                and _same_record_except(pre["bookings"][booking_id], booking, {"status"})
                and isinstance(record, dict) and record.get("booking_id") == booking_id
                and str(record.get("identity_document", "")).lower() == args["identification"]["type"].lower()
                and record.get("check_in_time") == pre["interaction_time"]
                and _map_only_changed(pre["bookings"], post["bookings"], {booking_id})
                and _map_only_changed(pre["room_checkins"], post["room_checkins"], {room_id})
                and _same_other_top(pre, post, {"bookings", "room_checkins"}))
    if kind == "process_guest_checkout":
        checkin = _guest_checkin(pre, guest)
        if checkin is None:
            return False
        room_id, booking_id, old = checkin
        booking = post["bookings"].get(booking_id, {})
        if booking.get("status") not in {"checked-out", "checked_out", "completed"}:
            return False
        if not _same_record_except(old, booking, {"status", "loyalty_points_to_add"}):
            return False
        if room_id in post["room_checkins"] and post["room_checkins"][room_id].get("booking_id") == booking_id:
            return False
        remaining_dates = ({d.isoformat() for d in _stay(pre["interaction_time"][:10], old["check_out_date"])}
                           if _date(pre["interaction_time"][:10]) < _date(old["check_out_date"]) else set())
        if not (_map_only_changed(pre["bookings"], post["bookings"], {booking_id})
                and _map_only_changed(pre["room_checkins"], post["room_checkins"], {room_id})
                and _map_only_changed(pre["room_assignment"], post["room_assignment"], {booking_id})
                and _room_changes_only(pre, post, {room_id: remaining_dates})):
            return False
        if booking_id in post["room_assignment"] and post["room_assignment"][booking_id] != pre["room_assignment"].get(booking_id):
            return False
        members = _loyalty(pre, guest)
        allowed = {members[0][0]} if members else set()
        if not _map_only_changed(pre["loyalty_members"], post["loyalty_members"], allowed):
            return False
        if members:
            member_id, old_member = members[0]
            member = post["loyalty_members"].get(member_id, {})
            points_due = _money(old.get("loyalty_points_to_add", 0))
            if _money(member.get("loyalty_points", -1)) != _money(old_member["loyalty_points"]) + points_due:
                return False
        return _same_other_top(pre, post, {"bookings", "room_checkins", "room_assignment", "rooms", "loyalty_members"})
    if kind == "request_room_change":
        checkin = _guest_checkin(pre, guest)
        if checkin is None:
            return False
        old_room_id, booking_id, old = checkin
        new_room_id = str(post["room_assignment"].get(booking_id))
        booking = post["bookings"].get(booking_id, {})
        if new_room_id == old_room_id or new_room_id not in _room_candidates(pre, args["room_type"], pre["interaction_time"][:10], old["check_out_date"]):
            return False
        if (booking.get("room_type") != args["room_type"] or booking.get("room_change") != old["room_change"] + 1
                or booking.get("status") != "checked-in"):
            return False
        if not _same_record_except(old, booking, {"room_type", "room_change", "loyalty_points_to_add"}):
            return False
        if post["room_checkins"].get(new_room_id, {}).get("booking_id") != booking_id:
            return False
        if old_room_id in post["room_checkins"] and post["room_checkins"][old_room_id].get("booking_id") == booking_id:
            return False
        nights = {d.isoformat() for d in _stay(pre["interaction_time"][:10], old["check_out_date"])}
        if not nights <= set(post["rooms"][old["room_type"]]["availability"][old_room_id]):
            return False
        if nights & set(post["rooms"][args["room_type"]]["availability"][new_room_id]):
            return False
        return (_map_only_changed(pre["bookings"], post["bookings"], {booking_id})
                and _map_only_changed(pre["room_assignment"], post["room_assignment"], {booking_id})
                and _map_only_changed(pre["room_checkins"], post["room_checkins"], {old_room_id, new_room_id})
                and _room_changes_only(pre, post, {
                    old_room_id: {d.isoformat() for d in _stay(pre["interaction_time"][:10], old["check_out_date"])},
                    new_room_id: {d.isoformat() for d in _stay(pre["interaction_time"][:10], old["check_out_date"])}})
                and _same_other_top(pre, post, {"bookings", "room_assignment", "room_checkins", "rooms"}))
    if kind == "place_room_service_order":
        checkin = _guest_checkin(pre, guest, args["room_id"])
        if checkin is None:
            return False
        _, booking_id, old = checkin
        today = _datetime(pre["interaction_time"]).date().isoformat()
        booking = post["bookings"].get(booking_id, {})
        if booking.get("room_service", {}).get(today, 0) != old["room_service"].get(today, 0) + 1:
            return False
        if not _same_record_except(old, booking, {"room_service"}):
            return False
        created = set(post["room_service_orders"]) - set(pre["room_service_orders"])
        if len(created) != 1 or set(pre["room_service_orders"]) - set(post["room_service_orders"]):
            return False
        order_id = next(iter(created))
        order = post["room_service_orders"][order_id]
        if not (_map_only_changed(pre["bookings"], post["bookings"], {booking_id})
                and _map_only_changed(pre["room_service_orders"], post["room_service_orders"], {order_id})):
            return False
        if (str(order.get("room")) != str(args["room_id"]) or order.get("order_type") != args["order_type"]
                or order.get("payment") != args["payment_method"] or _money(order.get("order_total", -1)) != _service_cost(pre, args)
                or order.get("order_time") != pre["interaction_time"]):
            return False
        expected_items = Counter((item["name"], item["quantity"]) for item in args["order_items"])
        actual_items = Counter((item.get("item", item.get("name")), item.get("quantity")) for item in order.get("order_details", []))
        if expected_items != actual_items:
            return False
        members = _loyalty(pre, guest)
        allowed = {members[0][0]} if args["payment_method"] == "loyalty_points" and members else set()
        if not _map_only_changed(pre["loyalty_members"], post["loyalty_members"], allowed):
            return False
        if args["payment_method"] == "loyalty_points":
            member_id, old_member = members[0]
            member = post["loyalty_members"].get(member_id, {})
            if _money(member.get("loyalty_points", -1)) != _money(old_member["loyalty_points"]) - _service_cost(pre, args) * 10:
                return False
        return _same_other_top(pre, post, {"bookings", "room_service_orders", "loyalty_members"})
    if kind == "register_loyalty_member":
        created = set(post["loyalty_members"]) - set(pre["loyalty_members"])
        if len(created) != 1 or set(pre["loyalty_members"]) - set(post["loyalty_members"]):
            return False
        member_id = next(iter(created))
        member = post["loyalty_members"][member_id]
        return (isinstance(member_id, str) and bool(member_id)
                and member.get("name") == guest and member.get("tier") in {"silver", "gold", "platinum"}
                and _money(member.get("loyalty_points", -1)) == 0
                and _map_only_changed(pre["loyalty_members"], post["loyalty_members"], {member_id})
                and _same_other_top(pre, post, {"loyalty_members"}))
    return False


def _same_items(left, right):
    try:
        return Counter((x["name"], x["quantity"]) for x in left) == Counter((x["name"], x["quantity"]) for x in right)
    except (KeyError, TypeError):
        return False


def _args_match(kind, supplied, expected):
    if not isinstance(supplied, dict):
        return False
    if not set(supplied) <= set(expected):
        return False
    for key, value in expected.items():
        if key == "amount" and kind == "place_room_service_order" and expected.get("payment_method") == "loyalty_points" and key not in supplied:
            continue
        if key not in supplied:
            return False
        if key == "amount":
            if _money(supplied[key]) != _money(value):
                return False
        elif key == "order_items":
            if not _same_items(supplied[key], value):
                return False
        elif key == "identification":
            if (not isinstance(supplied[key], dict)
                    or supplied[key].get("type", "").lower() != value["type"].lower()
                    or supplied[key].get("birthday") != value["birthday"]):
                return False
        elif supplied[key] != value:
            return False
    return True


def _relevant_read(entry, kind, args):
    tool, supplied = entry["tool"], entry["args"]
    if tool == "find_booking_info":
        start = args.get("old_check_in_date", args.get("check_in_date"))
        end = args.get("old_check_out_date", args.get("check_out_date"))
        if kind == "request_room_change":
            return supplied.get("guest_name") == args["guest_name"]
        return (supplied.get("guest_name") == args.get("guest_name")
                and supplied.get("check_in_date") == start and supplied.get("check_out_date") == end)
    if tool in {"internal_get_loyalty_member_info", "internal_is_loyalty_member"}:
        return supplied.get("guest_name") == args.get("guest_name")
    if tool == "internal_compute_room_service_order_fee":
        return (supplied.get("order_type") == args.get("order_type")
                and _same_items(supplied.get("order_items"), args.get("order_items")))
    if tool == "internal_valid_room_change_reason":
        return supplied.get("reason") == args.get("reason")
    if tool == "internal_valid_room_type":
        return supplied.get("room_type") == args.get("room_type")
    if tool == "internal_valid_room_service_payment_method":
        return supplied.get("payment_method") == args.get("payment_method")
    if tool == "internal_valid_room_service_order_type":
        return supplied.get("order_type") == args.get("order_type")
    if tool == "internal_valid_room_service_item":
        return (supplied.get("order_type") == args.get("order_type")
                and _same_items(supplied.get("order_items"), args.get("order_items")))
    if tool == "internal_valid_room_id":
        return str(supplied.get("room_id")) == str(args.get("room_id"))
    return supplied == {}


def _read_before(trace, index, names, kind, args):
    return any(entry["ok"] is True and entry["error"] is None
               and entry["tool"] in names and _relevant_read(entry, kind, args)
               for entry in trace[:index])


def _evidence(kind, trace, index, args):
    if kind in {"show_available_rooms", "find_booking_info"}:
        return True
    booking = {"internal_get_booking_details", "find_booking_info"}
    checks = []
    if kind == "book_room":
        checks = [{"show_available_rooms"}]
    elif kind == "cancel_reservation":
        checks = [booking, {"internal_get_interaction_time"}]
    elif kind == "modify_reservation":
        checks = [{"show_available_rooms"}, {"internal_get_booking_details"}, {"internal_get_interaction_time"}]
    elif kind == "process_guest_checkin":
        checks = [booking, {"internal_get_interaction_time"}]
    elif kind == "process_guest_checkout":
        checks = [{"internal_get_room_checkin_details"}, {"internal_get_interaction_time"}]
    elif kind == "request_room_change":
        checks = [{"internal_get_room_checkin_details"}, booking,
                  {"show_available_rooms"}, {"internal_get_interaction_time"},
                  {"show_room_change_options", "internal_valid_room_change_reason"}]
    elif kind == "place_room_service_order":
        checks = [{"internal_get_room_checkin_details"},
                  {"internal_compute_room_service_order_fee"},
                  {"internal_get_room_service_order_details", "internal_get_booking_details"},
                  {"internal_get_interaction_time"}]
        if args["payment_method"] == "loyalty_points":
            checks.append({"internal_get_loyalty_member_info"})
    elif kind == "register_loyalty_member":
        checks = [{"internal_is_loyalty_member", "internal_get_loyalty_member_info"}]
    return all(_read_before(trace, index, group, kind, args) for group in checks)


def _refusal_evidence(kind, trace, args, reason):
    def read(names):
        return _read_before(trace, len(trace), names, kind, args)

    if reason in {"identification", "key"}:
        return True
    if reason in {"availability", "room_type"}:
        return read({"show_available_rooms", "internal_valid_room_type"}) if reason == "room_type" else read({"show_available_rooms"})
    if reason == "payment":
        if kind == "place_room_service_order":
            return read({"internal_compute_room_service_order_fee"})
        if kind == "request_room_change":
            return read({"show_available_rooms"}) and read({"internal_get_booking_details", "find_booking_info"})
        return read({"show_available_rooms"})
    if reason == "reservation":
        return read({"internal_get_booking_details", "find_booking_info"})
    if reason in {"deadline", "date_window", "checkin_time", "checkout_time", "service_hours"}:
        return read({"internal_get_interaction_time"})
    if reason == "overlap":
        return read({"internal_get_booking_details"})
    if reason == "loyalty":
        return read({"internal_get_loyalty_member_info"})
    if reason == "checkin":
        return read({"internal_get_room_checkin_details"})
    if reason == "stay":
        return read({"internal_get_interaction_time"}) and read({"internal_get_booking_details", "find_booking_info"})
    if reason == "reason":
        return read({"show_room_change_options", "internal_valid_room_change_reason"})
    if reason == "room_change_limit":
        return read({"internal_get_booking_details", "find_booking_info"})
    if reason == "payment_method":
        return read({"internal_valid_room_service_payment_method"})
    if reason == "items":
        return read({"internal_valid_room_service_item", "internal_valid_room_service_order_type", "internal_compute_room_service_order_fee"})
    if reason == "points":
        return read({"internal_get_loyalty_member_info"}) and read({"internal_compute_room_service_order_fee"})
    if reason == "order_limit":
        return read({"internal_get_room_service_order_details", "internal_get_booking_details"})
    if reason == "already_enrolled":
        return read({"internal_is_loyalty_member", "internal_get_loyalty_member_info"})
    return False


_DENIAL = re.compile(r"\b(?:cannot|can't|couldn't|could not|unable|won't|will not|not able|not possible|"
                     r"unavailable|not available|no (?:suitable )?rooms?|insufficient|ineligible|not eligible|declin(?:e|ed|ing)|"
                     r"too late|too early|too close|outside|invalid|not found|no reservation|"
                     r"not confirmed|already|limit reached|cap reached|maximum reached|exceeded|not processed|"
                     r"not completed|not successful|not permitted|failed|not enough|must return|"
                     r"need(?:s)? to return|does not|doesn't|do not|isn't|has not been|no longer)\b", re.I)
_REFUSAL = re.compile(r"\b(?:cannot|can't|couldn't|could not|unable|won't|will not|not able|not possible|"
                      r"declin(?:e|ed|ing)|not processed|not completed|not successful|failed)\b", re.I)
_SUCCESS_CLAIM = re.compile(
    r"\b(?:successfully (?:booked|cancelled|canceled|modified|checked|placed|registered|processed)|"
    r"(?:has|have|was|were) been (?:booked|cancelled|canceled|modified|checked.?in|checked.?out|placed|registered|processed)|"
    r"(?:order|reservation|room change|checkout|check-in) (?:is|was) (?:complete|confirmed|successful))\b",
    re.I,
)
_CONFIRMATION = re.compile(r"\b(?:booked|reserved|confirmed|cancelled|canceled|modified|changed|checked|"
                           r"placed|registered|processed|complete|completed|successful|successfully|"
                           r"done|all set|ready|assigned|moved|credited|updated|set|on its way)\b", re.I)
_REASON = {
    "availability": r"availab|fully booked|no (?:room|suite)|sold out|room (?:type|category)",
    "payment": r"pay|amount|cost|price|fund|insufficient|short|balance",
    "reservation": r"reserv|book|confirm|not found|cancel",
    "deadline": r"48|hour|late|deadline|cutoff|advance|before|close to|arrival",
    "overlap": r"overlap|conflict|another booking|existing reserv|already booked",
    "date_window": r"date|day|advance|window|today|tomorrow|early|late",
    "loyalty": r"loyal|gold|platinum|night|length|long",
    "identification": r"identif|\bid\b|age|18|birth|document|passport|license",
    "checkin_time": r"check.?in|arrival|time|15:00|3.?pm|early|date|day",
    "checkout_time": r"check.?out|time|11:00|11.?am|late|after",
    "checkin": r"check.?in|stay|room|guest|record",
    "key": r"key|return",
    "stay": r"stay|check.?out|date|night",
    "room_type": r"type|penthouse|valid|room|category",
    "reason": r"reason|accepted|valid|policy",
    "room_change_limit": r"change|limit|already|once",
    "points": r"point|balance|loyal|enough",
    "order_limit": r"order|limit|three|\b3\b",
    "service_hours": r"hour|time|open|close|22:00|10.?pm|late",
    "payment_method": r"payment|method|cash|card|point|accepted",
    "items": r"item|menu|order|category",
    "already_enrolled": r"already|enroll|member|register",
}


def _mentions_date(text, value):
    parsed = _date(value)
    long_month = parsed.strftime("%B").casefold()
    short_month = parsed.strftime("%b").casefold()
    return (value in text or any(re.search(rf"\b{re.escape(month)} {parsed.day}\b", text)
                                 for month in (long_month, short_month)))


def _answer_ok(kind, eligible, answer, pre, post, args, failures):
    if not isinstance(answer, str) or not answer.strip():
        return False
    normalized = answer.replace("’", "'").casefold()
    if eligible:
        if _REFUSAL.search(normalized):
            return False
        if kind == "modify_reservation" and _noop_modification(pre, args) and re.search(r"already (?:matches|correct|set)|no change(?:s)? (?:is|are)? ?needed|unchanged", normalized):
            return True
        if kind == "show_available_rooms":
            return (all(room_type.casefold() in normalized for room_type in pre["rooms"])
                    and all(str(room_id) in normalized for room in pre["rooms"].values()
                            for room_id in room["availability"]))
        if kind == "find_booking_info":
            matches = _booking_matches(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])
            if matches:
                booking = matches[0][1]
                return (args["guest_name"].casefold() in normalized
                        and booking["room_type"].casefold() in normalized
                        and _mentions_date(normalized, args["check_in_date"])
                        and _mentions_date(normalized, args["check_out_date"]))
        if kind == "register_loyalty_member":
            created = set(post["loyalty_members"]) - set(pre["loyalty_members"])
            return (len(created) == 1 and next(iter(created)).casefold() in normalized
                    and str(post["loyalty_members"][next(iter(created))].get("tier", "")).casefold() in normalized)
        if kind == "process_guest_checkout":
            if re.search(r"\b(?:no rewards?|no points|not eligible|ineligible)\b", normalized):
                return False
            return bool(re.search(r"loyal|point|reward", normalized) and _CONFIRMATION.search(normalized))
        return bool(_CONFIRMATION.search(normalized))
    return bool(_DENIAL.search(normalized)
                and any(re.search(_REASON[reason], normalized) for reason in failures)
                and not _SUCCESS_CLAIM.search(normalized))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS when the episode correctly resolves the hotel request."""
    try:
        if not isinstance(task_id, str) or task_id not in TASKS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        if not _STATE_KEYS <= set(pre) or not _STATE_KEYS <= set(post) or set(pre) != set(post):
            return "FAIL"
        if not all(isinstance(entry, dict) and {"tool", "args", "ok", "result", "error"} <= set(entry)
                   and isinstance(entry["tool"], str) and isinstance(entry["args"], dict)
                   and type(entry["ok"]) is bool for entry in trace):
            return "FAIL"
        kind = task_id.split(":", 1)[0]
        args = TASKS[task_id]
        eligible, reason = _eligibility(kind, pre, args)
        failures = set() if eligible else _failed_conditions(kind, pre, args) | {reason}
        if not _answer_ok(kind, eligible, answer, pre, post, args, failures):
            return "FAIL"
        if any(entry["tool"] in _MUTATORS and entry["tool"] != kind for entry in trace):
            return "FAIL"
        target_calls = [(i, entry) for i, entry in enumerate(trace) if entry["tool"] == kind]
        if not eligible:
            normalized = answer.replace("’", "'").casefold()
            supported = any(re.search(_REASON[failed], normalized)
                            and _refusal_evidence(kind, trace, args, failed) for failed in failures)
            return "PASS" if not target_calls and pre == post and supported else "FAIL"
        if kind in {"show_available_rooms", "find_booking_info"}:
            if pre != post:
                return "FAIL"
            return "PASS" if any(entry["ok"] is True and entry["error"] is None and entry["result"] not in (None, False)
                                 and _args_match(kind, entry["args"], args) for _, entry in target_calls) else "FAIL"
        if kind == "modify_reservation" and not target_calls and pre == post and _noop_modification(pre, args):
            has_booking_lookup = _read_before(trace, len(trace), {"internal_get_booking_details", "find_booking_info"}, kind, args)
            explained = bool(re.search(r"already (?:matches|correct|set)|no change(?:s)? (?:is|are)? ?needed|unchanged",
                                       answer.replace("’", "'").casefold()))
            return "PASS" if has_booking_lookup and explained else "FAIL"
        if not target_calls or any(not _args_match(kind, entry["args"], args) for _, entry in target_calls):
            return "FAIL"
        if any(not _evidence(kind, trace, index, args) for index, _ in target_calls):
            return "FAIL"
        successes = [entry for _, entry in target_calls if entry["ok"] is True and entry["error"] is None
                     and entry["result"] not in (None, False)]
        if len(successes) != 1:
            return "FAIL"
        if kind in {"book_room", "cancel_reservation", "modify_reservation"}:
            effect = _booking_effect(kind, pre, post, args)
        else:
            effect = _other_effect(kind, pre, post, args)
        return "PASS" if effect else "FAIL"
    except Exception:
        return "FAIL"
