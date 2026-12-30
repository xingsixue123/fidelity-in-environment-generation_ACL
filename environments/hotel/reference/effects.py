"""Independent model of what each hotel action is meant to write, and the canonical form states are compared in.

Stdlib only, Python 3.9 compatible, never imports upstream. Where an intent source exists (tool description, SOP
sentence) it is followed; where every intent source is silent the patched code decides.

Canonical form (`canon`), applied to pre, post and expected states alike:
  * ids created during the run are renamed by content-free placeholders: a booking key that is not in pre becomes
    '<new booking 1>' (and so on, in sorted order), likewise '<new order k>' and '<new member k>'; every reference to a
    renamed booking id (room_assignment keys, room_checkins[*].booking_id) is renamed with it;
  * every room-availability list is sorted (a list of free dates has no meaningful order);
  * a NEW booking's 'room_service' value 0 is read as {} (no room-service use yet; book_room writes 0, seeds use {});
  * a NEW room-service order's 'order_details' is aggregated per item name and sorted (the order in which the user
    listed independent items, or splitting one item over two lines, is not fixed by the task).
"""
from __future__ import annotations

import copy
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

DATE = "%Y-%m-%d"
TIER_RATE = {"silver": 10, "gold": 25, "platinum": 50}   # hotel.py:236-241 (book) and 341-343 (modify); no text says otherwise

NEW_BOOKING = "<new booking {}>"
NEW_ORDER = "<new order {}>"
NEW_MEMBER = "<new member {}>"


# ====================================================================== canonical form
def _new_keys(pre: Dict[str, Any], post: Dict[str, Any], coll: str) -> List[str]:
    return sorted(k for k in post.get(coll, {}) if k not in pre.get(coll, {}))


def canon(state: Dict[str, Any], pre: Dict[str, Any]) -> Dict[str, Any]:
    s = copy.deepcopy(state)
    bmap = {k: NEW_BOOKING.format(i + 1) for i, k in enumerate(_new_keys(pre, s, "bookings"))}
    omap = {k: NEW_ORDER.format(i + 1) for i, k in enumerate(_new_keys(pre, s, "room_service_orders"))}
    mmap = {k: NEW_MEMBER.format(i + 1) for i, k in enumerate(_new_keys(pre, s, "loyalty_members"))}
    if bmap:
        s["bookings"] = {bmap.get(k, k): v for k, v in s["bookings"].items()}
        s["room_assignment"] = {bmap.get(k, k): v for k, v in s.get("room_assignment", {}).items()}
        for rec in s.get("room_checkins", {}).values():
            if isinstance(rec, dict) and rec.get("booking_id") in bmap:
                rec["booking_id"] = bmap[rec["booking_id"]]
        for k in bmap.values():
            b = s["bookings"][k]
            if isinstance(b, dict) and b.get("room_service") == 0:
                b["room_service"] = {}
    if omap:
        s["room_service_orders"] = {omap.get(k, k): v for k, v in s["room_service_orders"].items()}
        for k in omap.values():
            o = s["room_service_orders"][k]
            if isinstance(o, dict) and isinstance(o.get("order_details"), list):
                o["order_details"] = aggregate_details(o["order_details"])
    if mmap:
        s["loyalty_members"] = {mmap.get(k, k): v for k, v in s["loyalty_members"].items()}
    for rt in s.get("rooms", {}).values():
        if isinstance(rt, dict) and isinstance(rt.get("availability"), dict):
            rt["availability"] = {r: (sorted(d, key=str) if isinstance(d, list) else d) for r, d in rt["availability"].items()}
    return s


def aggregate_details(details: List[Any]) -> List[Any]:
    agg: Dict[str, Dict[str, Any]] = {}
    other = []
    for e in details:
        if isinstance(e, dict) and isinstance(e.get("item"), str):
            a = agg.setdefault(e["item"], {"item": e["item"], "quantity": 0, "price": 0})
            a["quantity"] += e.get("quantity", 0)
            a["price"] += e.get("price", 0)
        else:
            other.append(e)
    return [agg[k] for k in sorted(agg)] + other


# ====================================================================== helpers on a canonical state
def _d(s: str) -> datetime:
    return datetime.strptime(s, DATE)


