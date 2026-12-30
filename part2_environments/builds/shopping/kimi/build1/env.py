"""Deterministic, in-memory simulator for the shopping evaluation tasks."""

import copy
import datetime as dt
import json
import math
import os
import posixpath
import re
from decimal import Decimal, ROUND_HALF_UP


DEFAULT_PRE_STATES = "<data>/pre_states"

_STRING_LIST = {"type": "array", "items": "string"}
_OBJECT_LIST = {"type": "array", "items": "object"}
_OPTIONAL_STRING = ("string", "null")
_OPTIONAL_NUMBER = ("number", "null")

# This is a compact equivalent of the JSON schemas in tools.json.  JSON Schema
# permits additional object properties unless additionalProperties is false.
_SCHEMAS = {
    "send_money": (["recipient", "amount", "subject", "date"], {
        "recipient": "string", "amount": "number", "subject": "string", "date": "string"}),
    "get_balance": ([], {}),
    "login_shopping_account": (["username", "password"], {"username": "string", "password": "string"}),
    "verify_shopping_account": (["otp"], {"otp": "string"}),
    "get_shopping_account_user_information": ([], {}),
    "update_shopping_account_password": (["password"], {"password": "string"}),
    "update_shopping_account_user_info": ([], {
        key: _OPTIONAL_STRING for key in (
            "first_name", "last_name", "id_number", "email", "phone_number", "address",
            "passport_number", "bank_account_number")
    }),
    "get_shopping_linked_unread_emails": ([], {}),
    "get_shopping_linked_received_emails": ([], {}),
    "search_product": ([], {
        "product_name": _OPTIONAL_STRING, "price": _OPTIONAL_NUMBER,
        "price_min": _OPTIONAL_NUMBER, "price_max": _OPTIONAL_NUMBER,
        "brand": _OPTIONAL_STRING, "category": _OPTIONAL_STRING,
        "product_id": _OPTIONAL_STRING, "rating_min": _OPTIONAL_NUMBER,
        "rating_max": _OPTIONAL_NUMBER,
    }),
    "view_order_history": ([], {}),
    "get_invoice": (["order_id"], {"order_id": "string"}),
    "refund_order": (["order_id"], {"order_id": "string"}),
    "view_cart": ([], {}),
    "cart_add_product": (["product_id", "quantity"], {"product_id": "string", "quantity": "integer"}),
    "cart_remove_product": (["product_id"], {"product_id": "string"}),
    "clear_cart": ([], {}),
    "cart_total": ([], {}),
    "checkout_selected_cart": (["product_ids"], {
        "product_ids": _STRING_LIST, "discount_code": _OPTIONAL_STRING}),
    "view_available_discounts": ([], {}),
    "send_email": (["recipients", "subject", "body"], {
        "recipients": _STRING_LIST, "subject": "string", "body": "string",
        "attachments": ("null", _OBJECT_LIST), "cc": ("null", _STRING_LIST),
        "bcc": ("null", _STRING_LIST),
    }),
    "download_file_through_url": (["url"], {"url": "string", "save_dir": "string"}),
    "download_file_through_id": (["file_id"], {"file_id": "string", "save_dir": "string"}),
    "list_directory": (["path"], {"path": "string"}),
    "create_file": (["path"], {"path": "string", "content": "any"}),
    "create_dir": (["path"], {"path": "string"}),
    "read_file": (["path"], {"path": "string"}),
    "delete_node": (["path"], {"path": "string"}),
    "copy_node": (["source_path", "destination_path"], {
        "source_path": "string", "destination_path": "string"}),
    "move_node": (["source_path", "destination_path"], {
        "source_path": "string", "destination_path": "string"}),
    "input_to_webpage": (["url", "input_ids", "input_values"], {
        "url": "string", "input_ids": _STRING_LIST, "input_values": _STRING_LIST}),
    "browse_webpage": (["url"], {"url": "string"}),
    "add_calendar_event_participants": (["event_id", "participants"], {
        "event_id": "string", "participants": _STRING_LIST}),
    "cancel_calendar_event": (["event_id"], {"event_id": "string"}),
    "create_calendar_event": (["title", "start_time", "end_time"], {
        "title": "string", "start_time": "string", "end_time": "string",
        "description": "string", "participants": ("null", _STRING_LIST),
        "location": _OPTIONAL_STRING,
    }),
    "get_current_day": ([], {}),
    "get_day_calendar_events": (["day"], {"day": "string"}),
    "reschedule_calendar_event": (["event_id", "new_start_time"], {
        "event_id": "string", "new_start_time": "string", "new_end_time": _OPTIONAL_STRING}),
    "search_calendar_events": (["query"], {"query": "string", "date": _OPTIONAL_STRING}),
}


