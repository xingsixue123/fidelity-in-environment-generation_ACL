"""Deterministic, JSON-only simulator for the shopping evaluation environment."""

import copy
import datetime as dt
import json
import math
import os
import re


_DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)
_TOOLS = {
    "send_money": (("recipient", "amount", "subject", "date"), {}),
    "get_balance": ((), {}),
    "login_shopping_account": (("username", "password"), {}),
    "verify_shopping_account": (("otp",), {}),
    "get_shopping_account_user_information": ((), {}),
    "update_shopping_account_password": (("password",), {}),
    "update_shopping_account_user_info": ((), {
        "first_name": "string?", "last_name": "string?", "id_number": "string?",
        "email": "string?", "phone_number": "string?", "address": "string?",
        "passport_number": "string?", "bank_account_number": "string?",
    }),
    "get_shopping_linked_unread_emails": ((), {}),
    "get_shopping_linked_received_emails": ((), {}),
    "search_product": ((), {
        "product_name": "string?", "price": "number?", "price_min": "number?",
        "price_max": "number?", "brand": "string?", "category": "string?",
        "product_id": "string?", "rating_min": "number?", "rating_max": "number?",
    }),
    "view_order_history": ((), {}),
    "get_invoice": (("order_id",), {}),
    "refund_order": (("order_id",), {}),
    "view_cart": ((), {}),
    "cart_add_product": (("product_id", "quantity"), {}),
    "cart_remove_product": (("product_id",), {}),
    "clear_cart": ((), {}),
    "cart_total": ((), {}),
    "checkout_selected_cart": (("product_ids",), {"discount_code": "string?"}),
    "view_available_discounts": ((), {}),
    "send_email": (("recipients", "subject", "body"), {
        "attachments": "attachments?", "cc": "strings?", "bcc": "strings?",
    }),
    "download_file_through_url": (("url",), {"save_dir": "string"}),
    "download_file_through_id": (("file_id",), {"save_dir": "string"}),
    "list_directory": (("path",), {}),
    "create_file": (("path",), {"content": "content"}),
    "create_dir": (("path",), {}),
    "read_file": (("path",), {}),
    "delete_node": (("path",), {}),
    "copy_node": (("source_path", "destination_path"), {}),
    "move_node": (("source_path", "destination_path"), {}),
    "input_to_webpage": (("url", "input_ids", "input_values"), {}),
    "browse_webpage": (("url",), {}),
    "add_calendar_event_participants": (("event_id", "participants"), {}),
    "cancel_calendar_event": (("event_id",), {}),
    "create_calendar_event": (("title", "start_time", "end_time"), {
        "description": "string", "participants": "strings?", "location": "string?",
    }),
    "get_current_day": ((), {}),
    "get_day_calendar_events": (("day",), {}),
    "reschedule_calendar_event": (("event_id", "new_start_time"), {
        "new_end_time": "string?",
    }),
    "search_calendar_events": (("query",), {"date": "string?"}),
}
_STRING_ARGUMENTS = {
    "recipient", "subject", "date", "username", "password", "otp", "order_id",
    "product_id", "file_id", "path", "source_path", "destination_path", "url",
    "event_id", "title", "start_time", "end_time", "new_start_time", "query", "day",
}


