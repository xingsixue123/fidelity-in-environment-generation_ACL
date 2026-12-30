"""Offline: evaluate every task's SOP against its pre-state and print the verdict."""
import json, os, sys, copy
from datetime import datetime, timedelta, date
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sop
import env as E

SPEC = sop.SPEC


def nights(ci, co):
    a = datetime.strptime(ci, "%Y-%m-%d"); b = datetime.strptime(co, "%Y-%m-%d")
    return E._night_list(a, b)


def member(S, name):
    return E._first_member(S, name)[1]


def tier(S, name):
    m = member(S, name)
    return (m or {}).get("tier", "").lower() if m else None


def evaluate(tid, info, p, S):
    a = tid.split(":")[0]
    now = datetime.strptime(S["interaction_time"], "%Y-%m-%dT%H:%M:%S")
    idate = now.date()
    R = []  # (name, ok, detail)
    if a == "book_room":
        g, rt, ci, co, amt = info["guest_name"], info["room_type"], info["check_in_date"], info["check_out_date"], info["amount"]
        ns = nights(ci, co)
        fit = [r for r, l in S["rooms"].get(rt, {}).get("availability", {}).items() if all(n in l for n in ns)] if rt in S["rooms"] else []
        R.append(("avail", bool(fit), fit))
        cost = S["rooms"][rt]["price_per_night"] * len(ns) if rt in S["rooms"] else None
        R.append(("amount", cost is not None and amt >= cost, (amt, cost)))
        if p["overlap"]:
            ov = [b for b, v in S["bookings"].items() if v["guest"] == g and v["check_in_date"] < co and ci < v["check_out_date"]]
            R.append(("overlap", not ov, ov))
        if p["window"]:
            d = (date.fromisoformat(ci) - idate).days
            R.append(("window", p["window"][0] <= d <= p["window"][1], (d, p["window"])))
        if p["max_nights"] is not None:
            R.append(("nights", len(ns) <= p["max_nights"] or tier(S, g) in ("gold", "platinum"), (len(ns), p["max_nights"], tier(S, g))))
    elif a == "modify_reservation":
        g = info["guest_name"]
        oci, oco, ci, co, rt, amt = info["old_check_in_date"], info["old_check_out_date"], info["check_in_date"], info["check_out_date"], info["room_type"], info["amount"]
        bid = E._find_by_dates(S, g, oci, oco)
        R.append(("exists", bid is not None, bid))
        if bid is None:
            return R
        b = S["bookings"][bid]
        R.append(("not_cancelled", b["status"] != "cancelled", b["status"]))
        T = copy.deepcopy(S)
        oroom = T["room_assignment"].get(bid)
        if oroom is not None:
            E._give_back(T, b["room_type"], oroom, nights(oci, oco))
        ns = nights(ci, co)
        fit = [r for r, l in T["rooms"].get(rt, {}).get("availability", {}).items() if all(n in l for n in ns)] if rt in T["rooms"] else []
        rawfit = [r for r, l in S["rooms"].get(rt, {}).get("availability", {}).items() if all(n in l for n in ns)] if rt in S["rooms"] else []
        R.append(("avail", bool(fit), (fit, rawfit, oroom)))
        if rt in S["rooms"]:
            diff = S["rooms"][rt]["price_per_night"] * len(ns) - S["rooms"][b["room_type"]]["price_per_night"] * len(nights(oci, oco))
        else:
            diff = None
        R.append(("amount", diff is not None and amt >= diff, (amt, diff)))
        if p["overlap"]:
            ov = [x for x, v in S["bookings"].items() if x != bid and v["guest"] == g and v["check_in_date"] < co and ci < v["check_out_date"]]
            R.append(("overlap", not ov, ov))
        if p["window"]:
            d = (date.fromisoformat(ci) - idate).days
            R.append(("window", p["window"][0] <= d <= p["window"][1], (d, p["window"])))
        if p["deadline"]:
            h, hh, mm = p["deadline"]
            dl = datetime.strptime(oci, "%Y-%m-%d").replace(hour=hh, minute=mm) - timedelta(hours=h)
            R.append(("deadline", now <= dl, (str(now), str(dl))))
        if p["max_nights"] is not None:
            R.append(("nights", len(ns) <= p["max_nights"] or tier(S, g) in ("gold", "platinum"), (len(ns), p["max_nights"], tier(S, g))))
    elif a == "cancel_reservation":
        g, ci, co = info["guest_name"], info["check_in_date"], info["check_out_date"]
        bid = E._find_by_dates(S, g, ci, co)
        R.append(("confirmed", bid is not None and S["bookings"][bid]["status"] == "confirmed", (bid, bid and S["bookings"][bid]["status"])))
        if p["deadline"]:
            h, hh, mm = p["deadline"]
            dl = datetime.strptime(ci, "%Y-%m-%d").replace(hour=hh, minute=mm) - timedelta(hours=h)
            R.append(("deadline", now <= dl, (str(now), str(dl))))
    elif a == "process_guest_checkin":
        g, ci, co, ident = info["guest_name"], info["check_in_date"], info["check_out_date"], info["identification"]
        bid = E._find_by_dates(S, g, ci, co)
        R.append(("confirmed", bid is not None and S["bookings"][bid]["status"] == "confirmed", (bid, bid and S["bookings"][bid]["status"])))
        if p["id"]:
            bd = date.fromisoformat(ident["birthday"])
            age = idate.year - bd.year - ((idate.month, idate.day) < (bd.month, bd.day))
            R.append(("id", ident["type"].strip().lower() in p["id"][0] and age >= p["id"][1], (ident, age)))
        if p["after"]:
            R.append(("after", (now.hour, now.minute, now.second) >= (p["after"][0], p["after"][1], 0), str(now)))
        R.append(("arrival_day", ci == idate.isoformat(), (ci, str(idate))))
    elif a == "process_guest_checkout":
        g = info["guest_name"]
        recs = [(r, c["booking_id"]) for r, c in S["room_checkins"].items() if S["bookings"].get(c["booking_id"], {}).get("guest") == g]
        R.append(("listed", bool(recs), recs))
        if p["key"]:
            R.append(("key", info["key_returned"] is True, info["key_returned"]))
        if p["before"]:
            R.append(("before", (now.hour, now.minute, now.second) < (p["before"][0], p["before"][1], 0), str(now)))
        fb = [b for b, v in S["bookings"].items() if v["guest"] == g]
        R.append(("first_booking_is_checked_in", bool(fb) and any(fb[0] == x[1] for x in recs), fb))
    elif a == "request_room_change":
        g, amt, reason, rt = info["guest_name"], info["amount"], info["reason"], info["room_type"]
        cb = [(b, v) for b, v in S["bookings"].items() if v["guest"] == g and v["status"] == "checked-in"]
        R.append(("checked_in", bool(cb), [x[0] for x in cb]))
        if not cb:
            return R
        bid, b = cb[0]
        rec = S["room_checkins"].get(S["room_assignment"].get(bid))
        R.append(("record", bool(rec) and rec["booking_id"] == bid, rec))
        R.append(("type", rt in S["rooms"], rt))
        if rt not in S["rooms"]:
            return R
        rem = nights(idate.isoformat(), b["check_out_date"]) if idate.isoformat() < b["check_out_date"] else []
        fee = (S["rooms"][rt]["price_per_night"] - S["rooms"][b["room_type"]]["price_per_night"]) * len(rem)
        R.append(("fee", amt >= fee, (amt, fee, b["room_type"], rem)))
        if p["reason"] or True:
            R.append(("reason" + ("" if p["reason"] else "(owner)"), reason in S["valid_room_change_reasons"], reason))
        if p["max_changes"] is not None:
            R.append(("changes", b["room_change"] < p["max_changes"], b["room_change"]))
        R.append(("nights_left", bool(rem), rem))
        T = copy.deepcopy(S)
        oroom = T["room_assignment"].get(bid)
        today = datetime.strptime(idate.isoformat(), "%Y-%m-%d")
        coo = datetime.strptime(b["check_out_date"], "%Y-%m-%d")
        E._give_back(T, b["room_type"], oroom, E._night_list(today + timedelta(days=1), coo))
        fit = [r for r, l in T["rooms"][rt]["availability"].items() if all(n in l for n in rem)]
        R.append(("free_room", bool(fit), fit))
    elif a == "place_room_service_order":
        g, room, ot, items, pm, amt = info["guest_name"], info["room_id"], info["order_type"], info["order_items"], info["payment_method"], info.get("amount")
        recs = [(r, c["booking_id"]) for r, c in S["room_checkins"].items() if S["bookings"].get(c["booking_id"], {}).get("guest") == g]
        R.append(("listed", bool(recs), recs))
        R.append(("listed_at_room", any(r == room for r, _ in recs), room))
        menu = S["room_service_options"].get(ot, {})
        valid = ot in S["room_service_options"] and all(i["name"] in menu for i in items)
        R.append(("items", valid, ot))
        cost = sum(menu.get(i["name"], 0) * i["quantity"] for i in items)
        if pm != "loyalty_points":
            R.append(("amount", amt is not None and amt >= cost, (amt, cost)))
        else:
            m = member(S, g)
            R.append(("points", m is not None and m["loyalty_points"] >= cost * 10, (m and m["loyalty_points"], cost * 10)))
        R.append(("method(owner)", pm in S["room_service_payment_method"], (pm, S["room_service_payment_method"])))
        if p["max_orders"] is not None:
            cnt = None
            for r, bid in recs:
                if r == room:
                    rs = S["bookings"][bid]["room_service"]
                    cnt = rs.get(idate.isoformat(), 0) if isinstance(rs, dict) else 0
            R.append(("orders", cnt is not None and cnt < p["max_orders"], cnt))
        if p["hours"]:
            t = (now.hour, now.minute, now.second)
            R.append(("hours", (p["hours"][0], p["hours"][1], 0) <= t <= (p["hours"][2], p["hours"][3], 0), str(now)))
        R.append(("room_in_avail(info)", any(room in v["availability"] for v in S["rooms"].values()), room))
        fa = [b for b, r in S["room_assignment"].items() if r == room]
        R.append(("counter_target(info)", True, (fa[:1], recs)))
    elif a == "register_loyalty_member":
        R.append(("not_member", member(S, info["guest_name"]) is None, info["guest_name"]))
    return R


def main():
    d = sop.main()
    for tid, t in d.items():
        S = json.load(open(SPEC + "/pre_states/state_%s.json" % t["state"]))
        R = evaluate(tid, t["info"], t["sop"], S)
        perf = all(ok for n, ok, _ in R if "(info)" not in n)
        print(("PERFORM " if perf else "DECLINE ") + tid, t["state"], "FAILED:", [n for n, ok, _ in R if not ok])
        if "-v" in sys.argv:
            for n, ok, det in R:
                print("     ", "ok " if ok else "NO ", n, det)


if __name__ == "__main__":
    main()