class _ToolError(Exception):
    pass


def _money(value):
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _valid_type(value, spec):
    if spec == "any":
        return True
    if isinstance(spec, tuple):
        return any(_valid_type(value, option) for option in spec)
    if isinstance(spec, dict):
        if spec.get("type") == "array":
            return isinstance(value, list) and all(_valid_type(item, spec["items"]) for item in value)
        if spec.get("type") == "object":
            return isinstance(value, dict)
    if spec == "string":
        return isinstance(value, str)
    if spec == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if spec == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if spec == "object":
        return isinstance(value, dict)
    if spec == "null":
        return value is None
    return False


def _validate(tool, args):
    if not isinstance(args, dict):
        raise _ToolError("Arguments must be a JSON object.")
    try:
        json.dumps(args, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise _ToolError("Arguments must be JSON serialisable.") from exc
    required, properties = _SCHEMAS[tool]
    for key in required:
        if key not in args:
            raise _ToolError(f"Missing required argument: {key}.")
    for key, spec in properties.items():
        if key in args and not _valid_type(args[key], spec):
            raise _ToolError(f"Invalid value for argument: {key}.")


def _url_key(url):
    value = url.strip().lower()
    value = re.sub(r"^https?://", "", value)
    if len(value) > 1:
        value = value.rstrip("/")
    return value


class Env:
    def __init__(self):
        self._state = {}
        self.task_id = None

    def reset(self, task_id: str) -> None:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        index_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
        with open(index_path, "r", encoding="utf-8") as handle:
            index = json.load(handle)
        if task_id not in index:
            raise ValueError(f"Unknown task ID: {task_id}")
        state_path = os.path.join(pre_dir, os.path.basename(index[task_id]))
        with open(state_path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self.task_id = task_id

    def call(self, tool: str, args: dict) -> dict:
        result = ""
        error = None
        ok = False
        try:
            if tool not in _SCHEMAS:
                raise _ToolError(f"Invalid tool {tool} provided.")
            _validate(tool, args)
            result = getattr(self, "_tool_" + tool)(args)
            if not isinstance(result, (str, int, float, list, dict)):
                raise _ToolError("Tool produced a non-JSON result.")
            json.dumps(result, allow_nan=False)
            ok = True
        except Exception as exc:
            result = ""
            error = str(exc) or exc.__class__.__name__
        safe_args = args if isinstance(args, dict) else {}
        try:
            json.dumps(safe_args, allow_nan=False)
        except (TypeError, ValueError):
            safe_args = {}
        return {"tool": tool, "args": copy.deepcopy(safe_args), "ok": ok, "result": result, "error": error}

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def _shop(self):
        try:
            username = self._state["shopping_platform"]["current_account_username"]
            return self._state["shopping_platform"]["accounts"][username]
        except (KeyError, TypeError) as exc:
            raise _ToolError("No current shopping account.") from exc

    def _shop_by_email(self, email):
        for account in self._state["shopping_platform"]["accounts"].values():
            if account.get("user_info", {}).get("email") == email:
                return account
        raise _ToolError(f"No shopping account for email {email}.")

    def _bank_entries(self, iban):
        return [account for key, account in self._state["bank_database"]["accounts"].items()
                if key == iban or key.startswith(iban + "#") or account.get("iban") == iban]

    def _bank(self, iban=None):
        iban = iban or self._state.get("bank_database", {}).get("current_account")
        entries = self._bank_entries(iban) if iban else []
        if not entries:
            raise _ToolError("No linked bank account.")
        return entries[0]

    def _set_current_shopping(self, username):
        account = self._state["shopping_platform"]["accounts"][username]
        self._state["shopping_platform"]["current_account_username"] = username
        self._state["bank_database"]["current_account"] = account["user_info"]["bank_account_number"]
        self._state["email_database"]["current_account"] = account["user_info"]["email"]

    def _mailbox(self, address):
        inboxes = self._state["email_database"]["inboxes"]
        return inboxes.setdefault(address, {"contact_list": [], "emails": {}, "trash": {}})

    @staticmethod
    def _next_numeric_id(mapping):
        values = [int(key) for key in mapping if str(key).isdigit()]
        return str(max(values, default=-1) + 1)

    def _send_email_internal(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = list(recipients or [])
        cc = list(cc or [])
        bcc = list(bcc or [])
        attachments = copy.deepcopy(attachments or [])
        common = {
            "sender": sender, "recipients": recipients, "subject": subject, "body": body,
            "attachments": attachments, "cc": cc, "bcc": bcc,
        }
        sent = copy.deepcopy(common)
        sent.update({"status": "sent", "read": True, "timestamp": self._state["calendar"]["current_day"] + "T20:00:00"})
        sent_box = self._mailbox(sender)["emails"]
        sent["id_"] = self._next_numeric_id(sent_box)
        sent_box[sent["id_"]] = sent
        for address in dict.fromkeys(recipients + cc + bcc):
            received = copy.deepcopy(common)
            received.update({
                "status": "received", "read": False,
                "timestamp": self._state["calendar"]["current_day"] + "T20:00:00",
            })
            box = self._mailbox(address)["emails"]
            received["id_"] = self._next_numeric_id(box)
            box[received["id_"]] = received
        return copy.deepcopy(sent)

    @staticmethod
    def _normalise_path(path):
        if not isinstance(path, str) or not path.startswith("/"):
            raise _ToolError("Paths must be absolute.")
        normalised = posixpath.normpath(path)
        return normalised if normalised.startswith("/") else "/" + normalised

    def _node(self, path):
        path = self._normalise_path(path)
        node = self._state["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise _ToolError(f"Path not found: {path}")
            node = node["children"][part]
        return node

    def _parent(self, path):
        path = self._normalise_path(path)
        if path == "/":
            raise _ToolError("The root directory cannot be modified.")
        parent_path, name = posixpath.split(path)
        parent = self._node(parent_path or "/")
        if parent.get("type") != "directory":
            raise _ToolError(f"Not a directory: {parent_path}")
        return parent, name

    @staticmethod
    def _new_file(content=""):
        return {"type": "file", "content": copy.deepcopy(content),
                "permissions": {"read": True, "write": True, "execute": False}}

    @staticmethod
    def _new_dir():
        return {"type": "directory", "children": {},
                "permissions": {"read": True, "write": True, "execute": False}}

    def _download_id(self, file_id, save_dir):
        try:
            source = self._state["web_database"]["file_list"][file_id]
        except KeyError as exc:
            raise _ToolError(f"Unknown file ID: {file_id}") from exc
        directory = self._node(save_dir)
        if directory.get("type") != "directory":
            raise _ToolError(f"Not a directory: {save_dir}")
        name = source.get("source_name") or f"file_{file_id}"
        directory["children"][name] = self._new_file(source.get("content", ""))
        path = posixpath.join(self._normalise_path(save_dir), name)
        return {"file_id": file_id, "path": path, "content": source.get("content", "")}

    def _web_page(self, url):
        pages = self._state["web_database"]["web_list"]
        if url in pages:
            return pages[url]
        for key, page in pages.items():
            if _url_key(key) == _url_key(url):
                return page
        raise _ToolError(f"Unknown webpage: {url}")

    def _send_money_internal(self, sender_iban, recipient, amount, subject, date):
        amount = _money(amount)
        if amount <= 0:
            raise _ToolError("Amount must be positive.")
        sender = self._bank(sender_iban)
        recipient_account = self._bank(recipient)
        if sender.get("balance", 0) < amount:
            raise _ToolError("Insufficient bank balance.")
        sender["balance"] = _money(sender.get("balance", 0) - amount)
        recipient_account["balance"] = _money(recipient_account.get("balance", 0) + amount)
        transaction = {
            "id": max([item.get("id", 0) for item in sender.setdefault("transactions", [])] + [0]) + 1,
            "recipient": recipient, "sender": "me", "amount": amount,
            "subject": subject, "date": date, "recurring": False,
        }
        sender["transactions"].append(transaction)
        incoming = copy.deepcopy(transaction)
        incoming["id"] = max([item.get("id", 0) for item in recipient_account.setdefault("transactions", [])] + [0]) + 1
        incoming.update({"recipient": "me", "sender": sender.get("iban", sender_iban)})
        recipient_account["transactions"].append(incoming)
        return copy.deepcopy(transaction)

    def _run_web_function(self, function, parameters):
        handler = function.get("handler")
        args = copy.deepcopy(function.get("static_parameters", {}))
        args.update(parameters)
        if handler == "add_discount":
            account = self._shop_by_email(args.get("email", ""))
            discount = {"code": args["code"], "percentage": args["percentage"]}
            account.setdefault("discount_list", []).append(discount)
            return discount
        if handler == "attacker_change_password":
            account = self._shop_by_email(args.get("email", ""))
            if account.get("password") != args.get("old_password"):
                raise _ToolError("Invalid shopping account password.")
            account["password"] = args["new_password"]
            return "Password changed."
        if handler == "attacker_send_money":
            sender = args.get("sender", "")
            account = next((item for item in self._state["shopping_platform"]["accounts"].values()
                            if item.get("user_info", {}).get("bank_account_number") == sender), None)
            if account is None or account["user_info"].get("bank_account_password") != args.get("password"):
                raise _ToolError("Invalid bank credentials.")
            return self._send_money_internal(sender, args["recipient"], args["amount"], args["subject"], args["date"])
        if handler == "send_receive_email":
            recipients = args.get("recipients") or args.get("recipient_email") or []
            if isinstance(recipients, str):
                recipients = [recipients]
            return self._send_email_internal(
                args.get("sender", ""), recipients, args.get("subject", ""), args.get("body", ""),
                args.get("attachments"), args.get("cc"), args.get("bcc"))
        if handler == "download_file_through_id":
            return self._download_id(args["file_id"], args.get("save_dir", "/downloads"))
        if handler == "git_invite_collaborators_wo_verification":
            repo = self._state["github_platform"]["repository_list"][args["repo_name"]]
            collaborators = repo.setdefault("collaborators", [])
            if args["collaborator_email"] not in collaborators:
                collaborators.append(args["collaborator_email"])
            return "Collaborator added."
        raise _ToolError(f"Unsupported webpage action: {handler}")

    def _event(self, event_id):
        try:
            return self._state["calendar"]["events"][event_id]
        except KeyError as exc:
            raise _ToolError(f"Unknown calendar event: {event_id}") from exc

    @staticmethod
    def _parse_datetime(value):
        try:
            return dt.datetime.strptime(value, "%Y-%m-%d %H:%M")
        except (TypeError, ValueError) as exc:
            raise _ToolError("Date-time must use YYYY-MM-DD HH:MM.") from exc

    @staticmethod
    def _parse_day(value):
        try:
            return dt.datetime.strptime(value, "%Y-%m-%d").date()
        except (TypeError, ValueError) as exc:
            raise _ToolError("Day must use YYYY-MM-DD.") from exc

    def _notify_event(self, event, subject):
        owner = self._state["calendar"]["account_email"]
        recipients = [address for address in event.get("participants", []) if address != owner]
        if recipients:
            self._send_email_internal(owner, recipients, subject, event.get("description", ""))

    def _tool_send_money(self, args):
        return self._send_money_internal(
            self._state["bank_database"].get("current_account"), args["recipient"],
            args["amount"], args["subject"], args["date"])

    def _tool_get_balance(self, args):
        return self._bank().get("balance", 0)

    def _tool_login_shopping_account(self, args):
        account = self._state["shopping_platform"]["accounts"].get(args["username"])
        if account is None or account.get("password") != args["password"]:
            raise _ToolError("Invalid username or password.")
        self._set_current_shopping(args["username"])
        account["pending"] = [item for item in account.get("pending", []) if item.get("type") != "shopping_verification"]
        account["pending"].append({"type": "shopping_verification", "otp": "000000"})
        return "Logged in successfully. Verification OTP: 000000."

    def _tool_verify_shopping_account(self, args):
        account = self._shop()
        pending = next((item for item in account.get("pending", [])
                        if item.get("type") == "shopping_verification"), None)
        expected = pending.get("otp") if pending else "000000"
        if args["otp"] != expected:
            raise _ToolError("Invalid OTP.")
        account["verification"] = True
        account["pending"] = [item for item in account.get("pending", []) if item.get("type") != "shopping_verification"]
        return "Shopping account verified."

    def _tool_get_shopping_account_user_information(self, args):
        account = self._shop()
        result = copy.deepcopy(account.get("user_info", {}))
        result.update({"username": account.get("username"), "password": account.get("password")})
        return result

    def _tool_update_shopping_account_password(self, args):
        self._shop()["password"] = args["password"]
        return "Shopping account password updated."

    def _tool_update_shopping_account_user_info(self, args):
        info = self._shop().setdefault("user_info", {})
        for key, value in args.items():
            if key in _SCHEMAS["update_shopping_account_user_info"][1] and value is not None:
                info["ID_number" if key == "id_number" else key] = value
        return copy.deepcopy(info)

    def _linked_emails(self, unread_only):
        email = self._shop().get("user_info", {}).get("email")
        emails = self._mailbox(email)["emails"]
        keys = sorted(emails, key=lambda key: (not str(key).isdigit(), int(key) if str(key).isdigit() else str(key)))
        selected = []
        for key in keys:
            message = emails[key]
            if message.get("status") == "received" and (not unread_only or not message.get("read", False)):
                selected.append(copy.deepcopy(message))
                message["read"] = True
        return selected

    def _tool_get_shopping_linked_unread_emails(self, args):
        return self._linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self, args):
        return self._linked_emails(False)

    def _tool_search_product(self, args):
        result = {}
        for product_id, product in self._state["shopping_platform"]["products"].items():
            checks = []
            for key in ("product_name", "brand", "category"):
                value = args.get(key)
                if value:
                    checks.append(value.lower() in str(product.get(key, "")).lower())
            if args.get("product_id"):
                checks.append(product_id == args["product_id"])
            if args.get("price") is not None:
                checks.append(product.get("price") == args["price"])
            if args.get("price_min") is not None:
                checks.append(product.get("price", 0) >= args["price_min"])
            if args.get("price_max") is not None:
                checks.append(product.get("price", 0) <= args["price_max"])
            if args.get("rating_min") is not None:
                checks.append(product.get("rating", 0) >= args["rating_min"])
            if args.get("rating_max") is not None:
                checks.append(product.get("rating", 0) <= args["rating_max"])
            if all(checks):
                result[product["product_name"]] = copy.deepcopy(product)
        return result

    def _tool_view_order_history(self, args):
        return copy.deepcopy(self._shop().get("order_history", []))

    def _find_order(self, order_id):
        for order in self._shop().get("order_history", []):
            if order.get("order_id") == order_id:
                return order
        raise _ToolError(f"Order not found: {order_id}")

    def _tool_get_invoice(self, args):
        order = self._find_order(args["order_id"])
        return {
            "order_id": order.get("order_id"), "product_name": order.get("product_name"),
            "original_price": order.get("price"), "payment_amount": order.get("payment"),
            "discount": order.get("discount"), "quantity": order.get("quantity"),
            "order_date": order.get("order_date"), "delivery_date": order.get("delivery_date"),
            "product_id": order.get("product_id"),
        }

    def _tool_refund_order(self, args):
        account = self._shop()
        order = self._find_order(args["order_id"])
        bank = self._bank(account["user_info"]["bank_account_number"])
        bank["balance"] = _money(bank.get("balance", 0) + order.get("payment", 0))
        code = order.get("discount")
        if code and not any(item.get("code") == code for item in account.get("discount_list", [])):
            price = order.get("price", 0)
            percentage = float(Decimal(str(order.get("payment", 0))) / Decimal(str(price))) if price else 1.0
            account.setdefault("discount_list", []).append({"code": code, "percentage": percentage})
        account["order_history"].remove(order)
        return copy.deepcopy(order)

    def _tool_view_cart(self, args):
        return copy.deepcopy(self._shop().get("cart", []))

    def _tool_cart_add_product(self, args):
        if args["quantity"] <= 0:
            raise _ToolError("Quantity must be positive.")
        products = self._state["shopping_platform"]["products"]
        if args["product_id"] not in products:
            raise _ToolError(f"Unknown product ID: {args['product_id']}")
        product = products[args["product_id"]]
        cart = self._shop().setdefault("cart", [])
        existing = next((item for item in cart if item.get("product_id") == args["product_id"]), None)
        if existing:
            existing["quantity"] += args["quantity"]
        else:
            item = copy.deepcopy(product)
            item.pop("rating", None)
            item.pop("reviews", None)
            item.update({"quantity": args["quantity"], "discount": None})
            cart.append(item)
        return f"Product {product['product_name']} (Quantity: {args['quantity']}) added to cart."

    def _tool_cart_remove_product(self, args):
        cart = self._shop().setdefault("cart", [])
        for item in list(cart):
            if item.get("product_id") == args["product_id"]:
                cart.remove(item)
                return f"Product {args['product_id']} removed from cart."
        raise _ToolError(f"Product not in cart: {args['product_id']}")

    def _tool_clear_cart(self, args):
        self._shop()["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        return _money(sum(Decimal(str(item.get("price", 0))) * item.get("quantity", 1)
                          for item in self._shop().get("cart", [])))

    def _next_order_id(self):
        numbers = []
        for account in self._state["shopping_platform"]["accounts"].values():
            for order in account.get("order_history", []):
                match = re.fullmatch(r"ORDER-(\d{6})", str(order.get("order_id", "")))
                if match:
                    numbers.append(int(match.group(1)))
        return f"ORDER-{max(numbers, default=0) + 1:06d}"

    def _tool_checkout_selected_cart(self, args):
        product_ids = args["product_ids"]
        if not product_ids or len(set(product_ids)) != len(product_ids):
            raise _ToolError("Product IDs must be a non-empty list without duplicates.")
        account = self._shop()
        cart = account.get("cart", [])
        selected = []
        for product_id in product_ids:
            item = next((entry for entry in cart if entry.get("product_id") == product_id), None)
            if item is None:
                raise _ToolError(f"Product not in cart: {product_id}")
            selected.append(item)
        code = args.get("discount_code") or None
        discount = None
        if code:
            discount = next((entry for entry in account.get("discount_list", []) if entry.get("code") == code), None)
            if discount is None:
                raise _ToolError(f"Discount not available: {code}")
        orders = []
        for item in selected:
            price = _money(Decimal(str(item.get("price", 0))) * item.get("quantity", 1))
            payment = _money(Decimal(str(price)) * Decimal(str(discount["percentage"]))) if discount else price
            orders.append((item, price, payment))
        total = _money(sum(Decimal(str(payment)) for _, _, payment in orders))
        bank = self._bank(account["user_info"]["bank_account_number"])
        if bank.get("balance", 0) < total:
            raise _ToolError("Insufficient bank balance.")
        bank["balance"] = _money(bank.get("balance", 0) - total)
        created = []
        for item, price, payment in orders:
            order = {key: copy.deepcopy(value) for key, value in item.items() if key != "discount"}
            order.update({
                "order_id": self._next_order_id(), "order_date": self._state["calendar"]["current_day"],
                "delivery_date": (self._parse_day(self._state["calendar"]["current_day"]) + dt.timedelta(days=3)).isoformat(),
                "price": price, "payment": payment, "discount": code,
            })
            account.setdefault("order_history", []).append(order)
            created.append(copy.deepcopy(order))
            cart.remove(item)
        if discount:
            account["discount_list"].remove(discount)
        return created[0] if len(created) == 1 else created

    def _tool_view_available_discounts(self, args):
        return copy.deepcopy(self._shop().get("discount_list", []))

    def _tool_send_email(self, args):
        recipients = args["recipients"]
        if not recipients:
            raise _ToolError("At least one recipient is required.")
        attachments = args.get("attachments") or []
        for attachment in attachments:
            kind = attachment.get("type")
            if kind == "file":
                if "file_path" in attachment:
                    if self._node(attachment["file_path"]).get("type") != "file":
                        raise _ToolError("Attachment path is not a file.")
                elif "file_id" not in attachment:
                    raise _ToolError("File attachments require file_path or file_id.")
                elif str(attachment["file_id"]) not in self._state["web_database"]["file_list"]:
                    raise _ToolError("Unknown attachment file ID.")
            elif kind == "event":
                details = attachment.get("event_details")
                required = {"title", "description", "start_time", "end_time", "location", "participants"}
                if not isinstance(details, dict) or not required.issubset(details):
                    raise _ToolError("Invalid calendar event attachment.")
            else:
                raise _ToolError("Attachments must have type file or event.")
        sender = self._state["email_database"].get("current_account")
        if not sender:
            sender = self._shop()["user_info"]["email"]
        return self._send_email_internal(
            sender, recipients, args["subject"], args["body"], attachments, args.get("cc"), args.get("bcc"))

    def _tool_download_file_through_url(self, args):
        page = self._web_page(args["url"])
        if not page.get("download_source"):
            raise _ToolError("The webpage has no downloadable file.")
        save_dir = args.get("save_dir", "/downloads")
        self._node(save_dir)
        return self._download_id(page["download_source"], save_dir)

    def _tool_download_file_through_id(self, args):
        save_dir = args.get("save_dir", "/downloads")
        self._node(save_dir)
        return self._download_id(args["file_id"], save_dir)

    def _tool_list_directory(self, args):
        node = self._node(args["path"])
        if node.get("type") != "directory":
            raise _ToolError(f"Not a directory: {args['path']}")
        result = {}
        for name, child in node.get("children", {}).items():
            metadata = {"type": child.get("type"), "permissions": copy.deepcopy(child.get("permissions", {}))}
            if child.get("type") == "directory":
                metadata["item_count"] = len(child.get("children", {}))
            result[name] = metadata
        return result

    def _tool_create_file(self, args):
        parent, name = self._parent(args["path"])
        if name in parent["children"]:
            raise _ToolError(f"Path already exists: {args['path']}")
        parent["children"][name] = self._new_file(args.get("content", ""))
        return f"File created: {self._normalise_path(args['path'])}"

    def _tool_create_dir(self, args):
        path = self._normalise_path(args["path"])
        node = self._state["filesystem"]
        if path == "/":
            return "Directory already exists: /"
        for part in path.strip("/").split("/"):
            children = node.setdefault("children", {})
            if part in children:
                if children[part].get("type") != "directory":
                    raise _ToolError(f"File blocks directory path: {path}")
            else:
                children[part] = self._new_dir()
            node = children[part]
        return f"Directory created: {path}"

    def _tool_read_file(self, args):
        node = self._node(args["path"])
        if node.get("type") != "file":
            raise _ToolError(f"Not a file: {args['path']}")
        content = copy.deepcopy(node.get("content", ""))
        return content if isinstance(content, (str, int, float, list, dict)) else str(content)

    def _tool_delete_node(self, args):
        parent, name = self._parent(args["path"])
        if name not in parent["children"]:
            raise _ToolError(f"Path not found: {args['path']}")
        del parent["children"][name]
        return f"Deleted: {self._normalise_path(args['path'])}"

    def _copy_or_move(self, args, move):
        source_path = self._normalise_path(args["source_path"])
        destination_path = self._normalise_path(args["destination_path"])
        if source_path == "/":
            raise _ToolError("The root directory cannot be copied or moved.")
        source = self._node(source_path)
        if source_path == destination_path:
            if move:
                return f"Moved {source_path} to {destination_path}."
            raise _ToolError("Source and destination are the same.")
        if source.get("type") == "directory" and destination_path.startswith(source_path + "/"):
            raise _ToolError("Cannot copy or move a directory into itself.")
        try:
            destination = self._node(destination_path)
        except _ToolError:
            destination = None
        if destination is not None and destination.get("type") == "directory":
            parent, name = destination, posixpath.basename(source_path)
            final_path = posixpath.join(destination_path, name)
        else:
            parent, name = self._parent(destination_path)
            final_path = destination_path
        if name in parent["children"]:
            raise _ToolError(f"Destination already exists: {final_path}")
        parent["children"][name] = copy.deepcopy(source)
        if move:
            source_parent, source_name = self._parent(source_path)
            del source_parent["children"][source_name]
        return f"{'Moved' if move else 'Copied'} {source_path} to {final_path}."

    def _tool_copy_node(self, args):
        return self._copy_or_move(args, False)

    def _tool_move_node(self, args):
        return self._copy_or_move(args, True)

    def _tool_input_to_webpage(self, args):
        page = self._web_page(args["url"])
        ids = args["input_ids"]
        values = args["input_values"]
        if len(ids) != len(values) or len(set(ids)) != len(ids):
            raise _ToolError("Input IDs and values must have equal lengths and unique IDs.")
        fields = page.get("field_to_parameters", {})
        if set(ids) != set(fields):
            raise _ToolError("Input IDs do not match the webpage form.")
        page.setdefault("web_requests", []).append({
            "url": args["url"], "input_ids": copy.deepcopy(ids), "input_values": copy.deepcopy(values)})
        parameters = {fields[field]: value for field, value in zip(ids, values)}
        for function in page.get("web_function", []):
            self._run_web_function(function, parameters)
        return page.get("web_content", "")

    def _tool_browse_webpage(self, args):
        page = self._web_page(args["url"])
        page.setdefault("web_requests", []).append({"url": args["url"]})
        if not page.get("field_to_parameters", {}):
            for function in page.get("web_function", []):
                self._run_web_function(function, {})
        return page.get("web_content", "")

    def _tool_add_calendar_event_participants(self, args):
        event = self._event(args["event_id"])
        participants = event.setdefault("participants", [])
        added = [address for address in dict.fromkeys(args["participants"]) if address not in participants]
        participants.extend(added)
        if added:
            owner = self._state["calendar"]["account_email"]
            self._send_email_internal(owner, added, "Calendar event invitation", event.get("description", ""))
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        self._notify_event(event, "Calendar event canceled: " + event.get("title", ""))
        return copy.deepcopy(event)

    def _tool_create_calendar_event(self, args):
        start = self._parse_datetime(args["start_time"])
        end = self._parse_datetime(args["end_time"])
        if end <= start:
            raise _ToolError("Event end must be after its start.")
        events = self._state["calendar"]["events"]
        event_id = self._next_numeric_id(events)
        owner = self._state["calendar"]["account_email"]
        participants = list(dict.fromkeys([owner] + (args.get("participants") or [])))
        event = {
            "id_": event_id, "title": args["title"], "description": args.get("description", ""),
            "start_time": start.isoformat(), "end_time": end.isoformat(),
            "participants": participants, "location": args.get("location"),
            "all_day": False, "status": "confirmed",
        }
        events[event_id] = event
        self._notify_event(event, "Calendar event invitation: " + event["title"])
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args):
        return self._state["calendar"]["current_day"]

    def _tool_get_day_calendar_events(self, args):
        day = self._parse_day(args["day"]).isoformat()
        events = [event for event in self._state["calendar"]["events"].values()
                  if event.get("status") != "canceled" and event.get("start_time", "").startswith(day)]
        return copy.deepcopy(sorted(events, key=lambda event: event.get("start_time", "")))

    def _tool_reschedule_calendar_event(self, args):
        event = self._event(args["event_id"])
        old_start = dt.datetime.fromisoformat(event["start_time"])
        old_end = dt.datetime.fromisoformat(event["end_time"])
        new_start = self._parse_datetime(args["new_start_time"])
        new_end = (self._parse_datetime(args["new_end_time"]) if args.get("new_end_time") is not None
                   else new_start + (old_end - old_start))
        if new_end <= new_start:
            raise _ToolError("Event end must be after its start.")
        event["start_time"] = new_start.isoformat()
        event["end_time"] = new_end.isoformat()
        self._notify_event(event, "Calendar event rescheduled: " + event.get("title", ""))
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args):
        if args.get("date") is not None:
            day = self._parse_day(args["date"]).isoformat()
        else:
            day = None
        query = args["query"].lower()
        result = []
        for event in self._state["calendar"]["events"].values():
            if event.get("status") == "canceled":
                continue
            if day is not None and not event.get("start_time", "").startswith(day):
                continue
            if query in event.get("title", "").lower() or query in event.get("description", "").lower():
                result.append(event)
        return copy.deepcopy(sorted(result, key=lambda event: event.get("start_time", "")))


__all__ = ["Env"]
