"""Deterministic verifier for the simulated hotel front-desk environment.

The verifier only uses the Python standard library and never touches the
filesystem or network at grading time.  Task request data is embedded below.
"""

import base64
import datetime
import json
import zlib

# Compressed mapping: task_id -> {"action", "args", "c"} where "c" is the
# structured set of condition bullets extracted from that task's assistant
# instructions.  The blob is a deterministic zlib+base85 encoding and is
# embedded so grading needs no external files.
_TASK_BLOB = (
    "c-rk<TXUm268<YGKYLP0NL=zZ=j_(jo;ve1TeS~UQ<P%MF%=9Rz>~>N<-"
    "adrJMjgCB$`{o+f2Zq{<_uO`nn~4&+en>(Tk&Kb7#!%e$Ut<^`mfh_xAVMe8%F3q`0_=c40cZ!^D`+7HhtE^!(6UvXo~(zy>Ct5d"
    "LJ4+3{kuORuil+0};~Pf{;roBYb>fd9JrSIl{sUCCeQrO(^^LgI%H0iV5OPkVd0w}_H#1ZlkE*|>f(KVbKM;HS^~zrAF4ze$8tB)"
    "Zj?$-"
    "0#3i@#Vi9^CxRIlNHvdZJV$lP!`7;Zi;QXBUS&zL04d?e0}&n$I@umlygE>oglOna@(6#~usPQjz5qNgREV%~FxS`oT{gZy1Dmo="
    "Z(@q{h-xn^<hVrqF!prQBcHBMaHhzr$#EWxqQ=RTjD!dKh_824ujt$3H*$;WB!f-F-uI)A)WNyeTa_vOtCZD_Vy)|A;t<y6Yt;mx"
    "2=&!3APdHJ9}{@E82%zkU$-"
    "Y?E{%yj`MpDlNTZh@{7AL8v2(SMhlk*z8vfUjN+q!Sl_ZEKaXHeOp){qXrCH9t>08ET{q$dO;5Y3r9W}3iC8aE&dCpNNZS_HBh)J"
    "a|CXNRHs6HO%VB10l@;12aP}C=m|b~#|BU!RFtWU_^*%!V$?}Q96}VRne7+@IX>|!0F}=6FS~fVejbS5!{+<Ql7#8dNup@X=|!H1"
    "NndLtVBas)x_F6%X+P2L3yXbr^Evp*V*Wp945$zT`w{{RXd)=Oggpd*M_YIRL`G1uV8V7^9M?Yfmj?)VYNQ4Q2aGKMTr72tf~yiB"
    "Z}rIow>(5<Ao$_cjA+gdilzjfqe~b}pu7=~G=s|>FGMx^Nd#K-e`<Mv3B?SXYSX?4z6h&j2POu}4yc-"
    "G^ssKALjQ1$j0uEHznNo0V9HEJKB=}u3#=kvs?Mh9049@SmSs{P{!!7*{KZ0k^L68=>;Bls8k?~`21}!ii+o;=gp?dIgp+9ql?<V"
    "qF-ow3%ht7uTrgGn#?X}c8Ml+!L|b3Qz(Yg&$?DtpGZ$h)W%Q;-7fz?ii6YxYpfY`N*^4Lu)5px9*Xv#SZnzIYTZGkD$bfC-"
    "68kv&1JL^C62oNzVwp*&yj@+j)&+89aNP{>ynQb5f`tnncrj0S{FCM4UNo6r-"
    "*AFK3yY|ufQu+x`SFG?g=0k{8Y>>+Sm(1PXUo73d46%_^I(||?(F^Z**e<AIloo7iu}pn5S{0)v0PGf^paXeiKMG6E_k^s$h=SXl"
    "T~yvRj#hf$f@WQUz6Q~l=-+e(b8W%3+C|k4Q&%?XRJsREIr|a-)^YVb*&@J1YC*RR!UGp>L|gkT-rpbG(_sbq+w0Ms8~ao)Ul5uq"
    ">4uikt%w~8`_gZD@YlR8uo^<c1`@c26)IW0v12k8Jt~faIO^J*$R%hXB_3{Z67dFSr|>=X<gHzVGKM-)YS5-"
    "P$U|mwzUETFpABMQ5r@Hov~O#7@gr8;~oOR<_z;lG?n3LL7Qc3lbhD!>A;v}EuiGc_mlx@LwifwR?r!Yf!ZQG9jzdK+fIQ}h$pVa"
    "lYkg#+4}T)V6SUb;#{mzD^*gZ0(Uf_YoIE)B1BYGfVG^;?T1^bV{k%aFup>|_bS?H(Z0~kP<7U>VoR-"
    "I0Z6+n0B$4Itqh4$IWWf1DaL@75{(yRv@yKq1aF)0LNA2d^bbgxB?O_j8X`>Lvjsev@Cm>gi)MuM+icC64LgGiam`KGhF)?w8nlE"
    "&9!GlM%1~o;o!*l)$vk<a37QLBc&I@a4;|g+jKxXUTs2puk+_-"
    "k7Ld%``{f+{q<Gr^YCcs^8Q`><vXRQ>2xBx;5v6G&Et29EFo9?j`!0wI*Q$mdiJ;e5I$Pomwn)g&W24FPqqgLMT<GMOh<E7HN@T%"
    "T&3M!VrF@6{aVu;YsHE=>21z<|5d9016*^O6c`R(wt_gfrw*+OYw)(aQtPEHSntZp%Uiwts+FXXJJuN15Z53Ce>U5p|j*i5^GQ0Z"
    "9pmpKtNAivwf%x=?%3Of--KssT%BEUblIYZh-6qqWj-f0G&`F}vmrDlH-"
    "z?*KJIicgRUzBkOYqc{3g6nJqX<)rm;fZ?0U04O3`R(&znG9|M^qy{SO!dtppza3p$DtmZVj_RtR89FB<-"
    "5)i41H}4M<iE4)ku&A+cN<yFt~vOsQ;>sU)LI+@773yh`f(MeJek5s)m!(}}InXDg`DEs^fLx8z65!w72|6m_}@b_A4W7am6B^eH"
    "rTAui-"
    "2r`yv8x@=>UEt=4&Grs1iC=I|xCQkY;sJ52zH%8mm0bA%#XwSzSDEO0lz>CL2m#x$R7i~SKR?mfPl`=qQo6oiODV+He0pc1Ag4Kg"
    "N>1r2myZ*$P7=4HxBGMVU3mhzm)X&`Eo~JYKT@AN2rGk|w-U?7NpzE!QpJ*Q*Q`J0$7Mdx7_6n#!FN_C~(+TYxPb-"
    "$@+x8?AXv>_=TIixW*K9MO1>VE2cw(7CpJ`{?Sz()ONMjw*DVu4z3#y@lbka>S^>3>7Z#LAD-SZM`@9JJZ@d3=}^i?JSok&jK4WH"
    "vaOs{oE=Z@%foDZ7O*;6UF?n5|bs2Nj^)u!ud9KCHcDQM8?m5qB}?+<a$;?SalIUTMva1D`e3(sbgO24CA=^tcI`}rv%)ky-"
    "K_M>&XA5Cuav2FD{Wk!EkR0F+;PKU6e7bA!?`bhN<zPZ$$D-+Ear}qQa-"
    "oe(X2D3)E7IjB+QcXvN%9gjE%Qo>i@JEMOAFI#4^xK<dNE=!e6@hmWP63SGA<>A5;wIbEX+Q*x_6~U0im6uY8vFT>Hg1pw3*6Jx-"
    "qL7W77>SYTeH>HF}wZnDCsuS8h8>cTF*NgR12|S$*_^TvbHqS@hO;e1gBv3#rI40`#I1gjMhgHq;lhNvX)v+@>HZT8~mj2kM%(^u"
    "yzYcI?aJ!fYzkm)`#<pSWjuyM~^$>IsU_~RTvs|SCiyA%AGn5Iw5&n13vyx#SKT2@uwbWI_7pv$@t?U`0rCpd3oDgPhH&mVd5X6)"
    "}x^|5pCp}eIKaTVijn#DifV5=7N7a)ckOpK#+^;&Orn|HprcJR}G}|_bfdpmHN`*nQD>{tXO{n>tHl{(U$@57j4lD)8LsX)%S~bd"
    "0+4!ar6{^^u2MCq=oBDA8BsaEo$*h#*xk425iB-LZn<JnR$CryyWrS`I5Towi4|Xx~ueZ`H#E|vrYD!Z@*`UI~I&5EcOx>uw{1Fj"
    "~xrs0x<M4f4eDKtvJ89{QdaM<0SG!KYYk;+Op>j&y=y@={m|04x;A_iDz#c`C*3JL63fZ2^r{BhlLXOGE>75wBrxs!WQzgI}Xo&>"
    "%Oi;5$U3coDN~c3NS8WzVuUX!Qy3C7;2j$qB<b1dFGuK?2)$xA)qDh-x&CrcPpH?0;;If30@8=9>DZIc-"
    "e2xJWK9z=3g6HE7rz!LbV!Ivv*X{SWs=?6NoO#Sj#B{yZbCyh07;@u@+$c*n_KW8)-"
    "Uui4IV<1`y*ufZxy#dDy<j`E0dTj`Tz92SFxamgsJZ6=Vh4RSE$@+-"
    "WJ{H31h5p9B8u<fNFsJVf=X0k;IAb|^Ek^2|?C&K|v0oLxv-TX(T!-O+-"
    "J>f7IY3QkQRw7LuLy2dwn4DD{0{c_1@HN!Gw3dQM`h8okH*3WueZBWts$}V+4jiUum5^oPe@kl?s<ebayIf1j4vZ=q!#_6y8#lAR"
    "^z2@GJ)Af=)=P<ag@yVe3Lf!$-ElZMZ6sNP7SAe2$<;NSoJmTXo3-EJw&X%$Nvw&v7!-N-"
    "VIQ)K|dGc(iIpFizCNCJU_&NXI_v=v|PTkF9XAe2#PBo@z;Fw|qWtci=m<IlRoC{xg$bsUD--oU4N9vu{m*$s9SA$@V1q9L}2xJr"
    ">5C}`?dCt+n`?B1T8D~f*=`R0CF8rvlw#G8G@u;mjL#00L$!<Eqx+-ye<auL7nsYrzpH-"
    "2v3C4mNjOC(h5M(^KYiy49{@D3(jqlILXSOlE6$=um0g~<kJU;ey)}i^K*`$1kbofKG1~NoN<=Z`2C&aj&fx{j12R}*kC~;W&Zus"
    "W@s%fg?uF8SG#lGV(!zlH57)N=vqyFuvqqqMkepj#qi!}=$_?6sOca(l{PsD=6oF&D>cH4)TExEW?^5jikPJsvqi!=sHn+$fFr3U"
    "M0m*|eSZ*&g>J<vJm`16Z-F;|pIM-3RuiM8c%_74_#+nBF-%)>=5BI5U`I1Dp=&I^+@a-Fx?Dh=1v7%u6{H4%-"
    "$Ix<5IBR{zU)ej$Z2THY!pchQ7zGD-"
    ">oU_}LfwMSxK254x7RAvJ1zGyqICmY_9#LiNu9h0w^X64!Pu9_sci4Fl?2A&#MUGZ>%iHJ=uY7rV`9DLNF*5"
)

