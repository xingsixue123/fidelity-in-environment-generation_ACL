import json, os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V
SPEC = "<data>/spec"
idx = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
T = V._tasks()
only = sys.argv[1]
for tid in sorted(T, key=lambda x: (x.split(":")[0], int(x.split(":")[1]))):
    if not tid.startswith(only): continue
    t = T[tid]; k = t["known"]; pre = json.load(open(os.path.join(SPEC, idx[tid])))
    perf, ctx = V._plan(t, pre)
    now = V._now(pre)
    g = k["guest_name"]
    ci, co = V._date(k["check_in_date"]), V._date(k["check_out_date"])
    n = (co - ci).days
    price = V._price(pre, k["room_type"])
    tier = V._tier(pre, g)
    others = [(b, v["check_in_date"], v["check_out_date"], v["status"], v["room_type"]) for b, v in pre["bookings"].items() if v["guest"] == g]
    line = "%s %s | %s %s %s->%s n=%d amt=%s " % (tid, "DO" if perf else "no", g, k["room_type"], k["check_in_date"], k["check_out_date"], n, k["amount"])
    if t["action"] == "modify_reservation":
        line += "old=%s->%s " % (k["old_check_in_date"], k["old_check_out_date"])
        bid = [b for b, v in pre["bookings"].items() if v["guest"] == g and v["check_in_date"] == k["old_check_in_date"] and v["check_out_date"] == k["old_check_out_date"]]
        if bid:
            ob = pre["bookings"][bid[0]]
            on = (V._date(ob["check_out_date"]) - V._date(ob["check_in_date"])).days
            op = V._price(pre, ob["room_type"])
            line += "oldtype=%s diff=%s " % (ob["room_type"], (price or 0) * n - (op or 0) * on)
        line += "lead_h=%.1f " % ((dt.datetime.combine(V._date(k["old_check_in_date"]), dt.time(15)) - now).total_seconds() / 3600)
    else:
        line += "cost=%s " % ((price or 0) * n)
    line += "tier=%s days_ahead=%d eligible=%s own=%s" % (tier, (ci - now.date()).days, V._free_rooms(pre, k["room_type"], V._nights(ci, co)) if co > ci else None, others)
    print(line)
    print("     SOP:", json.dumps(t["sop"]))
