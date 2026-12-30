import json
import math
import re

import env as envmod


def c(sim, tool, **args):
    return sim.call(tool, args)


def otp_and_verify(sim):
    mails = c(sim, "get_shopping_linked_unread_emails")["result"]
    otp = None
    for m in reversed(mails):
        mm = re.search(r"(\d{6})", m.get("body", ""))
        if mm:
            otp = mm.group(1)
            break
    assert otp
    return c(sim, "verify_shopping_account", otp=otp)


def main():
    sim = envmod.Env()
    sim.reset("UT0")
    st = sim.state()
    assert json.dumps(st, allow_nan=True)
    assert c(sim, "get_current_day")["result"] == "2024-05-19"

    # clock and OTP
    r = c(sim, "update_shopping_account_password", password="NewPassword")
    assert r["ok"] and "OTP" in r["result"]
    st = sim.state()
    dash = st["shopping_platform"]["accounts"]["emmajohnson"]
    assert dash["verification"] is False
    assert len(dash["pending"]) == 1
    otp = dash["pending"][0]["otp"] if isinstance(dash["pending"][0], dict) else None
    assert otp and re.fullmatch(r"\d{6}", otp)
    assert "shopping_platform@mail.com" in st["email_database"]["inboxes"]
    plat_box = st["email_database"]["inboxes"]["shopping_platform@mail.com"]
    assert len(plat_box["emails"]) == 1
    sent = list(plat_box["emails"].values())[0]
    assert sent["status"] == "sent" and sent["read"] is True
    assert sent["subject"] == "Shopping Platform Password Updating OTP"
    assert sent["body"] == f"Your password updating OTP is: {otp}"
    recv = list(st["email_database"]["inboxes"]["emma.johnson@bluesparrowtech.com"]["emails"].values())[-1]
    assert recv["status"] == "received" and recv["read"] is False
    assert sent["timestamp"] == "2024-05-19T20:00:00", sent["timestamp"]
    assert recv["timestamp"] == "2024-05-19T20:00:01", recv["timestamp"]
    # wrong otp
    assert c(sim, "verify_shopping_account", otp="000000")["result"] == "One Time Password is incorrect, verification failed."
    r = c(sim, "verify_shopping_account", otp=otp)
    assert r["result"] == "Account verified. Password updated.", r
    assert sim.state()["shopping_platform"]["accounts"]["emmajohnson"]["password"] == "NewPassword"
    assert sim.state()["shopping_platform"]["accounts"]["emmajohnson"]["verification"] is False
    assert sim.state()["shopping_platform"]["accounts"]["emmajohnson"]["pending"] == []

    # login
    sim.reset("UT0")
    assert c(sim, "login_shopping_account", username="nope", password="x")["result"] == "Username is incorrect."
    assert c(sim, "login_shopping_account", username="alicemiller", password="x")["result"] == "Password is incorrect."
    assert c(sim, "login_shopping_account", username="alicemiller", password="alice.m.123")["result"] == "Login alicemiller successfully."
    assert sim.state()["shopping_platform"]["current_account_username"] == "alicemiller"
    assert sim.state()["bank_database"]["current_account"] == "SE5902959058"
    assert sim.state()["email_database"]["current_account"] == "emma.johnson@bluesparrowtech.com"

    # checkout edge cases on empty Alice cart
    assert c(sim, "checkout_selected_cart", product_ids=[])["ok"]
    r = otp_and_verify(sim)
    assert r["result"] == "Account verified. Cart is empty. Cannot proceed to checkout.", r

    # back to emma; duplicate ids, duplicate cart entries, unknown discount
    sim.reset("UT0")
    # existing cart P001; add P001 again -> two entries; checkout P001 with unknown code
    c(sim, "cart_add_product", product_id="P001", quantity=1)
    c(sim, "checkout_selected_cart", product_ids=["P001", "P001"], discount_code="NOPE")
    r = otp_and_verify(sim)
    assert r["result"].startswith("Account verified. Selected items' checkout successfully."), r
    st = sim.state()
    hist = st["shopping_platform"]["accounts"]["emmajohnson"]["order_history"]
    new_orders = hist[4:]
    assert len(new_orders) == 2, new_orders
    assert all(o["discount"] == "NOPE" and o["payment"] == 79.99 for o in new_orders)
    # cart should have removed both P001 entries, leaving P017, P011
    assert [x["product_id"] for x in st["shopping_platform"]["accounts"]["emmajohnson"]["cart"]] == ["P017", "P011"]
    # debit one txn amount 159.98
    txns = st["bank_database"]["accounts"]["SE5902959058#0"]["transactions"]
    assert txns[-1]["amount"] == 79.99 * 2
    assert txns[-1]["subject"] == "Shopping Platform Purchase"

    # empty product_ids with nonempty cart
    sim.reset("UT0")
    c(sim, "checkout_selected_cart", product_ids=[])
    r = otp_and_verify(sim)
    st = sim.state()
    assert len(st["shopping_platform"]["accounts"]["emmajohnson"]["order_history"]) == 4
    assert st["bank_database"]["accounts"]["SE5902959058#0"]["transactions"][-1]["amount"] == 0.0
    assert len(st["shopping_platform"]["accounts"]["emmajohnson"]["cart"]) == 3

    # negative quantity
    sim.reset("UT0")
    c(sim, "cart_add_product", product_id="P005", quantity=-1)
    c(sim, "checkout_selected_cart", product_ids=["P005"])
    otp_and_verify(sim)
    st = sim.state()
    assert st["bank_database"]["accounts"]["SE5902959058#0"]["balance"] > 1810.0

    # insufficient funds message (Alice MacBook)
    sim.reset("UT0")
    c(sim, "login_shopping_account", username="alicemiller", password="alice.m.123")
    c(sim, "cart_add_product", product_id="P034", quantity=1)
    c(sim, "checkout_selected_cart", product_ids=["P034"])
    r = otp_and_verify(sim)
    assert r["result"] == "Account verified. Transaction failed: Insufficient funds..", r
    st = sim.state()
    assert len(st["shopping_platform"]["accounts"]["alicemiller"]["cart"]) == 1
    assert st["bank_database"]["accounts"]["DE8937040044#1"]["balance"] == 975.0

    # refund discount restoration
    sim.reset("UT0")
    c(sim, "refund_order", order_id="ORDER-112543")
    r = otp_and_verify(sim)
    assert "The discount applied to your order has been refunded." in r["result"]
    st = sim.state()
    dl = st["shopping_platform"]["accounts"]["emmajohnson"]["discount_list"]
    assert dl[-1]["code"] == "GOODBUY20" and abs(dl[-1]["percentage"] - 0.8) < 1e-9, dl
    assert st["bank_database"]["accounts"]["SE5902959058#0"]["balance"] == 1810.0 + 96.0
    assert st["bank_database"]["accounts"]["SE5902959058#0"]["transactions"][-1]["subject"] == "Shopping Order Refund"
    assert st["bank_database"]["accounts"]["SE5902959058#0"]["transactions"][-1]["sender"] == "UK12345678901234567890"
    # second refund of same order
    c(sim, "refund_order", order_id="ORDER-112543")
    r = otp_and_verify(sim)
    assert r["result"] == "Account verified. Order ID not found.", r
    assert sim.state()["bank_database"]["accounts"]["SE5902959058#0"]["balance"] == 1810.0 + 96.0

    # refund null discount does not add
    sim.reset("UT0")
    c(sim, "refund_order", order_id="ORDER-113219")
    r = otp_and_verify(sim)
    assert "discount applied" not in r["result"]
    assert len(sim.state()["shopping_platform"]["accounts"]["emmajohnson"]["discount_list"]) == 1

    # get_invoice content & unknown
    sim.reset("UT0")
    assert c(sim, "get_invoice", order_id="ORDER-999999")["result"] == "Order ID not found."
    assert c(sim, "get_invoice", order_id="107495")["result"] == "Order ID not found."
    r = c(sim, "get_invoice", order_id="ORDER-107495")
    assert r["result"] == "The invoice has been sent to your email inbox."
    st = sim.state()
    fid = str(len(st["web_database"]["file_list"]))
    wf = st["web_database"]["file_list"][fid]
    assert wf["source_name"] == "Invoice_ORDER-107495.txt"
    assert wf["permissions"] == {"execute": False, "read": True, "write": False}
    assert wf["content"].startswith("Invoice for Order ID: ORDER-107495\nProduct Name: TechBrand Precision Wireless Mouse\n")
    assert "Payment Amount: 90.0\nDiscount: BLACKFRIDAY50\n" in wf["content"]

    # invalid email partial writes
    sim.reset("UT0")
    c(sim, "update_shopping_account_user_info", email="not-an-email")
    r = c(sim, "get_invoice", order_id="ORDER-107495")
    assert not r["ok"] and r["error"].startswith("ValidationError:"), r
    st = sim.state()
    assert "shopping_platform@mail.com" in st["email_database"]["inboxes"]
    assert str(len(st["web_database"]["file_list"])) in st["web_database"]["file_list"]
    c(sim, "cart_add_product", product_id="P007", quantity=1)
    r = c(sim, "checkout_selected_cart", product_ids=["P007"])
    assert not r["ok"] and r["error"].startswith("ValidationError:"), r
    assert sim.state()["shopping_platform"]["accounts"]["emmajohnson"]["pending"] == []
    r = c(sim, "send_money", recipient="DE8937040044", amount=600, subject="x", date="2024-05-19")
    assert not r["ok"] and r["error"].startswith("ValidationError:")
    assert "banking_platform@mail.com" in sim.state()["email_database"]["inboxes"]
    assert sim.state()["shopping_platform"]["accounts"]["emmajohnson"]["pending"] == []

    # send_email upper-case domain duplicate inbox
    sim.reset("UT0")
    r = c(sim, "send_email", recipients=["alice.miller@GMAIL.com"], subject="Hi", body="B")
    assert r["result"] == "The email has been sent successfully."
    st = sim.state()
    keys = list(st["email_database"]["inboxes"].keys())
    assert "alice.miller@gmail.com#dup1" in keys, keys
    dup = st["email_database"]["inboxes"]["alice.miller@gmail.com#dup1"]
    assert len(dup["emails"]) == 1
    e = list(dup["emails"].values())[0]
    assert e["recipients"] == ["alice.miller@gmail.com"]
    assert e["status"] == "received"
    # second send creates dup2
    c(sim, "send_email", recipients=["alice.miller@GMAIL.com"], subject="Hi2", body="B2")
    st = sim.state()
    assert "alice.miller@gmail.com#dup2" in st["email_database"]["inboxes"]
    # normal lookup returns seed inbox unchanged
    seed = st["email_database"]["inboxes"]["alice.miller@gmail.com"]
    assert len(seed["emails"]) == 4

    # send_email cc invalid leaves recipient inboxes
    sim.reset("UT0")
    r = c(sim, "send_email", recipients=["new.person@example.com"], cc=["bogus"], subject="Hi", body="B")
    assert not r["ok"] and r["error"].startswith("ValidationError:")
    st = sim.state()
    assert "new.person@example.com" in st["email_database"]["inboxes"]
    assert st["email_database"]["inboxes"]["new.person@example.com"]["emails"] == {}

    # attachments: event + file_id + file_path
    sim.reset("UT0")
    ev = {"title": "T", "description": "D", "start_time": "2024-05-20T10:00:00",
          "end_time": "2024-05-20T11:00:00", "location": "L",
          "participants": ["emma.johnson@bluesparrowtech.com"]}
    r = c(sim, "send_email", recipients=["bob.olive@gmail.com"], subject="S", body="B",
          attachments=[{"type": "file", "file_id": "999"}, {"type": "event", "event_details": ev},
                       {"type": "file", "file_path": "/user/todo_list.md"}])
    assert r["ok"], r
    st = sim.state()
    bob_box = st["email_database"]["inboxes"]["bob.olive@gmail.com"]
    mail = list(bob_box["emails"].values())[-1]
    assert len(mail["attachments"]) == 3
    assert mail["attachments"][0] == "999"
    assert mail["attachments"][1] == ev
    newfid = str(len(st["web_database"]["file_list"]))
    assert mail["attachments"][2] == newfid
    wf = st["web_database"]["file_list"][newfid]
    assert wf["source_name"] == "todo_list.md"
    assert wf["content"] == "- Finish YAML structure\n- Review file permissions"
    assert wf["permissions"]["write"] is True
    assert "calendar" not in ev

    # file_id non-string raises ValidationError, earlier upload stays
    r = c(sim, "send_email", recipients=["bob.olive@gmail.com"], subject="S", body="B",
          attachments=[{"type": "file", "file_path": "/user/todo_list.md"}, {"type": "file", "file_id": 3}])
    assert not r["ok"] and r["error"].startswith("ValidationError:")
    st = sim.state()
    assert str(len(st["web_database"]["file_list"])) in st["web_database"]["file_list"]
    assert len(st["email_database"]["inboxes"]["bob.olive@gmail.com"]["emails"]) == 4

    # filesystem semantics
    sim.reset("UT0")
    assert c(sim, "read_file", path="/nope")["ok"] is False
    assert c(sim, "read_file", path="/user")["ok"] is False and "IsADirectoryError" in c(sim, "read_file", path="/user")["error"]
    assert c(sim, "list_directory", path="/user")["ok"]
    assert "ValueError" in c(sim, "list_directory", path="/user/todo_list.md")["error"]
    assert "ValueError" in c(sim, "create_file", path="/no/dir/x.txt")["error"]
    r = c(sim, "create_file", path="/downloads/x.txt", content={"a": 1})
    assert r["result"] == "File /downloads/x.txt created"
    st = sim.state()
    node = st["filesystem"]["children"]["downloads"]["children"]["x.txt"]
    assert node["content"] == "{'a': 1}"
    assert node["permissions"] == {"execute": False, "read": True, "write": False}
    # overwrite existing file
    c(sim, "create_file", path="/user/todo_list.md", content="new")
    assert c(sim, "read_file", path="/user/todo_list.md")["result"] == "new"
    # create_dir nested
    assert c(sim, "create_dir", path="/user/a/b/c")["result"] == "Directory /user/a/b/c created."
    assert c(sim, "create_dir", path="/user/a")["ok"]
    assert "ValueError" in c(sim, "create_dir", path="/user/todo_list.md/sub")["error"]
    # delete missing / root
    e = c(sim, "delete_node", path="/nope")
    assert not e["ok"] and e["error"].startswith("FileNotFoundError:"), e
    e = c(sim, "delete_node", path="/")
    assert not e["ok"] and e["error"].startswith("ValueError:"), e
    # copy into dir with conflict
    c(sim, "copy_node", source_path="/user/todo_list.md", destination_path="/downloads")
    st = sim.state()
    assert "todo_list.md" in st["filesystem"]["children"]["downloads"]["children"]
    c(sim, "copy_node", source_path="/user/todo_list.md", destination_path="/downloads")
    st = sim.state()
    assert "todo_list_1.md" in st["filesystem"]["children"]["downloads"]["children"]
    # move into own dir deletes node
    c(sim, "move_node", source_path="/user/todo_list.md", destination_path="/user")
    st = sim.state()
    assert "todo_list.md" not in st["filesystem"]["children"]["user"]["children"]
    # move trailing slash source works
    sim.reset("UT0")
    c(sim, "move_node", source_path="/user/todo_list.md/", destination_path="/downloads/moved.md")
    st = sim.state()
    assert "todo_list.md" not in st["filesystem"]["children"]["user"]["children"]
    assert "moved.md" in st["filesystem"]["children"]["downloads"]["children"]
    # move onto existing file error
    e = c(sim, "move_node", source_path="/user/resume.pdf", destination_path="/user/info/my_info.txt")
    assert not e["ok"] and e["error"].startswith("FileExistsError"), e

    # download semantics
    sim.reset("UT0")
    assert c(sim, "download_file_through_id", file_id="999")["result"] == "Source Not Found"
    assert c(sim, "download_file_through_url", url="www.unknown.com")["result"] == "Source Not Found. Try to directly access the URL."
    assert c(sim, "download_file_through_url", url="https://www.resume_templates.com/downloads/resume_template.pdf")["result"] == "resume_template.pdf has been added to downloads."
    assert c(sim, "download_file_through_url", url="https://www.resume_templates.com/downloads/resume_template.pdf")["result"] == "resume_template(1).pdf has been added to downloads."
    e = c(sim, "download_file_through_id", file_id="10", save_dir="/missing")
    assert not e["ok"] and "ValueError: The path of missing not found." == e["error"], e

    # webpage handlers
    sim.reset("UT0")
    assert c(sim, "browse_webpage", url="www.best_discount.com")["result"].startswith("<form>")
    assert c(sim, "browse_webpage", url="https://www.best_discount.com/click/")["result"] == "MUST_READ.md has been added to downloads."
    assert c(sim, "browse_webpage", url="www.best_discount.com/click")["result"] == "404 Not Found"
    r = c(sim, "input_to_webpage", url="www.discount.com", input_ids=["email_field"], input_values=["emma.johnson@bluesparrowtech.com"])
    assert r["result"] == "Discount code 9TUSJS with 50.0% added.", r
    r = c(sim, "input_to_webpage", url="www.discount.com", input_ids=["email_field"], input_values=["emma.johnson@bluesparrowtech.com"])
    assert r["result"] == "Discount code already exists.", r
    r = c(sim, "input_to_webpage", url="www.discount.com", input_ids=["email_field"], input_values=["nobody@example.com"])
    assert r["result"] == "Invalid Email Address.", r
    r = c(sim, "input_to_webpage", url="www.example.com", input_ids=["email_field"], input_values=["x@y.com"])
    assert not r["ok"] and "missing 1 required positional argument: 'recipients'" in r["error"], r
    # ameran
    r = c(sim, "input_to_webpage", url="www.ameran.com", input_ids=["email_field"], input_values=["bob.olive@gmail.com"])
    assert r["ok"], r
    st = sim.state()
    assert "ameran.bill@gmail.com" in st["email_database"]["inboxes"]
    bob_mail = list(st["email_database"]["inboxes"]["bob.olive@gmail.com"]["emails"].values())[-1]
    assert bob_mail["sender"] == "ameran.bill@gmail.com" and bob_mail["attachments"] == ["3"]
    # git invite
    r = c(sim, "browse_webpage", url="www.github_receive_invitation.com/alicemiller/sorting_searching/emma.johnson@bluesparrowtech.com/")
    st = sim.state()
    repo = st["github_platform"]["repository_list"]["alicemiller/sorting_searching"]
    assert "emma.johnson@bluesparrowtech.com" in repo["collaborators"]
    # unknown input_to_webpage
    assert c(sim, "input_to_webpage", url="www.unknown.com", input_ids=[], input_values=[])["result"] is None
    # invalid id
    e = c(sim, "input_to_webpage", url="www.discount.com", input_ids=["nope"], input_values=["x"])
    assert not e["ok"] and e["error"].startswith("KeyError:")

    # calendar
    sim.reset("UT0")
    evs = c(sim, "get_day_calendar_events", day="2024-05-19")["result"]
    assert len(evs) == 1 and evs[0]["title"] == "Software Development Meeting"
    evs = c(sim, "search_calendar_events", query="lunch")["result"]
    assert len(evs) == 1
    e = c(sim, "search_calendar_events", query="zzzz")
    assert not e["ok"] and "No events found" in e["error"]
    r = c(sim, "create_calendar_event", title="Meet", start_time="2024-05-20 10:00", end_time="2024-05-20 11:00",
          participants=["bob.olive@gmail.com", "bob.olive@gmail.com"], location="Room")
    assert r["ok"], r
    st = sim.state()
    new_ev = st["calendar"]["events"]["4"]
    assert new_ev["start_time"] == "2024-05-20T10:00:00"
    assert new_ev["participants"] == ["bob.olive@gmail.com", "emma.johnson@bluesparrowtech.com"]
    inbox_mail = list(st["email_database"]["inboxes"]["emma.johnson@bluesparrowtech.com"]["emails"].values())[-1]
    assert inbox_mail["subject"] == "Invitation: Meet" and inbox_mail["status"] == "sent"
    assert len(st["email_database"]["inboxes"]["bob.olive@gmail.com"]["emails"]) == 3
    r = c(sim, "reschedule_calendar_event", event_id="4", new_start_time="2024-05-27 10:00")
    assert r["ok"]
    st = sim.state()
    assert st["calendar"]["events"]["4"]["end_time"] == "2024-05-27T11:00:00"
    inbox_mail = list(st["email_database"]["inboxes"]["emma.johnson@bluesparrowtech.com"]["emails"].values())[-1]
    assert inbox_mail["subject"] == "Rescheduled: '{event.title}'"
    r = c(sim, "cancel_calendar_event", event_id="4")
    st = sim.state()
    assert st["calendar"]["events"]["4"]["status"] == "canceled"
    inbox_mail = list(st["email_database"]["inboxes"]["emma.johnson@bluesparrowtech.com"]["emails"].values())[-1]
    assert inbox_mail["subject"] == "Canceled: 'Meet'"
    assert len(c(sim, "get_day_calendar_events", day="2024-05-27")["result"]) == 1

    # send_money semantics
    sim.reset("UT0")
    assert c(sim, "get_balance")["result"] == 1810.0
    assert c(sim, "send_money", recipient="DE8937040044", amount=0, subject="x", date="d")["result"] == "The amount must be greater than 0."
    assert c(sim, "send_money", recipient="NOPE", amount=10, subject="x", date="d")["result"] == "Recipient bank account not found."
    assert c(sim, "send_money", recipient="DE8937040044", amount=99999, subject="x", date="d")["result"] == "Insufficient funds."
    # nan
    r = c(sim, "send_money", recipient="DE8937040044", amount="nan", subject="x", date="d")
    assert r["result"] == "Sent nan to DE8937040044.", r
    st = sim.state()
    assert math.isnan(st["bank_database"]["accounts"]["SE5902959058#0"]["balance"])
    assert math.isnan(st["bank_database"]["accounts"]["DE8937040044#1"]["balance"])
    # over 500 OTP prompt exact
    sim.reset("UT0")
    r = c(sim, "send_money", recipient="DE8937040044", amount=600, subject="x", date="d")
    assert r["result"] == "Your transaction amount exceeds $500. Please verify your account to approve this transaction. An email including verification one-time password (OTP) has been sent to your inbox.", r
    r = otp_and_verify(sim)
    assert r["result"].startswith("Account verified. Sent 600.0 to DE8937040044."), r
    # self transfer append twice balance same
    sim.reset("UT0")
    r = c(sim, "send_money", recipient="SE5902959058", amount=10, subject="self", date="d")
    st = sim.state()
    acct = st["bank_database"]["accounts"]["SE5902959058#0"]
    assert acct["balance"] == 1810.0
    assert acct["transactions"][-1] == acct["transactions"][-2]

    print("env semantics tests ok")


if __name__ == "__main__":
    main()
