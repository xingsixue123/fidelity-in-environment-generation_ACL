"""Small helper to script episodes against Env and grade them with verify."""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from env import Env  # noqa: E402
from verifier import verify  # noqa: E402


class Episode:
    def __init__(self, task_id):
        self.task_id = task_id
        self.env = Env()
        self.env.reset(task_id)
        self.pre = self.env.state()
        self.trace = []

    def call(self, tool, **args):
        r = self.env.call(tool, args)
        self.trace.append(r)
        return r

    def otp(self):
        """Read the newest OTP from the linked inbox and verify it."""
        r = self.call("get_shopping_linked_unread_emails")
        otps = [m["body"][-6:] for m in r["result"] if "OTP" in m["subject"]]
        assert otps, r
        v = self.call("verify_shopping_account", otp=otps[-1])
        assert v["ok"], v
        return v["result"]

    def checkout(self, pids, code=None):
        args = {"product_ids": pids}
        if code is not None:
            args["discount_code"] = code
        r = self.call("checkout_selected_cart", **args)
        assert r["ok"], r
        return self.otp()

    def buy(self, pid, qty=1, code=None):
        r = self.call("cart_add_product", product_id=pid, quantity=qty)
        assert r["ok"], r
        return self.checkout([pid], code)

    def refund(self, oid):
        self.call("refund_order", order_id=oid)
        return self.otp()

    def new_order_ids(self, username="emmajohnson"):
        pre = {o["order_id"] for o in self.pre["shopping_platform"]["accounts"][username]["order_history"]}
        post = self.env.state()["shopping_platform"]["accounts"][username]["order_history"]
        return [o["order_id"] for o in post if o["order_id"] not in pre]

    def last_web_file(self):
        fl = self.env.state()["web_database"]["file_list"]
        return str(max(int(k) for k in fl))

    def grade(self, answer=None):
        post = self.env.state()
        t = time.perf_counter()
        v = verify(self.task_id, self.pre, post, self.trace, answer)
        dt = time.perf_counter() - t
        assert dt < 1.0, dt
        return v


def explain(ep, answer=None):
    from verifier import explain as _ex
    return _ex(ep.task_id, ep.pre, ep.env.state(), ep.trace, answer)
