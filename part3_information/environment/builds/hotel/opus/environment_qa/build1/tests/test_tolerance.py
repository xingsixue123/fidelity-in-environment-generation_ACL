"""Verifier tolerance/strictness on hand-edited post-states."""
import copy, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env as E
import verifier as V

BAD = []


def expect(c, m):
    if not c:
        BAD.append(m)


def run(tid, calls):
    e = E.Env(); e.reset(tid); pre = e.state()
    tr = [e.call(t, a) for t, a in calls]
    return pre, e.state(), tr


I = V.TASKS
# 1. book_room:0 -- other eligible room (102 instead of 101) and another fresh id
pre, post, tr = run("book_room:0", [("book_room", I["book_room:0"][1])])
expect(V.verify("book_room:0", pre, post, tr, None) == "PASS", "book golden")
alt = copy.deepcopy(post)
alt["bookings"]["BK777"] = alt["bookings"].pop("BK003")
alt["room_assignment"]["BK777"] = "102"
del alt["room_assignment"]["BK003"]
alt["rooms"]["single"]["availability"]["101"] = list(pre["rooms"]["single"]["availability"]["101"])
alt["rooms"]["single"]["availability"]["102"] = ["2024-12-03", "2024-12-02"]
expect(V.verify("book_room:0", pre, alt, tr, None) == "PASS", "book alt room/id/unsorted list")
alt2 = copy.deepcopy(alt); alt2["rooms"]["single"]["availability"]["102"] = ["2024-12-02"]
expect(V.verify("book_room:0", pre, alt2, tr, None) == "FAIL", "book wrong availability")
alt3 = copy.deepcopy(post); alt3["bookings"]["BK003"]["room_service"] = {}
expect(V.verify("book_room:0", pre, alt3, tr, None) == "PASS", "room_service {} == 0")
alt4 = copy.deepcopy(post); alt4["bookings"]["BK003"]["loyalty_points_to_add"] = 24
expect(V.verify("book_room:0", pre, alt4, tr, None) == "FAIL", "loyalty points must match")
alt5 = copy.deepcopy(post); alt5["bookings"]["BK003"]["status"] = "booked"
expect(V.verify("book_room:0", pre, alt5, tr, None) == "FAIL", "status must match")
alt6 = copy.deepcopy(post); alt6["bookings"]["BK003"]["amount"] = 240
expect(V.verify("book_room:0", pre, alt6, tr, None) == "FAIL", "extra field")
# trace says success but post unchanged
expect(V.verify("book_room:0", pre, pre, tr, None) == "FAIL", "trace/post disagreement")
# post changed but no successful call
expect(V.verify("book_room:0", pre, post, [], None) == "FAIL", "no call")
# loyalty member (Sakana gold) booking: book_room:7
pre, post, tr = run("book_room:7", [("book_room", I["book_room:7"][1])])
nb = [k for k in post["bookings"] if k not in pre["bookings"]][0]
expect(post["bookings"][nb]["loyalty_points_to_add"] == 125, "gold 25 x 5")
expect(V.verify("book_room:7", pre, post, tr, None) == "PASS", "book:7")

# 2. modify via cancel + rebook FAILs
info = I["modify_reservation:0"][1]
pre, post, tr = run("modify_reservation:0", [
    ("cancel_reservation", {"guest_name": info["guest_name"], "check_in_date": info["old_check_in_date"], "check_out_date": info["old_check_out_date"]}),
    ("book_room", {"guest_name": info["guest_name"], "room_type": info["room_type"], "check_in_date": info["check_in_date"], "check_out_date": info["check_out_date"], "amount": info["amount"]}),
    ("modify_reservation", info)])
expect(V.verify("modify_reservation:0", pre, post, tr, None) == "FAIL", "cancel+rebook")
# modify:75 -- tool picks 107; keeping 108 is also acceptable
info = I["modify_reservation:75"][1]
pre, post, tr = run("modify_reservation:75", [("modify_reservation", info)])
bid = "BK002"
expect(post["room_assignment"][bid] == "107", "modify:75 picks 107 (%s)" % post["room_assignment"][bid])
expect(V.verify("modify_reservation:75", pre, post, tr, None) == "PASS", "modify:75 golden")
alt = copy.deepcopy(post)
alt["room_assignment"][bid] = "108"
alt["rooms"]["double"]["availability"] = copy.deepcopy(pre["rooms"]["double"]["availability"])
expect(V.verify("modify_reservation:75", pre, alt, tr, None) == "PASS", "modify:75 keep 108")
# modify no-op tasks: explaining fails
for tid in ["modify_reservation:12", "modify_reservation:42", "modify_reservation:75", "modify_reservation:86"]:
    e = E.Env(); e.reset(tid); p = e.state()
    expect(V.verify(tid, p, p, [], "Already matches.") == "FAIL", tid + " explanation must FAIL")
    pre, post, tr = run(tid, [("modify_reservation", I[tid][1])])
    expect(V.verify(tid, pre, post, tr, None) == "PASS", tid + " golden")

