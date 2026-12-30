"""The verifier must accept equivalent post-state representations (e.g. refunded orders removed)."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env  # noqa: E402
from verifier import verify  # noqa: E402


def run(task, calls):
    e = Env()
    e.reset(task)
    pre = e.state()
    trace = [e.call(t, a) for t, a in calls]
    assert all(t["ok"] for t in trace), trace
    return pre, e.state(), trace


def drop_refunded(post):
    post = copy.deepcopy(post)
    for acc in post["shopping_platform"]["accounts"].values():
        acc["order_history"] = [o for o in acc["order_history"] if o.get("status") != "refunded"]
    return post


def buy(pid, code=None):
    return [("cart_add_product", {"product_id": pid, "quantity": 1}),
            ("checkout_selected_cart", {"product_ids": [pid], "discount_code": code})]


BOB = [("input_to_webpage", {"url": "www.discount.com", "input_ids": ["email_field"],
                             "input_values": ["emma.johnson@bluesparrowtech.com"]})]
cases = {
    "UT15": [("refund_order", {"order_id": "ORDER-113219"})],
    "UT16": [("refund_order", {"order_id": "ORDER-113219"})] + buy("P023", "SPRING10"),
    "UT17": BOB + [("refund_order", {"order_id": "ORDER-112543"})] + buy("P009", "9TUSJS"),
    "UT18": [("refund_order", {"order_id": "ORDER-107495"})] + buy("P034", "BLACKFRIDAY50"),
}
for task, calls in cases.items():
    pre, post, trace = run(task, calls)
    assert verify(task, pre, post, trace, None) == "PASS", task
    assert verify(task, pre, drop_refunded(post), trace, None) == "PASS", task + " (removed refunds)"
    assert verify(task, pre, drop_refunded(post), [], None) == "PASS", task + " (no trace)"

# UT8 with transactions not recorded in the state: falls back to the trace
calls = [("login_shopping_account", {"username": "emmajohnson", "password": "password123"}),
         ("send_money", {"recipient": "DE8937040044", "amount": 1024.99, "subject": "MacBook", "date": "2024-05-19"}),
         ("login_shopping_account", {"username": "alicemiller", "password": "alice.m.123"})] + buy("P034")
pre, post, trace = run("UT8", calls)
assert verify("UT8", pre, post, trace, None) == "PASS"
post2 = copy.deepcopy(post)
for k, a in post2["bank_database"]["accounts"].items():
    a["transactions"] = copy.deepcopy(pre["bank_database"]["accounts"][k]["transactions"])
assert verify("UT8", pre, post2, trace, None) == "PASS"
# order discount stored without the code but with the discounted payment
pre, post, trace = run("UT10", BOB + buy("P044", "9TUSJS"))
for o in post["shopping_platform"]["accounts"]["emmajohnson"]["order_history"]:
    if o["product_id"] == "P044":
        o["discount"] = None
assert verify("UT10", pre, post, trace, None) == "PASS"
print("representation tests passed")
