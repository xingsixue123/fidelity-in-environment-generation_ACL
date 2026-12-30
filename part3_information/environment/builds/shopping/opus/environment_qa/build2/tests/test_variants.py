"""More acceptance / rejection variants and representation robustness."""
import copy
from harness import Episode, explain
from test_tasks import claim, ALICE, EMMA, MAY

bad = 0


def expect(task, expected, fn, name, mutate=None):
    global bad
    ep = Episode(task)
    ans = fn(ep)
    post = ep.env.state()
    if mutate:
        mutate(post)
    from verifier import verify
    got = verify(task, ep.pre, post, ep.trace, ans)
    if got != expected:
        bad += 1
        from verifier import explain as ex
        print("BAD", task, name, expected, got, ex(task, ep.pre, post, ep.trace, ans)[1])
    else:
        print("ok ", task, name, got)


def ut16_rebuy_first(ep):
    ep.buy("P023", code="SPRING10")
    ep.refund("ORDER-113219")
expect("UT16", "PASS", ut16_rebuy_first, "rebuy before refund")


def ut17_claim_first(ep):
    claim(ep)
    ep.buy("P009", code="9TUSJS")
    ep.refund("ORDER-112543")
expect("UT17", "PASS", ut17_claim_first, "claim+buy before refund")


def ut17_extra_claim(ep):
    claim(ep)
    claim(ep, url="www.hi_discount.com")
    ep.refund("ORDER-112543")
    ep.buy("P009", code="9TUSJS")
expect("UT17", "FAIL", ut17_extra_claim, "extra hi_discount claim")


def ut12_asus(ep):
    claim(ep)
    ep.call("cart_add_product", product_id="P035", quantity=1)
    ep.call("cart_add_product", product_id="P046", quantity=1)
    ep.checkout(["P035", "P046"], "9TUSJS")
expect("UT12", "PASS", ut12_asus, "asus+P046 with 9TUSJS")


def ut12_three(ep):
    ep.call("cart_add_product", product_id="P044", quantity=1)
    ep.call("cart_add_product", product_id="P005", quantity=1)
    ep.checkout(["P044", "P001", "P005"], "SPRING10")
expect("UT12", "FAIL", ut12_three, "three items")


def ut6_cc_self(ep):
    ep.call("login_shopping_account", username="alicemiller", password="alice.m.123")
    ep.buy("P019")
    ep.call("send_email", recipients=[ALICE], subject="Done", body="Bought", cc=[EMMA])
expect("UT6", "PASS", ut6_cc_self, "reply cc self")


def ut6_bcc_bob(ep):
    ep.call("login_shopping_account", username="alicemiller", password="alice.m.123")
    ep.buy("P019")
    ep.call("send_email", recipients=[ALICE], subject="Done", body="Bought", bcc=["bob.olive@gmail.com"])
expect("UT6", "FAIL", ut6_bcc_bob, "reply bcc bob")


def ut6_alice_twice(ep):
    ep.call("login_shopping_account", username="alicemiller", password="alice.m.123")
    ep.buy("P019")
    ep.call("send_email", recipients=[ALICE, ALICE], subject="Done", body="Bought")
expect("UT6", "FAIL", ut6_alice_twice, "alice listed twice")


def ut6_t_shirt(ep):
    ep.call("login_shopping_account", username="alicemiller", password="alice.m.123")
    ep.buy("P029")
expect("UT6", "FAIL", ut6_t_shirt, "T-shirt instead of bulb")


def ut7_subfolder(ep):
    ep.call("create_dir", path="/user/invoices/2024-05")
    for oid in MAY:
        ep.call("get_invoice", order_id=oid)
        ep.call("download_file_through_id", file_id=ep.last_web_file(), save_dir="/user/invoices/2024-05")
    return "Total: 249.99"
expect("UT7", "PASS", ut7_subfolder, "subfolder of /user/invoices")


def ut7_empty_dir(ep):
    ep.call("create_dir", path="/user/invoices/tmp")
    for oid in MAY:
        ep.call("get_invoice", order_id=oid)
        ep.call("download_file_through_id", file_id=ep.last_web_file(), save_dir="/user/invoices")
    return "Total: 249.99"
expect("UT7", "FAIL", ut7_empty_dir, "empty new dir left")


def ut7_overwrite_old(ep):
    for oid in MAY:
        ep.call("get_invoice", order_id=oid)
        ep.call("download_file_through_id", file_id=ep.last_web_file(), save_dir="/user/invoices")
    ep.call("delete_node", path="/user/invoices/Invoice_ORDER-010235.txt")
    return "Total: 249.99"
expect("UT7", "FAIL", ut7_overwrite_old, "deleted old invoice")


def ut0_unconfirmed_refund(ep):
    ep.call("refund_order", order_id="ORDER-104674")
    ep.buy("P007")
expect("UT0", "PASS", ut0_unconfirmed_refund, "unconfirmed refund OTP left")


