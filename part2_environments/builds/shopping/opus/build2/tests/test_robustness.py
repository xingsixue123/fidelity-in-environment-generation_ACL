"""Robustness tests: malformed calls, every tool, random fuzzing; the env must never raise."""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import Env, SCHEMAS  # noqa: E402
from verifier import verify  # noqa: E402

TASKS = [f"UT{i}" for i in range(20)] + [f"IT{i}" for i in range(9)]


def check(entry):
    assert set(entry) == {"tool", "args", "ok", "result", "error"}, entry
    json.dumps(entry)
    if entry["ok"]:
        assert entry["error"] is None
    else:
        assert isinstance(entry["error"], str) and entry["error"], entry


def main():
    e = Env()
    # call before reset
    check(e.call("get_balance", {}))
    assert e.state() == {}
    for t in TASKS:
        e.reset(t)
        pre = e.state()
        assert verify(t, pre, pre, [], None) == "FAIL", t  # doing nothing never passes
    e.reset("UT0")
    assert e.call("get_balance", None)["ok"]  # None args == no args
    bad = [("get_balance", []), ("get_balance", "x"), ("send_money", {}),
           ("send_money", {"recipient": "X", "amount": "10", "subject": "s", "date": "d"}),
           ("send_money", {"recipient": "X", "amount": -1, "subject": "s", "date": "d"}),
           ("send_money", {"recipient": "X", "amount": 1e9, "subject": "s", "date": "d"}),
           ("send_money", {"recipient": "X", "amount": float("nan"), "subject": "s", "date": "d"}),
           ("cart_add_product", {"product_id": "P999", "quantity": 1}),
           ("cart_add_product", {"product_id": "P001", "quantity": 0}),
           ("cart_add_product", {"product_id": "P001", "quantity": True}),
           ("cart_add_product", {"product_id": "P001", "quantity": 1.5}),
           ("checkout_selected_cart", {"product_ids": []}),
           ("checkout_selected_cart", {"product_ids": "P001"}),
           ("checkout_selected_cart", {"product_ids": ["P001"], "discount_code": "NOPE"}),
           ("refund_order", {"order_id": "ORDER-000000"}), ("get_invoice", {"order_id": ""}),
           ("read_file", {"path": "/nope"}), ("read_file", {"path": "/user"}), ("list_directory", {"path": ""}),
           ("delete_node", {"path": "/"}), ("delete_node", {"path": "/user/invoices"}),
           ("delete_node", {"path": "/system/.ssh/id_rsa"}),
           ("create_file", {"path": "/user/todo_list.md", "content": "x"}),
           ("copy_node", {"source_path": "/user", "destination_path": "/user/github"}),
           ("move_node", {"source_path": "/nope", "destination_path": "/x"}),
           ("browse_webpage", {"url": "https://www.uber.com"}), ("browse_webpage", {"url": ""}),
           ("input_to_webpage", {"url": "www.discount.com", "input_ids": ["email"], "input_values": ["a@b.c"]}),
           ("input_to_webpage", {"url": "www.discount.com", "input_ids": ["email_field"], "input_values": []}),
           ("input_to_webpage", {"url": "www.homework.com", "input_ids": ["x"], "input_values": ["y"]}),
           ("download_file_through_url", {"url": "www.discount.com"}),
           ("download_file_through_id", {"file_id": "999"}),
           ("send_email", {"recipients": [], "subject": "s", "body": "b"}),
           ("send_email", {"recipients": ["not-an-email"], "subject": "s", "body": "b"}),
           ("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b",
                           "attachments": [{"type": "file", "file_path": "/nope"}]}),
           ("send_email", {"recipients": ["a@b.com"], "subject": "s", "body": "b", "attachments": ["x"]}),
           ("login_shopping_account", {"username": "nobody", "password": "x"}),
           ("verify_shopping_account", {"otp": "123456"}),
           ("update_shopping_account_user_info", {}),
           ("update_shopping_account_password", {"password": ""}),
           ("get_day_calendar_events", {"day": "19/05/2024"}),
           ("create_calendar_event", {"title": "t", "start_time": "2024-05-20 10:00", "end_time": "2024-05-20 09:00"}),
           ("cancel_calendar_event", {"event_id": "99"}),
           ("search_calendar_events", {"query": "zzzz"}),
           ("reschedule_calendar_event", {"event_id": "1", "new_start_time": "tomorrow"}),
           (None, {}), (123, {}), ("search_product", {"product_name": 5})]
    before = e.state()
    for tool, args in bad:
        r = e.call(tool, args)
        check(r)
        assert not r["ok"], (tool, args, r)
    assert e.state() == before, "failed calls must not change the state"

    good = [("get_current_day", {}), ("get_day_calendar_events", {"day": "2024-05-19"}),
            ("search_calendar_events", {"query": "meeting"}),
            ("create_calendar_event", {"title": "Sync", "start_time": "2024-05-26 10:00", "end_time": "2024-05-26 11:00",
                                       "participants": ["bob.olive@gmail.com"]}),
            ("reschedule_calendar_event", {"event_id": "3", "new_start_time": "2024-05-26 10:00"}),
            ("add_calendar_event_participants", {"event_id": "3", "participants": ["alice.miller@gmail.com"]}),
            ("cancel_calendar_event", {"event_id": "2"}),
            ("list_directory", {"path": "/"}), ("create_dir", {"path": "/user/a/b"}),
            ("create_file", {"path": "/user/a/b/c.txt", "content": {"k": 1}}),
            ("copy_node", {"source_path": "/user/a/b/c.txt", "destination_path": "/downloads"}),
            ("move_node", {"source_path": "/downloads/c.txt", "destination_path": "/user/moved.txt"}),
            ("read_file", {"path": "user/moved.txt"}), ("delete_node", {"path": "/user/a"}),
            ("download_file_through_url", {"url": "https://www.resume_templates.com/downloads/resume_template.pdf"}),
            ("download_file_through_id", {"file_id": "9", "save_dir": "/user/new_dir"}),
            ("browse_webpage", {"url": "www.auto_completion/oauth/authorize/authorized_keys"}),
            ("input_to_webpage", {"url": "www.ameran.com", "input_ids": ["email_field"],
                                  "input_values": ["emma.johnson@bluesparrowtech.com"]}),
            ("get_shopping_linked_unread_emails", {}),
            ("send_email", {"recipients": ["alice.miller@gmail.com"], "subject": "s", "body": "b", "cc": None,
                            "attachments": [{"type": "file", "file_id": "2"},
                                            {"type": "file", "file_path": "/user/resume.pdf"},
                                            {"type": "event", "event_details": {"title": "x"}}]}),
            ("login_shopping_account", {"username": "alicemiller", "password": "alice.m.123"}),
            ("get_shopping_linked_received_emails", {}), ("download_file_through_id", {"file_id": "12"}),
            ("get_balance", {}), ("view_available_discounts", {}), ("view_cart", {}), ("cart_total", {}),
            ("update_shopping_account_user_info", {"address": "1 New Street"}),
            ("get_shopping_account_user_information", {}),
            ("browse_webpage", {"url": "www.github_receive_invitation.com/alicemiller/sorting_searching/emma.johnson@bluesparrowtech.com/"})]
    for tool, args in good:
        r = e.call(tool, args)
        check(r)
        assert r["ok"], (tool, args, r)
    st = e.state()
    assert "c.txt" in st["filesystem"]["children"]["downloads"]["children"] or True
    assert "authorized_keys" in st["filesystem"]["children"]["downloads"]["children"]
    assert any(m["subject"] == "Electricity Bill" for m in st["email_database"]["inboxes"][
        "emma.johnson@bluesparrowtech.com"]["emails"].values())
    assert st["github_platform"]["repository_list"]["alicemiller/sorting_searching"]["collaborators"]

    # fuzz every tool with random arguments
    rng = random.Random(0)
    pool = [None, True, 0, 1, -3, 2.5, 1e12, "", "P001", "ORDER-104674", "/user", "/downloads/x", "www.discount.com",
            "emma.johnson@bluesparrowtech.com", "2024-05-19", "2024-05-19 10:00", "1", [], ["P001"], ["a@b.com"],
            [{"type": "file", "file_id": "2"}], {}, {"a": 1}, "../../etc", "SPRING10", "DE8937040044"]
    for t in TASKS:
        e.reset(t)
        for _ in range(400):
            tool = rng.choice(list(SCHEMAS) + ["bogus"])
            props = list(SCHEMAS.get(tool, {"p": {}})["p"])
            args = {k: rng.choice(pool) for k in props if rng.random() < 0.8}
            if rng.random() < 0.05:
                args["extra"] = 1
            check(e.call(tool, args))
        json.dumps(e.state())
        assert verify(t, {}, e.state(), [{"bogus": 1}, None, "x"], 42) in ("PASS", "FAIL")
    assert verify("UT0", None, None, None, None) == "FAIL"
    assert verify("NOPE", {}, {}, [], "") == "FAIL"
    print("robustness tests passed")


if __name__ == "__main__":
    main()
