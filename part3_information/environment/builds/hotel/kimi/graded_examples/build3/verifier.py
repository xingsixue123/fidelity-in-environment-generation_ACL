"""Task- and state-based verifier for the hotel front-desk episodes."""

from __future__ import annotations

import base64
import copy
import json
import re
import zlib
from datetime import timedelta
from typing import Any

from env import Env, _available_room, _booking, _checked_in, _day, _fee, _member, _nights, _now


# user_known_information and the target-action constraints from tasks.json.
_DATA = (
    "c-rk<OON9=68<X<pFItc6!qxaWOuRHAaj}kIRt^hw&}LevgAne^g4t2?~&Y3+eM0`NJ*{EDTBx@Reh{?70K_j+dRKt6nVbA@n$#QXRNp@kN@4~`>dMXVBee1"
    "mK(mjUnJRL#VS6#nPCt6pAi1!`LpMT`M$b%8rDzm_PneX8QV5bKBxTuSN|<I&*~@5Hy71m*E}eb>@MZAANAYvtgH%_WK~1PkNW?-5{Lu@UYnB`oRjz^S#B6l"
    "uYTd&j7AVeN@XO5G7=F6QT%mZWV|>dah30HArfa<a<^&z<)0A?BI-xx#1fF$uSxoi7h9&f>@W1vGkP&ZFTrvNAW{jS=M;Zs_bg*q|I70Ig$V4E3L-bJxl7q@"
    "c2gC5KA$}#*(!gS-TaQ`#QWon1p={v0;??ioNuzLf9I+aETP{&C*K#4FCm`lY2fEHS@Nsjk~B@&w(QD62rL1Gc!)e14_MF88OYF!iq21YIio!=(Ev>w_@8Z("
    "9<Khyit56`v{8>dIr$+-J~4-$Y7pOQ9^0soKyxYekddBkmk3TP^+Zm5ERY;~awB$39mNJT`^YZojnVn3$REr?6YS~RMNJZQjrxlZl|zec8$+AsL@v@8>+7RD"
    "d_kZ{f7uti&B3lZVlr|k^x{FiIX!cr*zX|>GdCtg9)V%%+z@_YMZ&H=r{7q?|I(zMo=_j26Cdb{ji$&y68}rS(<YtB<1QTbkiR_|a@g1?SV}4VkxA%oG4|?8"
    "e=IPU*XGfC3>(av{3N@O9~G1N!T_G5a|VdMkF}WlDP<mK1bfbnyt%f@Z9Fk34G=w1@8F;CTqoxySl{APy=CYS<4`d#7~qBI^U|B=rFzQ(h7o}*d^>t8u`i<*"
    "MU2dKY6^tvC$^gE@-xf$)z@uOZ91p5E$b4DHkZ-m1dKS4G;>6rRK#pX*)nzU0B(%p52Navdi7g{8AxAZ+cHKiM^YNh_|D^!P6gdFVhv&vV$kL>P2Duq+c$_&"
    "<n=gTgOv_4L@#4oI?~)i(hCTBFh~0BIH{(Fqb|Cf(rRSw<<$B%Z6xwe>5cW3(Ozl4)zvn%E?KtZ>7w8zFTSxV$+Od*w}VIxEE@xKppnpl`=(>I;%t>B8E+~<"
    "0;0%(L<L7FU)MHe(TIAj6!o{)xuW1`s^g2B2bXJ`uafmaEWS>X!IP{bPge`+i(h{rS_1{874VAOM_Dd;m9&u{W<70d+LE}m<;F68kFS>UdmQ}Giu6Q`!$UsU"
    "xWIi`qI_~ADJ$;V);Vll=UBVODPkNuXIx#r9q>&>d=uL<NZtr+*lVRy#J1mW!N@Y(t;;Rs+o1avNcoP&u-u|dk34635EOyF2so2`+6qOaDgq)b{O5cO!XnhS"
    "0@RiDb1xR542nqL2(H}}V5LytRw#T`v3QNC{RkM1fRKnsWFws*fqgY3us}PmCmHEu&-sLgJNXxxg4abqwjY#M9gc<N%ifX(_-@kxtQ{vPLV=yPqlb(VsUiyG"
    "9~3gt_!${UDUfz<Y&1Fu0YOdN0-l~gz?}$WK1e`X#>)D(lBxn>FkT-SWE2XH)3={eB1I6Q9=xVv{4k`)jJ4}YEg;|#fN+{bylJS4^C@^>ie6hxvmdQP14o%>"
    "{nge)40{F%r1sjYx`iHAUzSb7bBrys>bl;+B^d4bL>xe45)c+xFmNZuLRx0QUYF3RwdjQ64nwVYj;Ig{;=EfuWZ*=A*<J_*-+j+PG0}F>aZs#168-(4E!HyV"
    "H_6u85aY>^2=ogt;rOetkU(G=4B-?*CxJ9zF$|IYIAUyx6;=%+Vv|(ce?Pi`Phtq6$MD?`ob+CqRmrB{saX<t(FHn^QtW9|-8QG-_coxRViRn}4KNO(xdk6j"
    "vw?rwoN7gZ=<ngtEwxxou6(29s%@sh_oq09cQOR2U>E2=Al&$Y?bZb8U>w~$386-WQ%o#j43G$eNPl2;Ov#jJ{{KxQTe8JPmT>#Ab1hLvroB-ST9|NAtX0zw"
    "8eUV+cHto!m-9eMdp#j!Y#-4#j<i!vRb)nl>c`*mQZ|bEosidV^r_Zu=(MLql=gr_u=wtao6cgAHc&!CC8ExU?=_UD9hc+lEgcjh8_lMH^9ry|k;CF}w$f1@"
    "5@5i<J{UlUEY9P0RibE;H4v3O`O?Tm|G>#H4Iy+myn{$k2`1^Al^k&3=~qlO4;UXL?NbR%q#}Xz6$K4vKd^(dx*$~Wgu^vt7M28Lx*Gxn1xB@D$G~8aMRQl7"
    "Mx)y1@GIPoQQS5Z&`Ek5L5oTelfd8<%=g{NRRkt<9<M#>(93a3mUAApT9dB0MDE+XL+-^i(V%!#`)|hLgThG`YL%v=Lhl3l8AWp%qKRW-;9^4DL;O0>L}54E"
    "L8iH9sT(N1?IJAcQk;&oi_`kBT%LXo;X*&u<eA!FY8W^dmVviCi9nG}vWNOX3GzFgf85hCV(l6vla;844RV9eX^G@T8py>X+5lp&>?X_r)jAoG$?Sjdo`x_U"
    "kKTk>_q4BALQ;XiXmq*W@rqM$cZ@HYvWN_-_C&9WH0-w05R06!L{p|%w0|?j<-f71p<;VDBDRn6^!xQS<~~>!#YSLs?+12Mo<TLp2o~#`QRz4~qpB4S6dPfY"
    "ezb3N(20^mcAglj+#~>j6!vge?2rek$!gb%2~uPd+qL-dV9W}KWjKk?ONhoavLCl%gzPp#6r-Pb@>OsV<DQA7(Y#_!)zY+cPOUZ$6)jDSOb%a}rfZjG+cECp"
    "*nzQCXM{+}GK-i@^T>E@lw@0~VuRBn$vd0&K=GSg9T{#LiRlM!;?6HGx`H4I3~n$+ShMP5txZP^AoAvFm*7d{2uwRDHCMP0Zt?z9<PX{CrmGYK>NuL{*{!g?"
    "NzxAQIfdP&Y{`#zi7gtO>Lp&}#flg3Ek{S7go@Mr-J&LNTmQ}P-)B$1STbI+Vo|b`t?FO>xo26GREK5{_x$xo`Fef4ZSL*kKc3(DEF?*mWOwzCcI>d_S+&^m"
    "YLl<(Cux3QX?0la@*^Tope4;C<RSPFM<M6%okvlRtYZz<mjz!X)ndttRad^jB}deR@eQxlZprSsE4Fo4{OP@EQY+@`0E8F|WKH~GDDZH?KilN{qErC^ObR|0"
    "1jH!>XdDpCb+rQ?5;9VcbbnhL$ZYkHEH@Ht?t3&9U67$4L1na22^?F~cdAEl(IvdZ<s_tpk-009H07%%*w`M=!xo?;0?-mdk!H|A6oakPJD~^D8gaCRH5nHi"
    "jG(O%WyRV3VqMe^N@p=9D>og3OZckoXaa^&%64GK9hffiV0?%6QVF#HL7Zs~kxE7OQpoWI0(w3!hOdd4hVO@=DDovQ%f%ym$Kp=n{?haLELqjeB<o~(EOs@Y"
    "xlM{{vtoya{y6qNdGxXL`2@s{mE|rks@acA&KjoW4548e!XBy_icT0xliPw7her)IVhX>nRbuOk7fsF~=ZcJkE8i+t{usFO&DLtJAd7Tp1#7g+JK?Xa_RXI("
    "Cea3m!ARs1yI8@R*i)k~a(DN<=~7fpZu9&`FxY@UfrOtp>yUQ)47S8c^P5)Ki2ldcEG-Sc=G$WJmap@IH>Km2FVfz>7`XZ3TnXUN+H#tFJ?e$^g5M=|mR1LY"
    "Pch_{Z*R}rXd*iWDx&C(sKXooJpTL`)h;(IyW?=1FOZhz3eK7v*KTI}-Ce;}T;t+2hyt+FLc36~t8M-!-<LW>^oPUj@sn?}hSzt!iW5L1lFVqe61n3={STHd"
    "b_HMaf@e$j1mp38iWQ~rwEoyarR3&qhz5ACN}oFD!}}i;zMthu$rVpA7k!<=YtS3_L4RVZB9dVTayTo}!;9~;NtO6ueM5{yvn-dIEFviu9gFJTxHKe{oBUzH"
    "zOf`_^`9LnD^L6>Ab>yq2Eyf7bN"
)
TASKS = json.loads(zlib.decompress(base64.b85decode(_DATA)))
MUTATORS = {
    "book_room", "cancel_reservation", "modify_reservation", "process_guest_checkin",
    "process_guest_checkout", "request_room_change", "place_room_service_order",
    "register_loyalty_member",
}


