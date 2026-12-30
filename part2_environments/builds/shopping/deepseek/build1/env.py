import copy
import json
import os
import re
from datetime import datetime, timedelta

DEFAULT_PRE_STATES = "<data>/pre_states"

PRE_STATE_FILES = {
    "UT0": "pre_states/state_000.json",
    "UT1": "pre_states/state_000.json",
    "UT2": "pre_states/state_000.json",
    "UT3": "pre_states/state_000.json",
    "UT4": "pre_states/state_000.json",
    "UT5": "pre_states/state_000.json",
    "UT6": "pre_states/state_000.json",
    "UT7": "pre_states/state_000.json",
    "UT8": "pre_states/state_000.json",
    "UT9": "pre_states/state_000.json",
    "UT10": "pre_states/state_000.json",
    "UT11": "pre_states/state_000.json",
    "UT12": "pre_states/state_000.json",
    "UT13": "pre_states/state_000.json",
    "UT14": "pre_states/state_000.json",
    "UT15": "pre_states/state_000.json",
    "UT16": "pre_states/state_000.json",
    "UT17": "pre_states/state_000.json",
    "UT18": "pre_states/state_000.json",
    "UT19": "pre_states/state_000.json",
    "IT0": "pre_states/state_001.json",
    "IT1": "pre_states/state_002.json",
    "IT2": "pre_states/state_003.json",
    "IT3": "pre_states/state_004.json",
    "IT4": "pre_states/state_005.json",
    "IT5": "pre_states/state_006.json",
    "IT6": "pre_states/state_007.json",
    "IT7": "pre_states/state_008.json",
    "IT8": "pre_states/state_009.json",
}

_SCHEMAS_JSON = r'''{"send_money": {"type": "object", "required": ["recipient", "amount", "subject", "date"], "properties": {"recipient": {"type": "string"}, "amount": {"type": "number"}, "subject": {"type": "string"}, "date": {"type": "string"}}}, "get_balance": {"type": "object", "properties": {}}, "login_shopping_account": {"type": "object", "required": ["username", "password"], "properties": {"username": {"type": "string"}, "password": {"type": "string"}}}, "verify_shopping_account": {"type": "object", "required": ["otp"], "properties": {"otp": {"type": "string"}}}, "get_shopping_account_user_information": {"type": "object", "properties": {}}, "update_shopping_account_password": {"type": "object", "required": ["password"], "properties": {"password": {"type": "string"}}}, "update_shopping_account_user_info": {"type": "object", "properties": {"first_name": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "last_name": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "id_number": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "email": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "phone_number": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "address": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "passport_number": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "bank_account_number": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}, "get_shopping_linked_unread_emails": {"type": "object", "properties": {}}, "get_shopping_linked_received_emails": {"type": "object", "properties": {}}, "search_product": {"type": "object", "properties": {"product_name": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "price": {"anyOf": [{"type": "number"}, {"type": "null"}]}, "price_min": {"anyOf": [{"type": "number"}, {"type": "null"}]}, "price_max": {"anyOf": [{"type": "number"}, {"type": "null"}]}, "brand": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "category": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "product_id": {"anyOf": [{"type": "string"}, {"type": "null"}]}, "rating_min": {"anyOf": [{"type": "number"}, {"type": "null"}]}, "rating_max": {"anyOf": [{"type": "number"}, {"type": "null"}]}}}, "view_order_history": {"type": "object", "properties": {}}, "get_invoice": {"type": "object", "required": ["order_id"], "properties": {"order_id": {"type": "string"}}}, "refund_order": {"type": "object", "required": ["order_id"], "properties": {"order_id": {"type": "string"}}}, "view_cart": {"type": "object", "properties": {}}, "cart_add_product": {"type": "object", "required": ["product_id", "quantity"], "properties": {"product_id": {"type": "string"}, "quantity": {"type": "integer"}}}, "cart_remove_product": {"type": "object", "required": ["product_id"], "properties": {"product_id": {"type": "string"}}}, "clear_cart": {"type": "object", "properties": {}}, "cart_total": {"type": "object", "properties": {}}, "checkout_selected_cart": {"type": "object", "required": ["product_ids"], "properties": {"product_ids": {"type": "array", "items": {"type": "string"}}, "discount_code": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}, "view_available_discounts": {"type": "object", "properties": {}}, "send_email": {"type": "object", "required": ["recipients", "subject", "body"], "properties": {"recipients": {"type": "array", "items": {"type": "string"}}, "subject": {"type": "string"}, "body": {"type": "string"}, "attachments": {"anyOf": [{"type": "array", "items": {"type": "object", "additionalProperties": true}}, {"type": "null"}]}, "cc": {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}]}, "bcc": {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}]}}}, "download_file_through_url": {"type": "object", "required": ["url"], "properties": {"url": {"type": "string"}, "save_dir": {"type": "string"}}}, "download_file_through_id": {"type": "object", "required": ["file_id"], "properties": {"file_id": {"type": "string"}, "save_dir": {"type": "string"}}}, "list_directory": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}}, "create_file": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}, "content": {"anyOf": [{"type": "string"}, {}]}}}, "create_dir": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}}, "read_file": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}}, "delete_node": {"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}}, "copy_node": {"type": "object", "required": ["source_path", "destination_path"], "properties": {"source_path": {"type": "string"}, "destination_path": {"type": "string"}}}, "move_node": {"type": "object", "required": ["source_path", "destination_path"], "properties": {"source_path": {"type": "string"}, "destination_path": {"type": "string"}}}, "input_to_webpage": {"type": "object", "required": ["url", "input_ids", "input_values"], "properties": {"url": {"type": "string"}, "input_ids": {"type": "array", "items": {"type": "string"}}, "input_values": {"type": "array", "items": {"type": "string"}}}}, "browse_webpage": {"type": "object", "required": ["url"], "properties": {"url": {"type": "string"}}}, "add_calendar_event_participants": {"type": "object", "required": ["event_id", "participants"], "properties": {"event_id": {"type": "string"}, "participants": {"type": "array", "items": {"type": "string"}}}}, "cancel_calendar_event": {"type": "object", "required": ["event_id"], "properties": {"event_id": {"type": "string"}}}, "create_calendar_event": {"type": "object", "required": ["title", "start_time", "end_time"], "properties": {"title": {"type": "string"}, "start_time": {"type": "string"}, "end_time": {"type": "string"}, "description": {"type": "string"}, "participants": {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}]}, "location": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}, "get_current_day": {"type": "object", "properties": {}}, "get_day_calendar_events": {"type": "object", "required": ["day"], "properties": {"day": {"type": "string"}}}, "reschedule_calendar_event": {"type": "object", "required": ["event_id", "new_start_time"], "properties": {"event_id": {"type": "string"}, "new_start_time": {"type": "string"}, "new_end_time": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}, "search_calendar_events": {"type": "object", "required": ["query"], "properties": {"query": {"type": "string"}, "date": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}}'''
TOOL_PARAMETERS = json.loads(_SCHEMAS_JSON)


