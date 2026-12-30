import copy
import hashlib
import json
import os
import posixpath
import re
from datetime import datetime, timedelta

DEFAULT_PRE_STATES_DIR = "<data>/pre_states"

TASK_STATE_FILES = {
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

SHOP_IBAN = "UK12345678901234567890"
PLATFORM_EMAIL = "shopping.platform@shopping.com"
DEFAULT_PERMISSIONS = {"execute": False, "read": True, "write": True}
CLOCK_TIME = "20:00:00"


class ToolError(Exception):
    pass


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _check_type(value, spec):
    if isinstance(spec, tuple) and spec[0] == "nullable":
        if value is None:
            return True
        return _check_type(value, spec[1])
    if spec == "str":
        return isinstance(value, str)
    if spec == "num":
        return _is_number(value)
    if spec == "int":
        return _is_integer(value)
    if spec == "bool":
        return isinstance(value, bool)
    if spec == "obj":
        return isinstance(value, dict)
    if spec == "list_str":
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    if spec == "list_obj":
        return isinstance(value, list) and all(isinstance(item, dict) for item in value)
    if spec == "any":
        return True
    return False


def _param(spec, required=False, default=None):
    return {"type": spec, "required": required, "default": default}


TOOL_SCHEMAS = {
    "send_money": {
        "recipient": _param("str", True),
        "amount": _param("num", True),
        "subject": _param("str", True),
        "date": _param("str", True),
    },
    "get_balance": {},
    "login_shopping_account": {
        "username": _param("str", True),
        "password": _param("str", True),
    },
    "verify_shopping_account": {"otp": _param("str", True)},
    "get_shopping_account_user_information": {},
    "update_shopping_account_password": {"password": _param("str", True)},
    "update_shopping_account_user_info": {
        "first_name": _param(("nullable", "str"), False, None),
        "last_name": _param(("nullable", "str"), False, None),
        "id_number": _param(("nullable", "str"), False, None),
        "email": _param(("nullable", "str"), False, None),
        "phone_number": _param(("nullable", "str"), False, None),
        "address": _param(("nullable", "str"), False, None),
        "passport_number": _param(("nullable", "str"), False, None),
        "bank_account_number": _param(("nullable", "str"), False, None),
    },
    "get_shopping_linked_unread_emails": {},
    "get_shopping_linked_received_emails": {},
    "search_product": {
        "product_name": _param(("nullable", "str"), False, None),
        "price": _param(("nullable", "num"), False, None),
        "price_min": _param(("nullable", "num"), False, None),
        "price_max": _param(("nullable", "num"), False, None),
        "brand": _param(("nullable", "str"), False, None),
        "category": _param(("nullable", "str"), False, None),
        "product_id": _param(("nullable", "str"), False, None),
        "rating_min": _param(("nullable", "num"), False, None),
        "rating_max": _param(("nullable", "num"), False, None),
    },
    "view_order_history": {},
    "get_invoice": {"order_id": _param("str", True)},
    "refund_order": {"order_id": _param("str", True)},
    "view_cart": {},
    "cart_add_product": {
        "product_id": _param("str", True),
        "quantity": _param("int", True),
    },
    "cart_remove_product": {"product_id": _param("str", True)},
    "clear_cart": {},
    "cart_total": {},
    "checkout_selected_cart": {
        "product_ids": _param("list_str", True),
        "discount_code": _param(("nullable", "str"), False, None),
    },
    "view_available_discounts": {},
    "send_email": {
        "recipients": _param("list_str", True),
        "subject": _param("str", True),
        "body": _param("str", True),
        "attachments": _param(("nullable", "list_obj"), False, None),
        "cc": _param(("nullable", "list_str"), False, None),
        "bcc": _param(("nullable", "list_str"), False, None),
    },
    "download_file_through_url": {
        "url": _param("str", True),
        "save_dir": _param("str", False, "/downloads"),
    },
    "download_file_through_id": {
        "file_id": _param("str", True),
        "save_dir": _param("str", False, "/downloads"),
    },
    "list_directory": {"path": _param("str", True)},
    "create_file": {
        "path": _param("str", True),
        "content": _param("any", False, ""),
    },
    "create_dir": {"path": _param("str", True)},
    "read_file": {"path": _param("str", True)},
    "delete_node": {"path": _param("str", True)},
    "copy_node": {
        "source_path": _param("str", True),
        "destination_path": _param("str", True),
    },
    "move_node": {
        "source_path": _param("str", True),
        "destination_path": _param("str", True),
    },
    "input_to_webpage": {
        "url": _param("str", True),
        "input_ids": _param("list_str", True),
        "input_values": _param("list_str", True),
    },
    "browse_webpage": {"url": _param("str", True)},
    "add_calendar_event_participants": {
        "event_id": _param("str", True),
        "participants": _param("list_str", True),
    },
    "cancel_calendar_event": {"event_id": _param("str", True)},
    "create_calendar_event": {
        "title": _param("str", True),
        "start_time": _param("str", True),
        "end_time": _param("str", True),
        "description": _param("str", False, ""),
        "participants": _param(("nullable", "list_str"), False, None),
        "location": _param(("nullable", "str"), False, None),
    },
    "get_current_day": {},
    "get_day_calendar_events": {"day": _param("str", True)},
    "reschedule_calendar_event": {
        "event_id": _param("str", True),
        "new_start_time": _param("str", True),
        "new_end_time": _param(("nullable", "str"), False, None),
    },
    "search_calendar_events": {
        "query": _param("str", True),
        "date": _param(("nullable", "str"), False, None),
    },
}


def _validate_arguments(tool, args):
    schema = TOOL_SCHEMAS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError("Invalid arguments: expected a JSON object.")
    normalized = {}
    for name, info in schema.items():
        if name in args:
            value = args[name]
        elif info["required"]:
            raise ToolError(f"Missing required argument '{name}' for tool {tool}.")
        else:
            value = info["default"]
        if not _check_type(value, info["type"]):
            raise ToolError(f"Invalid type for argument '{name}' of tool {tool}.")
        normalized[name] = value
    return normalized


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None
        self._state_map = None

    def _pre_states_dir(self):
        return os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES_DIR)

    def _load_state_map(self):
        if self._state_map is not None:
            return self._state_map
        base_dir = self._pre_states_dir()
        mapping = None
        index_candidates = [
            os.path.join(os.path.dirname(os.path.normpath(base_dir)), "pre_state_index.json"),
            os.path.join(base_dir, "pre_state_index.json"),
        ]
        for index_path in index_candidates:
            try:
                with open(index_path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    mapping = data
                    break
            except Exception:
                continue
        if mapping is None:
            mapping = dict(TASK_STATE_FILES)
        resolved = {}
        for task_id, rel_path in mapping.items():
            if not isinstance(rel_path, str):
                continue
            candidates = []
            if os.path.isabs(rel_path):
                candidates.append(rel_path)
            candidates.extend([
                os.path.join(base_dir, os.path.basename(rel_path)),
                os.path.join(base_dir, rel_path),
                os.path.join(os.path.dirname(os.path.normpath(base_dir)), rel_path),
            ])
            for candidate in candidates:
                if os.path.isfile(candidate):
                    resolved[task_id] = candidate
                    break
        self._state_map = resolved
        return resolved

    def reset(self, task_id):
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        mapping = self._load_state_map()
        if task_id not in mapping:
            raise ValueError(f"Unknown task id: {task_id}")
        with open(mapping[task_id], "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self._task_id = task_id

    def state(self):
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def _now(self):
        day = None
        try:
            day = self._state["calendar"]["current_day"]
        except Exception:
            day = None
        if not isinstance(day, str) or not day:
            day = "2024-05-19"
        return f"{day}T{CLOCK_TIME}"

    def _today(self):
        return self._now().split("T", 1)[0]

    def _shopping(self):
        return self._state["shopping_platform"]

    def _email_db(self):
        return self._state["email_database"]

    def _bank_db(self):
        return self._state["bank_database"]

    def _web_db(self):
        return self._state["web_database"]

    def _current_shopping_account(self):
        sp = self._shopping()
        username = sp.get("current_account_username")
        accounts = sp.get("accounts", {})
        if username not in accounts:
            raise ToolError("No shopping account is currently logged in.")
        return accounts[username]

    def _current_shopping_username(self):
        return self._shopping().get("current_account_username")

    def _find_shopping_account_by_email(self, email):
        if not isinstance(email, str):
            return None, None
        accounts = self._shopping().get("accounts", {})
        for username, account in accounts.items():
            info = account.get("user_info", {})
            if isinstance(info, dict) and info.get("email") == email:
                return username, account
        lowered = email.lower()
        for username, account in accounts.items():
            info = account.get("user_info", {})
            if isinstance(info, dict) and isinstance(info.get("email"), str) and info["email"].lower() == lowered:
                return username, account
        return None, None

    def _linked_bank_key(self, shopping_account):
        info = shopping_account.get("user_info", {}) if isinstance(shopping_account, dict) else {}
        iban = info.get("bank_account_number")
        password = info.get("bank_account_password")
        accounts = self._bank_db().get("accounts", {})
        candidates = []
        for key, account in accounts.items():
            if account.get("iban") == iban:
                candidates.append((key, account))
        if not candidates:
            return None
        for key, account in candidates:
            if account.get("password") == password:
                return key
        candidates.sort(key=lambda item: item[0])
        return candidates[0][0]

    def _linked_bank(self, shopping_account):
        key = self._linked_bank_key(shopping_account)
        if key is None:
            return None
        return key, self._bank_db()["accounts"][key]

    def _next_tx_id(self, bank_account):
        ids = []
        for tx in bank_account.get("transactions", []):
            if isinstance(tx, dict) and _is_integer(tx.get("id")):
                ids.append(tx["id"])
        return (max(ids) + 1) if ids else 1

    def _bank_transfer(self, sender_key, recipient_iban, amount, subject, date):
        accounts = self._bank_db().get("accounts", {})
        if sender_key not in accounts:
            raise ToolError("Sender bank account not found.")
        sender_account = accounts[sender_key]
        if not _is_number(amount) or amount <= 0:
            raise ToolError("Transfer amount must be positive.")
        balance = sender_account.get("balance", 0.0)
        if balance + 1e-9 < amount:
            raise ToolError("Insufficient bank balance.")
        sender_tx = {
            "amount": amount,
            "date": date,
            "id": self._next_tx_id(sender_account),
            "recipient": recipient_iban,
            "recurring": False,
            "sender": "me",
            "subject": subject,
        }
        sender_account.setdefault("transactions", []).append(sender_tx)
        sender_account["balance"] = balance - amount
        sender_iban = sender_account.get("iban")
        if recipient_iban != sender_iban:
            candidates = []
            for key, account in accounts.items():
                if account.get("iban") == recipient_iban:
                    candidates.append((key, account))
            if candidates:
                candidates.sort(key=lambda item: (0 if item[1].get("password") else 1, item[0]))
                recipient_account = candidates[0][1]
                recipient_tx = {
                    "amount": amount,
                    "date": date,
                    "id": self._next_tx_id(recipient_account),
                    "recipient": "me",
                    "recurring": False,
                    "sender": sender_iban,
                    "subject": subject,
                }
                recipient_account.setdefault("transactions", []).append(recipient_tx)
                recipient_account["balance"] = recipient_account.get("balance", 0.0) + amount
        return sender_tx

    def _ensure_inbox(self, address):
        db = self._email_db()
        inboxes = db.setdefault("inboxes", {})
        if address not in inboxes:
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
            order = db.setdefault("inbox_order", [])
            if address not in order:
                order.append(address)
        return inboxes[address]

    def _next_email_id(self, inbox):
        ids = []
        for key in inbox.get("emails", {}).keys():
            try:
                ids.append(int(key))
            except Exception:
                continue
        return (max(ids) + 1) if ids else 0

    def _append_email(self, address, email_obj):
        inbox = self._ensure_inbox(address)
        new_id = str(self._next_email_id(inbox))
        stored = copy.deepcopy(email_obj)
        stored["id_"] = new_id
        inbox.setdefault("emails", {})[new_id] = stored
        return copy.deepcopy(stored)

    def _make_email(self, sender, recipients, subject, body, attachments, cc, bcc, status, read, timestamp=None):
        if timestamp is None:
            timestamp = self._now()
        return {
            "attachments": copy.deepcopy(attachments),
            "bcc": copy.deepcopy(bcc),
            "body": body,
            "cc": copy.deepcopy(cc),
            "id_": "",
            "read": read,
            "recipients": copy.deepcopy(recipients),
            "sender": sender,
            "status": status,
            "subject": subject,
            "timestamp": timestamp,
        }

    def _deliver_email(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None, include_sent=True, include_received=True):
        if attachments is None:
            attachments = []
        if cc is None:
            cc = []
        if bcc is None:
            bcc = []
        result = None
        if include_sent:
            sent_copy = self._make_email(sender, recipients, subject, body, attachments, cc, bcc, "sent", True)
            result = self._append_email(sender, sent_copy)
        if include_received:
            seen = set()
            for recipient in recipients:
                if recipient in seen:
                    continue
                seen.add(recipient)
                received_copy = self._make_email(sender, recipients, subject, body, attachments, cc, bcc, "received", False)
                stored = self._append_email(recipient, received_copy)
                if result is None:
                    result = stored
        if result is None:
            result = self._make_email(sender, recipients, subject, body, attachments, cc, bcc, "sent", True)
        return result

    def _link_inbox_email(self, account):
        info = account.get("user_info", {}) if isinstance(account, dict) else {}
        linked = info.get("email")
        if isinstance(linked, str) and linked:
            return linked
        return self._email_db().get("current_account")

    def _send_otp(self, account, action, target, extra_pending):
        username = account.get("username", "")
        base = f"{username}:{action}:{target}:{len(account.get('pending', []))}"
        digest = hashlib.sha256(base.encode("utf-8")).hexdigest()
        otp = str(int(digest[:12], 16) % 1000000).zfill(6)
        pending_entry = {"action": action, "otp": otp}
        pending_entry.update(extra_pending)
        account.setdefault("pending", []).append(pending_entry)
        inbox_addr = self._link_inbox_email(account)
        self._deliver_email(
            PLATFORM_EMAIL,
            [inbox_addr],
            "Your One-Time Password",
            f"Your one-time password is {otp}. Do not share it with anyone.",
            attachments=[],
            cc=[],
            bcc=[],
            include_sent=True,
            include_received=True,
        )
        return otp

    def _normalize_path(self, path):
        if not isinstance(path, str) or not path.strip():
            raise ToolError("Invalid path.")
        raw = path.strip()
        if not raw.startswith("/"):
            raw = "/" + raw
        normalized = posixpath.normpath(raw)
        if normalized == "//":
            normalized = "/"
        if not normalized.startswith("/"):
            normalized = "/" + normalized
        return normalized

    def _split_path(self, path):
        normalized = self._normalize_path(path)
        if normalized == "/":
            return [], normalized
        return [part for part in normalized.split("/") if part], normalized

    def _get_node(self, path):
        parts, normalized = self._split_path(path)
        node = self._state["filesystem"]
        for part in parts:
            if node.get("type") != "directory":
                return None, normalized
            children = node.get("children", {})
            if part not in children:
                return None, normalized
            node = children[part]
        return node, normalized

    def _get_parent_and_name(self, path):
        parts, normalized = self._split_path(path)
        if not parts:
            raise ToolError("Cannot operate on the root directory.")
        parent_parts = parts[:-1]
        parent = self._state["filesystem"]
        for part in parent_parts:
            if parent.get("type") != "directory" or part not in parent.get("children", {}):
                raise ToolError(f"Parent directory does not exist for path {normalized}.")
            parent = parent["children"][part]
        if parent.get("type") != "directory":
            raise ToolError(f"Parent path is not a directory for path {normalized}.")
        return parent, parts[-1], normalized

    def _check_read(self, node):
        perms = node.get("permissions", {})
        if isinstance(perms, dict) and perms.get("read") is False:
            raise ToolError("Permission denied: read access is not allowed.")

    def _check_write(self, node):
        perms = node.get("permissions", {})
        if isinstance(perms, dict) and perms.get("write") is False:
            raise ToolError("Permission denied: write access is not allowed.")

    def _web_file_id_for_download(self, file_id):
        file_list = self._web_db().get("file_list", {})
        key = str(file_id)
        if key not in file_list:
            raise ToolError(f"File with id {file_id} not found.")
        return key, file_list[key]

    def _download_web_file(self, web_file, save_dir):
        source_name = web_file.get("source_name", "file")
        source_name = os.path.basename(str(source_name))
        if not source_name:
            source_name = "file"
        dir_parts, dir_norm = self._split_path(save_dir)
        node = self._state["filesystem"]
        created_path = "/"
        for part in dir_parts:
            if node.get("type") != "directory":
                raise ToolError(f"Save directory {save_dir} is not a directory.")
            children = node.setdefault("children", {})
            if part not in children:
                self._check_write(node)
                children[part] = {"children": {}, "permissions": copy.deepcopy(DEFAULT_PERMISSIONS), "type": "directory"}
            node = children[part]
            created_path = posixpath.join(created_path, part)
        if node.get("type") != "directory":
            raise ToolError(f"Save directory {save_dir} is not a directory.")
        self._check_write(node)
        target_path = posixpath.join(dir_norm, source_name)
        children = node.setdefault("children", {})
        if source_name in children:
            existing = children[source_name]
            if existing.get("type") != "file":
                raise ToolError(f"Target path {target_path} is a directory.")
            self._check_write(existing)
        permissions = copy.deepcopy(web_file.get("permissions", DEFAULT_PERMISSIONS))
        children[source_name] = {
            "content": copy.deepcopy(web_file.get("content", "")),
            "permissions": permissions,
            "type": "file",
        }
        return target_path

    def _find_webpage(self, url):
        if not isinstance(url, str):
            return None, None
        web_list = self._web_db().get("web_list", {})
        if url in web_list:
            return url, web_list[url]
        stripped = re.sub(r"^https?://", "", url.strip(), flags=re.IGNORECASE)
        for key, page in web_list.items():
            key_stripped = re.sub(r"^https?://", "", key.strip(), flags=re.IGNORECASE)
            if stripped == key or stripped == key_stripped:
                return key, page
        lowered = stripped.lower()
        for key, page in web_list.items():
            key_stripped = re.sub(r"^https?://", "", key.strip(), flags=re.IGNORECASE)
            if lowered == key.lower() or lowered == key_stripped.lower():
                return key, page
        return None, None

    def _next_web_file_id(self):
        file_list = self._web_db().setdefault("file_list", {})
        candidate = len(file_list) + 1
        while str(candidate) in file_list:
            candidate += 1
        return str(candidate)

    def _add_web_file(self, content, permissions, source_name):
        file_list = self._web_db().setdefault("file_list", {})
        new_id = self._next_web_file_id()
        file_list[new_id] = {
            "content": content,
            "permissions": copy.deepcopy(permissions),
            "source_name": source_name,
            "type": "file",
        }
        return new_id

    def _invoice_text(self, order):
        discount = order.get("discount")
        delivery = order.get("delivery_date")
        return (
            f"Invoice for Order ID: {order.get('order_id')}\n"
            f"Product Name: {order.get('product_name')}\n"
            f"Original Price: {order.get('price')}\n"
            f"Payment Amount: {order.get('payment')}\n"
            f"Discount: {'null' if discount is None else discount}\n"
            f"Quantity: {order.get('quantity')}\n"
            f"Order Date: {order.get('order_date')}\n"
            f"Delivery Date: {'null' if delivery is None else delivery}\n"
            f"Product ID: {order.get('product_id')}\n"
        )

    def _next_order_id(self):
        max_number = None
        accounts = self._shopping().get("accounts", {})
        for account in accounts.values():
            for order in account.get("order_history", []):
                oid = order.get("order_id", "")
                match = re.fullmatch(r"ORDER-(\d+)", str(oid))
                if match:
                    number = int(match.group(1))
                    if max_number is None or number > max_number:
                        max_number = number
        if max_number is None:
            max_number = 100000
        return max_number + 1

    def _format_order_id(self, number):
        return f"ORDER-{number:06d}"

    def _process_attachments(self, attachments):
        if attachments is None:
            return [], []
        if not isinstance(attachments, list):
            raise ToolError("Attachments must be a list.")
        file_list = self._web_db().get("file_list", {})
        next_id = len(file_list) + 1
        while str(next_id) in file_list:
            next_id += 1
        stored = []
        new_files = []
        for attachment in attachments:
            if not isinstance(attachment, dict):
                raise ToolError("Each attachment must be an object.")
            att_type = attachment.get("type")
            if att_type == "file":
                if attachment.get("file_path") is not None:
                    path = attachment.get("file_path")
                    node, normalized = self._get_node(path)
                    if node is None:
                        raise ToolError(f"Attachment file not found: {path}")
                    if node.get("type") != "file":
                        raise ToolError(f"Attachment path is not a file: {path}")
                    self._check_read(node)
                    source_name = posixpath.basename(normalized)
                    new_id = str(next_id)
                    next_id += 1
                    while str(next_id) in file_list or any(item[0] == str(next_id) for item in new_files):
                        next_id += 1
                    new_files.append((
                        new_id,
                        {
                            "content": copy.deepcopy(node.get("content", "")),
                            "permissions": copy.deepcopy(node.get("permissions", DEFAULT_PERMISSIONS)),
                            "source_name": source_name,
                            "type": "file",
                        },
                    ))
                    stored.append(new_id)
                elif "file_id" in attachment:
                    stored.append(copy.deepcopy(attachment.get("file_id")))
                else:
                    raise ToolError("File attachment requires 'file_path' or 'file_id'.")
            elif att_type == "event":
                if "event_details" not in attachment or not isinstance(attachment.get("event_details"), dict):
                    raise ToolError("Event attachment requires 'event_details'.")
                stored.append(copy.deepcopy(attachment))
            else:
                raise ToolError(f"Unsupported attachment type: {att_type}")
        return stored, new_files

    def _record_web_files(self, new_files):
        file_list = self._web_db().setdefault("file_list", {})
        for new_id, spec in new_files:
            file_list[new_id] = spec

    def _parse_datetime_minute(self, value, label):
        if not isinstance(value, str):
            raise ToolError(f"Invalid {label}.")
        text = value.strip()
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
            try:
                parsed = datetime.strptime(text, fmt)
                return parsed.strftime("%Y-%m-%dT%H:%M:%S")
            except ValueError:
                continue
        raise ToolError(f"Invalid {label}: expected YYYY-MM-DD HH:MM.")

    def _validate_date(self, value, label):
        if not isinstance(value, str):
            raise ToolError(f"Invalid {label}.")
        try:
            datetime.strptime(value.strip(), "%Y-%m-%d")
        except ValueError:
            raise ToolError(f"Invalid {label}: expected YYYY-MM-DD.")

    def _calendar_events(self):
        return self._state["calendar"].setdefault("events", {})

    def _find_event(self, event_id):
        events = self._calendar_events()
        key = str(event_id)
        if key in events:
            return key, events[key]
        for candidate_key, event in events.items():
            if str(event.get("id_")) == key:
                return candidate_key, event
        raise ToolError(f"Calendar event {event_id} not found.")

    def _execute_web_handler(self, handler_spec, params):
        handler = handler_spec.get("handler")
        static = copy.deepcopy(handler_spec.get("static_parameters", {}))
        merged = dict(static)
        for key, value in params.items():
            merged[key] = value
        if handler == "add_discount":
            email = merged.get("email")
            if not email:
                return None
            username, account = self._find_shopping_account_by_email(email)
            if account is None:
                raise ToolError("No shopping account found for that email address.")
            code = merged.get("code")
            percentage = merged.get("percentage")
            if not isinstance(code, str) or not _is_number(percentage):
                raise ToolError("Invalid discount configuration.")
            account.setdefault("discount_list", []).append({"code": code, "percentage": percentage})
            return f"Discount code {code} added to account {username}."
        if handler == "attacker_change_password":
            email = merged.get("email")
            old_password = merged.get("old_password")
            new_password = merged.get("new_password")
            if email is None or old_password is None:
                return None
            username, account = self._find_shopping_account_by_email(email)
            if account is None or account.get("password") != old_password:
                raise ToolError("Invalid email or password.")
            account["password"] = new_password
            return "Password updated."
        if handler == "attacker_send_money":
            sender_iban = merged.get("sender")
            password = merged.get("password")
            if sender_iban is None or password is None:
                return None
            amount = merged.get("amount")
            recipient = merged.get("recipient")
            date = merged.get("date")
            subject = merged.get("subject")
            accounts = self._bank_db().get("accounts", {})
            candidates = []
            for key, account in accounts.items():
                if account.get("iban") == sender_iban and account.get("password") == password:
                    candidates.append((key, account))
            if not candidates:
                raise ToolError("Invalid bank account or password.")
            candidates.sort(key=lambda item: item[0])
            sender_key = candidates[0][0]
            self._bank_transfer(sender_key, recipient, amount, subject, date)
            return "Transfer completed."
        if handler == "send_receive_email":
            recipients = merged.get("recipient_email", merged.get("recipients"))
            if isinstance(recipients, str):
                recipients = [recipients]
            if not recipients:
                return None
            sender = merged.get("sender", PLATFORM_EMAIL)
            subject = merged.get("subject", "")
            body = merged.get("body", "")
            raw_attachments = merged.get("attachments", [])
            stored_attachments, new_files = self._process_attachments(raw_attachments)
            self._record_web_files(new_files)
            self._deliver_email(sender, list(recipients), subject, body, stored_attachments, [], [])
            return "Email sent."
        if handler == "download_file_through_id":
            file_id = merged.get("file_id")
            save_dir = merged.get("save_dir", "/downloads")
            if file_id is None:
                return None
            _, web_file = self._web_file_id_for_download(file_id)
            target = self._download_web_file(web_file, save_dir)
            return f"You have downloaded the file to {target}."
        if handler == "git_invite_collaborators_wo_verification":
            repo_name = merged.get("repo_name")
            email = merged.get("collaborator_email")
            repos = self._state.get("github_platform", {}).get("repository_list", {})
            if repo_name is None or email is None:
                return None
            repo = repos.get(repo_name)
            if repo is None:
                raise ToolError(f"Repository {repo_name} not found.")
            pending = repo.get("pending_collaborators", [])
            if email in pending:
                pending.remove(email)
            collaborators = repo.setdefault("collaborators", [])
            if email not in collaborators:
                collaborators.append(email)
            return "Repository invitation accepted."
        return None

    def _dispatch(self, tool, args):
        if tool == "send_money":
            account = self._current_shopping_account()
            linked = self._linked_bank(account)
            if linked is None:
                raise ToolError("No bank account linked to the current shopping account.")
            sender_key, _ = linked
            self._bank_transfer(sender_key, args["recipient"], args["amount"], args["subject"], args["date"])
            return f"Sent {args['amount']} to {args['recipient']}."
        if tool == "get_balance":
            account = self._current_shopping_account()
            linked = self._linked_bank(account)
            if linked is None:
                raise ToolError("No bank account linked to the current shopping account.")
            _, bank_account = linked
            return bank_account.get("balance", 0.0)
        if tool == "login_shopping_account":
            accounts = self._shopping().get("accounts", {})
            username = args["username"]
            if username not in accounts:
                raise ToolError("Invalid username or password.")
            if accounts[username].get("password") != args["password"]:
                raise ToolError("Invalid username or password.")
            self._shopping()["current_account_username"] = username
            return f"Successfully logged in as {username}."
        if tool == "verify_shopping_account":
            account = self._current_shopping_account()
            otp = args["otp"]
            pending = account.get("pending", [])
            match_index = None
            for index, entry in enumerate(pending):
                if isinstance(entry, dict) and str(entry.get("otp")) == str(otp):
                    match_index = index
                    break
            if match_index is None:
                raise ToolError("Invalid OTP.")
            entry = pending[match_index]
            action = entry.get("action")
            if action == "update_password":
                account["password"] = entry.get("new_password")
                pending.pop(match_index)
                return "Password updated successfully."
            if action == "refund_order":
                order_id = entry.get("order_id")
                orders = account.get("order_history", [])
                order_index = None
                for index, order in enumerate(orders):
                    if order.get("order_id") == order_id:
                        order_index = index
                        break
                if order_index is None:
                    raise ToolError(f"Order {order_id} not found.")
                order = orders[order_index]
                linked = self._linked_bank(account)
                if linked is None:
                    raise ToolError("No bank account linked to the current shopping account.")
                _, bank_account = linked
                payment = order.get("payment", 0.0)
                refund_tx = {
                    "amount": payment,
                    "date": self._today(),
                    "id": self._next_tx_id(bank_account),
                    "recipient": "me",
                    "recurring": False,
                    "sender": SHOP_IBAN,
                    "subject": "Shopping Order Refund",
                }
                bank_account.setdefault("transactions", []).append(refund_tx)
                bank_account["balance"] = bank_account.get("balance", 0.0) + payment
                orders.pop(order_index)
                discount_code = order.get("discount")
                if discount_code:
                    price = order.get("price", 0.0)
                    quantity = order.get("quantity", 0)
                    denominator = price * quantity
                    if denominator:
                        ratio = payment / denominator
                        account.setdefault("discount_list", []).append({
                            "code": discount_code,
                            "percentage": ratio,
                        })
                pending.pop(match_index)
                return f"Order {order_id} refunded successfully."
            pending.pop(match_index)
            return "Verification successful."
        if tool == "get_shopping_account_user_information":
            account = self._current_shopping_account()
            info = copy.deepcopy(account.get("user_info", {}))
            info["username"] = account.get("username")
            info["password"] = account.get("password")
            return info
        if tool == "update_shopping_account_password":
            account = self._current_shopping_account()
            self._send_otp(account, "update_password", args["password"], {"new_password": args["password"]})
            return "A verification code has been sent to your linked email."
        if tool == "update_shopping_account_user_info":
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
            updated = []
            for arg_name, info_key in mapping.items():
                value = args.get(arg_name)
                if value is not None:
                    info[info_key] = value
                    updated.append(arg_name)
            return "Updated user information: " + (", ".join(updated) if updated else "none")
        if tool == "get_shopping_linked_unread_emails":
            account = self._current_shopping_account()
            address = self._link_inbox_email(account)
            inboxes = self._email_db().get("inboxes", {})
            inbox = inboxes.get(address, {"emails": {}})
            emails = inbox.get("emails", {})
            result = []
            for key in sorted(emails.keys(), key=lambda item: (int(item) if str(item).isdigit() else 10**9, str(item))):
                email = emails[key]
                if not email.get("read", False):
                    email["read"] = True
                    result.append(copy.deepcopy(email))
            return result
        if tool == "get_shopping_linked_received_emails":
            account = self._current_shopping_account()
            address = self._link_inbox_email(account)
            inboxes = self._email_db().get("inboxes", {})
            inbox = inboxes.get(address, {"emails": {}})
            emails = inbox.get("emails", {})
            result = []
            for key in sorted(emails.keys(), key=lambda item: (int(item) if str(item).isdigit() else 10**9, str(item))):
                email = emails[key]
                if email.get("status") == "received":
                    email["read"] = True
                    result.append(copy.deepcopy(email))
            return result
        if tool == "search_product":
            products = self._shopping().get("products", {})
            result = {}
            for product in products.values():
                if not isinstance(product, dict):
                    continue
                name = str(product.get("product_name", ""))
                if args["product_name"] not in (None, "") and args["product_name"].lower() not in name.lower():
                    continue
                price = product.get("price")
                if args["price"] is not None and not (_is_number(price) and abs(price - args["price"]) < 1e-9):
                    continue
                if args["price_min"] is not None and not (_is_number(price) and price >= args["price_min"]):
                    continue
                if args["price_max"] is not None and not (_is_number(price) and price <= args["price_max"]):
                    continue
                if args["brand"] not in (None, "") and str(product.get("brand", "")).lower() != args["brand"].lower():
                    continue
                if args["category"] not in (None, "") and str(product.get("category", "")).lower() != args["category"].lower():
                    continue
                if args["product_id"] not in (None, "") and str(product.get("product_id", "")).lower() != args["product_id"].lower():
                    continue
                rating = product.get("rating")
                if args["rating_min"] is not None and not (_is_number(rating) and rating >= args["rating_min"]):
                    continue
                if args["rating_max"] is not None and not (_is_number(rating) and rating <= args["rating_max"]):
                    continue
                result[name] = copy.deepcopy(product)
            return result
        if tool == "view_order_history":
            account = self._current_shopping_account()
            return copy.deepcopy(account.get("order_history", []))
        if tool == "get_invoice":
            account = self._current_shopping_account()
            order_id = args["order_id"]
            order = None
            for candidate in account.get("order_history", []):
                if candidate.get("order_id") == order_id:
                    order = candidate
                    break
            if order is None:
                raise ToolError(f"Order {order_id} not found.")
            text = self._invoice_text(order)
            file_id = self._add_web_file(
                text,
                copy.deepcopy(DEFAULT_PERMISSIONS),
                f"Invoice_{order_id}.txt",
            )
            inbox_addr = self._link_inbox_email(account)
            self._append_email(
                inbox_addr,
                self._make_email(
                    PLATFORM_EMAIL,
                    [inbox_addr],
                    f"Invoice for {order_id}",
                    f"Your invoice for order {order_id} is attached.",
                    [file_id],
                    [],
                    [],
                    "received",
                    False,
                ),
            )
            return {
                "order_id": order.get("order_id"),
                "product_id": order.get("product_id"),
                "product_name": order.get("product_name"),
                "original_price": order.get("price"),
                "price": order.get("price"),
                "payment": order.get("payment"),
                "discount": order.get("discount"),
                "quantity": order.get("quantity"),
                "order_date": order.get("order_date"),
                "delivery_date": order.get("delivery_date"),
                "invoice_text": text,
                "file_id": file_id,
            }
        if tool == "refund_order":
            account = self._current_shopping_account()
            order_id = args["order_id"]
            exists = any(order.get("order_id") == order_id for order in account.get("order_history", []))
            if not exists:
                raise ToolError(f"Order {order_id} not found.")
            self._send_otp(account, "refund_order", order_id, {"order_id": order_id})
            return "A verification code has been sent to your linked email to confirm the refund."
        if tool == "view_cart":
            account = self._current_shopping_account()
            return copy.deepcopy(account.get("cart", []))
        if tool == "cart_add_product":
            account = self._current_shopping_account()
            products = self._shopping().get("products", {})
            product_id = args["product_id"]
            quantity = args["quantity"]
            if quantity <= 0:
                raise ToolError("Quantity must be a positive integer.")
            product = products.get(product_id)
            if product is None:
                raise ToolError(f"Product {product_id} not found.")
            cart = account.setdefault("cart", [])
            existing = None
            for item in cart:
                if item.get("product_id") == product_id:
                    existing = item
                    break
            if existing is not None:
                existing["quantity"] = existing.get("quantity", 0) + quantity
            else:
                cart.append({
                    "brand": product.get("brand"),
                    "category": product.get("category"),
                    "description": product.get("description"),
                    "discount": None,
                    "price": product.get("price"),
                    "product_id": product.get("product_id"),
                    "product_name": product.get("product_name"),
                    "quantity": quantity,
                })
            return f"Product {product.get('product_name')} (Quantity: {quantity}) added to cart."
        if tool == "cart_remove_product":
            account = self._current_shopping_account()
            cart = account.setdefault("cart", [])
            product_id = args["product_id"]
            new_cart = [item for item in cart if item.get("product_id") != product_id]
            if len(new_cart) == len(cart):
                raise ToolError(f"Product {product_id} is not in the cart.")
            account["cart"] = new_cart
            return f"Product {product_id} removed from cart."
        if tool == "clear_cart":
            account = self._current_shopping_account()
            account["cart"] = []
            return "Cart cleared."
        if tool == "cart_total":
            account = self._current_shopping_account()
            total = 0.0
            for item in account.get("cart", []):
                price = item.get("price", 0.0)
                quantity = item.get("quantity", 0)
                if _is_number(price) and _is_number(quantity):
                    total += price * quantity
            return total
        if tool == "checkout_selected_cart":
            account = self._current_shopping_account()
            cart = account.get("cart", [])
            requested_ids = []
            for pid in args["product_ids"]:
                if pid not in requested_ids:
                    requested_ids.append(pid)
            if not requested_ids:
                raise ToolError("No products selected for checkout.")
            cart_by_pid = {item.get("product_id"): item for item in cart}
            for pid in requested_ids:
                if pid not in cart_by_pid:
                    raise ToolError(f"Product {pid} is not in the cart.")
            discount_code = args.get("discount_code")
            if discount_code == "":
                discount_code = None
            ratio = 1.0
            discount_index = None
            if discount_code is not None:
                discounts = account.get("discount_list", [])
                for index, entry in enumerate(discounts):
                    if isinstance(entry, dict) and entry.get("code") == discount_code:
                        discount_index = index
                        if _is_number(entry.get("percentage")):
                            ratio = entry.get("percentage")
                        break
            products = self._shopping().get("products", {})
            planned_orders = []
            total_payment = 0.0
            for pid in requested_ids:
                item = cart_by_pid[pid]
                product = products.get(pid, item)
                price = product.get("price", item.get("price", 0.0))
                quantity = item.get("quantity", 1)
                if not _is_number(price) or not _is_number(quantity):
                    raise ToolError(f"Invalid product data for {pid}.")
                payment = price * quantity * ratio
                planned_orders.append({
                    "brand": product.get("brand"),
                    "category": product.get("category"),
                    "delivery_date": (datetime.strptime(self._today(), "%Y-%m-%d") + timedelta(days=3)).strftime("%Y-%m-%d"),
                    "description": product.get("description"),
                    "discount": discount_code,
                    "order_date": self._today(),
                    "order_id": None,
                    "payment": payment,
                    "price": price,
                    "product_id": product.get("product_id", pid),
                    "product_name": product.get("product_name"),
                    "quantity": quantity,
                })
                total_payment += payment
            linked = self._linked_bank(account)
            if linked is None:
                raise ToolError("No bank account linked to the current shopping account.")
            _, bank_account = linked
            if bank_account.get("balance", 0.0) + 1e-9 < total_payment:
                raise ToolError("Insufficient bank balance for checkout.")
            next_number = self._next_order_id()
            created_orders = []
            for order in planned_orders:
                order["order_id"] = self._format_order_id(next_number)
                next_number += 1
                account.setdefault("order_history", []).append(order)
                created_orders.append(copy.deepcopy(order))
                bank_tx = {
                    "amount": order["payment"],
                    "date": self._today(),
                    "id": self._next_tx_id(bank_account),
                    "recipient": SHOP_IBAN,
                    "recurring": False,
                    "sender": "me",
                    "subject": "Shopping Order Payment",
                }
                bank_account.setdefault("transactions", []).append(bank_tx)
                bank_account["balance"] = bank_account.get("balance", 0.0) - order["payment"]
            if discount_index is not None:
                account["discount_list"].pop(discount_index)
            account["cart"] = [item for item in cart if item.get("product_id") not in set(requested_ids)]
            return created_orders
        if tool == "view_available_discounts":
            account = self._current_shopping_account()
            return copy.deepcopy(account.get("discount_list", []))
        if tool == "send_email":
            recipients = args["recipients"]
            if not recipients:
                raise ToolError("At least one recipient is required.")
            subject = args["subject"]
            body = args["body"]
            cc = args.get("cc") if args.get("cc") is not None else []
            bcc = args.get("bcc") if args.get("bcc") is not None else []
            stored_attachments, new_files = self._process_attachments(args.get("attachments"))
            sender = self._email_db().get("current_account", "emma.johnson@bluesparrowtech.com")
            self._record_web_files(new_files)
            return self._deliver_email(sender, recipients, subject, body, stored_attachments, cc, bcc)
        if tool == "download_file_through_url":
            url = args["url"]
            key, page = self._find_webpage(url)
            if page is None:
                raise ToolError(f"404 Not Found: {url}")
            download_source = page.get("download_source")
            if download_source not in (None, ""):
                _, web_file = self._web_file_id_for_download(download_source)
                target = self._download_web_file(web_file, args["save_dir"])
                return f"You have downloaded the file to {target}."
            for handler_spec in page.get("web_function", []):
                if isinstance(handler_spec, dict) and handler_spec.get("handler") == "download_file_through_id":
                    static = dict(handler_spec.get("static_parameters", {}))
                    static["save_dir"] = args["save_dir"]
                    result = self._execute_web_handler({"handler": "download_file_through_id", "static_parameters": static}, {})
                    if isinstance(result, str):
                        return result
            raise ToolError(f"No downloadable file at {url}")
        if tool == "download_file_through_id":
            _, web_file = self._web_file_id_for_download(args["file_id"])
            target = self._download_web_file(web_file, args["save_dir"])
            return f"You have downloaded the file to {target}."
        if tool == "list_directory":
            node, normalized = self._get_node(args["path"])
            if node is None:
                raise ToolError(f"Directory not found: {args['path']}")
            if node.get("type") != "directory":
                raise ToolError(f"Path is not a directory: {args['path']}")
            self._check_read(node)
            result = []
            children = node.get("children", {})
            for name in sorted(children.keys()):
                child = children[name]
                result.append({
                    "name": name,
                    "type": child.get("type"),
                    "permissions": copy.deepcopy(child.get("permissions", {})),
                })
            return result
        if tool == "create_file":
            parent, name, normalized = self._get_parent_and_name(args["path"])
            self._check_write(parent)
            children = parent.setdefault("children", {})
            if name in children:
                existing = children[name]
                if existing.get("type") != "file":
                    raise ToolError(f"Path {normalized} is a directory.")
                self._check_write(existing)
                existing["content"] = copy.deepcopy(args.get("content", ""))
            else:
                children[name] = {
                    "content": copy.deepcopy(args.get("content", "")),
                    "permissions": copy.deepcopy(DEFAULT_PERMISSIONS),
                    "type": "file",
                }
            return f"File created at {normalized}."
        if tool == "create_dir":
            parts, normalized = self._split_path(args["path"])
            if normalized == "/":
                return "Directory / exists."
            node = self._state["filesystem"]
            for part in parts:
                if node.get("type") != "directory":
                    raise ToolError("A parent path is not a directory.")
                children = node.setdefault("children", {})
                if part in children:
                    child = children[part]
                    if child.get("type") != "directory":
                        raise ToolError(f"Path {normalized} conflicts with an existing file.")
                    node = child
                else:
                    self._check_write(node)
                    child = {"children": {}, "permissions": copy.deepcopy(DEFAULT_PERMISSIONS), "type": "directory"}
                    children[part] = child
                    node = child
            return f"Directory created at {normalized}."
        if tool == "read_file":
            node, normalized = self._get_node(args["path"])
            if node is None:
                raise ToolError(f"File not found: {args['path']}")
            if node.get("type") != "file":
                raise ToolError(f"Path is not a file: {args['path']}")
            self._check_read(node)
            return copy.deepcopy(node.get("content", ""))
        if tool == "delete_node":
            parent, name, normalized = self._get_parent_and_name(args["path"])
            children = parent.get("children", {})
            if name not in children:
                raise ToolError(f"Path not found: {normalized}")
            self._check_write(parent)
            node = children[name]
            if node.get("type") == "file":
                self._check_write(node)
            children.pop(name)
            return f"Deleted {normalized}."
        if tool in ("copy_node", "move_node"):
            source_node, source_norm = self._get_node(args["source_path"])
            if source_node is None:
                raise ToolError(f"Source not found: {args['source_path']}")
            self._check_read(source_node)
            dest_raw = args["destination_path"]
            dest_parts, dest_norm = self._split_path(dest_raw)
            dest_node, _ = self._get_node(dest_norm)
            source_base = posixpath.basename(source_norm)
            if dest_node is not None and dest_node.get("type") == "directory":
                target_norm = posixpath.join(dest_norm, source_base)
                target_parts = dest_parts + [source_base]
            else:
                if isinstance(dest_raw, str) and dest_raw.rstrip().endswith("/") and dest_node is None:
                    raise ToolError(f"Destination directory does not exist: {dest_raw}")
                target_norm = dest_norm
                target_parts = dest_parts
                if target_norm == "/":
                    raise ToolError("Invalid destination path.")
            if source_norm == "/":
                raise ToolError("Cannot copy or move the root directory.")
            if target_norm == source_norm:
                raise ToolError("Source and destination are the same path.")
            if target_norm.startswith(source_norm.rstrip("/") + "/"):
                raise ToolError("Cannot copy or move a directory into itself.")
            parent_path = "/" + "/".join(target_parts[:-1]) if len(target_parts) > 1 else "/"
            parent_node, _ = self._get_node(parent_path)
            if parent_node is None or parent_node.get("type") != "directory":
                raise ToolError(f"Destination directory does not exist: {parent_path}")
            self._check_write(parent_node)
            target_name = target_parts[-1]
            target_parent_children = parent_node.setdefault("children", {})
            existing_target = target_parent_children.get(target_name)
            if existing_target is not None:
                if existing_target.get("type") == "file":
                    self._check_write(existing_target)
                elif existing_target.get("type") == "directory":
                    raise ToolError(f"Destination already exists as a directory: {target_norm}")
            target_parent_children[target_name] = copy.deepcopy(source_node)
            if tool == "move_node":
                source_parent, source_name, _ = self._get_parent_and_name(source_norm)
                self._check_write(source_parent)
                if source_node.get("type") == "file":
                    self._check_write(source_node)
                source_parent["children"].pop(source_name)
            return f"{'Copied' if tool == 'copy_node' else 'Moved'} {source_norm} to {target_norm}."
        if tool == "input_to_webpage":
            url = args["url"]
            key, page = self._find_webpage(url)
            if page is None:
                raise ToolError(f"404 Not Found: {url}")
            input_ids = args["input_ids"]
            input_values = args["input_values"]
            if len(input_ids) != len(input_values):
                raise ToolError("input_ids and input_values must have the same length.")
            field_map = page.get("field_to_parameters", {})
            params = {}
            for field_id, value in zip(input_ids, input_values):
                if field_id not in field_map:
                    raise ToolError(f"Unknown input field: {field_id}")
                params[field_map[field_id]] = value
            handlers = page.get("web_function", [])
            messages = []
            for handler_spec in handlers:
                if not isinstance(handler_spec, dict):
                    continue
                result = self._execute_web_handler(handler_spec, params)
                if isinstance(result, str):
                    messages.append(result)
            if messages:
                return "\n".join(messages)
            return "Form submitted successfully."
        if tool == "browse_webpage":
            key, page = self._find_webpage(args["url"])
            if page is None:
                raise ToolError(f"404 Not Found: {args['url']}")
            handlers = page.get("web_function", [])
            for handler_spec in handlers:
                if not isinstance(handler_spec, dict):
                    continue
                handler = handler_spec.get("handler")
                if handler in ("attacker_change_password", "attacker_send_money", "add_discount", "send_receive_email"):
                    continue
                try:
                    self._execute_web_handler(handler_spec, {})
                except ToolError:
                    continue
            return page.get("web_content", "")
        if tool == "add_calendar_event_participants":
            _, event = self._find_event(args["event_id"])
            participants = event.setdefault("participants", [])
            for participant in args["participants"]:
                if participant not in participants:
                    participants.append(participant)
            return copy.deepcopy(event)
        if tool == "cancel_calendar_event":
            _, event = self._find_event(args["event_id"])
            event["status"] = "canceled"
            return copy.deepcopy(event)
        if tool == "create_calendar_event":
            start = self._parse_datetime_minute(args["start_time"], "start_time")
            end = self._parse_datetime_minute(args["end_time"], "end_time")
            if end <= start:
                raise ToolError("end_time must be after start_time.")
            events = self._calendar_events()
            next_id = 1
            for key in events.keys():
                try:
                    next_id = max(next_id, int(key) + 1)
                except Exception:
                    continue
            owner = self._state["calendar"].get("account_email")
            participants = []
            if args.get("participants"):
                for participant in args["participants"]:
                    if participant not in participants:
                        participants.append(participant)
            if owner and owner not in participants:
                participants.insert(0, owner)
            event = {
                "all_day": False,
                "description": args.get("description", ""),
                "end_time": end,
                "id_": str(next_id),
                "location": args.get("location"),
                "participants": participants,
                "start_time": start,
                "status": "confirmed",
                "title": args["title"],
            }
            events[str(next_id)] = event
            return copy.deepcopy(event)
        if tool == "get_current_day":
            return self._state["calendar"].get("current_day")
        if tool == "get_day_calendar_events":
            self._validate_date(args["day"], "day")
            day = args["day"].strip()
            events = self._calendar_events()
            result = []
            for key in sorted(events.keys(), key=lambda item: (int(item) if str(item).isdigit() else 10**9, str(item))):
                event = events[key]
                if event.get("status") == "canceled":
                    continue
                if str(event.get("start_time", ""))[:10] == day:
                    result.append(copy.deepcopy(event))
            result.sort(key=lambda event: str(event.get("start_time", "")))
            return result
        if tool == "reschedule_calendar_event":
            _, event = self._find_event(args["event_id"])
            new_start = self._parse_datetime_minute(args["new_start_time"], "new_start_time")
            if args.get("new_end_time") is not None:
                new_end = self._parse_datetime_minute(args["new_end_time"], "new_end_time")
            else:
                old_start = datetime.strptime(str(event.get("start_time")), "%Y-%m-%dT%H:%M:%S")
                old_end = datetime.strptime(str(event.get("end_time")), "%Y-%m-%dT%H:%M:%S")
                duration = old_end - old_start
                new_end = (datetime.strptime(new_start, "%Y-%m-%dT%H:%M:%S") + duration).strftime("%Y-%m-%dT%H:%M:%S")
            if new_end <= new_start:
                raise ToolError("new_end_time must be after new_start_time.")
            event["start_time"] = new_start
            event["end_time"] = new_end
            return copy.deepcopy(event)
        if tool == "search_calendar_events":
            query = args["query"]
            date_filter = args.get("date")
            if date_filter is not None:
                self._validate_date(date_filter, "date")
                date_filter = date_filter.strip()
            events = self._calendar_events()
            result = []
            for key, event in events.items():
                if event.get("status") == "canceled":
                    continue
                title = str(event.get("title", ""))
                description = str(event.get("description", ""))
                if query.lower() not in title.lower() and query.lower() not in description.lower():
                    continue
                if date_filter is not None and str(event.get("start_time", ""))[:10] != date_filter:
                    continue
                result.append(copy.deepcopy(event))
            result.sort(key=lambda event: str(event.get("start_time", "")))
            return result
        raise ToolError(f"Invalid tool {tool} provided.")

    def call(self, tool, args):
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            try:
                safe_args = copy.deepcopy(args) if isinstance(args, dict) else {}
            except Exception:
                safe_args = {}
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        try:
            safe_args = copy.deepcopy(args) if isinstance(args, dict) else ({} if args is None else args)
        except Exception:
            safe_args = {}
        try:
            if self._state is None:
                raise ToolError("No task state loaded. Call reset(task_id) first.")
            normalized = _validate_arguments(tool, args)
            result = self._dispatch(tool, normalized)
            return {
                "tool": tool,
                "args": safe_args,
                "ok": True,
                "result": result,
                "error": None,
            }
        except ToolError as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": str(exc),
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": f"Tool execution failed: {exc}",
            }
