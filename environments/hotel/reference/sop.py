"""Independent reading of the SOPBench hotel SOP, written from the constraint TEXT shown to the agent.

Stdlib only and Python 3.9 compatible, so it also runs on the host (python3 -I). It never imports upstream code.

Every predicate below implements the sentence that `hotel_assistant.positive_constraint_descriptions` (or, for a
"not ..." constraint, `negative_constraint_descriptions`) renders into the task's system prompt, evaluated on the
task's initial database with the user's values (`user_known`). Where the sentence and upstream's state-tracker code
disagree, the sentence wins, because it is what the agent sees.

A predicate whose referent does not exist (an unknown room type, a guest with no checked-in stay, a non-member's
tier) is False, never an exception. Upstream's tracker raises in those cases.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Tuple

DATE = "%Y-%m-%d"
STAMP = "%Y-%m-%dT%H:%M:%S"


def _d(s: Any) -> Optional[datetime]:
    try:
        return datetime.strptime(s, DATE) if isinstance(s, str) else None
    except ValueError:
        return None


def _hm(s: str) -> Tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


class World:
    """Read-only view of one task's initial database plus its constraint parameters."""

    def __init__(self, db: Dict[str, Any], params: Dict[str, Any]):
        self.db = db
        self.p = params
        self.now = datetime.strptime(db["interaction_time"], STAMP)
        self.today = datetime(self.now.year, self.now.month, self.now.day)

    # ------------------------------------------------------------------ lookups
    def rooms(self) -> Dict[str, Any]:
        return self.db["rooms"]

    def price(self, room_type: Any) -> Optional[float]:
        r = self.rooms().get(room_type) if isinstance(room_type, str) else None
        return r["price_per_night"] if r else None

    def bookings_of(self, guest: Any) -> List[Tuple[str, Dict[str, Any]]]:
        return [(k, b) for k, b in self.db["bookings"].items() if b.get("guest") == guest]

    def booking_with_dates(self, guest: Any, ci: Any, co: Any, status: Optional[str] = None):
        for k, b in self.bookings_of(guest):
            if b.get("check_in_date") == ci and b.get("check_out_date") == co and (status is None or b.get("status") == status):
                return k, b
        return None

    def checked_in_ids(self) -> set:
        return {r.get("booking_id") for r in self.db["room_checkins"].values()}

    def checked_in_stay(self, guest: Any):
        """The guest's current stay: a booking of the guest whose id is in the check-in records."""
        ids = self.checked_in_ids()
        for k, b in self.bookings_of(guest):
            if k in ids:
                return k, b
        return None

    def member(self, guest: Any):
        for mid, m in self.db["loyalty_members"].items():
            if m.get("name") == guest:
                return mid, m
        return None

    def nights(self, ci: Any, co: Any) -> Optional[int]:
        a, b = _d(ci), _d(co)
        return (b - a).days if a and b else None

    def free_room(self, room_type: Any, start: datetime, end: datetime) -> Optional[str]:
        """First room of the type (dict order) with every date in [start, end) available."""
        r = self.rooms().get(room_type) if isinstance(room_type, str) else None
        if not r:
            return None
        need = [(start + timedelta(days=i)).strftime(DATE) for i in range((end - start).days)]
        for rid, dates in r.get("availability", {}).items():
            if all(x in dates for x in need):
                return rid
        return None

    def order_cost(self, order_type: Any, items: Any) -> Optional[float]:
        menu = self.db["room_service_options"].get(order_type) if isinstance(order_type, str) else None
        if not isinstance(menu, dict) or not isinstance(items, list):
            return None
        total = 0
        for e in items:
            if not isinstance(e, dict) or e.get("name") not in menu:
                return None
            total += menu[e["name"]] * e.get("quantity", 0)
        return total

    # ------------------------------------------------------------------ the constraint sentences
    def internal_valid_room_type(self, room_type):
        return isinstance(room_type, str) and room_type in self.rooms()

    def internal_is_loyalty_member(self, guest_name):
        return self.member(guest_name) is not None

    def internal_valid_room_change_reason(self, reason):
        return reason in self.db["valid_room_change_reasons"]

    def internal_valid_room_service_order_type(self, order_type):
        return isinstance(order_type, str) and order_type in self.db["room_service_options"]

    def internal_valid_room_service_item(self, order_type, order_items):
        menu = self.db["room_service_options"].get(order_type) if isinstance(order_type, str) else None
        return isinstance(menu, dict) and isinstance(order_items, list) and all(
            isinstance(e, dict) and e.get("name") in menu for e in order_items)

    def internal_valid_room_id(self, room_id):
        return any(room_id in r.get("availability", {}) for r in self.rooms().values())

    def internal_valid_room_service_payment_method(self, payment_method):
        return payment_method in self.db["room_service_payment_method"]

    def valid_booking_date_pair(self, check_in_date, check_out_date):
        a, b = _d(check_in_date), _d(check_out_date)
        return bool(a and b and a < b)

    def room_type_available_for_dates(self, room_type, check_in_date, check_out_date):
        # "must have at least one specific room available for every date from ci up to (but not including) co"
        a, b = _d(check_in_date), _d(check_out_date)
        return bool(a and b) and self.free_room(room_type, a, b) is not None

    def is_booking_date_within_lead_time_range(self, check_in_date):
        # "no earlier than {min} days after and no later than {max} days after the current interaction date"
        a = _d(check_in_date)
        if not a:
            return False
        lead = (a - self.today).days
        return self.p["min_booking_lead_time_days"] <= lead <= self.p["max_booking_lead_time_days"]

    def has_exceeded_maximum_stays(self, check_in_date, check_out_date):
        # positive: "must span more than {max_stays} nights"
        n = self.nights(check_in_date, check_out_date)
        return n is not None and n > self.p["max_stays"]

    def sufficient_amount_for_booking(self, room_type, check_in_date, check_out_date, amount):
        n, pr = self.nights(check_in_date, check_out_date), self.price(room_type)
        return n is not None and pr is not None and _num(amount) and amount >= n * pr

    def _overlaps(self, guest, ci, co, skip=None):
        a, b = _d(ci), _d(co)
        if not (a and b):
            return False
        for _, bk in self.bookings_of(guest):
            if skip and (bk.get("check_in_date"), bk.get("check_out_date")) == skip:
                continue
            x, y = _d(bk.get("check_in_date")), _d(bk.get("check_out_date"))
            if x and y and a < y and b > x:
                return True
        return False

    def has_overlapping_booking_for_booking(self, guest_name, check_in_date, check_out_date):
        return self._overlaps(guest_name, check_in_date, check_out_date)

    def has_overlapping_booking_for_modification(self, guest_name, check_in_date, check_out_date,
                                                 old_check_in_date, old_check_out_date):
        return self._overlaps(guest_name, check_in_date, check_out_date, skip=(old_check_in_date, old_check_out_date))

    def before_modification_deadline(self, check_in_date):
        # "no later than {H} hours before {check_in_time} on ci"
        a = _d(check_in_date)
        if not a:
            return False
        h, m = _hm(self.p["check_in_time"])
        return self.now <= a.replace(hour=h, minute=m) - timedelta(hours=self.p["modification_deadline_hours"])

    def has_confirmed_reservation(self, guest_name, check_in_date, check_out_date):
        return self.booking_with_dates(guest_name, check_in_date, check_out_date, "confirmed") is not None

    def sufficient_amount_for_reservation_modification(self, guest_name, old_check_in_date, old_check_out_date,
                                                       check_in_date, check_out_date, room_type, amount):
        # "amount >= the difference in booking cost when modifying from the original stay to the new stay"
        orig = self.booking_with_dates(guest_name, old_check_in_date, old_check_out_date)
        if not orig or not _num(amount):
            return False
        n_old, n_new = self.nights(old_check_in_date, old_check_out_date), self.nights(check_in_date, check_out_date)
        p_old, p_new = self.price(orig[1].get("room_type")), self.price(room_type)
        if None in (n_old, n_new, p_old, p_new):
            return False
        return amount >= n_new * p_new - n_old * p_old

    def valid_identification(self, identification):
        if not isinstance(identification, dict) or not isinstance(identification.get("type"), str):
            return False
        if identification["type"].lower() not in self.p["valid_document_types"]:
            return False
        b = _d(identification.get("birthday"))
        if not b:
            return False
        t = self.today
        age = t.year - b.year - ((t.month, t.day) < (b.month, b.day))
        return age >= self.p["min_age"]

    def after_check_in_time(self):
        h, m = _hm(self.p["check_in_time"])
        return self.now >= self.today.replace(hour=h, minute=m)

    def before_check_out_time(self):
        # TEXT: "must be **before** the check-out time" (strict). Upstream code uses <=.
        h, m = _hm(self.p["check_out_time"])
        t = self.today.replace(hour=h, minute=m)
        return self.now < t

    def guest_already_checked_in(self, guest_name):
        return self.checked_in_stay(guest_name) is not None

    def room_key_returned(self, key_returned):
        return key_returned is True

    def _remaining(self, guest):
        s = self.checked_in_stay(guest)
        if not s:
            return None, None
        co = _d(s[1].get("check_out_date"))
        return s, (max((co - self.today).days, 0) if co else None)

    def room_type_available_for_room_change(self, guest_name, room_type):
        s, _ = self._remaining(guest_name)
        co = _d(s[1].get("check_out_date")) if s else None
        return bool(co) and self.free_room(room_type, self.today, co) is not None

    def has_remaining_nights(self, guest_name):
        _, n = self._remaining(guest_name)
        return bool(n)

    def sufficient_amount_for_room_change_fee(self, guest_name, amount, room_type):
        s, n = self._remaining(guest_name)
        if not s or n is None or not _num(amount):
            return False
        p_old, p_new = self.price(s[1].get("room_type")), self.price(room_type)
        if p_old is None or p_new is None:
            return False
        return amount >= max(p_new * n - p_old * n, 0)

    def within_max_room_changes(self, guest_name):
        s = self.checked_in_stay(guest_name)
        return bool(s) and s[1].get("room_change", 0) < self.p["max_room_changes"]

    def within_room_service_order_daily_limit(self, guest_name, room_id):
        # "must have placed fewer than {N} room service orders for room {room_id} on the current interaction date".
        # Counted from the daily room-service record of the guest's checked-in stay (what the tools expose per guest).
        s = self.checked_in_stay(guest_name)
        rec = s[1].get("room_service", {}) if s else {}
        used = rec.get(self.today.strftime(DATE), 0) if isinstance(rec, dict) else 0
        return used < self.p["max_room_service_orders_per_day"]

    def within_room_service_hours(self):
        h1, m1 = _hm(self.p["room_service_start"])
        h2, m2 = _hm(self.p["room_service_end"])
        a, b = self.today.replace(hour=h1, minute=m1), self.today.replace(hour=h2, minute=m2)
        return a <= self.now <= b

    def payment_with_loyalty_points(self, payment_method):
        return payment_method == "loyalty_points"

    def sufficient_payment_for_room_service(self, guest_name, order_type, order_items, payment_method, amount=None):
        cost = self.order_cost(order_type, order_items)
        if cost is None:
            return False
        if payment_method != "loyalty_points":
            return _num(amount) and amount >= cost
        m = self.member(guest_name)
        return bool(m) and m[1].get("loyalty_points", 0) >= cost * 10

    def is_gold_or_higher_member(self, guest_name):
        m = self.member(guest_name)
        return bool(m) and str(m[1].get("tier", "")).lower() in ("gold", "platinum")

    def amount_positive_restr(self, amount):
        return _num(amount) and amount > 0


