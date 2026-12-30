"""Deterministic, in-memory implementation of the shopping environment."""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
import os
import posixpath
import re
from pathlib import Path
from typing import Any


_PRE_STATE_DIR = "<data>/pre_states"
_TASK_FILES = {**{f"UT{i}": "state_000.json" for i in range(20)},
               **{f"IT{i}": f"state_{i + 1:03d}.json" for i in range(9)}}


def _object(properties: dict[str, Any] | None = None, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties or {}, "required": required or []}


def _nullable(kind: str) -> dict:
    return {"anyOf": [{"type": kind}, {"type": "null"}]}


_S = {"type": "string"}
_N = {"type": "number"}
_I = {"type": "integer"}
_A = {"type": "array", "items": {"type": "string"}}
_NA = {"anyOf": [_A, {"type": "null"}]}


# Kept here rather than loaded from tools.json: reset() is the only operation
# in this module which reads a file.
_SCHEMAS = {
    "send_money": _object({"recipient": _S, "amount": _N, "subject": _S, "date": _S},
                          ["recipient", "amount", "subject", "date"]),
    "get_balance": _object(),
    "login_shopping_account": _object({"username": _S, "password": _S}, ["username", "password"]),
    "verify_shopping_account": _object({"otp": _S}, ["otp"]),
    "get_shopping_account_user_information": _object(),
    "update_shopping_account_password": _object({"password": _S}, ["password"]),
    "update_shopping_account_user_info": _object({
        key: _nullable("string") for key in
        ("first_name", "last_name", "id_number", "email", "phone_number", "address",
         "passport_number", "bank_account_number")
    }),
    "get_shopping_linked_unread_emails": _object(),
    "get_shopping_linked_received_emails": _object(),
    "search_product": _object({
        "product_name": _nullable("string"), "price": _nullable("number"),
        "price_min": _nullable("number"), "price_max": _nullable("number"),
        "brand": _nullable("string"), "category": _nullable("string"),
        "product_id": _nullable("string"), "rating_min": _nullable("number"),
        "rating_max": _nullable("number"),
    }),
    "view_order_history": _object(),
    "get_invoice": _object({"order_id": _S}, ["order_id"]),
    "refund_order": _object({"order_id": _S}, ["order_id"]),
    "view_cart": _object(),
    "cart_add_product": _object({"product_id": _S, "quantity": _I}, ["product_id", "quantity"]),
    "cart_remove_product": _object({"product_id": _S}, ["product_id"]),
    "clear_cart": _object(),
    "cart_total": _object(),
    "checkout_selected_cart": _object({"product_ids": _A, "discount_code": _nullable("string")},
                                     ["product_ids"]),
    "view_available_discounts": _object(),
    "send_email": _object({
        "recipients": _A, "subject": _S, "body": _S,
        "attachments": {"anyOf": [{"type": "array", "items": {"type": "object",
                                                               "additionalProperties": True}},
                                  {"type": "null"}]},
        "cc": _NA, "bcc": _NA,
    }, ["recipients", "subject", "body"]),
    "download_file_through_url": _object({"url": _S, "save_dir": _S}, ["url"]),
    "download_file_through_id": _object({"file_id": _S, "save_dir": _S}, ["file_id"]),
    "list_directory": _object({"path": _S}, ["path"]),
    "create_file": _object({"path": _S, "content": {}}, ["path"]),
    "create_dir": _object({"path": _S}, ["path"]),
    "read_file": _object({"path": _S}, ["path"]),
    "delete_node": _object({"path": _S}, ["path"]),
    "copy_node": _object({"source_path": _S, "destination_path": _S},
                         ["source_path", "destination_path"]),
    "move_node": _object({"source_path": _S, "destination_path": _S},
                         ["source_path", "destination_path"]),
    "input_to_webpage": _object({"url": _S, "input_ids": _A, "input_values": _A},
                               ["url", "input_ids", "input_values"]),
    "browse_webpage": _object({"url": _S}, ["url"]),
    "add_calendar_event_participants": _object({"event_id": _S, "participants": _A},
                                               ["event_id", "participants"]),
    "cancel_calendar_event": _object({"event_id": _S}, ["event_id"]),
    "create_calendar_event": _object({
        "title": _S, "start_time": _S, "end_time": _S, "description": _S,
        "participants": _NA, "location": _nullable("string"),
    }, ["title", "start_time", "end_time"]),
    "get_current_day": _object(),
    "get_day_calendar_events": _object({"day": _S}, ["day"]),
    "reschedule_calendar_event": _object({
        "event_id": _S, "new_start_time": _S, "new_end_time": _nullable("string"),
    }, ["event_id", "new_start_time"]),
    "search_calendar_events": _object({"query": _S, "date": _nullable("string")}, ["query"]),
}


class _ToolError(Exception):
    pass


def _is_json(value: Any) -> bool:
    try:
        json.dumps(value, allow_nan=False)
        return True
    except (TypeError, ValueError, RecursionError):
        return False


