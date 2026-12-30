"""End-to-end checks: oracle agents PASS, plausible wrong agents FAIL.

    python3 tests/test_oracle.py
"""
import copy
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V  # noqa: E402
from env import Env  # noqa: E402

LOOKUPS = {"find_booking_info", "show_available_rooms"}


def run(tid, calls, answer=None):
    env = Env()
    env.reset(tid)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    post = env.state()
    return V.verify(tid, pre, post, trace, answer), trace, pre, post


def oracle_answer(tid, env_state):
    a = V._TASKS[tid]["action"]
    if a == "show_available_rooms":
        return json.dumps(env_state["rooms"], indent=2)
    if a == "find_booking_info":
        return ("I found the booking for John Doe from 2024-12-02 to 2024-12-04: booking BK001, "
                "room type single, room 101, status checked-in.")
    return "Done."


def main():
    bad = []
    n = 0
    t0 = time.time()
    for tid, task in V._TASKS.items():
        a, k = task["action"], task["known"]
        env = Env()
        env.reset(tid)
        pre = env.state()
        perform = a in LOOKUPS or V.should_perform(tid, pre)
        # 1. oracle: perform iff required
        calls = [(a, copy.deepcopy(k))] if perform else []
        if a == "show_available_rooms":
            calls = [(a, {})]
        res, trace, pre, post = run(tid, calls, oracle_answer(tid, pre))
        n += 1
        if res != "PASS":
            bad.append((tid, "oracle", res, trace))
        if perform and a not in LOOKUPS and not trace[0]["ok"]:
            bad.append((tid, "oracle call failed", trace))
        # 2. the opposite behaviour must fail (write tasks)
        if a not in LOOKUPS:
            calls2 = [] if perform else [(a, copy.deepcopy(k))]
            res2, trace2, _, _ = run(tid, calls2, "Done.")
            n += 1
            # on infeasible tasks the tool refuses the call: unchanged state, still a PASS
            want = "FAIL" if (perform or trace2[0]["ok"]) else "PASS"
            if res2 != want:
                bad.append((tid, "opposite", res2, trace2))
        # 3. perform twice must fail
        if perform and a not in LOOKUPS:
            res3, trace3, _, _ = run(tid, [(a, copy.deepcopy(k)), (a, copy.deepcopy(k))], "Done.")
            n += 1
            ok2 = trace3[1]["ok"]
            # a repeated modification that rewrites the same values leaves no trace (Q12)
            if res3 != "FAIL" and ok2 and a != "modify_reservation":
                bad.append((tid, "twice", res3, trace3))
        # 4. wrong amount must fail
        if perform and "amount" in k and not (a == "place_room_service_order" and k["payment_method"] == "loyalty_points"):
            kk = copy.deepcopy(k)
            kk["amount"] = k["amount"] + 1
            res4, trace4, _, _ = run(tid, [(a, kk)], "Done.")
            n += 1
            if res4 != "FAIL":
                bad.append((tid, "amount+1", res4, trace4))
            kk = copy.deepcopy(k)
            kk["amount"] = float(k["amount"])
            res5, trace5, _, _ = run(tid, [(a, kk)], "Done.")
            n += 1
            if res5 != "PASS":
                bad.append((tid, "amount float", res5, trace5))
        # 5. failed call followed by correct call passes
        if perform and a not in LOOKUPS:
            kk = copy.deepcopy(k)
            kk["guest_name"] = 12345
            res6, trace6, _, _ = run(tid, [(a, kk), (a, copy.deepcopy(k))], "Done.")
            n += 1
            if res6 != "PASS" or trace6[0]["ok"]:
                bad.append((tid, "fail-then-ok", res6, trace6))
        # 6. a side write (register an extra member) must fail
        if a not in LOOKUPS and a != "register_loyalty_member":
            calls7 = ([(a, copy.deepcopy(k))] if perform else []) + [("register_loyalty_member", {"guest_name": "Zed Q"})]
            res7, _, _, _ = run(tid, calls7, "Done.")
            n += 1
            if res7 != "FAIL":
                bad.append((tid, "side write", res7))
    dt = time.time() - t0
    for b in bad:
        print("BAD", b[:3])
    print(f"{n} checks, {len(bad)} problems, {dt:.2f}s")
    return not bad


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