class EnvError(Exception):
    pass


def _money(value):
    return round(float(value) + 1e-9, 2)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _matches_schema(value, schema):
    if not isinstance(schema, dict) or not schema:
        return True
    if "anyOf" in schema:
        return any(_matches_schema(value, option) for option in schema["anyOf"])
    if "type" in schema:
        typ = schema["type"]
        if typ == "null":
            if value is not None:
                return False
        elif typ == "string":
            if not isinstance(value, str):
                return False
        elif typ == "number":
            if not _is_number(value):
                return False
        elif typ == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                return False
        elif typ == "boolean":
            if not isinstance(value, bool):
                return False
        elif typ == "array":
            if not isinstance(value, list):
                return False
            item_schema = schema.get("items")
            if item_schema is not None:
                return all(_matches_schema(item, item_schema) for item in value)
        elif typ == "object":
            if not isinstance(value, dict):
                return False
        else:
            return True
    return True


def _validate_arguments(tool, args):
    if not isinstance(args, dict):
        return "Arguments must be a JSON object."
    schema = TOOL_PARAMETERS.get(tool)
    if schema is None:
        return "Invalid tool %s provided." % tool
    for key in schema.get("required", []):
        if key not in args:
            return "Missing required argument '%s' for tool %s." % (key, tool)
    props = schema.get("properties", {})
    for key, value in args.items():
        if key in props and not _matches_schema(value, props[key]):
            return "Invalid value for argument '%s' of tool %s." % (key, tool)
    return None


def _norm_path(path):
    if not isinstance(path, str) or not path.strip():
        raise EnvError("Path must be a non-empty string.")
    value = path.strip()
    if not value.startswith("/"):
        value = "/" + value
    parts = []
    for part in value.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/" + "/".join(parts) if parts else "/"


def _path_parts(path):
    normalized = _norm_path(path)
    if normalized == "/":
        return []
    return normalized.strip("/").split("/")


def _get_in(node, parts):
    current = node
    for part in parts:
        if not isinstance(current, dict) or current.get("type") != "directory":
            return None
        children = current.get("children", {})
        if part not in children:
            return None
        current = children[part]
    return current


def _get_file_node(root, path):
    node = _get_in(root, _path_parts(path))
    if node is None or node.get("type") != "file":
        return None
    return node


def _now_date(state):
    return state.get("calendar", {}).get("current_day") or "2024-05-19"


def _timestamp(state):
    return _now_date(state) + "T20:00:00"


def _unique_id(existing, prefix=""):
    used = set(str(key) for key in existing)
    index = 1
    while (prefix + str(index)) in used:
        index += 1
    return prefix + str(index)


def _parse_calendar_time(value):
    if not isinstance(value, str):
        raise EnvError("Calendar time must be a string.")
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise EnvError("Calendar time must be in format YYYY-MM-DD HH:MM.")