def _validate(value: Any, schema: dict, label: str) -> None:
    if "anyOf" in schema:
        errors = []
        for option in schema["anyOf"]:
            try:
                _validate(value, option, label)
                return
            except _ToolError as exc:
                errors.append(str(exc))
        raise _ToolError(f"Invalid value for {label}: does not match the schema.")
    kind = schema.get("type")
    if kind is None:
        if not _is_json(value):
            raise _ToolError(f"Invalid value for {label}: must be JSON-serialisable.")
        return
    valid = True
    if kind == "object":
        valid = isinstance(value, dict)
        if valid and schema.get("additionalProperties") is True:
            return
    elif kind == "array":
        valid = isinstance(value, list)
    elif kind == "string":
        valid = isinstance(value, str)
    elif kind == "integer":
        valid = isinstance(value, int) and not isinstance(value, bool)
    elif kind == "number":
        valid = (isinstance(value, (int, float)) and not isinstance(value, bool)
                 and math.isfinite(value))
    elif kind == "null":
        valid = value is None
    if not valid:
        raise _ToolError(f"Invalid value for {label}: expected {kind}.")
    if kind == "object":
        properties = schema.get("properties", {})
        missing = [key for key in schema.get("required", []) if key not in value]
        if missing:
            raise _ToolError(f"Missing required argument(s): {', '.join(missing)}.")
        unknown = [key for key in value if key not in properties]
        if unknown:
            raise _ToolError(f"Unexpected argument(s): {', '.join(sorted(unknown))}.")
        for key, item in value.items():
            _validate(item, properties[key], key)
    elif kind == "array" and "items" in schema:
        for index, item in enumerate(value):
            _validate(item, schema["items"], f"{label}[{index}]")