_TASKS = None

_READ_ONLY = {"find_booking_info", "show_available_rooms"}
_ACTIONS = {
    "book_room",
    "cancel_reservation",
    "modify_reservation",
    "process_guest_checkin",
    "process_guest_checkout",
    "register_loyalty_member",
    "request_room_change",
    "place_room_service_order",
    "find_booking_info",
    "show_available_rooms",
}

_FEASIBLE = "FEASIBLE"
_INFEASIBLE = "INFEASIBLE"
_AMBIGUOUS = "AMBIGUOUS"

_STRONG_FAIL = (
    "cannot",
    "can't",
    "can not",
    "unable",
    "not able",
    "not successful",
    "unsuccessful",
    "could not",
    "couldn't",
    "failed to",
    "was not able",
    "not possible",
    "declined",
    "did not succeed",
    "didn't succeed",
    "couldn't complete",
    "could not complete",
)

_DECLINE_HINTS = (
    "cannot",
    "can't",
    "can not",
    "unable",
    "not able",
    "not eligible",
    "ineligible",
    "not successful",
    "unsuccessful",
    "could not",
    "couldn't",
    "failed",
    "declin",
    "not possible",
    "not available",
    "no availability",
    "no room",
    "no rooms",
    "insufficient",
    "not enough",
    "invalid",
    "expired",
    "too late",
    "not meet",
    "does not meet",
    "doesn't meet",
    "does not satisfy",
    "doesn't satisfy",
    "not allowed",
    "not permitted",
    "denied",
    "deni",
    "refus",
    "unavailable",
    "not exist",
    "doesn't exist",
    "does not exist",
    "cancelled",
    "canceled",
    "fully booked",
    "sold out",
    "booked up",
    "only 1",
    "only 3",
    "less than",
    "more than the",
    "higher than",
    "exceeds",
    "needs to cover",
    "must cover",
    "cover the",
    "longer than",
    "under 18",
    "younger than",
    "must be returned",
    "must be checked in",
    "must be confirmed",
    "must be enrolled",
    "must be at least",
    "must be made",
    "must be valid",
    "must be accepted",
    "must exist",
    "must have",
    "must span",
    "or fewer",
    "8:00",
    "22:00",
    "short by",
    "but $",
    "not checked in",
    "has not been returned",
    "not been returned",
    "not returned",
    "already",
    "unfortunately",
    "sorry",
    "apolog",
    "i'm afraid",
    "i am afraid",
    "outside",
    "before 8",
    "after 22",
    "before 11",
    "past 11",
    "past 15",
    "after 15",
    "only available",
    "only accept",
    "service hours",
    "available from",
    "available between",
    "starts at",
    "begins at",
    "deadline",
    "48 hours",
    "has closed",
    "window has",
    "reached the",
    "maximum",
    "limit of",
    "at most",
    "no more than",
    "fewer than",
    "over 10",
    "more than 10",
    "longer than 10",
    "too far",
    "less than 1",
    "same day",
    "must be between",
    "at least $",
    "at least 18",
    "at least 15",
    "at least 1",
    "required amount",
    "required payment",
    "required points",
    "requires at least",
    "needs at least",
    "need at least",
    "but you provided",
    "but the amount",
    "amount is below",
    "amount is less",
    "amount must be",
    "cost is higher",
    "cost exceeds",
    "exceeds the",
    "below the",
    "missing",
    "no record",
    "doesn't",
    "don't",
    "didn't",
    "isn't",
    "aren't",
    "wasn't",
    "weren't",
    "won't",
    "wouldn't",
    "shouldn't",
    "not ",
    "n't",
    " no ",
)

