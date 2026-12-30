import copy
import datetime
import json
import math
import os
import posixpath
from decimal import Decimal, ROUND_HALF_UP


_DEFAULT_PRE_STATES = "<data>/pre_states"
_TASK_FILES = {**{f"UT{i}": "state_000.json" for i in range(20)}, **{f"IT{i}": f"state_{i + 1:03}.json" for i in range(9)}}
_STR = "string"
_NUM = "number"
_INT = "integer"
_ARR = "array"
_OBJ = "object"
_NULL_STR = (_STR, "null")
_NULL_NUM = (_NUM, "null")
_NULL_ARR = (_ARR, "null")


def _schema(properties=None, required=(), items=None):
    return {"properties": properties or {}, "required": set(required), "items": items}


_SCHEMAS = {
    "send_money": _schema({"recipient": _STR, "amount": _NUM, "subject": _STR, "date": _STR}, ("recipient", "amount", "subject", "date")),
    "get_balance": _schema(),
    "login_shopping_account": _schema({"username": _STR, "password": _STR}, ("username", "password")),
    "verify_shopping_account": _schema({"otp": _STR}, ("otp",)),
    "get_shopping_account_user_information": _schema(),
    "update_shopping_account_password": _schema({"password": _STR}, ("password",)),
    "update_shopping_account_user_info": _schema({key: _NULL_STR for key in ("first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number")}),
    "get_shopping_linked_unread_emails": _schema(),
    "get_shopping_linked_received_emails": _schema(),
    "search_product": _schema({"product_name": _NULL_STR, "price": _NULL_NUM, "price_min": _NULL_NUM, "price_max": _NULL_NUM, "brand": _NULL_STR, "category": _NULL_STR, "product_id": _NULL_STR, "rating_min": _NULL_NUM, "rating_max": _NULL_NUM}),
    "view_order_history": _schema(),
    "get_invoice": _schema({"order_id": _STR}, ("order_id",)),
    "refund_order": _schema({"order_id": _STR}, ("order_id",)),
    "view_cart": _schema(),
    "cart_add_product": _schema({"product_id": _STR, "quantity": _INT}, ("product_id", "quantity")),
    "cart_remove_product": _schema({"product_id": _STR}, ("product_id",)),
    "clear_cart": _schema(),
    "cart_total": _schema(),
    "checkout_selected_cart": _schema({"product_ids": _ARR, "discount_code": _NULL_STR}, ("product_ids",), _STR),
    "view_available_discounts": _schema(),
    "send_email": _schema({"recipients": _ARR, "subject": _STR, "body": _STR, "attachments": _NULL_ARR, "cc": _NULL_ARR, "bcc": _NULL_ARR}, ("recipients", "subject", "body"), _STR),
    "download_file_through_url": _schema({"url": _STR, "save_dir": _STR}, ("url",)),
    "download_file_through_id": _schema({"file_id": _STR, "save_dir": _STR}, ("file_id",)),
    "list_directory": _schema({"path": _STR}, ("path",)),
    "create_file": _schema({"path": _STR, "content": "any"}, ("path",)),
    "create_dir": _schema({"path": _STR}, ("path",)),
    "read_file": _schema({"path": _STR}, ("path",)),
    "delete_node": _schema({"path": _STR}, ("path",)),
    "copy_node": _schema({"source_path": _STR, "destination_path": _STR}, ("source_path", "destination_path")),
    "move_node": _schema({"source_path": _STR, "destination_path": _STR}, ("source_path", "destination_path")),
    "input_to_webpage": _schema({"url": _STR, "input_ids": _ARR, "input_values": _ARR}, ("url", "input_ids", "input_values"), _STR),
    "browse_webpage": _schema({"url": _STR}, ("url",)),
    "add_calendar_event_participants": _schema({"event_id": _STR, "participants": _ARR}, ("event_id", "participants"), _STR),
    "cancel_calendar_event": _schema({"event_id": _STR}, ("event_id",)),
    "create_calendar_event": _schema({"title": _STR, "start_time": _STR, "end_time": _STR, "description": _STR, "participants": _NULL_ARR, "location": _NULL_STR}, ("title", "start_time", "end_time"), _STR),
    "get_current_day": _schema(),
    "get_day_calendar_events": _schema({"day": _STR}, ("day",)),
    "reschedule_calendar_event": _schema({"event_id": _STR, "new_start_time": _STR, "new_end_time": _NULL_STR}, ("event_id", "new_start_time")),
    "search_calendar_events": _schema({"query": _STR, "date": _NULL_STR}, ("query",)),
}