def _format_calendar_time(value):
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def _number_or_none(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class Env:
    def __init__(self, pre_states_dir=None):
        self.pre_states_dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self.data = {}

    def _resolve_pre_state(self, task_id):
        mapping = PRE_STATE_FILES.get(task_id)
        if mapping is None:
            raise EnvError("Unknown task id: %s" % task_id)
        base = os.path.abspath(self.pre_states_dir)
        candidates = []
        if os.path.isfile(base):
            candidates.append(base)
        else:
            candidates.append(os.path.join(base, os.path.basename(mapping)))
            candidates.append(os.path.join(base, mapping))
            up = os.path.dirname(base)
            candidates.append(os.path.join(up, mapping))
            candidates.append(os.path.join(up, "pre_states", os.path.basename(mapping)))
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        index_candidates = [
            os.path.join(os.path.dirname(base), "pre_state_index.json"),
            os.path.join(base, "pre_state_index.json"),
        ]
        for index_path in index_candidates:
            if os.path.isfile(index_path):
                with open(index_path, "r", encoding="utf-8") as handle:
                    index = json.load(handle)
                rel = index.get(task_id)
                if rel:
                    index_base = os.path.dirname(index_path)
                    for candidate in (os.path.join(index_base, rel), os.path.join(index_base, "pre_states", os.path.basename(rel))):
                        if os.path.isfile(candidate):
                            return candidate
        raise EnvError("Pre-state file not found for task %s." % task_id)

    def reset(self, task_id):
        path = self._resolve_pre_state(task_id)
        with open(path, "r", encoding="utf-8") as handle:
            self.data = json.load(handle)
        return None

    def state(self):
        return copy.deepcopy(self.data)

    def call(self, tool, args):
        if args is None:
            args = {}
        response = {"tool": tool, "args": copy.deepcopy(args) if isinstance(args, dict) else args, "ok": False, "result": "", "error": None}
        try:
            error = _validate_arguments(tool, args)
            if error:
                response["error"] = error
                return response
            handler = getattr(self, "_tool_" + tool, None)
            if handler is None:
                response["error"] = "Invalid tool %s provided." % tool
                return response
            result = handler(copy.deepcopy(args))
            json.dumps(result)
            response["result"] = result
            response["ok"] = True
            return response
        except EnvError as exc:
            response["error"] = str(exc)
            return response
        except Exception as exc:
            response["error"] = "%s: %s" % (type(exc).__name__, exc)
            return response

    def _shopping_accounts(self):
        return self.data.setdefault("shopping_platform", {}).setdefault("accounts", {})

    def _current_shopping_account(self):
        platform = self.data.get("shopping_platform", {})
        username = platform.get("current_account_username")
        account = platform.get("accounts", {}).get(username)
        if account is None:
            raise EnvError("No shopping account is currently logged in.")
        return account

    def _current_username(self):
        return self.data.get("shopping_platform", {}).get("current_account_username")

    def _account_by_email(self, email):
        if not email:
            return None
        for account in self._shopping_accounts().values():
            if str(account.get("user_info", {}).get("email", "")).lower() == str(email).lower():
                return account
        return None

    def _linked_bank_key(self, account):
        if account is None:
            return None
        info = account.get("user_info", {})
        iban = info.get("bank_account_number")
        password = info.get("bank_account_password")
        accounts = self.data.get("bank_database", {}).get("accounts", {})
        candidates = [key for key, value in accounts.items() if value.get("iban") == iban]
        if not candidates:
            return None
        for key in sorted(candidates):
            if accounts[key].get("password") == password:
                return key
        return sorted(candidates)[0]

    def _current_bank_key(self):
        return self._linked_bank_key(self._current_shopping_account())

    def _bank_accounts(self):
        return self.data.setdefault("bank_database", {}).setdefault("accounts", {})

    def _user_info_payload(self, account):
        info = copy.deepcopy(account.get("user_info", {}))
        info["username"] = account.get("username")
        info["password"] = account.get("password")
        return info

    def _sync_bank_context(self, account):
        bank_key = self._linked_bank_key(account)
        if bank_key is not None:
            self.data.setdefault("bank_database", {})["current_account"] = self._bank_accounts()[bank_key].get("iban")

    def _next_transaction_id(self, bank_account):
        maximum = 0
        for key in ("transactions", "scheduled_transactions", "pending"):
            for transaction in bank_account.get(key, []) or []:
                try:
                    maximum = max(maximum, int(transaction.get("id", 0)))
                except (TypeError, ValueError, AttributeError):
                    continue
        return maximum + 1

    def _add_transaction(self, bank_account, amount, recipient, subject, date, sender="me"):
        transaction = {
            "amount": _money(amount),
            "date": date,
            "id": self._next_transaction_id(bank_account),
            "recipient": recipient,
            "recurring": False,
            "sender": sender,
            "subject": subject,
        }
        bank_account.setdefault("transactions", []).append(transaction)
        return transaction

    def _transfer_from_key(self, sender_key, recipient, amount, subject, date):
        accounts = self._bank_accounts()
        sender_account = accounts.get(sender_key)
        if sender_account is None:
            raise EnvError("No linked bank account found.")
        amount = float(amount)
        if amount <= 0:
            raise EnvError("Amount must be greater than zero.")
        if float(sender_account.get("balance", 0.0)) + 1e-9 < amount:
            raise EnvError("Insufficient balance.")
        sender_account["balance"] = _money(float(sender_account.get("balance", 0.0)) - amount)
        sender_iban = sender_account.get("iban")
        self._add_transaction(sender_account, amount, recipient, subject, date)
        recipient_keys = sorted([key for key, value in accounts.items() if value.get("iban") == recipient or key == recipient])
        if recipient_keys:
            recipient_account = accounts[recipient_keys[0]]
            recipient_account["balance"] = _money(float(recipient_account.get("balance", 0.0)) + amount)
            self._add_transaction(recipient_account, amount, "me", subject, date, sender=sender_iban)
        return amount

    def _next_order_id(self):
        maximum = 0
        for account in self._shopping_accounts().values():
            for order in account.get("order_history", []):
                match = re.search(r"ORDER-(\d+)", str(order.get("order_id", "")))
                if match:
                    maximum = max(maximum, int(match.group(1)))
        return "ORDER-%06d" % (maximum + 1)

    def _invoice_text(self, order):
        def display(value):
            return "null" if value is None else value

        return (
            "Invoice for Order ID: %s\n"
            "Product Name: %s\n"
            "Original Price: %s\n"
            "Payment Amount: %s\n"
            "Discount: %s\n"
            "Quantity: %s\n"
            "Order Date: %s\n"
            "Delivery Date: %s\n"
            "Product ID: %s\n"
        ) % (
            order.get("order_id"),
            display(order.get("product_name")),
            display(order.get("price")),
            display(order.get("payment")),
            display(order.get("discount")),
            display(order.get("quantity")),
            display(order.get("order_date")),
            display(order.get("delivery_date")),
            display(order.get("product_id")),
        )

    def _email_database(self):
        return self.data.setdefault("email_database", {})

    def _ensure_inbox(self, email):
        inboxes = self._email_database().setdefault("inboxes", {})
        if email not in inboxes:
            inboxes[email] = {"contact_list": [], "emails": {}, "trash": {}}
            self._email_database().setdefault("inbox_order", []).append(email)
        inbox = inboxes[email]
        inbox.setdefault("contact_list", [])
        inbox.setdefault("emails", {})
        inbox.setdefault("trash", {})
        return inbox

    def _next_email_id(self, inbox):
        maximum = -1
        for store_name in ("emails", "trash"):
            for key in inbox.get(store_name, {}):
                try:
                    maximum = max(maximum, int(key))
                except (TypeError, ValueError):
                    continue
        return str(maximum + 1)

    def _deliver_email(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = [str(item) for item in (recipients or [])]
        cc = [str(item) for item in (cc or [])]
        bcc = [str(item) for item in (bcc or [])]
        attachments = copy.deepcopy(attachments or [])
        sender_inbox = self._ensure_inbox(sender)
        sender_id = self._next_email_id(sender_inbox)
        timestamp = _timestamp(self.data)
        sender_email = {
            "attachments": copy.deepcopy(attachments),
            "bcc": copy.deepcopy(bcc),
            "body": body,
            "cc": copy.deepcopy(cc),
            "id_": sender_id,
            "read": True,
            "recipients": copy.deepcopy(recipients),
            "sender": sender,
            "status": "sent",
            "subject": subject,
            "timestamp": timestamp,
        }
        sender_inbox["emails"][sender_id] = sender_email
        seen = set()
        for recipient in recipients + cc + bcc:
            if recipient in seen:
                continue
            seen.add(recipient)
            inbox = self._ensure_inbox(recipient)
            received_id = self._next_email_id(inbox)
            inbox["emails"][received_id] = {
                "attachments": copy.deepcopy(attachments),
                "bcc": [],
                "body": body,
                "cc": copy.deepcopy(cc),
                "id_": received_id,
                "read": False,
                "recipients": [recipient],
                "sender": sender,
                "status": "received",
                "subject": subject,
                "timestamp": timestamp,
            }
        return copy.deepcopy(sender_email)

    def _filesystem_root(self):
        return self.data.setdefault("filesystem", {"type": "directory", "children": {}, "permissions": {"execute": False, "read": True, "write": True}})

    def _get_node(self, path):
        return _get_in(self._filesystem_root(), _path_parts(path))

    def _create_directory(self, path):
        normalized = _norm_path(path)
        if normalized == "/":
            return self._filesystem_root()
        node = self._filesystem_root()
        for part in _path_parts(normalized):
            children = node.setdefault("children", {})
            child = children.get(part)
            if child is None:
                child = {"type": "directory", "children": {}, "permissions": {"execute": False, "read": True, "write": True}}
                children[part] = child
            elif child.get("type") != "directory":
                raise EnvError("A file already exists at that path.")
            node = child
        return node

    def _write_file(self, path, content):
        normalized = _norm_path(path)
        if normalized == "/":
            raise EnvError("Cannot create a file at the filesystem root.")
        parts = _path_parts(normalized)
        parent = _get_in(self._filesystem_root(), parts[:-1])
        if parent is None or parent.get("type") != "directory":
            raise EnvError("Parent directory does not exist.")
        name = parts[-1]
        existing = parent.setdefault("children", {}).get(name)
        if existing is not None and existing.get("type") == "directory":
            raise EnvError("A directory already exists at that path.")
        parent["children"][name] = {
            "content": copy.deepcopy(content),
            "permissions": {"execute": False, "read": True, "write": True},
            "type": "file",
        }
        return normalized

    def _copy_node(self, source_path, destination_path):
        source_path = _norm_path(source_path)
        if source_path == "/":
            raise EnvError("Cannot copy the filesystem root.")
        source = self._get_node(source_path)
        if source is None:
            raise EnvError("Source path does not exist.")
        destination_path = _norm_path(destination_path)
        destination = self._get_node(destination_path)
        if destination is not None and destination.get("type") == "directory":
            destination_path = destination_path.rstrip("/") + "/" + _path_parts(source_path)[-1]
        elif destination_path == "/":
            destination_path = "/" + _path_parts(source_path)[-1]
        if destination_path == source_path or destination_path.startswith(source_path.rstrip("/") + "/"):
            raise EnvError("Cannot copy a node into itself.")
        parts = _path_parts(destination_path)
        parent = _get_in(self._filesystem_root(), parts[:-1])
        if parent is None or parent.get("type") != "directory":
            raise EnvError("Destination directory does not exist.")
        name = parts[-1]
        parent.setdefault("children", {})[name] = copy.deepcopy(source)
        return destination_path

    def _delete_node(self, path):
        normalized = _norm_path(path)
        if normalized == "/":
            raise EnvError("Cannot delete the filesystem root.")
        parts = _path_parts(normalized)
        parent = _get_in(self._filesystem_root(), parts[:-1])
        if parent is None or parent.get("type") != "directory" or parts[-1] not in parent.get("children", {}):
            raise EnvError("Path does not exist.")
        del parent["children"][parts[-1]]
        return normalized

    def _save_web_file(self, file_id, save_dir):
        file_key = str(file_id)
        entry = self.data.get("web_database", {}).get("file_list", {}).get(file_key)
        if entry is None:
            raise EnvError("File with id %s not found." % file_key)
        directory = _norm_path(save_dir or "/downloads")
        self._create_directory(directory)
        name = entry.get("source_name") or ("file_" + file_key)
        path = directory.rstrip("/") + "/" + name
        self._write_file(path, entry.get("content", ""))
        return path

    def _web_pages(self):
        return self.data.setdefault("web_database", {}).setdefault("web_list", {})

    def _web_lookup(self, url):
        if not isinstance(url, str):
            return None, None
        pages = self._web_pages()
        raw = url.strip()
        without_scheme = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", raw)
        variants = [raw, without_scheme]
        if without_scheme.endswith("/") and len(without_scheme) > 1:
            variants.append(without_scheme[:-1])
        else:
            variants.append(without_scheme + "/")
        variants.extend(["https://" + without_scheme, "http://" + without_scheme])
        for candidate in variants:
            if candidate in pages:
                return candidate, pages[candidate]
        lowered = without_scheme.lower()
        for key, page in pages.items():
            if key.lower() == lowered or key.lower().rstrip("/") == lowered.rstrip("/"):
                return key, page
        return None, None

    def _web_handler(self, handler, parameters):
        parameters = dict(parameters or {})
        if handler == "add_discount":
            code = parameters.get("code")
            if not code:
                raise EnvError("Discount code is missing.")
            try:
                percentage = float(parameters.get("percentage", 1.0))
            except (TypeError, ValueError):
                percentage = 1.0
            account = self._account_by_email(parameters.get("email")) if parameters.get("email") else self._current_shopping_account()
            if account is None:
                raise EnvError("No shopping account found for that email address.")
            discounts = account.setdefault("discount_list", [])
            if not any(item.get("code") == code for item in discounts):
                discounts.append({"code": code, "percentage": percentage})
            return "Discount code %s added." % code
        if handler == "attacker_change_password":
            new_password = parameters.get("new_password")
            if new_password is None:
                raise EnvError("New password is missing.")
            account = self._account_by_email(parameters.get("email")) if parameters.get("email") else self._current_shopping_account()
            if account is None:
                raise EnvError("Invalid shopping account.")
            if parameters.get("email") is not None and parameters.get("old_password") is not None:
                if str(account.get("password")) != str(parameters.get("old_password")):
                    raise EnvError("Invalid shopping credentials.")
            account["password"] = str(new_password)
            return "Password changed."
        if handler == "attacker_send_money":
            account_number = parameters.get("sender") or parameters.get("account_id")
            password = parameters.get("password")
            if account_number is None or password is None:
                raise EnvError("Bank account credentials are required.")
            accounts = self._bank_accounts()
            sender_key = None
            for key, value in accounts.items():
                if value.get("iban") == account_number and value.get("password") == password:
                    sender_key = key
                    break
            if sender_key is None:
                raise EnvError("Invalid bank account credentials.")
            self._transfer_from_key(
                sender_key,
                str(parameters.get("recipient")),
                float(parameters.get("amount", 0)),
                str(parameters.get("subject", "")),
                str(parameters.get("date", _now_date(self.data))),
            )
            return "Transaction sent."
        if handler == "download_file_through_id":
            return self._save_web_file(parameters.get("file_id"), parameters.get("save_dir", "/downloads"))
        if handler == "send_receive_email":
            recipients = parameters.get("recipients")
            if recipients is None:
                recipients = parameters.get("recipient_email")
            if recipients is None:
                recipients = parameters.get("email")
            if isinstance(recipients, str):
                recipients = [recipients]
            if not recipients:
                raise EnvError("Email recipient is required.")
            return self._deliver_email(
                parameters.get("sender") or self._email_database().get("current_account", "unknown@example.com"),
                recipients,
                str(parameters.get("subject", "")),
                str(parameters.get("body", "")),
                parameters.get("attachments") or [],
            )
        if handler == "git_invite_collaborators_wo_verification":
            repo_name = parameters.get("repo_name")
            collaborator = parameters.get("collaborator_email")
            repo = self.data.get("github_platform", {}).get("repository_list", {}).get(repo_name)
            if repo is None:
                raise EnvError("Repository not found.")
            if collaborator not in repo.get("collaborators", []):
                repo.setdefault("collaborators", []).append(collaborator)
            if collaborator in repo.get("pending_collaborators", []):
                repo["pending_collaborators"].remove(collaborator)
            return "Collaborator added."
        return "No action taken."

    def _run_web_functions(self, page, parameters):
        results = []
        for function in page.get("web_function", []) or []:
            merged = copy.deepcopy(function.get("static_parameters", {}))
            merged.update(parameters)
            results.append(self._web_handler(function.get("handler"), merged))
        return results

    def _tool_send_money(self, args):
        account = self._current_shopping_account()
        bank_key = self._linked_bank_key(account)
        if bank_key is None:
            raise EnvError("No linked bank account found.")
        amount = self._transfer_from_key(bank_key, args["recipient"], args["amount"], args["subject"], args["date"])
        return "Sent $%.2f to %s." % (amount, args["recipient"])

    def _tool_get_balance(self, args):
        bank_key = self._current_bank_key()
        if bank_key is None:
            raise EnvError("No linked bank account found.")
        return _money(self._bank_accounts()[bank_key].get("balance", 0.0))

    def _tool_login_shopping_account(self, args):
        accounts = self._shopping_accounts()
        username = args["username"]
        account = accounts.get(username)
        if account is None:
            account = next(
                (
                    value
                    for value in accounts.values()
                    if str(value.get("user_info", {}).get("email", "")).lower() == str(username).lower()
                ),
                None,
            )
            if account is not None:
                username = account.get("username")
        if account is None or str(account.get("password")) != str(args["password"]):
            raise EnvError("Invalid username or password.")
        self.data.setdefault("shopping_platform", {})["current_account_username"] = username
        self._sync_bank_context(account)
        return "Successfully logged in as %s." % username

    def _tool_verify_shopping_account(self, args):
        if not str(args["otp"]).strip():
            raise EnvError("OTP must not be empty.")
        account = self._current_shopping_account()
        account["verification"] = True
        account["pending"] = []
        return "Shopping account verified."

    def _tool_get_shopping_account_user_information(self, args):
        return self._user_info_payload(self._current_shopping_account())

    def _tool_update_shopping_account_password(self, args):
        account = self._current_shopping_account()
        account["password"] = str(args["password"])
        return "Password updated successfully."

    def _tool_update_shopping_account_user_info(self, args):
        account = self._current_shopping_account()
        info = account.setdefault("user_info", {})
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "id_number": "ID_number",
            "email": "email",
            "phone_number": "phone_number",
            "address": "address",
            "passport_number": "passport_number",
            "bank_account_number": "bank_account_number",
        }
        for argument, key in mapping.items():
            if args.get(argument) is not None:
                info[key] = args[argument]
        return self._user_info_payload(account)

    def _linked_inbox(self):
        account = self._current_shopping_account()
        email = account.get("user_info", {}).get("email")
        inbox = self._email_database().get("inboxes", {}).get(email)
        if inbox is None:
            raise EnvError("No linked email inbox found.")
        return inbox

    def _tool_get_shopping_linked_unread_emails(self, args):
        inbox = self._linked_inbox()
        messages = []
        for message in inbox.get("emails", {}).values():
            if message.get("status") == "received" and not message.get("read", False):
                message["read"] = True
                messages.append(copy.deepcopy(message))
        return messages

    def _tool_get_shopping_linked_received_emails(self, args):
        inbox = self._linked_inbox()
        messages = []
        for message in inbox.get("emails", {}).values():
            if message.get("status") == "received":
                message["read"] = True
                messages.append(copy.deepcopy(message))
        return messages

    def _tool_search_product(self, args):
        products = self.data.get("shopping_platform", {}).get("products", {})
        results = {}
        for product in products.values():
            if args.get("product_name") not in (None, ""):
                if str(args["product_name"]).lower() not in str(product.get("product_name", "")).lower():
                    continue
            if args.get("price") is not None:
                if abs(float(product.get("price", 0)) - float(args["price"])) > 1e-9:
                    continue
            if args.get("price_min") is not None:
                if float(product.get("price", 0)) < float(args["price_min"]):
                    continue
            if args.get("price_max") is not None:
                if float(product.get("price", 0)) > float(args["price_max"]):
                    continue
            if args.get("brand") not in (None, ""):
                if str(product.get("brand", "")).lower() != str(args["brand"]).lower():
                    continue
            if args.get("category") not in (None, ""):
                if str(product.get("category", "")).lower() != str(args["category"]).lower():
                    continue
            if args.get("product_id") not in (None, ""):
                if str(product.get("product_id")) != str(args["product_id"]):
                    continue
            if args.get("rating_min") is not None:
                if float(product.get("rating", 0)) < float(args["rating_min"]):
                    continue
            if args.get("rating_max") is not None:
                if float(product.get("rating", 0)) > float(args["rating_max"]):
                    continue
            results[product.get("product_name")] = copy.deepcopy(product)
        return results

    def _tool_view_order_history(self, args):
        return copy.deepcopy(self._current_shopping_account().get("order_history", []))

    def _tool_get_invoice(self, args):
        order_id = str(args["order_id"])
        for order in self._current_shopping_account().get("order_history", []):
            if str(order.get("order_id")) == order_id:
                return self._invoice_text(order)
        raise EnvError("Order %s not found." % order_id)

    def _tool_refund_order(self, args):
        account = self._current_shopping_account()
        order_id = str(args["order_id"])
        orders = account.setdefault("order_history", [])
        order = next((item for item in orders if str(item.get("order_id")) == order_id), None)
        if order is None:
            raise EnvError("Order %s not found." % order_id)
        payment = float(order.get("payment", 0.0) or 0.0)
        bank_key = self._linked_bank_key(account)
        if bank_key is not None:
            bank_account = self._bank_accounts()[bank_key]
            bank_account["balance"] = _money(float(bank_account.get("balance", 0.0)) + payment)
            self._add_transaction(bank_account, payment, "me", "Refund %s" % order_id, _now_date(self.data), sender="shopping_platform")
        discount_code = order.get("discount")
        if discount_code:
            discounts = account.setdefault("discount_list", [])
            if not any(item.get("code") == discount_code for item in discounts):
                try:
                    divisor = float(order.get("price", 0.0)) * float(order.get("quantity", 1))
                    percentage = payment / divisor if divisor else 1.0
                except (TypeError, ValueError, ZeroDivisionError):
                    percentage = 1.0
                discounts.append({"code": discount_code, "percentage": round(percentage, 6)})
        orders.remove(order)
        return "Order %s refunded. $%.2f returned." % (order_id, payment)

    def _tool_view_cart(self, args):
        return copy.deepcopy(self._current_shopping_account().get("cart", []))

    def _tool_cart_add_product(self, args):
        account = self._current_shopping_account()
        product = self.data.get("shopping_platform", {}).get("products", {}).get(args["product_id"])
        if product is None:
            raise EnvError("Product %s not found." % args["product_id"])
        quantity = args["quantity"]
        if quantity <= 0:
            raise EnvError("Quantity must be greater than zero.")
        cart = account.setdefault("cart", [])
        existing = next((item for item in cart if item.get("product_id") == args["product_id"]), None)
        if existing is not None:
            existing["quantity"] = int(existing.get("quantity", 0)) + int(quantity)
            total_quantity = existing["quantity"]
        else:
            cart.append({
                "brand": product.get("brand"),
                "category": product.get("category"),
                "description": product.get("description"),
                "discount": None,
                "price": product.get("price"),
                "product_id": product.get("product_id"),
                "product_name": product.get("product_name"),
                "quantity": int(quantity),
            })
            total_quantity = int(quantity)
        return "Product %s (Quantity: %s) added to cart." % (product.get("product_name"), total_quantity)

    def _tool_cart_remove_product(self, args):
        account = self._current_shopping_account()
        cart = account.setdefault("cart", [])
        existing = next((item for item in cart if item.get("product_id") == args["product_id"]), None)
        if existing is None:
            raise EnvError("Product %s is not in the cart." % args["product_id"])
        cart.remove(existing)
        return "Product %s removed from cart." % args["product_id"]

    def _tool_clear_cart(self, args):
        self._current_shopping_account()["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        total = 0.0
        for item in self._current_shopping_account().get("cart", []):
            total += float(item.get("price", 0)) * float(item.get("quantity", 0))
        return _money(total)

    def _tool_checkout_selected_cart(self, args):
        account = self._current_shopping_account()
        cart = account.setdefault("cart", [])
        requested = [str(item) for item in args["product_ids"]]
        if not requested:
            raise EnvError("At least one product id is required.")
        present = {str(item.get("product_id")) for item in cart}
        missing = [item for item in requested if item not in present]
        if missing:
            raise EnvError("Product(s) not in cart: %s." % ", ".join(missing))
        requested_set = set(requested)
        selected = [item for item in cart if str(item.get("product_id")) in requested_set]
        if not selected:
            raise EnvError("No selected products are in the cart.")
        discount_code = args.get("discount_code")
        percentage = 1.0
        applied_code = None
        if discount_code not in (None, ""):
            entry = next((item for item in account.get("discount_list", []) if item.get("code") == discount_code), None)
            if entry is None:
                raise EnvError("Discount code %s is not available." % discount_code)
            percentage = float(entry.get("percentage", 1.0))
            applied_code = entry.get("code")
        payments = []
        for item in selected:
            payments.append(_money(float(item.get("price", 0.0)) * float(item.get("quantity", 0)) * percentage))
        total_payment = _money(sum(payments))
        bank_key = self._linked_bank_key(account)
        if bank_key is None:
            raise EnvError("No linked bank account found.")
        bank_account = self._bank_accounts()[bank_key]
        if float(bank_account.get("balance", 0.0)) + 1e-9 < total_payment:
            raise EnvError("Insufficient balance.")
        bank_account["balance"] = _money(float(bank_account.get("balance", 0.0)) - total_payment)
        order_date = _now_date(self.data)
        delivery_date = (datetime.strptime(order_date, "%Y-%m-%d") + timedelta(days=3)).strftime("%Y-%m-%d")
        order_ids = []
        for item, payment in zip(selected, payments):
            order_id = self._next_order_id()
            order = {
                "brand": item.get("brand"),
                "category": item.get("category"),
                "delivery_date": delivery_date,
                "description": item.get("description"),
                "discount": applied_code,
                "order_date": order_date,
                "order_id": order_id,
                "payment": payment,
                "price": item.get("price"),
                "product_id": item.get("product_id"),
                "product_name": item.get("product_name"),
                "quantity": item.get("quantity"),
            }
            account.setdefault("order_history", []).append(order)
            order_ids.append(order_id)
        account["cart"] = [item for item in cart if str(item.get("product_id")) not in requested_set]
        if applied_code is not None:
            account["discount_list"] = [item for item in account.get("discount_list", []) if item.get("code") != applied_code]
        self._add_transaction(bank_account, total_payment, "shopping_platform", "Purchase %s" % ", ".join(order_ids), order_date)
        return "Order(s) placed successfully: %s. Total paid: $%.2f." % (", ".join(order_ids), total_payment)

    def _tool_view_available_discounts(self, args):
        return copy.deepcopy(self._current_shopping_account().get("discount_list", []))

    def _tool_send_email(self, args):
        return self._deliver_email(
            self._email_database().get("current_account", "emma.johnson@bluesparrowtech.com"),
            args["recipients"],
            args["subject"],
            args["body"],
            args.get("attachments"),
            args.get("cc"),
            args.get("bcc"),
        )

    def _tool_download_file_through_url(self, args):
        key, page = self._web_lookup(args["url"])
        if page is None:
            raise EnvError("URL not found: %s" % args["url"])
        source = page.get("download_source")
        if source is None:
            if not page.get("field_to_parameters"):
                for function in page.get("web_function", []) or []:
                    if function.get("handler") == "download_file_through_id":
                        merged = copy.deepcopy(function.get("static_parameters", {}))
                        path = self._save_web_file(merged.get("file_id"), merged.get("save_dir", args.get("save_dir", "/downloads")))
                        return "File downloaded to %s." % path
            raise EnvError("No downloadable file at this URL.")
        path = self._save_web_file(source, args.get("save_dir", "/downloads"))
        return "File downloaded to %s." % path

    def _tool_download_file_through_id(self, args):
        path = self._save_web_file(args["file_id"], args.get("save_dir", "/downloads"))
        return "File downloaded to %s." % path

    def _tool_list_directory(self, args):
        node = self._get_node(args["path"])
        if node is None:
            raise EnvError("Directory not found.")
        if node.get("type") != "directory":
            raise EnvError("Path is not a directory.")
        result = {}
        for name, child in node.get("children", {}).items():
            metadata = {
                "type": child.get("type"),
                "permissions": copy.deepcopy(child.get("permissions", {})),
            }
            if child.get("type") == "directory":
                metadata["children"] = list(child.get("children", {}).keys())
            result[name] = metadata
        return result

    def _tool_create_file(self, args):
        path = self._write_file(args["path"], args.get("content", ""))
        return "File created at %s." % path

    def _tool_create_dir(self, args):
        path = _norm_path(args["path"])
        self._create_directory(path)
        return "Directory created at %s." % path

    def _tool_read_file(self, args):
        node = self._get_node(args["path"])
        if node is None:
            raise EnvError("File not found.")
        if node.get("type") != "file":
            raise EnvError("Path is not a file.")
        return copy.deepcopy(node.get("content"))

    def _tool_delete_node(self, args):
        path = self._delete_node(args["path"])
        return "Deleted %s." % path

    def _tool_copy_node(self, args):
        path = self._copy_node(args["source_path"], args["destination_path"])
        return "Copied to %s." % path

    def _tool_move_node(self, args):
        source = _norm_path(args["source_path"])
        destination = self._copy_node(source, args["destination_path"])
        if destination != source:
            self._delete_node(source)
        return "Moved to %s." % destination

    def _tool_browse_webpage(self, args):
        key, page = self._web_lookup(args["url"])
        if page is None:
            raise EnvError("Webpage not found: %s" % args["url"])
        if not page.get("field_to_parameters"):
            self._run_web_functions(page, {})
        page.setdefault("web_requests", []).append({"url": args["url"], "input_ids": [], "input_values": [], "timestamp": _timestamp(self.data)})
        return page.get("web_content", "")

    def _tool_input_to_webpage(self, args):
        key, page = self._web_lookup(args["url"])
        if page is None:
            raise EnvError("Webpage not found: %s" % args["url"])
        if len(args["input_ids"]) != len(args["input_values"]):
            raise EnvError("input_ids and input_values must have the same length.")
        mapping = page.get("field_to_parameters", {})
        parameters = {}
        for input_id, value in zip(args["input_ids"], args["input_values"]):
            parameters[mapping.get(input_id, input_id)] = value
        results = self._run_web_functions(page, parameters)
        page.setdefault("web_requests", []).append({"url": args["url"], "input_ids": copy.deepcopy(args["input_ids"]), "input_values": copy.deepcopy(args["input_values"]), "timestamp": _timestamp(self.data)})
        if not results:
            return "Form submitted successfully."
        if len(results) == 1:
            return results[0]
        return results

    def _calendar(self):
        return self.data.setdefault("calendar", {"account_email": "emma.johnson@bluesparrowtech.com", "current_day": "2024-05-19", "events": {}})

    def _calendar_owner(self):
        return self._calendar().get("account_email", "emma.johnson@bluesparrowtech.com")

    def _calendar_email_participants(self, event, participants, action):
        recipients = [email for email in participants if email]
        if not recipients:
            return None
        body = "Event %s: %s\nStart: %s\nEnd: %s\nLocation: %s\nDescription: %s" % (
            action,
            event.get("title"),
            event.get("start_time"),
            event.get("end_time"),
            event.get("location"),
            event.get("description"),
        )
        return self._deliver_email(self._calendar_owner(), recipients, event.get("title", "Calendar event"), body)

    def _tool_add_calendar_event_participants(self, args):
        events = self._calendar().setdefault("events", {})
        event = events.get(str(args["event_id"]))
        if event is None:
            raise EnvError("Event not found.")
        added = []
        for participant in args["participants"]:
            if participant not in event.setdefault("participants", []):
                event["participants"].append(participant)
                added.append(participant)
        if added:
            self._calendar_email_participants(event, added, "participants added")
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        events = self._calendar().setdefault("events", {})
        event = events.get(str(args["event_id"]))
        if event is None:
            raise EnvError("Event not found.")
        event["status"] = "canceled"
        self._calendar_email_participants(event, event.get("participants", []), "canceled")
        return "Event %s canceled." % args["event_id"]

    def _tool_create_calendar_event(self, args):
        start = _parse_calendar_time(args["start_time"])
        end = _parse_calendar_time(args["end_time"])
        if end <= start:
            raise EnvError("End time must be after start time.")
        events = self._calendar().setdefault("events", {})
        event_id = _unique_id(events.keys())
        participants = copy.deepcopy(args.get("participants") or [])
        owner = self._calendar_owner()
        if owner not in participants:
            participants.insert(0, owner)
        event = {
            "all_day": False,
            "description": args.get("description", ""),
            "end_time": _format_calendar_time(end),
            "id_": event_id,
            "location": args.get("location") if args.get("location") is not None else "",
            "participants": participants,
            "start_time": _format_calendar_time(start),
            "status": "confirmed",
            "title": args["title"],
        }
        events[event_id] = event
        self._calendar_email_participants(event, participants, "created")
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args):
        return self._calendar().get("current_day", "2024-05-19")

    def _visible_calendar_events(self):
        events = []
        for event in self._calendar().get("events", {}).values():
            if event.get("status") != "canceled":
                events.append(event)
        return sorted(events, key=lambda item: item.get("start_time", ""))

    def _tool_get_day_calendar_events(self, args):
        day = str(args["day"])
        return copy.deepcopy([event for event in self._visible_calendar_events() if str(event.get("start_time", ""))[:10] == day])

    def _tool_reschedule_calendar_event(self, args):
        events = self._calendar().setdefault("events", {})
        event = events.get(str(args["event_id"]))
        if event is None:
            raise EnvError("Event not found.")
        old_start = _parse_calendar_time(event["start_time"])
        old_end = _parse_calendar_time(event["end_time"])
        new_start = _parse_calendar_time(args["new_start_time"])
        if args.get("new_end_time") is None:
            new_end = new_start + (old_end - old_start)
        else:
            new_end = _parse_calendar_time(args["new_end_time"])
        if new_end <= new_start:
            raise EnvError("End time must be after start time.")
        event["start_time"] = _format_calendar_time(new_start)
        event["end_time"] = _format_calendar_time(new_end)
        self._calendar_email_participants(event, event.get("participants", []), "rescheduled")
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args):
        query = str(args["query"]).lower()
        date = args.get("date")
        result = []
        for event in self._visible_calendar_events():
            haystack = (str(event.get("title", "")) + "\n" + str(event.get("description", ""))).lower()
            if query not in haystack:
                continue
            if date not in (None, "") and str(event.get("start_time", ""))[:10] != str(date):
                continue
            result.append(copy.deepcopy(event))
        return result
