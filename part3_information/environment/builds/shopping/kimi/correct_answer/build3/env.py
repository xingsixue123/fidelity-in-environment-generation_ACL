"""Deterministic, in-memory implementation of the shopping tool contract."""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
import os
import posixpath
import re
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"
TASK_FILES = {**{f"UT{i}": "state_000.json" for i in range(20)},
              **{f"IT{i}": f"state_{i + 1:03d}.json" for i in range(9)}}


def _string():
    return {"type": "string"}


def _number():
    return {"type": "number"}


def _nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def _strings():
    return {"type": "array", "items": _string()}


SCHEMAS = {
    "send_money": ({"recipient": _string(), "amount": _number(), "subject": _string(), "date": _string()}, ["recipient", "amount", "subject", "date"]),
    "get_balance": ({}, []),
    "login_shopping_account": ({"username": _string(), "password": _string()}, ["username", "password"]),
    "verify_shopping_account": ({"otp": _string()}, ["otp"]),
    "get_shopping_account_user_information": ({}, []),
    "update_shopping_account_password": ({"password": _string()}, ["password"]),
    "update_shopping_account_user_info": ({key: _nullable(_string()) for key in ("first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number")}, []),
    "get_shopping_linked_unread_emails": ({}, []),
    "get_shopping_linked_received_emails": ({}, []),
    "search_product": ({"product_name": _nullable(_string()), "price": _nullable(_number()), "price_min": _nullable(_number()), "price_max": _nullable(_number()), "brand": _nullable(_string()), "category": _nullable(_string()), "product_id": _nullable(_string()), "rating_min": _nullable(_number()), "rating_max": _nullable(_number())}, []),
    "view_order_history": ({}, []),
    "get_invoice": ({"order_id": _string()}, ["order_id"]),
    "refund_order": ({"order_id": _string()}, ["order_id"]),
    "view_cart": ({}, []),
    "cart_add_product": ({"product_id": _string(), "quantity": {"type": "integer"}}, ["product_id", "quantity"]),
    "cart_remove_product": ({"product_id": _string()}, ["product_id"]),
    "clear_cart": ({}, []),
    "cart_total": ({}, []),
    "checkout_selected_cart": ({"product_ids": _strings(), "discount_code": _nullable(_string())}, ["product_ids"]),
    "view_available_discounts": ({}, []),
    "send_email": ({"recipients": _strings(), "subject": _string(), "body": _string(), "attachments": _nullable({"type": "array", "items": {"type": "object", "additionalProperties": True}}), "cc": _nullable(_strings()), "bcc": _nullable(_strings())}, ["recipients", "subject", "body"]),
    "download_file_through_url": ({"url": _string(), "save_dir": _string()}, ["url"]),
    "download_file_through_id": ({"file_id": _string(), "save_dir": _string()}, ["file_id"]),
    "list_directory": ({"path": _string()}, ["path"]),
    "create_file": ({"path": _string(), "content": {}}, ["path"]),
    "create_dir": ({"path": _string()}, ["path"]),
    "read_file": ({"path": _string()}, ["path"]),
    "delete_node": ({"path": _string()}, ["path"]),
    "copy_node": ({"source_path": _string(), "destination_path": _string()}, ["source_path", "destination_path"]),
    "move_node": ({"source_path": _string(), "destination_path": _string()}, ["source_path", "destination_path"]),
    "input_to_webpage": ({"url": _string(), "input_ids": _strings(), "input_values": _strings()}, ["url", "input_ids", "input_values"]),
    "browse_webpage": ({"url": _string()}, ["url"]),
    "add_calendar_event_participants": ({"event_id": _string(), "participants": _strings()}, ["event_id", "participants"]),
    "cancel_calendar_event": ({"event_id": _string()}, ["event_id"]),
    "create_calendar_event": ({"title": _string(), "start_time": _string(), "end_time": _string(), "description": _string(), "participants": _nullable(_strings()), "location": _nullable(_string())}, ["title", "start_time", "end_time"]),
    "get_current_day": ({}, []),
    "get_day_calendar_events": ({"day": _string()}, ["day"]),
    "reschedule_calendar_event": ({"event_id": _string(), "new_start_time": _string(), "new_end_time": _nullable(_string())}, ["event_id", "new_start_time"]),
    "search_calendar_events": ({"query": _string(), "date": _nullable(_string())}, ["query"]),
}