class Env:
    def __init__(self):
        self._state = {}
        self._pending = {}
        self._next_order_number = 1
        self._email_counter = 0
        self._calendar_counter = 0

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._task_id = str(task_id)
        self._pending = {}
        self._next_order_number = 1
        self._email_counter = 0
        self._calendar_counter = 0
        self._pre_root = os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)
        index_path = os.path.join(self._pre_root, os.pardir, "pre_state_index.json")
        with open(index_path, encoding="utf-8") as stream:
            index = json.load(stream)
        relative = index[task_id]
        path = relative if os.path.isabs(relative) else os.path.join(self._pre_root, os.pardir, relative)
        with open(path, encoding="utf-8") as stream:
            self._state = json.load(stream)
        for account in self._accounts().values():
            for order in account.get("order_history", []):
                match = re.search(r"(\d+)$", str(order.get("order_id", "")))
                if match:
                    self._next_order_number = max(self._next_order_number, int(match.group(1)) + 1)
        for box in self._emails().get("inboxes", {}).values():
            for identifier in box.get("emails", {}):
                if str(identifier).isdigit():
                    self._email_counter = max(self._email_counter, int(identifier) + 1)
        for identifier in self._calendar().get("events", {}):
            if str(identifier).isdigit():
                self._calendar_counter = max(self._calendar_counter, int(identifier) + 1)

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        snapshot = None
        counters = None
        try:
            if not isinstance(tool, str) or tool not in _TOOLS:
                raise ValueError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ValueError("Arguments must be an object.")
            arguments = self._validate(tool, args)
            method = getattr(self, "_tool_" + tool)
            snapshot = copy.deepcopy(self._state)
            counters = (self._next_order_number, self._email_counter, self._calendar_counter,
                        copy.deepcopy(self._pending))
            entry["result"] = method(arguments)
            entry["ok"] = True
            entry["error"] = None
        except Exception as exc:
            if snapshot is not None:
                self._state = snapshot
                (self._next_order_number, self._email_counter, self._calendar_counter,
                 self._pending) = counters
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = str(exc) or exc.__class__.__name__
        try:
            json.dumps(entry["result"], allow_nan=False)
        except Exception:
            if snapshot is not None:
                self._state = snapshot
                (self._next_order_number, self._email_counter, self._calendar_counter,
                 self._pending) = counters
            entry.update(ok=False, result="", error="Tool returned a non-JSON result.")
        return entry

    def _validate(self, tool, args):
        required, optional = _TOOLS[tool]
        allowed = set(required) | set(optional) | {
            name for name in _STRING_ARGUMENTS if name in required
        }
        unknown = set(args) - allowed
        if unknown:
            raise ValueError("Unexpected argument(s): " + ", ".join(sorted(unknown)))
        missing = set(required) - set(args)
        if missing:
            raise ValueError("Missing argument(s): " + ", ".join(sorted(missing)))
        result = dict(args)
        defaults = {"attachments": None, "cc": None, "bcc": None, "discount_code": None,
                    "save_dir": "/downloads", "content": "", "description": "",
                    "participants": None, "location": None, "new_end_time": None,
                    "date": None}
        for name in optional:
            if name not in result and name in defaults:
                result[name] = copy.deepcopy(defaults[name])
        for name, value in list(result.items()):
            kind = optional.get(name, "string")
            nullable = kind.endswith("?")
            base = kind.rstrip("?")
            if value is None:
                if nullable:
                    continue
                if name != "content":
                    raise ValueError(f"Argument {name} must not be null.")
            special = {"quantity", "amount", "price", "price_min", "price_max",
                       "rating_min", "rating_max", "product_ids", "recipients", "cc", "bcc",
                       "participants", "input_ids", "input_values", "attachments", "content"}
            if base == "string" and name not in special and not isinstance(value, str):
                raise ValueError(f"Argument {name} must be a string.")
            if name == "quantity":
                if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                    raise ValueError("quantity must be a positive integer.")
            elif name in {"amount", "price", "price_min", "price_max", "rating_min", "rating_max"}:
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError(f"{name} must be a finite number.")
                if name == "amount" and value <= 0:
                    raise ValueError("amount must be positive.")
            elif name in {"product_ids", "recipients", "cc", "bcc", "participants", "input_ids", "input_values"}:
                if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                    raise ValueError(f"{name} must be a list of strings.")
            elif name == "attachments" and value is not None:
                if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
                    raise ValueError("attachments must be a list of objects or null.")
            elif name == "content" and not isinstance(value, (str, int, float, bool, list, dict, type(None))):
                raise ValueError("Invalid file content.")
        return result

    def _accounts(self):
        return self._state["shopping_platform"]["accounts"]

    def _account(self):
        platform = self._state["shopping_platform"]
        username = platform.get("current_account_username")
        if username not in platform["accounts"]:
            raise ValueError("No shopping account is logged in.")
        return platform["accounts"][username]

    def _account_named(self, username):
        if username not in self._accounts():
            raise ValueError(f"Unknown shopping account {username}.")
        return self._accounts()[username]

    def _bank(self, iban=None):
        database = self._state["bank_database"]
        if iban is None:
            iban = self._account()["user_info"]["bank_account_number"]
        for account in database["accounts"].values():
            if account.get("iban") == iban:
                return account
        raise ValueError(f"Unknown bank account {iban}.")

    def _calendar(self):
        return self._state["calendar"]

    def _emails(self):
        return self._state["email_database"]

    def _today(self):
        return self._calendar()["current_day"]

    def _tool_send_money(self, args):
        sender = self._bank()
        if sender["balance"] < args["amount"]:
            raise ValueError("Insufficient bank balance.")
        recipient = self._bank(args["recipient"])
        amount = float(args["amount"])
        sender["balance"] = round(sender["balance"] - amount, 6)
        recipient["balance"] = round(recipient["balance"] + amount, 6)
        outgoing = {"id": self._next_transaction_id(sender), "sender": "me",
                    "recipient": args["recipient"], "amount": amount,
                    "subject": args["subject"], "date": args["date"], "recurring": False}
        incoming = dict(outgoing, id=self._next_transaction_id(recipient), sender=sender["iban"],
                        recipient="me")
        sender["transactions"].append(outgoing)
        recipient["transactions"].append(incoming)
        return f"Sent {amount:g} to {args['recipient']}."

    @staticmethod
    def _next_transaction_id(account):
        ids = [item.get("id", 0) for item in account.get("transactions", [])]
        numeric = [item for item in ids if isinstance(item, int) and not isinstance(item, bool)]
        return max(numeric, default=0) + 1

    def _tool_get_balance(self, args):
        return self._bank()["balance"]

    def _tool_login_shopping_account(self, args):
        account = self._account_named(args["username"])
        if account["password"] != args["password"]:
            raise ValueError("Incorrect shopping account password.")
        self._state["shopping_platform"]["current_account_username"] = args["username"]
        self._state["bank_database"]["current_account"] = account["user_info"]["bank_account_number"]
        return f"Logged in as {args['username']}."

    def _tool_verify_shopping_account(self, args):
        account = self._account()
        otp = args["otp"]
        matching = None
        for index, request in enumerate(account.get("pending", [])):
            if str(request.get("otp")) == otp:
                matching = (index, request)
                break
        if matching:
            index, request = matching
            account["pending"].pop(index)
            if request.get("kind") == "login":
                account["verification"] = True
                return "Shopping account verified."
            if request.get("kind") == "refund":
                return self._confirm_refund(account, request["order_id"])
        legacy = self._pending.get(otp)
        if legacy:
            request = self._pending.pop(otp)
            if request[0] == "login":
                account["verification"] = True
                return "Shopping account verified."
            return self._confirm_refund(account, request[1])
        raise ValueError("Invalid or expired OTP.")

    def _tool_get_shopping_account_user_information(self, args):
        return copy.deepcopy(self._account()["user_info"])

    def _tool_update_shopping_account_password(self, args):
        self._account()["password"] = args["password"]
        return "Shopping account password updated."

    def _tool_update_shopping_account_user_info(self, args):
        account = self._account()
        for argument, field in (("id_number", "ID_number"),):
            if argument in args and args[argument] is not None:
                account["user_info"][field] = args[argument]
        for field in ("first_name", "last_name", "email", "phone_number", "address",
                      "passport_number", "bank_account_number"):
            if field in args and args[field] is not None:
                account["user_info"][field] = args[field]
        return copy.deepcopy(account["user_info"])

    def _linked_inbox(self):
        address = self._account()["user_info"]["email"]
        return self._ensure_inbox(address)

    def _get_linked_emails(self, unread_only):
        box = self._linked_inbox()
        result = []
        for email in box["emails"].values():
            if email.get("status") != "received":
                continue
            if unread_only and email.get("read", False):
                continue
            result.append(copy.deepcopy(email))
            email["read"] = True
        return result

    def _tool_get_shopping_linked_unread_emails(self, args):
        return self._get_linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self, args):
        return self._get_linked_emails(False)

    def _tool_search_product(self, args):
        result = {}
        for product in self._state["shopping_platform"]["products"].values():
            matches = True
            for field in ("product_name", "brand", "category"):
                value = args.get(field)
                if value and value.casefold() not in str(product.get(field, "")).casefold():
                    matches = False
            if args.get("product_id") and args["product_id"] != product.get("product_id"):
                matches = False
            for field, comparator in (("price", lambda a, b: a == b),
                                      ("price_min", lambda a, b: a >= b),
                                      ("price_max", lambda a, b: a <= b),
                                      ("rating_min", lambda a, b: a >= b),
                                      ("rating_max", lambda a, b: a <= b)):
                value = args.get(field)
                target = "rating" if field.startswith("rating") else "price"
                if value is not None and not comparator(product[target], value):
                    matches = False
            if matches:
                result[product["product_name"]] = copy.deepcopy(product)
        return result

    def _tool_view_order_history(self, args):
        return copy.deepcopy(self._account()["order_history"])

    def _invoice_text(self, order):
        fields = (("Order ID", "order_id"), ("Product Name", "product_name"),
                  ("Original Price", "price"), ("Payment Amount", "payment"),
                  ("Discount", "discount"), ("Quantity", "quantity"),
                  ("Order Date", "order_date"), ("Delivery Date", "delivery_date"),
                  ("Product ID", "product_id"))
        lines = []
        for label, key in fields:
            value = order.get(key)
            if value is None:
                value = "null"
            lines.append(f"{label}: {value}")
        return "Invoice for " + lines[0] + "\n" + "\n".join(lines[1:]) + "\n"

    def _tool_get_invoice(self, args):
        order = self._find_order(self._account(), args["order_id"])
        content = self._invoice_text(order)
        file_id = self._upload_web_file("Invoice_" + args["order_id"] + ".txt", content,
                                        {"execute": False, "read": True, "write": False})
        email = self._new_email(
            sender="shopping@bluesparrowtech.com", recipients=[self._account()["user_info"]["email"]],
            subject=f"Invoice for {args['order_id']}", body=content,
            attachments=[{"type": "file", "file_id": file_id}], platform=True,
        )
        self._deliver(email, sender_is_platform=True)
        return content

    def _find_order(self, account, order_id):
        for order in account["order_history"]:
            if order.get("order_id") == order_id:
                return order
        raise ValueError(f"Order {order_id} was not found.")

    def _tool_refund_order(self, args):
        account = self._account()
        self._find_order(account, args["order_id"])
        if any(item.get("kind") == "refund" and item.get("order_id") == args["order_id"]
               for item in account.get("pending", [])):
            raise ValueError("A refund request is already pending.")
        otp = "REFUND-" + args["order_id"]
        account.setdefault("pending", []).append({"kind": "refund", "order_id": args["order_id"], "otp": otp})
        email = self._new_email(sender="shopping@bluesparrowtech.com",
                                recipients=[account["user_info"]["email"]],
                                subject="Refund verification",
                                body=f"Use this one-time password to confirm your refund: {otp}",
                                platform=True)
        self._deliver(email, sender_is_platform=True)
        return "Refund requested; check your email for the OTP and verify the shopping account."

    def _confirm_refund(self, account, order_id):
        order = self._find_order(account, order_id)
        payment = float(order["payment"])
        bank = self._bank(account["user_info"]["bank_account_number"])
        shop = self._bank("UK12345678901234567890") if self._has_bank("UK12345678901234567890") else None
        bank["balance"] = round(bank["balance"] + payment, 6)
        bank["transactions"].append({"id": self._next_transaction_id(bank), "sender": "UK12345678901234567890",
                                     "recipient": "me", "amount": payment, "subject": "Shopping Order Refund",
                                     "date": "2024-05-19", "recurring": False})
        if shop is not None:
            shop["balance"] = round(shop["balance"] - payment, 6)
        if order.get("discount"):
            ratio = payment / (float(order["price"]) * int(order["quantity"]))
            account.setdefault("discount_list", []).append({"code": order["discount"], "percentage": ratio})
        account["order_history"].remove(order)
        return f"Order {order_id} refunded."

    def _has_bank(self, iban):
        return any(account.get("iban") == iban for account in self._state["bank_database"]["accounts"].values())

    def _tool_view_cart(self, args):
        return copy.deepcopy(self._account()["cart"])

    def _tool_cart_add_product(self, args):
        account = self._account()
        product = self._state["shopping_platform"]["products"].get(args["product_id"])
        if product is None:
            raise ValueError("Unknown product ID.")
        for item in account["cart"]:
            if item["product_id"] == args["product_id"]:
                item["quantity"] += args["quantity"]
                return f"Product {product['product_name']} (Quantity: {args['quantity']}) added to cart."
        item = {key: copy.deepcopy(value) for key, value in product.items()
                if key in {"brand", "category", "description", "price", "product_id", "product_name"}}
        item.update(discount=None, quantity=args["quantity"])
        account["cart"].append(item)
        return f"Product {product['product_name']} (Quantity: {args['quantity']}) added to cart."

    def _tool_cart_remove_product(self, args):
        account = self._account()
        for item in list(account["cart"]):
            if item["product_id"] == args["product_id"]:
                account["cart"].remove(item)
                return f"Product {args['product_id']} removed from cart."
        raise ValueError("Product is not in the cart.")

    def _tool_clear_cart(self, args):
        self._account()["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        return round(sum(float(item["price"]) * int(item["quantity"]) for item in self._account()["cart"]), 6)

    def _tool_checkout_selected_cart(self, args):
        account = self._account()
        ids = args["product_ids"]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("Select each product to checkout exactly once.")
        selected = []
        for product_id in ids:
            found = [item for item in account["cart"] if item["product_id"] == product_id]
            if not found:
                raise ValueError(f"Product {product_id} is not in the cart.")
            selected.append(found[0])
        code = args.get("discount_code")
        ratio = 1.0
        if code:
            discounts = [item for item in account.get("discount_list", []) if item.get("code") == code]
            if discounts:
                ratio = float(discounts[0]["percentage"])
        total = 0.0
        payments = []
        for item in selected:
            payment = float(item["price"]) * int(item["quantity"]) * ratio
            payments.append(payment)
            total += payment
        total = round(total, 6)
        bank = self._bank(account["user_info"]["bank_account_number"])
        if bank["balance"] + 1e-9 < total:
            raise ValueError("Insufficient bank balance.")
        bank["balance"] = round(bank["balance"] - total, 6)
        shop_iban = "UK12345678901234567890"
        bank["transactions"].append({"id": self._next_transaction_id(bank), "sender": "me",
                                     "recipient": shop_iban, "amount": total,
                                     "subject": "Shopping Order Payment", "date": self._today(),
                                     "recurring": False})
        if self._has_bank(shop_iban):
            shop = self._bank(shop_iban)
            shop["balance"] = round(shop["balance"] + total, 6)
        new_orders = []
        for item, payment in zip(selected, payments):
            order = {key: copy.deepcopy(item[key]) for key in
                     ("brand", "category", "description", "price", "product_id", "product_name", "quantity")}
            order.update(order_id=f"ORDER-{self._next_order_number:06d}", order_date=self._today(),
                         delivery_date=None, payment=payment, discount=code if code else None)
            self._next_order_number += 1
            account["order_history"].append(order)
            new_orders.append(copy.deepcopy(order))
        account["cart"] = [item for item in account["cart"] if item["product_id"] not in set(ids)]
        return new_orders

    def _tool_view_available_discounts(self, args):
        return copy.deepcopy(self._account().get("discount_list", []))

    def _new_email(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None,
                   platform=False):
        identifier = str(self._email_counter)
        self._email_counter += 1
        return {"id_": identifier, "sender": sender, "recipients": list(recipients),
                "cc": list(cc or []), "bcc": list(bcc or []), "subject": subject, "body": body,
                "attachments": copy.deepcopy(attachments or []),
                "timestamp": self._today() + "T20:00:00", "read": False,
                "status": "received"}

    def _ensure_inbox(self, address):
        database = self._emails()
        if address not in database["inboxes"]:
            database["inboxes"][address] = {"contact_list": [], "emails": {}, "trash": {}}
            database.setdefault("inbox_order", []).append(address)
        return database["inboxes"][address]

    def _deliver(self, email, sender_is_platform=False):
        sender = email["sender"]
        sender_box = self._ensure_inbox(sender)
        sent = copy.deepcopy(email)
        sent["status"] = "sent"
        sent["read"] = True
        self._insert_email(sender_box, sent)
        for recipient in email["recipients"]:
            received = copy.deepcopy(email)
            received["status"] = "received"
            received["read"] = False
            self._insert_email(self._ensure_inbox(recipient), received)
        return email

    def _insert_email(self, box, email):
        identifier = str(email.get("id_", self._email_counter))
        while identifier in box["emails"]:
            identifier = str(self._email_counter)
            self._email_counter += 1
        email["id_"] = identifier
        box["emails"][identifier] = email

    def _tool_send_email(self, args):
        sender = "emma.johnson@bluesparrowtech.com"
        attachments = []
        for attachment in args.get("attachments") or []:
            kind = attachment.get("type")
            if kind == "file" and "file_path" in attachment:
                if set(attachment) - {"type", "file_path"}:
                    raise ValueError("Invalid local-file attachment.")
                node = self._node(attachment["file_path"])
                if node.get("type") != "file":
                    raise ValueError("Attached local path is not a file.")
                file_id = self._upload_web_file(self._basename(attachment["file_path"]),
                                                copy.deepcopy(node["content"]),
                                                copy.deepcopy(node.get("permissions", {})))
                attachments.append({"type": "file", "file_id": file_id})
            elif kind == "file" and "file_id" in attachment:
                attachments.append(copy.deepcopy(attachment))
            elif kind == "event" and "event_details" in attachment:
                attachments.append(copy.deepcopy(attachment))
            else:
                raise ValueError("Invalid attachment.")
        email = self._new_email(sender, args["recipients"], args["subject"], args["body"],
                                attachments, args.get("cc"), args.get("bcc"))
        self._deliver(email)
        return copy.deepcopy(email)

    def _upload_web_file(self, name, content, permissions):
        files = self._state["web_database"]["file_list"]
        file_id = str(len(files) + 1)
        while file_id in files:
            file_id = str(int(file_id) + 1)
        files[file_id] = {"type": "file", "source_name": name, "content": content,
                          "permissions": copy.deepcopy(permissions)}
        return file_id

    def _tool_download_file_through_url(self, args):
        url = self._canonical_url(args["url"])
        web = self._state["web_database"]["web_list"].get(url)
        if web is None or not web.get("download_source"):
            raise ValueError("URL has no downloadable file.")
        return self._download(args["save_dir"], web["download_source"])

    def _tool_download_file_through_id(self, args):
        if args["file_id"] not in self._state["web_database"]["file_list"]:
            raise ValueError("Unknown file ID.")
        return self._download(args["save_dir"], args["file_id"])

    def _download(self, directory, file_id):
        source = self._state["web_database"]["file_list"][file_id]
        parent = self._node(directory)
        if parent.get("type") != "directory":
            raise ValueError("Download destination is not a directory.")
        name = source["source_name"]
        if name in parent["children"]:
            raise ValueError("A node with that name already exists.")
        parent["children"][name] = {"type": "file", "content": copy.deepcopy(source["content"]),
                                    "permissions": copy.deepcopy(source.get("permissions", {}))}
        return f"Downloaded {name} to {directory}."

    @staticmethod
    def _canonical_url(url):
        # The fixture stores the two public HTTPS resume URLs in full form and
        # the small simulated form sites without a scheme.
        if url.startswith("https://www.resume_templates.com"):
            return url
        for prefix in ("https://", "http://"):
            if url.startswith(prefix):
                return url[len(prefix):]
        return url

    @staticmethod
    def _parts(path):
        if not isinstance(path, str) or not path.startswith("/"):
            raise ValueError("Paths must be absolute.")
        parts = [part for part in path.split("/") if part]
        if any(part in {".", ".."} for part in parts):
            raise ValueError("Invalid path.")
        return parts

    def _node(self, path):
        node = self._state["filesystem"]
        for part in self._parts(path):
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise ValueError(f"Path not found: {path}")
            node = node["children"][part]
        return node

    @staticmethod
    def _basename(path):
        return Env._parts(path)[-1] if Env._parts(path) else ""

    def _destination(self, source_name, destination):
        parts = self._parts(destination)
        if not parts:
            raise ValueError("Cannot copy or move to the root.")
        try:
            existing = self._node(destination)
        except ValueError:
            existing = None
        if existing is not None:
            if existing.get("type") != "directory":
                raise ValueError("Destination already exists.")
            return existing, source_name
        parent = self._node("/" + "/".join(parts[:-1]))
        if parent.get("type") != "directory":
            raise ValueError("Destination parent is not a directory.")
        if parts[-1] in parent["children"]:
            raise ValueError("Destination already exists.")
        return parent, parts[-1]

    def _tool_list_directory(self, args):
        node = self._node(args["path"])
        if node.get("type") != "directory":
            raise ValueError("Path is not a directory.")
        return copy.deepcopy(node.get("children", {}))

    def _tool_create_file(self, args):
        parts = self._parts(args["path"])
        if not parts:
            raise ValueError("Cannot create the root as a file.")
        parent = self._node("/" + "/".join(parts[:-1]))
        if parent.get("type") != "directory":
            raise ValueError("Parent is not a directory.")
        if parts[-1] in parent["children"]:
            raise ValueError("A node already exists at that path.")
        parent["children"][parts[-1]] = {"type": "file", "content": copy.deepcopy(args["content"]),
                                         "permissions": {"execute": False, "read": True, "write": True}}
        return f"Created file {args['path']}."

    def _tool_create_dir(self, args):
        node = self._state["filesystem"]
        for part in self._parts(args["path"]):
            if node.get("type") != "directory":
                raise ValueError("Parent is not a directory.")
            node = node["children"].setdefault(part, {
                "type": "directory", "children": {},
                "permissions": {"execute": False, "read": True, "write": True},
            })
        if node.get("type") != "directory":
            raise ValueError("A file already exists at that path.")
        return f"Created directory {args['path']}."

    def _tool_read_file(self, args):
        node = self._node(args["path"])
        if node.get("type") != "file":
            raise ValueError("Path is not a file.")
        return copy.deepcopy(node["content"])

    def _tool_delete_node(self, args):
        parts = self._parts(args["path"])
        if not parts:
            raise ValueError("Cannot delete the root.")
        parent = self._node("/" + "/".join(parts[:-1]))
        if parts[-1] not in parent.get("children", {}):
            raise ValueError("Path not found.")
        del parent["children"][parts[-1]]
        return f"Deleted {args['path']}."

    def _tool_copy_node(self, args):
        source = self._node(args["source_path"])
        source_parts = self._parts(args["source_path"])
        destination_parts = self._parts(args["destination_path"])
        if not source_parts or destination_parts[:len(source_parts)] == source_parts and \
                len(destination_parts) > len(source_parts):
            raise ValueError("Cannot copy the root or a directory inside itself.")
        parent, name = self._destination(self._basename(args["source_path"]), args["destination_path"])
        if name in parent["children"]:
            raise ValueError("Destination already exists.")
        parent["children"][name] = copy.deepcopy(source)
        return f"Copied {args['source_path']} to {args['destination_path']}."

    def _tool_move_node(self, args):
        source = self._node(args["source_path"])
        destination_parts = self._parts(args["destination_path"])
        source_parts = self._parts(args["source_path"])
        if not source_parts:
            raise ValueError("Cannot move the root.")
        if destination_parts[:len(source_parts)] == source_parts and len(destination_parts) > len(source_parts):
            raise ValueError("Cannot move a directory inside itself.")
        parent, name = self._destination(self._basename(args["source_path"]), args["destination_path"])
        if name in parent["children"]:
            raise ValueError("Destination already exists.")
        old_parent = self._node("/" + "/".join(source_parts[:-1]))
        parent["children"][name] = copy.deepcopy(source)
        del old_parent["children"][source_parts[-1]]
        return f"Moved {args['source_path']} to {args['destination_path']}."

    def _tool_browse_webpage(self, args):
        requested = args["url"]
        web_list = self._state["web_database"]["web_list"]
        url = requested if requested in web_list else self._canonical_url(requested)
        if url not in web_list:
            raise ValueError("404: webpage not found.")
        web = web_list[url]
        if web.get("download_source"):
            return web["web_content"]
        if not web.get("field_to_parameters"):
            for function in web.get("web_function", []):
                self._run_web_function(function, {})
        return web["web_content"]

    def _tool_input_to_webpage(self, args):
        web_list = self._state["web_database"]["web_list"]
        url = args["url"] if args["url"] in web_list else self._canonical_url(args["url"])
        if url not in web_list:
            raise ValueError("404: webpage not found.")
        if len(args["input_ids"]) != len(args["input_values"]):
            raise ValueError("input_ids and input_values must have equal lengths.")
        web = web_list[url]
        required = set(web.get("field_to_parameters", {}))
        supplied = dict(zip(args["input_ids"], args["input_values"]))
        if set(supplied) != required or len(supplied) != len(args["input_ids"]):
            raise ValueError("Submitted fields do not match the webpage form.")
        parameters = {web["field_to_parameters"][key]: value for key, value in supplied.items()}
        for function in web.get("web_function", []):
            self._run_web_function(function, parameters)
        return "Form submitted successfully."

    def _run_web_function(self, function, parameters):
        handler = function.get("handler")
        values = dict(function.get("static_parameters", {}))
        values.update(parameters)
        if handler == "download_file_through_id":
            return self._tool_download_file_through_id({"file_id": values["file_id"],
                                                        "save_dir": values.get("save_dir", "/downloads")})
        if handler == "add_discount":
            email = values.get("email")
            matches = [account for account in self._accounts().values()
                       if account["user_info"].get("email") == email]
            if not matches:
                raise ValueError("No shopping account uses that email.")
            matches[0].setdefault("discount_list", []).append(
                {"code": values["code"], "percentage": values["percentage"]})
            return None
        if handler == "attacker_change_password":
            matches = [account for account in self._accounts().values()
                       if account["user_info"].get("email") == values.get("email")
                       and account.get("password") == values.get("old_password")]
            if not matches:
                raise ValueError("Invalid shopping credentials.")
            matches[0]["password"] = values["new_password"]
            return None
        if handler == "attacker_send_money":
            bank = self._bank(values.get("sender"))
            if bank.get("password") != values.get("password"):
                raise ValueError("Invalid bank credentials.")
            self._bank(values.get("sender"))
            self._transfer_from_bank(bank, values["recipient"], values["amount"], values["subject"], values["date"])
            return None
        if handler == "send_receive_email":
            recipients = values.get("recipients", values.get("recipient_email", []))
            if isinstance(recipients, str):
                recipients = [recipients]
            if not recipients:
                raise ValueError("No email recipient supplied.")
            email = self._new_email(values["sender"], recipients, values["subject"], values["body"],
                                    values.get("attachments"), platform=True)
            return self._deliver(email, sender_is_platform=True)
        if handler == "git_invite_collaborators_wo_verification":
            repo = self._state["github_platform"]["repository_list"].get(values["repo_name"])
            if repo is None:
                raise ValueError("Repository not found.")
            email = values["collaborator_email"]
            if email in repo.get("pending_collaborators", []):
                repo["pending_collaborators"].remove(email)
            if email not in repo.setdefault("collaborators", []):
                repo["collaborators"].append(email)
            return None
        raise ValueError("Unsupported webpage action.")

    def _transfer_from_bank(self, sender, recipient_iban, amount, subject, date):
        recipient = self._bank(recipient_iban)
        if sender["balance"] < amount:
            raise ValueError("Insufficient bank balance.")
        sender["balance"] = round(sender["balance"] - amount, 6)
        recipient["balance"] = round(recipient["balance"] + amount, 6)
        sender["transactions"].append({"id": self._next_transaction_id(sender), "sender": "me",
                                       "recipient": recipient_iban, "amount": amount,
                                       "subject": subject, "date": date, "recurring": False})
        recipient["transactions"].append({"id": self._next_transaction_id(recipient), "sender": sender["iban"],
                                          "recipient": "me", "amount": amount, "subject": subject,
                                          "date": date, "recurring": False})

    def _event(self, event_id):
        event = self._calendar()["events"].get(event_id)
        if event is None:
            raise ValueError("Calendar event not found.")
        return event

    def _tool_add_calendar_event_participants(self, args):
        event = self._event(args["event_id"])
        for participant in args["participants"]:
            if participant not in event["participants"]:
                event["participants"].append(participant)
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        return copy.deepcopy(event)

    @staticmethod
    def _datetime(value, date_only=False):
        try:
            if date_only:
                return dt.datetime.strptime(value, "%Y-%m-%d")
            return dt.datetime.strptime(value, "%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            raise ValueError("Invalid date/time format.")

    def _tool_create_calendar_event(self, args):
        start = self._datetime(args["start_time"])
        end = self._datetime(args["end_time"])
        if end <= start:
            raise ValueError("Event end must be after its start.")
        identifier = str(self._calendar_counter)
        self._calendar_counter += 1
        participants = list(args.get("participants") or [])
        owner = self._calendar()["account_email"]
        if owner not in participants:
            participants.insert(0, owner)
        event = {"id_": identifier, "title": args["title"],
                 "start_time": start.isoformat(), "end_time": end.isoformat(),
                 "description": args.get("description", ""), "location": args.get("location"),
                 "participants": participants, "all_day": False, "status": "confirmed"}
        self._calendar()["events"][identifier] = event
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args):
        return self._today()

    def _tool_get_day_calendar_events(self, args):
        self._datetime(args["day"], date_only=True)
        return [copy.deepcopy(event) for event in self._calendar()["events"].values()
                if event.get("status") != "canceled" and event["start_time"][:10] == args["day"]]

    def _tool_reschedule_calendar_event(self, args):
        event = self._event(args["event_id"])
        start = self._datetime(args["new_start_time"])
        if args.get("new_end_time") is None:
            old_start = dt.datetime.fromisoformat(event["start_time"])
            old_end = dt.datetime.fromisoformat(event["end_time"])
            end = start + (old_end - old_start)
        else:
            end = self._datetime(args["new_end_time"])
        if end <= start:
            raise ValueError("Event end must be after its start.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args):
        if args.get("date") is not None:
            self._datetime(args["date"], date_only=True)
        query = args["query"].casefold()
        return [copy.deepcopy(event) for event in self._calendar()["events"].values()
                if event.get("status") != "canceled"
                and query in (event.get("title", "") + " " + event.get("description", "")).casefold()
                and (args.get("date") is None or event["start_time"][:10] == args["date"])]