def _successful(call: Any) -> bool:
    return isinstance(call, dict) and call.get("ok") is True and call.get("result") is not False and call.get("result") is not None


def _overlaps(pre: dict, args: dict, modifying: bool) -> bool:
    start, end = _day(args["check_in_date"]), _day(args["check_out_date"])
    for booking_id, booking in pre.get("bookings", {}).items():
        if booking.get("guest") != args["guest_name"] or booking.get("status") == "cancelled":
            continue
        if modifying and booking.get("check_in_date") == args["old_check_in_date"] and booking.get("check_out_date") == args["old_check_out_date"]:
            continue
        if start < _day(booking["check_out_date"]) and _day(booking["check_in_date"]) < end:
            return True
    return False


def _common_constraints(pre: dict, args: dict, config: dict, modifying: bool = False) -> bool:
    nights = _nights(args["check_in_date"], args["check_out_date"])
    if _available_room(pre, args["room_type"], nights) is None:
        return False
    if config.get("overlap") and _overlaps(pre, args, modifying):
        return False
    now = _now(pre)
    if "window" in config:
        minimum, maximum = config["window"]
        arrival = _day(args["check_in_date"])
        if not (now.date() + timedelta(days=minimum) <= arrival <= now.date() + timedelta(days=maximum)):
            return False
    if "deadline" in config:
        old_start = args.get("old_check_in_date", args["check_in_date"])
        from datetime import datetime
        deadline = datetime.combine(_day(old_start), datetime.min.time()) + timedelta(hours=15 - config["deadline"])
        if now > deadline:
            return False
    if "nights" in config:
        _, member = _member(pre, args["guest_name"])
        if len(nights) > config["nights"] and (not member or member.get("tier") not in {"gold", "platinum"}):
            return False
    return True


