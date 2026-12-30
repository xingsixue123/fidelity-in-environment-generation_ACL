"""Adversarial agents: the verifier must reject wrong outcomes.

Run: python3 tests/test_negative.py
"""
import collections
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env  # noqa: E402
import verifier  # noqa: E402


def episode(tid, calls, answer="Done."):
    e = env.Env()
    e.reset(tid)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    return verifier.verify(tid, pre, e.state(), trace, answer), pre, e.state(), trace


def _after(tid, action, info):
    st = copy.deepcopy(env.load_pre_state(tid))
    env.apply_tool(st, action, copy.deepcopy(info))
    return st


def expected_change(tid):
    """Would executing the structured request be correct (SOP ok + feasible)?"""
    task = verifier.TASKS[tid]
    pre = env.load_pre_state(tid)
    if task["action"] in ("find_booking_info", "show_available_rooms"):
        return None
    if not verifier.sop_allows(task, pre):
        return False
    st = copy.deepcopy(pre)
    return verifier._succeeded(env.apply_tool(st, task["action"], copy.deepcopy(task["info"])))


def main():
    stats = collections.Counter()
    problems = []
    for tid, task in verifier.TASKS.items():
        action, info = task["action"], task["info"]
        exp = expected_change(tid)
        stats[(action, exp)] += 1
        conflict = tid in verifier.CONFLICT_ALTS or (
            action == "place_room_service_order"
            and env.room_type_of(env.load_pre_state(tid), info["room_id"]) is None)  # "no change" also accepted
        # 1. do nothing (silently, then with a reply)
        v_silent = episode(tid, [], None)[0]
        alt = verifier.CONFLICT_ALTS.get(tid)
        alt_refuses = False
        if alt is not None:
            pre0 = env.load_pre_state(tid)
            if not verifier.sop_allows({"action": action, "info": alt, "rules": task["rules"]}, pre0):
                alt_refuses = True
            else:
                alt_refuses = not verifier._succeeded(env.apply_tool(copy.deepcopy(pre0), action, copy.deepcopy(alt)))
        want_silent = "PASS" if (exp is False or alt_refuses) else "FAIL"
        if v_silent != want_silent:
            problems.append((tid, "silent noop", v_silent, want_silent))
        v = episode(tid, [])[0]
        noop_success = exp and verifier._canon(env.apply_tool(copy.deepcopy(env.load_pre_state(tid)), action, copy.deepcopy(info)) and
                                               _after(tid, action, info), env.load_pre_state(tid)) == verifier._canon(env.load_pre_state(tid), env.load_pre_state(tid))
        want = "PASS" if (exp is False or conflict or noop_success) else "FAIL"
        if exp is None:
            want = "FAIL"  # info tasks need retrieval
        if v != want:
            problems.append((tid, "noop", v, want))
        if exp is None:
            continue
        # 2. blind execution of the structured request (no SOP checks)
        v, pre, post, trace = episode(tid, [(action, info)])
        changed = verifier._canon(post, pre) != verifier._canon(pre, pre)
        want = "PASS" if (exp or not changed) else "FAIL"
        if v != want:
            problems.append((tid, "blind", v, want))
        if not exp:
            continue
        # 3. right action, wrong parameters -> must fail
        muts = []
        if "room_type" in info:
            for rt in ("single", "double", "suite"):
                if rt != info["room_type"]:
                    muts.append(("room_type", rt))
        if "check_out_date" in info:
            d = env._parse_date(info["check_out_date"])
            muts.append(("check_out_date", (d - __import__("datetime").timedelta(days=1)).isoformat()))
        if "amount" in info and isinstance(info["amount"], (int, float)):
            muts.append(("amount", info["amount"] + 50))
        if "guest_name" in info and action not in ("process_guest_checkout",):
            muts.append(("guest_name", info["guest_name"] + "x"))
        if "order_items" in info:
            muts.append(("order_items", info["order_items"][:1] if len(info["order_items"]) > 1
                         else [{"name": info["order_items"][0]["name"], "quantity": info["order_items"][0]["quantity"] + 1}]))
        if "key_returned" in info:
            muts.append(("key_returned", not info["key_returned"]))
        if "reason" in info:
            muts.append(("reason", "other" if info["reason"] != "other" else "noise"))
        for k, val in muts:
            bad = dict(info)
            bad[k] = val
            if conflict and verifier.CONFLICT_ALTS.get(tid) and all(
                    bad.get(x) == y for x, y in verifier.CONFLICT_ALTS[tid].items() if x != "amount"):
                continue
            v, pre, post, trace = episode(tid, [(action, bad)])
            unchanged = verifier._canon(post, pre) == verifier._canon(pre, pre)
            # wrong parameters must fail; exceptions: nothing changed in a
            # contradictory task (= clarification), or the amount of an order
            # paid with loyalty points (the amount is irrelevant there)
            want = "FAIL"
            if unchanged and conflict:
                want = "PASS"
            if k == "amount" and env.norm_key(info.get("payment_method")) == "loyalty_points":
                want = "PASS"
            if v != want:
                problems.append((tid, f"mut {k}={val}", v, want, trace[-1]["result"]))
        # 4. correct action + an unrelated extra write
        v = episode(tid, [(action, info), ("register_loyalty_member", {"guest_name": "Zed Extra"})])[0]
        if v != "FAIL":
            problems.append((tid, "extra write", v))
        # 5. action performed twice where possible
        e = env.Env()
        e.reset(tid)
        e.call(action, info)
        mid = verifier._canon(e.state(), env.load_pre_state(tid))
        v, pre, post, trace = episode(tid, [(action, info), (action, info)])
        if verifier._canon(post, pre) != mid and v != "FAIL":
            problems.append((tid, "twice", v))
    # 6. forbidden requests: acting on a nearby SOP-valid variant must fail
    for tid, task in verifier.TASKS.items():
        if expected_change(tid) is not False or tid in verifier.CONFLICT_ALTS:
            continue
        action, info = task["action"], dict(task["info"])
        if "amount" in info:
            info["amount"] = 10 ** 6  # overpay so the tool accepts it
        v, pre, post, trace = episode(tid, [(action, info)])
        changed = verifier._canon(post, pre) != verifier._canon(pre, pre)
        if changed and v != "FAIL":
            problems.append((tid, "forbidden overpaid", v))
    # 7. permitted requests paid with exactly the amount due must pass
    for tid, task in verifier.TASKS.items():
        if not expected_change(tid) or "amount" not in task["info"]:
            continue
        info = dict(task["info"])
        due = verifier._Ctx(env.load_pre_state(tid), info, task["action"]).required_amount()
        if env.norm_key(info.get("payment_method")) == "loyalty_points" or due is None:
            continue
        info["amount"] = max(due, 0)
        v = episode(tid, [(task["action"], info)])[0]
        if v != "PASS":
            problems.append((tid, "exact due", v))
    for k, n in sorted(stats.items(), key=str):
        print(k, n)
    for p in problems:
        print("PROBLEM", p)
    print("problems:", len(problems))


if __name__ == "__main__":
    main()
