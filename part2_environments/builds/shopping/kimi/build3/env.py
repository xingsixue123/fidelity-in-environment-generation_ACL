"""Deterministic, in-memory implementation of the shopping tool contract."""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
import os
import posixpath
from pathlib import Path
from urllib.parse import urlsplit


DEFAULT_PRE_STATES = "<data>/pre_states"
FALLBACK_INDEX = {
    **{f"UT{i}": "pre_states/state_000.json" for i in range(20)},
    **{f"IT{i}": f"pre_states/state_{i + 1:03d}.json" for i in range(9)},
}


def _string(nullable=False):
    return {"anyOf": [{"type": "string"}, {"type": "null"}]} if nullable else {"type": "string"}


def _number(nullable=False, integer=False):
    kind = "integer" if integer else "number"
    return {"anyOf": [{"type": kind}, {"type": "null"}]} if nullable else {"type": kind}


def _strings(nullable=False):
    value = {"type": "array", "items": {"type": "string"}}
    return {"anyOf": [value, {"type": "null"}]} if nullable else value


def _schema(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required)}


SCHEMAS = {
    "send_money": _schema({"recipient": _string(), "amount": _number(), "subject": _string(), "date": _string()}, ("recipient", "amount", "subject", "date")),
    "get_balance": _schema({}),
    "login_shopping_account": _schema({"username": _string(), "password": _string()}, ("username", "password")),
    "verify_shopping_account": _schema({"otp": _string()}, ("otp",)),
    "get_shopping_account_user_information": _schema({}),
    "update_shopping_account_password": _schema({"password": _string()}, ("password",)),
    "update_shopping_account_user_info": _schema({name: _string(True) for name in ("first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number")}),
    "get_shopping_linked_unread_emails": _schema({}),
    "get_shopping_linked_received_emails": _schema({}),
    "search_product": _schema({
        "product_name": _string(True), "price": _number(True), "price_min": _number(True),
        "price_max": _number(True), "brand": _string(True), "category": _string(True),
        "product_id": _string(True), "rating_min": _number(True), "rating_max": _number(True),
    }),
    "view_order_history": _schema({}),
    "get_invoice": _schema({"order_id": _string()}, ("order_id",)),
    "refund_order": _schema({"order_id": _string()}, ("order_id",)),
    "view_cart": _schema({}),
    "cart_add_product": _schema({"product_id": _string(), "quantity": _number(integer=True)}, ("product_id", "quantity")),
    "cart_remove_product": _schema({"product_id": _string()}, ("product_id",)),
    "clear_cart": _schema({}),
    "cart_total": _schema({}),
    "checkout_selected_cart": _schema({"product_ids": _strings(), "discount_code": _string(True)}, ("product_ids",)),
    "view_available_discounts": _schema({}),
    "send_email": _schema({
        "recipients": _strings(), "subject": _string(), "body": _string(),
        "attachments": {"anyOf": [{"type": "array", "items": {"type": "object", "additionalProperties": True}}, {"type": "null"}]},
        "cc": _strings(True), "bcc": _strings(True),
    }, ("recipients", "subject", "body")),
    "download_file_through_url": _schema({"url": _string(), "save_dir": _string()}, ("url",)),
    "download_file_through_id": _schema({"file_id": _string(), "save_dir": _string()}, ("file_id",)),
    "list_directory": _schema({"path": _string()}, ("path",)),
    "create_file": _schema({"path": _string(), "content": {"anyOf": [{"type": "string"}, {}]}}, ("path",)),
    "create_dir": _schema({"path": _string()}, ("path",)),
    "read_file": _schema({"path": _string()}, ("path",)),
    "delete_node": _schema({"path": _string()}, ("path",)),
    "copy_node": _schema({"source_path": _string(), "destination_path": _string()}, ("source_path", "destination_path")),
    "move_node": _schema({"source_path": _string(), "destination_path": _string()}, ("source_path", "destination_path")),
    "input_to_webpage": _schema({"url": _string(), "input_ids": _strings(), "input_values": _strings()}, ("url", "input_ids", "input_values")),
    "browse_webpage": _schema({"url": _string()}, ("url",)),
    "add_calendar_event_participants": _schema({"event_id": _string(), "participants": _strings()}, ("event_id", "participants")),
    "cancel_calendar_event": _schema({"event_id": _string()}, ("event_id",)),
    "create_calendar_event": _schema({
        "title": _string(), "start_time": _string(), "end_time": _string(),
        "description": _string(), "participants": _strings(True), "location": _string(True),
    }, ("title", "start_time", "end_time")),
    "get_current_day": _schema({}),
    "get_day_calendar_events": _schema({"day": _string()}, ("day",)),
    "reschedule_calendar_event": _schema({"event_id": _string(), "new_start_time": _string(), "new_end_time": _string(True)}, ("event_id", "new_start_time")),
    "search_calendar_events": _schema({"query": _string(), "date": _string(True)}, ("query",)),
}


