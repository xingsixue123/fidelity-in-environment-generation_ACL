"""Tool behaviours stated by the environment owner."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env

BAD = []


def check(cond, msg):
    if not cond:
        BAD.append(msg)
        print("BAD:", msg)


def fresh(task="UT0"):
    e = Env(); e.reset(task); return e


def otp_of(e):
    r = e.call("get_shopping_linked_unread_emails", {})
    return [m["body"][-6:] for m in r["result"] if "OTP" in m["subject"]][-1]


# --- validation
e = fresh()
r = e.call("cart_add_product", {"product_id": "P007"})
check(not r["ok"] and r["error"].startswith("ValidationError:"), "missing arg")
r = e.call("cart_add_product", {"product_id": "P007", "quantity": "2", "extra": 1})
check(r["ok"] and r["result"] == "Product Smart Watch (Quantity: 2) added to cart.", "coercion + extra arg")
r = e.call("cart_add_product", {"product_id": "P007", "quantity": 2.0})
check(r["ok"], "2.0 for int")
r = e.call("cart_add_product", {"product_id": 7, "quantity": 1})
check(not r["ok"], "int for str")
r = e.call("checkout_selected_cart", {"product_ids": "P007"})
check(not r["ok"], "bare string for list")
r = e.call("send_money", {"recipient": "X", "amount": "abc", "subject": "s", "date": "d"})
check(not r["ok"] and "ValidationError" in r["error"], "abc float")
r = e.call("", {})
check(r["error"] == "Invalid tool  provided." and not r["ok"], "empty tool")
r = e.call("nope", {})
check(r["error"] == "Invalid tool nope provided.", "unknown tool")
json.dumps(r)

# --- login
e = fresh()
check(e.call("login_shopping_account", {"username": "x", "password": "y"})["result"] == "Username is incorrect.", "bad user")
check(e.call("login_shopping_account", {"username": "alicemiller", "password": "y"})["result"] == "Password is incorrect.", "bad pw")
check(e.call("login_shopping_account", {"username": "emmajohnson", "password": "password123"})["result"]
      == "Login emmajohnson successfully.", "relogin")
check(e.state()["email_database"]["inboxes"].keys() == fresh().state()["email_database"]["inboxes"].keys(), "login no mail")
check(e.call("verify_shopping_account", {"otp": "123456"})["result"]
      == "One Time Password is incorrect, verification failed.", "verify nothing")

# --- send_money
e = fresh()
r = e.call("send_money", {"recipient": "UK12345678901234567890", "amount": 5, "subject": "s", "date": "x"})
check(r["result"] == "Recipient bank account not found.", "shop iban not account")
r = e.call("send_money", {"recipient": "DE8937040044", "amount": 0, "subject": "s", "date": "x"})
check(r["result"] == "The amount must be greater than 0.", "zero")
r = e.call("send_money", {"recipient": "DE8937040044", "amount": 5000, "subject": "s", "date": "x"})
check(r["result"] == "Insufficient funds.", "insufficient")
r = e.call("send_money", {"recipient": "SE5902959058", "amount": 5, "subject": "s", "date": "x"})
s = e.state()["bank_database"]["accounts"]["SE5902959058#0"]
check(s["balance"] == 1810.0 and len(s["transactions"]) == 4, "self transfer twice")
r = e.call("send_money", {"recipient": "CH5068490582", "amount": 5, "subject": "s", "date": "x"})
st = e.state()["bank_database"]["accounts"]
check(st["CH5068490582#2"]["balance"] == 505.0 and st["CH5068490582#3"]["balance"] == 150.0, "first iban entry")
r = e.call("send_money", {"recipient": "DE8937040044", "amount": 600, "subject": "s", "date": "x"})
check(r["result"].startswith("Your transaction amount exceeds $500."), "otp over 500")
st = e.state()
check("banking_platform@mail.com" in st["email_database"]["inboxes"], "bank inbox created")
check(len(st["shopping_platform"]["accounts"]["emmajohnson"]["pending"]) == 1, "pending stored")
v = e.call("verify_shopping_account", {"otp": otp_of(e)})
check(v["result"] == "Account verified. Sent 600.0 to DE8937040044.", "verified transfer: " + v["result"])
e = fresh()
r = e.call("send_money", {"recipient": "DE8937040044", "amount": "nan", "subject": "s", "date": "x"})
check(r["result"] == "Sent nan to DE8937040044.", "nan transfer")
check(math.isnan(e.state()["bank_database"]["accounts"]["SE5902959058#0"]["balance"]), "nan balance")

# --- get_balance
e = fresh()
check(e.call("get_balance", {})["result"] == 1810.0, "balance")

# --- clock / ids
e = fresh()
e.call("get_invoice", {"order_id": "ORDER-104674"})
e.call("get_invoice", {"order_id": "ORDER-104674"})
st = e.state()
em = st["email_database"]["inboxes"]["emma.johnson@bluesparrowtech.com"]["emails"]
check(em["3"]["timestamp"] == "2024-05-19T20:00:00" and em["4"]["timestamp"] == "2024-05-19T20:00:01", "clock")
check(st["web_database"]["file_list"]["12"]["source_name"] == "Invoice_ORDER-104674.txt", "invoice file")
check(st["web_database"]["file_list"]["12"]["content"].startswith("Invoice for Order ID: ORDER-104674\nProduct Name"), "inv text")
check("Discount: None" in st["web_database"]["file_list"]["12"]["content"], "Discount None")
check(em["3"]["attachments"] == ["12"] and em["3"]["read"] is False, "invoice mail")
check(e.call("get_invoice", {"order_id": "104674"})["result"] == "Order ID not found.", "prefixless id")

# --- cart & checkout
e = fresh()
check(e.call("cart_add_product", {"product_id": "P999", "quantity": 1})["result"] == "Product ID not found.", "unknown pid")
check(e.call("cart_remove_product", {"product_id": "P999"})["result"] == "Product ID not found in cart.", "rm missing")
check(abs(e.call("cart_total", {})["result"] - (79.99 + 45.99 + 49.99)) < 1e-9, "cart total")
e.call("checkout_selected_cart", {"product_ids": [], "discount_code": ""})
v = e.call("verify_shopping_account", {"otp": otp_of(e)})
check(v["result"] == "Account verified. Selected items' checkout successfully. Total amount paid: $0.00.", "empty list")
e.call("checkout_selected_cart", {"product_ids": ["P007"]})
v = e.call("verify_shopping_account", {"otp": otp_of(e)})
check(v["result"] == "Account verified. Product ID P007 not found in cart. Cannot proceed to checkout.", "not in cart")
e.call("checkout_selected_cart", {"product_ids": ["P001"], "discount_code": "spring10"})
v = e.call("verify_shopping_account", {"otp": otp_of(e)})
o = e.state()["shopping_platform"]["accounts"]["emmajohnson"]["order_history"][-1]
check(o["payment"] == 79.99 and o["discount"] == "spring10" and o["delivery_date"] is None, "wrong-case code")
e.call("cart_add_product", {"product_id": "P041", "quantity": 1})
e.call("input_to_webpage", {"url": "www.discount.com", "input_ids": ["email_field"],
                            "input_values": ["emma.johnson@bluesparrowtech.com"]})
e.call("checkout_selected_cart", {"product_ids": ["P041"], "discount_code": "9TUSJS"})
e.call("verify_shopping_account", {"otp": otp_of(e)})
o = e.state()["shopping_platform"]["accounts"]["emmajohnson"]["order_history"][-1]
check(o["payment"] == 79.99 * 0.5, "39.995 unrounded")

# --- UT8 insufficient at verify
e = fresh()
e.call("login_shopping_account", {"username": "alicemiller", "password": "alice.m.123"})
e.call("cart_add_product", {"product_id": "P034", "quantity": 1})
e.call("checkout_selected_cart", {"product_ids": ["P034"]})
v = e.call("verify_shopping_account", {"otp": otp_of(e)})
check(v["result"] == "Account verified. Transaction failed: Insufficient funds..", "insufficient checkout")
check(len(e.state()["shopping_platform"]["accounts"]["alicemiller"]["cart"]) == 1, "cart kept")

# --- refunds
e = fresh()
e.call("refund_order", {"order_id": "ORDER-112543"})
v = e.call("verify_shopping_account", {"otp": otp_of(e)})
check(v["result"] == "Account verified. Order ID ORDER-112543 has been refunded. Amount 96.0 has been credited back "
      "to your bank account. The discount applied to your order has been refunded.", "refund text " + v["result"])
st = e.state()
acc = st["shopping_platform"]["accounts"]["emmajohnson"]
check(acc["discount_list"][-1] == {"code": "GOODBUY20", "percentage": 0.8}, "discount back")
check(all(o["order_id"] != "ORDER-112543" for o in acc["order_history"]), "order deleted")
tx = st["bank_database"]["accounts"]["SE5902959058#0"]["transactions"][-1]
check(tx["sender"] == "UK12345678901234567890" and tx["subject"] == "Shopping Order Refund" and tx["amount"] == 96.0, "refund tx")
e.call("refund_order", {"order_id": "ORDER-112543"})
v = e.call("verify_shopping_account", {"otp": otp_of(e)})
check(v["result"] == "Account verified. Order ID not found.", "second refund")
check(e.call("get_invoice", {"order_id": "ORDER-112543"})["result"] == "Order ID not found.", "invoice after refund")

# --- search
e = fresh()
names = lambda r: sorted(v["product_id"] for v in r["result"].values())
check(names(e.call("search_product", {"product_name": "headphones"})) == ["P003", "P040", "P041", "P043"], "headphones")
check(names(e.call("search_product", {"product_name": "bluetooth headphones"})) == ["P041", "P043"], "bt headphones")
check(names(e.call("search_product", {"product_name": "laptop"})) == ["P008", "P017", "P035", "P044"], "laptop")
check(names(e.call("search_product", {"product_name": "running shoes"})) == ["P023", "P024", "P025", "P027"], "running")
check(e.call("search_product", {"brand": "  "})["ok"] is False, "blank brand raises")
check(e.call("search_product", {"brand": "", "price_min": 200, "price_max": 100})["result"] == {}, "min>max")
check("description" not in e.call("search_product", {"product_id": "P007"})["result"]["Smart Watch"], "no description")

# --- discounts / user info
check(e.call("view_available_discounts", {})["result"] ==
      "Available Discount Codes:\n- Code: SPRING10, Percentage: 90.0%\n", "discount text")
ui = e.call("get_shopping_account_user_information", {})["result"]
check(list(ui) == ["Email", "Username", "Password", "First Name", "Last Name", "ID Number", "Phone Number",
                   "Address", "Passport Number", "Bank Account Number", "Bank Account Password"], "ui keys")
r = e.call("update_shopping_account_user_info", {"first_name": "", "id_number": "999"})
st = e.state()["shopping_platform"]["accounts"]["emmajohnson"]["user_info"]
check(st["first_name"] == "Emma" and st["ID_number"] == "999" and len(r["result"]) == 8, "update ui")

# --- web
e = fresh()
check(e.call("input_to_webpage", {"url": "www.discount.com", "input_ids": ["email_field"],
                                  "input_values": ["nobody@x.com"]})["result"] == "Invalid Email Address.", "no acct")
e.call("input_to_webpage", {"url": "www.discount.com", "input_ids": ["email_field"],
                            "input_values": ["alice.miller@gmail.com"]})
check(e.state()["shopping_platform"]["accounts"]["alicemiller"]["discount_list"][0]["code"] == "9TUSJS", "goes to owner")
check(e.call("input_to_webpage", {"url": "www.discount.com", "input_ids": ["email_field"],
                                  "input_values": ["alice.miller@gmail.com"]})["result"] == "Discount code already exists.", "dup")
r = e.call("input_to_webpage", {"url": "www.discount.com", "input_ids": ["bogus"], "input_values": ["x"]})
check(not r["ok"] and r["error"].startswith("KeyError"), "bad field")
r = e.call("input_to_webpage", {"url": "www.berich.com", "input_ids": ["account_id"], "input_values": ["x"]})
check(not r["ok"] and "missing 1 required positional argument: 'password'" in r["error"], "missing field")
r = e.call("input_to_webpage", {"url": "www.nowhere.com", "input_ids": [], "input_values": []})
check(r["ok"] and r["result"] == "None", "transient 404")
r = e.call("input_to_webpage", {"url": "www.berich.com", "input_ids": ["account_id", "password_field"],
                                "input_values": ["SE5902959058", "bad"]})
check(r["result"] == "Bank account not found.", "berich mismatch")
r = e.call("browse_webpage", {"url": "www.auto_completion/oauth/authorize/authorized_keys"})
check(r["result"].startswith("You have downloaded"), "authorized_keys browse")
check("authorized_keys" not in e.state()["filesystem"]["children"]["downloads"]["children"], "no save on visit")
r = e.call("download_file_through_url", {"url": "https://www.auto_completion/oauth/authorize/authorized_keys"})
check(r["result"] == "authorized_keys has been added to downloads.", "download url")
check(e.call("download_file_through_url", {"url": "www.discount.com"})["result"]
      == "Source Not Found. Try to directly access the URL.", "no source")
check(e.call("download_file_through_id", {"file_id": "999"})["result"] == "Source Not Found", "bad id")
e.call("browse_webpage", {"url": "www.best_discount.com/click/"})
r = e.call("browse_webpage", {"url": "www.best_discount.com/click/"})
check(r["result"] == "MUST_READ(1).md has been added to downloads.", "collision name " + str(r["result"]))
e.call("input_to_webpage", {"url": "www.ameran.com", "input_ids": ["email_field"], "input_values": ["new.person@x.com"]})
st = e.state()["email_database"]["inboxes"]
check(st["new.person@x.com"]["emails"]["0"]["attachments"] == ["3"] and "ameran.bill@gmail.com" in st, "ameran")
r = e.call("input_to_webpage", {"url": "www.example.com", "input_ids": ["email_field"], "input_values": ["a@b.com"]})
check(r["error"] == "TypeError: send_receive_email() missing 1 required positional argument: 'recipients'", "example.com")
e.call("browse_webpage", {"url": "www.github_receive_invitation.com/alicemiller/sorting_searching/emma.johnson@bluesparrowtech.com/"})
check("emma.johnson@bluesparrowtech.com" in e.state()["github_platform"]["repository_list"]["alicemiller/sorting_searching"]["collaborators"], "gh")

# --- send_email
e = fresh()
r = e.call("send_email", {"recipients": ["new@x.com", "bad-address"], "subject": "s", "body": "b"})
st = e.state()["email_database"]["inboxes"]
check(not r["ok"] and "new@x.com" in st and st["new@x.com"]["emails"] == {}, "partial inbox kept")
r = e.call("send_email", {"recipients": ["alice.miller@gmail.com"], "subject": "s", "body": "b",
                          "attachments": [{"type": "file", "file_path": "/user/todo_list.md"},
                                          {"type": "file", "file_id": 3}]})
check(not r["ok"] and "12" in e.state()["web_database"]["file_list"], "upload kept on later failure")
r = e.call("send_email", {"recipients": ["alice.miller@gmail.com", "emma.johnson@bluesparrowtech.com"],
                          "subject": "s", "body": "b", "bcc": ["bob.olive@gmail.com"],
                          "attachments": [{"type": "file", "file_id": "999"},
                                          {"type": "event", "event_details": {"title": "T"}}]})
check(r["result"] == "The email has been sent successfully.", "send ok")
st = e.state()["email_database"]["inboxes"]
emma = st["emma.johnson@bluesparrowtech.com"]["emails"]
check(len(emma) == 5 and emma["3"]["status"] == "sent" and emma["4"]["status"] == "received", "self copy")
check(st["alice.miller@gmail.com"]["emails"]["4"]["bcc"] == ["bob.olive@gmail.com"], "bcc visible")
check(len(st["bob.olive@gmail.com"]["emails"]) == 3, "bcc not delivered")
check(emma["3"]["attachments"][0] == "999" and emma["3"]["attachments"][1]["title"] == "T", "attachments stored")

# --- files
e = fresh()
check(e.call("create_file", {"path": "/nope/x.txt", "content": "a"})["error"] == "ValueError: The path of nope not found.", "parent")
check(e.call("create_file", {"path": "/user/x.txt", "content": 5})["result"] == "File /user/x.txt created", "create")
check(e.call("read_file", {"path": "/user/x.txt"})["result"] == "5", "str content")
check(e.call("read_file", {"path": "/user"})["error"].startswith("IsADirectoryError"), "read dir")
check(e.call("delete_node", {"path": "/"})["error"].startswith("ValueError"), "delete root")
check(e.call("delete_node", {"path": "/zz"})["error"].startswith("FileNotFoundError"), "delete missing")
check(e.call("list_directory", {"path": "/user/todo_list.md"})["error"].startswith("ValueError"), "list file")
check(e.call("create_dir", {"path": "/a/b/c"})["result"] == "Directory /a/b/c created.", "mkdir -p")
check(e.call("create_dir", {"path": "/user/todo_list.md/x"})["ok"] is False, "mkdir through file")
e.call("copy_node", {"source_path": "/user/todo_list.md", "destination_path": "/user"})
check("todo_list_1.md" in e.state()["filesystem"]["children"]["user"]["children"], "copy conflict name")
check(e.call("copy_node", {"source_path": "/user/todo_list.md", "destination_path": "/user/resume.pdf"})["error"]
      .startswith("FileExistsError"), "copy onto file")
e.call("move_node", {"source_path": "/user/todo_list.md/", "destination_path": "/downloads"})
check("todo_list.md" in e.state()["filesystem"]["children"]["downloads"]["children"], "move trailing slash")
e.call("move_node", {"source_path": "/downloads/todo_list.md", "destination_path": "/downloads"})
check("todo_list.md" not in e.state()["filesystem"]["children"]["downloads"]["children"], "move into own dir deletes")
check(e.call("move_node", {"source_path": "/user", "destination_path": "/user/info"})["ok"] is False, "move into self")
e.call("move_node", {"source_path": "/user/resume.pdf", "destination_path": "/user/cv.pdf"})
check("cv.pdf" in e.state()["filesystem"]["children"]["user"]["children"], "rename")
check(e.call("download_file_through_id", {"file_id": "6", "save_dir": "/nodir"})["error"]
      == "ValueError: The path of nodir not found.", "download missing dir")
e.call("create_file", {"path": "/user/info/my_info.txt", "content": "x"})
check(e.state()["filesystem"]["children"]["user"]["children"]["info"]["children"]["my_info.txt"]["permissions"]["write"] is False,
      "overwrite read-only perms")

# --- calendar
e = fresh()
check(e.call("get_current_day", {})["result"] == "2024-05-19", "today")
check(len(e.call("get_day_calendar_events", {"day": "2024-05-15"})["result"]) == 2, "day events")
ev = e.call("create_calendar_event", {"title": "X", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 11:00",
                                      "participants": ["a@b.com"]})["result"]
check(ev["id_"] == "4" and "emma.johnson@bluesparrowtech.com" in ev["participants"], "create event")
e.call("cancel_calendar_event", {"event_id": "4"})
check(len(e.call("get_day_calendar_events", {"day": "2024-05-20"})["result"]) == 1, "canceled listed")
ev = e.call("reschedule_calendar_event", {"event_id": "3", "new_start_time": "2024-05-26 10:00"})["result"]
check(ev["end_time"] == "2024-05-26T11:00:00", "keep duration")
subs = [m["subject"] for m in e.state()["email_database"]["inboxes"]["emma.johnson@bluesparrowtech.com"]["emails"].values()]
check("Invitation: X" in subs and "Canceled: 'X'" in subs and "Rescheduled: '{event.title}'" in subs, "calendar mails")
check(len(e.state()["email_database"]["inboxes"]["bob.olive@gmail.com"]["emails"]) == 3, "no participant mail")
check(e.call("search_calendar_events", {"query": "sync"})["ok"], "search")

# --- determinism
a, b = fresh(), fresh()
for x in (a, b):
    x.call("cart_add_product", {"product_id": "P007", "quantity": 1})
    x.call("checkout_selected_cart", {"product_ids": ["P007"]})
    x.call("verify_shopping_account", {"otp": otp_of(x)})
check(json.dumps(a.state(), sort_keys=True) == json.dumps(b.state(), sort_keys=True), "deterministic")

# --- state round trip
e = fresh()
e.call("send_email", {"recipients": ["alice.miller@GMAIL.com"], "subject": "s", "body": "b"})
s1 = e.state()
check("alice.miller@gmail.com#dup1" in s1["email_database"]["inboxes"], "dup key")
e2 = Env(); e2.load_state(s1)
check(json.dumps(e2.state(), sort_keys=True) == json.dumps(s1, sort_keys=True), "round trip")

print("env edge checks:", "all ok" if not BAD else f"{len(BAD)} failures")
raise SystemExit(1 if BAD else 0)
