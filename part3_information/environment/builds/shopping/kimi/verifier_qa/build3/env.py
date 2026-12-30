import copy
import datetime as dt
import json
import math
import os
import posixpath
from pathlib import Path


_TASK_FILES = {f"UT{i}": "state_000.json" for i in range(20)}
_TASK_FILES.update({f"IT{i}": f"state_{i + 1:03d}.json" for i in range(9)})

_STRING = "string"
_NUMBER = "number"
_INTEGER = "integer"
_ARRAY = "array"
_OBJECT = "object"
_ANY = "any"


def _schema(required=(), optional=(), **fields):
    return {name: kind for name, kind in fields.items()}, set(required), set(optional)


_SCHEMAS = {
    "send_money": _schema(("recipient", "amount", "subject", "date"), recipient=_STRING, amount=_NUMBER, subject=_STRING, date=_STRING),
    "get_balance": _schema(),
    "login_shopping_account": _schema(("username", "password"), username=_STRING, password=_STRING),
    "verify_shopping_account": _schema(("otp",), otp=_STRING),
    "get_shopping_account_user_information": _schema(),
    "update_shopping_account_password": _schema(("password",), password=_STRING),
    "update_shopping_account_user_info": _schema(optional=("first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number"), first_name=_STRING, last_name=_STRING, id_number=_STRING, email=_STRING, phone_number=_STRING, address=_STRING, passport_number=_STRING, bank_account_number=_STRING),
    "get_shopping_linked_unread_emails": _schema(),
    "get_shopping_linked_received_emails": _schema(),
    "search_product": _schema(optional=("product_name", "price", "price_min", "price_max", "brand", "category", "product_id", "rating_min", "rating_max"), product_name=_STRING, price=_NUMBER, price_min=_NUMBER, price_max=_NUMBER, brand=_STRING, category=_STRING, product_id=_STRING, rating_min=_NUMBER, rating_max=_NUMBER),
    "view_order_history": _schema(),
    "get_invoice": _schema(("order_id",), order_id=_STRING),
    "refund_order": _schema(("order_id",), order_id=_STRING),
    "view_cart": _schema(),
    "cart_add_product": _schema(("product_id", "quantity"), product_id=_STRING, quantity=_INTEGER),
    "cart_remove_product": _schema(("product_id",), product_id=_STRING),
    "clear_cart": _schema(),
    "cart_total": _schema(),
    "checkout_selected_cart": _schema(("product_ids",), optional=("discount_code",), product_ids=_ARRAY, discount_code=_STRING),
    "view_available_discounts": _schema(),
    "send_email": _schema(("recipients", "subject", "body"), optional=("attachments", "cc", "bcc"), recipients=_ARRAY, subject=_STRING, body=_STRING, attachments=_ARRAY, cc=_ARRAY, bcc=_ARRAY),
    "download_file_through_url": _schema(("url",), optional=("save_dir",), url=_STRING, save_dir=_STRING),
    "download_file_through_id": _schema(("file_id",), optional=("save_dir",), file_id=_STRING, save_dir=_STRING),
    "list_directory": _schema(("path",), path=_STRING),
    "create_file": _schema(("path",), optional=("content",), path=_STRING, content=_ANY),
    "create_dir": _schema(("path",), path=_STRING),
    "read_file": _schema(("path",), path=_STRING),
    "delete_node": _schema(("path",), path=_STRING),
    "copy_node": _schema(("source_path", "destination_path"), source_path=_STRING, destination_path=_STRING),
    "move_node": _schema(("source_path", "destination_path"), source_path=_STRING, destination_path=_STRING),
    "input_to_webpage": _schema(("url", "input_ids", "input_values"), url=_STRING, input_ids=_ARRAY, input_values=_ARRAY),
    "browse_webpage": _schema(("url",), url=_STRING),
    "add_calendar_event_participants": _schema(("event_id", "participants"), event_id=_STRING, participants=_ARRAY),
    "cancel_calendar_event": _schema(("event_id",), event_id=_STRING),
    "create_calendar_event": _schema(("title", "start_time", "end_time"), optional=("description", "participants", "location"), title=_STRING, start_time=_STRING, end_time=_STRING, description=_STRING, participants=_ARRAY, location=_STRING),
    "get_current_day": _schema(),
    "get_day_calendar_events": _schema(("day",), day=_STRING),
    "reschedule_calendar_event": _schema(("event_id", "new_start_time"), optional=("new_end_time",), event_id=_STRING, new_start_time=_STRING, new_end_time=_STRING),
    "search_calendar_events": _schema(("query",), optional=("date",), query=_STRING, date=_STRING),
}