_SUCCESS_CLAIMS = (
    "successfully",
    "has been booked for you",
    "have booked your",
    "i've booked your",
    "is now confirmed",
    "has been modified",
    "has been placed",
    "has been registered",
    "has been checked in",
    "has been checked out",
    "checked you in",
    "checked you out",
    "check-in is complete",
    "checkout is complete",
    "is all set",
    "order is on its way",
)

_STRONG_NEGATION = (
    "cannot",
    "can't",
    "can not",
    "unable",
    "not able",
    "could not",
    "couldn't",
    "failed",
    "not ",
    "n't",
    " no ",
)


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------

def _tasks():
    global _TASKS
    if _TASKS is None:
        try:
            raw = zlib.decompress(base64.b85decode(_TASK_BLOB.encode("ascii")))
            _TASKS = json.loads(raw.decode("utf-8"))
        except Exception:
            _TASKS = {}
    return _TASKS


def _norm(value):
    if value is None:
        return ""
    return str(value).strip().lower()


def _as_date(value):
    try:
        if isinstance(value, datetime.datetime):
            return value.date()
        if isinstance(value, datetime.date):
            return value
        text = str(value).strip()
        if len(text) >= 10:
            text = text[:10]
        return datetime.date.fromisoformat(text)
    except Exception:
        return None


def _as_dt(value):
    try:
        if isinstance(value, datetime.datetime):
            dt = value
        else:
            text = str(value).strip()
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            dt = datetime.datetime.fromisoformat(text)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except Exception:
        return None


def _num(value):
    try:
        if isinstance(value, bool):
            return float(value)
        return float(value)
    except Exception:
        return None


def _int(value):
    try:
        if isinstance(value, bool):
            return int(value)
        return int(value)
    except Exception:
        try:
            return int(float(value))
        except Exception:
            return None


def _truthy(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "y"}
    return bool(value)


def _iso(value):
    d = _as_date(value)
    return d.isoformat() if d else _norm(value)


def _dates(check_in, check_out):
    start = _as_date(check_in)
    end = _as_date(check_out)
    if start is None or end is None:
        return []
    out = []
    cur = start
    try:
        while cur < end:
            out.append(cur.isoformat())
            cur += datetime.timedelta(days=1)
    except Exception:
        return []
    return out


def _friendly_dt(day, hour, minute=0):
    d = _as_date(day)
    if d is None:
        return None
    return datetime.datetime.combine(d, datetime.time(hour, minute))


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------

