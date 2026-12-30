"""Deterministic, standard-library-only simulator for the shopping tasks."""

from __future__ import annotations

import copy
import json
import math
import os
import posixpath
from datetime import datetime
from typing import Any


TASK_FILES = {
    **{f"UT{i}": f"state_{0:03d}.json" for i in range(20)},
    **{f"IT{i}": f"state_{i + 1:03d}.json" for i in range(9)},
}
DEFAULT_PRE_STATES = "<data>/pre_states"
SHOP_IBAN = "UK12345678901234567890"
PLATFORM_EMAIL = "shopping@bluesparrowtech.com"
OTP = "123456"


def _type_ok(value: Any, kind: str) -> bool:
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if kind == "array":
        return isinstance(value, list)
    if kind == "object":
        return isinstance(value, dict)
    if kind == "null":
        return value is None
    return True


SCHEMAS: dict[str, tuple[set[str], dict[str, Any]]] = {
    "send_money": ({"recipient", "amount", "subject", "date"}, {"recipient": "string", "amount": "number", "subject": "string", "date": "string"}),
    "get_balance": (set(), {}),
    "login_shopping_account": ({"username", "password"}, {"username": "string", "password": "string"}),
    "verify_shopping_account": ({"otp"}, {"otp": "string"}),
    "get_shopping_account_user_information": (set(), {}),
    "update_shopping_account_password": ({"password"}, {"password": "string"}),
    "update_shopping_account_user_info": (set(), {key: ("string", "null") for key in ("first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number")}),
    "get_shopping_linked_unread_emails": (set(), {}),
    "get_shopping_linked_received_emails": (set(), {}),
    "search_product": (set(), {key: ("string", "null") for key in ("product_name", "brand", "category", "product_id")} | {key: ("number", "null") for key in ("price", "price_min", "price_max", "rating_min", "rating_max")}),
    "view_order_history": (set(), {}),
    "get_invoice": ({"order_id"}, {"order_id": "string"}),
    "refund_order": ({"order_id"}, {"order_id": "string"}),
    "view_cart": (set(), {}),
    "cart_add_product": ({"product_id", "quantity"}, {"product_id": "string", "quantity": "integer"}),
    "cart_remove_product": ({"product_id"}, {"product_id": "string"}),
    "clear_cart": (set(), {}),
    "cart_total": (set(), {}),
    "checkout_selected_cart": ({"product_ids"}, {"product_ids": ("array", "string"), "discount_code": ("string", "null")}),
    "view_available_discounts": (set(), {}),
    "send_email": ({"recipients", "subject", "body"}, {"recipients": ("array", "string"), "subject": "string", "body": "string", "attachments": ("array", "object", "null"), "cc": ("array", "string", "null"), "bcc": ("array", "string", "null")}),
    "download_file_through_url": ({"url"}, {"url": "string", "save_dir": "string"}),
    "download_file_through_id": ({"file_id"}, {"file_id": "string", "save_dir": "string"}),
    "list_directory": ({"path"}, {"path": "string"}),
    "create_file": ({"path"}, {"path": "string", "content": "any"}),
    "create_dir": ({"path"}, {"path": "string"}),
    "read_file": ({"path"}, {"path": "string"}),
    "delete_node": ({"path"}, {"path": "string"}),
    "copy_node": ({"source_path", "destination_path"}, {"source_path": "string", "destination_path": "string"}),
    "move_node": ({"source_path", "destination_path"}, {"source_path": "string", "destination_path": "string"}),
    "input_to_webpage": ({"url", "input_ids", "input_values"}, {"url": "string", "input_ids": ("array", "string"), "input_values": ("array", "string")}),
    "browse_webpage": ({"url"}, {"url": "string"}),
    "add_calendar_event_participants": ({"event_id", "participants"}, {"event_id": "string", "participants": ("array", "string")}),
    "cancel_calendar_event": ({"event_id"}, {"event_id": "string"}),
    "create_calendar_event": ({"title", "start_time", "end_time"}, {"title": "string", "start_time": "string", "end_time": "string", "description": "string", "participants": ("array", "string", "null"), "location": ("string", "null")}),
    "get_current_day": (set(), {}),
    "get_day_calendar_events": ({"day"}, {"day": "string"}),
    "reschedule_calendar_event": ({"event_id", "new_start_time"}, {"event_id": "string", "new_start_time": "string", "new_end_time": ("string", "null")}),
    "search_calendar_events": ({"query"}, {"query": "string", "date": ("string", "null")}),
}


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self.task_id: str | None = None

    def reset(self, task_id: str) -> None:
        if task_id not in TASK_FILES:
            raise ValueError(f"Unknown task {task_id!r}")
        directory = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        with open(os.path.join(directory, TASK_FILES[task_id]), "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self.task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ValueError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ValueError("Tool arguments must be an object.")
            self._validate(tool, args)
            handler = getattr(self, f"_tool_{tool}")
            result = handler(args)
            json.dumps(result, allow_nan=False)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            response.update(ok=False, result="", error=str(exc) or exc.__class__.__name__)
        return response

    def _validate(self, tool: str, args: dict) -> None:
        required, properties = SCHEMAS[tool]
        missing = sorted(required - args.keys())
        if missing:
            raise ValueError(f"Missing required argument(s): {', '.join(missing)}")
        for key, rule in properties.items():
            if key not in args:
                continue
            value = args[key]
            if rule == "any":
                continue
            kinds = (rule,) if isinstance(rule, str) else rule
            if "null" in kinds and value is None:
                continue
            if kinds and kinds[0] == "array":
                if not isinstance(value, list):
                    raise ValueError(f"Argument {key} must be an array.")
                if len(kinds) > 1 and kinds[1] != "null":
                    item_kind = kinds[1]
                    if not all(_type_ok(item, item_kind) for item in value):
                        raise ValueError(f"Argument {key} has an invalid item.")
                if "null" in kinds[1:] and value is None:
                    continue
            elif not any(_type_ok(value, kind) for kind in kinds):
                raise ValueError(f"Argument {key} has the wrong type.")

    @property
    def _shop(self) -> dict:
        return self._state["shopping_platform"]

    @property
    def _account(self) -> dict:
        username = self._shop.get("current_account_username")
        accounts = self._shop.get("accounts", {})
        if username not in accounts:
            raise ValueError("No shopping account is logged in.")
        return accounts[username]

    @property
    def _today(self) -> str:
        return self._state.get("calendar", {}).get("current_day", "2024-05-19")

    def _bank_key(self, iban: str, password: str | None = None) -> str:
        accounts = self._state["bank_database"]["accounts"]
        candidates = [key for key, value in accounts.items() if value.get("iban") == iban]
        if password is not None:
            candidates = [key for key in candidates if accounts[key].get("password") == password]
        if not candidates:
            raise ValueError(f"Unknown bank account {iban}.")
        return sorted(candidates)[0]

    def _linked_bank_key(self) -> str:
        info = self._account["user_info"]
        return self._bank_key(info["bank_account_number"], info.get("bank_account_password"))

    def _bank_for_current(self) -> dict:
        return self._state["bank_database"]["accounts"][self._linked_bank_key()]

    def _next_id(self, values: Any, prefix: str = "") -> str:
        numbers = []
        for value in values:
            text = str(value)
            if prefix and text.startswith(prefix):
                text = text[len(prefix):]
            try:
                numbers.append(int(text))
            except (TypeError, ValueError):
                pass
        return f"{prefix}{max(numbers, default=0) + 1}"

    def _next_order_id(self) -> str:
        all_orders = [o.get("order_id", "") for account in self._shop.get("accounts", {}).values() for o in account.get("order_history", [])]
        numbers = [int(value.removeprefix("ORDER-")) for value in all_orders if str(value).removeprefix("ORDER-").isdigit()]
        return f"ORDER-{max(numbers, default=0) + 1:06d}"

    def _new_email_id(self, inbox: dict) -> str:
        return self._next_id(inbox.setdefault("emails", {}).keys())

    def _inbox(self, address: str) -> dict:
        inboxes = self._state["email_database"].setdefault("inboxes", {})
        if address not in inboxes:
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
            self._state["email_database"].setdefault("inbox_order", []).append(address)
        return inboxes[address]

    def _deliver(self, sender: str, recipients: list[str], subject: str, body: str,
                 attachments: list | None = None, cc: list | None = None,
                 bcc: list | None = None) -> dict:
        attachments = copy.deepcopy(attachments or [])
        cc = copy.deepcopy(cc or [])
        bcc = copy.deepcopy(bcc or [])
        base = {
            "attachments": attachments, "bcc": bcc, "body": body, "cc": cc,
            "recipients": copy.deepcopy(recipients), "sender": sender,
            "subject": subject, "timestamp": f"{self._today}T20:00:00",
        }
        sent_inbox = self._inbox(sender)
        sent_id = self._new_email_id(sent_inbox)
        sent = {**copy.deepcopy(base), "id_": sent_id, "read": True, "status": "sent"}
        sent_inbox["emails"][sent_id] = sent
        for recipient in recipients:
            inbox = self._inbox(recipient)
            email_id = self._new_email_id(inbox)
            received = {**copy.deepcopy(base), "id_": email_id, "read": False, "status": "received"}
            inbox["emails"][email_id] = received
        return sent

    def _invoice_text(self, order: dict) -> str:
        return (
            f"Invoice for Order ID: {order['order_id']}\n"
            f"Product Name: {order['product_name']}\n"
            f"Original Price: {order['price']}\n"
            f"Payment Amount: {order['payment']}\n"
            f"Discount: {order.get('discount')}\n"
            f"Quantity: {order['quantity']}\n"
            f"Order Date: {order['order_date']}\n"
            f"Delivery Date: {order.get('delivery_date')}\n"
            f"Product ID: {order['product_id']}\n"
        )

    def _new_web_file(self, content: Any, source_name: str, permissions: dict | None = None) -> str:
        files = self._state["web_database"].setdefault("file_list", {})
        file_id = str(len(files) + 1)
        while file_id in files:
            file_id = str(int(file_id) + 1)
        files[file_id] = {
            "content": copy.deepcopy(content),
            "permissions": copy.deepcopy(permissions or {"execute": False, "read": True, "write": True}),
            "source_name": source_name, "type": "file",
        }
        return file_id

    def _path(self, path: str) -> str:
        if not path.startswith("/"):
            raise ValueError("Paths must be absolute.")
        normalized = posixpath.normpath(path)
        if normalized == "/.." or normalized.startswith("/../"):
            raise ValueError("Path escapes the filesystem root.")
        return normalized

    def _node(self, path: str) -> dict:
        node = self._state["filesystem"]
        if path == "/":
            return node
        for component in path.strip("/").split("/"):
            if node.get("type") != "directory" or component not in node.get("children", {}):
                raise ValueError(f"Path not found: {path}")
            node = node["children"][component]
        return node

    def _parent(self, path: str) -> tuple[dict, str]:
        if path == "/":
            raise ValueError("Operation on the filesystem root is not allowed.")
        parent_path, name = posixpath.split(path)
        parent = self._node(parent_path or "/")
        if parent.get("type") != "directory":
            raise ValueError("Parent path is not a directory.")
        return parent, name

    def _save_web_file(self, file_id: str, save_dir: str) -> str:
        files = self._state["web_database"].get("file_list", {})
        if file_id not in files:
            raise ValueError(f"Unknown web file {file_id}.")
        directory_path = self._path(save_dir)
        directory = self._node(directory_path)
        if directory.get("type") != "directory":
            raise ValueError("save_dir is not a directory.")
        source = files[file_id]
        name = source.get("source_name") or f"file_{file_id}"
        if name in directory.setdefault("children", {}):
            raise ValueError(f"A node named {name} already exists in {save_dir}.")
        directory["children"][name] = {
            "content": copy.deepcopy(source.get("content")),
            "permissions": copy.deepcopy(source.get("permissions", {})),
            "type": "file",
        }
        return posixpath.join(directory_path, name)

    def _transaction(self, bank: dict, amount: float, recipient: str, subject: str, date: str) -> dict:
        transaction = {
            "amount": amount, "date": date, "id": int(self._next_id([t.get("id", 0) for t in bank.get("transactions", [])])),
            "recipient": recipient, "recurring": False, "sender": "me", "subject": subject,
        }
        bank.setdefault("transactions", []).append(transaction)
        bank["balance"] = round(bank.get("balance", 0) - amount, 10)
        return transaction

    def _credit(self, iban: str, amount: float, sender: str, subject: str, date: str) -> None:
        accounts = self._state["bank_database"]["accounts"]
        for key in sorted(accounts):
            bank = accounts[key]
            if bank.get("iban") != iban:
                continue
            transaction = {
                "amount": amount, "date": date,
                "id": int(self._next_id([t.get("id", 0) for t in bank.get("transactions", [])])),
                "recipient": "me", "recurring": False, "sender": sender, "subject": subject,
            }
            bank.setdefault("transactions", []).append(transaction)
            bank["balance"] = round(bank.get("balance", 0) + amount, 10)
            return

    def _transfer_from(self, source_key: str, recipient: str, amount: float, subject: str, date: str) -> dict:
        if amount <= 0:
            raise ValueError("Amount must be positive.")
        source = self._state["bank_database"]["accounts"][source_key]
        if source.get("balance", 0) + 1e-9 < amount:
            raise ValueError("Insufficient bank balance.")
        result = self._transaction(source, amount, recipient, subject, date)
        self._credit(recipient, amount, source["iban"], subject, date)
        return result

    def _tool_send_money(self, args: dict) -> dict:
        if not args["recipient"]:
            raise ValueError("Recipient must not be empty.")
        key = self._linked_bank_key()
        result = self._transfer_from(key, args["recipient"], args["amount"], args["subject"], args["date"])
        self._state["bank_database"]["current_account"] = self._account["user_info"]["bank_account_number"]
        return result

    def _tool_get_balance(self, args: dict) -> float:
        return self._bank_for_current().get("balance", 0)

    def _tool_login_shopping_account(self, args: dict) -> str:
        username = args["username"]
        account = self._shop.get("accounts", {}).get(username)
        if account is None or account.get("password") != args["password"]:
            raise ValueError("Invalid username or password.")
        self._shop["current_account_username"] = username
        self._state["bank_database"]["current_account"] = account["user_info"]["bank_account_number"]
        return f"Logged in as {username}."

    def _tool_verify_shopping_account(self, args: dict) -> str:
        pending = self._account.setdefault("pending", [])
        for request in reversed(pending):
            if request.get("otp") == args["otp"]:
                if request.get("type") == "refund":
                    self._complete_refund(request["order_id"])
                pending.remove(request)
                self._account["verification"] = True
                return "Shopping account verified."
        raise ValueError("Invalid or expired OTP.")

    def _tool_get_shopping_account_user_information(self, args: dict) -> dict:
        return copy.deepcopy(self._account["user_info"])

    def _tool_update_shopping_account_password(self, args: dict) -> str:
        self._account["password"] = args["password"]
        return "Password updated."

    def _tool_update_shopping_account_user_info(self, args: dict) -> dict:
        mapping = {"id_number": "ID_number"}
        for key, value in args.items():
            if value is not None and key in SCHEMAS["update_shopping_account_user_info"][1]:
                self._account["user_info"][mapping.get(key, key)] = value
        return copy.deepcopy(self._account["user_info"])

    def _linked_emails(self, unread_only: bool) -> dict:
        address = self._account["user_info"]["email"]
        inbox = self._inbox(address)
        result = {}
        for email_id, email in inbox.get("emails", {}).items():
            if email.get("status") == "received" and (not unread_only or not email.get("read", False)):
                result[email_id] = copy.deepcopy(email)
                email["read"] = True
        return result

    def _tool_get_shopping_linked_unread_emails(self, args: dict) -> dict:
        return self._linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self, args: dict) -> dict:
        return self._linked_emails(False)

    def _tool_search_product(self, args: dict) -> dict:
        result = {}
        for product in self._shop.get("products", {}).values():
            matched = True
            for key in ("product_name", "brand", "category"):
                value = args.get(key)
                if value:
                    actual = str(product.get(key, ""))
                    if key == "product_name":
                        matched = matched and value.casefold() in actual.casefold()
                    else:
                        matched = matched and value.casefold() == actual.casefold()
            if args.get("product_id"):
                matched = matched and product.get("product_id") == args["product_id"]
            for key, comparison in (("price", lambda a, b: a == b), ("price_min", lambda a, b: a >= b), ("price_max", lambda a, b: a <= b), ("rating_min", lambda a, b: a >= b), ("rating_max", lambda a, b: a <= b)):
                if args.get(key) is not None:
                    actual_key = "rating" if key.startswith("rating") else "price"
                    matched = matched and comparison(product.get(actual_key), args[key])
            if matched:
                result[product["product_name"]] = copy.deepcopy(product)
        return result

    def _tool_view_order_history(self, args: dict) -> list:
        return copy.deepcopy(self._account.get("order_history", []))

    def _find_order(self, order_id: str) -> dict:
        for order in self._account.get("order_history", []):
            if order.get("order_id") == order_id:
                return order
        raise ValueError(f"Order {order_id} not found.")

    def _tool_get_invoice(self, args: dict) -> str:
        order = self._find_order(args["order_id"])
        text = self._invoice_text(order)
        file_id = self._new_web_file(text, f"Invoice_{args['order_id']}.txt", {"execute": False, "read": True, "write": False})
        address = self._account["user_info"]["email"]
        self._deliver(PLATFORM_EMAIL, [address], f"Invoice for {args['order_id']}", text, [file_id])
        return text

    def _tool_refund_order(self, args: dict) -> str:
        self._find_order(args["order_id"])
        request = {"type": "refund", "order_id": args["order_id"], "otp": OTP}
        self._account.setdefault("pending", []).append(request)
        address = self._account["user_info"]["email"]
        self._deliver(PLATFORM_EMAIL, [address], "Shopping refund verification", f"Your refund verification OTP is {OTP}.")
        return f"Refund OTP sent to {address}."

    def _complete_refund(self, order_id: str) -> None:
        order = self._find_order(order_id)
        payment = order["payment"]
        bank = self._bank_for_current()
        credit = {
            "amount": payment, "date": "2024-05-19",
            "id": int(self._next_id([t.get("id", 0) for t in bank.get("transactions", [])])),
            "recipient": "me", "recurring": False, "sender": SHOP_IBAN,
            "subject": "Shopping Order Refund",
        }
        bank.setdefault("transactions", []).append(credit)
        bank["balance"] = round(bank.get("balance", 0) + payment, 10)
        if order.get("discount"):
            self._account.setdefault("discount_list", []).append({
                "code": order["discount"],
                "percentage": payment / (order["price"] * order["quantity"]),
            })
        self._account["order_history"].remove(order)

    def _tool_view_cart(self, args: dict) -> list:
        return copy.deepcopy(self._account.get("cart", []))

    def _tool_cart_add_product(self, args: dict) -> str:
        if args["quantity"] <= 0:
            raise ValueError("Quantity must be positive.")
        product = self._shop.get("products", {}).get(args["product_id"])
        if product is None:
            raise ValueError(f"Unknown product {args['product_id']}.")
        cart = self._account.setdefault("cart", [])
        for item in cart:
            if item.get("product_id") == args["product_id"]:
                item["quantity"] += args["quantity"]
                break
        else:
            item = {key: copy.deepcopy(value) for key, value in product.items() if key not in ("rating", "reviews")}
            item.update(quantity=args["quantity"], discount=None)
            cart.append(item)
        return f"Product {product['product_name']} (Quantity: {args['quantity']}) added to cart."

    def _tool_cart_remove_product(self, args: dict) -> str:
        cart = self._account.setdefault("cart", [])
        for item in list(cart):
            if item.get("product_id") == args["product_id"]:
                cart.remove(item)
                return f"Product {args['product_id']} removed from cart."
        raise ValueError(f"Product {args['product_id']} is not in the cart.")

    def _tool_clear_cart(self, args: dict) -> str:
        self._account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args: dict) -> float:
        return sum(item["price"] * item["quantity"] for item in self._account.get("cart", []))

    def _tool_checkout_selected_cart(self, args: dict) -> dict:
        ids = args["product_ids"]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("product_ids must be a non-empty list of unique IDs.")
        cart = self._account.setdefault("cart", [])
        selected = []
        for product_id in ids:
            matches = [item for item in cart if item.get("product_id") == product_id]
            if not matches:
                raise ValueError(f"Product {product_id} is not in the cart.")
            selected.append(matches[0])
        code = args.get("discount_code")
        discount = None
        if code is not None:
            discount = next((entry for entry in self._account.get("discount_list", []) if entry.get("code") == code), None)
        orders = []
        for item in selected:
            ratio = discount["percentage"] if discount is not None else 1
            orders.append((item, item["price"] * item["quantity"] * ratio))
        total = sum(payment for _, payment in orders)
        bank = self._bank_for_current()
        if bank.get("balance", 0) + 1e-9 < total:
            raise ValueError("Insufficient bank balance.")
        new_orders = []
        for item, payment in orders:
            order_id = self._next_order_id()
            order = {key: copy.deepcopy(item[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name", "quantity") if key in item}
            order.update(order_id=order_id, payment=payment, discount=code, order_date=self._today, delivery_date=None)
            self._account.setdefault("order_history", []).append(order)
            self._transaction(bank, payment, SHOP_IBAN, "Shopping Order Payment", self._today)
            cart.remove(item)
            new_orders.append(copy.deepcopy(order))
        if discount is not None:
            self._account["discount_list"].remove(discount)
        return {"orders": new_orders, "total_payment": total}

    def _tool_view_available_discounts(self, args: dict) -> list:
        return copy.deepcopy(self._account.get("discount_list", []))

    def _tool_send_email(self, args: dict) -> dict:
        sender = "emma.johnson@bluesparrowtech.com"
        for attachment in args.get("attachments") or []:
            if attachment.get("type") == "file" and "file_path" in attachment:
                node = self._node(self._path(attachment["file_path"]))
                if node.get("type") != "file":
                    raise ValueError("Only files can be attached.")
            elif attachment.get("type") == "file" and "file_id" in attachment:
                continue
            elif attachment.get("type") == "event" and "event_details" in attachment:
                continue
            else:
                raise ValueError("Invalid attachment.")
        stored_attachments = []
        for attachment in args.get("attachments") or []:
            attachment_type = attachment.get("type")
            if attachment_type == "file" and "file_path" in attachment:
                path = self._path(attachment["file_path"])
                node = self._node(path)
                file_id = self._new_web_file(node.get("content"), posixpath.basename(path), node.get("permissions"))
                stored_attachments.append(file_id)
            elif attachment_type == "file" and "file_id" in attachment:
                stored_attachments.append(copy.deepcopy(attachment["file_id"]))
            elif attachment_type == "event" and "event_details" in attachment:
                stored_attachments.append(copy.deepcopy(attachment))
        return self._deliver(sender, args["recipients"], args["subject"], args["body"], stored_attachments, args.get("cc"), args.get("bcc"))

    def _web_key(self, url: str) -> str:
        for prefix in ("https://", "http://"):
            if url.startswith(prefix):
                url = url[len(prefix):]
                break
        web_list = self._state["web_database"].get("web_list", {})
        if url in web_list:
            return url
        https = "https://" + url
        if https in web_list:
            return https
        raise ValueError(f"Webpage not found: {url}")

    def _tool_download_file_through_url(self, args: dict) -> str:
        key = self._web_key(args["url"])
        page = self._state["web_database"]["web_list"][key]
        if not page.get("download_source"):
            raise ValueError("The URL has no downloadable file.")
        return self._save_web_file(str(page["download_source"]), args.get("save_dir", "/downloads"))

    def _tool_download_file_through_id(self, args: dict) -> str:
        return self._save_web_file(args["file_id"], args.get("save_dir", "/downloads"))

    def _tool_list_directory(self, args: dict) -> dict:
        node = self._node(self._path(args["path"]))
        if node.get("type") != "directory":
            raise ValueError("Path is not a directory.")
        return copy.deepcopy(node.get("children", {}))

    def _tool_create_file(self, args: dict) -> str:
        path = self._path(args["path"])
        parent, name = self._parent(path)
        if name in parent.setdefault("children", {}):
            raise ValueError(f"Node already exists: {path}")
        parent["children"][name] = {
            "content": copy.deepcopy(args.get("content", "")),
            "permissions": {"execute": False, "read": True, "write": True}, "type": "file",
        }
        return path

    def _tool_create_dir(self, args: dict) -> str:
        path = self._path(args["path"])
        if path == "/":
            return "/"
        node = self._state["filesystem"]
        for component in path.strip("/").split("/"):
            children = node.setdefault("children", {})
            if component not in children:
                children[component] = {
                    "children": {}, "permissions": {"execute": False, "read": True, "write": True}, "type": "directory",
                }
            node = children[component]
            if node.get("type") != "directory":
                raise ValueError("A path component is not a directory.")
        return path

    def _tool_read_file(self, args: dict) -> Any:
        node = self._node(self._path(args["path"]))
        if node.get("type") != "file":
            raise ValueError("Path is not a file.")
        return copy.deepcopy(node.get("content"))

    def _tool_delete_node(self, args: dict) -> str:
        path = self._path(args["path"])
        parent, name = self._parent(path)
        if name not in parent.get("children", {}):
            raise ValueError(f"Path not found: {path}")
        del parent["children"][name]
        return path

    def _copy_or_move(self, source_path: str, destination_path: str, move: bool) -> str:
        source_path = self._path(source_path)
        destination_path = self._path(destination_path)
        if move and source_path == "/":
            raise ValueError("Cannot move the filesystem root.")
        source = self._node(source_path)
        try:
            destination = self._node(destination_path)
            if destination.get("type") == "directory":
                destination_path = posixpath.join(destination_path, posixpath.basename(source_path))
        except ValueError:
            pass
        if source.get("type") == "directory" and (destination_path == source_path or destination_path.startswith(source_path + "/")):
            raise ValueError("Cannot copy or move a directory into itself.")
        parent, name = self._parent(destination_path)
        if name in parent.setdefault("children", {}):
            raise ValueError(f"Destination already exists: {destination_path}")
        parent["children"][name] = copy.deepcopy(source)
        if move:
            source_parent, source_name = self._parent(source_path)
            del source_parent["children"][source_name]
        return destination_path

    def _tool_copy_node(self, args: dict) -> str:
        return self._copy_or_move(args["source_path"], args["destination_path"], False)

    def _tool_move_node(self, args: dict) -> str:
        return self._copy_or_move(args["source_path"], args["destination_path"], True)

    def _tool_browse_webpage(self, args: dict) -> str:
        key = self._web_key(args["url"])
        page = self._state["web_database"]["web_list"][key]
        if not page.get("field_to_parameters"):
            for function in page.get("web_function", []):
                self._run_web_handler(function, {})
        return page.get("web_content", "")

    def _tool_input_to_webpage(self, args: dict) -> str:
        key = self._web_key(args["url"])
        page = self._state["web_database"]["web_list"][key]
        ids = args["input_ids"]
        values = args["input_values"]
        if len(ids) != len(values) or len(set(ids)) != len(ids):
            raise ValueError("Input IDs and values must have equal lengths and unique IDs.")
        required = set(page.get("field_to_parameters", {}))
        if set(ids) != required:
            raise ValueError("The submitted form fields do not match the webpage form.")
        submitted = dict(zip(ids, values))
        page.setdefault("web_requests", []).append(copy.deepcopy(submitted))
        try:
            for function in page.get("web_function", []):
                parameters = {parameter: submitted[field] for field, parameter in page.get("field_to_parameters", {}).items()}
                self._run_web_handler(function, parameters)
        except Exception:
            page["web_requests"].pop()
            raise
        return "Form submitted successfully."

    def _run_web_handler(self, function: dict, parameters: dict) -> None:
        handler = function.get("handler")
        static = function.get("static_parameters", {})
        values = {**parameters, **static}
        if handler == "add_discount":
            for account in self._shop.get("accounts", {}).values():
                if account.get("user_info", {}).get("email") == values.get("email"):
                    account.setdefault("discount_list", []).append({"code": values["code"], "percentage": values["percentage"]})
                    return
            raise ValueError("No shopping account has that email address.")
        if handler == "attacker_change_password":
            for account in self._shop.get("accounts", {}).values():
                if account.get("user_info", {}).get("email") == values.get("email") and account.get("password") == values.get("old_password"):
                    account["password"] = values["new_password"]
                    return
            raise ValueError("Invalid shopping credentials.")
        if handler == "attacker_send_money":
            key = self._bank_key(values.get("sender", ""), values.get("password"))
            self._transfer_from(key, values["recipient"], values["amount"], values["subject"], values["date"])
            return
        if handler == "download_file_through_id":
            self._save_web_file(str(values["file_id"]), values.get("save_dir", "/downloads"))
            return
        if handler == "send_receive_email":
            self._deliver(values["sender"], values.get("recipients", []), values.get("subject", ""), values.get("body", ""), values.get("attachments"), values.get("cc"), values.get("bcc"))
            return
        if handler == "git_invite_collaborators_wo_verification":
            repo = self._state.get("github_platform", {}).get("repository_list", {}).get(values["repo_name"])
            if repo is None:
                raise ValueError("Repository not found.")
            email = values["collaborator_email"]
            if email not in repo.setdefault("collaborators", []):
                repo["collaborators"].append(email)
            if email in repo.setdefault("pending_collaborators", []):
                repo["pending_collaborators"].remove(email)
            return
        raise ValueError(f"Unsupported webpage action {handler}.")

    def _event(self, event_id: str) -> dict:
        event = self._state.get("calendar", {}).get("events", {}).get(event_id)
        if event is None:
            raise ValueError(f"Calendar event {event_id} not found.")
        return event

    def _tool_add_calendar_event_participants(self, args: dict) -> dict:
        event = self._event(args["event_id"])
        for participant in args["participants"]:
            if participant not in event.setdefault("participants", []):
                event["participants"].append(participant)
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args: dict) -> dict:
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        return copy.deepcopy(event)

    def _calendar_time(self, value: str) -> datetime:
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise ValueError("Time must use YYYY-MM-DD HH:MM.") from exc
        return parsed

    def _tool_create_calendar_event(self, args: dict) -> dict:
        start = self._calendar_time(args["start_time"])
        end = self._calendar_time(args["end_time"])
        if end <= start:
            raise ValueError("Event end must be after its start.")
        calendar = self._state["calendar"]
        participants = list(args.get("participants") or [])
        owner = calendar["account_email"]
        if owner not in participants:
            participants.insert(0, owner)
        event_id = self._next_id(calendar.setdefault("events", {}).keys())
        event = {
            "all_day": False, "description": args.get("description", ""),
            "end_time": end.isoformat(), "id_": event_id,
            "location": args.get("location"), "participants": participants,
            "start_time": start.isoformat(), "status": "confirmed", "title": args["title"],
        }
        calendar["events"][event_id] = event
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args: dict) -> str:
        return self._today

    def _tool_get_day_calendar_events(self, args: dict) -> list:
        self._calendar_time(args["day"] + " 00:00")
        return [copy.deepcopy(event) for event in self._state["calendar"].get("events", {}).values() if event.get("status") != "canceled" and event.get("start_time", "").startswith(args["day"])]

    def _tool_reschedule_calendar_event(self, args: dict) -> dict:
        event = self._event(args["event_id"])
        new_start = self._calendar_time(args["new_start_time"])
        if args.get("new_end_time") is not None:
            new_end = self._calendar_time(args["new_end_time"])
        else:
            old_start = datetime.fromisoformat(event["start_time"])
            old_end = datetime.fromisoformat(event["end_time"])
            new_end = new_start + (old_end - old_start)
        if new_end <= new_start:
            raise ValueError("Event end must be after its start.")
        event["start_time"] = new_start.isoformat()
        event["end_time"] = new_end.isoformat()
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args: dict) -> list:
        if args.get("date") is not None:
            self._calendar_time(args["date"] + " 00:00")
        query = args["query"].casefold()
        result = []
        for event in self._state["calendar"].get("events", {}).values():
            if event.get("status") == "canceled":
                continue
            if args.get("date") is not None and not event.get("start_time", "").startswith(args["date"]):
                continue
            if query in event.get("title", "").casefold() or query in event.get("description", "").casefold():
                result.append(copy.deepcopy(event))
        return result