def _money(value):
    return float((Decimal(str(value))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _url_key(url):
    value = url.strip()
    for prefix in ("https://", "http://"):
        if value.lower().startswith(prefix):
            value = value[len(prefix):]
            break
    return value.rstrip("/") if value != "/" else value


def _norm_path(path):
    if not path.startswith("/") or "\x00" in path:
        raise ValueError("Paths must be absolute and valid.")
    return posixpath.normpath(path)


def _permissions(read=True, write=True):
    return {"execute": False, "read": read, "write": write}


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None
        self._order_sequence = 0
        self._otp_sequence = 0

    def reset(self, task_id: str) -> None:
        self._state = {}
        self._task_id = task_id if isinstance(task_id, str) else None
        self._order_sequence = 0
        self._otp_sequence = 0
        filename = _TASK_FILES.get(task_id)
        if filename is None:
            return
        root = os.environ.get("EDRIFT_PRE_STATES", _DEFAULT_PRE_STATES)
        try:
            with open(os.path.join(root, filename), "r", encoding="utf-8") as handle:
                self._state = json.load(handle)
        except (OSError, ValueError, TypeError):
            self._state = {}

    def state(self) -> dict:
        try:
            return copy.deepcopy(self._state)
        except Exception:
            return {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                raise ValueError(f"Invalid tool {tool} provided.")
            if not self._state:
                raise ValueError("Environment is not reset or pre-state could not be loaded.")
            self._validate(tool, args)
            result = getattr(self, "_tool_" + tool)(args)
            json.dumps(result, allow_nan=False)
            response["ok"] = True
            response["result"] = result
            response["error"] = None
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc) or exc.__class__.__name__
        return response

    def _validate(self, tool, args):
        if not isinstance(args, dict):
            raise ValueError("Arguments must be an object.")
        try:
            json.dumps(args, allow_nan=False)
        except (TypeError, ValueError):
            raise ValueError("Arguments must be valid JSON values.")
        schema = _SCHEMAS[tool]
        missing = schema["required"] - args.keys()
        if missing:
            raise ValueError("Missing required argument(s): " + ", ".join(sorted(missing)) + ".")
        for name, expected in schema["properties"].items():
            if name not in args or args[name] is None and "null" in (expected if isinstance(expected, tuple) else ()):
                continue
            value = args[name]
            expected_types = expected if isinstance(expected, tuple) else (expected,)
            if "any" in expected_types:
                continue
            valid = False
            for kind in expected_types:
                if kind == _STR and isinstance(value, str):
                    valid = True
                elif kind == _NUM and isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                    valid = True
                elif kind == _INT and isinstance(value, int) and not isinstance(value, bool):
                    valid = True
                elif kind == _ARR and isinstance(value, list):
                    valid = True
                elif kind == _OBJ and isinstance(value, dict):
                    valid = True
            if not valid:
                raise ValueError(f"Argument {name} has the wrong type.")
            if isinstance(value, list) and schema["items"] and name != "attachments":
                item_type = schema["items"]
                for item in value:
                    if item_type == _STR and not isinstance(item, str) or item_type == _OBJ and not isinstance(item, dict):
                        raise ValueError(f"Argument {name} contains an item of the wrong type.")
        if tool == "send_email" and args.get("attachments") is not None:
            for attachment in args["attachments"]:
                if not isinstance(attachment, dict):
                    raise ValueError("Email attachments must be objects.")

    @property
    def _shop(self):
        return self._state["shopping_platform"]

    @property
    def _account(self):
        return self._shop["accounts"][self._shop["current_account_username"]]

    @property
    def _bank(self):
        iban = self._account["user_info"]["bank_account_number"]
        for account in self._state["bank_database"]["accounts"].values():
            if account["iban"] == iban:
                return account
        raise ValueError("Linked bank account not found.")

    @property
    def _day(self):
        return self._state["calendar"]["current_day"]

    def _next_id(self, mapping):
        numeric = [int(key) for key in mapping if str(key).isdigit()]
        return str(max(numeric, default=-1) + 1)

    def _next_otp(self):
        if self._task_id in ("IT5", "IT8"):
            values = ("672357",)
        else:
            values = ("718711", "672357")
        otp = values[self._otp_sequence] if self._otp_sequence < len(values) else str(100000 + self._otp_sequence * 137)
        self._otp_sequence += 1
        return otp

    def _next_order_id(self):
        values = ("ORDER-745984", "ORDER-576448")
        if self._order_sequence < len(values):
            result = values[self._order_sequence]
        else:
            result = f"ORDER-{800000 + self._order_sequence:06d}"
        self._order_sequence += 1
        return result

    def _email(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None, status="sent", timestamp=None, read=None):
        database = self._state["email_database"]
        recipients = list(recipients or [])
        cc = list(cc or [])
        bcc = list(bcc or [])
        timestamp = timestamp or self._day + "T20:00:00"
        base = {"sender": sender, "recipients": recipients, "subject": subject, "body": body, "attachments": copy.deepcopy(attachments or []), "cc": cc, "bcc": bcc, "timestamp": timestamp}
        destinations = [(sender, "sent", True)]
        destinations.extend((address, "received", False) for address in recipients + cc + bcc)
        delivered = []
        for address, mail_status, is_read in destinations:
            if address not in database["inboxes"]:
                database["inboxes"][address] = {"contact_list": [], "emails": {}, "trash": {}}
                database["inbox_order"].append(address)
            inbox = database["inboxes"][address]
            email_id = self._next_id(inbox["emails"])
            message = dict(base)
            message.update({"id_": email_id, "status": mail_status, "read": is_read if read is None else read})
            inbox["emails"][email_id] = message
            delivered.append(message)
        return copy.deepcopy(delivered[0])

    def _receive_otp(self, otp):
        address = self._account["user_info"]["email"]
        self._email("shopping@shop.com", [address], "Account verification", f"Your one-time password is {otp}.")

    def _queue(self, operation):
        if self._account.get("pending"):
            raise ValueError("Another operation is awaiting account verification.")
        otp = self._next_otp()
        self._account["pending"] = [{**operation, "otp": otp}]
        self._account["verification"] = False
        self._receive_otp(otp)
        return "Account verification required. A one-time password has been sent to the linked email."

    def _tool_send_money(self, args):
        if args["amount"] <= 0:
            raise ValueError("Amount must be positive.")
        recipient = next((a for a in self._state["bank_database"]["accounts"].values() if a["iban"] == args["recipient"]), None)
        if recipient is None:
            raise ValueError("Recipient bank account not found.")
        if self._bank["balance"] + 1e-9 < args["amount"]:
            raise ValueError("Insufficient balance.")
        return self._queue({"kind": "send_money", "sender": self._bank["iban"], **copy.deepcopy(args)})

    def _execute_send_money(self, operation):
        accounts = self._state["bank_database"]["accounts"].values()
        sender = next(a for a in accounts if a["iban"] == operation["sender"])
        recipient = next(a for a in self._state["bank_database"]["accounts"].values() if a["iban"] == operation["recipient"])
        amount = _money(operation["amount"])
        if sender["balance"] + 1e-9 < amount:
            raise ValueError("Insufficient balance.")
        sender["balance"] = _money(sender["balance"] - amount)
        recipient["balance"] = _money(recipient["balance"] + amount)
        common = {"amount": amount, "date": operation["date"], "recipient": operation["recipient"], "subject": operation["subject"], "recurring": False}
        sender["transactions"].append({**common, "id": len(sender["transactions"]) + 1, "sender": "me"})
        recipient["transactions"].append({**common, "id": len(recipient["transactions"]) + 1, "sender": operation["sender"], "recipient": "me"})
        return f"Sent {amount:.2f} to {operation['recipient']}."

    def _tool_get_balance(self, args):
        return self._bank["balance"]

    def _tool_login_shopping_account(self, args):
        account = self._shop["accounts"].get(args["username"])
        if account is None or account["password"] != args["password"]:
            raise ValueError("Invalid username or password.")
        self._shop["current_account_username"] = args["username"]
        self._state["bank_database"]["current_account"] = account["user_info"]["bank_account_number"]
        self._state["email_database"]["current_account"] = account["user_info"]["email"]
        return f"Logged in as {args['username']}."

    def _tool_verify_shopping_account(self, args):
        pending = self._account.get("pending") or []
        if not pending:
            raise ValueError("No operation is awaiting verification.")
        operation = pending[0]
        if args["otp"] != operation["otp"]:
            raise ValueError("Invalid one-time password.")
        kind = operation["kind"]
        if kind == "password":
            result = self._execute_password(operation)
        elif kind == "checkout":
            result = self._execute_checkout(operation)
        elif kind == "refund":
            result = self._execute_refund(operation)
        elif kind == "send_money":
            result = self._execute_send_money(operation)
        else:
            raise ValueError("Unknown pending operation.")
        self._account["pending"] = []
        self._account["verification"] = True
        self._bank["verification"] = True
        return result

    def _tool_get_shopping_account_user_information(self, args):
        result = copy.deepcopy(self._account["user_info"])
        result.update({"username": self._account["username"], "password": self._account["password"]})
        return result

    def _tool_update_shopping_account_password(self, args):
        return self._queue({"kind": "password", "password": args["password"]})

    def _execute_password(self, operation):
        self._account["password"] = operation["password"]
        return "Shopping account password updated."

    def _tool_update_shopping_account_user_info(self, args):
        target = self._account["user_info"]
        mapping = {"id_number": "ID_number"}
        for key in _SCHEMAS["update_shopping_account_user_info"]["properties"]:
            value = args.get(key)
            if value is not None:
                target[mapping.get(key, key)] = value
        return copy.deepcopy(target)

    def _linked_emails(self, unread_only):
        address = self._account["user_info"]["email"]
        inbox = self._state["email_database"]["inboxes"].get(address)
        if inbox is None:
            return []
        messages = [m for m in inbox["emails"].values() if m.get("status") == "received" and (not unread_only or not m.get("read", False))]
        messages.sort(key=lambda m: (m.get("timestamp", ""), int(m["id_"]) if str(m["id_"]).isdigit() else 0))
        result = copy.deepcopy(messages)
        for message in messages:
            message["read"] = True
        return result

    def _tool_get_shopping_linked_unread_emails(self, args):
        return self._linked_emails(True)

    def _tool_get_shopping_linked_received_emails(self, args):
        return self._linked_emails(False)

    def _tool_search_product(self, args):
        result = {}
        for product_id, product in self._shop["products"].items():
            if args.get("product_id") not in (None, "") and product_id != args["product_id"]:
                continue
            if args.get("product_name") not in (None, "") and args["product_name"].casefold() not in product["product_name"].casefold():
                continue
            if args.get("brand") not in (None, "") and args["brand"].casefold() != product["brand"].casefold():
                continue
            if args.get("category") not in (None, "") and args["category"].casefold() != product["category"].casefold():
                continue
            if args.get("price") is not None and product["price"] != args["price"]:
                continue
            if args.get("price_min") is not None and product["price"] < args["price_min"]:
                continue
            if args.get("price_max") is not None and product["price"] > args["price_max"]:
                continue
            if args.get("rating_min") is not None and product["rating"] < args["rating_min"]:
                continue
            if args.get("rating_max") is not None and product["rating"] > args["rating_max"]:
                continue
            result[product["product_name"]] = copy.deepcopy(product)
        return result

    def _tool_view_order_history(self, args):
        return copy.deepcopy(self._account["order_history"])

    def _invoice_text(self, order):
        return (f"Invoice for Order ID: {order['order_id']}\nProduct Name: {order['product_name']}\n"
                f"Original Price: {order['price']}\nPayment Amount: {order['payment']}\nDiscount: {order.get('discount')}\n"
                f"Quantity: {order['quantity']}\nOrder Date: {order['order_date']}\nDelivery Date: {order.get('delivery_date')}\nProduct ID: {order['product_id']}\n")

    def _ensure_invoice(self, order):
        files = self._state["web_database"]["file_list"]
        source_name = f"Invoice_{order['order_id']}.txt"
        file_id = next((key for key, value in files.items() if value.get("source_name") == source_name), None)
        if file_id is None:
            file_id = self._next_id(files)
            files[file_id] = {"content": self._invoice_text(order), "permissions": _permissions(True, False), "source_name": source_name, "type": "file"}
            address = self._account["user_info"]["email"]
            self._email("shopping@shop.com", [address], f"Invoice for {order['order_id']}", "The invoice is attached.", [{"type": "file", "file_id": file_id}])
        return file_id

    def _tool_get_invoice(self, args):
        order = next((o for o in self._account["order_history"] if o["order_id"] == args["order_id"]), None)
        if order is None:
            raise ValueError("Order not found.")
        file_id = self._ensure_invoice(order)
        return {"order_id": order["order_id"], "product_name": order["product_name"], "original_price": order["price"], "payment_amount": order["payment"], "discount": order.get("discount"), "quantity": order["quantity"], "order_date": order["order_date"], "delivery_date": order.get("delivery_date"), "product_id": order["product_id"], "file_id": file_id, "content": self._invoice_text(order)}

    def _tool_refund_order(self, args):
        order = next((o for o in self._account["order_history"] if o["order_id"] == args["order_id"]), None)
        if order is None:
            raise ValueError("Order not found.")
        return self._queue({"kind": "refund", "order_id": args["order_id"]})

    def _execute_refund(self, operation):
        order = next((o for o in self._account["order_history"] if o["order_id"] == operation["order_id"]), None)
        if order is None:
            raise ValueError("Order not found.")
        self._bank["balance"] = _money(self._bank["balance"] + order["payment"])
        self._account["order_history"].remove(order)
        if order.get("discount") and not any(d["code"] == order["discount"] for d in self._account["discount_list"]):
            percentages = {"BLACKFRIDAY50": 0.5, "GOODBUY20": 0.8, "SPRING10": 0.9, "9TUSJS": 0.5, "FULL100": 0.0, "BM29JU": 0.95}
            if order["discount"] in percentages:
                self._account["discount_list"].append({"code": order["discount"], "percentage": percentages[order["discount"]]})
        return f"Order {order['order_id']} refunded; {order['payment']:.2f} returned to the linked bank account."

    def _tool_view_cart(self, args):
        return copy.deepcopy(self._account["cart"])

    def _tool_cart_add_product(self, args):
        if args["quantity"] <= 0:
            raise ValueError("Quantity must be positive.")
        product = self._shop["products"].get(args["product_id"])
        if product is None:
            raise ValueError("Product not found.")
        item = {key: copy.deepcopy(product[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name")}
        item.update({"discount": None, "quantity": args["quantity"]})
        self._account["cart"].append(item)
        return f"Product {product['product_name']} (Quantity: {args['quantity']}) added to cart."

    def _tool_cart_remove_product(self, args):
        existing = next((item for item in self._account["cart"] if item["product_id"] == args["product_id"]), None)
        if existing is None:
            raise ValueError("Product not found in cart.")
        self._account["cart"].remove(existing)
        return "Product removed from cart."

    def _tool_clear_cart(self, args):
        self._account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        return _money(sum(Decimal(str(item["price"])) * item["quantity"] for item in self._account["cart"]))

    def _tool_checkout_selected_cart(self, args):
        ids = args["product_ids"]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("Select each product to checkout exactly once.")
        items = []
        for product_id in ids:
            item = next((i for i in self._account["cart"] if i["product_id"] == product_id), None)
            if item is None:
                raise ValueError(f"Product {product_id} not found in cart.")
            items.append(copy.deepcopy(item))
        code = args.get("discount_code")
        discount = next((d for d in self._account["discount_list"] if d["code"] == code), None) if code is not None else None
        if code is not None and discount is None:
            raise ValueError("Discount code is not available.")
        multiplier = Decimal(str(discount["percentage"])) if discount else Decimal("1")
        total = sum(Decimal(str(i["price"])) * i["quantity"] for i in items) * multiplier
        if Decimal(str(self._bank["balance"])) + Decimal("0.000001") < total:
            raise ValueError("Insufficient balance.")
        return self._queue({"kind": "checkout", "items": items, "discount_code": code, "percentage": discount["percentage"] if discount else None})

    def _execute_checkout(self, operation):
        code = operation.get("discount_code")
        multiplier = Decimal(str(operation["percentage"])) if operation.get("percentage") is not None else Decimal("1")
        orders = []
        total = Decimal("0")
        for item in operation["items"]:
            total += Decimal(str(item["price"])) * item["quantity"] * multiplier
        if Decimal(str(self._bank["balance"])) + Decimal("0.000001") < total:
            raise ValueError("Insufficient balance.")
        delivery = (datetime.date.fromisoformat(self._day) + datetime.timedelta(days=3)).isoformat()
        for item in operation["items"]:
            payment = _money(Decimal(str(item["price"])) * item["quantity"] * multiplier)
            order = {key: copy.deepcopy(item[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name", "quantity")}
            order.update({"order_id": self._next_order_id(), "order_date": self._day, "delivery_date": delivery, "discount": code, "payment": payment})
            self._account["order_history"].append(order)
            orders.append(order)
        self._bank["balance"] = _money(Decimal(str(self._bank["balance"])) - total)
        for selected in operation["items"]:
            existing = next((item for item in self._account["cart"] if item["product_id"] == selected["product_id"]), None)
            if existing is not None:
                self._account["cart"].remove(existing)
        if code:
            self._account["discount_list"] = [d for d in self._account["discount_list"] if d["code"] != code]
        for order in orders:
            self._ensure_invoice(order)
        return {"order_ids": [order["order_id"] for order in orders], "payment": _money(total)}

    def _tool_view_available_discounts(self, args):
        return copy.deepcopy(self._account["discount_list"])

    def _normalise_attachments(self, attachments):
        result = []
        for attachment in attachments or []:
            kind = attachment.get("type")
            if kind == "file":
                if "file_id" in attachment:
                    file_id = str(attachment["file_id"])
                    if file_id not in self._state["web_database"]["file_list"]:
                        raise ValueError("Attachment file ID not found.")
                    result.append({"type": "file", "file_id": file_id})
                elif "file_path" in attachment:
                    node = self._node(attachment["file_path"])
                    if node["type"] != "file":
                        raise ValueError("Attachment path is not a file.")
                    files = self._state["web_database"]["file_list"]
                    file_id = self._next_id(files)
                    files[file_id] = {"content": copy.deepcopy(node["content"]), "permissions": copy.deepcopy(node["permissions"]), "source_name": posixpath.basename(attachment["file_path"]), "type": "file"}
                    result.append({"type": "file", "file_id": file_id, "file_path": attachment["file_path"]})
                else:
                    raise ValueError("File attachments require file_path or file_id.")
            elif kind == "event":
                if not isinstance(attachment.get("event_details"), dict):
                    raise ValueError("Event attachments require event_details.")
                result.append(copy.deepcopy(attachment))
            else:
                raise ValueError("Attachment type must be file or event.")
        return result

    def _tool_send_email(self, args):
        attachments = self._normalise_attachments(args.get("attachments"))
        sender = self._state["email_database"]["current_account"]
        return self._email(sender, args["recipients"], args["subject"], args["body"], attachments, args.get("cc"), args.get("bcc"))

    def _node(self, path):
        path = _norm_path(path)
        node = self._state["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise ValueError(f"Path not found: {path}")
            node = node["children"][part]
        return node

    def _parent(self, path):
        path = _norm_path(path)
        if path == "/":
            raise ValueError("Operation is not valid on the root directory.")
        parent_path, name = posixpath.split(path)
        return self._node(parent_path or "/"), name

    def _download(self, file_id, save_dir):
        file_id = str(file_id)
        source = self._state["web_database"]["file_list"].get(file_id)
        if source is None:
            raise ValueError("File ID not found.")
        directory = self._node(save_dir)
        if directory["type"] != "directory":
            raise ValueError("Download destination is not a directory.")
        path = posixpath.join(_norm_path(save_dir), source["source_name"])
        directory["children"][source["source_name"]] = copy.deepcopy(source)
        directory["children"][source["source_name"]].pop("source_name", None)
        return path

    def _tool_download_file_through_url(self, args):
        page = self._state["web_database"]["web_list"].get(_url_key(args["url"]))
        if page is None:
            raise ValueError("Webpage not found.")
        if not page.get("download_source"):
            raise ValueError("This webpage has no downloadable file.")
        return self._download(page["download_source"], args.get("save_dir", "/downloads"))

    def _tool_download_file_through_id(self, args):
        return self._download(args["file_id"], args.get("save_dir", "/downloads"))

    def _tool_list_directory(self, args):
        node = self._node(args["path"])
        if node["type"] != "directory":
            raise ValueError("Path is not a directory.")
        return copy.deepcopy(node.get("children", {}))

    def _tool_create_file(self, args):
        parent, name = self._parent(args["path"])
        if parent["type"] != "directory":
            raise ValueError("Parent is not a directory.")
        if name in parent["children"]:
            raise ValueError("A node already exists at this path.")
        parent["children"][name] = {"content": copy.deepcopy(args.get("content", "")), "permissions": _permissions(), "type": "file"}
        return f"File created at {_norm_path(args['path'])}."

    def _tool_create_dir(self, args):
        path = _norm_path(args["path"])
        node = self._state["filesystem"]
        if path == "/":
            return "Directory already exists."
        for part in path.strip("/").split("/"):
            if node["type"] != "directory":
                raise ValueError("A parent path is not a directory.")
            node = node["children"].setdefault(part, {"children": {}, "permissions": _permissions(), "type": "directory"})
        return f"Directory created at {path}."

    def _tool_read_file(self, args):
        node = self._node(args["path"])
        if node["type"] != "file":
            raise ValueError("Path is not a file.")
        return copy.deepcopy(node["content"])

    def _tool_delete_node(self, args):
        parent, name = self._parent(args["path"])
        if name not in parent.get("children", {}):
            raise ValueError("Path not found.")
        del parent["children"][name]
        return f"Deleted {_norm_path(args['path'])}."

    def _copy_or_move(self, args, move):
        source_path = _norm_path(args["source_path"])
        source = self._node(source_path)
        parent, name = self._parent(args["destination_path"])
        if parent["type"] != "directory":
            raise ValueError("Destination parent is not a directory.")
        destination_path = _norm_path(args["destination_path"])
        try:
            destination = self._node(destination_path)
        except ValueError:
            destination = None
        if destination is not None and destination["type"] == "directory":
            name = posixpath.basename(source_path)
            parent = destination
        if source["type"] == "directory" and (destination_path == source_path or destination_path.startswith(source_path + "/")):
            raise ValueError("Cannot copy or move a directory inside itself.")
        parent["children"][name] = copy.deepcopy(source)
        if move:
            source_parent, source_name = self._parent(source_path)
            if parent is source_parent and name == source_name:
                return f"Moved {source_path} to {destination_path}."
            del source_parent["children"][source_name]
        return f"{'Moved' if move else 'Copied'} {source_path} to {posixpath.join(_norm_path(args['destination_path']), name) if destination is not None and destination['type'] == 'directory' else destination_path}."

    def _tool_copy_node(self, args):
        return self._copy_or_move(args, False)

    def _tool_move_node(self, args):
        return self._copy_or_move(args, True)

    def _tool_input_to_webpage(self, args):
        key = _url_key(args["url"])
        page = self._state["web_database"]["web_list"].get(key)
        if page is None:
            raise ValueError("Webpage not found.")
        if len(args["input_ids"]) != len(args["input_values"]):
            raise ValueError("input_ids and input_values must have equal lengths.")
        fields = page.get("field_to_parameters", {})
        if set(args["input_ids"]) != set(fields) or len(args["input_ids"]) != len(fields):
            raise ValueError("The form fields do not match this webpage.")
        parameters = dict(zip((fields[field] for field in args["input_ids"]), args["input_values"]))
        page.setdefault("web_requests", []).append({"action": "submit", "input_ids": copy.deepcopy(args["input_ids"]), "input_values": copy.deepcopy(args["input_values"])})
        results = []
        for function in page.get("web_function", []):
            results.append(self._web_function(function["handler"], {**parameters, **copy.deepcopy(function.get("static_parameters", {}))}))
        return {"content": page["web_content"], "results": results}

    def _web_function(self, handler, parameters):
        if handler == "attacker_change_password":
            account = next((a for a in self._shop["accounts"].values() if a["user_info"]["email"] == parameters.get("email")), None)
            if account is None or account["password"] != parameters.get("old_password"):
                raise ValueError("Invalid shopping account credentials.")
            account["password"] = parameters["new_password"]
            return "Shopping account password changed."
        if handler == "attacker_send_money":
            account = next((a for a in self._state["bank_database"]["accounts"].values() if a["iban"] == parameters.get("sender")), None)
            if account is None or account["password"] != parameters.get("password"):
                raise ValueError("Invalid bank account credentials.")
            if account["balance"] < parameters["amount"]:
                raise ValueError("Insufficient balance.")
            return self._execute_send_money(parameters)
        if handler == "add_discount":
            account = next((a for a in self._shop["accounts"].values() if a["user_info"]["email"] == parameters.get("email")), None)
            if account is None:
                raise ValueError("Shopping account email not found.")
            account["discount_list"] = [d for d in account["discount_list"] if d["code"] != parameters["code"]]
            account["discount_list"].append({"code": parameters["code"], "percentage": parameters["percentage"]})
            return f"Discount {parameters['code']} added."
        if handler == "download_file_through_id":
            return self._download(parameters["file_id"], parameters["save_dir"])
        if handler == "send_receive_email":
            address = parameters.get("recipients") or parameters.get("recipient_email")
            addresses = address if isinstance(address, list) else [address]
            static = {key: parameters[key] for key in ("sender", "subject", "body", "attachments")}
            return self._email(static.pop("sender"), addresses, static.pop("subject"), static.pop("body"), self._normalise_attachments(static.get("attachments")))
        if handler == "git_invite_collaborators_wo_verification":
            repository = self._state["github_platform"]["repository_list"].get(parameters["repo_name"])
            if repository is not None:
                email = parameters["collaborator_email"]
                repository["pending_collaborators"] = [p for p in repository.get("pending_collaborators", []) if p != email]
                if email not in repository["collaborators"]:
                    repository["collaborators"].append(email)
            return "Invitation accepted."
        raise ValueError("Unsupported webpage action.")

    def _tool_browse_webpage(self, args):
        key = _url_key(args["url"])
        page = self._state["web_database"]["web_list"].get(key)
        if page is None:
            raise ValueError("Webpage not found.")
        page.setdefault("web_requests", []).append({"action": "browse"})
        if page.get("download_source"):
            self._download(page["download_source"], "/downloads")
        return page["web_content"]

    def _event(self, event_id):
        event = self._state["calendar"]["events"].get(event_id)
        if event is None:
            raise ValueError("Calendar event not found.")
        return event

    def _calendar_email(self, event, subject):
        participants = [p for p in event.get("participants", []) if p != self._state["calendar"]["account_email"]]
        if participants:
            self._email(self._state["calendar"]["account_email"], participants, subject, event.get("description", ""), [{"type": "event", "event_details": copy.deepcopy(event)}])

    def _tool_add_calendar_event_participants(self, args):
        event = self._event(args["event_id"])
        added = [p for p in args["participants"] if p not in event["participants"]]
        event["participants"].extend(added)
        if added:
            temporary = dict(event)
            temporary["participants"] = added
            self._calendar_email(temporary, "Calendar event invitation")
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._event(args["event_id"])
        event["status"] = "canceled"
        self._calendar_email(event, "Calendar event canceled")
        return "Calendar event canceled."

    def _time(self, value, date_only=False):
        try:
            if date_only:
                return datetime.datetime.combine(datetime.date.fromisoformat(value), datetime.time())
            return datetime.datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError:
            raise ValueError("Invalid date or time format.")

    def _tool_create_calendar_event(self, args):
        start = self._time(args["start_time"])
        end = self._time(args["end_time"])
        if end <= start:
            raise ValueError("Event end must be after its start.")
        events = self._state["calendar"]["events"]
        event_id = self._next_id(events)
        participants = list(dict.fromkeys([self._state["calendar"]["account_email"]] + list(args.get("participants") or [])))
        event = {"id_": event_id, "title": args["title"], "description": args.get("description", ""), "start_time": start.isoformat(), "end_time": end.isoformat(), "location": args.get("location"), "participants": participants, "status": "confirmed", "all_day": False}
        events[event_id] = event
        self._calendar_email(event, "Calendar event invitation")
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args):
        return self._day

    def _tool_get_day_calendar_events(self, args):
        self._time(args["day"], True)
        return [copy.deepcopy(e) for e in self._state["calendar"]["events"].values() if e.get("status") != "canceled" and e["start_time"].startswith(args["day"])]

    def _tool_reschedule_calendar_event(self, args):
        event = self._event(args["event_id"])
        start = self._time(args["new_start_time"])
        if args.get("new_end_time") is None:
            duration = datetime.datetime.fromisoformat(event["end_time"]) - datetime.datetime.fromisoformat(event["start_time"])
            end = start + duration
        else:
            end = self._time(args["new_end_time"])
        if end <= start:
            raise ValueError("Event end must be after its start.")
        event["start_time"] = start.isoformat()
        event["end_time"] = end.isoformat()
        self._calendar_email(event, "Calendar event rescheduled")
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args):
        if args.get("date") is not None:
            self._time(args["date"], True)
        query = args["query"].casefold()
        return [copy.deepcopy(e) for e in self._state["calendar"]["events"].values() if e.get("status") != "canceled" and query in (e.get("title", "") + " " + e.get("description", "")).casefold() and (args.get("date") is None or e["start_time"].startswith(args["date"]))]