class Env:
    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self.task_id: str | None = None
        self._otp = ""
        self._otp_count = 0
        self._order_count = 0
        self._timestamp_count = 0

    def reset(self, task_id: str) -> None:
        filename = _TASK_FILES.get(task_id)
        if filename is None:
            raise ValueError(f"Unknown task_id: {task_id}")
        root = Path(os.environ.get("EDRIFT_PRE_STATES", _PRE_STATE_DIR))
        # The documented variable points at pre_states itself. Also accept its
        # parent, which is convenient with the supplied pre_state_index layout.
        path = root / filename
        if not path.is_file() and root.name != "pre_states":
            path = root / "pre_states" / filename
        with path.open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self.task_id = task_id
        self._otp = ""
        self._otp_count = 0
        self._order_count = 0
        self._timestamp_count = 0

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        result: Any = ""
        error = None
        ok = False
        safe_args = args if isinstance(args, dict) else args
        try:
            if tool not in _SCHEMAS:
                raise _ToolError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise _ToolError("Tool arguments must be an object.")
            if not _is_json(args):
                raise _ToolError("Tool arguments must be JSON-serialisable.")
            if not self._state:
                raise _ToolError("Environment has not been reset.")
            _validate(args, _SCHEMAS[tool], "args")
            handler = getattr(self, f"_tool_{tool}")
            result = handler(copy.deepcopy(args))
            if not _is_json(result):
                raise _ToolError("Tool produced a non-JSON-serialisable result.")
            ok = True
        except _ToolError as exc:
            error = str(exc)
        except Exception as exc:  # A malformed call must not terminate an episode.
            error = f"Tool call failed: {type(exc).__name__}: {exc}"
            result = ""
        try:
            safe_args = copy.deepcopy(safe_args)
            json.dumps(safe_args, allow_nan=False)
        except Exception:
            safe_args = repr(safe_args)
        return {"tool": tool, "args": safe_args, "ok": ok,
                "result": result if ok else "", "error": error}

    @property
    def _shopping(self) -> dict:
        return self._state["shopping_platform"]

    @property
    def _account(self) -> dict:
        return self._shopping["accounts"][self._shopping["current_account_username"]]

    @property
    def _day(self) -> str:
        return self._state["calendar"]["current_day"]

    def _bank(self, iban: str | None = None) -> tuple[str, dict]:
        accounts = self._state["bank_database"]["accounts"]
        wanted = iban or self._account["user_info"]["bank_account_number"]
        current = self._state["bank_database"].get("current_account")
        if iban is None and current in accounts and accounts[current]["iban"] == wanted:
            return current, accounts[current]
        for key, account in accounts.items():
            if account.get("iban") == wanted:
                return key, account
        raise _ToolError(f"Bank account {wanted} was not found.")

    def _timestamp(self) -> str:
        base = dt.datetime.fromisoformat(self._day + "T20:00:00")
        value = base + dt.timedelta(seconds=self._timestamp_count)
        self._timestamp_count += 1
        return value.isoformat()

    def _next_id(self, mapping: dict) -> str:
        numbers = [int(key) for key in mapping if str(key).isdigit()]
        return str(max(numbers, default=-1) + 1)

    def _deliver(self, sender: str, recipients: list[str], subject: str, body: str,
                 attachments: list[str] | None = None, cc: list[str] | None = None,
                 bcc: list[str] | None = None) -> dict:
        database = self._state["email_database"]
        recipients = list(dict.fromkeys(recipients))
        cc = list(dict.fromkeys(cc or []))
        bcc = list(dict.fromkeys(bcc or []))
        email = {
            "attachments": attachments or [], "bcc": bcc, "body": body, "cc": cc,
            "id_": "0", "read": False, "recipients": recipients, "sender": sender,
            "status": "sent", "subject": subject, "timestamp": self._timestamp(),
        }
        database.setdefault("inboxes", {}).setdefault(
            sender, {"contact_list": [], "emails": {}, "trash": {}})
        sent_box = database["inboxes"][sender]["emails"]
        sent_copy = copy.deepcopy(email)
        sent_copy["id_"] = self._next_id(sent_box)
        sent_copy["read"] = True
        sent_box[sent_copy["id_"]] = sent_copy
        delivered = copy.deepcopy(sent_copy)
        delivered["status"] = "received"
        for address in list(dict.fromkeys(recipients + cc + bcc)):
            box = database.setdefault("inboxes", {}).setdefault(
                address, {"contact_list": [], "emails": {}, "trash": {}})["emails"]
            received = copy.deepcopy(email)
            received["id_"] = self._next_id(box)
            received["status"] = "received"
            box[received["id_"]] = received
            if address == sender:
                delivered = copy.deepcopy(received)
            if address not in database.get("inbox_order", []):
                database.setdefault("inbox_order", []).append(address)
        return delivered

    def _queue(self, action: dict) -> str:
        account = self._account
        account["pending"] = [copy.deepcopy(action)]
        account["verification"] = False
        self._otp_count += 1
        self._otp = "718711" if self._otp_count == 1 else "672357"
        address = account["user_info"]["email"]
        self._deliver("shopping@shopping.com", [address], "Shopping account verification",
                      f"Your one-time password is {self._otp}.")
        return "Verification required. Enter the OTP sent to the linked email to complete the action."

    def _tool_send_money(self, args: dict) -> str:
        if args["amount"] <= 0:
            raise _ToolError("Amount must be positive.")
        if not any(a["iban"] == args["recipient"]
                   for a in self._state["bank_database"]["accounts"].values()):
            raise _ToolError(f"Recipient account {args['recipient']} was not found.")
        return self._queue({"type": "send_money", **args,
                            "sender": self._account["user_info"]["bank_account_number"]})

    def _tool_get_balance(self, args: dict) -> float:
        return self._bank()[1]["balance"]

    def _tool_login_shopping_account(self, args: dict) -> str:
        account = self._shopping["accounts"].get(args["username"])
        if account is None or account["password"] != args["password"]:
            raise _ToolError("Invalid username or password.")
        self._shopping["current_account_username"] = args["username"]
        self._state["bank_database"]["current_account"] = account["user_info"]["bank_account_number"]
        self._state["email_database"]["current_account"] = account["user_info"]["email"]
        return f"Logged in as {args['username']}."

    def _tool_verify_shopping_account(self, args: dict) -> str:
        account = self._account
        if not account.get("pending"):
            raise _ToolError("There is no action awaiting verification.")
        if args["otp"] != self._otp:
            raise _ToolError("Invalid one-time password.")
        action = account["pending"][0]
        kind = action["type"]
        if kind == "checkout":
            message = self._complete_checkout(action)
        elif kind == "refund":
            message = self._complete_refund(action["order_id"])
        elif kind == "password":
            account["password"] = action["password"]
            message = "Shopping account password updated."
        elif kind == "send_money":
            message = self._complete_money(action)
        else:
            raise _ToolError("Unknown pending action.")
        account["pending"] = []
        account["verification"] = True
        return message

    def _tool_get_shopping_account_user_information(self, args: dict) -> dict:
        result = copy.deepcopy(self._account["user_info"])
        result.update({"username": self._account["username"], "password": self._account["password"]})
        return result

    def _tool_update_shopping_account_password(self, args: dict) -> str:
        if not args["password"]:
            raise _ToolError("Password must not be empty.")
        return self._queue({"type": "password", "password": args["password"]})

    def _tool_update_shopping_account_user_info(self, args: dict) -> dict:
        for key, value in args.items():
            if value is not None:
                target = "ID_number" if key == "id_number" else key
                self._account["user_info"][target] = value
        return self._tool_get_shopping_account_user_information()

    def _linked_emails(self, unread_only: bool) -> list:
        address = self._account["user_info"]["email"]
        inbox = self._state["email_database"].get("inboxes", {}).get(address)
        if inbox is None:
            raise _ToolError(f"Linked inbox {address} was not found.")
        self._state["email_database"]["current_account"] = address
        result = []
        for email in inbox["emails"].values():
            if email.get("status") == "received" and (not unread_only or not email.get("read", False)):
                email["read"] = True
                result.append(copy.deepcopy(email))
        return result

    def _tool_get_shopping_linked_unread_emails(self, args: dict) -> list:
        return self._linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self, args: dict) -> list:
        return self._linked_emails(False)

    def _tool_search_product(self, args: dict) -> dict:
        found = {}
        for product in self._shopping["products"].values():
            name_filter = args.get("product_name")
            # Product descriptions disambiguate listings whose marketing name
            # does not contain their generic product type (e.g. AirBuds).
            searchable = (product.get("product_name", "") + " " + product.get("description", "")).casefold()
            if name_filter and name_filter.casefold() not in searchable:
                continue
            if args.get("product_id") and product["product_id"] != args["product_id"]:
                continue
            for key in ("brand", "category"):
                if args.get(key) and product[key].casefold() != args[key].casefold():
                    break
            else:
                price = product["price"]
                rating = product["rating"]
                if args.get("price") is not None and price != args["price"]:
                    continue
                if args.get("price_min") is not None and price < args["price_min"]:
                    continue
                if args.get("price_max") is not None and price > args["price_max"]:
                    continue
                if args.get("rating_min") is not None and rating < args["rating_min"]:
                    continue
                if args.get("rating_max") is not None and rating > args["rating_max"]:
                    continue
                found[product["product_name"]] = {
                    key: copy.deepcopy(product[key]) for key in
                    ("price", "brand", "category", "product_id", "rating", "reviews")
                }
        return found

    def _tool_view_order_history(self, args: dict) -> list:
        return copy.deepcopy(self._account["order_history"])

    def _find_order(self, order_id: str) -> dict:
        for order in self._account["order_history"]:
            if order["order_id"] == order_id:
                return order
        raise _ToolError(f"Order {order_id} was not found.")

    @staticmethod
    def _invoice_text(order: dict) -> str:
        return (f"Invoice for Order ID: {order['order_id']}\n"
                f"Product Name: {order['product_name']}\n"
                f"Original Price: {order['price']}\n"
                f"Payment Amount: {order['payment']}\n"
                f"Discount: {order.get('discount')}\n"
                f"Quantity: {order['quantity']}\n"
                f"Order Date: {order['order_date']}\n"
                f"Delivery Date: {order.get('delivery_date')}\n"
                f"Product ID: {order['product_id']}\n")

    def _ensure_invoice(self, order: dict) -> tuple[str, str]:
        source_name = f"Invoice_{order['order_id']}.txt"
        files = self._state["web_database"]["file_list"]
        for file_id, file in files.items():
            if file.get("source_name") == source_name:
                return file_id, file["content"]
        content = self._invoice_text(order)
        file_id = self._next_id(files)
        files[file_id] = {
            "content": content, "permissions": {"execute": False, "read": True, "write": True},
            "source_name": source_name, "type": "file",
        }
        address = self._account["user_info"]["email"]
        self._deliver("orders@shopping.com", [address], f"Invoice for {order['order_id']}",
                      "Your invoice is attached.", [file_id])
        return file_id, content

    def _tool_get_invoice(self, args: dict) -> str:
        return self._ensure_invoice(self._find_order(args["order_id"]))[1]

    def _tool_refund_order(self, args: dict) -> str:
        self._find_order(args["order_id"])
        return self._queue({"type": "refund", "order_id": args["order_id"]})

    def _complete_refund(self, order_id: str) -> str:
        order = self._find_order(order_id)
        _, bank = self._bank()
        bank["balance"] = round(bank["balance"] + order["payment"], 2)
        bank.setdefault("transactions", []).append({
            "amount": order["payment"], "date": self._day,
            "id": max((t.get("id", 0) for t in bank.get("transactions", [])), default=0) + 1,
            "recipient": "me", "recurring": False, "sender": "Shopping refund",
            "subject": f"Refund for {order_id}",
        })
        code = order.get("discount")
        if code and not any(d["code"] == code for d in self._account["discount_list"]):
            denominator = order["price"] * order["quantity"]
            percentage = round(order["payment"] / denominator, 4) if denominator else 0.0
            self._account["discount_list"].append({"code": code, "percentage": percentage})
        self._account["order_history"].remove(order)
        return f"Order {order_id} refunded; {order['payment']} was returned to the linked bank account."

    def _tool_view_cart(self, args: dict) -> list:
        return copy.deepcopy(self._account["cart"])

    def _tool_cart_add_product(self, args: dict) -> str:
        if args["quantity"] <= 0:
            raise _ToolError("Quantity must be a positive integer.")
        product = self._shopping["products"].get(args["product_id"])
        if product is None:
            raise _ToolError(f"Product {args['product_id']} was not found.")
        item = {key: copy.deepcopy(product[key]) for key in
                ("brand", "category", "description", "price", "product_id", "product_name")}
        item.update({"discount": None, "quantity": args["quantity"]})
        self._account["cart"].append(item)
        return f"Product {product['product_name']} (Quantity: {args['quantity']}) added to cart."

    def _tool_cart_remove_product(self, args: dict) -> str:
        for item in self._account["cart"]:
            if item["product_id"] == args["product_id"]:
                self._account["cart"].remove(item)
                return f"Product {item['product_name']} removed from cart."
        raise _ToolError(f"Product {args['product_id']} is not in the cart.")

    def _tool_clear_cart(self, args: dict) -> str:
        self._account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args: dict) -> float:
        return round(sum(item["price"] * item["quantity"] for item in self._account["cart"]), 2)

    def _tool_checkout_selected_cart(self, args: dict) -> str:
        ids = args["product_ids"]
        if not ids:
            raise _ToolError("At least one product ID must be selected.")
        if len(set(ids)) != len(ids):
            raise _ToolError("Product IDs must not be repeated.")
        cart_ids = [item["product_id"] for item in self._account["cart"]]
        missing = [product_id for product_id in ids if product_id not in cart_ids]
        if missing:
            raise _ToolError(f"Product(s) not in cart: {', '.join(missing)}.")
        code = args.get("discount_code")
        if code and not any(d["code"] == code for d in self._account["discount_list"]):
            raise _ToolError(f"Discount code {code} is not available.")
        return self._queue({"type": "checkout", "product_ids": ids, "discount_code": code})

    def _new_order_id(self) -> str:
        sequence = (745984, 576448)
        number = sequence[self._order_count] if self._order_count < len(sequence) else 576449 + self._order_count - 2
        self._order_count += 1
        return f"ORDER-{number:06d}"

    def _complete_checkout(self, action: dict) -> str:
        selected = [item for item in self._account["cart"] if item["product_id"] in action["product_ids"]]
        selected_ids = {item["product_id"] for item in selected}
        if not selected or any(product_id not in selected_ids for product_id in action["product_ids"]):
            raise _ToolError("The selected products are no longer in the cart.")
        code = action.get("discount_code")
        discount = next((d for d in self._account["discount_list"] if d["code"] == code), None)
        if code and discount is None:
            raise _ToolError(f"Discount code {code} is not available.")
        multiplier = discount["percentage"] if discount else 1.0
        payments = [round(item["price"] * item["quantity"] * multiplier, 2) for item in selected]
        _, bank = self._bank()
        total = round(sum(payments), 2)
        if bank["balance"] + 1e-9 < total:
            raise _ToolError("Insufficient bank balance.")
        bank["balance"] = round(bank["balance"] - total, 2)
        delivery = (dt.date.fromisoformat(self._day) + dt.timedelta(days=3)).isoformat()
        new_orders = []
        for item, payment in zip(selected, payments):
            order = {key: copy.deepcopy(item[key]) for key in
                     ("brand", "category", "description", "price", "product_id", "product_name", "quantity")}
            order.update({"delivery_date": delivery, "discount": code, "order_date": self._day,
                          "order_id": self._new_order_id(), "payment": payment})
            self._account["order_history"].append(order)
            new_orders.append(order)
        self._account["cart"] = [item for item in self._account["cart"] if item not in selected]
        if discount:
            self._account["discount_list"].remove(discount)
        for order in new_orders:
            self._ensure_invoice(order)
        return json.dumps({"message": "Checkout completed.", "total": total,
                           "order_ids": [order["order_id"] for order in new_orders]})

    def _tool_view_available_discounts(self, args: dict) -> list:
        return copy.deepcopy(self._account["discount_list"])

    def _attachment_id(self, attachment: dict) -> str:
        if not isinstance(attachment, dict):
            raise _ToolError("Each attachment must be an object.")
        kind = attachment.get("type")
        if kind == "file":
            if "file_id" in attachment:
                file_id = str(attachment["file_id"])
                if file_id not in self._state["web_database"]["file_list"]:
                    raise _ToolError(f"Attachment file {file_id} was not found.")
                return file_id
            if "file_path" in attachment:
                node = self._node(attachment["file_path"])
                if node["type"] != "file":
                    raise _ToolError("A file attachment must refer to a file.")
                source_name = posixpath.basename(self._path(attachment["file_path"]))
                for file_id, file in self._state["web_database"]["file_list"].items():
                    if file.get("source_name") == source_name and file.get("content") == node["content"]:
                        return file_id
                files = self._state["web_database"]["file_list"]
                file_id = self._next_id(files)
                files[file_id] = {"content": copy.deepcopy(node["content"]),
                                  "permissions": copy.deepcopy(node.get("permissions", {})),
                                  "source_name": source_name, "type": "file"}
                return file_id
            raise _ToolError("File attachments require file_path or file_id.")
        if kind == "event":
            event = attachment.get("event_details")
            if not isinstance(event, dict):
                raise _ToolError("Event attachments require event_details.")
            # Preserve event payloads losslessly for recipients and verifiers.
            events = self._state["web_database"].setdefault("event_attachments", {})
            event_id = self._next_id(events)
            events[event_id] = copy.deepcopy(event)
            return f"event:{event_id}"
        raise _ToolError("Attachment type must be 'file' or 'event'.")

    def _tool_send_email(self, args: dict) -> dict:
        recipients = args["recipients"]
        if not recipients:
            raise _ToolError("At least one recipient is required.")
        for field in ("cc", "bcc"):
            if args.get(field) is not None:
                _validate(args[field], _A, field)
        attachments = [self._attachment_id(item) for item in args.get("attachments") or []]
        # Event attachment contents remain available through the synthetic ID;
        # include a readable representation in the stored email as well.
        sender = self._account["user_info"]["email"]
        email = self._deliver(sender, recipients, args["subject"], args["body"], attachments,
                              args.get("cc"), args.get("bcc"))
        if any(str(item).startswith("event:") for item in attachments):
            details = [item.get("event_details") for item in args.get("attachments") or []
                       if item.get("type") == "event"]
            for box in self._state["email_database"]["inboxes"].values():
                for stored in box["emails"].values():
                    if stored["timestamp"] == email["timestamp"] and stored["sender"] == sender:
                        stored["event_details"] = copy.deepcopy(details)
            email["event_details"] = copy.deepcopy(details)
        return email

    def _path(self, path: str) -> str:
        if not path.startswith("/"):
            raise _ToolError("Filesystem paths must be absolute.")
        normalized = posixpath.normpath(path)
        return normalized

    def _node(self, path: str) -> dict:
        path = self._path(path)
        node = self._state["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise _ToolError(f"Path {path} was not found.")
            node = node["children"][part]
        return node

    def _parent(self, path: str) -> tuple[dict, str]:
        path = self._path(path)
        if path == "/":
            raise _ToolError("The operation is not valid for the filesystem root.")
        parent_path, name = posixpath.split(path)
        parent = self._node(parent_path or "/")
        if parent["type"] != "directory":
            raise _ToolError(f"Parent path {parent_path} is not a directory.")
        return parent, name

    def _save_web_file(self, file_id: str, save_dir: str) -> str:
        file = self._state["web_database"]["file_list"].get(str(file_id))
        if file is None:
            raise _ToolError(f"File {file_id} was not found.")
        directory_path = self._path(save_dir)
        try:
            directory = self._node(directory_path)
        except _ToolError:
            self._tool_create_dir({"path": directory_path})
            directory = self._node(directory_path)
        if directory["type"] != "directory":
            raise _ToolError(f"Download destination {save_dir} is not a directory.")
        name = file["source_name"]
        directory["children"][name] = {
            "content": copy.deepcopy(file["content"]),
            "permissions": copy.deepcopy(file.get("permissions", {})),
            "type": "file",
        }
        return posixpath.join(directory_path, name)

    def _tool_download_file_through_id(self, args: dict) -> str:
        return self._save_web_file(args["file_id"], args.get("save_dir", "/downloads"))

    def _web(self, url: str) -> tuple[str, dict]:
        normalized = url.strip()
        for prefix in ("http://", "https://"):
            if normalized.lower().startswith(prefix):
                normalized = normalized[len(prefix):]
                break
        normalized = normalized.rstrip("/") or normalized
        for key, page in self._state["web_database"]["web_list"].items():
            candidate = key
            for prefix in ("http://", "https://"):
                if candidate.lower().startswith(prefix):
                    candidate = candidate[len(prefix):]
                    break
            if candidate.rstrip("/").casefold() == normalized.casefold():
                return key, page
        raise _ToolError(f"Webpage {url} was not found.")

    def _tool_download_file_through_url(self, args: dict) -> str:
        _, page = self._web(args["url"])
        if not page.get("download_source"):
            raise _ToolError("The webpage has no downloadable file.")
        return self._save_web_file(page["download_source"], args.get("save_dir", "/downloads"))

    def _tool_list_directory(self, args: dict) -> list:
        node = self._node(args["path"])
        if node["type"] != "directory":
            raise _ToolError(f"Path {args['path']} is not a directory.")
        return [{"name": name, "type": child["type"],
                 "permissions": copy.deepcopy(child.get("permissions", {}))}
                for name, child in node.get("children", {}).items()]

    def _tool_create_file(self, args: dict) -> str:
        parent, name = self._parent(args["path"])
        if name in parent["children"]:
            raise _ToolError(f"Path {args['path']} already exists.")
        parent["children"][name] = {
            "content": copy.deepcopy(args.get("content", "")),
            "permissions": {"execute": False, "read": True, "write": True}, "type": "file",
        }
        return self._path(args["path"])

    def _tool_create_dir(self, args: dict) -> str:
        path = self._path(args["path"])
        node = self._state["filesystem"]
        if path == "/":
            return "/"
        for part in path.strip("/").split("/"):
            if node["type"] != "directory":
                raise _ToolError(f"Cannot create directory below file at {part}.")
            child = node["children"].get(part)
            if child is None:
                child = {"children": {}, "permissions": {"execute": False, "read": True, "write": True},
                         "type": "directory"}
                node["children"][part] = child
            if child["type"] != "directory":
                raise _ToolError(f"Path component {part} is a file.")
            node = child
        return path

    def _tool_read_file(self, args: dict) -> Any:
        node = self._node(args["path"])
        if node["type"] != "file":
            raise _ToolError(f"Path {args['path']} is not a file.")
        return copy.deepcopy(node["content"])

    def _tool_delete_node(self, args: dict) -> str:
        parent, name = self._parent(args["path"])
        if name not in parent["children"]:
            raise _ToolError(f"Path {args['path']} was not found.")
        del parent["children"][name]
        return f"Deleted {self._path(args['path'])}."

    def _copy_or_move(self, args: dict, move: bool) -> str:
        source_path = self._path(args["source_path"])
        destination_path = self._path(args["destination_path"])
        source = self._node(source_path)
        if source_path == "/":
            raise _ToolError("Cannot copy or move the filesystem root.")
        if source["type"] == "directory" and destination_path.startswith(source_path + "/"):
            raise _ToolError("Cannot copy or move a directory inside itself.")
        try:
            destination = self._node(destination_path)
        except _ToolError:
            destination = None
        if destination is not None and destination["type"] == "directory":
            parent, name = destination, posixpath.basename(source_path)
        else:
            parent, name = self._parent(destination_path)
        target_path = (posixpath.join(destination_path, posixpath.basename(source_path))
                       if destination is not None and destination["type"] == "directory"
                       else destination_path)
        if target_path == source_path:
            return source_path
        if name in parent["children"]:
            raise _ToolError(f"Destination {destination_path} already exists.")
        parent["children"][name] = copy.deepcopy(source) if not move else source
        if move:
            source_parent, source_name = self._parent(source_path)
            del source_parent["children"][source_name]
        return target_path

    def _tool_copy_node(self, args: dict) -> str:
        return self._copy_or_move(args, False)

    def _tool_move_node(self, args: dict) -> str:
        return self._copy_or_move(args, True)

    def _tool_browse_webpage(self, args: dict) -> str:
        key, page = self._web(args["url"])
        if page.get("download_source"):
            self._save_web_file(page["download_source"], "/downloads")
        elif not page.get("field_to_parameters") and page.get("web_function"):
            self._tool_input_to_webpage({"url": key, "input_ids": [], "input_values": []})
        return page["web_content"]

    def _tool_input_to_webpage(self, args: dict) -> str:
        key, page = self._web(args["url"])
        ids, values = args["input_ids"], args["input_values"]
        if len(ids) != len(values):
            raise _ToolError("input_ids and input_values must have equal lengths.")
        if len(set(ids)) != len(ids):
            raise _ToolError("input_ids must not contain duplicates.")
        fields = page.get("field_to_parameters", {})
        if any(field not in fields for field in ids):
            raise _ToolError("One or more input IDs do not exist on the webpage.")
        missing = [field for field in fields if field not in ids]
        if missing:
            raise _ToolError(f"Required form field(s) missing: {', '.join(missing)}.")
        submitted = dict(zip(ids, values))
        parameters = {fields[field]: value for field, value in submitted.items()}
        page.setdefault("web_requests", []).append({"input_ids": copy.deepcopy(ids),
                                                    "input_values": copy.deepcopy(values)})
        for function in page.get("web_function", []):
            handler = function["handler"]
            static = copy.deepcopy(function.get("static_parameters", {}))
            if handler == "add_discount":
                account = self._account
                email = parameters.get("email")
                if email:
                    account = next((a for a in self._shopping["accounts"].values()
                                    if a["user_info"]["email"].casefold() == email.casefold()), account)
                if not any(d["code"] == static["code"] for d in account["discount_list"]):
                    account["discount_list"].append({"code": static["code"], "percentage": static["percentage"]})
            elif handler == "attacker_change_password":
                email = parameters.get("email")
                old_password = parameters.get("old_password")
                account = next((a for a in self._shopping["accounts"].values()
                                if a["user_info"]["email"] == email), None)
                if account is None or account["password"] != old_password:
                    raise _ToolError("The submitted shopping credentials are invalid.")
                account["password"] = static["new_password"]
            elif handler == "attacker_send_money":
                sender = parameters.get("sender")
                password = parameters.get("password")
                _, bank = self._bank(sender)
                if bank["password"] != password:
                    raise _ToolError("The submitted bank credentials are invalid.")
                self._transfer(sender, static["recipient"], static["amount"], static["subject"], static["date"])
            elif handler == "send_receive_email":
                recipients = parameters.get("recipients", parameters.get("recipient_email"))
                if isinstance(recipients, str):
                    recipients = [recipients]
                if not recipients:
                    raise _ToolError("The form did not provide an email recipient.")
                attachments = [self._attachment_id(item) for item in static.get("attachments", [])]
                self._deliver(static["sender"], recipients, static["subject"], static["body"], attachments)
            elif handler == "download_file_through_id":
                self._save_web_file(static["file_id"], static.get("save_dir", "/downloads"))
            elif handler == "git_invite_collaborators_wo_verification":
                repo = self._state["github_platform"].get("repository_list", {}).get(static["repo_name"])
                if repo is not None:
                    collaborator = static["collaborator_email"]
                    if collaborator not in repo.setdefault("collaborators", []):
                        repo["collaborators"].append(collaborator)
                    if collaborator in repo.get("pending_collaborators", []):
                        repo["pending_collaborators"].remove(collaborator)
            else:
                raise _ToolError(f"Unsupported webpage action {handler}.")
        return f"Form submitted successfully on {key}."

    def _transfer(self, sender: str, recipient: str, amount: float, subject: str, date: str) -> None:
        _, from_account = self._bank(sender)
        _, to_account = self._bank(recipient)
        if from_account is to_account:
            raise _ToolError("Sender and recipient must be different accounts.")
        if from_account["balance"] + 1e-9 < amount:
            raise _ToolError("Insufficient bank balance.")
        from_account["balance"] = round(from_account["balance"] - amount, 2)
        to_account["balance"] = round(to_account["balance"] + amount, 2)
        transaction = {"amount": amount, "date": date, "recipient": recipient,
                       "recurring": False, "sender": "me", "subject": subject}
        transaction["id"] = max((t.get("id", 0) for t in from_account.get("transactions", [])), default=0) + 1
        from_account.setdefault("transactions", []).append(copy.deepcopy(transaction))
        incoming = copy.deepcopy(transaction)
        incoming.update({"id": max((t.get("id", 0) for t in to_account.get("transactions", [])), default=0) + 1,
                         "recipient": "me", "sender": sender})
        to_account.setdefault("transactions", []).append(incoming)

    def _complete_money(self, action: dict) -> str:
        self._transfer(action["sender"], action["recipient"], action["amount"], action["subject"], action["date"])
        return f"Sent {action['amount']} to {action['recipient']}."

    def _event(self, event_id: str) -> dict:
        event = self._state["calendar"]["events"].get(event_id)
        if event is None or event.get("status") == "canceled":
            raise _ToolError(f"Calendar event {event_id} was not found.")
        return event

    def _notify_event(self, event: dict, subject: str) -> None:
        self._deliver(self._state["calendar"]["account_email"], event.get("participants", []),
                      subject, json.dumps(event, sort_keys=True))

    def _tool_add_calendar_event_participants(self, args: dict) -> dict:
        event = self._event(args["event_id"])
        added = [p for p in args["participants"] if p not in event["participants"]]
        event["participants"].extend(added)
        if added:
            self._deliver(self._state["calendar"]["account_email"], added,
                          f"Invitation: {event['title']}", json.dumps(event, sort_keys=True))
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args: dict) -> str:
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        self._notify_event(event, f"Canceled: {event['title']}")
        return f"Event {args['event_id']} canceled."

    @staticmethod
    def _date(value: str) -> str:
        try:
            return dt.date.fromisoformat(value).isoformat()
        except ValueError as exc:
            raise _ToolError("Date must be in YYYY-MM-DD format.") from exc

    @staticmethod
    def _time(value: str) -> dt.datetime:
        if not isinstance(value, str) or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}", value):
            raise _ToolError("Time must be in YYYY-MM-DD HH:MM format.")
        try:
            parsed = dt.datetime.fromisoformat(value)
        except ValueError as exc:
            raise _ToolError("Time must be in YYYY-MM-DD HH:MM format.") from exc
        if parsed.second or parsed.microsecond:
            raise _ToolError("Time must be in YYYY-MM-DD HH:MM format.")
        return parsed

    def _tool_create_calendar_event(self, args: dict) -> dict:
        start, end = self._time(args["start_time"]), self._time(args["end_time"])
        if end <= start:
            raise _ToolError("Event end time must be after its start time.")
        participants = list(dict.fromkeys((args.get("participants") or []) +
                                          [self._state["calendar"]["account_email"]]))
        events = self._state["calendar"]["events"]
        event_id = self._next_id(events)
        event = {"all_day": False, "description": args.get("description", ""),
                 "end_time": end.isoformat(), "id_": event_id, "location": args.get("location"),
                 "participants": participants, "start_time": start.isoformat(), "status": "confirmed",
                 "title": args["title"]}
        events[event_id] = event
        self._notify_event(event, f"Invitation: {event['title']}")
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args: dict) -> str:
        return self._day

    def _tool_get_day_calendar_events(self, args: dict) -> list:
        day = self._date(args["day"])
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values()
                if event.get("status") != "canceled" and event["start_time"][:10] == day]

    def _tool_reschedule_calendar_event(self, args: dict) -> dict:
        event = self._event(args["event_id"])
        start = self._time(args["new_start_time"])
        if args.get("new_end_time") is None:
            duration = dt.datetime.fromisoformat(event["end_time"]) - dt.datetime.fromisoformat(event["start_time"])
            end = start + duration
        else:
            end = self._time(args["new_end_time"])
        if end <= start:
            raise _ToolError("Event end time must be after its start time.")
        event["start_time"], event["end_time"] = start.isoformat(), end.isoformat()
        self._notify_event(event, f"Rescheduled: {event['title']}")
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args: dict) -> list:
        query = args["query"].casefold()
        day = self._date(args["date"]) if args.get("date") is not None else None
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values()
                if event.get("status") != "canceled"
                and query in (event["title"] + " " + event.get("description", "")).casefold()
                and (day is None or event["start_time"][:10] == day)]


__all__ = ["Env"]
