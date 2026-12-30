"""Reasonable alternative ways of doing a permitted request must PASS.

Run: python3 tests/test_variants.py
"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import env  # noqa: E402
import verifier  # noqa: E402
from test_negative import episode, expected_change  # noqa: E402


def variants(action, info, due):
    out = []
    v = dict(info)
    v["guest_name"] = info["guest_name"].upper()
    out.append(("upper-case name", v))
    if "room_type" in info:
        out.append(("capitalised type", dict(info, room_type=info["room_type"].capitalize())))
    if "amount" in info and due is not None and env.norm_key(info.get("payment_method")) != "loyalty_points":
        out.append(("exact amount", dict(info, amount=float(max(due, 0)))))
    if "order_items" in info:
        items = list(reversed(info["order_items"]))
        out.append(("items reversed", dict(info, order_items=items)))
        split = []
        for it in info["order_items"]:
            split += [{"name": it["name"], "quantity": 1}] * it["quantity"]
        out.append(("items split", dict(info, order_items=split)))
        if env.norm_key(info.get("payment_method")) == "loyalty_points":
            out.append(("no amount", {k: x for k, x in info.items() if k != "amount"}))
    if "identification" in info:
        ident = dict(info["identification"], type=info["identification"]["type"].title(), number="X1")
        out.append(("id extras", dict(info, identification=ident)))
    if "reason" in info:
        out.append(("reason caps", dict(info, reason=info["reason"].upper())))
    return out


def main():
    problems = 0
    n = 0
    for tid, task in verifier.TASKS.items():
        if not expected_change(tid):
            continue
        action, info = task["action"], task["info"]
        due = verifier._Ctx(env.load_pre_state(tid), info, action).required_amount()
        reads = [("internal_get_booking_details", {}), ("show_available_rooms", {}),
                 ("internal_get_interaction_time", {}), ("exit_conversation", {})]
        for name, args in variants(action, info, due) + [("with reads", info)]:
            calls = ([reads[0], reads[1]] if name == "with reads" else []) + [(action, args)] + [reads[3]]
            v = episode(tid, calls, None)[0]
            n += 1
            if v != "PASS":
                problems += 1
                print("PROBLEM", tid, name, v)
    print(f"{n} variant episodes, problems: {problems}")


if __name__ == "__main__":
    main()