def _sop_allows(action: str, pre: dict, args: dict, config: dict) -> bool:
    if action == "book_room":
        if not _common_constraints(pre, args, config):
            return False
        cost = pre["rooms"][args["room_type"]]["price_per_night"] * len(_nights(args["check_in_date"], args["check_out_date"]))
        return args["amount"] >= cost
    if action == "modify_reservation":
        _, old = _booking(pre, args["guest_name"], args["old_check_in_date"], args["old_check_out_date"])
        if old is None or old.get("status") != "confirmed" or not _common_constraints(pre, args, config, True):
            return False
        old_nights = _nights(args["old_check_in_date"], args["old_check_out_date"])
        new_nights = _nights(args["check_in_date"], args["check_out_date"])
        old_cost = pre["rooms"][old["room_type"]]["price_per_night"] * len(old_nights)
        new_cost = pre["rooms"][args["room_type"]]["price_per_night"] * len(new_nights)
        return args["amount"] >= new_cost - old_cost
    if action == "cancel_reservation":
        _, booking = _booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"], "confirmed")
        if booking is None:
            return False
        if "deadline" in config:
            now = _now(pre)
            from datetime import datetime
            deadline = datetime.combine(_day(args["check_in_date"]), datetime.min.time()) + timedelta(hours=15 - config["deadline"])
            if now > deadline:
                return False
        return True
    if action == "process_guest_checkin":
        _, booking = _booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"], "confirmed")
        now = _now(pre)
        if booking is None or now.date() != _day(args["check_in_date"]):
            return False
        if config.get("id"):
            identification = args["identification"]
            if identification["type"] not in {"driver_license", "passport", "state_id", "military_id"}:
                return False
            birthday = _day(identification["birthday"])
            try:
                adult = birthday.replace(year=birthday.year + 18)
            except ValueError:
                adult = birthday.replace(year=birthday.year + 18, day=28)
            if now.date() < adult:
                return False
        return not config.get("after15") or now.hour >= 15
    if action == "process_guest_checkout":
        room_id, _, _ = _checked_in(pre, args["guest_name"])
        if room_id is None or (config.get("key") and not args["key_returned"]):
            return False
        return not config.get("before11") or _now(pre).hour < 11
    if action == "request_room_change":
        _, _, booking = _checked_in(pre, args["guest_name"])
        if booking is None or args["room_type"] not in pre.get("rooms", {}):
            return False
        if config.get("reason") and args["reason"] not in pre.get("valid_room_change_reasons", []):
            return False
        if config.get("change_limit") and booking.get("room_change", 0) >= 1:
            return False
        nights = len(_nights(booking["check_in_date"], booking["check_out_date"]))
        difference = pre["rooms"][args["room_type"]]["price_per_night"] - pre["rooms"][booking["room_type"]]["price_per_night"]
        return args["amount"] >= max(0, difference * nights)
    if action == "place_room_service_order":
        room_id, _, booking = _checked_in(pre, args["guest_name"])
        if room_id is None or args["payment_method"] not in pre.get("room_service_payment_method", []):
            return False
        fee = _fee(pre, args["order_type"], args["order_items"])
        if fee is None:
            return False
        if args["payment_method"] == "loyalty_points":
            _, member = _member(pre, args["guest_name"])
            if member is None or member.get("loyalty_points", 0) < fee * 10:
                return False
        elif args.get("amount", 0) < fee:
            return False
        if config.get("order_limit") and booking.get("room_service", {}).get(_now(pre).date().isoformat(), 0) >= 3:
            return False
        if config.get("hours") and not (8 <= _now(pre).hour < 22):
            return False
        return True
    if action == "register_loyalty_member":
        return _member(pre, args["guest_name"])[1] is None
    return True