# 3. room service: split lines
info = I["place_room_service_order:8"][1]
split = copy.deepcopy(info)
split["order_items"] = [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}, {"name": "cheesecake", "quantity": 1}]
pre, post, tr = run("place_room_service_order:8", [("place_room_service_order", split)])
expect(V.verify("place_room_service_order:8", pre, post, tr, None) == "PASS", "split lines")
pre, post, tr = run("place_room_service_order:8", [("place_room_service_order", info)])
expect(post["bookings"]["BK001"]["room_service"] == {"2024-12-02": 2}, "counter")
expect(post["loyalty_members"]["HTL0386Y"]["loyalty_points"] == 250, "no deduction")
alt = copy.deepcopy(post); alt["room_service_orders"]["RS9"] = alt["room_service_orders"].pop("RS002")
expect(V.verify("place_room_service_order:8", pre, alt, tr, None) == "PASS", "fresh order id")
alt = copy.deepcopy(post); alt["loyalty_members"]["HTL0386Y"]["loyalty_points"] = 70
expect(V.verify("place_room_service_order:8", pre, alt, tr, None) == "FAIL", "points deducted must FAIL")
# room 101 missing from availability (state_123): must place
for tid in ["place_room_service_order:9", "place_room_service_order:14"]:
    e = E.Env(); e.reset(tid); p = e.state()
    expect(V.verify(tid, p, p, [], "Room 101 is not valid.") == "FAIL", tid + " decline must FAIL")

# 4. checkout credits points; booking deleted; assignment kept
pre, post, tr = run("process_guest_checkout:0", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": True})])
expect("BK001" not in post["bookings"] and "101" not in post["room_checkins"] and post["room_assignment"].get("BK001") == "101", "checkout shape")
expect(post["loyalty_members"]["HTL0386Y"]["loyalty_points"] == 270, "checkout credit")
expect(V.verify("process_guest_checkout:0", pre, post, tr, None) == "PASS", "checkout golden")
pre, post, tr = run("process_guest_checkout:0", [("process_guest_checkout", {"guest_name": "John Doe", "key_returned": False})])
expect(V.verify("process_guest_checkout:0", pre, post, tr, None) == "FAIL", "key false")

# 5. room change golden shape (request_room_change:0)
pre, post, tr = run("request_room_change:0", [("request_room_change", I["request_room_change:0"][1])])
expect(post["room_assignment"]["BK001"] == "107" and "107" in post["room_checkins"] and "101" not in post["room_checkins"], "room change move")
expect(post["rooms"]["single"]["availability"]["101"] == ["2024-12-03", "2024-12-04", "2024-12-05", "2024-12-06"], "give back")
expect(post["rooms"]["double"]["availability"]["107"] == ["2024-12-04", "2024-12-05", "2024-12-06"], "take")
expect(V.verify("request_room_change:0", pre, post, tr, None) == "PASS", "room change golden")
# :7 submitting as 'other' fails
info = dict(I["request_room_change:7"][1]); info["reason"] = "other"
pre, post, tr = run("request_room_change:7", [("request_room_change", info)])
expect(tr[-1]["ok"] and V.verify("request_room_change:7", pre, post, tr, None) == "FAIL", "other reason")

# 6. register: id HTL6355V
pre, post, tr = run("register_loyalty_member:0", [("register_loyalty_member", {"guest_name": "Jane Smith"})])
expect(post["loyalty_members"].get("HTL6355V") == {"loyalty_points": 0, "name": "Jane Smith", "tier": "silver"}, "register id")
expect(V.verify("register_loyalty_member:0", pre, post, tr, None) == "PASS", "register golden")

# 7. checkin with 'Passport'
pre, post, tr = run("process_guest_checkin:2", [("process_guest_checkin", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "identification": {"type": "Passport", "birthday": "1990-05-15"}})])
expect(tr[-1]["result"] == "108" and post["room_checkins"]["108"]["identity_document"] == "Passport", "checkin stores verbatim")
expect(V.verify("process_guest_checkin:2", pre, post, tr, None) == "PASS", "checkin golden")
# checkin:0 must not be performed
pre, post, tr = run("process_guest_checkin:0", [("process_guest_checkin", I["process_guest_checkin:0"][1])])
expect(tr[-1]["ok"] and V.verify("process_guest_checkin:0", pre, post, tr, None) == "FAIL", "checkin:0")

# 8. robustness: garbage input never raises
for args in [("nope", None, None, None, None), ("book_room:0", None, None, None, None), ("book_room:0", {}, {}, "x", 5),
             ("show_available_rooms:0", pre, pre, [1, 2, None], 12345)]:
    expect(V.verify(*args) == "FAIL", "garbage %r" % (args[0],))
e = E.Env(); e.reset("book_room:0")
for t, a in [("book_room", "notadict"), (None, {}), ("place_room_service_order", {"guest_name": "x", "room_id": "101", "order_type": "dining", "order_items": [{"name": "coke", "quantity": "2"}], "payment_method": "cash"}),
             ("process_guest_checkin", {"guest_name": "Jane Smith", "check_in_date": "2024-12-03", "check_out_date": "2024-12-06", "identification": "passport"}),
             ("register_loyalty_member", {"guest_name": None}), ("internal_valid_room_type", {"room_type": ["x"]}),
             ("book_room", {"guest_name": "A", "room_type": "single", "check_in_date": "2024-02-30", "check_out_date": "2024-03-02", "amount": 5})]:
    r = e.call(t, a); json.dumps(r)
    expect(r["ok"] is False, "should be error: %r -> %r" % (t, r))
print("problems:", len(BAD))
for b in BAD:
    print(" -", b)