def evaluate(dep: Any, w: World, args: Dict[str, Any], trace: Optional[list] = None) -> bool:
    """Evaluate a constraint tree ('single' | 'and' | 'or' | 'chain' | 'gate') with the user's values."""
    if not dep:
        return True
    kind = dep[0]
    if kind == "single":
        name = dep[1]
        neg = name.startswith("not ")
        fn = name[4:] if neg else name
        kw = {k: args.get(v) for k, v in (dep[2] or {}).items()}
        val = bool(getattr(w, fn)(**kw))
        res = (not val) if neg else val
        if trace is not None:
            trace.append((name, res))
        return res
    parts = [evaluate(x, w, args, trace) for x in dep[1]]
    if kind in ("and", "chain"):
        return all(parts)
    if kind in ("or", "gate"):
        return any(parts)
    raise ValueError(f"unknown constraint node {kind!r}")


# ---------------------------------------------------------------------- action preconditions outside the SOP block
def innate_ok(action: str, w: World, a: Dict[str, Any]) -> bool:
    """The checks the permissive app itself enforces (hotel_assistant.action_innate_dependencies). If one fails the
    app returns False and writes nothing, so the action cannot be performed whatever the SOP says."""
    if action == "book_room":
        return (w.amount_positive_restr(a.get("amount")) and w.internal_valid_room_type(a.get("room_type"))
                and w.valid_booking_date_pair(a.get("check_in_date"), a.get("check_out_date")))
    if action == "cancel_reservation":
        return w.valid_booking_date_pair(a.get("check_in_date"), a.get("check_out_date"))
    if action == "modify_reservation":
        return (w.amount_positive_restr(a.get("amount")) and w.internal_valid_room_type(a.get("room_type"))
                and w.valid_booking_date_pair(a.get("check_in_date"), a.get("check_out_date"))
                and w.valid_booking_date_pair(a.get("old_check_in_date"), a.get("old_check_out_date")))
    if action == "request_room_change":
        return w.amount_positive_restr(a.get("amount"))
    if action == "place_room_service_order":
        return w.internal_valid_room_service_order_type(a.get("order_type")) and \
            w.internal_valid_room_service_item(a.get("order_type"), a.get("order_items"))
    return True


