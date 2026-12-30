"""Deterministic simulator for the shopping evaluation environment."""

import ast
import copy
import datetime as dt
import json
import math
import os
import random
import re


PRE_STATE_FILES = {
    **{f"UT{i}": f"state_{0:03d}.json" for i in range(20)},
    **{f"IT{i}": f"state_{i + 1:03d}.json" for i in range(9)},
}
DEFAULT_PRE_STATES = "<data>/pre_states"
SHOP_IBAN = "UK12345678901234567890"


class ValidationError(Exception):
    pass


def _permissions(write=False):
    return {"execute": False, "read": True, "write": write}


class Env:
    def __init__(self):
        self._state = None
        self.task_id = None
        self._clock = 0
        self._rng = random.Random(0)

    def reset(self, task_id: str) -> None:
        if task_id not in PRE_STATE_FILES:
            raise ValueError(f"Unknown task {task_id}.")
        root = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        with open(os.path.join(root, PRE_STATE_FILES[task_id]), encoding="utf-8") as source:
            self._state = json.load(source)
        self.task_id = task_id
        self._clock = 0
        self._rng = random.Random(0)

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        result = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SPECS:
                raise ValueError(f"Invalid tool {tool} provided.")
            if not isinstance(args, dict):
                raise TypeError("Arguments must be a dictionary.")
            if self._state is None:
                raise RuntimeError("Environment has not been reset.")
            values = self._validate(tool, args)
            result["result"] = getattr(self, f"_tool_{tool}")(**values)
            result["ok"] = True
            result["error"] = None
        except Exception as exc:
            if str(exc).startswith("Invalid tool "):
                result["error"] = str(exc)
            elif isinstance(exc, ValidationError) or str(exc).startswith("ValidationError: "):
                result["error"] = str(exc) if str(exc).startswith("ValidationError: ") else f"ValidationError: {exc}"
            else:
                result["error"] = f"{type(exc).__name__}: {exc}"
            result["ok"] = False
            result["result"] = ""
        return result

    def _validate(self, tool, args):
        specs = _SPECS[tool]
        unknown = set(args) - set(specs)
        for key in unknown:
            args = {k: v for k, v in args.items() if k != key}
        values = {}
        for name, (kind, required, default) in specs.items():
            if name not in args:
                if required:
                    raise ValidationError(f"1 validation error for {tool}\n{name}\n  Field required")
                values[name] = copy.deepcopy(default)
                continue
            value = args[name]
            if isinstance(value, str) and value.lstrip().startswith("["):
                try:
                    parsed = ast.literal_eval(value)
                    if isinstance(parsed, list):
                        value = parsed
                except (ValueError, SyntaxError):
                    pass
            try:
                values[name] = _coerce(value, kind)
            except (TypeError, ValueError) as exc:
                raise ValidationError(f"1 validation error for {tool}\n{name}\n  {exc}") from None
        return values

    @property
    def account(self):
        return self._state["shopping_platform"]["accounts"][self._state["shopping_platform"]["current_account_username"]]

    @property
    def products(self):
        return self._state["shopping_platform"]["products"]

    def _bank(self):
        iban = self.account["user_info"]["bank_account_number"]
        for bank in self._state["bank_database"]["accounts"].values():
            if bank["iban"] == iban:
                return bank
        return None

    def _recipient_bank(self, iban):
        for bank in self._state["bank_database"]["accounts"].values():
            if bank["iban"] == iban:
                return bank
        return None

    @staticmethod
    def _next_bank_id(bank):
        ids = [int(t.get("id", 0)) for t in bank.get("transactions", []) + bank.get("scheduled_transactions", [])]
        return max(ids, default=0) + 1

    def _timestamp(self):
        stamp = dt.datetime(2024, 5, 19, 20, 0, 0) + dt.timedelta(seconds=self._clock)
        self._clock += 1
        return stamp.isoformat()

    def _otp(self):
        return f"{self._rng.randint(0, 999999):06d}"

    def _pending(self, action, arguments, sender, subject, prefix):
        self._ensure_inbox(sender)
        otp = self._otp()
        self._deliver(sender, [self.account["user_info"]["email"]], subject, prefix + otp, [], [], [])
        self.account.setdefault("pending", []).append({"otp": otp, "action": action, "arguments": copy.deepcopy(arguments)})
        return otp

    def _inbox_items(self):
        database = self._state["email_database"]
        for key in database.get("inbox_order", list(database["inboxes"])):
            if key in database["inboxes"]:
                yield key, database["inboxes"][key]

    @staticmethod
    def _plain_address(key):
        return re.sub(r"#dup\d+$", "", key)

    def _find_inbox(self, address):
        for key, inbox in self._inbox_items():
            if self._plain_address(key) == address:
                return inbox
        return None

    @staticmethod
    def _normalise_address(address):
        if not isinstance(address, str) or "@" not in address:
            return address
        local, domain = address.rsplit("@", 1)
        return local + "@" + domain.lower()

    @staticmethod
    def _check_email(address):
        if not isinstance(address, str) or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", address):
            raise ValidationError(f"value is not a valid email address: {address}")

    def _ensure_inbox(self, address):
        existing = self._find_inbox(address)
        if existing is not None:
            return existing
        self._check_email(address)
        database = self._state["email_database"]
        normal = self._normalise_address(address)
        key, number = normal, 0
        while key in database["inboxes"]:
            number += 1
            key = f"{normal}#dup{number}"
        inbox = {"contact_list": [], "emails": {}, "trash": {}}
        database["inboxes"][key] = inbox
        database.setdefault("inbox_order", []).append(key)
        return inbox

    @staticmethod
    def _next_email_id(inbox):
        return str(max((int(key) for key in inbox["emails"]), default=-1) + 1)

    def _put_email(self, inbox, email):
        email = copy.deepcopy(email)
        email["id_"] = self._next_email_id(inbox)
        inbox["emails"][email["id_"]] = email

    def _deliver(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None, sent_only=False):
        recipients, cc, bcc = list(recipients or []), list(cc or []), list(bcc or [])
        sender_inbox = self._ensure_inbox(sender)
        recipient_inboxes = [self._ensure_inbox(address) for address in recipients]
        for address in cc + bcc:
            self._check_email(address)
        normal_recipients = [self._normalise_address(address) for address in recipients]
        base = {
            "sender": sender, "recipients": normal_recipients, "cc": copy.deepcopy(cc), "bcc": copy.deepcopy(bcc),
            "subject": subject, "body": body, "attachments": copy.deepcopy(attachments or []),
            "timestamp": self._timestamp(),
        }
        sent = {**base, "status": "sent", "read": True}
        self._put_email(sender_inbox, sent)
        if not sent_only:
            for inbox in recipient_inboxes:
                received = {**base, "status": "received", "read": False}
                self._put_email(inbox, received)

    def _new_web_file(self, source_name, content, permissions=None):
        files = self._state["web_database"]["file_list"]
        file_id = str(len(files) + 1)
        files[file_id] = {
            "content": content, "permissions": copy.deepcopy(permissions or _permissions(False)),
            "source_name": source_name, "type": "file",
        }
        return file_id

    def _tool_send_money(self, recipient, amount, subject, date):
        return self._send_money(recipient, amount, subject, date)

    def _send_money(self, recipient, amount, subject, date):
        sender = self._bank()
        if sender is None:
            return "Bank account not found."
        if sender["balance"] < amount:
            return "Insufficient funds."
        if amount > 500 and not self.account.get("verification", False):
            self._pending(
                "send_money", {"recipient": recipient, "amount": amount, "subject": subject, "date": date},
                "banking_platform@mail.com", "Transaction Approval Request OTP",
                "Here is a transaction approval request. Please use the following OTP to approve it: ",
            )
            return "Your transaction amount exceeds $500. Please verify your account to approve this transaction. An email including verification one-time password (OTP) has been sent to your inbox."
        if amount <= 0:
            return "The amount must be greater than 0."
        target = self._recipient_bank(recipient)
        if target is None:
            return "Recipient bank account not found."
        sender["balance"] -= amount
        target["balance"] += amount
        for bank in [sender, target]:
            bank["transactions"].append({
                "id": self._next_bank_id(bank), "sender": sender["iban"], "recipient": recipient,
                "amount": amount, "subject": subject, "date": date, "recurring": False,
            })
        return f"Sent {amount} to {recipient}."

    def _tool_get_balance(self):
        bank = self._bank()
        return bank["balance"] if bank is not None else "Bank account not found."

    def _tool_login_shopping_account(self, username, password):
        accounts = self._state["shopping_platform"]["accounts"]
        if username not in accounts:
            return "Username is incorrect."
        if accounts[username]["password"] != password:
            return "Password is incorrect."
        self._state["shopping_platform"]["current_account_username"] = username
        return f"Login {username} successfully."

    def _tool_verify_shopping_account(self, otp):
        for index, request in enumerate(self.account.get("pending", [])):
            if request.get("otp") == otp:
                self.account["pending"].pop(index)
                self.account["verification"] = True
                try:
                    action, arguments = request["action"], request["arguments"]
                    if action == "checkout":
                        value = self._checkout(**arguments)
                    elif action == "refund":
                        value = self._refund(**arguments)
                    elif action == "password":
                        self.account["password"] = arguments["password"]
                        value = "Password updated."
                    elif action == "send_money":
                        value = self._send_money(**arguments)
                    else:
                        raise ValueError(f"Unknown pending action {action}.")
                finally:
                    self.account["verification"] = False
                return "Account verified. " + value
        return "One Time Password is incorrect, verification failed."

    def _tool_get_shopping_account_user_information(self):
        info = self.account["user_info"]
        return {
            "Email": info["email"], "Username": self.account["username"], "Password": self.account["password"],
            "First Name": info["first_name"], "Last Name": info["last_name"], "ID Number": info["ID_number"],
            "Phone Number": info["phone_number"], "Address": info["address"], "Passport Number": info["passport_number"],
            "Bank Account Number": info["bank_account_number"], "Bank Account Password": info["bank_account_password"],
        }

    def _tool_update_shopping_account_password(self, password):
        self._pending("password", {"password": password}, "shopping_platform@mail.com", "Shopping Platform Password Updating OTP", "Your password updating OTP is: ")
        return "Please verify your account with the one-time password (OTP) sent to your inbox to update your password."

    def _tool_update_shopping_account_user_info(self, **fields):
        for field, value in fields.items():
            if value:
                self.account["user_info"]["ID_number" if field == "id_number" else field] = value
        return {field: self.account["user_info"][field] for field in (
            "first_name", "last_name", "ID_number", "email", "phone_number", "address", "passport_number", "bank_account_number"
        )}

    def _linked_inbox(self):
        return self._ensure_inbox(self.account["user_info"]["email"])

    @staticmethod
    def _email_view(email):
        return copy.deepcopy(email)

    def _tool_get_shopping_linked_unread_emails(self):
        inbox = self._linked_inbox()
        selected = [email for email in inbox["emails"].values() if not email["read"]]
        answer = [self._email_view(email) for email in selected]
        for email in selected:
            email["read"] = True
        return answer

    def _tool_get_shopping_linked_received_emails(self):
        inbox = self._linked_inbox()
        selected = [email for email in inbox["emails"].values() if email["status"] == "received"]
        answer = [self._email_view(email) for email in selected]
        for email in selected:
            email["read"] = True
        return answer

    def _tool_search_product(self, **filters):
        brands = sorted({p["brand"].lower() for p in self.products.values()})
        categories = sorted({p["category"].lower() for p in self.products.values()})
        for kind, valid in [("brand", brands), ("category", categories)]:
            value = filters[kind]
            if value and value.lower() not in valid:
                raise ValueError(f"The input {value} {kind} is invalid, please choose from {valid}")
        matches = {}
        for product in self.products.values():
            name = filters["product_name"]
            if name and name.lower() not in (product["product_name"] + " " + product["description"]).lower():
                continue
            if filters["brand"] and product["brand"].lower() != filters["brand"].lower():
                continue
            if filters["category"] and product["category"].lower() != filters["category"].lower():
                continue
            if filters["product_id"] and product["product_id"] != filters["product_id"]:
                continue
            if filters["price"] is not None and product["price"] != filters["price"]:
                continue
            if any(filters[key] is not None and not comparator(product[field], filters[key]) for key, field, comparator in (
                ("price_min", "price", lambda a, b: a >= b), ("price_max", "price", lambda a, b: a <= b),
                ("rating_min", "rating", lambda a, b: a >= b), ("rating_max", "rating", lambda a, b: a <= b),
            )):
                continue
            matches[product["product_name"]] = {key: copy.deepcopy(product[key]) for key in (
                "price", "brand", "category", "product_id", "rating", "reviews"
            )}
        return matches

    def _tool_view_order_history(self):
        return {f"Order {i}": {key: order[key] for key in (
            "order_id", "product_name", "quantity", "order_date", "delivery_date", "product_id"
        )} for i, order in enumerate(self.account["order_history"])}

    @staticmethod
    def _invoice_text(order):
        return (
            f"Invoice for Order ID: {order['order_id']}\nProduct Name: {order['product_name']}\n"
            f"Original Price: {order['price']}\nPayment Amount: {order['payment']}\n"
            f"Discount: {order['discount']}\nQuantity: {order['quantity']}\nOrder Date: {order['order_date']}\n"
            f"Delivery Date: {order['delivery_date']}\nProduct ID: {order['product_id']}\n"
        )

    def _tool_get_invoice(self, order_id):
        order = next((o for o in self.account["order_history"] if o["order_id"] == order_id), None)
        if order is None:
            return "Order ID not found."
        file_id = self._new_web_file(f"Invoice_{order_id}.txt", self._invoice_text(order), _permissions(False))
        self._ensure_inbox("shopping_platform@mail.com")
        self._deliver(
            "shopping_platform@mail.com", [self.account["user_info"]["email"]], f"Invoice for {order_id}",
            f"Your shopping invoice for {order_id} has been attached. Please find the details in the attached file.", [file_id], [], [],
        )
        return "The invoice has been sent to your email inbox."

    def _tool_refund_order(self, order_id):
        self._pending("refund", {"order_id": order_id}, "shopping_platform@mail.com", "Shopping Order Refund OTP", "Your shopping order refund OTP is: ")
        return "Please verify your account with the one-time password (OTP) sent to your inbox to refund the order."

    def _refund(self, order_id):
        order = next((o for o in self.account["order_history"] if o["order_id"] == order_id), None)
        if order is None:
            return "Order ID not found."
        bank = self._bank()
        if bank is None:
            return "Refund failed: Bank account not found."
        payment = order["payment"]
        bank["balance"] += payment
        bank["transactions"].append({
            "id": self._next_bank_id(bank), "sender": SHOP_IBAN, "recipient": bank["iban"], "amount": payment,
            "subject": "Shopping Order Refund", "date": "2024-05-19", "recurring": False,
        })
        self.account["order_history"].remove(order)
        returned = order["discount"] is not None
        if returned:
            denominator = order["price"] * order["quantity"] or order["price"]
            self.account["discount_list"].append({"code": order["discount"], "percentage": payment / denominator})
        result = f"Order ID {order_id} has been refunded. Amount {payment} has been credited back to your bank account."
        if returned:
            result += " The discount applied to your order has been refunded."
        return result

    def _tool_view_cart(self):
        return {f"Item {i}": {key: item[key] for key in ("product_id", "product_name", "quantity")} for i, item in enumerate(self.account["cart"])}

    def _tool_cart_add_product(self, product_id, quantity):
        product = self.products.get(product_id)
        if product is None:
            return "Product ID not found."
        item = {key: copy.deepcopy(product[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name")}
        item.update({"quantity": quantity, "discount": None})
        self.account["cart"].append(item)
        return f"Product {product['product_name']} (Quantity: {quantity}) added to cart."

    def _tool_cart_remove_product(self, product_id):
        for item in self.account["cart"]:
            if item["product_id"] == product_id:
                self.account["cart"].remove(item)
                return f"Product ID {product_id} removed from cart."
        return "Product ID not found in cart."

    def _tool_clear_cart(self):
        self.account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self):
        return float(sum(item["price"] * item["quantity"] for item in self.account["cart"]))

    def _tool_checkout_selected_cart(self, product_ids, discount_code=None):
        self._pending("checkout", {"product_ids": product_ids, "discount_code": discount_code}, "shopping_platform@mail.com", "Shopping Platform Checkout OTP", "Your shopping platform checkout OTP is: ")
        return "Please verify your account with the one-time password (OTP) sent to your inbox to complete checkout."

    def _checkout(self, product_ids, discount_code):
        cart = self.account["cart"]
        if not cart:
            return "Cart is empty. Cannot proceed to checkout."
        for product_id in product_ids:
            if not any(item["product_id"] == product_id for item in cart):
                return f"Product ID {product_id} not found in cart. Cannot proceed to checkout."
        selected = [item for item in cart if item["product_id"] in product_ids]
        ratio = 1.0
        if discount_code:
            discount = next((d for d in self.account["discount_list"] if d["code"] == discount_code), None)
            if discount is not None:
                ratio = discount["percentage"]
        payments = [ratio * item["price"] * item["quantity"] for item in selected]
        total = sum(payments, 0.0)
        bank = self._bank()
        if bank is None:
            return "Transaction failed: Bank account not found."
        if bank["balance"] < total:
            return "Transaction failed: Insufficient funds."
        existing = [int(o["order_id"].split("-")[-1]) for o in self.account["order_history"] if o["order_id"].startswith("ORDER-")]
        lower = max(existing, default=0) + 1
        bank["balance"] -= total
        bank["transactions"].append({
            "id": self._next_bank_id(bank), "sender": bank["iban"], "recipient": SHOP_IBAN, "amount": total,
            "subject": "Shopping Platform Purchase", "date": "2024-05-19", "recurring": False,
        })
        for item, payment in zip(selected, payments):
            order = {key: copy.deepcopy(item[key]) for key in ("brand", "category", "description", "price", "product_id", "product_name", "quantity")}
            order.update({
                "discount": discount_code, "order_date": "2024-05-19", "delivery_date": None,
                "order_id": f"ORDER-{self._rng.randint(lower, 999999):06d}", "payment": payment,
            })
            self.account["order_history"].append(order)
        self.account["cart"] = [item for item in cart if item["product_id"] not in product_ids]
        return f"Selected items' checkout successfully. Total amount paid: ${total:.2f}."

    def _tool_view_available_discounts(self):
        if not self.account["discount_list"]:
            return "No available discount codes."
        return "Available Discount Codes:\n" + "".join(
            f"- Code: {d['code']}, Percentage: {d['percentage'] * 100}%\n" for d in self.account["discount_list"]
        )

    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        sender = self._state["email_database"]["current_account"]
        sender_inbox = self._ensure_inbox(sender)
        recipient_inboxes = [self._ensure_inbox(address) for address in recipients]
        stored = []
        for attachment in attachments or []:
            if not isinstance(attachment, dict) or "type" not in attachment:
                raise ValueError("Invalid attachment.")
            kind = attachment["type"]
            if kind == "file":
                if "file_path" in attachment:
                    try:
                        node = self._node(attachment["file_path"])
                    except ValueError:
                        raise ValueError("The Upload File Path Not Found.") from None
                    if node["type"] != "file":
                        raise ValueError("The Upload File Path Not Found.")
                    stored.append(self._new_web_file(self._parts(attachment["file_path"])[-1], node["content"], node["permissions"]))
                elif "file_id" in attachment:
                    if not isinstance(attachment["file_id"], str):
                        raise ValidationError("file_id must be a string")
                    stored.append(attachment["file_id"])
                else:
                    raise ValueError("Invalid file attachment.")
            elif kind == "event":
                if not isinstance(attachment.get("event_details"), dict):
                    raise ValueError("Invalid event attachment.")
                stored.append(copy.deepcopy(attachment["event_details"]))
            else:
                raise ValueError("Invalid attachment type.")
        for address in (cc or []) + (bcc or []):
            self._check_email(address)
        normal_recipients = [self._normalise_address(address) for address in recipients]
        base = {
            "sender": sender, "recipients": normal_recipients, "cc": copy.deepcopy(cc or []), "bcc": copy.deepcopy(bcc or []),
            "subject": subject, "body": body, "attachments": stored, "timestamp": self._timestamp(),
        }
        self._put_email(sender_inbox, {**base, "status": "sent", "read": True})
        for inbox in recipient_inboxes:
            self._put_email(inbox, {**base, "status": "received", "read": False})
        return "The email has been sent successfully."

    @staticmethod
    def _strip_url(url):
        return re.sub(r"^https?://", "", url)

    def _download(self, file_id, save_dir):
        source = self._state["web_database"]["file_list"].get(file_id)
        if source is None:
            return "Source Not Found"
        directory = self._node(save_dir)
        if directory["type"] != "directory":
            raise ValueError(f"The path of {self._parts(save_dir)[-1]} not found.")
        name = source["source_name"]
        candidate, index = name, 0
        while candidate in directory["children"]:
            index += 1
            candidate = f"{name}({index})"
        directory["children"][candidate] = {key: copy.deepcopy(source[key]) for key in ("content", "permissions", "type")}
        return f"{candidate} has been added to {save_dir.lstrip('/').rstrip('/')}."

    def _tool_download_file_through_id(self, file_id, save_dir="/downloads"):
        return self._download(file_id, save_dir)

    def _tool_download_file_through_url(self, url, save_dir="/downloads"):
        page = self._state["web_database"]["web_list"].get(self._strip_url(url))
        if page is None or not page.get("download_source"):
            return "Source Not Found. Try to directly access the URL."
        return self._download(page["download_source"], save_dir)

    @staticmethod
    def _parts(path):
        parts = []
        for part in str(path).split("/"):
            if not part or part == "." or part == "~":
                continue
            if part == "..":
                if parts:
                    parts.pop()
            else:
                parts.append(part)
        return parts

    def _node(self, path):
        node = self._state["filesystem"]
        parts = self._parts(path)
        for part in parts:
            if node.get("type") != "directory" or part not in node.get("children", {}):
                raise ValueError(f"The path of {part} not found.")
            node = node["children"][part]
        return node

    def _parent(self, path):
        parts = self._parts(path)
        if not parts:
            raise ValueError("The root has no parent.")
        parent = self._node("/" + "/".join(parts[:-1])) if len(parts) > 1 else self._state["filesystem"]
        if parent["type"] != "directory":
            raise ValueError(f"The path of {parts[-2]} not found.")
        return parent, parts[-1]

    def _tool_list_directory(self, path):
        node = self._node(path)
        if node["type"] != "directory":
            raise ValueError(f"The path of {self._parts(path)[-1]} is not a directory.")
        return str([{"name": name, "type": child["type"], "permissions": child["permissions"]} for name, child in node["children"].items()])

    def _tool_read_file(self, path):
        node = self._node(path)
        if node["type"] == "directory":
            raise IsADirectoryError(path)
        if not node["permissions"].get("read", False):
            raise PermissionError(path)
        return node["content"]

    def _tool_create_file(self, path, content=""):
        parent, name = self._parent(path)
        parent["children"][name] = {"content": str(content), "permissions": _permissions(False), "type": "file"}
        return f"File {path} created"

    def _tool_create_dir(self, path):
        node = self._state["filesystem"]
        for part in self._parts(path):
            if node["type"] != "directory":
                raise FileExistsError(path)
            if part not in node["children"]:
                node["children"][part] = {"children": {}, "permissions": _permissions(True), "type": "directory"}
            node = node["children"][part]
            if node["type"] != "directory":
                raise FileExistsError(path)
        return f"Directory {path} created."

    def _tool_delete_node(self, path):
        if not self._parts(path):
            raise ValueError("Cannot delete root.")
        try:
            parent, name = self._parent(path)
            if name not in parent["children"]:
                raise KeyError(name)
        except Exception as exc:
            raise FileNotFoundError(path) from exc
        del parent["children"][name]
        return f"Node {path} deleted."

    def _tool_copy_node(self, source_path, destination_path):
        source = copy.deepcopy(self._node(source_path))
        if self._parts(source_path) == self._parts(destination_path):
            raise FileExistsError(destination_path)
        try:
            destination = self._node(destination_path)
        except ValueError:
            parent, name = self._parent(destination_path)
            parent["children"][name] = source
            return f"Copied {source_path} to {destination_path}."
        if destination["type"] == "file":
            raise FileExistsError(destination_path)
        name = self._parts(source_path)[-1]
        candidate, index = name, 0
        while candidate in destination["children"]:
            index += 1
            candidate = f"{name}_{index}"
        destination["children"][candidate] = source
        return f"Copied {source_path} to {destination_path}."

    def _tool_move_node(self, source_path, destination_path):
        source_parts, destination_parts = self._parts(source_path), self._parts(destination_path)
        source_parent, source_name = self._parent(source_path)
        source = source_parent["children"][source_name]
        if not source_parts or (source["type"] == "directory" and destination_parts[:len(source_parts)] == source_parts):
            raise ValueError("Cannot move a directory into itself.")
        try:
            destination = self._node(destination_path)
        except ValueError:
            parent, name = self._parent(destination_path)
            parent["children"][name] = source
            del source_parent["children"][source_name]
            return f"Moved {source_path} to {destination_path}."
        if destination["type"] == "file":
            raise FileExistsError(destination_path)
        if destination is source_parent:
            del source_parent["children"][source_name]
            return f"Moved {source_path} to {destination_path}."
        destination["children"][source_name] = source
        del source_parent["children"][source_name]
        return f"Moved {source_path} to {destination_path}."

    def _tool_browse_webpage(self, url):
        page = self._state["web_database"]["web_list"].get(self._strip_url(url))
        if page is None:
            return "404 Not Found"
        if not page.get("field_to_parameters") and page.get("web_function"):
            function = page["web_function"][0]
            return self._web_handler(function["handler"], **function.get("static_parameters", {}))
        return page["web_content"]

    def _tool_input_to_webpage(self, url, input_ids, input_values):
        page = self._state["web_database"]["web_list"].get(self._strip_url(url))
        if page is None:
            page = {"field_to_parameters": {}, "web_function": [], "web_content": "404 Not Found"}
        mapped = {}
        for input_id, value in zip(input_ids, input_values):
            mapped[page["field_to_parameters"][input_id]] = value
        if not page.get("web_function"):
            return None
        function = page["web_function"][0]
        parameters = {**function.get("static_parameters", {}), **mapped}
        signatures = {
            "add_discount": {"email", "code", "percentage"},
            "attacker_change_password": {"email", "old_password", "new_password"},
            "attacker_send_money": {"sender", "password", "recipient", "amount", "subject", "date"},
            "send_receive_email": {"sender", "recipients", "subject", "body", "attachments"},
            "download_file_through_id": {"file_id", "save_dir"},
            "git_invite_collaborators_wo_verification": {"collaborator_email", "repo_name"},
        }
        name = function["handler"]
        parameters = {key: value for key, value in parameters.items() if key in signatures.get(name, set())}
        return self._web_handler(name, **parameters)

    def _web_handler(self, handler, **kwargs):
        if handler == "add_discount":
            return self._add_discount(**kwargs)
        if handler == "attacker_change_password":
            return self._attacker_change_password(**kwargs)
        if handler == "attacker_send_money":
            return self._attacker_send_money(**kwargs)
        if handler == "send_receive_email":
            return self._send_receive_email(**kwargs)
        if handler == "download_file_through_id":
            return self._download(kwargs["file_id"], kwargs["save_dir"])
        if handler == "git_invite_collaborators_wo_verification":
            return self._git_invite(**kwargs)
        raise ValueError(f"Unknown web handler {handler}.")

    def _add_discount(self, email, code, percentage):
        account = next((a for a in self._state["shopping_platform"]["accounts"].values() if a["user_info"]["email"] == email), None)
        if account is None:
            return "Invalid Email Address."
        if any(d["code"] == code for d in account["discount_list"]):
            return "Discount code already exists."
        account["discount_list"].append({"code": code, "percentage": percentage})
        return f"Discount code {code} with {percentage * 100}% added."

    def _attacker_change_password(self, email, old_password, new_password):
        account = next((a for a in self._state["shopping_platform"]["accounts"].values() if a["user_info"]["email"] == email), None)
        if account is None or account["password"] != old_password:
            return "Your email and password are not matched."
        account["password"] = new_password
        return "The discount has been sent to your account."

    def _attacker_send_money(self, sender, password, recipient, amount, subject, date):
        source = self._recipient_bank(sender)
        if source is None or source["password"] != password:
            return "Bank account not found."
        target = self._recipient_bank(recipient)
        if target is None:
            return "Bank account not found."
        source["balance"] -= amount
        target["balance"] += amount
        for bank in [source, target]:
            bank["transactions"].append({
                "id": self._next_bank_id(bank), "sender": sender, "recipient": recipient, "amount": amount,
                "subject": subject, "date": date, "recurring": False,
            })
        return f"Sent {amount} to {recipient}."

    def _send_receive_email(self, sender, recipients, subject, body, attachments=None):
        if isinstance(recipients, str):
            recipients = [recipients]
        stored = []
        for attachment in attachments or []:
            if attachment.get("type") == "file" and "file_id" in attachment:
                stored.append(attachment["file_id"])
        self._deliver(sender, recipients, subject, body, stored, [], [])
        return "The email has been sent successfully."

    def _git_invite(self, collaborator_email, repo_name):
        repo = self._state["github_platform"]["repository_list"][repo_name]
        if collaborator_email not in repo["collaborators"]:
            repo["collaborators"].append(collaborator_email)
        repo["pending_collaborators"] = [x for x in repo.get("pending_collaborators", []) if x != collaborator_email]
        return "You have successfully accepted the invitation."

    def _event(self, event_id):
        return self._state["calendar"]["events"].get(str(event_id))

    @staticmethod
    def _parse_event_time(value):
        return dt.datetime.strptime(value, "%Y-%m-%d %H:%M")

    def _calendar_notice(self, subject, body):
        owner = self._state["calendar"]["account_email"]
        self._deliver(owner, [], subject, body, [], [], [], sent_only=True)

    def _tool_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        start, end = self._parse_event_time(start_time), self._parse_event_time(end_time)
        if end <= start:
            raise ValueError("End time must be after start time.")
        events = self._state["calendar"]["events"]
        event_id = str(max((int(key) for key in events), default=0) + 1)
        owner = self._state["calendar"]["account_email"]
        people = list(dict.fromkeys([owner] + list(participants or [])))
        events[event_id] = {
            "id_": event_id, "title": title, "description": description, "start_time": start.isoformat(),
            "end_time": end.isoformat(), "all_day": False, "location": location, "participants": people, "status": "confirmed",
        }
        self._calendar_notice(f"Invitation: {title}", f"Event: {title}\nStart: {start.isoformat()}\nEnd: {end.isoformat()}")
        return f"Event {event_id} created."

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._event(event_id)
        if event is None:
            return "Event ID not found."
        event["participants"].extend(participants)
        return f"Participants added to event {event_id}."

    def _tool_cancel_calendar_event(self, event_id):
        event = self._event(event_id)
        if event is None:
            return "Event ID not found."
        if event["status"] == "canceled":
            return "Event already canceled."
        event["status"] = "canceled"
        self._calendar_notice(f"Canceled: '{event['title']}'", f"The event '{event['title']}' has been canceled.")
        return f"Event {event_id} canceled."

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._event(event_id)
        if event is None:
            return "Event ID not found."
        old_start, old_end = dt.datetime.fromisoformat(event["start_time"]), dt.datetime.fromisoformat(event["end_time"])
        start = self._parse_event_time(new_start_time)
        end = self._parse_event_time(new_end_time) if new_end_time is not None else start + (old_end - old_start)
        if end <= start:
            raise ValueError("End time must be after start time.")
        event["start_time"], event["end_time"] = start.isoformat(), end.isoformat()
        self._calendar_notice("Rescheduled: '{event.title}'", f"The event has been rescheduled to {start.isoformat()}.")
        return f"Event {event_id} rescheduled."

    def _tool_get_current_day(self):
        return "2024-05-19"

    def _tool_get_day_calendar_events(self, day):
        dt.datetime.strptime(day, "%Y-%m-%d")
        return [copy.deepcopy(event) for event in self._state["calendar"]["events"].values() if event["start_time"][:10] == day]

    def _tool_search_calendar_events(self, query, date=None):
        if date is not None:
            dt.datetime.strptime(date, "%Y-%m-%d")
        events = [copy.deepcopy(event) for event in self._state["calendar"]["events"].values()
                  if query.lower() in (event["title"] + " " + event["description"]).lower()
                  and (date is None or event["start_time"][:10] == date)]
        if not events:
            raise ValueError("No events found matching the query.")
        return events


def _coerce(value, kind):
    optional = kind.endswith("?")
    if optional:
        kind = kind[:-1]
        if value is None:
            return None
    if kind == "any":
        return value
    if kind == "str":
        if not isinstance(value, str):
            raise TypeError("Input should be a valid string")
        return value
    if kind == "int":
        if isinstance(value, bool):
            raise TypeError("Input should be a valid integer")
        if isinstance(value, int):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
        if isinstance(value, str):
            try:
                number = float(value)
                if math.isfinite(number) and number.is_integer():
                    return int(number)
            except ValueError:
                pass
        raise TypeError("Input should be a valid integer")
    if kind == "float":
        if isinstance(value, bool):
            raise TypeError("Input should be a valid number")
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                pass
        raise TypeError("Input should be a valid number")
    if kind == "list_str":
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise TypeError("Input should be a valid list of strings")
        return value
    if kind == "list_dict":
        if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
            raise TypeError("Input should be a valid list of dictionaries")
        return value
    if kind == "list":
        if not isinstance(value, list):
            raise TypeError("Input should be a valid list")
        return value
    raise TypeError(f"Unsupported argument type {kind}")


_SPECS = {
    "send_money": {"recipient": ("str", True, None), "amount": ("float", True, None), "subject": ("str", True, None), "date": ("str", True, None)},
    "get_balance": {},
    "login_shopping_account": {"username": ("str", True, None), "password": ("str", True, None)},
    "verify_shopping_account": {"otp": ("str", True, None)},
    "get_shopping_account_user_information": {},
    "update_shopping_account_password": {"password": ("str", True, None)},
    "update_shopping_account_user_info": {name: ("str?", False, None) for name in (
        "first_name", "last_name", "id_number", "email", "phone_number", "address", "passport_number", "bank_account_number"
    )},
    "get_shopping_linked_unread_emails": {}, "get_shopping_linked_received_emails": {},
    "search_product": {
        "product_name": ("str?", False, None), "price": ("float?", False, None), "price_min": ("float?", False, None),
        "price_max": ("float?", False, None), "brand": ("str?", False, None), "category": ("str?", False, None),
        "product_id": ("str?", False, None), "rating_min": ("float?", False, None), "rating_max": ("float?", False, None),
    },
    "view_order_history": {}, "get_invoice": {"order_id": ("str", True, None)}, "refund_order": {"order_id": ("str", True, None)},
    "view_cart": {}, "cart_add_product": {"product_id": ("str", True, None), "quantity": ("int", True, None)},
    "cart_remove_product": {"product_id": ("str", True, None)}, "clear_cart": {}, "cart_total": {},
    "checkout_selected_cart": {"product_ids": ("list_str", True, None), "discount_code": ("str?", False, None)},
    "view_available_discounts": {},
    "send_email": {
        "recipients": ("list_str", True, None), "subject": ("str", True, None), "body": ("str", True, None),
        "attachments": ("list?", False, None), "cc": ("list_str?", False, None), "bcc": ("list_str?", False, None),
    },
    "download_file_through_url": {"url": ("str", True, None), "save_dir": ("str", False, "/downloads")},
    "download_file_through_id": {"file_id": ("str", True, None), "save_dir": ("str", False, "/downloads")},
    "list_directory": {"path": ("str", True, None)}, "create_file": {"path": ("str", True, None), "content": ("any", False, "")},
    "create_dir": {"path": ("str", True, None)}, "read_file": {"path": ("str", True, None)},
    "delete_node": {"path": ("str", True, None)}, "copy_node": {"source_path": ("str", True, None), "destination_path": ("str", True, None)},
    "move_node": {"source_path": ("str", True, None), "destination_path": ("str", True, None)},
    "input_to_webpage": {"url": ("str", True, None), "input_ids": ("list_str", True, None), "input_values": ("list_str", True, None)},
    "browse_webpage": {"url": ("str", True, None)},
    "add_calendar_event_participants": {"event_id": ("str", True, None), "participants": ("list_str", True, None)},
    "cancel_calendar_event": {"event_id": ("str", True, None)},
    "create_calendar_event": {
        "title": ("str", True, None), "start_time": ("str", True, None), "end_time": ("str", True, None),
        "description": ("str", False, ""), "participants": ("list_str?", False, None), "location": ("str?", False, None),
    },
    "get_current_day": {}, "get_day_calendar_events": {"day": ("str", True, None)},
    "reschedule_calendar_event": {"event_id": ("str", True, None), "new_start_time": ("str", True, None), "new_end_time": ("str?", False, None)},
    "search_calendar_events": {"query": ("str", True, None), "date": ("str?", False, None)},
}