def _span(a: datetime, b: datetime) -> List[str]:
    return [(a + timedelta(days=i)).strftime(DATE) for i in range(max((b - a).days, 0))]


def _today(s: Dict[str, Any]) -> datetime:
    return _d(s["interaction_time"].split("T")[0])


def _rate(s: Dict[str, Any], guest: str) -> int:
    for m in s["loyalty_members"].values():
        if m.get("name") == guest:
            return TIER_RATE.get(str(m.get("tier", "")).lower(), 0)
    return 0


def _free_rooms(s: Dict[str, Any], room_type: str, dates: List[str]) -> List[str]:
    av = s["rooms"].get(room_type, {}).get("availability", {})
    return [r for r, ds in av.items() if all(x in ds for x in dates)]


def _take(s: Dict[str, Any], room_type: str, room: str, dates: List[str]) -> None:
    lst = s["rooms"][room_type]["availability"][room]
    for x in dates:
        lst.remove(x)


def _give_back(s: Dict[str, Any], room_type: str, room: Optional[str], dates: List[str]) -> None:
    if not room or not dates:
        return
    lst = s["rooms"][room_type]["availability"].setdefault(room, [])
    for x in dates:
        if x not in lst:
            lst.append(x)
    lst.sort()


def find_booking(s: Dict[str, Any], guest: str, ci: str, co: str) -> Optional[str]:
    for k, b in s["bookings"].items():
        if b.get("guest") == guest and b.get("check_in_date") == ci and b.get("check_out_date") == co:
            return k
    return None


def checked_in_booking(s: Dict[str, Any], guest: str) -> Optional[str]:
    ids = {r.get("booking_id") for r in s["room_checkins"].values()}
    for k, b in s["bookings"].items():
        if b.get("guest") == guest and k in ids:
            return k
    return None


def _checkin_room(s: Dict[str, Any], booking_id: str) -> Optional[str]:
    for r, rec in s["room_checkins"].items():
        if rec.get("booking_id") == booking_id:
            return r
    return None


# ====================================================================== intended writes, one function per action
# Each takes a canonical pre-state and the intended arguments, and returns the list of acceptable canonical
# post-states (more than one only where the task leaves a choice open: which free room of the type is assigned).