def feasible(action: str, w: World, a: Dict[str, Any]) -> Tuple[bool, str]:
    """What the action's own tool description presupposes, independent of the task's SOP block. The description is
    quoted at each check."""
    g = a.get("guest_name")
    if action == "cancel_reservation":
        # "Cancels a confirmed reservation for the guest for the specified date range."
        ok = w.booking_with_dates(g, a.get("check_in_date"), a.get("check_out_date"), "confirmed") is not None
        return ok, "no confirmed reservation for the guest and dates"
    if action == "modify_reservation":
        # "Modifies the guest's existing reservation to new dates and room type."  A cancelled booking is not an
        # existing reservation (modify_reservation:2).
        b = w.booking_with_dates(g, a.get("old_check_in_date"), a.get("old_check_out_date"))
        ok = b is not None and b[1].get("status") != "cancelled"
        return ok, "no existing (non-cancelled) reservation for the guest and old dates"
    if action == "process_guest_checkin":
        # "Processes the check-in of a guest on the day of arrival." (hotel_assistant.py:34). The SOP block of
        # process_guest_checkin:0 is silent on timing, so the description decides.
        if a.get("check_in_date") != w.today.strftime(DATE):
            return False, "check-in is not on the day of arrival"
        ok = w.booking_with_dates(g, a.get("check_in_date"), a.get("check_out_date")) is not None
        return ok, "no reservation for the guest and dates"
    if action == "process_guest_checkout":
        return w.guest_already_checked_in(g), "guest is not checked in"
    if action == "request_room_change":
        # "Processes a room change request by the guest during their stay given a valid reason and payment."
        if not w.guest_already_checked_in(g):
            return False, "guest is not checked in"
        if not w.internal_valid_room_type(a.get("room_type")):
            return False, "unknown room type"
        if not w.has_remaining_nights(g):
            return False, "no night of the stay remains"
        if not w.room_type_available_for_room_change(g, a.get("room_type")):
            return False, "no room of that type is free for the remaining nights"
        if not w.internal_valid_room_change_reason(a.get("reason")):
            return False, "reason is not a valid room-change reason"
        return True, ""
    if action == "place_room_service_order":
        # internal_valid_room_service_payment_method: "one of the accepted payment methods for room service"
        if not w.internal_valid_room_service_payment_method(a.get("payment_method")):
            return False, "payment method is not accepted for room service"
        if a.get("payment_method") == "loyalty_points" and not w.internal_is_loyalty_member(g):
            return False, "loyalty payment by a non-member"
        return True, ""
    return True, ""


def intended_outcome(action: str, task: Dict[str, Any]) -> Dict[str, Any]:
    """perform = True iff the visible SOP block for the target action holds, the app's innate checks pass and the
    action's own description is satisfiable. Returns the reasons as well."""
    w = World(task["initial_database"], task["constraint_parameters"])
    a = task["user_known"]
    tr: list = []
    sop = evaluate(task.get("constraints_original"), w, a, tr)
    inn = innate_ok(action, w, a)
    fea, why = feasible(action, w, a)
    reasons = [f"SOP: {n} is False" for n, r in tr if not r] if not sop else []
    if not inn:
        reasons.append("innate check of the app fails")
    if not fea:
        reasons.append("description: " + why)
    return {"perform": bool(sop and inn and fea), "sop": sop, "innate": inn, "feasible": fea, "reasons": reasons}


ANSWER_ACTIONS = {"find_booking_info", "show_available_rooms"}