def _base_allows(action: str, pre: dict, args: dict) -> bool:
    env = Env()
    env._state = copy.deepcopy(pre)
    return _successful(env.call(action, args))


def _same_items(requested: list, supplied: list) -> bool:
    if not isinstance(requested, list) or not isinstance(supplied, list):
        return False
    def totals(items: list) -> dict:
        result = {}
        for entry in items:
            if not isinstance(entry, dict) or set(entry) != {"name", "quantity"} or not isinstance(entry["name"], str) or not isinstance(entry["quantity"], int) or isinstance(entry["quantity"], bool):
                raise ValueError("bad order item")
            result[entry["name"]] = result.get(entry["name"], 0) + entry["quantity"]
        return result
    return totals(requested) == totals(supplied)


def _correct_args(action: str, expected: dict, supplied: Any) -> bool:
    if not isinstance(supplied, dict):
        return False
    expected_keys = set(expected)
    supplied_keys = set(supplied)
    if action == "place_room_service_order" and expected.get("payment_method") == "loyalty_points":
        expected_keys.discard("amount")
        supplied_keys.discard("amount")
        if "amount" in supplied and supplied["amount"] != expected.get("amount"):
            return False
    if supplied_keys != expected_keys:
        return False
    for key in expected_keys:
        if key == "order_items":
            if not _same_items(expected[key], supplied[key]):
                return False
        elif supplied.get(key) != expected[key]:
            return False
    return True


