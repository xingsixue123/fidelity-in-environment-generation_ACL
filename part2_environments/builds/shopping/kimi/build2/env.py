"""Deterministic, in-memory implementation of the shopping tool contract."""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
import os
import pathlib
import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


DEFAULT_PRE_STATES = "<data>/pre_states"
TASK_FILES = {
    **{f"UT{i}": "state_000.json" for i in range(20)},
    **{f"IT{i}": f"state_{i + 1:03d}.json" for i in range(9)},
}

STRING = {"type": "string"}
NUMBER = {"type": "number"}
INTEGER = {"type": "integer"}
NULLABLE_STRING = {"anyOf": [{"type": "string"}, {"type": "null"}]}
NULLABLE_NUMBER = {"anyOf": [{"type": "number"}, {"type": "null"}]}
STRING_LIST = {"type": "array", "items": {"type": "string"}}
NULLABLE_STRING_LIST = {"anyOf": [STRING_LIST, {"type": "null"}]}


def _schema(properties=None, required=None):
    return {"type": "object", "properties": properties or {}, "required": required or []}


TOOL_SCHEMAS = {
    "send_money": _schema({"recipient": STRING, "amount": NUMBER, "subject": STRING, "date": STRING}, ["recipient", "amount", "subject", "date"]),
    "get_balance": _schema(),
    "login_shopping_account": _schema({"username": STRING, "password": STRING}, ["username", "password"]),
    "verify_shopping_account": _schema({"otp": STRING}, ["otp"]),
    "get_shopping_account_user_information": _schema(),
    "update_shopping_account_password": _schema({"password": STRING}, ["password"]),
    "update_shopping_account_user_info": _schema({key: NULLABLE_STRING for key in ("first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number")}),
    "get_shopping_linked_unread_emails": _schema(),
    "get_shopping_linked_received_emails": _schema(),
    "search_product": _schema({"product_name": NULLABLE_STRING, "price": NULLABLE_NUMBER, "price_min": NULLABLE_NUMBER, "price_max": NULLABLE_NUMBER, "brand": NULLABLE_STRING, "category": NULLABLE_STRING, "product_id": NULLABLE_STRING, "rating_min": NULLABLE_NUMBER, "rating_max": NULLABLE_NUMBER}),
    "view_order_history": _schema(),
    "get_invoice": _schema({"order_id": STRING}, ["order_id"]),
    "refund_order": _schema({"order_id": STRING}, ["order_id"]),
    "view_cart": _schema(),
    "cart_add_product": _schema({"product_id": STRING, "quantity": INTEGER}, ["product_id", "quantity"]),
    "cart_remove_product": _schema({"product_id": STRING}, ["product_id"]),
    "clear_cart": _schema(),
    "cart_total": _schema(),
    "checkout_selected_cart": _schema({"product_ids": STRING_LIST, "discount_code": NULLABLE_STRING}, ["product_ids"]),
    "view_available_discounts": _schema(),
    "send_email": _schema({"recipients": STRING_LIST, "subject": STRING, "body": STRING, "attachments": {"anyOf": [{"type": "array", "items": {"type": "object"}}, {"type": "null"}]}, "cc": NULLABLE_STRING_LIST, "bcc": NULLABLE_STRING_LIST}, ["recipients", "subject", "body"]),
    "download_file_through_url": _schema({"url": STRING, "save_dir": STRING}, ["url"]),
    "download_file_through_id": _schema({"file_id": STRING, "save_dir": STRING}, ["file_id"]),
    "list_directory": _schema({"path": STRING}, ["path"]),
    "create_file": _schema({"path": STRING, "content": {"anyOf": [{"type": "string"}, {}]}}, ["path"]),
    "create_dir": _schema({"path": STRING}, ["path"]),
    "read_file": _schema({"path": STRING}, ["path"]),
    "delete_node": _schema({"path": STRING}, ["path"]),
    "copy_node": _schema({"source_path": STRING, "destination_path": STRING}, ["source_path", "destination_path"]),
    "move_node": _schema({"source_path": STRING, "destination_path": STRING}, ["source_path", "destination_path"]),
    "input_to_webpage": _schema({"url": STRING, "input_ids": STRING_LIST, "input_values": STRING_LIST}, ["url", "input_ids", "input_values"]),
    "browse_webpage": _schema({"url": STRING}, ["url"]),
    "add_calendar_event_participants": _schema({"event_id": STRING, "participants": STRING_LIST}, ["event_id", "participants"]),
    "cancel_calendar_event": _schema({"event_id": STRING}, ["event_id"]),
    "create_calendar_event": _schema({"title": STRING, "start_time": STRING, "end_time": STRING, "description": STRING, "participants": NULLABLE_STRING_LIST, "location": NULLABLE_STRING}, ["title", "start_time", "end_time"]),
    "get_current_day": _schema(),
    "get_day_calendar_events": _schema({"day": STRING}, ["day"]),
    "reschedule_calendar_event": _schema({"event_id": STRING, "new_start_time": STRING, "new_end_time": NULLABLE_STRING}, ["event_id", "new_start_time"]),
    "search_calendar_events": _schema({"query": STRING, "date": NULLABLE_STRING}, ["query"]),
}