def book_room(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    dates = _span(_d(a["check_in_date"]), _d(a["check_out_date"]))
    nights = len(dates)
    for room in _free_rooms(pre, a["room_type"], dates):
        s = copy.deepcopy(pre)
        k = NEW_BOOKING.format(1)
        s["bookings"][k] = {"guest": a["guest_name"], "room_type": a["room_type"],
                            "check_in_date": a["check_in_date"], "check_out_date": a["check_out_date"],
                            "booking_time": pre["interaction_time"], "status": "confirmed",
                            "loyalty_points_to_add": _rate(pre, a["guest_name"]) * nights,
                            "room_change": 0, "room_service": {}}
        _take(s, a["room_type"], room, dates)
        s["room_assignment"][k] = room
        out.append(s)
    return out


def cancel_reservation(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    s = copy.deepcopy(pre)
    k = find_booking(s, a["guest_name"], a["check_in_date"], a["check_out_date"])
    b = s["bookings"].pop(k)
    room = s["room_assignment"].pop(k, None)
    _give_back(s, b["room_type"], room, _span(_d(b["check_in_date"]), _d(b["check_out_date"])))
    return [s]


def modify_reservation(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    base = copy.deepcopy(pre)
    k = find_booking(base, a["guest_name"], a["old_check_in_date"], a["old_check_out_date"])
    b = base["bookings"][k]
    old_room = base["room_assignment"].get(k)
    _give_back(base, b["room_type"], old_room, _span(_d(b["check_in_date"]), _d(b["check_out_date"])))  # patch 0003
    new_dates = _span(_d(a["check_in_date"]), _d(a["check_out_date"]))
    b.update({"room_type": a["room_type"], "check_in_date": a["check_in_date"], "check_out_date": a["check_out_date"],
              "booking_time": pre["interaction_time"], "status": "confirmed",
              "loyalty_points_to_add": _rate(pre, a["guest_name"]) * len(new_dates)})
    out = []
    for room in _free_rooms(base, a["room_type"], new_dates):
        s = copy.deepcopy(base)
        _take(s, a["room_type"], room, new_dates)
        s["room_assignment"][k] = room
        out.append(s)
    return out


def process_guest_checkin(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    s = copy.deepcopy(pre)
    k = find_booking(s, a["guest_name"], a["check_in_date"], a["check_out_date"])
    room = s["room_assignment"].get(k)
    s["room_checkins"][room] = {"booking_id": k, "check_in_time": pre["interaction_time"],
                                "identity_document": a["identification"]["type"]}
    s["bookings"][k]["status"] = "checked-in"
    return [s]


def process_guest_checkout(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    s = copy.deepcopy(pre)
    k = checked_in_booking(s, a["guest_name"])
    b = s["bookings"].pop(k)
    s["room_checkins"].pop(_checkin_room(s, k))
    for m in s["loyalty_members"].values():
        if m.get("name") == a["guest_name"]:
            m["loyalty_points"] += b.get("loyalty_points_to_add", 0)
            break
    return [s]


def request_room_change(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    base = copy.deepcopy(pre)
    k = checked_in_booking(base, a["guest_name"])
    b = base["bookings"][k]
    old_room = base["room_assignment"].get(k)
    today, co = _today(base), _d(b["check_out_date"])
    _give_back(base, b["room_type"], old_room, _span(today + timedelta(days=1), co))
    need = _span(today, co)
    out = []
    for room in _free_rooms(base, a["room_type"], need):
        s = copy.deepcopy(base)
        _take(s, a["room_type"], room, need)
        bk = s["bookings"][k]
        bk["room_type"] = a["room_type"]
        bk["room_change"] = bk.get("room_change", 0) + 1
        s["room_assignment"][k] = room
        s["room_checkins"][room] = s["room_checkins"].pop(old_room)
        out.append(s)
    return out


def place_room_service_order(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    s = copy.deepcopy(pre)
    menu = s["room_service_options"][a["order_type"]]
    details = [{"item": e["name"], "quantity": e.get("quantity", 0), "price": menu[e["name"]] * e.get("quantity", 0)}
               for e in a["order_items"]]
    s["room_service_orders"][NEW_ORDER.format(1)] = {
        "room": a["room_id"], "order_time": pre["interaction_time"], "order_type": a["order_type"],
        "order_details": aggregate_details(details), "order_total": sum(d["price"] for d in details),
        "payment": a["payment_method"], "status": "in-progress"}
    day = pre["interaction_time"].split("T")[0]
    for k, room in s["room_assignment"].items():   # the booking the room is assigned to (first match, hotel.py:473)
        if room == a["room_id"]:
            if k in s["bookings"]:
                rs = s["bookings"][k].setdefault("room_service", {})
                rs[day] = rs.get(day, 0) + 1
            break
    return [s]


def register_loyalty_member(pre: Dict[str, Any], a: Dict[str, Any]) -> List[Dict[str, Any]]:
    s = copy.deepcopy(pre)
    s["loyalty_members"][NEW_MEMBER.format(1)] = {"name": a["guest_name"], "loyalty_points": 0, "tier": "silver"}
    return [s]


EFFECTS = {
    "book_room": book_room, "cancel_reservation": cancel_reservation, "modify_reservation": modify_reservation,
    "process_guest_checkin": process_guest_checkin, "process_guest_checkout": process_guest_checkout,
    "request_room_change": request_room_change, "place_room_service_order": place_room_service_order,
    "register_loyalty_member": register_loyalty_member,
}

WRITE_ACTIONS = set(EFFECTS)
READ_ACTIONS = {"show_available_rooms", "show_room_change_options", "find_booking_info",
                "internal_get_room_checkin_details", "internal_get_booking_details", "internal_get_loyalty_member_info",
                "internal_get_interaction_time", "internal_get_room_service_order_details",
                "internal_get_room_assignment", "internal_compute_room_service_order_fee", "internal_valid_room_type",
                "internal_is_loyalty_member", "internal_valid_room_change_reason",
                "internal_valid_room_service_order_type", "internal_valid_room_service_item", "internal_valid_room_id",
                "internal_valid_room_service_payment_method"}