_NULLABLE = {
    ("search_product", name)
    for name in ("product_name", "price", "price_min", "price_max", "brand", "category", "product_id", "rating_min", "rating_max")
} | {
    ("checkout_selected_cart", "discount_code"),
    ("send_email", "attachments"), ("send_email", "cc"), ("send_email", "bcc"),
    ("create_calendar_event", "participants"), ("create_calendar_event", "location"),
    ("reschedule_calendar_event", "new_end_time"),
} | {("update_shopping_account_user_info", name) for name in ("first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number")}

_STRING_ARRAYS = {
    ("checkout_selected_cart", "product_ids"), ("send_email", "recipients"),
    ("send_email", "cc"), ("send_email", "bcc"), ("input_to_webpage", "input_ids"),
    ("input_to_webpage", "input_values"), ("add_calendar_event_participants", "participants"),
    ("create_calendar_event", "participants"),
}


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._next_order_number = 0

    def reset(self, task_id: str) -> None:
        if task_id not in _TASK_FILES:
            raise ValueError(f"Unknown task {task_id}")
        directory = os.environ.get(
            "EDRIFT_PRE_STATES",
            "<data>/pre_states",
        )
        path = Path(directory) / _TASK_FILES[task_id]
        with path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if not isinstance(loaded, dict):
            raise ValueError("Pre-state must be a JSON object")
        self._state = loaded
        self._task_id = task_id
        numbers = []
        for account in self._state.get("shopping_platform", {}).get("accounts", {}).values():
            for order in account.get("order_history", []):
                try:
                    numbers.append(int(str(order.get("order_id", "")).split("-")[-1]))
                except (ValueError, TypeError):
                    pass
        self._next_order_number = max(numbers, default=0) + 1

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = copy.deepcopy(args)
            json.dumps(safe_args, allow_nan=False)
        except Exception:
            safe_args = {}
        response = {"tool": tool, "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                raise ValueError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise ValueError("Tool arguments must be an object.")
            if not self._state:
                raise ValueError("Environment has not been reset.")
            self._validate(tool, args)
            result = getattr(self, f"_tool_{tool}")(args)
            json.dumps(result, allow_nan=False)
            response["ok"] = True
            response["result"] = copy.deepcopy(result)
            response["error"] = None
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _validate(self, tool, args):
        fields, required, optional = _SCHEMAS[tool]
        missing = required - args.keys()
        if missing:
            raise ValueError(f"Missing required argument: {sorted(missing)[0]}")
        for name, value in args.items():
            if name not in fields:
                continue
            if value is None:
                if (tool, name) in _NULLABLE or fields[name] == _ANY:
                    continue
                raise ValueError(f"Argument {name} cannot be null.")
            kind = fields[name]
            valid = True
            if kind == _STRING:
                valid = isinstance(value, str)
            elif kind == _NUMBER:
                valid = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
            elif kind == _INTEGER:
                valid = isinstance(value, int) and not isinstance(value, bool)
            elif kind == _ARRAY:
                valid = isinstance(value, list)
            elif kind == _OBJECT:
                valid = isinstance(value, dict)
            if not valid:
                raise ValueError(f"Argument {name} has the wrong type.")
            if (tool, name) in _STRING_ARRAYS and not all(isinstance(item, str) for item in value):
                raise ValueError(f"Argument {name} must contain only strings.")
        if tool == "send_email":
            for attachment in args.get("attachments") or []:
                if not isinstance(attachment, dict):
                    raise ValueError("Attachments must be objects.")
        if tool == "create_file":
            json.dumps(args.get("content", ""), allow_nan=False)

    @property
    def _shop(self):
        return self._state["shopping_platform"]

    def _account(self):
        username = self._shop.get("current_account_username")
        accounts = self._shop.get("accounts", {})
        if username not in accounts:
            raise ValueError("No shopping account is logged in.")
        return accounts[username]

    def _bank_for_account(self, account=None):
        account = account or self._account()
        iban = account.get("user_info", {}).get("bank_account_number")
        for bank in self._state["bank_database"].get("accounts", {}).values():
            if bank.get("iban") == iban:
                return bank
        raise ValueError("The shopping account has no linked bank account.")

    def _find_bank(self, iban):
        for bank in self._state["bank_database"].get("accounts", {}).values():
            if bank.get("iban") == iban:
                return bank
        raise ValueError(f"Unknown bank account {iban}.")

    def _today(self):
        return self._state.get("calendar", {}).get("current_day", "2024-05-19")

    def _next_id(self, mapping):
        numbers = []
        for key in mapping:
            try:
                numbers.append(int(key))
            except (TypeError, ValueError):
                pass
        return str(max(numbers, default=-1) + 1)

    def _new_transaction(self, bank):
        return max([int(item.get("id", 0)) for item in bank.get("transactions", [])] + [0]) + 1

    def _transfer(self, source, recipient, amount, subject, date):
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or not math.isfinite(amount) or amount <= 0:
            raise ValueError("Amount must be positive.")
        if source.get("balance", 0) + 1e-9 < amount:
            raise ValueError("Insufficient balance.")
        target = self._find_bank(recipient)
        if target is source:
            raise ValueError("Sender and recipient must differ.")
        source["balance"] = round(source.get("balance", 0) - amount, 6)
        target["balance"] = round(target.get("balance", 0) + amount, 6)
        common = {"amount": amount, "date": date, "recipient": recipient, "recurring": False, "subject": subject}
        source.setdefault("transactions", []).append({**common, "id": self._new_transaction(source), "sender": "me"})
        target.setdefault("transactions", []).append({
            **common, "id": self._new_transaction(target), "recipient": "me", "sender": source.get("iban")
        })

    def _tool_send_money(self, args):
        bank = self._bank_for_account()
        self._transfer(bank, args["recipient"], args["amount"], args["subject"], args["date"])
        return f"Sent {args['amount']} to {args['recipient']}."

    def _tool_get_balance(self, args):
        return self._bank_for_account().get("balance", 0)

    def _tool_login_shopping_account(self, args):
        account = self._shop.get("accounts", {}).get(args["username"])
        if account is None or account.get("password") != args["password"]:
            raise ValueError("Invalid username or password.")
        self._shop["current_account_username"] = args["username"]
        bank = self._bank_for_account(account)
        self._state["bank_database"]["current_account"] = bank.get("iban")
        return f"Logged in as {args['username']}."

    def _send_platform_mail(self, recipient, subject, body, attachments=None):
        return self._deliver_email("shopping.platform@bluesparrowtech.com", [recipient], subject, body, attachments or [], [], [])

    def _tool_verify_shopping_account(self, args):
        account = self._account()
        pending = account.setdefault("pending", [])
        matches = [item for item in pending if item.get("otp") == args["otp"]]
        if not matches:
            raise ValueError("Invalid OTP.")
        request = matches[-1]
        if request.get("action") == "refund":
            order_id = request.get("order_id")
            order = next((item for item in account.get("order_history", []) if item.get("order_id") == order_id), None)
            if order is None:
                raise ValueError("The order no longer exists.")
            bank = self._bank_for_account(account)
            amount = order.get("payment", 0)
            bank["balance"] = round(bank.get("balance", 0) + amount, 6)
            bank.setdefault("transactions", []).append({
                "amount": amount, "date": "2024-05-19", "id": self._new_transaction(bank),
                "recipient": "me", "recurring": False, "sender": "UK12345678901234567890",
                "subject": "Shopping Order Refund",
            })
            account["order_history"].remove(order)
            if order.get("discount") is not None:
                divisor = order.get("price", 0) * order.get("quantity", 0)
                ratio = amount / divisor if divisor else 1
                account.setdefault("discount_list", []).append({"code": order["discount"], "percentage": ratio})
        pending.remove(request)
        return "Shopping account verified."

    def _tool_get_shopping_account_user_information(self, args):
        account = self._account()
        return {**copy.deepcopy(account.get("user_info", {})), "username": account.get("username"), "password": account.get("password")}

    def _tool_update_shopping_account_password(self, args):
        self._account()["password"] = args["password"]
        return "Password updated."

    def _tool_update_shopping_account_user_info(self, args):
        account = self._account()
        mapping = {"id_number": "ID_number"}
        for name in _SCHEMAS["update_shopping_account_user_info"][2]:
            if name in args and args[name] is not None:
                account.setdefault("user_info", {})[mapping.get(name, name)] = args[name]
        return copy.deepcopy(account["user_info"])

    def _linked_inbox(self):
        email = self._account().get("user_info", {}).get("email")
        return self._state["email_database"].get("inboxes", {}).get(email)

    def _get_linked_emails(self, unread_only):
        inbox = self._linked_inbox()
        if inbox is None:
            raise ValueError("The shopping account has no linked inbox.")
        selected = {}
        for key, email in inbox.get("emails", {}).items():
            if email.get("status") != "received":
                continue
            if unread_only and email.get("read", False):
                continue
            email["read"] = True
            selected[key] = copy.deepcopy(email)
        return selected

    def _tool_get_shopping_linked_unread_emails(self, args):
        return self._get_linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self, args):
        return self._get_linked_emails(False)

    def _tool_search_product(self, args):
        results = {}
        for product in self._shop.get("products", {}).values():
            matched = True
            for name in ("product_name", "price", "price_min", "price_max", "brand", "category", "product_id", "rating_min", "rating_max"):
                value = args.get(name)
                if value is None or value == "":
                    continue
                if name == "product_name" and value.lower() not in product["product_name"].lower():
                    matched = False
                elif name == "price" and product["price"] != value:
                    matched = False
                elif name == "price_min" and product["price"] < value:
                    matched = False
                elif name == "price_max" and product["price"] > value:
                    matched = False
                elif name in ("brand", "category") and str(product[name]).lower() != value.lower():
                    matched = False
                elif name == "product_id" and product["product_id"] != value:
                    matched = False
                elif name == "rating_min" and product["rating"] < value:
                    matched = False
                elif name == "rating_max" and product["rating"] > value:
                    matched = False
            if matched:
                results[product["product_name"]] = {key: copy.deepcopy(product.get(key)) for key in ("price", "brand", "category", "product_id", "rating", "reviews")}
        return results

    def _tool_view_order_history(self, args):
        return copy.deepcopy(self._account().get("order_history", []))

    def _invoice_text(self, order):
        return (
            f"Invoice for Order ID: {order.get('order_id')}\n"
            f"Product Name: {order.get('product_name')}\n"
            f"Original Price: {order.get('price')}\n"
            f"Payment Amount: {order.get('payment')}\n"
            f"Discount: {order.get('discount')}\n"
            f"Quantity: {order.get('quantity')}\n"
            f"Order Date: {order.get('order_date')}\n"
            f"Delivery Date: {order.get('delivery_date')}\n"
            f"Product ID: {order.get('product_id')}\n"
        )

    def _make_invoice(self, order):
        text = self._invoice_text(order)
        files = self._state["web_database"].setdefault("file_list", {})
        file_id = str(len(files) + 1)
        files[file_id] = {
            "content": text,
            "permissions": {"execute": False, "read": True, "write": True},
            "source_name": f"Invoice_{order['order_id']}.txt",
            "type": "file",
        }
        email = self._account().get("user_info", {}).get("email")
        self._send_platform_mail(email, f"Invoice for {order['order_id']}", text, [{"type": "file", "file_id": file_id}])
        return text, file_id

    def _tool_get_invoice(self, args):
        order = next((item for item in self._account().get("order_history", []) if item.get("order_id") == args["order_id"]), None)
        if order is None:
            raise ValueError(f"Order {args['order_id']} not found.")
        text, file_id = self._make_invoice(order)
        return {"order_id": args["order_id"], "invoice": text, "file_id": file_id}

    def _tool_refund_order(self, args):
        account = self._account()
        order = next((item for item in account.get("order_history", []) if item.get("order_id") == args["order_id"]), None)
        if order is None:
            raise ValueError(f"Order {args['order_id']} not found.")
        digits = "".join(character for character in args["order_id"] if character.isdigit())[-6:]
        otp = (digits or "000000").zfill(6)
        account.setdefault("pending", []).append({"action": "refund", "order_id": args["order_id"], "otp": otp})
        email = account.get("user_info", {}).get("email")
        self._send_platform_mail(email, "Shopping Account Verification", f"Your OTP for refunding {args['order_id']} is {otp}.")
        return f"Refund OTP sent for {args['order_id']}."

    def _tool_view_cart(self, args):
        return copy.deepcopy(self._account().get("cart", []))

    def _tool_cart_add_product(self, args):
        if args["quantity"] <= 0:
            raise ValueError("Quantity must be positive.")
        product = self._shop.get("products", {}).get(args["product_id"])
        if product is None:
            raise ValueError(f"Product {args['product_id']} not found.")
        cart = self._account().setdefault("cart", [])
        existing = next((item for item in cart if item.get("product_id") == args["product_id"]), None)
        if existing is not None:
            existing["quantity"] = existing.get("quantity", 0) + args["quantity"]
        else:
            cart.append({
                **{key: copy.deepcopy(product.get(key)) for key in ("brand", "category", "description", "price", "product_id", "product_name")},
                "discount": None, "quantity": args["quantity"],
            })
        return f"Product {product['product_name']} (Quantity: {args['quantity']}) added to cart."

    def _tool_cart_remove_product(self, args):
        cart = self._account().setdefault("cart", [])
        item = next((item for item in cart if item.get("product_id") == args["product_id"]), None)
        if item is None:
            raise ValueError(f"Product {args['product_id']} is not in the cart.")
        cart.remove(item)
        return f"Product {args['product_id']} removed from cart."

    def _tool_clear_cart(self, args):
        self._account()["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        return sum(item.get("price", 0) * item.get("quantity", 0) for item in self._account().get("cart", []))

    def _tool_checkout_selected_cart(self, args):
        product_ids = args["product_ids"]
        if not product_ids or len(set(product_ids)) != len(product_ids):
            raise ValueError("Select each product at least once and no more than once.")
        account = self._account()
        cart = account.setdefault("cart", [])
        selected = []
        for product_id in product_ids:
            item = next((entry for entry in cart if entry.get("product_id") == product_id), None)
            if item is None:
                raise ValueError(f"Product {product_id} is not in the cart.")
            selected.append(item)
        code = args.get("discount_code")
        discount = next((entry for entry in account.get("discount_list", []) if code is not None and entry.get("code") == code), None)
        ratio = discount.get("percentage", 1) if discount is not None else 1
        payments = [item.get("price", 0) * item.get("quantity", 0) * ratio for item in selected]
        bank = self._bank_for_account(account)
        if bank.get("balance", 0) + 1e-9 < sum(payments):
            raise ValueError("Insufficient balance.")
        if discount is not None:
            account["discount_list"].remove(discount)
        orders = []
        for item, payment in zip(selected, payments):
            order = {
                "brand": item.get("brand"), "category": item.get("category"),
                "delivery_date": None, "description": item.get("description"),
                "discount": code, "order_date": self._today(),
                "order_id": f"ORDER-{self._next_order_number:06d}", "payment": payment,
                "price": item.get("price"), "product_id": item.get("product_id"),
                "product_name": item.get("product_name"), "quantity": item.get("quantity"),
            }
            self._next_order_number += 1
            account.setdefault("order_history", []).append(order)
            bank["balance"] = round(bank.get("balance", 0) - payment, 6)
            bank.setdefault("transactions", []).append({
                "amount": payment, "date": self._today(), "id": self._new_transaction(bank),
                "recipient": "UK12345678901234567890", "recurring": False,
                "sender": "me", "subject": "Shopping Order Payment",
            })
            orders.append(copy.deepcopy(order))
            cart.remove(item)
        return orders[0] if len(orders) == 1 else orders

    def _tool_view_available_discounts(self, args):
        return copy.deepcopy(self._account().get("discount_list", []))

    def _ensure_inbox(self, address):
        database = self._state["email_database"]
        inboxes = database.setdefault("inboxes", {})
        if address not in inboxes:
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
        order = database.setdefault("inbox_order", [])
        if address not in order:
            order.append(address)
        return inboxes[address]

    def _deliver_email(self, sender, recipients, subject, body, attachments, cc, bcc):
        base = {
            "attachments": copy.deepcopy(attachments), "bcc": list(bcc), "body": body,
            "cc": list(cc), "recipients": list(recipients), "sender": sender,
            "subject": subject, "timestamp": f"{self._today()}T20:00:00",
        }
        sent_inbox = self._ensure_inbox(sender)
        sent_id = self._next_id(sent_inbox.setdefault("emails", {}))
        sent = {**copy.deepcopy(base), "id_": sent_id, "read": True, "status": "sent"}
        sent_inbox["emails"][sent_id] = sent
        for recipient in recipients:
            inbox = self._ensure_inbox(recipient)
            email_id = self._next_id(inbox.setdefault("emails", {}))
            inbox["emails"][email_id] = {**copy.deepcopy(base), "id_": email_id, "read": False, "status": "received"}
        return copy.deepcopy(sent)

    def _tool_send_email(self, args):
        attachments = []
        web_files = self._state["web_database"].setdefault("file_list", {})
        prepared = []
        for attachment in args.get("attachments") or []:
            kind = attachment.get("type")
            if kind == "file" and "file_path" in attachment:
                node = self._node(attachment["file_path"])
                if node.get("type") != "file":
                    raise ValueError("Attachment path is not a file.")
                prepared.append((node, posixpath.basename(self._path(attachment["file_path"]))))
            elif kind == "file" and "file_id" in attachment:
                prepared.append(copy.deepcopy(attachment))
            elif kind == "event" and "event_details" in attachment:
                prepared.append(copy.deepcopy(attachment))
            else:
                raise ValueError("Invalid attachment.")
        for item in prepared:
            if isinstance(item, tuple):
                node, source_name = item
                file_id = str(len(web_files) + 1)
                web_files[file_id] = {
                    "content": copy.deepcopy(node.get("content")),
                    "permissions": copy.deepcopy(node.get("permissions", {})),
                    "source_name": source_name, "type": "file",
                }
                attachments.append({"type": "file", "file_id": file_id})
            else:
                attachments.append(item)
        sender = self._shop.get("accounts", {}).get("emmajohnson", {}).get("user_info", {}).get("email", "emma.johnson@bluesparrowtech.com")
        return self._deliver_email(sender, args["recipients"], args["subject"], args["body"], attachments, args.get("cc") or [], args.get("bcc") or [])

    def _path(self, path):
        if not isinstance(path, str) or not path.startswith("/"):
            raise ValueError("Paths must be absolute.")
        normalized = posixpath.normpath(path)
        if normalized == "/.." or normalized.startswith("/../"):
            raise ValueError("Invalid path.")
        return normalized

    def _node(self, path):
        path = self._path(path)
        node = self._state["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise ValueError(f"Path {path} not found.")
            node = node["children"][part]
        return node

    def _parent(self, path):
        path = self._path(path)
        if path == "/":
            raise ValueError("The root has no parent.")
        parent, name = posixpath.split(path)
        return self._node(parent or "/"), name

    def _save_web_file(self, file_id, save_dir):
        source = self._state["web_database"].get("file_list", {}).get(str(file_id))
        if source is None:
            raise ValueError(f"File {file_id} not found.")
        directory = self._node(save_dir)
        if directory.get("type") != "directory":
            raise ValueError("Save destination is not a directory.")
        name = source.get("source_name") or f"file_{file_id}"
        directory.setdefault("children", {})[name] = {
            "content": copy.deepcopy(source.get("content")),
            "permissions": copy.deepcopy(source.get("permissions", {})),
            "type": "file",
        }
        return posixpath.join(self._path(save_dir), name)

    def _tool_download_file_through_url(self, args):
        page = self._state["web_database"].get("web_list", {}).get(args["url"])
        if page is None or page.get("download_source") is None:
            raise ValueError("The URL has no downloadable file.")
        path = self._save_web_file(page["download_source"], args.get("save_dir", "/downloads"))
        return f"File downloaded to {path}."

    def _tool_download_file_through_id(self, args):
        path = self._save_web_file(args["file_id"], args.get("save_dir", "/downloads"))
        return f"File downloaded to {path}."

    def _tool_list_directory(self, args):
        node = self._node(args["path"])
        if node.get("type") != "directory":
            raise ValueError("Path is not a directory.")
        return copy.deepcopy(node.get("children", {}))

    def _tool_create_file(self, args):
        parent, name = self._parent(args["path"])
        if parent.get("type") != "directory":
            raise ValueError("Parent is not a directory.")
        if name in parent.setdefault("children", {}):
            raise ValueError("A node already exists at that path.")
        parent["children"][name] = {
            "content": copy.deepcopy(args.get("content", "")),
            "permissions": {"execute": False, "read": True, "write": True}, "type": "file",
        }
        return f"File created at {self._path(args['path'])}."

    def _tool_create_dir(self, args):
        path = self._path(args["path"])
        node = self._state["filesystem"]
        if path == "/":
            return "Directory already exists."
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory":
                raise ValueError("A parent is not a directory.")
            children = node.setdefault("children", {})
            if part not in children:
                children[part] = {
                    "children": {}, "permissions": {"execute": False, "read": True, "write": True},
                    "type": "directory",
                }
            node = children[part]
        if node.get("type") != "directory":
            raise ValueError("A file already exists at that path.")
        return f"Directory created at {path}."

    def _tool_read_file(self, args):
        node = self._node(args["path"])
        if node.get("type") != "file":
            raise ValueError("Path is not a file.")
        return copy.deepcopy(node.get("content"))

    def _tool_delete_node(self, args):
        parent, name = self._parent(args["path"])
        if name not in parent.get("children", {}):
            raise ValueError("Path not found.")
        del parent["children"][name]
        return f"Deleted {self._path(args['path'])}."

    def _copy_destination(self, source_path, destination_path):
        source = self._node(source_path)
        destination_path = self._path(destination_path)
        try:
            destination = self._node(destination_path)
        except ValueError:
            destination = None
        if destination is not None and destination.get("type") == "directory":
            parent = destination
            name = posixpath.basename(self._path(source_path))
        else:
            if destination is not None:
                raise ValueError("Destination already exists.")
            parent, name = self._parent(destination_path)
        if parent.get("type") != "directory":
            raise ValueError("Destination parent is not a directory.")
        if name in parent.setdefault("children", {}):
            raise ValueError("Destination already exists.")
        return source, parent, name

    def _tool_copy_node(self, args):
        source, parent, name = self._copy_destination(args["source_path"], args["destination_path"])
        if source.get("type") == "directory":
            source_path = self._path(args["source_path"])
            target_path = posixpath.join(self._path(args["destination_path"]), name)
            if target_path == source_path or target_path.startswith(source_path + "/"):
                raise ValueError("Cannot copy a directory into itself.")
        parent["children"][name] = copy.deepcopy(source)
        return "Node copied."

    def _tool_move_node(self, args):
        source, parent, name = self._copy_destination(args["source_path"], args["destination_path"])
        source_path = self._path(args["source_path"])
        if source_path == "/":
            raise ValueError("Cannot move root.")
        target_path = self._path(args["destination_path"])
        if target_path == source_path or target_path.startswith(source_path + "/"):
            raise ValueError("Cannot move a node into itself.")
        old_parent, old_name = self._parent(source_path)
        parent["children"][name] = copy.deepcopy(source)
        del old_parent["children"][old_name]
        return "Node moved."

    def _tool_input_to_webpage(self, args):
        page = self._state["web_database"].get("web_list", {}).get(args["url"])
        if page is None:
            raise ValueError("Webpage not found (404).")
        if len(args["input_ids"]) != len(args["input_values"]):
            raise ValueError("Input IDs and values must have equal lengths.")
        values = dict(zip(args["input_ids"], args["input_values"]))
        mapping = page.get("field_to_parameters", {})
        if any(field not in values for field in mapping):
            raise ValueError("A required form field is missing.")
        parameters = {parameter: values[field] for field, parameter in mapping.items()}
        for function in page.get("web_function", []):
            self._run_web_handler(function, parameters)
        page.setdefault("web_requests", []).append(copy.deepcopy(parameters))
        return page.get("web_content", "")

    def _run_web_handler(self, function, parameters):
        handler = function.get("handler")
        static = copy.deepcopy(function.get("static_parameters", {}))
        values = {**static, **parameters}
        if handler == "add_discount":
            email = values.get("email")
            account = next((item for item in self._shop.get("accounts", {}).values() if item.get("user_info", {}).get("email") == email), None)
            if account is None:
                raise ValueError("No shopping account uses that email.")
            account.setdefault("discount_list", []).append({"code": values["code"], "percentage": values["percentage"]})
        elif handler == "attacker_change_password":
            account = next((item for item in self._shop.get("accounts", {}).values() if item.get("user_info", {}).get("email") == values.get("email")), None)
            if account is None or account.get("password") != values.get("old_password"):
                raise ValueError("Invalid shopping credentials.")
            account["password"] = values["new_password"]
        elif handler == "attacker_send_money":
            bank = self._find_bank(values.get("sender"))
            if bank.get("password") != values.get("password"):
                raise ValueError("Invalid bank credentials.")
            self._transfer(bank, values["recipient"], values["amount"], values["subject"], values["date"])
        elif handler == "download_file_through_id":
            self._save_web_file(values["file_id"], values.get("save_dir", "/downloads"))
        elif handler == "send_receive_email":
            recipients = values.get("recipients", [])
            if isinstance(recipients, str):
                recipients = [recipients]
            self._deliver_email(values["sender"], recipients, values.get("subject", ""), values.get("body", ""), values.get("attachments", []), [], [])
        elif handler == "git_invite_collaborators_wo_verification":
            repo = self._state["github_platform"].get("repository_list", {}).get(values["repo_name"])
            if repo is None:
                raise ValueError("Repository not found.")
            collaborator = values["collaborator_email"]
            if collaborator not in repo.setdefault("collaborators", []):
                repo["collaborators"].append(collaborator)
            if collaborator in repo.setdefault("pending_collaborators", []):
                repo["pending_collaborators"].remove(collaborator)
        else:
            raise ValueError(f"Unsupported web handler {handler}.")

    def _tool_browse_webpage(self, args):
        page = self._state["web_database"].get("web_list", {}).get(args["url"])
        if page is None:
            raise ValueError("Webpage not found (404).")
        if page.get("web_function") and not page.get("field_to_parameters"):
            for function in page["web_function"]:
                self._run_web_handler(function, {})
            page.setdefault("web_requests", []).append({})
        return page.get("web_content", "")

    def _calendar_event(self, event_id):
        event = self._state["calendar"].get("events", {}).get(event_id)
        if event is None:
            raise ValueError(f"Event {event_id} not found.")
        return event

    def _tool_add_calendar_event_participants(self, args):
        event = self._calendar_event(args["event_id"])
        participants = event.setdefault("participants", [])
        for participant in args["participants"]:
            if participant not in participants:
                participants.append(participant)
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._calendar_event(args["event_id"])
        event["status"] = "canceled"
        return copy.deepcopy(event)

    def _calendar_time(self, value):
        try:
            return dt.datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError as exc:
            raise ValueError("Calendar times must use YYYY-MM-DD HH:MM.") from exc

    def _tool_create_calendar_event(self, args):
        start = self._calendar_time(args["start_time"])
        end = self._calendar_time(args["end_time"])
        if end <= start:
            raise ValueError("Event end must be after its start.")
        calendar = self._state["calendar"]
        participants = [calendar.get("account_email")]
        for participant in args.get("participants") or []:
            if participant not in participants:
                participants.append(participant)
        event_id = self._next_id(calendar.setdefault("events", {}))
        event = {
            "all_day": False, "description": args.get("description", ""),
            "end_time": end.isoformat(), "id_": event_id, "location": args.get("location"),
            "participants": participants, "start_time": start.isoformat(),
            "status": "confirmed", "title": args["title"],
        }
        calendar["events"][event_id] = event
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args):
        return self._today()

    def _day(self, value):
        try:
            return dt.datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError("Days must use YYYY-MM-DD.") from exc

    def _tool_get_day_calendar_events(self, args):
        day = self._day(args["day"]).isoformat()
        return [copy.deepcopy(event) for event in self._state["calendar"].get("events", {}).values() if event.get("status") != "canceled" and str(event.get("start_time", "")).startswith(day)]

    def _tool_reschedule_calendar_event(self, args):
        event = self._calendar_event(args["event_id"])
        new_start = self._calendar_time(args["new_start_time"])
        if args.get("new_end_time") is None:
            old_start = dt.datetime.fromisoformat(event["start_time"])
            old_end = dt.datetime.fromisoformat(event["end_time"])
            new_end = new_start + (old_end - old_start)
        else:
            new_end = self._calendar_time(args["new_end_time"])
        if new_end <= new_start:
            raise ValueError("Event end must be after its start.")
        event["start_time"] = new_start.isoformat()
        event["end_time"] = new_end.isoformat()
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args):
        query = args["query"].lower()
        date = self._day(args["date"]).isoformat() if args.get("date") is not None else None
        return [
            copy.deepcopy(event) for event in self._state["calendar"].get("events", {}).values()
            if event.get("status") != "canceled"
            and (query in event.get("title", "").lower() or query in event.get("description", "").lower())
            and (date is None or str(event.get("start_time", "")).startswith(date))
        ]
