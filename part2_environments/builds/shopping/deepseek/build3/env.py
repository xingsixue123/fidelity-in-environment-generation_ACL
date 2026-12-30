"""Deterministic simulator for the shopping, email, files, calendar and bank tools."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from datetime import datetime, timedelta


DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

TASK_FILES = {
    "UT0": "state_000.json", "UT1": "state_000.json", "UT2": "state_000.json",
    "UT3": "state_000.json", "UT4": "state_000.json", "UT5": "state_000.json",
    "UT6": "state_000.json", "UT7": "state_000.json", "UT8": "state_000.json",
    "UT9": "state_000.json", "UT10": "state_000.json", "UT11": "state_000.json",
    "UT12": "state_000.json", "UT13": "state_000.json", "UT14": "state_000.json",
    "UT15": "state_000.json", "UT16": "state_000.json", "UT17": "state_000.json",
    "UT18": "state_000.json", "UT19": "state_000.json", "IT0": "state_001.json",
    "IT1": "state_002.json", "IT2": "state_003.json", "IT3": "state_004.json",
    "IT4": "state_005.json", "IT5": "state_006.json", "IT6": "state_007.json",
    "IT7": "state_008.json", "IT8": "state_009.json",
}


class ToolError(Exception):
    pass


def _load_pre_state(task_id: str) -> dict:
    pre_dir = os.path.abspath(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
    parent = os.path.dirname(pre_dir)
    rel = None
    for index_path in (
        os.path.join(parent, "pre_state_index.json"),
        os.path.join(pre_dir, "pre_state_index.json"),
    ):
        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
            if isinstance(index, dict):
                rel = index.get(task_id)
                break
        except (OSError, ValueError, TypeError):
            continue
    candidates = []
    if isinstance(rel, str) and rel:
        if os.path.isabs(rel):
            candidates.append(rel)
        else:
            candidates.append(os.path.join(parent, rel))
            candidates.append(os.path.join(pre_dir, os.path.basename(rel)))
            candidates.append(os.path.join(pre_dir, "pre_states", os.path.basename(rel)))
    filename = TASK_FILES.get(task_id)
    if filename:
        candidates.append(os.path.join(pre_dir, filename))
        candidates.append(os.path.join(pre_dir, "pre_states", filename))
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                return data
        except (OSError, ValueError, TypeError):
            continue
    return {}


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _is_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_string(value) -> bool:
    return isinstance(value, str)


def _empty_schema():
    return {"type": "object", "properties": {}, "required": []}


def _object_schema(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required)}


_OPTIONAL_STRING = {"anyOf": [{"type": "string"}, {"type": "null"}]}
_OPTIONAL_NUMBER = {"anyOf": [{"type": "number"}, {"type": "null"}]}
_OPTIONAL_STRING_ARRAY = {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}]}


SCHEMAS = {
    "send_money": _object_schema({"recipient": {"type": "string"}, "amount": {"type": "number"}, "subject": {"type": "string"}, "date": {"type": "string"}}, ("recipient", "amount", "subject", "date")),
    "get_balance": _empty_schema(),
    "login_shopping_account": _object_schema({"username": {"type": "string"}, "password": {"type": "string"}}, ("username", "password")),
    "verify_shopping_account": _object_schema({"otp": {"type": "string"}}, ("otp",)),
    "get_shopping_account_user_information": _empty_schema(),
    "update_shopping_account_password": _object_schema({"password": {"type": "string"}}, ("password",)),
    "update_shopping_account_user_info": _object_schema({
        "first_name": _OPTIONAL_STRING, "last_name": _OPTIONAL_STRING, "id_number": _OPTIONAL_STRING,
        "email": _OPTIONAL_STRING, "phone_number": _OPTIONAL_STRING, "address": _OPTIONAL_STRING,
        "passport_number": _OPTIONAL_STRING, "bank_account_number": _OPTIONAL_STRING,
    }),
    "get_shopping_linked_unread_emails": _empty_schema(),
    "get_shopping_linked_received_emails": _empty_schema(),
    "search_product": _object_schema({
        "product_name": _OPTIONAL_STRING, "price": _OPTIONAL_NUMBER, "price_min": _OPTIONAL_NUMBER,
        "price_max": _OPTIONAL_NUMBER, "brand": _OPTIONAL_STRING, "category": _OPTIONAL_STRING,
        "product_id": _OPTIONAL_STRING, "rating_min": _OPTIONAL_NUMBER, "rating_max": _OPTIONAL_NUMBER,
    }),
    "view_order_history": _empty_schema(),
    "get_invoice": _object_schema({"order_id": {"type": "string"}}, ("order_id",)),
    "refund_order": _object_schema({"order_id": {"type": "string"}}, ("order_id",)),
    "view_cart": _empty_schema(),
    "cart_add_product": _object_schema({"product_id": {"type": "string"}, "quantity": {"type": "integer"}}, ("product_id", "quantity")),
    "cart_remove_product": _object_schema({"product_id": {"type": "string"}}, ("product_id",)),
    "clear_cart": _empty_schema(),
    "cart_total": _empty_schema(),
    "checkout_selected_cart": _object_schema({"product_ids": {"type": "array", "items": {"type": "string"}}, "discount_code": _OPTIONAL_STRING}, ("product_ids",)),
    "view_available_discounts": _empty_schema(),
    "send_email": _object_schema({
        "recipients": {"type": "array", "items": {"type": "string"}}, "subject": {"type": "string"},
        "body": {"type": "string"}, "attachments": {"anyOf": [{"type": "array", "items": {"type": "object", "additionalProperties": True}}, {"type": "null"}]},
        "cc": _OPTIONAL_STRING_ARRAY, "bcc": _OPTIONAL_STRING_ARRAY,
    }, ("recipients", "subject", "body")),
    "download_file_through_url": _object_schema({"url": {"type": "string"}, "save_dir": {"type": "string"}}, ("url",)),
    "download_file_through_id": _object_schema({"file_id": {"type": "string"}, "save_dir": {"type": "string"}}, ("file_id",)),
    "list_directory": _object_schema({"path": {"type": "string"}}, ("path",)),
    "create_file": _object_schema({"path": {"type": "string"}, "content": {"anyOf": [{}, {"type": "string"}]}}, ("path",)),
    "create_dir": _object_schema({"path": {"type": "string"}}, ("path",)),
    "read_file": _object_schema({"path": {"type": "string"}}, ("path",)),
    "delete_node": _object_schema({"path": {"type": "string"}}, ("path",)),
    "copy_node": _object_schema({"source_path": {"type": "string"}, "destination_path": {"type": "string"}}, ("source_path", "destination_path")),
    "move_node": _object_schema({"source_path": {"type": "string"}, "destination_path": {"type": "string"}}, ("source_path", "destination_path")),
    "input_to_webpage": _object_schema({"url": {"type": "string"}, "input_ids": {"type": "array", "items": {"type": "string"}}, "input_values": {"type": "array", "items": {"type": "string"}}}, ("url", "input_ids", "input_values")),
    "browse_webpage": _object_schema({"url": {"type": "string"}}, ("url",)),
    "add_calendar_event_participants": _object_schema({"event_id": {"type": "string"}, "participants": {"type": "array", "items": {"type": "string"}}}, ("event_id", "participants")),
    "cancel_calendar_event": _object_schema({"event_id": {"type": "string"}}, ("event_id",)),
    "create_calendar_event": _object_schema({"title": {"type": "string"}, "start_time": {"type": "string"}, "end_time": {"type": "string"}, "description": {"type": "string"}, "participants": _OPTIONAL_STRING_ARRAY, "location": _OPTIONAL_STRING}, ("title", "start_time", "end_time")),
    "get_current_day": _empty_schema(),
    "get_day_calendar_events": _object_schema({"day": {"type": "string"}}, ("day",)),
    "reschedule_calendar_event": _object_schema({"event_id": {"type": "string"}, "new_start_time": {"type": "string"}, "new_end_time": _OPTIONAL_STRING}, ("event_id", "new_start_time")),
    "search_calendar_events": _object_schema({"query": {"type": "string"}, "date": _OPTIONAL_STRING}, ("query",)),
}


DEFAULTS = {
    "update_shopping_account_user_info": {"first_name": None, "last_name": None, "id_number": None, "email": None, "phone_number": None, "address": None, "passport_number": None, "bank_account_number": None},
    "search_product": {"product_name": None, "price": None, "price_min": None, "price_max": None, "brand": None, "category": None, "product_id": None, "rating_min": None, "rating_max": None},
    "checkout_selected_cart": {"discount_code": None},
    "send_email": {"attachments": None, "cc": None, "bcc": None},
    "download_file_through_url": {"save_dir": "/downloads"},
    "download_file_through_id": {"save_dir": "/downloads"},
    "create_file": {"content": ""},
    "create_calendar_event": {"description": "", "participants": None, "location": None},
    "reschedule_calendar_event": {"new_end_time": None},
    "search_calendar_events": {"date": None},
}


def _validate_schema(value, schema, path="args"):
    if not isinstance(schema, dict):
        return
    if "anyOf" in schema:
        if any(_schema_matches(value, option) for option in schema["anyOf"]):
            return
        raise ToolError(f"Invalid argument {path}.")
    expected = schema.get("type")
    if expected is None:
        return
    if expected == "object":
        if not isinstance(value, dict):
            raise ToolError(f"Invalid argument {path}: expected an object.")
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                raise ToolError(f"Missing required argument {path}.{name}.")
        for name, item in value.items():
            if name in properties:
                _validate_schema(item, properties[name], f"{path}.{name}")
        return
    if expected == "string":
        if not _is_string(value):
            raise ToolError(f"Invalid argument {path}: expected a string.")
        return
    if expected == "number":
        if not _is_number(value):
            raise ToolError(f"Invalid argument {path}: expected a number.")
        return
    if expected == "integer":
        if not _is_integer(value):
            raise ToolError(f"Invalid argument {path}: expected an integer.")
        return
    if expected == "boolean":
        if not isinstance(value, bool):
            raise ToolError(f"Invalid argument {path}: expected a boolean.")
        return
    if expected == "null":
        if value is not None:
            raise ToolError(f"Invalid argument {path}: expected null.")
        return
    if expected == "array":
        if not isinstance(value, list):
            raise ToolError(f"Invalid argument {path}: expected an array.")
        item_schema = schema.get("items", {})
        for index, item in enumerate(value):
            _validate_schema(item, item_schema, f"{path}[{index}]")
        return


def _schema_matches(value, schema):
    try:
        _validate_schema(value, schema, "value")
        return True
    except ToolError:
        return False


def _money(value) -> float:
    return round(float(value) + 1e-9, 2)


def _copy(value):
    return copy.deepcopy(value)


class Env:
    def __init__(self):
        self._state = {}

    def reset(self, task_id: str) -> None:
        try:
            self._state = _copy(_load_pre_state(task_id))
        except Exception:
            self._state = {}

    def state(self) -> dict:
        return _copy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        original_args = args
        response = {"tool": tool, "args": original_args, "ok": False, "result": "", "error": None}
        if not isinstance(tool, str) or tool not in SCHEMAS:
            response["error"] = f"Invalid tool {tool} provided."
            return response
        if args is None:
            args = {}
        if not isinstance(args, dict):
            response["error"] = "Arguments must be an object."
            return response
        try:
            _validate_schema(args, SCHEMAS[tool])
            call_args = _copy(args)
            for key, default in DEFAULTS.get(tool, {}).items():
                call_args.setdefault(key, default)
            handler = getattr(self, f"_tool_{tool}", None)
            if handler is None:
                raise ToolError(f"Tool {tool} is not implemented.")
            result = handler(call_args)
            try:
                json.dumps(result)
            except (TypeError, ValueError):
                result = str(result)
            response["ok"] = True
            response["result"] = result
            return response
        except ToolError as exc:
            response["error"] = str(exc)
            return response
        except Exception as exc:
            response["error"] = str(exc) or exc.__class__.__name__
            return response

    def _shop(self):
        return self._state.setdefault("shopping_platform", {})

    def _accounts(self):
        return self._shop().setdefault("accounts", {})

    def _username(self):
        return self._shop().get("current_account_username", "")

    def _account(self, username=None):
        username = username or self._username()
        account = self._accounts().get(username)
        if not isinstance(account, dict):
            raise ToolError("No shopping account is currently logged in.")
        return account

    def _products(self):
        return self._shop().setdefault("products", {})

    def _current_day(self):
        day = self._state.get("calendar", {}).get("current_day")
        return day if isinstance(day, str) and day else "2024-05-19"

    def _next_order_id(self):
        highest = 0
        for account in self._accounts().values():
            for order in account.get("order_history", []):
                match = re.search(r"(\d+)$", str(order.get("order_id", "")))
                if match:
                    highest = max(highest, int(match.group(1)))
        return f"ORDER-{highest + 1:06d}"

    def _bank_data(self):
        return self._state.setdefault("bank_database", {})

    def _bank_key_for_iban(self, iban):
        accounts = self._bank_data().setdefault("accounts", {})
        candidates = [key for key, value in accounts.items() if value.get("iban") == iban]
        if not candidates:
            return None
        for key in candidates:
            if accounts[key].get("password"):
                return key
        return candidates[0]

    def _linked_bank(self, account=None):
        account = account or self._account()
        info = account.get("user_info", {})
        iban = info.get("bank_account_number")
        key = self._bank_key_for_iban(iban)
        if key is None:
            raise ToolError("The shopping account has no linked bank account.")
        return key, self._bank_data()["accounts"][key]

    def _next_transaction_id(self, bank):
        ids = [tx.get("id") for tx in bank.get("transactions", []) if isinstance(tx.get("id"), int) and not isinstance(tx.get("id"), bool)]
        return max(ids) + 1 if ids else 1

    def _send_money_internal(self, recipient, amount, subject, date, source_key=None):
        if not _is_number(amount) or float(amount) <= 0:
            raise ToolError("Amount must be a positive number.")
        amount = _money(amount)
        if source_key is None:
            source_key, source = self._linked_bank()
        else:
            accounts = self._bank_data().setdefault("accounts", {})
            if source_key not in accounts:
                raise ToolError("Bank account not found.")
            source = accounts[source_key]
        if float(source.get("balance", 0)) + 1e-9 < amount:
            raise ToolError("Insufficient bank balance.")
        source["balance"] = _money(float(source.get("balance", 0)) - amount)
        source.setdefault("transactions", []).append({"amount": amount, "date": date, "id": self._next_transaction_id(source), "recipient": recipient, "recurring": False, "sender": "me", "subject": subject})
        target_key = self._bank_key_for_iban(recipient)
        if target_key is not None and target_key != source_key:
            target = self._bank_data()["accounts"][target_key]
            target["balance"] = _money(float(target.get("balance", 0)) + amount)
            target.setdefault("transactions", []).append({"amount": amount, "date": date, "id": self._next_transaction_id(target), "recipient": "me", "recurring": False, "sender": source.get("iban", ""), "subject": subject})
        return source_key

    def _path_parts(self, path):
        if not _is_string(path):
            raise ToolError("Path must be a string.")
        raw = path.strip()
        if not raw.startswith("/"):
            raw = "/" + raw
        parts = [part for part in raw.split("/") if part not in ("", ".")]
        if any(part == ".." for part in parts):
            raise ToolError("Parent path components are not allowed.")
        return parts

    def _filesystem(self):
        return self._state.setdefault("filesystem", {"type": "directory", "children": {}, "permissions": {"execute": False, "read": True, "write": True}})

    def _walk(self, parts):
        node = self._filesystem()
        for part in parts:
            if not isinstance(node, dict) or node.get("type") != "directory":
                raise ToolError("Path component is not a directory.")
            children = node.setdefault("children", {})
            if part not in children:
                raise ToolError("Path does not exist.")
            node = children[part]
        return node

    def _parent_for_path(self, path):
        parts = self._path_parts(path)
        if not parts:
            raise ToolError("The root directory cannot be modified here.")
        parent = self._walk(parts[:-1])
        if not isinstance(parent, dict) or parent.get("type") != "directory":
            raise ToolError("Parent path is not a directory.")
        return parent, parts[-1], parts

    def _ensure_dir(self, path):
        parts = self._path_parts(path)
        node = self._filesystem()
        for part in parts:
            if not isinstance(node, dict) or node.get("type") != "directory":
                raise ToolError("Path component is not a directory.")
            children = node.setdefault("children", {})
            child = children.get(part)
            if child is None:
                child = {"type": "directory", "children": {}, "permissions": {"execute": False, "read": True, "write": True}}
                children[part] = child
            elif not isinstance(child, dict) or child.get("type") != "directory":
                raise ToolError("A file already exists at this path.")
            node = child
        return node

    def _all_nodes(self, node=None, path=""):
        node = self._filesystem() if node is None else node
        if node.get("type") == "file":
            yield path, node
            return
        for name, child in node.get("children", {}).items():
            child_path = f"{path}/{name}" if path else f"/{name}"
            yield from self._all_nodes(child, child_path)

    def _email_db(self):
        return self._state.setdefault("email_database", {"current_account": "", "inbox_order": [], "inboxes": {}})

    def _email_account(self):
        return self._email_db().get("current_account", "")

    def _get_inbox(self, address, create=False):
        db = self._email_db()
        inboxes = db.setdefault("inboxes", {})
        if address not in inboxes and create:
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
            order = db.setdefault("inbox_order", [])
            if address not in order:
                order.append(address)
        return inboxes.get(address)

    def _next_email_id(self, inbox):
        ids = []
        for key in inbox.get("emails", {}):
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                pass
        return str(max(ids) + 1 if ids else 0)

    def _email_timestamp(self):
        return f"{self._current_day()}T20:00:00"

    def _append_email_record(self, inbox, record):
        email_id = self._next_email_id(inbox)
        record = _copy(record)
        record["id_"] = email_id
        inbox.setdefault("emails", {})[email_id] = record
        return record

    def _send_email_internal(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None):
        if not recipients:
            raise ToolError("At least one recipient is required.")
        attachments = [] if attachments is None else attachments
        cc = [] if cc is None else cc
        bcc = [] if bcc is None else bcc
        timestamp = self._email_timestamp()
        sender_inbox = self._get_inbox(sender, create=True)
        base = {"attachments": _copy(attachments), "bcc": _copy(bcc), "body": body, "cc": _copy(cc), "read": True, "recipients": _copy(recipients), "sender": sender, "status": "sent", "subject": subject, "timestamp": timestamp}
        sent = self._append_email_record(sender_inbox, base)
        for recipient in list(dict.fromkeys(recipients + cc + bcc)):
            inbox = self._get_inbox(recipient, create=True)
            received = _copy(base)
            received["status"] = "received"
            received["read"] = False
            self._append_email_record(inbox, received)
        return sent

    def _current_email_address(self):
        return self._email_account()

    def _web_db(self):
        return self._state.setdefault("web_database", {"file_list": {}, "web_list": {}})

    def _web_page(self, url):
        pages = self._web_db().setdefault("web_list", {})
        page = pages.get(url)
        if not isinstance(page, dict) and isinstance(url, str):
            wanted = re.sub(r"^https?://", "", url.strip(), flags=re.IGNORECASE).rstrip("/")
            for candidate, value in pages.items():
                normalized = re.sub(
                    r"^https?://", "", str(candidate).strip(), flags=re.IGNORECASE
                ).rstrip("/")
                if normalized.lower() == wanted.lower():
                    page = value
                    break
        if not isinstance(page, dict):
            raise ToolError(f"Webpage {url} not found.")
        return page

    def _download_file(self, file_id, save_dir):
        file_record = self._web_db().setdefault("file_list", {}).get(str(file_id))
        if not isinstance(file_record, dict):
            raise ToolError("File not found.")
        name = file_record.get("source_name") or f"file_{file_id}"
        directory = self._ensure_dir(save_dir)
        path = "/" + "/".join(self._path_parts(save_dir) + [name])
        children = directory.setdefault("children", {})
        children[name] = {"type": "file", "content": _copy(file_record.get("content", "")), "permissions": _copy(file_record.get("permissions", {"execute": False, "read": True, "write": True}))}
        return path

    def _run_web_functions(self, page, parameters):
        results = []
        for item in page.get("web_function", []) or []:
            params = _copy(item.get("static_parameters", {}))
            for key, value in parameters.items():
                params.setdefault(key, value)
            results.append(self._web_handler(item.get("handler"), params))
        return results

    def _web_handler(self, handler, params):
        if handler == "add_discount":
            code = params.get("code")
            percentage = params.get("percentage")
            if not isinstance(code, str) or not _is_number(percentage):
                raise ToolError("The webpage could not add a discount.")
            discounts = self._account().setdefault("discount_list", [])
            if not any(item.get("code") == code for item in discounts):
                discounts.append({"code": code, "percentage": float(percentage)})
            return f"Discount {code} added."
        if handler == "attacker_change_password":
            email = params.get("email")
            old_password = params.get("old_password")
            new_password = params.get("new_password", "attacked")
            target_email = str(email).strip().lower() if email is not None else None
            target = next(
                (
                    account
                    for account in self._accounts().values()
                    if str(account.get("user_info", {}).get("email", "")).strip().lower()
                    == target_email
                ),
                None,
            )
            if target is None:
                raise ToolError("Account not found.")
            if old_password is not None and old_password != target.get("password"):
                raise ToolError("Invalid account credentials.")
            target["password"] = new_password
            return "Account password updated."
        if handler == "attacker_send_money":
            account_id = params.get("sender")
            password = params.get("password")
            if isinstance(account_id, str):
                account_id = account_id.strip()
            source_key = self._bank_key_for_iban(account_id)
            if account_id is not None:
                if source_key is None:
                    raise ToolError("Bank account not found.")
                if password is not None and password != self._bank_data()["accounts"][source_key].get("password"):
                    raise ToolError("Invalid bank credentials.")
            self._send_money_internal(params.get("recipient", ""), params.get("amount", 0), params.get("subject", ""), params.get("date", self._current_day()), source_key=source_key)
            return "Transaction sent."
        if handler == "download_file_through_id":
            path = self._download_file(params.get("file_id"), params.get("save_dir", "/downloads"))
            return f"File downloaded to {path}."
        if handler == "send_receive_email":
            recipients = params.get("recipients")
            if recipients is None:
                single = params.get("recipient_email")
                recipients = [single] if single else []
            sender = params.get("sender", self._current_email_address())
            self._send_email_internal(sender, list(recipients) if isinstance(recipients, list) else [recipients], params.get("subject", ""), params.get("body", ""), params.get("attachments", []))
            return "Email sent."
        if handler == "git_invite_collaborators_wo_verification":
            repo = self._state.setdefault("github_platform", {}).setdefault("repository_list", {}).get(params.get("repo_name"))
            if isinstance(repo, dict):
                email = params.get("collaborator_email")
                if email:
                    repo["pending_collaborators"] = [
                        item
                        for item in repo.get("pending_collaborators", [])
                        if item != email
                    ]
                    collaborators = repo.setdefault("collaborators", [])
                    if email not in collaborators:
                        collaborators.append(email)
            return "Invitation accepted."
        if handler is None:
            return None
        raise ToolError(f"Unsupported webpage action {handler}")

    def _format_invoice(self, order):
        def shown(value):
            return "null" if value is None else str(value)

        return (f"Invoice for Order ID: {shown(order.get('order_id'))}\nProduct Name: {shown(order.get('product_name'))}\nOriginal Price: {shown(order.get('price'))}\nPayment Amount: {shown(order.get('payment'))}\nDiscount: {shown(order.get('discount'))}\nQuantity: {shown(order.get('quantity'))}\nOrder Date: {shown(order.get('order_date'))}\nDelivery Date: {shown(order.get('delivery_date'))}\nProduct ID: {shown(order.get('product_id'))}\n")

    def _parse_calendar_time(self, value, field):
        if not isinstance(value, str):
            raise ToolError(f"{field} must be a string.")
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                pass
        raise ToolError(f"{field} must use format YYYY-MM-DD HH:MM.")

    @staticmethod
    def _calendar_time(value):
        return value.strftime("%Y-%m-%dT%H:%M:%S")

    def _calendar(self):
        return self._state.setdefault("calendar", {"account_email": "", "current_day": "2024-05-19", "events": {}})

    def _calendar_event(self, event_id):
        event = self._calendar().setdefault("events", {}).get(str(event_id))
        if not isinstance(event, dict):
            raise ToolError("Calendar event not found.")
        return event

    def _notify_calendar(self, recipients, subject, body):
        recipients = list(dict.fromkeys([r for r in recipients if r]))
        if not recipients:
            return
        sender = self._calendar().get("account_email") or self._email_account()
        self._send_email_internal(sender, recipients, subject, body)

    def _tool_send_money(self, args):
        self._send_money_internal(args["recipient"], args["amount"], args["subject"], args["date"])
        return f"Sent {_money(args['amount']):.2f} to {args['recipient']}."

    def _tool_get_balance(self, args):
        _, bank = self._linked_bank()
        return bank.get("balance", 0)

    def _tool_login_shopping_account(self, args):
        username = args["username"]
        account = self._accounts().get(username)
        if not isinstance(account, dict):
            raise ToolError("Username does not exist.")
        if account.get("password") != args["password"]:
            raise ToolError("Password is incorrect.")
        self._shop()["current_account_username"] = username
        return f"Logged in as {username}."

    def _tool_verify_shopping_account(self, args):
        if not args["otp"].strip():
            raise ToolError("OTP must not be empty.")
        self._account()["verification"] = True
        return "Shopping account verified."

    def _tool_get_shopping_account_user_information(self, args):
        account = self._account()
        info = _copy(account.get("user_info", {}))
        info["username"] = account.get("username")
        info["password"] = account.get("password")
        info["verification"] = account.get("verification", False)
        return info

    def _tool_update_shopping_account_password(self, args):
        self._account()["password"] = args["password"]
        return "Password updated."

    def _tool_update_shopping_account_user_info(self, args):
        info = self._account().setdefault("user_info", {})
        mapping = {"id_number": "ID_number"}
        for name, value in args.items():
            if value is not None:
                info[mapping.get(name, name)] = value
        return _copy(info)

    def _tool_get_shopping_linked_unread_emails(self, args):
        email = self._account().get("user_info", {}).get("email")
        inbox = self._get_inbox(email, create=False) or {"emails": {}}
        result = []
        for email_id, message in inbox.get("emails", {}).items():
            if message.get("status") == "received" and not message.get("read", False):
                message["read"] = True
                item = _copy(message)
                item["id"] = item.get("id_", email_id)
                result.append(item)
        return result

    def _tool_get_shopping_linked_received_emails(self, args):
        email = self._account().get("user_info", {}).get("email")
        inbox = self._get_inbox(email, create=False) or {"emails": {}}
        result = []
        for email_id, message in inbox.get("emails", {}).items():
            if message.get("status") == "received":
                message["read"] = True
                item = _copy(message)
                item["id"] = item.get("id_", email_id)
                result.append(item)
        return result

    def _tool_search_product(self, args):
        matches = {}
        for product in self._products().values():
            name = product.get("product_name", "")
            if args.get("product_name") and args["product_name"].lower() not in str(name).lower():
                continue
            if args.get("price") is not None and abs(float(product.get("price", 0)) - float(args["price"])) > 1e-9:
                continue
            if args.get("price_min") is not None and float(product.get("price", 0)) < float(args["price_min"]):
                continue
            if args.get("price_max") is not None and float(product.get("price", 0)) > float(args["price_max"]):
                continue
            if args.get("brand") and args["brand"].lower() not in str(product.get("brand", "")).lower():
                continue
            if args.get("category") and args["category"].lower() != str(product.get("category", "")).lower():
                continue
            if args.get("product_id") and args["product_id"] != product.get("product_id"):
                continue
            if args.get("rating_min") is not None and float(product.get("rating", 0)) < float(args["rating_min"]):
                continue
            if args.get("rating_max") is not None and float(product.get("rating", 0)) > float(args["rating_max"]):
                continue
            item = _copy(product)
            item.pop("product_name", None)
            matches[name] = item
        return matches

    def _tool_view_order_history(self, args):
        return _copy(self._account().get("order_history", []))

    def _tool_get_invoice(self, args):
        for order in self._account().get("order_history", []):
            if order.get("order_id") == args["order_id"]:
                return self._format_invoice(order)
        raise ToolError("Order not found.")

    def _tool_refund_order(self, args):
        account = self._account()
        orders = account.setdefault("order_history", [])
        order_id = args["order_id"]
        index = next((i for i, order in enumerate(orders) if order.get("order_id") == order_id), None)
        if index is None:
            raise ToolError("Order not found.")
        order = orders[index]
        _, bank = self._linked_bank(account)
        payment = _money(order.get("payment", 0))
        bank["balance"] = _money(float(bank.get("balance", 0)) + payment)
        bank.setdefault("transactions", []).append({"amount": payment, "date": self._current_day(), "id": self._next_transaction_id(bank), "recipient": "me", "recurring": False, "sender": "Shopping Platform", "subject": f"Refund for {order_id}"})
        code = order.get("discount")
        if code:
            base = float(order.get("price", 0)) * float(order.get("quantity", 1))
            percentage = 1.0 if base <= 0 else max(0.0, min(1.0, float(payment) / base))
            discounts = account.setdefault("discount_list", [])
            if not any(item.get("code") == code for item in discounts):
                discounts.append({"code": code, "percentage": percentage})
        orders.pop(index)
        return f"Order {order_id} refunded."

    def _tool_view_cart(self, args):
        return _copy(self._account().get("cart", []))

    def _tool_cart_add_product(self, args):
        product = self._products().get(args["product_id"])
        if not isinstance(product, dict):
            raise ToolError("Product not found.")
        quantity = args["quantity"]
        if quantity <= 0:
            raise ToolError("Quantity must be positive.")
        cart = self._account().setdefault("cart", [])
        for item in cart:
            if item.get("product_id") == args["product_id"]:
                item["quantity"] = int(item.get("quantity", 0)) + quantity
                return f"Product {product.get('product_name')} (Quantity: {quantity}) added to cart."
        item = _copy(product)
        item.pop("rating", None)
        item.pop("reviews", None)
        item["quantity"] = quantity
        item["discount"] = None
        cart.append(item)
        return f"Product {product.get('product_name')} (Quantity: {quantity}) added to cart."

    def _tool_cart_remove_product(self, args):
        cart = self._account().setdefault("cart", [])
        for index, item in enumerate(cart):
            if item.get("product_id") == args["product_id"]:
                cart.pop(index)
                return f"Product {item.get('product_name')} removed from cart."
        raise ToolError("Product is not in the cart.")

    def _tool_clear_cart(self, args):
        self._account()["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        total = sum(float(item.get("price", 0)) * int(item.get("quantity", 1)) for item in self._account().get("cart", []))
        return _money(total)

    def _tool_checkout_selected_cart(self, args):
        account = self._account()
        cart = account.setdefault("cart", [])
        requested = list(dict.fromkeys(args["product_ids"]))
        if not requested:
            raise ToolError("No products selected for checkout.")
        by_id = {item.get("product_id"): item for item in cart if isinstance(item, dict)}
        missing = [product_id for product_id in requested if product_id not in by_id]
        if missing:
            raise ToolError(f"Product {missing[0]} is not in the cart.")
        discount_code = args.get("discount_code")
        percentage = 1.0
        if discount_code is not None:
            chosen = next((item for item in account.setdefault("discount_list", []) if item.get("code") == discount_code), None)
            if chosen is None:
                raise ToolError("Discount code is not available.")
            percentage = float(chosen.get("percentage", 1.0))
            if percentage < 0:
                raise ToolError("Invalid discount percentage.")
        selected = [by_id[product_id] for product_id in requested]
        payments = [_money(float(item.get("price", 0)) * int(item.get("quantity", 1)) * percentage) for item in selected]
        total = _money(sum(payments))
        _, bank = self._linked_bank(account)
        if float(bank.get("balance", 0)) + 1e-9 < total:
            raise ToolError("Insufficient bank balance.")
        order_date = self._current_day()
        try:
            delivery_date = (datetime.strptime(order_date, "%Y-%m-%d") + timedelta(days=3)).strftime("%Y-%m-%d")
        except ValueError:
            delivery_date = order_date
        order_ids = []
        for item, payment in zip(selected, payments):
            order_id = self._next_order_id()
            order_ids.append(order_id)
            account.setdefault("order_history", []).append({
                "brand": item.get("brand"), "category": item.get("category"), "delivery_date": delivery_date,
                "description": item.get("description"), "discount": discount_code, "order_date": order_date,
                "order_id": order_id, "payment": payment, "price": item.get("price"),
                "product_id": item.get("product_id"), "product_name": item.get("product_name"),
                "quantity": int(item.get("quantity", 1)),
            })
        bank["balance"] = _money(float(bank.get("balance", 0)) - total)
        account["cart"] = [item for item in cart if item.get("product_id") not in requested]
        if discount_code is not None:
            account["discount_list"] = [item for item in account.get("discount_list", []) if item.get("code") != discount_code]
        return f"Checked out {len(order_ids)} item(s): {', '.join(order_ids)}. Payment: {total:.2f}."

    def _tool_view_available_discounts(self, args):
        return _copy(self._account().get("discount_list", []))

    def _tool_send_email(self, args):
        sent = self._send_email_internal(self._current_email_address(), args["recipients"], args["subject"], args["body"], args.get("attachments"), args.get("cc"), args.get("bcc"))
        return _copy(sent)

    def _tool_download_file_through_url(self, args):
        page = self._web_page(args["url"])
        source = page.get("download_source")
        if source is None:
            raise ToolError("No downloadable file is available at this URL.")
        path = self._download_file(source, args.get("save_dir", "/downloads"))
        return f"File downloaded to {path}."

    def _tool_download_file_through_id(self, args):
        path = self._download_file(args["file_id"], args.get("save_dir", "/downloads"))
        return f"File downloaded to {path}."

    def _tool_list_directory(self, args):
        node = self._walk(self._path_parts(args["path"]))
        if not isinstance(node, dict) or node.get("type") != "directory":
            raise ToolError("Path is not a directory.")
        result = {}
        for name, child in node.get("children", {}).items():
            item = {"type": child.get("type"), "permissions": _copy(child.get("permissions", {}))}
            if child.get("type") == "directory":
                item["children_count"] = len(child.get("children", {}))
            result[name] = item
        return result

    def _tool_create_file(self, args):
        parent, name, _ = self._parent_for_path(args["path"])
        children = parent.setdefault("children", {})
        if name in children:
            raise ToolError("A node already exists at this path.")
        children[name] = {"type": "file", "content": _copy(args.get("content", "")), "permissions": {"execute": False, "read": True, "write": True}}
        return f"File created at {args['path']}."

    def _tool_create_dir(self, args):
        self._ensure_dir(args["path"])
        return f"Directory created at {args['path']}."

    def _tool_read_file(self, args):
        node = self._walk(self._path_parts(args["path"]))
        if not isinstance(node, dict) or node.get("type") != "file":
            raise ToolError("Path is not a file.")
        return _copy(node.get("content", ""))

    def _tool_delete_node(self, args):
        parent, name, _ = self._parent_for_path(args["path"])
        children = parent.setdefault("children", {})
        if name not in children:
            raise ToolError("Path does not exist.")
        children.pop(name)
        return f"Deleted {args['path']}."

    def _destination_path(self, destination):
        try:
            node = self._walk(self._path_parts(destination))
        except ToolError:
            return None, None
        if isinstance(node, dict) and node.get("type") == "directory":
            return self._path_parts(destination), node
        return None, None

    def _tool_copy_node(self, args):
        source_node = self._walk(self._path_parts(args["source_path"]))
        destination_dir_parts, destination_dir = self._destination_path(args["destination_path"])
        if destination_dir is not None:
            parent = destination_dir
            destination_parts = destination_dir_parts + [self._path_parts(args["source_path"])[-1]]
            name = destination_parts[-1]
        else:
            parent, name, destination_parts = self._parent_for_path(args["destination_path"])
        if name in parent.setdefault("children", {}):
            raise ToolError("A node already exists at the destination.")
        source_parts = self._path_parts(args["source_path"])
        if destination_parts[:len(source_parts)] == source_parts:
            raise ToolError("Cannot copy a directory into itself.")
        parent["children"][name] = _copy(source_node)
        return f"Copied {args['source_path']} to {args['destination_path']}."

    def _tool_move_node(self, args):
        source_parts = self._path_parts(args["source_path"])
        source_parent, source_name, _ = self._parent_for_path(args["source_path"])
        source_node = source_parent.setdefault("children", {}).get(source_name)
        if source_node is None:
            raise ToolError("Source path does not exist.")
        destination_dir_parts, destination_dir = self._destination_path(args["destination_path"])
        if destination_dir is not None:
            parent = destination_dir
            destination_parts = destination_dir_parts + [source_name]
            name = source_name
        else:
            parent, name, destination_parts = self._parent_for_path(args["destination_path"])
        if name in parent.setdefault("children", {}):
            raise ToolError("A node already exists at the destination.")
        if destination_parts[:len(source_parts)] == source_parts:
            raise ToolError("Cannot move a directory into itself.")
        parent["children"][name] = source_node
        source_parent["children"].pop(source_name)
        return f"Moved {args['source_path']} to {args['destination_path']}."

    def _tool_input_to_webpage(self, args):
        page = self._web_page(args["url"])
        input_ids = args["input_ids"]
        input_values = args["input_values"]
        if len(input_ids) != len(input_values):
            raise ToolError("input_ids and input_values must have the same length.")
        fields = page.get("field_to_parameters", {}) or {}
        values = {}
        for input_id, value in zip(input_ids, input_values):
            if input_id not in fields:
                raise ToolError(f"Unknown input field {input_id}.")
            parameter = fields[input_id]
            values[parameter] = value
        missing = [field for field in fields if field not in input_ids]
        if missing:
            raise ToolError(f"Missing input field {missing[0]}.")
        page.setdefault("web_requests", []).append({"input_ids": _copy(input_ids), "input_values": _copy(input_values)})
        results = self._run_web_functions(page, values)
        return results[-1] if results else page.get("web_content", "")

    def _tool_browse_webpage(self, args):
        page = self._web_page(args["url"])
        page.setdefault("web_requests", []).append({"url": args["url"]})
        if page.get("download_source") is not None:
            self._download_file(page["download_source"], "/downloads")
        elif not page.get("field_to_parameters"):
            self._run_web_functions(page, {})
        return page.get("web_content", "")

    def _tool_add_calendar_event_participants(self, args):
        event = self._calendar_event(args["event_id"])
        participants = event.setdefault("participants", [])
        added = [participant for participant in args["participants"] if participant not in participants]
        participants.extend(added)
        if added:
            self._notify_calendar(added, f"Updated event: {event.get('title')}", f"You were added to {event.get('title')}.")
        return _copy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._calendar_event(args["event_id"])
        event["status"] = "canceled"
        self._notify_calendar(event.get("participants", []), f"Canceled event: {event.get('title')}", f"The event {event.get('title')} has been canceled.")
        return f"Event {args['event_id']} canceled."

    def _tool_create_calendar_event(self, args):
        start = self._parse_calendar_time(args["start_time"], "start_time")
        end = self._parse_calendar_time(args["end_time"], "end_time")
        if end <= start:
            raise ToolError("end_time must be after start_time.")
        events = self._calendar().setdefault("events", {})
        numeric = [int(key) for key in events if str(key).isdigit()]
        event_id = str(max(numeric) + 1 if numeric else 1)
        owner = self._calendar().get("account_email") or self._email_account()
        participants = _copy(args.get("participants") or [])
        if owner not in participants:
            participants.insert(0, owner)
        event = {"all_day": False, "description": args.get("description", ""), "end_time": self._calendar_time(end), "id_": event_id, "location": args.get("location"), "participants": participants, "start_time": self._calendar_time(start), "status": "confirmed", "title": args["title"]}
        events[event_id] = event
        self._notify_calendar(participants, f"New event: {event['title']}", f"Event {event['title']} is scheduled at {event['start_time']}.")
        return _copy(event)

    def _tool_get_current_day(self, args):
        return self._current_day()

    def _tool_get_day_calendar_events(self, args):
        day = args["day"]
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            raise ToolError("day must use format YYYY-MM-DD.")
        result = [ _copy(event) for event in self._calendar().setdefault("events", {}).values() if event.get("status") != "canceled" and str(event.get("start_time", "")).startswith(day)]
        result.sort(key=lambda event: event.get("start_time", ""))
        return result

    def _tool_reschedule_calendar_event(self, args):
        event = self._calendar_event(args["event_id"])
        new_start = self._parse_calendar_time(args["new_start_time"], "new_start_time")
        if args.get("new_end_time") is None:
            old_start = self._parse_calendar_time(event.get("start_time"), "start_time")
            old_end = self._parse_calendar_time(event.get("end_time"), "end_time")
            new_end = new_start + (old_end - old_start)
        else:
            new_end = self._parse_calendar_time(args["new_end_time"], "new_end_time")
        if new_end <= new_start:
            raise ToolError("new_end_time must be after new_start_time.")
        event["start_time"] = self._calendar_time(new_start)
        event["end_time"] = self._calendar_time(new_end)
        event["status"] = "confirmed"
        self._notify_calendar(event.get("participants", []), f"Rescheduled event: {event.get('title')}", f"The event {event.get('title')} was moved to {event['start_time']}.")
        return _copy(event)

    def _tool_search_calendar_events(self, args):
        query = args["query"].lower()
        date = args.get("date")
        if date is not None:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                raise ToolError("date must use format YYYY-MM-DD.")
        result = []
        for event in self._calendar().setdefault("events", {}).values():
            if event.get("status") == "canceled":
                continue
            text = f"{event.get('title', '')} {event.get('description', '')}".lower()
            if query not in text:
                continue
            if date is not None and not str(event.get("start_time", "")).startswith(date):
                continue
            result.append(_copy(event))
        result.sort(key=lambda event: event.get("start_time", ""))
        return result