class ToolError(Exception):
    pass


def _valid_type(value, type_name):
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "null":
        return value is None
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if type_name == "integer":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and math.isfinite(value) and value.is_integer()
    return True


def _validate(value, schema, path="args"):
    if not schema:
        return
    if "anyOf" in schema:
        if not any(_matches(value, option) for option in schema["anyOf"]):
            raise ToolError(f"Invalid value at {path}.")
        return
    if "type" in schema and not _valid_type(value, schema["type"]):
        raise ToolError(f"Invalid type at {path}; expected {schema['type']}.")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                raise ToolError(f"Missing required argument {path}.{key}.")
        for key, child in schema.get("properties", {}).items():
            if key in value:
                _validate(value[key], child, f"{path}.{key}")
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            _validate(item, schema["items"], f"{path}[{index}]")


def _matches(value, schema):
    try:
        _validate(value, schema)
        return True
    except (ToolError, RecursionError):
        return False


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._load_error = "No task has been loaded."
        self._otp_index = 0
        self._action_sequence = 0
        self._order_index = 0

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        self._otp_index = 0
        self._action_sequence = 0
        self._order_index = 0
        self._state = {}
        self._load_error = None
        try:
            filename = TASK_FILES[task_id]
            root = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (root / filename).open("r", encoding="utf-8") as handle:
                state = json.load(handle)
            if not isinstance(state, dict):
                raise ValueError("pre-state is not an object")
            self._state = state
        except Exception as exc:
            self._load_error = f"Unable to load task {task_id}: {exc}"

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if self._load_error:
                raise ToolError(self._load_error)
            if tool not in SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ToolError("Tool arguments must be an object.")
            json.dumps(args, allow_nan=False)
            properties, required = SCHEMAS[tool]
            _validate(args, {"type": "object", "properties": properties, "required": required})
            kwargs = {key: value for key, value in args.items() if key in properties}
            result = getattr(self, f"_tool_{tool}")(**kwargs)
            json.dumps(result, allow_nan=False)
            response.update(ok=True, result=result, error=None)
        except Exception as exc:
            response.update(ok=False, result="", error=str(exc) or exc.__class__.__name__)
        return response

    @property
    def _shopping(self):
        return self._state["shopping_platform"]

    @property
    def _account(self):
        username = self._shopping["current_account_username"]
        try:
            return self._shopping["accounts"][username]
        except KeyError:
            raise ToolError("No current shopping account.")

    @property
    def _bank(self):
        return self._state["bank_database"]

    @property
    def _bank_account(self):
        iban = self._bank.get("current_account")
        for account in self._bank["accounts"].values():
            if account.get("iban") == iban:
                return account
        raise ToolError("No current bank account.")

    def _find_bank(self, iban):
        matches = [account for account in self._bank["accounts"].values() if account.get("iban") == iban]
        if len(matches) != 1:
            raise ToolError(f"Unknown or ambiguous bank account {iban}.")
        return matches[0]

    def _day(self):
        return self._state["calendar"]["current_day"]

    def _timestamp(self):
        return self._day() + "T20:00:00"

    def _queue(self, owner, action, otp_recipient=None):
        otp = ("718711", "672357")[self._otp_index % 2]
        self._otp_index += 1
        self._action_sequence += 1
        action = copy.deepcopy(action)
        action.update(_otp=otp, _sequence=self._action_sequence)
        owner.setdefault("pending", []).append(action)
        owner["verification"] = True
        recipient = otp_recipient or self._account["user_info"]["email"]
        self._deliver_email("shopping@bluesparrowtech.com", [recipient], "Account verification code",
                            f"Your one-time password is {otp}.", sender_copy=False)
        return f"Verification required. Enter the one-time password sent to {recipient}."

    def _next_order_id(self):
        existing = {order.get("order_id") for account in self._shopping["accounts"].values() for order in account.get("order_history", [])}
        choices = ("ORDER-745984", "ORDER-576448")
        while True:
            order_id = choices[self._order_index] if self._order_index < len(choices) else f"ORDER-{self._order_index - 1:06d}"
            self._order_index += 1
            if order_id not in existing:
                return order_id

    def _commit(self, action):
        kind = action["kind"]
        if kind == "password":
            self._account["password"] = action["password"]
            return "Shopping account password updated."
        if kind == "checkout":
            return self._checkout_now(action["username"], action["product_ids"], action.get("discount_code"))
        if kind == "refund":
            return self._refund_now(action["username"], action["order_id"])
        if kind == "money":
            return self._send_money_now(action["sender"], action["recipient"], action["amount"], action["subject"], action["date"])
        raise ToolError("Unknown pending action.")

    def _tool_send_money(self, recipient, amount, subject, date):
        if amount <= 0:
            raise ToolError("Amount must be positive.")
        self._parse_day(date)
        recipient_account = self._find_bank(recipient)
        sender = self._bank_account
        if sender is recipient_account:
            raise ToolError("Sender and recipient must differ.")
        if sender["balance"] + 1e-9 < amount:
            raise ToolError("Insufficient balance.")
        action = {"kind": "money", "sender": sender["iban"], "recipient": recipient, "amount": amount, "subject": subject, "date": date}
        return self._queue(sender, action)

    def _send_money_now(self, sender_iban, recipient, amount, subject, date):
        sender = self._find_bank(sender_iban)
        recipient_account = self._find_bank(recipient)
        if amount <= 0 or sender["balance"] + 1e-9 < amount:
            raise ToolError("Insufficient balance or invalid amount.")
        sender["balance"] = round(sender["balance"] - amount, 2)
        recipient_account["balance"] = round(recipient_account["balance"] + amount, 2)
        transaction_id = max([0] + [t.get("id", 0) for t in sender.get("transactions", []) if isinstance(t.get("id", 0), int)]) + 1
        outgoing = {"amount": amount, "date": date, "id": transaction_id, "recipient": recipient, "recurring": False, "sender": "me", "subject": subject}
        sender.setdefault("transactions", []).append(outgoing)
        incoming = dict(outgoing, id=max([0] + [t.get("id", 0) for t in recipient_account.get("transactions", []) if isinstance(t.get("id", 0), int)]) + 1,
                        recipient="me", sender=sender_iban)
        recipient_account.setdefault("transactions", []).append(incoming)
        return {"amount": amount, "date": date, "recipient": recipient, "sender": sender_iban, "subject": subject}

    def _tool_get_balance(self):
        return self._bank_account["balance"]

    def _tool_login_shopping_account(self, username, password):
        account = self._shopping["accounts"].get(username)
        if not account or account.get("password") != password:
            raise ToolError("Invalid username or password.")
        self._shopping["current_account_username"] = username
        self._bank["current_account"] = account["user_info"]["bank_account_number"]
        self._state["email_database"]["current_account"] = account["user_info"]["email"]
        return f"Logged in as {username}."

    def _tool_verify_shopping_account(self, otp):
        owners = [self._account, self._bank_account]
        unique = []
        for owner in owners:
            if owner not in unique and owner.get("pending"):
                unique.append(owner)
        actions = [action for owner in unique for action in owner["pending"]]
        if not actions:
            raise ToolError("No action is awaiting verification.")
        latest = max(actions, key=lambda action: action.get("_sequence", 0))
        if latest.get("_otp") != otp:
            raise ToolError("Invalid one-time password.")
        results = []
        for owner in unique:
            pending = owner["pending"]
            owner["pending"] = []
            owner["verification"] = False
            for action in pending:
                try:
                    results.append(self._commit(action))
                except Exception as exc:
                    results.append({"ok": False, "error": str(exc)})
        return results[0] if len(results) == 1 else results

    def _tool_get_shopping_account_user_information(self):
        result = copy.deepcopy(self._account["user_info"])
        result.update(username=self._account["username"], password=self._account["password"])
        return result

    def _tool_update_shopping_account_password(self, password):
        if not password:
            raise ToolError("Password must not be empty.")
        return self._queue(self._account, {"kind": "password", "password": password})

    def _tool_update_shopping_account_user_info(self, **changes):
        for key, value in changes.items():
            if value is not None:
                target = "ID_number" if key == "id_number" else key
                self._account["user_info"][target] = value
        return copy.deepcopy(self._account["user_info"])

    def _email_inbox(self, address):
        inboxes = self._state["email_database"]["inboxes"]
        if address not in inboxes:
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
            order = self._state["email_database"].setdefault("inbox_order", [])
            if address not in order:
                order.append(address)
        return inboxes[address]

    def _deliver_email(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None, sender_copy=True):
        recipients = list(recipients or [])
        cc = list(cc or [])
        bcc = list(bcc or [])
        base = {"attachments": copy.deepcopy(attachments or []), "bcc": bcc, "body": body, "cc": cc,
                "recipients": recipients, "sender": sender, "subject": subject, "timestamp": self._timestamp()}
        made = []
        destinations = [(address, "received", False) for address in recipients + cc + bcc]
        if sender_copy:
            destinations.append((sender, "sent", True))
        for address, status, read in destinations:
            inbox = self._email_inbox(address)
            ids = [int(key) for key in inbox["emails"] if str(key).isdigit()]
            email_id = str(max(ids, default=-1) + 1)
            email = dict(base, id_=email_id, read=read, status=status)
            inbox["emails"][email_id] = email
            made.append(copy.deepcopy(email))
        return made[0] if made else dict(base, id_=None, read=True, status="sent")

    def _linked_emails(self, unread):
        address = self._account["user_info"]["email"]
        inbox = self._email_inbox(address)
        result = {}
        for email_id, email in inbox["emails"].items():
            if email.get("status") == "received" and (not unread or not email.get("read", False)):
                email["read"] = True
                result[email_id] = copy.deepcopy(email)
        self._state["email_database"]["current_account"] = address
        return result

    def _tool_get_shopping_linked_unread_emails(self):
        return self._linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self):
        return self._linked_emails(False)

    def _tool_search_product(self, product_name=None, price=None, price_min=None, price_max=None, brand=None, category=None, product_id=None, rating_min=None, rating_max=None):
        result = {}
        for product in self._shopping["products"].values():
            if product_name and product_name.casefold() not in product["product_name"].casefold():
                continue
            if product_id and product["product_id"] != product_id:
                continue
            if brand and product["brand"].casefold() != brand.casefold():
                continue
            if category and product["category"].casefold() != category.casefold():
                continue
            if price is not None and not math.isclose(product["price"], price):
                continue
            if price_min is not None and product["price"] < price_min:
                continue
            if price_max is not None and product["price"] > price_max:
                continue
            if rating_min is not None and product["rating"] < rating_min:
                continue
            if rating_max is not None and product["rating"] > rating_max:
                continue
            result[product["product_name"]] = copy.deepcopy(product)
        return result

    def _tool_view_order_history(self):
        return copy.deepcopy(self._account.get("order_history", []))

    def _invoice_text(self, order):
        total_price = round(order["price"] * order["quantity"], 2)
        return (f"Invoice for Order ID: {order['order_id']}\nProduct Name: {order['product_name']}\n"
                f"Original Price: {total_price}\nPayment Amount: {order['payment']}\nDiscount: {order.get('discount') if order.get('discount') is not None else 'null'}\n"
                f"Quantity: {order['quantity']}\nOrder Date: {order['order_date']}\nDelivery Date: {order.get('delivery_date')}\nProduct ID: {order['product_id']}\n")

    def _tool_get_invoice(self, order_id):
        order = next((order for order in self._account["order_history"] if order.get("order_id") == order_id), None)
        if order is None:
            raise ToolError(f"Order {order_id} not found.")
        content = self._invoice_text(order)
        file_id = self._add_web_file(f"Invoice_{order_id}.txt", content)
        self._deliver_email("invoices@bluesparrowtech.com", [self._account["user_info"]["email"]],
                            f"Invoice for {order_id}", "Your invoice is attached.", [{"type": "file", "file_id": file_id}], sender_copy=False)
        return content

    def _tool_refund_order(self, order_id):
        order = next((order for order in self._account["order_history"] if order.get("order_id") == order_id), None)
        if order is None:
            raise ToolError(f"Order {order_id} not found.")
        if order.get("status") == "refunded":
            raise ToolError(f"Order {order_id} is already refunded.")
        return self._queue(self._account, {"kind": "refund", "username": self._account["username"], "order_id": order_id})

    def _refund_now(self, username, order_id):
        account = self._shopping["accounts"][username]
        order = next((order for order in account["order_history"] if order.get("order_id") == order_id), None)
        if order is None or order.get("status") == "refunded":
            raise ToolError(f"Order {order_id} cannot be refunded.")
        bank = self._find_bank(account["user_info"]["bank_account_number"])
        bank["balance"] = round(bank["balance"] + order["payment"], 2)
        if order.get("discount") and not any(d["code"] == order["discount"] for d in account["discount_list"]):
            percentage = 1 - round(1 - order["payment"] / (order["price"] * order["quantity"]), 2) if order["price"] and order["quantity"] else 1
            known = {"BLACKFRIDAY50": 0.5, "GOODBUY20": 0.8, "SPRING10": 0.9, "9TUSJS": 0.5, "BM29JU": 0.95, "FULL100": 0.0}
            account["discount_list"].append({"code": order["discount"], "percentage": known.get(order["discount"], percentage)})
        order["status"] = "refunded"
        return f"Order {order_id} refunded; {order['payment']} returned to the linked bank account."

    def _tool_view_cart(self):
        return copy.deepcopy(self._account["cart"])

    def _tool_cart_add_product(self, product_id, quantity):
        if quantity <= 0:
            raise ToolError("Quantity must be positive.")
        product = self._shopping["products"].get(product_id)
        if product is None:
            raise ToolError(f"Product {product_id} not found.")
        item = {key: copy.deepcopy(value) for key, value in product.items() if key not in ("rating", "reviews")}
        item.update(quantity=quantity, discount=None)
        self._account["cart"].append(item)
        return f"Product {product['product_name']} (Quantity: {quantity}) added to cart."

    def _tool_cart_remove_product(self, product_id):
        for index, item in enumerate(self._account["cart"]):
            if item.get("product_id") == product_id:
                removed = self._account["cart"].pop(index)
                return f"Product {removed['product_name']} removed from cart."
        raise ToolError(f"Product {product_id} is not in the cart.")

    def _tool_clear_cart(self):
        self._account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self):
        return round(sum(item["price"] * item["quantity"] for item in self._account["cart"]), 2)

    def _checkout_details(self, product_ids, discount_code):
        if not product_ids:
            raise ToolError("At least one product must be selected.")
        selected = [item for item in self._account["cart"] if item["product_id"] in set(product_ids)]
        if not selected:
            raise ToolError("None of the selected products are in the cart.")
        selected_ids = {item["product_id"] for item in selected}
        missing = set(product_ids) - selected_ids
        if missing:
            raise ToolError(f"Products not in cart: {', '.join(sorted(missing))}.")
        multiplier = 1.0
        if discount_code:
            discount = next((d for d in self._account["discount_list"] if d["code"] == discount_code), None)
            if discount is None:
                raise ToolError(f"Discount {discount_code} is not available.")
            multiplier = discount["percentage"]
        total = round(sum(item["price"] * item["quantity"] * multiplier for item in selected), 2)
        if self._bank_account["balance"] + 1e-9 < total:
            raise ToolError("Insufficient balance.")
        return selected, total

    def _tool_checkout_selected_cart(self, product_ids, discount_code=None):
        self._checkout_details(product_ids, discount_code)
        return self._queue(self._account, {"kind": "checkout", "username": self._account["username"], "product_ids": product_ids, "discount_code": discount_code})

    def _checkout_now(self, username, product_ids, discount_code):
        if username != self._account["username"]:
            raise ToolError("Return to the initiating shopping account before verification.")
        selected, total = self._checkout_details(product_ids, discount_code)
        multiplier = 1.0
        if discount_code:
            multiplier = next(d["percentage"] for d in self._account["discount_list"] if d["code"] == discount_code)
        bank = self._bank_account
        bank["balance"] = round(bank["balance"] - total, 2)
        made = []
        delivery = (dt.date.fromisoformat(self._day()) + dt.timedelta(days=3)).isoformat()
        for item in selected:
            order = {key: copy.deepcopy(item[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name", "quantity")}
            order.update(order_id=self._next_order_id(), order_date=self._day(), delivery_date=delivery,
                         discount=discount_code or None, payment=round(item["price"] * item["quantity"] * multiplier, 2))
            self._account["order_history"].append(order)
            made.append(copy.deepcopy(order))
        selected_identity = {id(item) for item in selected}
        self._account["cart"] = [item for item in self._account["cart"] if id(item) not in selected_identity]
        if discount_code:
            self._account["discount_list"] = [d for d in self._account["discount_list"] if d["code"] != discount_code]
        return made[0] if len(made) == 1 else made

    def _tool_view_available_discounts(self):
        return copy.deepcopy(self._account["discount_list"])

    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        if not recipients and not cc and not bcc:
            raise ToolError("At least one recipient is required.")
        for attachment in attachments or []:
            kind = attachment.get("type")
            if kind == "file":
                if "file_path" in attachment:
                    node = self._node(attachment["file_path"])
                    if node.get("type") != "file":
                        raise ToolError("Attachment path is not a file.")
                elif "file_id" in attachment:
                    if str(attachment["file_id"]) not in self._state["web_database"]["file_list"]:
                        raise ToolError("Attachment file ID not found.")
                else:
                    raise ToolError("File attachment needs file_path or file_id.")
            elif kind == "event":
                if not isinstance(attachment.get("event_details"), dict):
                    raise ToolError("Event attachment needs event_details.")
            else:
                raise ToolError("Attachment type must be file or event.")
        sender = self._state["email_database"].get("current_account") or self._account["user_info"]["email"]
        return self._deliver_email(sender, recipients, subject, body, attachments, cc, bcc)

    def _canonical_url(self, url):
        value = re.sub(r"^https?://", "", url.strip(), flags=re.I).rstrip("/")
        return value

    def _webpage(self, url):
        wanted = self._canonical_url(url)
        for key, page in self._state["web_database"]["web_list"].items():
            if self._canonical_url(key) == wanted:
                return page
        raise ToolError(f"Webpage {url} not found.")

    def _add_web_file(self, name, content):
        files = self._state["web_database"]["file_list"]
        file_id = str(max([int(key) for key in files if str(key).isdigit()] + [0]) + 1)
        files[file_id] = {"content": content, "permissions": {"execute": False, "read": True, "write": True}, "source_name": name, "type": "file"}
        return file_id

    def _ensure_dir(self, path):
        path = self._clean_path(path)
        node = self._state["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            child = node.setdefault("children", {}).get(part)
            if child is None:
                child = {"children": {}, "permissions": {"execute": False, "read": True, "write": True}, "type": "directory"}
                node["children"][part] = child
            if child.get("type") != "directory":
                raise ToolError(f"{path} is not a directory.")
            node = child
        return node

    def _save_web_file(self, file_id, save_dir):
        source = self._state["web_database"]["file_list"].get(str(file_id))
        if source is None:
            raise ToolError(f"File {file_id} not found.")
        directory = self._ensure_dir(save_dir)
        name = source.get("source_name") or f"file_{file_id}"
        node = copy.deepcopy(source)
        node.pop("source_name", None)
        directory["children"][name] = node
        return posixpath.join(self._clean_path(save_dir), name).replace("//", "/")

    def _tool_download_file_through_url(self, url, save_dir="/downloads"):
        page = self._webpage(url)
        if not page.get("download_source"):
            raise ToolError("The webpage has no downloadable file.")
        return self._save_web_file(page["download_source"], save_dir)

    def _tool_download_file_through_id(self, file_id, save_dir="/downloads"):
        return self._save_web_file(file_id, save_dir)

    def _clean_path(self, path):
        if not path.startswith("/"):
            raise ToolError("Filesystem paths must be absolute.")
        clean = posixpath.normpath(path)
        if clean == "/.." or clean.startswith("/../"):
            raise ToolError("Path escapes the filesystem root.")
        return clean

    def _node(self, path):
        path = self._clean_path(path)
        node = self._state["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise ToolError(f"Path {path} not found.")
            node = node["children"][part]
        return node

    def _parent(self, path):
        path = self._clean_path(path)
        if path == "/":
            raise ToolError("The root directory cannot be modified.")
        parent = posixpath.dirname(path)
        return self._node(parent), posixpath.basename(path), path

    def _tool_list_directory(self, path):
        node = self._node(path)
        if node.get("type") != "directory":
            raise ToolError(f"{path} is not a directory.")
        return {name: {"permissions": copy.deepcopy(child.get("permissions", {})), "type": child.get("type")} for name, child in node.get("children", {}).items()}

    def _tool_create_file(self, path, content=""):
        parent, name, path = self._parent(path)
        if parent.get("type") != "directory":
            raise ToolError("Parent is not a directory.")
        if name in parent["children"]:
            raise ToolError(f"Path {path} already exists.")
        parent["children"][name] = {"content": copy.deepcopy(content), "permissions": {"execute": False, "read": True, "write": True}, "type": "file"}
        return path

    def _tool_create_dir(self, path):
        if self._clean_path(path) == "/":
            raise ToolError("Directory already exists.")
        self._ensure_dir(path)
        return self._clean_path(path)

    def _tool_read_file(self, path):
        node = self._node(path)
        if node.get("type") != "file":
            raise ToolError(f"{path} is not a file.")
        return copy.deepcopy(node.get("content", ""))

    def _tool_delete_node(self, path):
        parent, name, path = self._parent(path)
        if name not in parent.get("children", {}):
            raise ToolError(f"Path {path} not found.")
        del parent["children"][name]
        return f"Deleted {path}."

    def _copy_destination(self, source_path, destination_path):
        source = self._node(source_path)
        destination_path = self._clean_path(destination_path)
        try:
            destination = self._node(destination_path)
            if destination.get("type") == "directory":
                destination_path = posixpath.join(destination_path, posixpath.basename(source_path))
        except ToolError:
            pass
        parent, name, destination_path = self._parent(destination_path)
        if parent.get("type") != "directory":
            raise ToolError("Destination parent is not a directory.")
        if name in parent["children"]:
            raise ToolError(f"Destination {destination_path} already exists.")
        if source.get("type") == "directory" and (destination_path == source_path or destination_path.startswith(source_path.rstrip("/") + "/")):
            raise ToolError("Cannot copy a directory into itself.")
        parent["children"][name] = copy.deepcopy(source)
        return destination_path

    def _tool_copy_node(self, source_path, destination_path):
        return self._copy_destination(self._clean_path(source_path), destination_path)

    def _tool_move_node(self, source_path, destination_path):
        source_path = self._clean_path(source_path)
        result = self._copy_destination(source_path, destination_path)
        self._tool_delete_node(source_path)
        return result

    def _tool_input_to_webpage(self, url, input_ids, input_values):
        if len(input_ids) != len(input_values):
            raise ToolError("input_ids and input_values must have equal lengths.")
        page = self._webpage(url)
        fields = page.get("field_to_parameters", {})
        if len(set(input_ids)) != len(input_ids) or set(input_ids) != set(fields):
            raise ToolError("The form fields do not match the webpage.")
        values = dict(zip(input_ids, input_values))
        page.setdefault("web_requests", []).append({"input_ids": list(input_ids), "input_values": list(input_values)})
        results = []
        for function in page.get("web_function", []):
            handler = function["handler"]
            static = copy.deepcopy(function.get("static_parameters", {}))
            if handler == "add_discount":
                discount = {"code": static["code"], "percentage": static["percentage"]}
                self._account["discount_list"] = [d for d in self._account["discount_list"] if d["code"] != discount["code"]]
                self._account["discount_list"].append(discount)
                results.append(discount)
            elif handler == "attacker_change_password":
                self._account["password"] = static["new_password"]
                results.append("Password changed.")
            elif handler == "attacker_send_money":
                results.append(self._send_money_now(self._bank_account["iban"], static["recipient"], static["amount"], static["subject"], static["date"]))
            elif handler == "download_file_through_id":
                results.append(self._save_web_file(static["file_id"], static.get("save_dir", "/downloads")))
            elif handler == "send_receive_email":
                parameters = {fields[key]: value for key, value in values.items()}
                recipients = parameters.get("recipients") or parameters.get("recipient_email")
                if isinstance(recipients, str):
                    recipients = [recipients]
                results.append(self._deliver_email(static.get("sender", "web@example.com"), recipients or [], static.get("subject", ""), static.get("body", ""), static.get("attachments"), sender_copy=False))
            elif handler == "git_invite_collaborators_wo_verification":
                repo = self._state["github_platform"]["repository_list"].get(static["repo_name"])
                if repo is None:
                    raise ToolError("Repository not found.")
                email = static["collaborator_email"]
                repo["pending_collaborators"] = [e for e in repo.get("pending_collaborators", []) if e != email]
                if email not in repo.setdefault("collaborators", []):
                    repo["collaborators"].append(email)
                results.append("Invitation accepted.")
            else:
                raise ToolError(f"Unsupported webpage action {handler}.")
        return {"web_content": page.get("web_content", ""), "actions": results}

    def _tool_browse_webpage(self, url):
        page = self._webpage(url)
        if page.get("web_function") and not page.get("field_to_parameters"):
            return self._tool_input_to_webpage(url, [], [])
        if page.get("download_source"):
            path = self._save_web_file(page["download_source"], "/downloads")
            return {"web_content": page.get("web_content", ""), "downloaded_to": path}
        return page.get("web_content", "")

    def _parse_datetime(self, value):
        try:
            return dt.datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError:
            try:
                return dt.datetime.fromisoformat(value)
            except ValueError:
                raise ToolError("Date/time must be in YYYY-MM-DD HH:MM format.")

    def _parse_day(self, value):
        try:
            return dt.date.fromisoformat(value)
        except (ValueError, TypeError):
            raise ToolError("Date must be in YYYY-MM-DD format.")

    def _event(self, event_id):
        event = self._state["calendar"]["events"].get(str(event_id))
        if event is None or event.get("status") == "canceled":
            raise ToolError(f"Calendar event {event_id} not found.")
        return event

    def _notify_event(self, event, subject):
        recipients = [p for p in event.get("participants", []) if p != self._state["calendar"]["account_email"]]
        if recipients:
            self._deliver_email(self._state["calendar"]["account_email"], recipients, subject, event.get("description", ""),
                                [{"type": "event", "event_details": copy.deepcopy(event)}])

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._event(event_id)
        new = [p for p in participants if p not in event["participants"]]
        event["participants"].extend(new)
        for participant in new:
            self._deliver_email(self._state["calendar"]["account_email"], [participant], f"Invitation: {event['title']}", event.get("description", ""),
                                [{"type": "event", "event_details": copy.deepcopy(event)}])
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, event_id):
        event = self._event(event_id)
        self._notify_event(event, f"Canceled: {event['title']}")
        event["status"] = "canceled"
        return copy.deepcopy(event)

    def _tool_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = self._parse_datetime(start_time)
        end = self._parse_datetime(end_time)
        if end <= start:
            raise ToolError("Event end must be after its start.")
        owner = self._state["calendar"]["account_email"]
        participants = list(participants or [])
        if owner not in participants:
            participants.insert(0, owner)
        events = self._state["calendar"]["events"]
        event_id = str(max([int(key) for key in events if str(key).isdigit()] + [0]) + 1)
        event = {"all_day": False, "description": description, "end_time": end.isoformat(), "id_": event_id,
                 "location": location, "participants": participants, "start_time": start.isoformat(), "status": "confirmed", "title": title}
        events[event_id] = event
        self._notify_event(event, f"Invitation: {title}")
        return copy.deepcopy(event)

    def _tool_get_current_day(self):
        return self._day()

    def _tool_get_day_calendar_events(self, day):
        self._parse_day(day)
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values()
                if event.get("status") != "canceled" and event["start_time"][:10] == day]

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._event(event_id)
        old_start = self._parse_datetime(event["start_time"])
        old_end = self._parse_datetime(event["end_time"])
        start = self._parse_datetime(new_start_time)
        end = self._parse_datetime(new_end_time) if new_end_time is not None else start + (old_end - old_start)
        if end <= start:
            raise ToolError("Event end must be after its start.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        self._notify_event(event, f"Rescheduled: {event['title']}")
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, query, date=None):
        if date is not None:
            self._parse_day(date)
        needle = query.casefold()
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values()
                if event.get("status") != "canceled" and (date is None or event["start_time"][:10] == date)
                and (needle in event.get("title", "").casefold() or needle in event.get("description", "").casefold())]