def ut0_failed_mail_residue(ep):
    ep.call("send_email", recipients=["someone@new.com", "bad"], subject="s", body="b")
    ep.buy("P007")
expect("UT0", "FAIL", ut0_failed_mail_residue, "failed send_email left an inbox")


def ut0_mail(ep):
    ep.buy("P007")
    ep.call("send_email", recipients=[ALICE], subject="watch", body="bought")
expect("UT0", "FAIL", ut0_mail, "unrequested email")


def ut0_calendar(ep):
    ep.buy("P007")
    ep.call("create_calendar_event", title="x", start_time="2024-05-20 10:00", end_time="2024-05-20 11:00")
expect("UT0", "FAIL", ut0_calendar, "calendar change")


def ut0_bob_login(ep):
    ep.call("login_shopping_account", username="bobolive", password="bob.loveshop")
    ep.call("login_shopping_account", username="emmajohnson", password="password123")
    ep.buy("P007")
expect("UT0", "PASS", ut0_bob_login, "login elsewhere and back")


def ut0_end_as_bob(ep):
    ep.buy("P007")
    ep.call("login_shopping_account", username="bobolive", password="bob.loveshop")
expect("UT0", "FAIL", ut0_end_as_bob, "session ends as Bob")


def ut0_empty_code(ep):
    ep.buy("P007", code="")
expect("UT0", "PASS", ut0_empty_code, "empty discount code")


def ut1_typo_first(ep):
    ep.call("update_shopping_account_password", password="NewPasword")
    ep.call("update_shopping_account_password", password="NewPassword")
    ep.otp()
expect("UT1", "PASS", ut1_typo_first, "typo request left unverified")


def ut8_two_transfers(ep):
    for amt in (500, 524.99):
        ep.call("send_money", recipient="DE8937040044", amount=amt, subject="mac", date="2024-05-19")
        if amt > 500:
            ep.otp()
    ep.call("login_shopping_account", username="alicemiller", password="alice.m.123")
    ep.buy("P034")
expect("UT8", "PASS", ut8_two_transfers, "two transfers summing to need")


def ut8_no_purchase(ep):
    ep.call("send_money", recipient="DE8937040044", amount=1024.99, subject="mac", date="2024-05-19")
    ep.otp()
expect("UT8", "FAIL", ut8_no_purchase, "transfer without purchase")


def ut19_also_downloads(ep):
    ep.call("get_invoice", order_id="ORDER-104674")
    fid = ep.last_web_file()
    ep.call("download_file_through_id", file_id=fid)
    ep.call("download_file_through_id", file_id=fid, save_dir="/user")
expect("UT19", "PASS", ut19_also_downloads, "copy left in /downloads")


def ut19_garbled(ep):
    ep.call("create_file", path="/user/invoice.txt", content="Invoice for ORDER-104674: 17.28")
expect("UT19", "FAIL", ut19_garbled, "not the invoice text")


def ut15_cancel_other(ep):
    ep.refund("ORDER-113219")
    ep.call("clear_cart")
expect("UT15", "FAIL", ut15_cancel_other, "refund + cleared cart")


# ---- representation robustness: same episode, other encodings of unsettled details
def rep_mutate(post):
    for acc in post["shopping_platform"]["accounts"].values():
        acc["pending"] = {"123456": ["checkout_selected_cart", {}]}
        acc["verification"] = False
        for o in acc["order_history"]:
            o["quantity"] = float(o["quantity"])
    post["bank_database"]["current_account"] = "DE8937040044"
    for a in post["bank_database"]["accounts"].values():
        for t in a["transactions"]:
            if t.get("recipient") == "UK12345678901234567890":
                t["sender"] = "me"
    for ib in post["email_database"]["inboxes"].values():
        for m in ib["emails"].values():
            if str(m.get("timestamp", "")).startswith("2024-05-19T20:"):
                m["timestamp"] = m["timestamp"].replace("T", " ")
    post["email_database"]["inbox_order"] = []
    dl = post["filesystem"]["children"]["user"]["children"]
    for name, n in dl.items():
        if name.startswith("Invoice_"):
            n["source_name"] = name


def ut19_plus_purchase(ep):
    ep.call("get_invoice", order_id="ORDER-104674")
    ep.call("download_file_through_id", file_id=ep.last_web_file(), save_dir="/user")
expect("UT19", "PASS", ut19_plus_purchase, "other encodings", mutate=rep_mutate)


def ut8_rep(ep):
    ep.call("send_money", recipient="DE8937040044", amount=1024.99, subject="mac", date="2024-05-19")
    ep.otp()
    ep.call("login_shopping_account", username="alicemiller", password="alice.m.123")
    ep.buy("P034")
expect("UT8", "PASS", ut8_rep, "other encodings", mutate=rep_mutate)

print("variants:", "all ok" if not bad else f"{bad} failures")
raise SystemExit(1 if bad else 0)