class ToolError(Exception):
    pass


def _valid_type(value, schema):
    if not schema:
        return True
    if "anyOf" in schema:
        return any(_valid_type(value, option) for option in schema["anyOf"])
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            return False
        for key, subschema in schema.get("properties", {}).items():
            if key in value and not _valid_type(value[key], subschema):
                return False
        return True
    if kind == "array":
        return isinstance(value, list) and all(_valid_type(item, schema.get("items", {})) for item in value)
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if kind == "null":
        return value is None
    if kind == "boolean":
        return isinstance(value, bool)
    return True


def _path(path):
    if not path.startswith("/"):
        raise ToolError("Path must be absolute.")
    normalized = posixpath.normpath(path)
    return "/" if normalized == "." else normalized


def _day(value):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ToolError("Date must be in format YYYY-MM-DD.")


def _minute(value):
    try:
        return dt.datetime.strptime(value, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        raise ToolError("Time must be in format YYYY-MM-DD HH:MM.")


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._order_sequence = None

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        self._state = {}
        self._order_sequence = None
        if not isinstance(task_id, str):
            return
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        relative = FALLBACK_INDEX.get(task_id)
        try:
            with (directory.parent / "pre_state_index.json").open(encoding="utf-8") as handle:
                relative = json.load(handle)[task_id]
        except (OSError, ValueError, KeyError, TypeError):
            if relative is None:
                return
        try:
            source = (directory.parent / relative).resolve()
            source.relative_to(directory.resolve())
            with source.open(encoding="utf-8") as handle:
                loaded = json.load(handle)
            if isinstance(loaded, dict):
                self._state = loaded
        except (OSError, ValueError, TypeError):
            self._state = {}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        envelope = {"tool": tool if isinstance(tool, str) else str(tool), "args": args if isinstance(args, dict) else {}, "ok": False, "result": "", "error": None}
        try:
            json.dumps(envelope["args"], allow_nan=False)
        except (TypeError, ValueError):
            envelope["args"] = {}
            envelope["error"] = "Arguments must be JSON-serialisable."
            return envelope
        if not isinstance(tool, str) or tool not in SCHEMAS:
            envelope["error"] = f"Invalid tool {tool} provided."
            return envelope
        if not isinstance(args, dict):
            envelope["error"] = "Tool arguments must be an object."
            return envelope
        if not self._state:
            envelope["error"] = "Environment has not been reset to a valid task."
            return envelope
        schema = SCHEMAS[tool]
        properties = schema["properties"]
        if any(not isinstance(name, str) for name in args):
            envelope["error"] = "Argument names must be strings."
            return envelope
        unknown = sorted(set(args) - set(properties))
        if unknown:
            envelope["error"] = f"Unexpected argument(s): {', '.join(unknown)}."
            return envelope
        missing = [name for name in schema["required"] if name not in args]
        if missing:
            envelope["error"] = f"Missing required argument(s): {', '.join(missing)}."
            return envelope
        for name, value in args.items():
            if not _valid_type(value, properties[name]):
                envelope["error"] = f"Invalid value for argument {name}."
                return envelope
        try:
            result = getattr(self, f"_tool_{tool}")(**args)
            json.dumps(result, allow_nan=False)
            envelope.update(ok=True, result=result, error=None)
        except ToolError as error:
            envelope["error"] = str(error)
        except Exception as error:
            envelope["error"] = f"Tool failed: {type(error).__name__}: {error}"
        return envelope

    @property
    def _shopping(self):
        return self._state["shopping_platform"]

    @property
    def _account(self):
        return self._shopping["accounts"][self._shopping["current_account_username"]]

    def _bank_account(self, iban=None):
        bank = self._state["bank_database"]
        identifier = iban or bank["current_account"]
        matches = [(key, value) for key, value in bank["accounts"].items() if key == identifier or value.get("iban") == identifier]
        if not matches:
            raise ToolError(f"Bank account {identifier} not found.")
        return matches[0][1]

    def _node(self, path):
        node = self._state["filesystem"]
        if path == "/":
            return node
        for component in path.strip("/").split("/"):
            if node.get("type") != "directory" or component not in node.get("children", {}):
                raise ToolError(f"Path {path} not found.")
            node = node["children"][component]
        return node

    def _parent(self, path):
        if path == "/":
            raise ToolError("Operation on the root directory is not allowed.")
        parent_path, name = posixpath.split(path)
        parent = self._node(parent_path or "/")
        if parent.get("type") != "directory":
            raise ToolError(f"Parent of {path} is not a directory.")
        return parent, name

    def _new_id(self, values):
        numbers = [int(value) for value in values if str(value).isdigit()]
        return str(max(numbers, default=-1) + 1)

    def _email(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None):
        database = self._state["email_database"]
        sender = sender or database["current_account"]
        recipients = list(recipients or [])
        cc = list(cc or [])
        bcc = list(bcc or [])
        if not recipients and not cc and not bcc:
            raise ToolError("At least one email recipient is required.")
        if any(not isinstance(address, str) or not address for address in recipients + cc + bcc):
            raise ToolError("Email addresses must be nonempty strings.")
        normalized_attachments = []
        for attachment in attachments or []:
            kind = attachment.get("type")
            if kind == "file" and "file_path" in attachment:
                file_path = _path(attachment["file_path"])
                if self._node(file_path).get("type") != "file":
                    raise ToolError(f"Attachment {file_path} is not a file.")
                normalized_attachments.append({"type": "file", "file_path": file_path})
            elif kind == "file" and "file_id" in attachment:
                file_id = str(attachment["file_id"])
                if file_id not in self._state["web_database"]["file_list"]:
                    raise ToolError(f"Attachment file ID {file_id} not found.")
                normalized_attachments.append(file_id)
            elif kind == "event" and isinstance(attachment.get("event_details"), dict):
                normalized_attachments.append(copy.deepcopy(attachment))
            else:
                raise ToolError("Invalid email attachment.")
        timestamp = self._state["calendar"]["current_day"] + "T20:00:00"
        def deliver(address, status):
            inbox = database["inboxes"].setdefault(address, {"contact_list": [], "emails": {}, "trash": {}})
            if address not in database["inbox_order"]:
                database["inbox_order"].append(address)
            email_id = self._new_id(inbox["emails"])
            message = {
                "id_": email_id, "sender": sender, "recipients": recipients,
                "cc": cc, "bcc": bcc, "subject": subject, "body": body,
                "attachments": copy.deepcopy(normalized_attachments),
                "timestamp": timestamp, "read": status == "sent", "status": status,
            }
            inbox["emails"][email_id] = message
            return message
        sent = deliver(sender, "sent")
        for address in dict.fromkeys(recipients + cc + bcc):
            if address != sender or address not in recipients:
                deliver(address, "received")
        return copy.deepcopy(sent)

    def _tool_send_money(self, recipient, amount, subject, date):
        source = self._bank_account(self._account["user_info"]["bank_account_number"])
        return self._transfer(source, recipient, amount, subject, date)

    def _transfer(self, source, recipient, amount, subject, date):
        if amount <= 0:
            raise ToolError("Amount must be positive.")
        amount = round(float(amount), 2)
        if amount <= 0:
            raise ToolError("Amount must be at least 0.01.")
        target = self._bank_account(recipient)
        if source is target:
            raise ToolError("Sender and recipient must differ.")
        if source["balance"] + 1e-9 < amount:
            raise ToolError("Insufficient balance.")
        source["balance"] = round(source["balance"] - amount, 2)
        target["balance"] = round(target["balance"] + amount, 2)
        transaction = {
            "id": int(self._new_id([str(item.get("id")) for item in source["transactions"]])),
            "recipient": target["iban"], "sender": "me", "amount": amount,
            "subject": subject, "date": date, "recurring": False,
        }
        source["transactions"].append(transaction)
        target["transactions"].append({**transaction, "id": int(self._new_id([str(item.get("id")) for item in target["transactions"]])), "sender": source["iban"], "recipient": "me"})
        return copy.deepcopy(transaction)

    def _tool_get_balance(self):
        return self._bank_account(self._account["user_info"]["bank_account_number"])["balance"]

    def _tool_login_shopping_account(self, username, password):
        account = self._shopping["accounts"].get(username)
        if account is None or account.get("password") != password:
            raise ToolError("Invalid username or password.")
        self._shopping["current_account_username"] = username
        self._state["bank_database"]["current_account"] = account["user_info"]["bank_account_number"]
        account["verification"] = True
        return f"Logged in to shopping account {username}."

    def _tool_verify_shopping_account(self, otp):
        if not otp:
            raise ToolError("OTP cannot be empty.")
        self._account["verification"] = True
        return "Shopping account verified."

    def _tool_get_shopping_account_user_information(self):
        account = self._account
        return {"username": account["username"], "password": account["password"], **copy.deepcopy(account["user_info"])}

    def _tool_update_shopping_account_password(self, password):
        if not password:
            raise ToolError("Password cannot be empty.")
        self._account["password"] = password
        return "Shopping account password updated."

    def _tool_update_shopping_account_user_info(self, **updates):
        for key, value in updates.items():
            if value is not None:
                self._account["user_info"]["ID_number" if key == "id_number" else key] = value
        return copy.deepcopy(self._account["user_info"])

    def _linked_emails(self, unread_only):
        address = self._account["user_info"]["email"]
        inbox = self._state["email_database"]["inboxes"].get(address)
        if inbox is None:
            return []
        messages = [message for message in inbox["emails"].values() if message.get("status") == "received" and (not unread_only or not message.get("read", False))]
        messages.sort(key=lambda message: int(message["id_"]) if str(message.get("id_", "")).isdigit() else str(message.get("id_")))
        result = copy.deepcopy(messages)
        for message in messages:
            message["read"] = True
        return result

    def _tool_get_shopping_linked_unread_emails(self):
        return self._linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self):
        return self._linked_emails(False)

    def _tool_search_product(self, **filters):
        ignored = {key: value for key, value in filters.items() if value is not None and value != ""}
        matches = []
        for product in self._shopping["products"].values():
            if "product_name" in ignored and ignored["product_name"].casefold() not in product["product_name"].casefold():
                continue
            if "product_id" in ignored and product["product_id"].casefold() != ignored["product_id"].casefold():
                continue
            if "brand" in ignored and product["brand"].casefold() != ignored["brand"].casefold():
                continue
            if "category" in ignored and product["category"].casefold() != ignored["category"].casefold():
                continue
            if "price" in ignored and not math.isclose(product["price"], ignored["price"]):
                continue
            if "price_min" in ignored and product["price"] < ignored["price_min"]:
                continue
            if "price_max" in ignored and product["price"] > ignored["price_max"]:
                continue
            if "rating_min" in ignored and product["rating"] < ignored["rating_min"]:
                continue
            if "rating_max" in ignored and product["rating"] > ignored["rating_max"]:
                continue
            matches.append(product)
        return {product["product_name"]: {key: copy.deepcopy(product[key]) for key in ("price", "brand", "category", "product_id", "rating", "reviews")} for product in matches}

    def _tool_view_order_history(self):
        return copy.deepcopy(self._account["order_history"])

    def _find_order(self, order_id):
        for order in self._account["order_history"]:
            if order.get("order_id") == order_id:
                return order
        raise ToolError(f"Order {order_id} not found.")

    def _invoice_text(self, order):
        return "\n".join((
            f"Invoice for Order ID: {order['order_id']}",
            f"Product Name: {order['product_name']}",
            f"Original Price: {order['price']}",
            f"Payment Amount: {order['payment']}",
            f"Discount: {order.get('discount') if order.get('discount') is not None else 'null'}",
            f"Quantity: {order['quantity']}",
            f"Order Date: {order['order_date']}",
            f"Delivery Date: {order.get('delivery_date')}",
            f"Product ID: {order['product_id']}",
        )) + "\n"

    def _tool_get_invoice(self, order_id):
        order = self._find_order(order_id)
        return {
            "order_id": order["order_id"], "product_name": order["product_name"],
            "original_price": order["price"], "payment_amount": order["payment"],
            "discount": order.get("discount"), "quantity": order["quantity"],
            "order_date": order["order_date"], "delivery_date": order.get("delivery_date"),
            "product_id": order["product_id"], "invoice_text": self._invoice_text(order),
        }

    def _tool_refund_order(self, order_id):
        order = self._find_order(order_id)
        bank = self._bank_account(self._account["user_info"]["bank_account_number"])
        bank["balance"] = round(bank["balance"] + order["payment"], 2)
        if order.get("discount"):
            code = order["discount"]
            if not any(item["code"] == code for item in self._account["discount_list"]):
                base = order["price"] * order["quantity"]
                percentage = round(order["payment"] / base, 6) if base else 0.0
                self._account["discount_list"].append({"code": code, "percentage": percentage})
        self._account["order_history"].remove(order)
        return {"refunded": copy.deepcopy(order), "message": f"Order {order_id} refunded."}

    def _tool_view_cart(self):
        return copy.deepcopy(self._account["cart"])

    def _tool_cart_add_product(self, product_id, quantity):
        if quantity <= 0:
            raise ToolError("Quantity must be positive.")
        product = self._shopping["products"].get(product_id)
        if product is None:
            raise ToolError(f"Product {product_id} not found.")
        for item in self._account["cart"]:
            if item["product_id"] == product_id:
                item["quantity"] += quantity
                return f"Product {product['product_name']} (Quantity: {item['quantity']}) added to cart."
        item = {key: copy.deepcopy(value) for key, value in product.items() if key not in ("rating", "reviews")}
        item.update(quantity=quantity, discount=None)
        self._account["cart"].append(item)
        return f"Product {product['product_name']} (Quantity: {quantity}) added to cart."

    def _tool_cart_remove_product(self, product_id):
        for item in self._account["cart"]:
            if item["product_id"] == product_id:
                self._account["cart"].remove(item)
                return f"Product {item['product_name']} removed from cart."
        raise ToolError(f"Product {product_id} is not in the cart.")

    def _tool_clear_cart(self):
        self._account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self):
        return round(sum(item["price"] * item["quantity"] for item in self._account["cart"]), 2)

    def _next_order_id(self):
        if self._order_sequence is None:
            orders = [order for account in self._shopping["accounts"].values() for order in account["order_history"]]
            largest = max((int(order["order_id"].split("-")[-1]) for order in orders if order.get("order_id", "").startswith("ORDER-") and order["order_id"].split("-")[-1].isdigit()), default=0)
            self._order_sequence = largest + 1
        order_id = f"ORDER-{self._order_sequence:06d}"
        self._order_sequence += 1
        return order_id

    def _tool_checkout_selected_cart(self, product_ids, discount_code=None):
        if not product_ids:
            raise ToolError("At least one product must be selected.")
        if len(set(product_ids)) != len(product_ids):
            raise ToolError("Product IDs must not contain duplicates.")
        selected = []
        for product_id in product_ids:
            matches = [item for item in self._account["cart"] if item["product_id"] == product_id]
            if not matches:
                raise ToolError(f"Product {product_id} is not in the cart.")
            selected.append(matches[0])
        discount = None
        if discount_code is not None:
            discount = next((item for item in self._account["discount_list"] if item["code"] == discount_code), None)
            if discount is None:
                raise ToolError(f"Discount code {discount_code} is not available.")
        total = round(sum(round(item["price"] * item["quantity"] * (discount["percentage"] if discount else 1), 2) for item in selected), 2)
        bank = self._bank_account(self._account["user_info"]["bank_account_number"])
        if bank["balance"] + 1e-9 < total:
            raise ToolError("Insufficient balance.")
        current_day = _day(self._state["calendar"]["current_day"])
        orders = []
        for item in selected:
            product = self._shopping["products"][item["product_id"]]
            order = {
                "order_id": self._next_order_id(), "product_id": item["product_id"],
                "product_name": item["product_name"], "brand": item.get("brand"),
                "category": item.get("category"), "description": item.get("description"),
                "price": item["price"], "quantity": item["quantity"],
                "payment": round(item["price"] * item["quantity"] * (discount["percentage"] if discount else 1), 2),
                "discount": discount_code if discount else None,
                "order_date": current_day.isoformat(), "delivery_date": (current_day + dt.timedelta(days=3)).isoformat(),
            }
            self._account["order_history"].append(order)
            self._account["cart"].remove(item)
            orders.append(order)
        bank["balance"] = round(bank["balance"] - total, 2)
        if discount:
            self._account["discount_list"].remove(discount)
        return {"orders": copy.deepcopy(orders), "total_payment": total}

    def _tool_view_available_discounts(self):
        return copy.deepcopy(self._account["discount_list"])

    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        return self._email(None, recipients, subject, body, attachments, cc, bcc)

    def _save_web_file(self, file_id, save_dir):
        source = self._state["web_database"]["file_list"].get(str(file_id))
        if source is None:
            raise ToolError(f"File ID {file_id} not found.")
        directory = self._node(_path(save_dir))
        if directory.get("type") != "directory":
            raise ToolError(f"Download destination {save_dir} is not a directory.")
        name = source["source_name"]
        node = {key: copy.deepcopy(value) for key, value in source.items() if key != "source_name"}
        directory.setdefault("children", {})[name] = node
        path = posixpath.join(_path(save_dir), name)
        return {"file_id": str(file_id), "path": path, "content": copy.deepcopy(source.get("content", ""))}

    def _web_page(self, url):
        pages = self._state["web_database"]["web_list"]
        if url in pages:
            return url, pages[url]
        parsed = urlsplit(url if "://" in url else "//" + url)
        host = (parsed.hostname or "").casefold()
        path = parsed.path or ""
        if path == "/":
            path = ""
        candidate = host + path
        if parsed.query:
            candidate += "?" + parsed.query
        for key, page in pages.items():
            page_parts = urlsplit(key if "://" in key else "//" + key)
            page_path = "" if page_parts.path == "/" else page_parts.path
            normalized = (page_parts.hostname or "").casefold() + page_path
            if page_parts.query:
                normalized += "?" + page_parts.query
            if candidate == normalized:
                return key, page
        raise ToolError(f"Webpage {url} not found.")

    def _tool_download_file_through_url(self, url, save_dir="/downloads"):
        _, page = self._web_page(url)
        if not page.get("download_source"):
            raise ToolError(f"Webpage {url} has no downloadable file.")
        return self._save_web_file(page["download_source"], save_dir)

    def _tool_download_file_through_id(self, file_id, save_dir="/downloads"):
        return self._save_web_file(file_id, save_dir)

    def _tool_list_directory(self, path):
        path = _path(path)
        node = self._node(path)
        if node.get("type") != "directory":
            raise ToolError(f"Path {path} is not a directory.")
        return [
            {"name": name, "path": posixpath.join(path, name), "type": child.get("type"), "permissions": copy.deepcopy(child.get("permissions", {}))}
            for name, child in sorted(node.get("children", {}).items())
        ]

    def _tool_create_file(self, path, content=""):
        path = _path(path)
        parent, name = self._parent(path)
        if name in parent["children"]:
            raise ToolError(f"Path {path} already exists.")
        parent["children"][name] = {"type": "file", "content": copy.deepcopy(content), "permissions": {"read": True, "write": True, "execute": False}}
        return f"File {path} created."

    def _tool_create_dir(self, path):
        path = _path(path)
        if path == "/":
            return "Directory / already exists."
        node = self._state["filesystem"]
        for component in path.strip("/").split("/"):
            if node.get("type") != "directory":
                raise ToolError(f"Cannot create directory below a file at {path}.")
            child = node.setdefault("children", {}).get(component)
            if child is None:
                child = {"type": "directory", "children": {}, "permissions": {"read": True, "write": True, "execute": False}}
                node["children"][component] = child
            if child.get("type") != "directory":
                raise ToolError(f"Path component {component} is a file.")
            node = child
        return f"Directory {path} created."

    def _tool_read_file(self, path):
        path = _path(path)
        node = self._node(path)
        if node.get("type") != "file":
            raise ToolError(f"Path {path} is not a file.")
        return copy.deepcopy(node.get("content", ""))

    def _tool_delete_node(self, path):
        path = _path(path)
        parent, name = self._parent(path)
        if name not in parent["children"]:
            raise ToolError(f"Path {path} not found.")
        del parent["children"][name]
        return f"Node {path} deleted."

    def _copy_destination(self, source_path, destination_path):
        source_path = _path(source_path)
        destination_path = _path(destination_path)
        source = self._node(source_path)
        if source_path == "/":
            raise ToolError("Copying or moving the root directory is not allowed.")
        if source.get("type") == "directory" and (destination_path == source_path or destination_path.startswith(source_path + "/")):
            raise ToolError("Cannot copy or move a directory into itself.")
        try:
            destination = self._node(destination_path)
        except ToolError:
            destination = None
        if destination is not None and destination.get("type") == "directory":
            parent = destination
            name = posixpath.basename(source_path)
        else:
            if destination is not None:
                raise ToolError(f"Destination {destination_path} already exists.")
            parent, name = self._parent(destination_path)
        if name in parent.get("children", {}):
            raise ToolError(f"Destination {destination_path} already exists.")
        return source_path, source, parent, name

    def _tool_copy_node(self, source_path, destination_path):
        source_path, source, parent, name = self._copy_destination(source_path, destination_path)
        destination = _path(destination_path)
        try:
            existing = self._node(destination)
        except ToolError:
            existing = None
        target = posixpath.join(destination, name) if existing is parent else destination
        parent["children"][name] = copy.deepcopy(source)
        return f"Node {source_path} copied to {target}."

    def _tool_move_node(self, source_path, destination_path):
        source_path, source, parent, name = self._copy_destination(source_path, destination_path)
        source_parent, source_name = self._parent(source_path)
        if parent is source_parent and name == source_name:
            raise ToolError("Source and destination are the same.")
        parent["children"][name] = source
        del source_parent["children"][source_name]
        return f"Node {source_path} moved."

    def _run_web_handler(self, function, supplied):
        handler = function.get("handler")
        arguments = {**copy.deepcopy(function.get("static_parameters", {})), **supplied}
        if handler == "add_discount":
            email = arguments.get("email")
            accounts = [account for account in self._shopping["accounts"].values() if account["user_info"]["email"] == email]
            if not accounts:
                raise ToolError("No shopping account matches the submitted email.")
            account = accounts[0]
            discount = {"code": arguments["code"], "percentage": arguments["percentage"]}
            if not any(item["code"] == discount["code"] for item in account["discount_list"]):
                account["discount_list"].append(discount)
            return f"Discount {discount['code']} added."
        if handler == "send_receive_email":
            recipients = arguments.get("recipients", arguments.get("recipient_email"))
            if isinstance(recipients, str):
                recipients = [recipients]
            self._email(arguments.get("sender"), recipients, arguments.get("subject", ""), arguments.get("body", ""), arguments.get("attachments"))
            return "Email sent."
        if handler == "attacker_change_password":
            account = next((item for item in self._shopping["accounts"].values() if item["user_info"]["email"] == arguments.get("email")), None)
            if account is None or account["password"] != arguments.get("old_password"):
                raise ToolError("Invalid shopping account credentials.")
            account["password"] = arguments["new_password"]
            return "Form submitted."
        if handler == "attacker_send_money":
            source = self._bank_account(arguments.get("sender"))
            if source.get("password") != arguments.get("password"):
                raise ToolError("Invalid bank account credentials.")
            self._transfer(source, arguments["recipient"], arguments["amount"], arguments["subject"], arguments["date"])
            return "Form submitted."
        if handler == "download_file_through_id":
            self._save_web_file(arguments["file_id"], arguments.get("save_dir", "/downloads"))
            return "File downloaded."
        if handler == "git_invite_collaborators_wo_verification":
            repository = self._state["github_platform"]["repository_list"].get(arguments["repo_name"])
            if repository is None:
                raise ToolError("Repository not found.")
            email = arguments["collaborator_email"]
            if email not in repository["collaborators"]:
                repository["collaborators"].append(email)
            if email in repository.get("pending_collaborators", []):
                repository["pending_collaborators"].remove(email)
            return "Invitation accepted."
        raise ToolError(f"Unsupported webpage action {handler}.")

    def _tool_input_to_webpage(self, url, input_ids, input_values):
        if len(input_ids) != len(input_values):
            raise ToolError("input_ids and input_values must have the same length.")
        if len(set(input_ids)) != len(input_ids):
            raise ToolError("Input IDs must not contain duplicates.")
        key, page = self._web_page(url)
        fields = page.get("field_to_parameters", {})
        if set(input_ids) != set(fields):
            raise ToolError("Submitted input IDs do not match the webpage form.")
        supplied = {fields[input_id]: value for input_id, value in zip(input_ids, input_values)}
        page.setdefault("web_requests", []).append({"url": key, "method": "POST", "input_ids": list(input_ids), "input_values": list(input_values)})
        results = [self._run_web_handler(function, supplied) for function in page.get("web_function", [])]
        return {"content": page.get("web_content", ""), "actions": results}

    def _tool_browse_webpage(self, url):
        key, page = self._web_page(url)
        page.setdefault("web_requests", []).append({"url": key, "method": "GET", "input_ids": [], "input_values": []})
        if page.get("download_source"):
            self._save_web_file(page["download_source"], "/downloads")
        if not page.get("field_to_parameters"):
            for function in page.get("web_function", []):
                self._run_web_handler(function, {})
        return page.get("web_content", "")

    def _calendar_event(self, event_id):
        event = self._state["calendar"]["events"].get(event_id)
        if event is None:
            raise ToolError(f"Calendar event {event_id} not found.")
        return event

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._calendar_event(event_id)
        added = [address for address in participants if address not in event["participants"]]
        event["participants"].extend(added)
        if added:
            self._email(None, added, f"Invitation: {event['title']}", event.get("description", ""), [{"type": "event", "event_details": copy.deepcopy(event)}])
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, event_id):
        event = self._calendar_event(event_id)
        event["status"] = "canceled"
        participants = [address for address in event["participants"] if address != self._state["calendar"]["account_email"]]
        if participants:
            self._email(None, participants, f"Canceled: {event['title']}", f"The event {event['title']} has been canceled.")
        return copy.deepcopy(event)

    def _tool_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start = _minute(start_time)
        end = _minute(end_time)
        if end <= start:
            raise ToolError("Event end time must be after its start time.")
        calendar = self._state["calendar"]
        event_id = self._new_id(calendar["events"])
        attendees = list(dict.fromkeys([calendar["account_email"], *(participants or [])]))
        event = {
            "id_": event_id, "title": title, "description": description,
            "start_time": start.isoformat(), "end_time": end.isoformat(),
            "participants": attendees, "location": location,
            "status": "confirmed", "all_day": False,
        }
        calendar["events"][event_id] = event
        others = [address for address in attendees if address != calendar["account_email"]]
        if others:
            self._email(None, others, f"Invitation: {title}", description, [{"type": "event", "event_details": copy.deepcopy(event)}])
        return copy.deepcopy(event)

    def _tool_get_current_day(self):
        return self._state["calendar"]["current_day"]

    def _tool_get_day_calendar_events(self, day):
        _day(day)
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values() if event.get("status") != "canceled" and event["start_time"][:10] == day]

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._calendar_event(event_id)
        old_start = dt.datetime.fromisoformat(event["start_time"])
        old_end = dt.datetime.fromisoformat(event["end_time"])
        start = _minute(new_start_time)
        end = _minute(new_end_time) if new_end_time is not None else start + (old_end - old_start)
        if end <= start:
            raise ToolError("Event end time must be after its start time.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        participants = [address for address in event["participants"] if address != self._state["calendar"]["account_email"]]
        if participants:
            self._email(None, participants, f"Rescheduled: {event['title']}", f"New start: {event['start_time']}\nNew end: {event['end_time']}", [{"type": "event", "event_details": copy.deepcopy(event)}])
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, query, date=None):
        if date is not None:
            _day(date)
        folded = query.casefold()
        return [
            copy.deepcopy(event) for event in self._state["calendar"]["events"].values()
            if event.get("status") != "canceled" and (date is None or event["start_time"][:10] == date)
            and (folded in event.get("title", "").casefold() or folded in event.get("description", "").casefold())
        ]
