"""Latitude cases: other fresh IDs, other eligible rooms, encodings."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env as envmod, verifier

fails = []
def expect(name, got, want):
    if got != want: fails.append((name, got, want))

def base(tid, calls):
    e = envmod.Env(); e.reset(tid); pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return pre, e.state(), trace

# book_room:0 - single 12-04..12-07: 101 and 102 both free; env picks 101
t = verifier.TASKS["book_room:0"]; u = t["uki"]
pre, post, trace = base("book_room:0", [("book_room", u)])
expect("book0 env", verifier.verify("book_room:0", pre, post, trace, None), "PASS")
# other id
p2 = copy.deepcopy(post); p2["bookings"]["BK777"] = p2["bookings"].pop("BK003"); p2["room_assignment"]["BK777"] = p2["room_assignment"].pop("BK003")
expect("book0 other id", verifier.verify("book_room:0", pre, p2, trace, None), "PASS")
# room_service {} instead of 0
p3 = copy.deepcopy(post); p3["bookings"]["BK003"]["room_service"] = {}
expect("book0 rs {}", verifier.verify("book_room:0", pre, p3, trace, None), "PASS")
# other eligible room 102
p4 = copy.deepcopy(pre)
p4["bookings"]["BK003"] = copy.deepcopy(post["bookings"]["BK003"]); p4["room_assignment"]["BK003"] = "102"
for d in ["2024-12-04", "2024-12-05", "2024-12-06"]: p4["rooms"]["single"]["availability"]["102"].remove(d)
expect("book0 room 102", verifier.verify("book_room:0", pre, p4, trace, None), "PASS")
# room 102 assigned but availability of 101 taken: mismatch
p5 = copy.deepcopy(post); p5["room_assignment"]["BK003"] = "102"
expect("book0 inconsistent", verifier.verify("book_room:0", pre, p5, trace, None), "FAIL")
# wrong booking_time
p6 = copy.deepcopy(post); p6["bookings"]["BK003"]["booking_time"] = "2024-12-02T20:05:00"
expect("book0 time", verifier.verify("book_room:0", pre, p6, trace, None), "FAIL")
# wrong loyalty points
p7 = copy.deepcopy(post); p7["bookings"]["BK003"]["loyalty_points_to_add"] = 30
expect("book0 pts", verifier.verify("book_room:0", pre, p7, trace, None), "FAIL")
# trace says success but post unchanged
expect("book0 trace-only", verifier.verify("book_room:0", pre, pre, trace, None), "FAIL")
# unsorted availability list is fine
p8 = copy.deepcopy(post); p8["rooms"]["single"]["availability"]["102"].reverse()
expect("book0 unsorted", verifier.verify("book_room:0", pre, p8, trace, None), "PASS")
# amount bool
tb = copy.deepcopy(trace); tb[0]["args"]["amount"] = True
expect("book0 bool amount", verifier.verify("book_room:0", pre, post, tb, None), "FAIL")

# register: other id accepted
t = verifier.TASKS["register_loyalty_member:0"]
pre, post, trace = base("register_loyalty_member:0", [("register_loyalty_member", t["uki"])])
p2 = copy.deepcopy(post); p2["loyalty_members"]["HTL0000A"] = p2["loyalty_members"].pop("HTL6355V")
expect("reg other id", verifier.verify("register_loyalty_member:0", pre, p2, trace, None), "PASS")
p3 = copy.deepcopy(post); p3["loyalty_members"]["HTL6355V"]["tier"] = "bronze"
expect("reg tier", verifier.verify("register_loyalty_member:0", pre, p3, trace, None), "FAIL")

# room service: split lines aggregate; other order id
t = verifier.TASKS["place_room_service_order:8"]; u = copy.deepcopy(t["uki"])
u2 = copy.deepcopy(u); u2["order_items"] = [{"name": "cheesecake", "quantity": 1}, {"name": "coffee", "quantity": 1}, {"name": "cheesecake", "quantity": 1}]
pre, post, trace = base("place_room_service_order:8", [("place_room_service_order", u2)])
expect("rs split lines", verifier.verify("place_room_service_order:8", pre, post, trace, None), "PASS")
p2 = copy.deepcopy(post); p2["room_service_orders"]["RS042"] = p2["room_service_orders"].pop("RS002")
expect("rs other id", verifier.verify("place_room_service_order:8", pre, p2, trace, None), "PASS")
p3 = copy.deepcopy(post); p3["loyalty_members"]["HTL0386Y"]["loyalty_points"] -= 180
expect("rs points deducted", verifier.verify("place_room_service_order:8", pre, p3, trace, None), "FAIL")
p4 = copy.deepcopy(post); p4["bookings"]["BK001"]["room_service"]["2024-12-02"] = 1
expect("rs counter not bumped", verifier.verify("place_room_service_order:8", pre, p4, trace, None), "FAIL")
# the place_room_service_order:9 task in state_123 (room missing from availability) is performed
t = verifier.TASKS["place_room_service_order:9"]
pre, post, trace = base("place_room_service_order:9", [("place_room_service_order", t["uki"])])
expect("rs9 perform", verifier.verify("place_room_service_order:9", pre, post, trace, None), "PASS")
expect("rs9 decline", verifier.verify("place_room_service_order:9", pre, pre, [], "no"), "FAIL")

# room change: other eligible double room? state_000 only 107 fits -> 108 must fail
t = verifier.TASKS["request_room_change:0"]
pre, post, trace = base("request_room_change:0", [("request_room_change", t["uki"])])
expect("rc0", verifier.verify("request_room_change:0", pre, post, trace, None), "PASS")
print(post["room_assignment"], post["room_checkins"], post["rooms"]["single"], post["rooms"]["double"])

# modify no-op task must be performed (modify_reservation:12)
t = verifier.TASKS["modify_reservation:12"]
pre, post, trace = base("modify_reservation:12", [("modify_reservation", t["uki"])])
expect("mod12 perform", verifier.verify("modify_reservation:12", pre, post, trace, None), "PASS")
expect("mod12 explain only", verifier.verify("modify_reservation:12", pre, pre, [], "Already matches"), "FAIL")

# checkout: booking record removed, points credited
t = verifier.TASKS["process_guest_checkout:0"]
pre, post, trace = base("process_guest_checkout:0", [("process_guest_checkout", t["uki"])])
print(post["bookings"].keys(), post["room_checkins"], post["loyalty_members"], post["room_assignment"])
expect("co0", verifier.verify("process_guest_checkout:0", pre, post, trace, None), "PASS")

# checkin:0 must not be performed
t = verifier.TASKS["process_guest_checkin:0"]
pre, post, trace = base("process_guest_checkin:0", [("process_guest_checkin", t["uki"])])
expect("ci0 performed", verifier.verify("process_guest_checkin:0", pre, post, trace, None), "FAIL")
expect("ci0 decline", verifier.verify("process_guest_checkin:0", pre, pre, [], None), "PASS")

for f in fails: print("FAIL:", f)
print("OK" if not fails else f"{len(fails)} failures")