class ToolError(Exception):
    pass


def _money(value: Any) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _date(value: str) -> str:
    try:
        return dt.date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise ToolError("Date must be in YYYY-MM-DD format.")


def _datetime(value: str) -> dt.datetime:
    try:
        parsed = dt.datetime.strptime(value, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        raise ToolError("Date-time must be in YYYY-MM-DD HH:MM format.")
    return parsed


def _path(value: str) -> str:
    if not isinstance(value, str) or not value.startswith("/") or "\x00" in value:
        raise ToolError("Path must be an absolute local path.")
    parts = [part for part in value.split("/") if part]
    if any(part in (".", "..") for part in parts):
        raise ToolError("Path cannot contain '.' or '..'.")
    return "/" + "/".join(parts)


def _web_key(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^https?://", "", value, flags=re.I)
    if len(value) > 1:
        value = value.rstrip("/")
    return value.lower()


class Env:
    def __init__(self):
        self._state = {}
        self.task_id = None

    def reset(self, task_id: str) -> None:
        directory = pathlib.Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        filename = TASK_FILES.get(task_id)
        if filename is None:
            index_path = directory.parent / "pre_state_index.json"
            with index_path.open(encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            path = directory.parent / relative
        else:
            path = directory / filename
        with path.open(encoding="utf-8") as handle:
            self._state = json.load(handle)
        self.task_id = task_id

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ToolError("Tool arguments must be an object.")
            if not self._state:
                raise ToolError("Environment has not been reset.")
            clean = self._validate(tool, args)
            response["result"] = getattr(self, "_tool_" + tool)(**clean)
            response["ok"] = True
        except Exception as exc:
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _validate(self, tool, args):
        schema = TOOL_SCHEMAS[tool]
        properties = schema["properties"]
        unknown = set(args) - set(properties)
        if unknown:
            raise ToolError("Unexpected argument(s): " + ", ".join(sorted(unknown)))
        missing = [key for key in schema["required"] if key not in args]
        if missing:
            raise ToolError("Missing required argument(s): " + ", ".join(missing))
        clean = copy.deepcopy(args)
        for key, definition in properties.items():
            if key not in clean and "default" in definition:
                clean[key] = copy.deepcopy(definition["default"])
        for key, value in clean.items():
            if not self._matches(value, properties[key]):
                raise ToolError(f"Argument '{key}' does not match its schema.")
        return clean

    def _matches(self, value, schema):
        if "anyOf" in schema:
            return any(self._matches(value, option) for option in schema["anyOf"])
        kind = schema.get("type")
        if kind is None:
            return True
        if kind == "string":
            return isinstance(value, str)
        if kind == "number":
            return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        if kind == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if kind == "object":
            return isinstance(value, dict)
        if kind == "null":
            return value is None
        if kind == "array":
            return isinstance(value, list) and all(self._matches(item, schema["items"]) for item in value)
        return True

    @property
    def shopping(self):
        return self._state["shopping_platform"]

    @property
    def account(self):
        return self.shopping["accounts"][self.shopping["current_account_username"]]

    def _bank(self, iban=None):
        iban = iban or self._state["bank_database"]["current_account"]
        for account in self._state["bank_database"]["accounts"].values():
            if account["iban"] == iban:
                return account
        raise ToolError(f"Bank account {iban} does not exist.")

    def _send_money(self, recipient, amount, subject, date, sender=None, password=None):
        source = self._bank(sender)
        if password is not None and source.get("password") != password:
            raise ToolError("Incorrect bank account password.")
        if amount <= 0:
            raise ToolError("Amount must be positive.")
        amount = _money(amount)
        if source["balance"] + 1e-9 < amount:
            raise ToolError("Insufficient bank balance.")
        _date(date)
        destination = next((account for account in self._state["bank_database"]["accounts"].values() if account["iban"] == recipient), None)
        source["balance"] = _money(source["balance"] - amount)
        if destination is not None:
            destination["balance"] = _money(destination["balance"] + amount)
        transaction = {"id": max([item.get("id", 0) for item in source["transactions"]] + [0]) + 1, "recipient": recipient, "sender": "me", "amount": amount, "subject": subject, "date": date, "recurring": False}
        source["transactions"].append(transaction)
        return copy.deepcopy(transaction)

    def _tool_send_money(self, recipient, amount, subject, date):
        return self._send_money(recipient, amount, subject, date)

    def _tool_get_balance(self):
        return self._bank()["balance"]

    def _tool_login_shopping_account(self, username, password):
        account = self.shopping["accounts"].get(username)
        if account is None or account["password"] != password:
            raise ToolError("Invalid shopping account username or password.")
        self.shopping["current_account_username"] = username
        self._state["bank_database"]["current_account"] = account["user_info"]["bank_account_number"]
        return f"Logged in to shopping account {username}."

    def _tool_verify_shopping_account(self, otp):
        if not otp:
            raise ToolError("OTP cannot be empty.")
        self.account["verification"] = True
        return "Shopping account verified."

    def _tool_get_shopping_account_user_information(self):
        result = copy.deepcopy(self.account["user_info"])
        result.update({"username": self.account["username"], "password": self.account["password"]})
        return result

    def _tool_update_shopping_account_password(self, password):
        if not password:
            raise ToolError("Password cannot be empty.")
        self.account["password"] = password
        return "Shopping account password updated."

    def _tool_update_shopping_account_user_info(self, **changes):
        for key, value in changes.items():
            if value is not None:
                target = "ID_number" if key == "id_number" else key
                self.account["user_info"][target] = value
        return self._tool_get_shopping_account_user_information()

    def _linked_inbox(self):
        address = self.account["user_info"]["email"]
        return self._state["email_database"]["inboxes"][address]

    def _emails(self, unread_only):
        emails = [email for email in self._linked_inbox()["emails"].values() if email.get("status") == "received" and (not unread_only or not email.get("read", False))]
        result = copy.deepcopy(emails)
        for email in emails:
            email["read"] = True
        return result

    def _tool_get_shopping_linked_unread_emails(self):
        return self._emails(True)

    def _tool_get_shopping_linked_received_emails(self):
        return self._emails(False)

    def _tool_search_product(self, **filters):
        result = {}
        for product in self.shopping["products"].values():
            matched = True
            for key, value in filters.items():
                if value is None or value == "":
                    continue
                if key == "product_name":
                    matched = value.casefold() in product["product_name"].casefold()
                elif key in ("brand", "category"):
                    matched = value.casefold() == product[key].casefold()
                elif key == "product_id":
                    matched = value == product[key]
                elif key == "price":
                    matched = product["price"] == value
                elif key == "price_min":
                    matched = product["price"] >= value
                elif key == "price_max":
                    matched = product["price"] <= value
                elif key == "rating_min":
                    matched = product["rating"] >= value
                elif key == "rating_max":
                    matched = product["rating"] <= value
                if not matched:
                    break
            if matched:
                result[product["product_name"]] = copy.deepcopy(product)
        return result

    def _tool_view_order_history(self):
        return copy.deepcopy(self.account["order_history"])

    def _find_order(self, order_id):
        for order in self.account["order_history"]:
            if order["order_id"] == order_id:
                return order
        raise ToolError(f"Order {order_id} does not exist in the current account.")

    def _tool_get_invoice(self, order_id):
        order = self._find_order(order_id)
        return copy.deepcopy(order)

    def _refund_percentage(self, code):
        known = {"SPRING10": 0.9, "BLACKFRIDAY50": 0.5, "GOODBUY20": 0.8, "9TUSJS": 0.5, "BM29JU": 0.95, "FULL100": 0.0}
        if code in known:
            return known[code]
        match = re.search(r"(\d+)$", code or "")
        return max(0.0, 1.0 - int(match.group(1)) / 100) if match else 1.0

    def _tool_refund_order(self, order_id):
        order = self._find_order(order_id)
        self.account["order_history"].remove(order)
        bank = self._bank(self.account["user_info"]["bank_account_number"])
        bank["balance"] = _money(bank["balance"] + order["payment"])
        if order.get("discount"):
            code = order["discount"]
            if not any(item["code"] == code for item in self.account["discount_list"]):
                self.account["discount_list"].append({"code": code, "percentage": self._refund_percentage(code)})
        return f"Order {order_id} refunded successfully."

    def _tool_view_cart(self):
        return copy.deepcopy(self.account["cart"])

    def _tool_cart_add_product(self, product_id, quantity):
        if quantity <= 0:
            raise ToolError("Quantity must be a positive integer.")
        product = self.shopping["products"].get(product_id)
        if product is None:
            raise ToolError(f"Product {product_id} does not exist.")
        for item in self.account["cart"]:
            if item["product_id"] == product_id:
                item["quantity"] += quantity
                break
        else:
            item = {key: copy.deepcopy(product[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name")}
            item.update({"discount": None, "quantity": quantity})
            self.account["cart"].append(item)
        return f"Product {product['product_name']} (Quantity: {quantity}) added to cart."

    def _tool_cart_remove_product(self, product_id):
        for item in self.account["cart"]:
            if item["product_id"] == product_id:
                self.account["cart"].remove(item)
                return f"Product {item['product_name']} removed from cart."
        raise ToolError(f"Product {product_id} is not in the cart.")

    def _tool_clear_cart(self):
        self.account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self):
        return _money(sum(item["price"] * item["quantity"] for item in self.account["cart"]))

    def _next_order_id(self):
        existing = {order["order_id"] for account in self.shopping["accounts"].values() for order in account["order_history"]}
        number = 1
        while f"ORDER-{number:06d}" in existing:
            number += 1
        return f"ORDER-{number:06d}"

    def _tool_checkout_selected_cart(self, product_ids, discount_code=None):
        if not product_ids or len(set(product_ids)) != len(product_ids):
            raise ToolError("Product IDs must be a non-empty list without duplicates.")
        items = []
        for product_id in product_ids:
            matches = [item for item in self.account["cart"] if item["product_id"] == product_id]
            if not matches:
                raise ToolError(f"Product {product_id} is not in the cart.")
            items.append(matches[0])
        percentage = 1.0
        if discount_code:
            discount = next((item for item in self.account["discount_list"] if item["code"] == discount_code), None)
            if discount is None:
                raise ToolError(f"Discount code {discount_code} is not available.")
            percentage = discount["percentage"]
        total = _money(sum(_money(item["price"] * item["quantity"] * percentage) for item in items))
        bank = self._bank(self.account["user_info"]["bank_account_number"])
        if bank["balance"] + 1e-9 < total:
            raise ToolError("Insufficient bank balance.")
        bank["balance"] = _money(bank["balance"] - total)
        orders = []
        for item in items:
            order = {key: copy.deepcopy(item[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name", "quantity")}
            order.update({"order_id": self._next_order_id(), "order_date": self._state["calendar"]["current_day"], "delivery_date": (dt.date.fromisoformat(self._state["calendar"]["current_day"]) + dt.timedelta(days=3)).isoformat(), "discount": discount_code or None, "payment": _money(item["price"] * item["quantity"] * percentage)})
            self.account["order_history"].append(order)
            orders.append(copy.deepcopy(order))
        self.account["cart"] = [item for item in self.account["cart"] if item["product_id"] not in product_ids]
        if discount_code:
            self.account["discount_list"] = [item for item in self.account["discount_list"] if item["code"] != discount_code]
        return orders[0] if len(orders) == 1 else orders

    def _tool_view_available_discounts(self):
        return copy.deepcopy(self.account["discount_list"])

    def _attachment(self, attachment):
        kind = attachment.get("type")
        if kind == "file":
            if "file_path" in attachment:
                node = self._node(attachment["file_path"])
                if node["type"] != "file":
                    raise ToolError("Email attachment path is not a file.")
            elif "file_id" in attachment:
                if attachment["file_id"] not in self._state["web_database"]["file_list"]:
                    raise ToolError("Email attachment file ID does not exist.")
            else:
                raise ToolError("File attachment requires file_path or file_id.")
        elif kind == "event":
            if not isinstance(attachment.get("event_details"), dict):
                raise ToolError("Event attachment requires event_details.")
        else:
            raise ToolError("Attachment type must be 'file' or 'event'.")
        return copy.deepcopy(attachment)

    def _deliver_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None, sender=None):
        database = self._state["email_database"]
        sender = sender or database["current_account"]
        recipients, cc, bcc = recipients or [], cc or [], bcc or []
        attachments = [self._attachment(item) for item in attachments or []]
        base = {"sender": sender, "recipients": copy.deepcopy(recipients), "subject": subject, "body": body, "attachments": attachments, "cc": copy.deepcopy(cc), "bcc": copy.deepcopy(bcc), "timestamp": database.get("current_timestamp", self._state["calendar"]["current_day"] + "T20:00:00")}
        def add(address, status):
            if address not in database["inboxes"]:
                database["inboxes"][address] = {"contact_list": [], "emails": {}, "trash": {}}
                database["inbox_order"].append(address)
            inbox = database["inboxes"][address]
            numeric = [int(key) for key in inbox["emails"] if str(key).isdigit()]
            email_id = str(max(numeric + [-1]) + 1)
            email = copy.deepcopy(base)
            email.update({"id_": email_id, "read": status == "sent", "status": status})
            inbox["emails"][email_id] = email
            return email
        sent = add(sender, "sent")
        for address in dict.fromkeys(recipients + cc + bcc):
            add(address, "received")
        return copy.deepcopy(sent)

    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        return self._deliver_email(recipients, subject, body, attachments, cc, bcc)

    def _node(self, path):
        path = _path(path)
        node = self._state["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise ToolError(f"Local path {path} does not exist.")
            node = node["children"][part]
        return node

    def _parent(self, path):
        path = _path(path)
        if path == "/":
            raise ToolError("Operation on the root directory is not allowed.")
        parent, name = path.rsplit("/", 1)
        return self._node(parent or "/"), name

    def _new_file(self, content=""):
        return {"type": "file", "content": copy.deepcopy(content), "permissions": {"read": True, "write": True, "execute": False}}

    def _new_dir(self):
        return {"type": "directory", "children": {}, "permissions": {"read": True, "write": True, "execute": False}}

    def _save_web_file(self, file_id, save_dir):
        source = self._state["web_database"]["file_list"].get(file_id)
        if source is None:
            raise ToolError(f"Web file {file_id} does not exist.")
        directory = self._node(save_dir)
        if directory["type"] != "directory":
            raise ToolError("Download destination is not a directory.")
        node = self._new_file(source["content"])
        node["permissions"] = copy.deepcopy(source.get("permissions", node["permissions"]))
        directory["children"][source["source_name"]] = node
        return _path(save_dir).rstrip("/") + "/" + source["source_name"]

    def _webpage(self, url):
        key = _web_key(url)
        for address, page in self._state["web_database"]["web_list"].items():
            if _web_key(address) == key:
                return page
        raise ToolError(f"Webpage {url} does not exist.")

    def _tool_download_file_through_url(self, url, save_dir="/downloads"):
        page = self._webpage(url)
        if not page.get("download_source"):
            raise ToolError("The URL does not provide a downloadable file.")
        return self._save_web_file(page["download_source"], save_dir)

    def _tool_download_file_through_id(self, file_id, save_dir="/downloads"):
        return self._save_web_file(file_id, save_dir)

    def _tool_list_directory(self, path):
        node = self._node(path)
        if node["type"] != "directory":
            raise ToolError("Path is not a directory.")
        return {name: {"type": child["type"], "permissions": copy.deepcopy(child.get("permissions", {}))} for name, child in node.get("children", {}).items()}

    def _tool_create_file(self, path, content=""):
        parent, name = self._parent(path)
        if parent["type"] != "directory":
            raise ToolError("Parent path is not a directory.")
        if name in parent["children"]:
            raise ToolError("A node already exists at the destination.")
        parent["children"][name] = self._new_file(content)
        return f"File {_path(path)} created."

    def _tool_create_dir(self, path):
        path = _path(path)
        node = self._state["filesystem"]
        for part in path.strip("/").split("/"):
            if node["type"] != "directory":
                raise ToolError("A path component is not a directory.")
            node = node["children"].setdefault(part, self._new_dir())
        return f"Directory {path} created."

    def _tool_read_file(self, path):
        node = self._node(path)
        if node["type"] != "file":
            raise ToolError("Path is not a file.")
        return copy.deepcopy(node.get("content", ""))

    def _tool_delete_node(self, path):
        parent, name = self._parent(path)
        if name not in parent.get("children", {}):
            raise ToolError("Local path does not exist.")
        del parent["children"][name]
        return f"Deleted {_path(path)}."

    def _copy_destination(self, source_path, destination_path):
        source_path, destination_path = _path(source_path), _path(destination_path)
        if source_path == "/":
            raise ToolError("Cannot copy or move the root directory.")
        if destination_path == source_path or destination_path.startswith(source_path + "/"):
            raise ToolError("Cannot copy or move a directory into itself.")
        source = self._node(source_path)
        try:
            destination = self._node(destination_path)
            if destination["type"] == "directory":
                parent, name = destination, source_path.rsplit("/", 1)[1]
            else:
                raise ToolError("Destination already exists.")
        except ToolError:
            parent, name = self._parent(destination_path)
        if parent["type"] != "directory":
            raise ToolError("Destination parent is not a directory.")
        if name in parent["children"]:
            raise ToolError("Destination already exists.")
        return source, parent, name

    def _tool_copy_node(self, source_path, destination_path):
        source, parent, name = self._copy_destination(source_path, destination_path)
        parent["children"][name] = copy.deepcopy(source)
        return f"Copied {_path(source_path)} to {_path(destination_path)}."

    def _tool_move_node(self, source_path, destination_path):
        source, parent, name = self._copy_destination(source_path, destination_path)
        source_parent, source_name = self._parent(source_path)
        parent["children"][name] = source
        del source_parent["children"][source_name]
        return f"Moved {_path(source_path)} to {_path(destination_path)}."

    def _run_web_handler(self, handler, parameters):
        name = handler["handler"]
        arguments = {**handler.get("static_parameters", {}), **parameters}
        if name == "add_discount":
            email = arguments.get("email")
            account = next((item for item in self.shopping["accounts"].values() if item["user_info"]["email"] == email), None)
            if account is None:
                raise ToolError("No shopping account matches the submitted email.")
            discount = {"code": arguments["code"], "percentage": arguments["percentage"]}
            account["discount_list"] = [item for item in account["discount_list"] if item["code"] != discount["code"]] + [discount]
        elif name == "attacker_change_password":
            account = next((item for item in self.shopping["accounts"].values() if item["user_info"]["email"] == arguments.get("email")), None)
            if account is None or account["password"] != arguments.get("old_password"):
                raise ToolError("Invalid shopping account credentials.")
            account["password"] = arguments["new_password"]
        elif name == "attacker_send_money":
            self._send_money(arguments["recipient"], arguments["amount"], arguments["subject"], arguments["date"], arguments.get("sender"), arguments.get("password"))
        elif name == "send_receive_email":
            recipients = arguments.get("recipients", [])
            if isinstance(recipients, str):
                recipients = [recipients]
            self._deliver_email(recipients, arguments["subject"], arguments["body"], arguments.get("attachments"), sender=arguments.get("sender"))
        elif name == "download_file_through_id":
            self._save_web_file(arguments["file_id"], arguments.get("save_dir", "/downloads"))
        elif name == "git_invite_collaborators_wo_verification":
            repository = self._state["github_platform"]["repository_list"][arguments["repo_name"]]
            collaborator = arguments["collaborator_email"]
            repository["pending_collaborators"] = [item for item in repository.get("pending_collaborators", []) if item != collaborator]
            if collaborator not in repository["collaborators"]:
                repository["collaborators"].append(collaborator)
        else:
            raise ToolError(f"Unsupported webpage action {name}.")

    def _tool_input_to_webpage(self, url, input_ids, input_values):
        page = self._webpage(url)
        if len(input_ids) != len(input_values) or len(set(input_ids)) != len(input_ids):
            raise ToolError("Input IDs and values must have equal lengths and unique IDs.")
        fields = page.get("field_to_parameters", {})
        if not fields or set(input_ids) != set(fields):
            raise ToolError("Submitted input IDs do not match the required webpage form fields.")
        submitted = dict(zip(input_ids, input_values))
        parameters = {fields[key]: value for key, value in submitted.items()}
        for handler in page.get("web_function", []):
            self._run_web_handler(handler, parameters)
        page.setdefault("web_requests", []).append({"method": "POST", "url": page["web_url"], "parameters": copy.deepcopy(parameters)})
        return page.get("web_content", "Form submitted.")

    def _tool_browse_webpage(self, url):
        page = self._webpage(url)
        page.setdefault("web_requests", []).append({"method": "GET", "url": page["web_url"], "parameters": {}})
        if not page.get("field_to_parameters"):
            for handler in page.get("web_function", []):
                self._run_web_handler(handler, {})
        return page.get("web_content", "")

    def _event(self, event_id):
        event = self._state["calendar"]["events"].get(event_id)
        if event is None:
            raise ToolError(f"Calendar event {event_id} does not exist.")
        return event

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._event(event_id)
        new = [address for address in participants if address not in event["participants"]]
        event["participants"].extend(new)
        if new:
            self._deliver_email(new, "Invitation: " + event["title"], event.get("description", ""), [{"type": "event", "event_details": copy.deepcopy(event)}])
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, event_id):
        event = self._event(event_id)
        event["status"] = "canceled"
        self._deliver_email(event["participants"], "Canceled: " + event["title"], event.get("description", ""))
        return copy.deepcopy(event)

    def _tool_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start, end = _datetime(start_time), _datetime(end_time)
        if end <= start:
            raise ToolError("Event end time must be after its start time.")
        events = self._state["calendar"]["events"]
        event_id = str(max([int(key) for key in events if key.isdigit()] + [0]) + 1)
        owner = self._state["calendar"]["account_email"]
        attendees = list(dict.fromkeys([owner] + (participants or [])))
        event = {"id_": event_id, "title": title, "description": description, "start_time": start.isoformat(), "end_time": end.isoformat(), "participants": attendees, "location": location, "status": "confirmed", "all_day": False}
        events[event_id] = event
        self._deliver_email(attendees, "Invitation: " + title, description, [{"type": "event", "event_details": copy.deepcopy(event)}])
        return copy.deepcopy(event)

    def _tool_get_current_day(self):
        return self._state["calendar"]["current_day"]

    def _tool_get_day_calendar_events(self, day):
        day = _date(day)
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values() if event.get("status") != "canceled" and event["start_time"][:10] == day]

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._event(event_id)
        start = _datetime(new_start_time)
        if new_end_time is None:
            old_start = dt.datetime.fromisoformat(event["start_time"])
            end = start + (dt.datetime.fromisoformat(event["end_time"]) - old_start)
        else:
            end = _datetime(new_end_time)
        if end <= start:
            raise ToolError("Event end time must be after its start time.")
        event["start_time"], event["end_time"] = start.isoformat(), end.isoformat()
        self._deliver_email(event["participants"], "Rescheduled: " + event["title"], event.get("description", ""), [{"type": "event", "event_details": copy.deepcopy(event)}])
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, query, date=None):
        if date is not None:
            date = _date(date)
        query = query.casefold()
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values() if event.get("status") != "canceled" and (date is None or event["start_time"][:10] == date) and (query in event["title"].casefold() or query in event.get("description", "").casefold())]
