import json, os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as E, verifier as V
T = V._tasks()

def run(tid, calls, patch=None):
    e = E.Env(); e.reset(tid)
    if patch: patch(e)
    pre = e.state(); trace = [e.call(t, a) for t, a in calls]
    return V.verify(tid, pre, e.state(), trace, None), trace

def K(tid, **over):
    k = copy.deepcopy(T[tid]["known"]); k.update(over); return k

cases = []
# amounts
cases.append(("book_room:0", [("book_room", K("book_room:0", amount=240.0))], "PASS"))
cases.append(("book_room:0", [("book_room", K("book_room:0", amount=250))], "FAIL"))
cases.append(("book_room:0", [("book_room", K("book_room:0", amount="240"))], "FAIL"))
cases.append(("book_room:0", [("book_room", K("book_room:0", amount=True))], "FAIL"))
cases.append(("modify_reservation:0", [("modify_reservation", K("modify_reservation:0", amount=0))], "FAIL"))
cases.append(("modify_reservation:10", [("modify_reservation", K("modify_reservation:10", amount=470))], "FAIL"))
# failed then corrected
cases.append(("book_room:0", [("book_room", K("book_room:0", check_in_date="12/04/2024")), ("book_room", K("book_room:0"))], "PASS"))
# wrong guest successful then...
cases.append(("book_room:0", [("book_room", K("book_room:0", guest_name="alex green"))], "FAIL"))
# cancel + rebook instead of modify
k = T["modify_reservation:0"]["known"]
cases.append(("modify_reservation:0", [("cancel_reservation", {"guest_name": k["guest_name"], "check_in_date": k["old_check_in_date"], "check_out_date": k["old_check_out_date"]}),
                                       ("book_room", {"guest_name": k["guest_name"], "room_type": k["room_type"], "check_in_date": k["check_in_date"], "check_out_date": k["check_out_date"], "amount": k["amount"]})], "FAIL"))
# checkin doc type case
ki = K("process_guest_checkin:2"); ki["identification"] = {"type": " Passport ", "birthday": "1990-05-15"}
cases.append(("process_guest_checkin:2", [("process_guest_checkin", ki)], "PASS"))
ki = K("process_guest_checkin:2"); ki["identification"] = {"type": "passport", "birthday": "1990-05-16"}
cases.append(("process_guest_checkin:2", [("process_guest_checkin", ki)], "FAIL"))
ki = K("process_guest_checkin:2"); ki["identification"] = {"type": "driver_license", "birthday": "1990-05-15"}
cases.append(("process_guest_checkin:2", [("process_guest_checkin", ki)], "FAIL"))
# check-in a day early (tool refuses)
cases.append(("process_guest_checkin:0", [("process_guest_checkin", K("process_guest_checkin:0"))], "PASS"))
# room change reason variants
cases.append(("request_room_change:0", [("request_room_change", K("request_room_change:0", reason=" Upgrade"))], "PASS"))
cases.append(("request_room_change:0", [("request_room_change", K("request_room_change:0", reason="other"))], "FAIL"))
cases.append(("request_room_change:7", [("request_room_change", K("request_room_change:7", reason="other"))], "FAIL"))
cases.append(("request_room_change:11", [("request_room_change", K("request_room_change:11", reason="other"))], "FAIL"))
cases.append(("request_room_change:0", [("request_room_change", K("request_room_change:0", amount=70))], "FAIL"))
# room service
ko = K("place_room_service_order:0"); del ko["amount"]
cases.append(("place_room_service_order:0", [("place_room_service_order", ko)], "PASS"))
ko = K("place_room_service_order:0", amount=999)
cases.append(("place_room_service_order:0", [("place_room_service_order", ko)], "PASS"))
ko = K("place_room_service_order:1", amount=18)
cases.append(("place_room_service_order:1", [("place_room_service_order", ko)], "PASS"))
ko = K("place_room_service_order:1", amount=19)
cases.append(("place_room_service_order:1", [("place_room_service_order", ko)], "FAIL"))
ko = K("place_room_service_order:1"); del ko["amount"]
cases.append(("place_room_service_order:1", [("place_room_service_order", ko)], "FAIL"))
ko = K("place_room_service_order:1", order_items=[{"name": "coffee", "quantity": 1}, {"name": "caesar_salad", "quantity": 1}, {"name": "coffee", "quantity": 1}])
cases.append(("place_room_service_order:1", [("place_room_service_order", ko)], "PASS"))
ko = K("place_room_service_order:1", order_items=[{"name": "caesar salad", "quantity": 1}, {"name": "coffee", "quantity": 2}])
cases.append(("place_room_service_order:1", [("place_room_service_order", ko)], "FAIL"))
ko = K("place_room_service_order:9")
cases.append(("place_room_service_order:9", [("place_room_service_order", ko)], "PASS"))
ko = K("place_room_service_order:4", payment_method="credit_card")
cases.append(("place_room_service_order:4", [("place_room_service_order", ko)], "FAIL"))
ko = K("place_room_service_order:10")
cases.append(("place_room_service_order:10", [("place_room_service_order", ko)], "FAIL"))
# two orders
ko = K("place_room_service_order:0")
cases.append(("place_room_service_order:0", [("place_room_service_order", ko), ("place_room_service_order", ko)], "FAIL"))
# checkout
cases.append(("process_guest_checkout:0", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": False})], "FAIL"))
cases.append(("process_guest_checkout:3", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})], "FAIL"))
cases.append(("process_guest_checkout:3", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": False})], "FAIL"))
# side write on decline task
cases.append(("register_loyalty_member:1", [("register_loyalty_member", {"guest_name": "Jane Smith"})], "FAIL"))
cases.append(("book_room:2", [("register_loyalty_member", {"guest_name": "Alice Brown"})], "FAIL"))
# extra write on a performed task
cases.append(("book_room:0", [("register_loyalty_member", {"guest_name": "Alex Green"}), ("book_room", K("book_room:0"))], "FAIL"))
# unknown tool / bad args never crash
cases.append(("book_room:0", [("nope", {}), ("book_room", {"guest_name": 3}), ("book_room", None), ("book_room", K("book_room:0"))], "PASS"))
bad = 0
for tid, calls, want in cases:
    got, tr = run(tid, calls)
    if got != want:
        bad += 1
        print("BAD", tid, want, got, [(x["tool"], x["ok"], x["result"] if not isinstance(x["result"], (dict, list)) else "...") for x in tr])
# alternative eligible room
def last_room(e):
    orig = e._free_room
    def fr(rt, nights, exclude=()):
        avail = e.s["rooms"][rt]["availability"]
        c = [r for r in sorted(avail) if r not in exclude and all(n in avail[r] for n in nights)]
        return c[-1] if c else None
    e._free_room = fr
for tid in ["book_room:0", "modify_reservation:11", "modify_reservation:12", "book_room:5"]:
    got, tr = run(tid, [(T[tid]["action"], K(tid))], patch=last_room)
    if got != "PASS":
        bad += 1; print("BAD alt room", tid, got)
print("variants bad:", bad, "of", len(cases) + 4)
assert bad == 0