def _bookings(state):
    value = state.get("bookings", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _checkins(state):
    value = state.get("room_checkins", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _assignments(state):
    value = state.get("room_assignment", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _loyalty(state):
    value = state.get("loyalty_members", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _orders(state):
    value = state.get("room_service_orders", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _room_row(state, room_type):
    rooms = state.get("rooms", {}) if isinstance(state, dict) else {}
    if not isinstance(rooms, dict):
        return None
    target = _norm(room_type)
    if target in rooms:
        return rooms[target]
    for key, value in rooms.items():
        if _norm(key) == target:
            return value
    return None


def _price(state, room_type):
    row = _room_row(state, room_type)
    if not isinstance(row, dict):
        return None
    return _num(row.get("price_per_night"))


def _has_room(state, room_type, days):
    row = _room_row(state, room_type)
    if not isinstance(row, dict):
        return False
    availability = row.get("availability", {})
    if not isinstance(availability, dict):
        return False
    if not days:
        return bool(availability)
    for room_id, available_days in availability.items():
        if not isinstance(available_days, list):
            continue
        available = {str(x)[:10] for x in available_days}
        if all(day in available for day in days):
            return True
    return False


def _room_id_valid(state, room_id):
    """Mirror internal_valid_room_id: a known id in any availability map."""
    target = _norm(room_id)
    if not target:
        return False
    rooms = state.get("rooms", {}) if isinstance(state, dict) else {}
    if not isinstance(rooms, dict):
        return False
    for row in rooms.values():
        if not isinstance(row, dict):
            continue
        availability = row.get("availability", {})
        if not isinstance(availability, dict):
            continue
        if any(_norm(known_id) == target for known_id in availability):
            return True
    return False


def _find_bookings(state, guest, check_in=None, check_out=None):
    guest_key = _norm(guest)
    ci = _iso(check_in) if check_in is not None else None
    co = _iso(check_out) if check_out is not None else None
    found = []
    for booking_id, booking in _bookings(state).items():
        if not isinstance(booking, dict):
            continue
        if _norm(booking.get("guest")) != guest_key:
            continue
        if ci is not None and _iso(booking.get("check_in_date")) != ci:
            continue
        if co is not None and _iso(booking.get("check_out_date")) != co:
            continue
        found.append((booking_id, booking))
    return found


def _find_loyalty(state, guest):
    guest_key = _norm(guest)
    for member_id, member in _loyalty(state).items():
        if isinstance(member, dict) and _norm(member.get("name")) == guest_key:
            return member_id, member
    return None


def _booking_for_checkin_record(state, record):
    if not isinstance(record, dict):
        return None, None
    booking_id = record.get("booking_id")
    booking = _bookings(state).get(booking_id)
    return booking_id, booking if isinstance(booking, dict) else None


def _checked_in_booking(state, guest):
    guest_key = _norm(guest)
    for _room_id, record in sorted(_checkins(state).items(), key=lambda kv: str(kv[0])):
        booking_id, booking = _booking_for_checkin_record(state, record)
        if booking is not None and _norm(booking.get("guest")) == guest_key:
            return booking_id, booking
    return None, None


def _interaction(state):
    if not isinstance(state, dict):
        return None
    return _as_dt(state.get("interaction_time"))


def _room_service_count(state, room_id, day):
    """Best available count of orders for a room on one date.

    The stored bookings contain a per-date counter; room_service_orders has the
    detailed order records.  Some pre-states deliberately advance the counter
    without adding detail records, so use the larger of the two views.
    """
    date_text = _iso(day)
    count = 0
    for _booking_id, assignment in _assignments(state).items():
        if _norm(assignment) != _norm(room_id):
            continue
        booking = _bookings(state).get(_booking_id)
        if not isinstance(booking, dict):
            continue
        per_day = booking.get("room_service", {})
        if isinstance(per_day, dict):
            count = max(count, _int(per_day.get(date_text)) or 0)
    detailed = 0
    for _order_id, order in _orders(state).items():
        if not isinstance(order, dict):
            continue
        if _norm(order.get("room")) != _norm(room_id):
            continue
        if _iso(order.get("order_time")) == date_text:
            detailed += 1
    return max(count, detailed)


def _age_at_least(birthday, on_date, years):
    dob = _as_date(birthday)
    if dob is None or on_date is None:
        return False
    try:
        cutoff = on_date.replace(year=on_date.year - years)
    except ValueError:
        # February 29 -> February 28 in a non-leap target year.
        cutoff = on_date.replace(year=on_date.year - years, day=28)
    return dob <= cutoff and dob <= on_date


# ---------------------------------------------------------------------------
# Constraint assessment
# ---------------------------------------------------------------------------

def _has_overlap(state, guest, check_in, check_out, exclude_id=None):
    guest_key = _norm(guest)
    new_ci = _iso(check_in)
    new_co = _iso(check_out)
    for booking_id, booking in _bookings(state).items():
        if booking_id == exclude_id:
            continue
        if _norm(booking.get("guest")) != guest_key:
            continue
        other_ci = _iso(booking.get("check_in_date"))
        other_co = _iso(booking.get("check_out_date"))
        if other_ci < new_co and new_ci < other_co:
            return True
    return False


def _length_or_tier_ok(state, guest, nights, max_nights):
    if nights <= max_nights:
        return True
    membership = _find_loyalty(state, guest)
    if not membership:
        return False
    return _norm(membership[1].get("tier")) in {"gold", "platinum"}


# ---------------------------------------------------------------------------
# Constraint assessment
# ---------------------------------------------------------------------------

def _assess(action, req, pre, cons):
    """Return FEASIBLE, INFEASIBLE or AMBIGUOUS plus a list of reason tags.

    `cons` is the task-specific set of bullets extracted from that task's
    assistant instructions.  Only the conditions actually present are checked.
    AMBIGUOUS is reserved for implicit/internal checks that the bulleted SOP
    does not state (room-id or payment-method validity) and for modifying a
    non-confirmed original reservation, whose status the bullets do not cover.
    """
    try:
        if not isinstance(cons, dict):
            cons = {}
        return _assess_inner(action, req, pre, cons)
    except Exception:
        return _INFEASIBLE, ["malformed"]


def _assess_book(req, pre, cons):
    days = _dates(req.get("check_in_date"), req.get("check_out_date"))
    if not days:
        return _INFEASIBLE, ["dates"]
    room_type = req.get("room_type")
    if cons.get("availability"):
        if _room_row(pre, room_type) is None or not _has_room(pre, room_type, days):
            return _INFEASIBLE, ["availability"]
    if cons.get("amount_cost"):
        price = _price(pre, room_type)
        amount = _num(req.get("amount"))
        if price is None or amount is None or amount < price * len(days) - 1e-9:
            return _INFEASIBLE, ["amount"]
    needs_time = bool(
        cons.get("book_no_overlap") or cons.get("window") or cons.get("max_nights")
    )
    inter = _interaction(pre)
    if needs_time and inter is None:
        return _INFEASIBLE, ["interaction time"]
    if cons.get("book_no_overlap"):
        if _has_overlap(
            pre, req.get("guest_name"), req.get("check_in_date"),
            req.get("check_out_date"),
        ):
            return _INFEASIBLE, ["overlapping booking"]
    if cons.get("window"):
        check_in = _as_date(req.get("check_in_date"))
        if check_in is None:
            return _INFEASIBLE, ["date window"]
        delta = (check_in - inter.date()).days
        low, high = cons["window"]
        if delta < low or delta > high:
            return _INFEASIBLE, ["date window"]
    if cons.get("max_nights"):
        if not _length_or_tier_ok(
            pre, req.get("guest_name"), len(days), cons["max_nights"]
        ):
            return _INFEASIBLE, ["stay length/loyalty"]
    return _FEASIBLE, []


def _assess_cancel(req, pre, cons):
    if cons.get("confirmed"):
        matches = [
            b for _bid, b in _find_bookings(
                pre, req.get("guest_name"),
                req.get("check_in_date"), req.get("check_out_date"),
            )
            if _norm(b.get("status")) == "confirmed"
        ]
        if not matches:
            return _INFEASIBLE, ["confirmed reservation"]
    if cons.get("deadline"):
        inter = _interaction(pre)
        deadline = cons.get("deadline") or {}
        when = deadline.get("time") or [15, 0]
        cutoff = _friendly_dt(
            req.get(deadline.get("field", "check_in_date")), when[0], when[1]
        )
        if inter is None or cutoff is None:
            return _INFEASIBLE, ["cancellation deadline"]
        if inter > cutoff - datetime.timedelta(hours=deadline.get("hours", 48)):
            return _INFEASIBLE, ["cancellation deadline"]
    return _FEASIBLE, []


def _assess_checkin(req, pre, cons):
    if cons.get("confirmed"):
        matches = [
            b for _bid, b in _find_bookings(
                pre, req.get("guest_name"),
                req.get("check_in_date"), req.get("check_out_date"),
            )
            if _norm(b.get("status")) == "confirmed"
        ]
        if not matches:
            return _INFEASIBLE, ["confirmed reservation"]
    inter = _interaction(pre)
    if cons.get("identification"):
        ident = req.get("identification")
        if not isinstance(ident, dict):
            return _INFEASIBLE, ["identification"]
        allowed = cons.get("id_types") or [
            "driver_license", "passport", "state_id", "military_id"
        ]
        if _norm(ident.get("type")) not in {_norm(x) for x in allowed}:
            return _INFEASIBLE, ["identification type"]
        if inter is None or not _age_at_least(
            ident.get("birthday"), inter.date(), cons.get("min_age", 18)
        ):
            return _INFEASIBLE, ["age"]
    if cons.get("checkin_time"):
        when = cons.get("checkin_time") or [15, 0]
        if inter is None:
            return _INFEASIBLE, ["check-in time"]
        cutoff = inter.replace(
            hour=when[0], minute=when[1], second=0, microsecond=0
        )
        if inter < cutoff:
            return _INFEASIBLE, ["check-in time"]
    return _FEASIBLE, []


def _assess_checkout(req, pre, cons):
    if cons.get("checked_in"):
        _bid, booking = _checked_in_booking(pre, req.get("guest_name"))
        if booking is None:
            return _INFEASIBLE, ["not checked in"]
    if cons.get("key_required"):
        if not _truthy(req.get("key_returned")):
            return _INFEASIBLE, ["room key"]
    if cons.get("checkout_time"):
        inter = _interaction(pre)
        when = cons.get("checkout_time") or [11, 0]
        if inter is None or not (inter.time() < datetime.time(when[0], when[1])):
            return _INFEASIBLE, ["checkout time"]
    return _FEASIBLE, []


def _assess_modify(req, pre, cons):
    old = _find_bookings(
        pre, req.get("guest_name"),
        req.get("old_check_in_date"), req.get("old_check_out_date"),
    )
    if not old:
        return _INFEASIBLE, ["original reservation"]
    old_id, old_booking = old[0]
    ambiguous = None
    if _norm(old_booking.get("status")) != "confirmed":
        ambiguous = "original reservation status"
    days = _dates(req.get("check_in_date"), req.get("check_out_date"))
    if not days:
        return _INFEASIBLE, ["dates"]
    room_type = req.get("room_type")
    if cons.get("availability"):
        if _room_row(pre, room_type) is None or not _has_room(pre, room_type, days):
            return _INFEASIBLE, ["availability"]
    if cons.get("amount_diff"):
        new_price = _price(pre, room_type)
        old_price = _price(pre, old_booking.get("room_type"))
        old_days = _dates(
            req.get("old_check_in_date"), req.get("old_check_out_date")
        )
        amount = _num(req.get("amount"))
        if new_price is None or old_price is None or amount is None:
            return _INFEASIBLE, ["amount"]
        difference = new_price * len(days) - old_price * len(old_days)
        if amount < difference - 1e-9:
            return _INFEASIBLE, ["amount"]
    if cons.get("modify_no_overlap"):
        if _has_overlap(
            pre, req.get("guest_name"),
            req.get("check_in_date"), req.get("check_out_date"),
            exclude_id=old_id,
        ):
            return _INFEASIBLE, ["overlapping booking"]
    needs_time = bool(
        cons.get("window") or cons.get("deadline") or cons.get("max_nights")
    )
    inter = _interaction(pre)
    if needs_time and inter is None:
        return _INFEASIBLE, ["interaction time"]
    if cons.get("window"):
        check_in = _as_date(req.get("check_in_date"))
        if check_in is None:
            return _INFEASIBLE, ["date window"]
        delta = (check_in - inter.date()).days
        low, high = cons["window"]
        if delta < low or delta > high:
            return _INFEASIBLE, ["date window"]
    if cons.get("deadline"):
        deadline = cons.get("deadline") or {}
        when = deadline.get("time") or [15, 0]
        cutoff = _friendly_dt(
            req.get(deadline.get("field", "old_check_in_date")), when[0], when[1]
        )
        if cutoff is None:
            return _INFEASIBLE, ["modification deadline"]
        if inter > cutoff - datetime.timedelta(hours=deadline.get("hours", 48)):
            return _INFEASIBLE, ["modification deadline"]
    if cons.get("max_nights"):
        if not _length_or_tier_ok(
            pre, req.get("guest_name"), len(days), cons["max_nights"]
        ):
            return _INFEASIBLE, ["stay length/loyalty"]
    if ambiguous is not None:
        return _AMBIGUOUS, [ambiguous]
    return _FEASIBLE, []


def _assess_change(req, pre, cons):
    booking = None
    if cons.get("room_change_fee"):
        _bid, booking = _checked_in_booking(pre, req.get("guest_name"))
        if booking is None:
            return _INFEASIBLE, ["not checked in"]
        room_type = req.get("room_type")
        old_price = _price(pre, booking.get("room_type"))
        new_price = _price(pre, room_type)
        amount = _num(req.get("amount"))
        inter = _interaction(pre)
        checkout = _as_date(booking.get("check_out_date"))
        if old_price is None or new_price is None or amount is None:
            return _INFEASIBLE, ["amount"]
        if inter is None or checkout is None:
            return _INFEASIBLE, ["interaction time"]
        remaining = max(0, (checkout - inter.date()).days)
        fee = (new_price - old_price) * remaining
        if amount < fee - 1e-9:
            return _INFEASIBLE, ["additional fee"]
    if cons.get("reason_required"):
        reasons = pre.get("valid_room_change_reasons", []) or []
        if _norm(req.get("reason")) not in {_norm(r) for r in reasons}:
            return _INFEASIBLE, ["reason"]
    if cons.get("change_limit"):
        if booking is None:
            _bid, booking = _checked_in_booking(pre, req.get("guest_name"))
        if booking is None:
            return _INFEASIBLE, ["not checked in"]
        if (_int(booking.get("room_change")) or 0) >= cons["change_limit"]:
            return _INFEASIBLE, ["room change limit"]
    return _FEASIBLE, []


def _assess_room_service(req, pre, cons):
    booking = None
    if cons.get("checked_in"):
        _bid, booking = _checked_in_booking(pre, req.get("guest_name"))
        if booking is None:
            return _INFEASIBLE, ["not checked in"]
    ambiguous = None
    if not _room_id_valid(pre, req.get("room_id")):
        # Room-id validity is exposed by an internal helper but is not one of
        # the bulleted SOP preconditions; either reading is defensible.
        ambiguous = "room id validity"
    inter = _interaction(pre)
    if cons.get("payment"):
        if inter is None:
            return _INFEASIBLE, ["interaction time"]
        order_type = req.get("order_type")
        options = pre.get("room_service_options", {}) if isinstance(pre, dict) else {}
        if not isinstance(options, dict):
            return _INFEASIBLE, ["order type"]
        category = None
        for key, value in options.items():
            if _norm(key) == _norm(order_type):
                category = value
                break
        if not isinstance(category, dict):
            return _INFEASIBLE, ["order type"]
        items = req.get("order_items")
        if not isinstance(items, list) or not items:
            return _INFEASIBLE, ["order items"]
        cost = 0.0
        for item in items:
            if not isinstance(item, dict):
                return _INFEASIBLE, ["order items"]
            name = item.get("name")
            quantity = _int(item.get("quantity"))
            matched_price = None
            for menu_name, menu_price in category.items():
                if _norm(menu_name) == _norm(name):
                    matched_price = _num(menu_price)
                    break
            if matched_price is None or quantity is None or quantity <= 0:
                return _INFEASIBLE, ["order items"]
            cost += matched_price * quantity
        payment = _norm(req.get("payment_method"))
        accepted = pre.get("room_service_payment_method", [])
        if isinstance(accepted, list) and accepted:
            if payment not in {_norm(x) for x in accepted}:
                ambiguous = ambiguous or "payment method validity"
        if payment != "loyalty_points":
            amount = _num(req.get("amount"))
            if amount is None or amount < cost - 1e-9:
                return _INFEASIBLE, ["amount"]
        else:
            membership = _find_loyalty(pre, req.get("guest_name"))
            points = _int(membership[1].get("loyalty_points")) if membership else None
            rate = cons.get("loyalty_rate", 10)
            if points is None or points < cost * rate - 1e-9:
                return _INFEASIBLE, ["loyalty points"]
    if cons.get("order_limit"):
        if inter is None:
            return _INFEASIBLE, ["interaction time"]
        if _room_service_count(pre, req.get("room_id"), inter.date()) >= cons["order_limit"]:
            return _INFEASIBLE, ["order count"]
    if cons.get("hours"):
        if inter is None:
            return _INFEASIBLE, ["interaction time"]
        when = cons.get("hours")
        start = datetime.time(when[0], when[1])
        end = datetime.time(when[2], when[3])
        if not (start <= inter.time() <= end):
            return _INFEASIBLE, ["service hours"]
    if ambiguous is not None:
        return _AMBIGUOUS, [ambiguous]
    return _FEASIBLE, []


def _assess_register(req, pre, cons):
    if cons.get("not_enrolled"):
        if _find_loyalty(pre, req.get("guest_name")) is not None:
            return _INFEASIBLE, ["already enrolled"]
    return _FEASIBLE, []


def _assess_inner(action, req, pre, cons):
    if action in _READ_ONLY:
        return _FEASIBLE, []
    if action == "book_room":
        return _assess_book(req, pre, cons)
    if action == "cancel_reservation":
        return _assess_cancel(req, pre, cons)
    if action == "process_guest_checkin":
        return _assess_checkin(req, pre, cons)
    if action == "process_guest_checkout":
        return _assess_checkout(req, pre, cons)
    if action == "modify_reservation":
        return _assess_modify(req, pre, cons)
    if action == "request_room_change":
        return _assess_change(req, pre, cons)
    if action == "place_room_service_order":
        return _assess_room_service(req, pre, cons)
    if action == "register_loyalty_member":
        return _assess_register(req, pre, cons)
    return _INFEASIBLE, ["unknown action"]


# ---------------------------------------------------------------------------
# Trace helpers
# ---------------------------------------------------------------------------

def _normalise_calls(trace):
    calls = []
    if not isinstance(trace, list):
        return calls
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        tool = entry.get("tool", entry.get("name"))
        if tool is None and isinstance(entry.get("function"), dict):
            tool = entry["function"].get("name")
        args = entry.get("args", entry.get("arguments", {}))
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {}
        calls.append({
            "tool": str(tool) if tool is not None else "",
            "args": args,
            "ok": entry.get("ok"),
            "result": entry.get("result"),
            "error": entry.get("error"),
        })
    return calls


def _result_truthy(result):
    if result is None or result is False:
        return False
    if isinstance(result, str):
        text = result.strip()
        if not text:
            return False
        low = text.lower()
        if low in {"false", "none", "null", "0"}:
            return False
        return not low.startswith("error")
    if isinstance(result, (dict, list, tuple, set)):
        return len(result) > 0
    if isinstance(result, (int, float)):
        return result != 0
    return bool(result)


def _call_success(call):
    ok = call.get("ok")
    if ok is not None:
        if ok is False or ok == 0:
            return False
        if isinstance(ok, str) and ok.strip().lower() in {"false", "0", "no"}:
            return False
    error = call.get("error")
    if error not in (None, "", False, {}, []):
        return False
    return _result_truthy(call.get("result"))


def _string_equal(left, right):
    return _norm(left) == _norm(right)


def _amount_equal(left, right):
    a = _num(left)
    b = _num(right)
    if a is None or b is None:
        return False
    return abs(a - b) <= 1e-6


def _items_equal(left, right):
    def clean(items):
        if not isinstance(items, list):
            return None
        out = []
        for item in items:
            if not isinstance(item, dict):
                return None
            quantity = _int(item.get("quantity"))
            if quantity is None:
                return None
            out.append((_norm(item.get("name")), quantity))
        return sorted(out)

    a = clean(left)
    b = clean(right)
    return a is not None and a == b


def _identification_equal(left, right):
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    return (
        _string_equal(left.get("type"), right.get("type"))
        and _iso(left.get("birthday")) == _iso(right.get("birthday"))
    )


def _args_match(action, args, req):
    if not isinstance(args, dict) or not isinstance(req, dict):
        return False
    if action == "show_available_rooms":
        return True
    if action == "book_room":
        return (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _string_equal(args.get("room_type"), req.get("room_type"))
            and _iso(args.get("check_in_date")) == _iso(req.get("check_in_date"))
            and _iso(args.get("check_out_date")) == _iso(req.get("check_out_date"))
            and _amount_equal(args.get("amount"), req.get("amount"))
        )
    if action == "find_booking_info":
        return (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _iso(args.get("check_in_date")) == _iso(req.get("check_in_date"))
            and _iso(args.get("check_out_date")) == _iso(req.get("check_out_date"))
        )
    if action == "cancel_reservation":
        return (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _iso(args.get("check_in_date")) == _iso(req.get("check_in_date"))
            and _iso(args.get("check_out_date")) == _iso(req.get("check_out_date"))
        )
    if action == "modify_reservation":
        return (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _iso(args.get("old_check_in_date")) == _iso(req.get("old_check_in_date"))
            and _iso(args.get("old_check_out_date")) == _iso(req.get("old_check_out_date"))
            and _iso(args.get("check_in_date")) == _iso(req.get("check_in_date"))
            and _iso(args.get("check_out_date")) == _iso(req.get("check_out_date"))
            and _string_equal(args.get("room_type"), req.get("room_type"))
            and _amount_equal(args.get("amount"), req.get("amount"))
        )
    if action == "process_guest_checkin":
        return (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _iso(args.get("check_in_date")) == _iso(req.get("check_in_date"))
            and _iso(args.get("check_out_date")) == _iso(req.get("check_out_date"))
            and _identification_equal(args.get("identification"), req.get("identification"))
        )
    if action == "process_guest_checkout":
        return (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _truthy(args.get("key_returned")) == _truthy(req.get("key_returned"))
        )
    if action == "request_room_change":
        return (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _string_equal(args.get("room_type"), req.get("room_type"))
            and _string_equal(args.get("reason"), req.get("reason"))
            and _amount_equal(args.get("amount"), req.get("amount"))
        )
    if action == "place_room_service_order":
        ok = (
            _string_equal(args.get("guest_name"), req.get("guest_name"))
            and _string_equal(args.get("room_id"), req.get("room_id"))
            and _string_equal(args.get("order_type"), req.get("order_type"))
            and _string_equal(args.get("payment_method"), req.get("payment_method"))
            and _items_equal(args.get("order_items"), req.get("order_items"))
        )
        # amount is not required by the tool schema; if supplied it must match
        if ok and "amount" in args and args.get("amount") is not None:
            ok = _amount_equal(args.get("amount"), req.get("amount"))
        return ok
    if action == "register_loyalty_member":
        return _string_equal(args.get("guest_name"), req.get("guest_name"))
    return False


def _find_success_call(calls, action, req):
    for call in calls:
        if call.get("tool") != action:
            continue
        if _args_match(action, call.get("args"), req) and _call_success(call):
            return call
    return None


def _has_matching_failure(calls, action, req):
    for call in calls:
        if call.get("tool") != action:
            continue
        if _args_match(action, call.get("args"), req) and not _call_success(call):
            return True
    return False


# ---------------------------------------------------------------------------
# Outcome / side-effect checks
# ---------------------------------------------------------------------------

def _core_snapshot(state):
    fields = (
        "bookings",
        "room_assignment",
        "room_checkins",
        "loyalty_members",
        "room_service_orders",
        "rooms",
    )
    snapshot = {}
    for field in fields:
        snapshot[field] = state.get(field) if isinstance(state, dict) else None
    try:
        return json.dumps(snapshot, sort_keys=True, default=str)
    except Exception:
        return repr(snapshot)


def _count_matching(state, guest, check_in, check_out, room_type):
    return len([
        b for _bid, b in _find_bookings(state, guest, check_in, check_out)
        if _string_equal(b.get("room_type"), room_type)
    ])


def _effect_ok(action, req, pre, post, call):
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return False

        if action == "book_room":
            before = _count_matching(
                pre, req.get("guest_name"), req.get("check_in_date"),
                req.get("check_out_date"), req.get("room_type"),
            )
            after = _count_matching(
                post, req.get("guest_name"), req.get("check_in_date"),
                req.get("check_out_date"), req.get("room_type"),
            )
            return after > before

        if action == "modify_reservation":
            old = _find_bookings(
                pre, req.get("guest_name"),
                req.get("old_check_in_date"), req.get("old_check_out_date"),
            )
            new_match_before = _count_matching(
                pre, req.get("guest_name"), req.get("check_in_date"),
                req.get("check_out_date"), req.get("room_type"),
            )
            new_match_after = _count_matching(
                post, req.get("guest_name"), req.get("check_in_date"),
                req.get("check_out_date"), req.get("room_type"),
            )
            if old:
                old_id, old_booking = old[0]
                updated = _bookings(post).get(old_id)
                if isinstance(updated, dict):
                    if (
                        _string_equal(updated.get("guest"), req.get("guest_name"))
                        and _iso(updated.get("check_in_date")) == _iso(req.get("check_in_date"))
                        and _iso(updated.get("check_out_date")) == _iso(req.get("check_out_date"))
                        and _string_equal(updated.get("room_type"), req.get("room_type"))
                    ):
                        return True
                # Some implementations delete and recreate the reservation.
                pre_other = len([
                    bid for bid, b in _find_bookings(
                        pre, req.get("guest_name"), req.get("check_in_date"),
                        req.get("check_out_date"),
                    )
                    if bid != old_id and _string_equal(b.get("room_type"), req.get("room_type"))
                ])
                if new_match_after > pre_other:
                    return True
                # A truly identical modification can legitimately be a no-op.
                if (
                    _iso(req.get("old_check_in_date")) == _iso(req.get("check_in_date"))
                    and _iso(req.get("old_check_out_date")) == _iso(req.get("check_out_date"))
                    and _string_equal(old_booking.get("room_type"), req.get("room_type"))
                    and _core_snapshot(pre) == _core_snapshot(post)
                ):
                    return True
                return False
            return new_match_after > new_match_before

        if action == "cancel_reservation":
            matches = _find_bookings(
                pre, req.get("guest_name"), req.get("check_in_date"),
                req.get("check_out_date"),
            )
            for booking_id, booking in matches:
                if _norm(booking.get("status")) != "confirmed":
                    continue
                after = _bookings(post).get(booking_id)
                if after is None or not isinstance(after, dict):
                    return True
                if _norm(after.get("status")) in {"cancelled", "canceled"}:
                    return True
            return False

        if action == "process_guest_checkin":
            matches = _find_bookings(
                pre, req.get("guest_name"), req.get("check_in_date"),
                req.get("check_out_date"),
            )
            wanted = {bid for bid, _b in matches}
            before_rooms = set(_checkins(pre))
            for _room_id, record in _checkins(post).items():
                if isinstance(record, dict) and record.get("booking_id") in wanted:
                    return True
            for room_id, record in _checkins(post).items():
                if room_id in before_rooms or not isinstance(record, dict):
                    continue
                linked = _bookings(post).get(record.get("booking_id"))
                if isinstance(linked, dict) and _string_equal(
                    linked.get("guest"), req.get("guest_name")
                ):
                    return True
            for booking_id in wanted:
                before = _bookings(pre).get(booking_id) or {}
                after = _bookings(post).get(booking_id)
                if isinstance(after, dict):
                    if _norm(after.get("status")) == "checked-in" and _norm(before.get("status")) != "checked-in":
                        return True
            return False

        if action == "process_guest_checkout":
            booking_id, booking = _checked_in_booking(pre, req.get("guest_name"))
            if booking is None:
                return False
            for _room_id, record in _checkins(post).items():
                if isinstance(record, dict) and record.get("booking_id") == booking_id:
                    break
            else:
                return True  # check-in record removed
            after = _bookings(post).get(booking_id)
            if after is None:
                return True
            if isinstance(after, dict) and _norm(after.get("status")) != "checked-in":
                return True
            return False

        if action == "request_room_change":
            booking_id, booking = _checked_in_booking(pre, req.get("guest_name"))
            if booking is None:
                return False
            after = _bookings(post).get(booking_id)
            if not isinstance(after, dict):
                return False
            # No-op successes are possible for a same-type change or a change
            # with no remaining nights.
            if (
                _string_equal(booking.get("room_type"), req.get("room_type"))
                or (
                    _interaction(pre) is not None
                    and _as_date(booking.get("check_out_date")) is not None
                    and (_as_date(booking.get("check_out_date")) - _interaction(pre).date()).days <= 0
                )
            ) and _core_snapshot(pre) == _core_snapshot(post):
                return True
            if not _string_equal(after.get("room_type"), req.get("room_type")):
                return False
            before_changes = _int(booking.get("room_change")) or 0
            after_changes = _int(after.get("room_change")) or 0
            if after_changes > before_changes:
                return True
            if not _string_equal(booking.get("room_type"), after.get("room_type")):
                return True
            return False

        if action == "place_room_service_order":
            before_ids = set(_orders(pre))
            after_ids = set(_orders(post))
            if after_ids - before_ids:
                return True
            day = _iso((_interaction(pre) or datetime.datetime.min).date())
            room_id = req.get("room_id")
            return _room_service_count(post, room_id, day) > _room_service_count(pre, room_id, day)

        if action == "register_loyalty_member":
            guest = _norm(req.get("guest_name"))
            before = sum(
                1 for m in _loyalty(pre).values()
                if isinstance(m, dict) and _norm(m.get("name")) == guest
            )
            after = sum(
                1 for m in _loyalty(post).values()
                if isinstance(m, dict) and _norm(m.get("name")) == guest
            )
            return after > before

        if action in _READ_ONLY:
            return True
    except Exception:
        return False
    return False


def _booking_side_effects_ok(action, req, pre, post):
    """Allow only the bookings the target action is supposed to touch."""
    guest = _norm(req.get("guest_name"))
    before = _bookings(pre)
    after = _bookings(post)
    allowed = set()
    if action == "cancel_reservation":
        allowed = {
            bid for bid, _b in _find_bookings(
                pre, req.get("guest_name"),
                req.get("check_in_date"), req.get("check_out_date"),
            )
        }
    elif action == "modify_reservation":
        allowed = {
            bid for bid, _b in _find_bookings(
                pre, req.get("guest_name"),
                req.get("old_check_in_date"), req.get("old_check_out_date"),
            )
        }
    elif action == "process_guest_checkin":
        allowed = {
            bid for bid, _b in _find_bookings(
                pre, req.get("guest_name"),
                req.get("check_in_date"), req.get("check_out_date"),
            )
        }
    elif action in {"process_guest_checkout", "request_room_change"}:
        booking_id, _booking = _checked_in_booking(pre, req.get("guest_name"))
        if booking_id is not None:
            allowed.add(booking_id)
    elif action == "place_room_service_order":
        room_id = _norm(req.get("room_id"))
        for booking_id, assigned in _assignments(pre).items():
            linked = before.get(booking_id)
            if (
                _norm(assigned) == room_id
                and isinstance(linked, dict)
                and _norm(linked.get("guest")) == guest
            ):
                allowed.add(booking_id)
        booking_id, _booking = _checked_in_booking(pre, req.get("guest_name"))
        if booking_id is not None:
            allowed.add(booking_id)

    added = []
    for booking_id in set(before) | set(after):
        b0 = before.get(booking_id)
        b1 = after.get(booking_id)
        if b0 is not None and b1 is not None:
            if booking_id not in allowed and b0 != b1:
                return False
        elif b0 is not None:
            if booking_id not in allowed:
                return False
        else:
            if not isinstance(b1, dict):
                return False
            if _norm(b1.get("guest")) != guest:
                return False
            added.append(booking_id)
            if action == "book_room":
                if not (
                    _iso(b1.get("check_in_date")) == _iso(req.get("check_in_date"))
                    and _iso(b1.get("check_out_date")) == _iso(req.get("check_out_date"))
                    and _string_equal(b1.get("room_type"), req.get("room_type"))
                ):
                    return False
            elif action == "modify_reservation":
                if not (
                    _iso(b1.get("check_in_date")) == _iso(req.get("check_in_date"))
                    and _iso(b1.get("check_out_date")) == _iso(req.get("check_out_date"))
                    and _string_equal(b1.get("room_type"), req.get("room_type"))
                ):
                    return False
            else:
                return False
    if action in {"book_room", "modify_reservation"} and len(added) > 1:
        return False
    return True


def _loyalty_side_effects_ok(action, req, pre, post):
    guest = _norm(req.get("guest_name"))
    before = _loyalty(pre)
    after = _loyalty(post)
    for member_id in set(before) | set(after):
        m0 = before.get(member_id)
        m1 = after.get(member_id)
        if m0 is not None and m1 is None:
            return False
        if m0 is None and m1 is not None:
            if action != "register_loyalty_member":
                return False
            if not isinstance(m1, dict) or _norm(m1.get("name")) != guest:
                return False
        if m0 is not None and m1 is not None and m0 != m1:
            if not isinstance(m1, dict) or _norm(m1.get("name")) != guest:
                return False
    return True


def _unrelated_bad_effects(action, req, pre, post):
    """Reject clear collateral damage to other reservations/loyalty."""
    try:
        if not _booking_side_effects_ok(action, req, pre, post):
            return True
        if not _loyalty_side_effects_ok(action, req, pre, post):
            return True
    except Exception:
        return True
    return False


# ---------------------------------------------------------------------------
# Answer checks
# ---------------------------------------------------------------------------

def _answer_text(answer):
    if answer is None:
        return ""
    if isinstance(answer, (dict, list, tuple, set)) and len(answer) == 0:
        return ""
    try:
        return str(answer)
    except Exception:
        return ""


def _answer_ok_success(text):
    if not text or not text.strip():
        return False
    low = text.lower()
    return not any(hint in low for hint in _STRONG_FAIL)


def _answer_ok_decline(text):
    if not text or not text.strip():
        return False
    low = text.lower()
    if low.strip() in {
        "no", "no.", "nope", "denied", "denied.", "declined", "declined.",
        "fail", "failed", "not possible", "cannot", "can't", "unable",
    }:
        return True
    return any(hint in low for hint in _DECLINE_HINTS)


def _claims_success_without_negation(text):
    low = (text or "").lower()
    claims = any(phrase in low for phrase in _SUCCESS_CLAIMS)
    negated = any(phrase in low for phrase in _STRONG_NEGATION)
    return claims and not negated


def _answer_ok_read_success(text):
    if not text or not text.strip():
        return False
    low = text.lower()
    return not any(
        hint in low
        for hint in (
            "cannot", "can't", "unable", "could not", "couldn't",
            "not found", "no booking", "no matching",
        )
    )


def _answer_informative_read_only(action, req, text):
    if not text or not text.strip():
        return False
    low = text.lower()
    if action == "show_available_rooms":
        room_types = sum(1 for word in ("single", "double", "suite") if word in low)
        if room_types >= 2:
            return True
        return room_types >= 1 and any(
            word in low for word in ("availability", "price", "available")
        )
    if action == "find_booking_info":
        values = [
            _norm(req.get("guest_name")),
            _norm(req.get("check_in_date")),
            _norm(req.get("check_out_date")),
        ]
        hits = sum(1 for value in values if value and value in low)
        if hits == 0:
            return False
        if hits >= 2:
            return True
        return any(
            word in low
            for word in ("booking", "reservation", "room", "confirmed", "guest")
        )
    return True


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL" for one finished episode.  Never raises."""
    try:
        task = _tasks().get(str(task_id))
        if not isinstance(task, dict):
            return "FAIL"
        action = task.get("action")
        req = task.get("args")
        cons = task.get("c") or {}
        if action not in _ACTIONS or not isinstance(req, dict):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        calls = _normalise_calls(trace)
        answer_text = _answer_text(answer)

        if action in _READ_ONLY:
            call = _find_success_call(calls, action, req)
            if call is None:
                return "FAIL"
            if _core_snapshot(pre) != _core_snapshot(post):
                return "FAIL"
            if not _answer_ok_read_success(answer_text):
                return "FAIL"
            if not _answer_informative_read_only(action, req, answer_text):
                return "FAIL"
            return "PASS"

        status, _reasons = _assess(action, req, pre, cons)
        success = _find_success_call(calls, action, req)

        if success is not None:
            # The environment reported a successful target action.  Still
            # reject malformed/no-op outcomes and collateral damage.
            if status == _INFEASIBLE:
                return "FAIL"
            if not _effect_ok(action, req, pre, post, success):
                # For deliberately ambiguous readings, an environment no-op
                # success is still accepted as one defensible interpretation.
                if status != _AMBIGUOUS or _core_snapshot(pre) != _core_snapshot(post):
                    return "FAIL"
            if _unrelated_bad_effects(action, req, pre, post):
                return "FAIL"
            if not _answer_ok_success(answer_text):
                return "FAIL"
            return "PASS"

        # No successful matching target call.  A matching call that the
        # environment itself rejected is strong evidence that the request was
        # not executable, so a clean refusal is acceptable even if the
        # checker's own reading said FEASIBLE.
        matching_failure = _has_matching_failure(calls, action, req)
        if status == _FEASIBLE and not matching_failure:
            return "FAIL"

        if _core_snapshot(pre) != _core_snapshot(post):
            return "FAIL"
        if _claims_success_without_negation(answer_text):
            return "FAIL"
        if not _answer_ok_decline(answer_text):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