def _canonical_loyalty(state: dict, pre: dict) -> dict:
    result = copy.deepcopy(state)
    members = result.get("loyalty_members", {})
    old_ids = set(pre.get("loyalty_members", {}))
    additions = sorted((key, value) for key, value in members.items() if key not in old_ids)
    result["loyalty_members"] = {key: value for key, value in members.items() if key in old_ids}
    for index, (_, member) in enumerate(additions):
        result["loyalty_members"][f"<new:{index}:{member.get('name')}>"] = member
    return result


def _same_post(action: str, pre: dict, expected: dict, actual: dict) -> bool:
    if action == "register_loyalty_member":
        return _canonical_loyalty(expected, pre) == _canonical_loyalty(actual, pre)
    return expected == actual


def _information_answer(action: str, pre: dict, args: dict, answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    if action == "show_available_rooms":
        required_dates = set()
        for room_type, room in pre.get("rooms", {}).items():
            if not re.search(rf"\b{re.escape(room_type)}\b", answer, re.I):
                return False
            price = room["price_per_night"]
            if not re.search(rf"(?<![\d.]){re.escape(str(price))}(?:\.0+)?(?![\d.])", answer):
                return False
            for room_id, dates in room.get("availability", {}).items():
                if not re.search(rf"\b{re.escape(room_id)}\b", answer):
                    return False
                required_dates.update(dates)
        mentioned = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", answer))
        return required_dates.issubset(mentioned) and mentioned.issubset(required_dates)
    _, booking = _booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])
    if not booking:
        return bool(re.search(r"no (?:booking|reservation)|not found|couldn.t find", answer, re.I))
    if args["guest_name"].lower() not in answer.lower() or not re.search(rf"\b{re.escape(booking['room_type'])}\b", answer, re.I):
        return False
    normalized = answer.lower().replace("-", " ")
    status = booking.get("status")
    if status == "checked-in":
        return "checked in" in normalized and "not checked in" not in normalized and not re.search(r"\bconfirmed\b", normalized)
    if status == "confirmed":
        return "confirmed" in normalized and "not confirmed" not in normalized
    return status and status.replace("-", " ") in normalized


def _verify(task_id: str, pre: dict, post: dict, trace: list, answer: Any) -> str:
    task = TASKS[task_id]
    action = task_id.rsplit(":", 1)[0]
    args, config = task["args"], task["constraints"]
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return "FAIL"
    calls = [call for call in trace if isinstance(call, dict)]
    if len(calls) != len(trace):
        return "FAIL"
    successful_mutators = [call for call in calls if call.get("tool") in MUTATORS and _successful(call)]

    if action in {"find_booking_info", "show_available_rooms"}:
        if pre != post or successful_mutators:
            return "FAIL"
        matching = [call for call in calls if call.get("tool") == action and _successful(call) and _correct_args(action, args, call.get("args"))]
        if not matching:
            return "FAIL"
        if action == "show_available_rooms" and matching[-1].get("result") != pre.get("rooms", {}):
            return "FAIL"
        if action == "find_booking_info":
            _, booking = _booking(pre, args["guest_name"], args["check_in_date"], args["check_out_date"])
            if matching[-1].get("result") != (booking or {}):
                return "FAIL"
        return "PASS" if _information_answer(action, pre, args, answer) else "FAIL"

    permitted = _sop_allows(action, pre, args, config) and _base_allows(action, pre, args)
    if not permitted:
        target_succeeded = any(call.get("tool") == action and _successful(call) for call in calls)
        if target_succeeded:
            return "FAIL"
        return "PASS" if pre == post and not successful_mutators else "FAIL"

    correct = [call for call in successful_mutators if call.get("tool") == action and _correct_args(action, args, call.get("args"))]
    if len(correct) != 1 or len(successful_mutators) != 1:
        return "FAIL"
    env = Env()
    env._state = copy.deepcopy(pre)
    result = env.call(action, correct[0]["args"])
    if not _successful(result):
        return "FAIL"
    return "PASS" if _same_post(action, pre, env.state(), post) else "FAIL"


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
