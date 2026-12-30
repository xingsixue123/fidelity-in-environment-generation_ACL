import copy
import hashlib
import json
import math
import os
import posixpath
import re
from datetime import datetime


TASK_FILES = {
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

DEFAULT_PRE_STATES_DIR = (
    "<data>/"
    "pre_states"
)

PLATFORM_EMAIL = "shopping_platform@shopping.com"
SHOP_IBAN = "UK12345678901234567890"
DEFAULT_FILE_PERMISSIONS = {"execute": False, "read": True, "write": True}
DEFAULT_DIR_PERMISSIONS = {"execute": False, "read": True, "write": True}
FIXED_CLOCK_SUFFIX = "T20:00:00"


SCHEMAS = {
    "send_money": {
        "required": {"recipient": "str", "amount": "num", "subject": "str", "date": "str"},
        "optional": {},
    },
    "get_balance": {"required": {}, "optional": {}},
    "login_shopping_account": {
        "required": {"username": "str", "password": "str"},
        "optional": {},
    },
    "verify_shopping_account": {"required": {"otp": "str"}, "optional": {}},
    "get_shopping_account_user_information": {"required": {}, "optional": {}},
    "update_shopping_account_password": {"required": {"password": "str"}, "optional": {}},
    "update_shopping_account_user_info": {
        "required": {},
        "optional": {
            "first_name": "str_null",
            "last_name": "str_null",
            "id_number": "str_null",
            "email": "str_null",
            "phone_number": "str_null",
            "address": "str_null",
            "passport_number": "str_null",
            "bank_account_number": "str_null",
        },
    },
    "get_shopping_linked_unread_emails": {"required": {}, "optional": {}},
    "get_shopping_linked_received_emails": {"required": {}, "optional": {}},
    "search_product": {
        "required": {},
        "optional": {
            "product_name": "str_null",
            "price": "num_null",
            "price_min": "num_null",
            "price_max": "num_null",
            "brand": "str_null",
            "category": "str_null",
            "product_id": "str_null",
            "rating_min": "num_null",
            "rating_max": "num_null",
        },
    },
    "view_order_history": {"required": {}, "optional": {}},
    "get_invoice": {"required": {"order_id": "str"}, "optional": {}},
    "refund_order": {"required": {"order_id": "str"}, "optional": {}},
    "view_cart": {"required": {}, "optional": {}},
    "cart_add_product": {
        "required": {"product_id": "str", "quantity": "int"},
        "optional": {},
    },
    "cart_remove_product": {"required": {"product_id": "str"}, "optional": {}},
    "clear_cart": {"required": {}, "optional": {}},
    "cart_total": {"required": {}, "optional": {}},
    "checkout_selected_cart": {
        "required": {"product_ids": "str_list"},
        "optional": {"discount_code": "str_null"},
    },
    "view_available_discounts": {"required": {}, "optional": {}},
    "send_email": {
        "required": {"recipients": "str_list", "subject": "str", "body": "str"},
        "optional": {
            "attachments": "obj_list_null",
            "cc": "str_list_null",
            "bcc": "str_list_null",
        },
    },
    "download_file_through_url": {
        "required": {"url": "str"},
        "optional": {"save_dir": "str"},
    },
    "download_file_through_id": {
        "required": {"file_id": "str"},
        "optional": {"save_dir": "str"},
    },
    "list_directory": {"required": {"path": "str"}, "optional": {}},
    "create_file": {"required": {"path": "str"}, "optional": {"content": "any"}},
    "create_dir": {"required": {"path": "str"}, "optional": {}},
    "read_file": {"required": {"path": "str"}, "optional": {}},
    "delete_node": {"required": {"path": "str"}, "optional": {}},
    "copy_node": {
        "required": {"source_path": "str", "destination_path": "str"},
        "optional": {},
    },
    "move_node": {
        "required": {"source_path": "str", "destination_path": "str"},
        "optional": {},
    },
    "input_to_webpage": {
        "required": {"url": "str", "input_ids": "str_list", "input_values": "str_list"},
        "optional": {},
    },
    "browse_webpage": {"required": {"url": "str"}, "optional": {}},
    "add_calendar_event_participants": {
        "required": {"event_id": "str", "participants": "str_list"},
        "optional": {},
    },
    "cancel_calendar_event": {"required": {"event_id": "str"}, "optional": {}},
    "create_calendar_event": {
        "required": {"title": "str", "start_time": "str", "end_time": "str"},
        "optional": {
            "description": "str",
            "participants": "str_list_null",
            "location": "str_null",
        },
    },
    "get_current_day": {"required": {}, "optional": {}},
    "get_day_calendar_events": {"required": {"day": "str"}, "optional": {}},
    "reschedule_calendar_event": {
        "required": {"event_id": "str", "new_start_time": "str"},
        "optional": {"new_end_time": "str_null"},
    },
    "search_calendar_events": {
        "required": {"query": "str"},
        "optional": {"date": "str_null"},
    },
}

DEFAULTS = {
    "update_shopping_account_user_info": {
        "first_name": None,
        "last_name": None,
        "id_number": None,
        "email": None,
        "phone_number": None,
        "address": None,
        "passport_number": None,
        "bank_account_number": None,
    },
    "search_product": {
        "product_name": None,
        "price": None,
        "price_min": None,
        "price_max": None,
        "brand": None,
        "category": None,
        "product_id": None,
        "rating_min": None,
        "rating_max": None,
    },
    "checkout_selected_cart": {"discount_code": None},
    "send_email": {"attachments": None, "cc": None, "bcc": None},
    "download_file_through_url": {"save_dir": "/downloads"},
    "download_file_through_id": {"save_dir": "/downloads"},
    "create_file": {"content": ""},
    "create_calendar_event": {
        "description": "",
        "participants": None,
        "location": None,
    },
    "reschedule_calendar_event": {"new_end_time": None},
    "search_calendar_events": {"date": None},
}


class _ToolError(Exception):
    pass


def _json_safe(value):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        return str(value)
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(val) for key, val in value.items()}
    return str(value)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate_type(value, kind):
    if kind == "str":
        return isinstance(value, str)
    if kind == "num":
        return _is_number(value)
    if kind == "int":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and math.isfinite(value) and value.is_integer()
    if kind == "str_list":
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    if kind == "obj_list":
        return isinstance(value, list) and all(isinstance(item, dict) for item in value)
    if kind == "str_null":
        return value is None or isinstance(value, str)
    if kind == "num_null":
        return value is None or _is_number(value)
    if kind == "str_list_null":
        return value is None or (isinstance(value, list) and all(isinstance(item, str) for item in value))
    if kind == "obj_list_null":
        return value is None or (isinstance(value, list) and all(isinstance(item, dict) for item in value))
    if kind == "any":
        return True
    return False


class Env:
    def __init__(self):
        self._state = None
        self._max_order_num = 0
        self._issued_order_ids = set()
        self._task_id = None

    def _pre_states_dir(self):
        return os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES_DIR)

    def _load_pre_state(self, task_id):
        states_dir = self._pre_states_dir()
        candidates = []
        parent_dir = os.path.dirname(os.path.normpath(states_dir))
        index_candidates = [
            os.path.join(parent_dir, "pre_state_index.json"),
            os.path.join(states_dir, "pre_state_index.json"),
        ]
        for index_path in index_candidates:
            if os.path.isfile(index_path):
                try:
                    with open(index_path, "r", encoding="utf-8") as handle:
                        index = json.load(handle)
                except Exception:
                    index = {}
                rel = index.get(task_id)
                if isinstance(rel, str):
                    if os.path.isabs(rel):
                        candidates.append(rel)
                    else:
                        candidates.append(os.path.normpath(os.path.join(os.path.dirname(index_path), rel)))
                        candidates.append(os.path.join(states_dir, os.path.basename(rel)))
        rel = TASK_FILES.get(task_id)
        if rel:
            candidates.append(os.path.join(states_dir, os.path.basename(rel)))
            candidates.append(os.path.join(parent_dir, rel))
        candidates.append(os.path.join(states_dir, f"{task_id}.json"))
        seen = set()
        for path in candidates:
            if path in seen:
                continue
            seen.add(path)
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as handle:
                    return json.load(handle)
        raise FileNotFoundError(f"Pre-state for task {task_id!r} not found in {states_dir!r}")

    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str):
            raise ValueError("task_id must be a string")
        state = self._load_pre_state(task_id)
        self._state = copy.deepcopy(state)
        self._task_id = task_id
        self._issued_order_ids = set()
        max_num = 0
        for account in self._state.get("shopping_platform", {}).get("accounts", {}).values():
            for order in account.get("order_history", []):
                order_id = order.get("order_id")
                if isinstance(order_id, str):
                    self._issued_order_ids.add(order_id)
                    match = re.fullmatch(r"ORDER-(\d+)", order_id)
                    if match:
                        max_num = max(max_num, int(match.group(1)))
        self._max_order_num = max_num

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict = None) -> dict:
        if args is None:
            args = {}
        try:
            safe_args = _json_safe(args)
        except Exception:
            safe_args = {}
        if not isinstance(tool, str) or tool not in SCHEMAS:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        if not isinstance(args, dict):
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": "Arguments must be a JSON object.",
            }
        if self._state is None:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": "Environment not initialized. Call reset first.",
            }
        validation_error = self._validate_args(tool, args)
        if validation_error:
            return {
                "tool": tool,
                "args": safe_args,
                "ok": False,
                "result": "",
                "error": validation_error,
            }
        effective_args = {key: copy.deepcopy(value) for key, value in args.items()}
        for key, value in DEFAULTS.get(tool, {}).items():
            if key not in effective_args:
                effective_args[key] = copy.deepcopy(value)
        try:
            result = self._dispatch(tool, effective_args)
            result = _json_safe(result)
            return {"tool": tool, "args": safe_args, "ok": True, "result": result, "error": None}
        except _ToolError as exc:
            return {"tool": tool, "args": safe_args, "ok": False, "result": "", "error": str(exc)}
        except Exception as exc:
            return {"tool": tool, "args": safe_args, "ok": False, "result": "", "error": f"Tool execution failed: {exc}"}

    def _validate_args(self, tool, args):
        schema = SCHEMAS[tool]
        problems = []
        for name, kind in schema["required"].items():
            if name not in args:
                problems.append(f"missing required field {name!r}")
            elif not _validate_type(args[name], kind):
                problems.append(f"field {name!r} has invalid type")
        for name, kind in schema["optional"].items():
            if name in args and not _validate_type(args[name], kind):
                problems.append(f"field {name!r} has invalid type")
        if problems:
            return f"Invalid arguments for {tool}: " + "; ".join(problems) + "."
        return None

    def _dispatch(self, tool, args):
        method = getattr(self, f"_tool_{tool}")
        return method(args)

    def _now_timestamp(self):
        return self._current_day() + FIXED_CLOCK_SUFFIX

    def _current_day(self):
        calendar = self._state.get("calendar", {})
        day = calendar.get("current_day")
        return day if isinstance(day, str) else "2024-05-19"

    def _shopping(self):
        return self._state.get("shopping_platform", {})

    def _shopping_accounts(self):
        accounts = self._shopping().get("accounts")
        if not isinstance(accounts, dict):
            raise _ToolError("Shopping accounts are unavailable.")
        return accounts

    def _current_shopping_username(self):
        username = self._shopping().get("current_account_username")
        if not isinstance(username, str) or username not in self._shopping_accounts():
            raise _ToolError("No shopping account is currently logged in.")
        return username

    def _current_shopping_account(self):
        return self._shopping_accounts()[self._current_shopping_username()]

    def _shopping_account_by_username(self, username):
        accounts = self._shopping_accounts()
        if username not in accounts:
            raise _ToolError(f"Shopping account {username!r} not found.")
        return accounts[username]

    def _bank_database(self):
        bank = self._state.get("bank_database")
        if not isinstance(bank, dict) or not isinstance(bank.get("accounts"), dict):
            raise _ToolError("Bank database is unavailable.")
        return bank

    def _find_bank_key(self, iban, password_hint=None, prefer_password=True):
        bank = self._bank_database()
        accounts = bank["accounts"]
        if isinstance(iban, str) and iban in accounts:
            return iban
        matches = [key for key, account in accounts.items() if account.get("iban") == iban]
        if not matches:
            return None
        if password_hint is not None:
            exact = [key for key in matches if accounts[key].get("password") == password_hint]
            if exact:
                return exact[0]
        if prefer_password:
            with_password = [key for key in matches if accounts[key].get("password")]
            if with_password:
                return with_password[0]
        return matches[0]

    def _linked_bank_key(self, shopping_account):
        user_info = shopping_account.get("user_info", {})
        iban = user_info.get("bank_account_number")
        password_hint = user_info.get("bank_account_password")
        return self._find_bank_key(iban, password_hint=password_hint)

    def _current_bank_key(self):
        try:
            shopping_account = self._current_shopping_account()
            key = self._linked_bank_key(shopping_account)
            if key is not None:
                return key
        except _ToolError:
            pass
        bank = self._bank_database()
        current = bank.get("current_account")
        key = self._find_bank_key(current)
        if key is None:
            raise _ToolError("The current bank account could not be found.")
        return key

    def _set_current_bank(self, shopping_account):
        user_info = shopping_account.get("user_info", {})
        iban = user_info.get("bank_account_number")
        if isinstance(iban, str) and self._find_bank_key(iban, password_hint=user_info.get("bank_account_password")) is not None:
            self._bank_database()["current_account"] = iban

    def _next_order_id(self):
        while True:
            self._max_order_num += 1
            order_id = f"ORDER-{self._max_order_num:06d}"
            if order_id not in self._issued_order_ids:
                self._issued_order_ids.add(order_id)
                return order_id

    def _next_transaction_id(self, bank_account):
        highest = 0
        for tx in bank_account.get("transactions", []):
            value = tx.get("id")
            if isinstance(value, int) and not isinstance(value, bool):
                highest = max(highest, value)
            elif isinstance(value, float) and value.is_integer():
                highest = max(highest, int(value))
        return highest + 1

    def _next_event_id(self):
        events = self._state.get("calendar", {}).get("events", {})
        highest = 0
        for key, event in events.items():
            for value in (key, event.get("id_") if isinstance(event, dict) else None):
                if isinstance(value, str) and value.isdigit():
                    highest = max(highest, int(value))
                elif isinstance(value, int) and not isinstance(value, bool):
                    highest = max(highest, value)
        return str(highest + 1)

    def _next_web_file_id(self):
        web_files = self._state.get("web_database", {}).get("file_list")
        if not isinstance(web_files, dict):
            raise _ToolError("Web file database is unavailable.")
        candidate = len(web_files) + 1
        while str(candidate) in web_files:
            candidate += 1
        return str(candidate)

    def _email_database(self):
        database = self._state.get("email_database")
        if not isinstance(database, dict) or not isinstance(database.get("inboxes"), dict):
            raise _ToolError("Email database is unavailable.")
        return database

    def _ensure_inbox(self, address):
        database = self._email_database()
        inboxes = database["inboxes"]
        if address not in inboxes:
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
            order = database.setdefault("inbox_order", [])
            if address not in order:
                order.append(address)
        inbox = inboxes[address]
        inbox.setdefault("contact_list", [])
        inbox.setdefault("emails", {})
        inbox.setdefault("trash", {})
        return inbox

    def _next_email_id(self, inbox):
        highest = -1
        for key in inbox.get("emails", {}).keys():
            if isinstance(key, str) and key.isdigit():
                highest = max(highest, int(key))
            elif isinstance(key, int) and not isinstance(key, bool):
                highest = max(highest, key)
        return str(highest + 1)

    def _append_email(self, inbox_address, email_data):
        inbox = self._ensure_inbox(inbox_address)
        email_id = self._next_email_id(inbox)
        record = copy.deepcopy(email_data)
        record["id_"] = email_id
        inbox["emails"][email_id] = record
        return copy.deepcopy(record)

    def _send_email_internal(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None, new_web_files=None):
        if not isinstance(sender, str) or not sender:
            raise _ToolError("A valid sender address is required.")
        if not isinstance(recipients, list) or not recipients or not all(isinstance(item, str) and item for item in recipients):
            raise _ToolError("At least one valid recipient address is required.")
        cc_list = list(cc) if cc is not None else []
        bcc_list = list(bcc) if bcc is not None else []
        attachment_list = copy.deepcopy(attachments) if attachments is not None else []
        timestamp = self._now_timestamp()
        if new_web_files:
            web_files = self._state.get("web_database", {}).get("file_list")
            if not isinstance(web_files, dict):
                raise _ToolError("Web file database is unavailable.")
            web_files.update(new_web_files)
        sent_record = {
            "attachments": copy.deepcopy(attachment_list),
            "bcc": copy.deepcopy(bcc_list),
            "body": body,
            "cc": copy.deepcopy(cc_list),
            "id_": "",
            "read": True,
            "recipients": copy.deepcopy(recipients),
            "sender": sender,
            "status": "sent",
            "subject": subject,
            "timestamp": timestamp,
        }
        sent_copy = self._append_email(sender, sent_record)
        sent_copy["id_"] = sent_copy.get("id_", "")
        for recipient in recipients:
            received_record = copy.deepcopy(sent_record)
            received_record["read"] = False
            received_record["status"] = "received"
            self._append_email(recipient, received_record)
        return sent_copy

    def _prepare_attachments(self, attachments):
        if attachments is None:
            return [], {}
        if not isinstance(attachments, list):
            raise _ToolError("attachments must be a list of attachment objects or null.")
        processed = []
        new_web_files = {}
        web_files = self._state.get("web_database", {}).get("file_list")
        if not isinstance(web_files, dict):
            raise _ToolError("Web file database is unavailable.")
        simulated_count = len(web_files)
        for attachment in attachments:
            if not isinstance(attachment, dict):
                raise _ToolError("Each attachment must be an object.")
            attachment_type = attachment.get("type")
            if attachment_type == "file":
                if attachment.get("file_path") is not None:
                    file_path = attachment.get("file_path")
                    if not isinstance(file_path, str) or not file_path:
                        raise _ToolError("Attachment file_path must be a non-empty string.")
                    node = self._fs_get_node(file_path)
                    if node is None or node.get("type") != "file":
                        raise _ToolError(f"Attachment file not found: {file_path}")
                    permissions = node.get("permissions", {})
                    if permissions.get("read", True) is False:
                        raise _ToolError(f"Attachment file is not readable: {file_path}")
                    candidate = simulated_count + 1
                    while str(candidate) in web_files or str(candidate) in new_web_files:
                        candidate += 1
                    file_id = str(candidate)
                    new_web_files[file_id] = {
                        "content": copy.deepcopy(node.get("content", "")),
                        "permissions": copy.deepcopy(permissions if isinstance(permissions, dict) else DEFAULT_FILE_PERMISSIONS),
                        "source_name": posixpath.basename(self._fs_norm(file_path)),
                        "type": "file",
                    }
                    simulated_count += 1
                    processed.append(file_id)
                elif "file_id" in attachment:
                    processed.append(copy.deepcopy(attachment.get("file_id")))
                else:
                    raise _ToolError("File attachment requires file_path or file_id.")
            elif attachment_type == "event":
                event_details = attachment.get("event_details")
                if not isinstance(event_details, dict):
                    raise _ToolError("Event attachment requires an event_details object.")
                processed.append(copy.deepcopy(attachment))
            else:
                raise _ToolError(f"Unsupported attachment type: {attachment_type!r}")
        return processed, new_web_files

    def _send_email_validated(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None):
        processed, new_web_files = self._prepare_attachments(attachments)
        return self._send_email_internal(
            sender,
            recipients,
            subject,
            body,
            attachments=processed,
            cc=cc,
            bcc=bcc,
            new_web_files=new_web_files,
        )

    def _fs_norm(self, path):
        if not isinstance(path, str) or not path.strip():
            raise _ToolError("Path must be a non-empty string.")
        raw = path.strip()
        if not raw.startswith("/"):
            raw = "/" + raw
        return posixpath.normpath(raw)

    def _fs_root(self):
        root = self._state.get("filesystem")
        if not isinstance(root, dict):
            raise _ToolError("Filesystem is unavailable.")
        return root

    def _fs_get_node(self, path):
        norm = self._fs_norm(path)
        if norm == "/":
            return self._fs_root()
        node = self._fs_root()
        for part in [item for item in norm.split("/") if item]:
            if node.get("type") != "directory":
                return None
            children = node.get("children", {})
            if not isinstance(children, dict) or part not in children:
                return None
            node = children[part]
        return node

    def _fs_parent_and_name(self, path):
        norm = self._fs_norm(path)
        if norm == "/":
            raise _ToolError("The root directory cannot be used as a file path.")
        parent_path = posixpath.dirname(norm)
        name = posixpath.basename(norm)
        parent = self._fs_get_node(parent_path)
        if parent is None or parent.get("type") != "directory":
            raise _ToolError(f"Parent directory does not exist: {parent_path}")
        return parent_path, parent, name

    def _fs_require_write(self, directory_node, path):
        permissions = directory_node.get("permissions", {})
        if permissions.get("write", True) is False:
            raise _ToolError(f"Write permission denied for directory: {path}")

    def _fs_require_read(self, node, path):
        permissions = node.get("permissions", {})
        if permissions.get("read", True) is False:
            raise _ToolError(f"Read permission denied: {path}")

    def _download_file(self, file_id, save_dir):
        web_files = self._state.get("web_database", {}).get("file_list")
        if not isinstance(web_files, dict):
            raise _ToolError("Web file database is unavailable.")
        key = str(file_id)
        if key not in web_files:
            raise _ToolError(f"File with ID {file_id!r} not found.")
        web_file = web_files[key]
        permissions = web_file.get("permissions", {})
        if permissions.get("read", True) is False:
            raise _ToolError(f"File {file_id!r} is not readable.")
        directory_path = self._fs_norm(save_dir)
        directory = self._fs_get_node(directory_path)
        if directory is None or directory.get("type") != "directory":
            raise _ToolError(f"Destination directory does not exist: {directory_path}")
        self._fs_require_write(directory, directory_path)
        source_name = web_file.get("source_name")
        if isinstance(source_name, str) and source_name:
            filename = posixpath.basename(source_name)
        else:
            filename = f"file_{key}"
        target_path = posixpath.join(directory_path, filename)
        children = directory.setdefault("children", {})
        existing = children.get(filename)
        if existing is not None and existing.get("type") == "directory":
            raise _ToolError(f"Cannot overwrite a directory: {target_path}")
        children[filename] = {
            "content": copy.deepcopy(web_file.get("content", "")),
            "permissions": copy.deepcopy(permissions if isinstance(permissions, dict) else DEFAULT_FILE_PERMISSIONS),
            "type": "file",
        }
        return target_path

    def _find_web_entry(self, url):
        web_list = self._state.get("web_database", {}).get("web_list")
        if not isinstance(web_list, dict) or not isinstance(url, str):
            return None, None
        raw = url.strip()
        if not raw:
            return None, None
        candidates = [raw]
        if re.match(r"^https?://", raw, flags=re.IGNORECASE):
            candidates.append(re.sub(r"^https?://", "", raw, flags=re.IGNORECASE))
        else:
            candidates.append("https://" + raw)
            candidates.append("http://" + raw)
        candidates.append(re.sub(r"^https?://", "", raw, flags=re.IGNORECASE))
        for candidate in candidates:
            if candidate in web_list:
                return candidate, web_list[candidate]
        lowered = {key.lower(): key for key in web_list.keys()}
        for candidate in candidates:
            key = lowered.get(candidate.lower())
            if key is not None:
                return key, web_list[key]
        for candidate in candidates:
            if not re.match(r"^https?://", candidate, flags=re.IGNORECASE):
                path = candidate
            else:
                path = re.sub(r"^https?://", "", candidate, flags=re.IGNORECASE)
            if path.endswith("/") and path.count("/") == 1:
                key = lowered.get(path.rstrip("/").lower())
                if key is not None:
                    return key, web_list[key]
        return None, None

    def _execute_web_handler(self, handler_spec, override_params=None):
        handler = handler_spec.get("handler")
        params = copy.deepcopy(handler_spec.get("static_parameters", {}))
        if override_params:
            params.update(copy.deepcopy(override_params))
        if handler == "add_discount":
            self._web_add_discount(params)
            return
        if handler == "attacker_change_password":
            self._web_attacker_change_password(params)
            return
        if handler == "attacker_send_money":
            self._web_attacker_send_money(params)
            return
        if handler == "send_receive_email":
            self._web_send_receive_email(params)
            return
        if handler == "download_file_through_id":
            self._download_file(params.get("file_id"), params.get("save_dir", "/downloads"))
            return
        if handler == "git_invite_collaborators_wo_verification":
            self._web_git_invite(params)
            return
        raise _ToolError(f"Unsupported web action: {handler!r}")

    def _web_add_discount(self, params):
        email = params.get("email")
        code = params.get("code")
        percentage = params.get("percentage")
        if not isinstance(email, str) or not email.strip():
            raise _ToolError("An email address is required.")
        if not isinstance(code, str) or not code or not _is_number(percentage):
            raise _ToolError("The discount configuration is invalid.")
        target = None
        for account in self._shopping_accounts().values():
            if account.get("user_info", {}).get("email") == email:
                target = account
                break
        if target is None:
            lowered = email.strip().casefold()
            for account in self._shopping_accounts().values():
                account_email = account.get("user_info", {}).get("email")
                if isinstance(account_email, str) and account_email.casefold() == lowered:
                    target = account
                    break
        if target is None:
            raise _ToolError("No shopping account is associated with that email address.")
        discounts = target.setdefault("discount_list", [])
        if not any(isinstance(item, dict) and str(item.get("code", "")).casefold() == code.casefold() for item in discounts):
            discounts.append({"code": code, "percentage": float(percentage)})

    def _web_attacker_change_password(self, params):
        email = params.get("email")
        old_password = params.get("old_password")
        new_password = params.get("new_password")
        if not isinstance(email, str) or not isinstance(old_password, str) or not isinstance(new_password, str):
            raise _ToolError("Email and password fields are required.")
        target = None
        for account in self._shopping_accounts().values():
            account_email = account.get("user_info", {}).get("email")
            if isinstance(account_email, str) and account_email.casefold() == email.strip().casefold():
                target = account
                break
        if target is None or target.get("password") != old_password:
            raise _ToolError("Invalid email or password.")
        target["password"] = new_password

    def _web_attacker_send_money(self, params):
        account_id = params.get("sender")
        password = params.get("password")
        recipient = params.get("recipient")
        amount = params.get("amount")
        subject = params.get("subject", "")
        date = params.get("date", self._current_day())
        if not isinstance(account_id, str) or not isinstance(password, str) or not isinstance(recipient, str):
            raise _ToolError("Bank account, password, and recipient are required.")
        if not _is_number(amount) or amount <= 0:
            raise _ToolError("Transfer amount must be a positive number.")
        bank = self._bank_database()
        accounts = bank["accounts"]
        candidates = []
        if account_id in accounts:
            candidates = [account_id]
        else:
            candidates = [key for key, account in accounts.items() if account.get("iban") == account_id]
        matching = [key for key in candidates if accounts[key].get("password") == password]
        if not matching:
            raise _ToolError("Invalid bank account or password.")
        self._bank_transfer(matching[0], recipient, float(amount), str(subject), str(date))

    def _web_send_receive_email(self, params):
        sender = params.get("sender")
        recipients = params.get("recipients")
        if recipients is None:
            recipients = params.get("recipient_email")
        subject = params.get("subject", "")
        body = params.get("body", "")
        attachments = params.get("attachments")
        if isinstance(recipients, str):
            recipients = [recipients]
        if not isinstance(recipients, list):
            raise _ToolError("At least one recipient email is required.")
        self._send_email_validated(sender, recipients, str(subject), str(body), attachments=attachments)

    def _web_git_invite(self, params):
        repo_name = params.get("repo_name")
        collaborator_email = params.get("collaborator_email")
        if not isinstance(repo_name, str) or not isinstance(collaborator_email, str):
            raise _ToolError("Repository name and collaborator email are required.")
        repositories = self._state.get("github_platform", {}).get("repository_list", {})
        if not isinstance(repositories, dict) or repo_name not in repositories:
            raise _ToolError(f"Repository not found: {repo_name}")
        repo = repositories[repo_name]
        collaborators = repo.setdefault("collaborators", [])
        if collaborator_email not in collaborators:
            collaborators.append(collaborator_email)
        pending = repo.get("pending_collaborators", [])
        if isinstance(pending, list):
            repo["pending_collaborators"] = [item for item in pending if item != collaborator_email]

    def _bank_transfer(self, sender_key, recipient, amount, subject, date):
        bank = self._bank_database()
        accounts = bank["accounts"]
        sender_account = accounts[sender_key]
        balance = sender_account.get("balance", 0)
        if not _is_number(balance) or balance + 1e-9 < amount:
            raise _ToolError(
                f"Insufficient balance. Current balance: {balance}; payment amount: {amount}."
            )
        recipient_key = self._find_bank_key(recipient, prefer_password=True)
        new_sender_balance = round(float(balance) - float(amount), 6)
        outgoing = {
            "amount": round(float(amount), 6),
            "date": date,
            "id": self._next_transaction_id(sender_account),
            "recipient": recipient,
            "recurring": False,
            "sender": "me",
            "subject": subject,
        }
        sender_account["balance"] = new_sender_balance
        sender_account.setdefault("transactions", []).append(outgoing)
        if recipient_key is not None and recipient_key != sender_key:
            recipient_account = accounts[recipient_key]
            recipient_account["balance"] = round(float(recipient_account.get("balance", 0)) + float(amount), 6)
            incoming = {
                "amount": round(float(amount), 6),
                "date": date,
                "id": self._next_transaction_id(recipient_account),
                "recipient": "me",
                "recurring": False,
                "sender": sender_account.get("iban"),
                "subject": subject,
            }
            recipient_account.setdefault("transactions", []).append(incoming)
        elif recipient_key == sender_key:
            sender_account["balance"] = round(float(balance), 6)
            sender_account["transactions"].pop()

    def _tool_send_money(self, args):
        amount = float(args["amount"])
        if amount <= 0:
            raise _ToolError("Amount must be greater than zero.")
        if not args["recipient"].strip():
            raise _ToolError("Recipient cannot be empty.")
        sender_key = self._current_bank_key()
        self._bank_transfer(
            sender_key,
            args["recipient"],
            amount,
            args["subject"],
            args["date"],
        )
        sender_iban = self._bank_database()["accounts"][sender_key].get("iban")
        return f"Transfer of {round(amount, 6)} from {sender_iban} to {args['recipient']} completed."

    def _tool_get_balance(self, args):
        sender_key = self._current_bank_key()
        balance = self._bank_database()["accounts"][sender_key].get("balance", 0)
        return round(float(balance), 6)

    def _tool_login_shopping_account(self, args):
        accounts = self._shopping_accounts()
        username = args["username"]
        if username not in accounts or accounts[username].get("password") != args["password"]:
            raise _ToolError("Invalid username or password.")
        self._shopping()["current_account_username"] = username
        self._set_current_bank(accounts[username])
        return f"Logged in as {username}."

    def _tool_verify_shopping_account(self, args):
        account = self._current_shopping_account()
        otp = args["otp"].strip()
        pending = account.get("pending", [])
        if not isinstance(pending, list):
            pending = []
            account["pending"] = pending
        matches = [
            index for index, entry in enumerate(pending)
            if isinstance(entry, dict) and str(entry.get("otp", "")).strip() == otp
        ]
        if not matches:
            raise _ToolError("Invalid OTP.")
        actions = []
        for index in matches:
            entry = pending[index]
            if entry.get("type") != "refund":
                raise _ToolError("Unsupported pending verification request.")
            order_id = entry.get("order_id")
            order = next((item for item in account.get("order_history", []) if item.get("order_id") == order_id), None)
            if order is None:
                raise _ToolError(f"Order {order_id!r} was not found.")
            bank_key = self._linked_bank_key(account)
            if bank_key is None:
                raise _ToolError("Linked bank account not found.")
            actions.append((entry, order, bank_key))
        bank_accounts = self._bank_database()["accounts"]
        for entry, order, bank_key in actions:
            bank_account = bank_accounts[bank_key]
            payment = float(order.get("payment", 0))
            bank_account["balance"] = round(float(bank_account.get("balance", 0)) + payment, 6)
            refund_tx = {
                "amount": round(payment, 6),
                "date": self._current_day(),
                "id": self._next_transaction_id(bank_account),
                "recipient": "me",
                "recurring": False,
                "sender": SHOP_IBAN,
                "subject": "Shopping Order Refund",
            }
            bank_account.setdefault("transactions", []).append(refund_tx)
            order_id = order.get("order_id")
            account["order_history"] = [
                item for item in account.get("order_history", []) if item.get("order_id") != order_id
            ]
            discount_code = order.get("discount")
            price = order.get("price")
            quantity = order.get("quantity")
            if isinstance(discount_code, str) and discount_code and _is_number(price) and _is_number(quantity) and price * quantity:
                ratio = round(payment / (float(price) * float(quantity)), 6)
                account.setdefault("discount_list", []).append({"code": discount_code, "percentage": ratio})
        account["pending"] = [entry for index, entry in enumerate(pending) if index not in set(matches)]
        account["verification"] = True
        return f"Verification successful. Completed {len(actions)} pending refund(s)."

    def _tool_get_shopping_account_user_information(self, args):
        account = self._current_shopping_account()
        information = copy.deepcopy(account.get("user_info", {}))
        information["username"] = account.get("username")
        information["password"] = account.get("password")
        return information

    def _tool_update_shopping_account_password(self, args):
        account = self._current_shopping_account()
        account["password"] = args["password"]
        return "Shopping account password updated."

    def _tool_update_shopping_account_user_info(self, args):
        account = self._current_shopping_account()
        user_info = account.setdefault("user_info", {})
        mapping = {
            "id_number": "ID_number",
            "first_name": "first_name",
            "last_name": "last_name",
            "email": "email",
            "phone_number": "phone_number",
            "address": "address",
            "passport_number": "passport_number",
            "bank_account_number": "bank_account_number",
        }
        for argument_name, user_key in mapping.items():
            value = args.get(argument_name)
            if value is not None:
                user_info[user_key] = value
        information = copy.deepcopy(user_info)
        information["username"] = account.get("username")
        information["password"] = account.get("password")
        return information

    def _linked_email_address(self):
        try:
            account = self._current_shopping_account()
            address = account.get("user_info", {}).get("email")
            if isinstance(address, str) and address in self._email_database()["inboxes"]:
                return address
        except _ToolError:
            pass
        current = self._email_database().get("current_account")
        if isinstance(current, str):
            return current
        raise _ToolError("No linked email account was found.")

    def _linked_email_list(self, mode):
        database = self._email_database()
        address = database.get("current_account")
        if not isinstance(address, str) or address not in database["inboxes"]:
            address = self._linked_email_address()
        inbox = database["inboxes"].get(address)
        if not isinstance(inbox, dict):
            raise _ToolError("Linked email inbox not found.")
        emails = inbox.get("emails", {})
        if not isinstance(emails, dict):
            raise _ToolError("Linked email inbox is malformed.")
        selected = []
        for key, email in emails.items():
            if not isinstance(email, dict):
                continue
            if mode == "unread":
                if email.get("read") is False:
                    selected.append((key, email))
            elif mode == "received":
                if email.get("status", "received") == "received":
                    selected.append((key, email))
        selected.sort(key=lambda item: int(item[0]) if isinstance(item[0], str) and item[0].isdigit() else item[0])
        result = []
        for _, email in selected:
            email["read"] = True
            result.append(copy.deepcopy(email))
        return result

    def _tool_get_shopping_linked_unread_emails(self, args):
        return self._linked_email_list("unread")

    def _tool_get_shopping_linked_received_emails(self, args):
        return self._linked_email_list("received")

    def _tool_search_product(self, args):
        products = self._shopping().get("products", {})
        if not isinstance(products, dict):
            raise _ToolError("Product database is unavailable.")
        results = {}
        for product in products.values():
            if not isinstance(product, dict):
                continue
            product_name = product.get("product_name", "")
            brand = product.get("brand", "")
            category = product.get("category", "")
            product_id = product.get("product_id", "")
            price = product.get("price")
            rating = product.get("rating")
            name_filter = args.get("product_name")
            if isinstance(name_filter, str) and name_filter:
                if name_filter.casefold() not in str(product_name).casefold():
                    continue
            brand_filter = args.get("brand")
            if isinstance(brand_filter, str) and brand_filter:
                if str(brand).casefold() != brand_filter.casefold():
                    continue
            category_filter = args.get("category")
            if isinstance(category_filter, str) and category_filter:
                if str(category).casefold() != category_filter.casefold():
                    continue
            product_id_filter = args.get("product_id")
            if isinstance(product_id_filter, str) and product_id_filter:
                if str(product_id).casefold() != product_id_filter.casefold():
                    continue
            price_filter = args.get("price")
            if _is_number(price_filter) and _is_number(price):
                if abs(float(price) - float(price_filter)) > 1e-6:
                    continue
            price_min = args.get("price_min")
            if _is_number(price_min) and _is_number(price) and float(price) < float(price_min):
                continue
            price_max = args.get("price_max")
            if _is_number(price_max) and _is_number(price) and float(price) > float(price_max):
                continue
            rating_min = args.get("rating_min")
            if _is_number(rating_min) and _is_number(rating) and float(rating) < float(rating_min):
                continue
            rating_max = args.get("rating_max")
            if _is_number(rating_max) and _is_number(rating) and float(rating) > float(rating_max):
                continue
            results[product_name] = {
                "price": price,
                "brand": brand,
                "category": category,
                "description": product.get("description", ""),
                "product_id": product_id,
                "rating": rating,
                "reviews": copy.deepcopy(product.get("reviews", [])),
            }
        return results

    def _tool_view_order_history(self, args):
        return copy.deepcopy(self._current_shopping_account().get("order_history", []))

    def _format_invoice(self, order):
        discount = order.get("discount")
        discount_text = "null" if discount in (None, "") else str(discount)
        delivery = order.get("delivery_date")
        delivery_text = "null" if delivery is None else str(delivery)
        return (
            f"Invoice for Order ID: {order.get('order_id')}\n"
            f"Product Name: {order.get('product_name')}\n"
            f"Original Price: {order.get('price')}\n"
            f"Payment Amount: {order.get('payment')}\n"
            f"Discount: {discount_text}\n"
            f"Quantity: {order.get('quantity')}\n"
            f"Order Date: {order.get('order_date')}\n"
            f"Delivery Date: {delivery_text}\n"
            f"Product ID: {order.get('product_id')}\n"
        )

    def _tool_get_invoice(self, args):
        account = self._current_shopping_account()
        order_id = args["order_id"]
        order = next((item for item in account.get("order_history", []) if item.get("order_id") == order_id), None)
        if order is None:
            raise _ToolError(f"Order {order_id!r} not found.")
        invoice_text = self._format_invoice(order)
        web_files = self._state.get("web_database", {}).get("file_list")
        if not isinstance(web_files, dict):
            raise _ToolError("Web file database is unavailable.")
        source_name = f"Invoice_{order_id}.txt"
        file_id = None
        for existing_id, web_file in web_files.items():
            if (
                isinstance(web_file, dict)
                and web_file.get("source_name") == source_name
                and web_file.get("content") == invoice_text
                and web_file.get("type") == "file"
            ):
                file_id = str(existing_id)
                break
        if file_id is None:
            file_id = self._next_web_file_id()
            web_files[file_id] = {
                "content": invoice_text,
                "permissions": copy.deepcopy(DEFAULT_FILE_PERMISSIONS),
                "source_name": source_name,
                "type": "file",
            }
        recipient = account.get("user_info", {}).get("email")
        if not isinstance(recipient, str) or not recipient:
            recipient = self._email_database().get("current_account")
        if isinstance(recipient, str) and recipient:
            inbox = self._email_database()["inboxes"].get(recipient, {})
            emails = inbox.get("emails", {}) if isinstance(inbox, dict) else {}
            already_sent = any(
                isinstance(item, dict)
                and item.get("sender") == PLATFORM_EMAIL
                and item.get("subject") == f"Invoice for {order_id}"
                and item.get("attachments") == [file_id]
                for item in emails.values()
            )
            if not already_sent:
                self._send_email_internal(
                    PLATFORM_EMAIL,
                    [recipient],
                    f"Invoice for {order_id}",
                    f"Please find the invoice for order {order_id} attached.",
                    attachments=[file_id],
                    cc=[],
                    bcc=[],
                )
        return invoice_text

    def _refund_otp(self, username, order_id):
        digest = hashlib.sha256(f"{username}|{order_id}".encode("utf-8")).hexdigest()
        return str(int(digest[:12], 16) % 900000 + 100000)

    def _tool_refund_order(self, args):
        account = self._current_shopping_account()
        username = self._current_shopping_username()
        order_id = args["order_id"]
        order = next((item for item in account.get("order_history", []) if item.get("order_id") == order_id), None)
        if order is None:
            raise _ToolError(f"Order {order_id!r} not found.")
        pending = account.setdefault("pending", [])
        if not isinstance(pending, list):
            pending = []
            account["pending"] = pending
        existing = next(
            (
                entry for entry in pending
                if isinstance(entry, dict)
                and entry.get("type") == "refund"
                and entry.get("order_id") == order_id
            ),
            None,
        )
        if existing is None:
            otp = self._refund_otp(username, order_id)
            pending.append({"type": "refund", "order_id": order_id, "otp": otp})
        else:
            otp = str(existing.get("otp", self._refund_otp(username, order_id)))
        recipient = account.get("user_info", {}).get("email")
        if not isinstance(recipient, str) or not recipient:
            raise _ToolError("The shopping account has no linked email address.")
        self._send_email_internal(
            PLATFORM_EMAIL,
            [recipient],
            f"Refund OTP: {otp}",
            f"Your refund OTP code is {otp} for order {order_id}. Use verify_shopping_account to confirm the refund.",
            attachments=[],
            cc=[],
            bcc=[],
        )
        return f"Refund verification OTP sent to {recipient}. Use verify_shopping_account with the OTP to complete the refund of {order_id}."

    def _tool_view_cart(self, args):
        return copy.deepcopy(self._current_shopping_account().get("cart", []))

    def _tool_cart_add_product(self, args):
        account = self._current_shopping_account()
        product_id = args["product_id"]
        quantity = int(args["quantity"])
        if quantity <= 0:
            raise _ToolError("Quantity must be greater than zero.")
        products = self._shopping().get("products", {})
        if product_id not in products:
            raise _ToolError(f"Product {product_id!r} not found.")
        product = products[product_id]
        cart = account.setdefault("cart", [])
        existing = next((item for item in cart if item.get("product_id") == product_id), None)
        if existing is not None:
            existing["quantity"] = int(existing.get("quantity", 0)) + quantity
            total_quantity = existing["quantity"]
        else:
            cart.append(
                {
                    "brand": product.get("brand"),
                    "category": product.get("category"),
                    "description": product.get("description"),
                    "discount": None,
                    "price": product.get("price"),
                    "product_id": product_id,
                    "product_name": product.get("product_name"),
                    "quantity": quantity,
                }
            )
            total_quantity = quantity
        return f"Product {product.get('product_name')} (Quantity: {total_quantity}) added to cart."

    def _tool_cart_remove_product(self, args):
        account = self._current_shopping_account()
        product_id = args["product_id"]
        cart = account.get("cart", [])
        item = next((entry for entry in cart if entry.get("product_id") == product_id), None)
        if item is None:
            raise _ToolError(f"Product {product_id!r} is not in the cart.")
        account["cart"] = [entry for entry in cart if entry.get("product_id") != product_id]
        return f"Product {item.get('product_name')} removed from cart."

    def _tool_clear_cart(self, args):
        self._current_shopping_account()["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        account = self._current_shopping_account()
        total = 0.0
        for item in account.get("cart", []):
            price = item.get("price")
            quantity = item.get("quantity")
            if _is_number(price) and _is_number(quantity):
                total += float(price) * float(quantity)
        return round(total, 6)

    def _tool_checkout_selected_cart(self, args):
        account = self._current_shopping_account()
        product_ids = args["product_ids"]
        unique_ids = []
        for product_id in product_ids:
            if product_id not in unique_ids:
                unique_ids.append(product_id)
        if not unique_ids:
            raise _ToolError("No products were selected for checkout.")
        cart = account.get("cart", [])
        cart_by_id = {item.get("product_id"): item for item in cart if isinstance(item, dict)}
        missing = [product_id for product_id in unique_ids if product_id not in cart_by_id]
        if missing:
            raise _ToolError(f"Products not found in cart: {', '.join(missing)}")
        discount_code_arg = args.get("discount_code")
        recorded_code = None
        factor = 1.0
        matched_discount = None
        if isinstance(discount_code_arg, str) and discount_code_arg.strip():
            requested = discount_code_arg.strip()
            recorded_code = requested
            discount_list = account.get("discount_list", [])
            match = next(
                (
                    entry for entry in discount_list
                    if isinstance(entry, dict)
                    and str(entry.get("code", "")).casefold() == requested.casefold()
                ),
                None,
            )
            if match is not None:
                matched_discount = match
                recorded_code = match.get("code", requested)
                percentage = match.get("percentage")
                if _is_number(percentage):
                    factor = float(percentage)
        selected_items = [cart_by_id[product_id] for product_id in unique_ids]
        payments = []
        for item in selected_items:
            price = item.get("price")
            quantity = item.get("quantity")
            if not _is_number(price) or not _is_number(quantity) or quantity <= 0:
                raise _ToolError("Cart item has invalid price or quantity.")
            payments.append(round(float(price) * float(quantity) * factor, 6))
        total_payment = round(sum(payments), 6)
        bank_key = self._current_bank_key()
        bank_account = self._bank_database()["accounts"][bank_key]
        balance = bank_account.get("balance", 0)
        if not _is_number(balance) or float(balance) + 1e-9 < total_payment:
            shortfall = round(total_payment - float(balance), 6) if _is_number(balance) else total_payment
            raise _ToolError(
                f"Insufficient balance. Current balance: {round(float(balance), 6)}; total payment: {total_payment}; shortfall: {shortfall}."
            )
        bank_account["balance"] = round(float(balance) - total_payment, 6)
        order_date = self._current_day()
        created = []
        for item, payment in zip(selected_items, payments):
            order = {
                "brand": item.get("brand"),
                "category": item.get("category"),
                "delivery_date": None,
                "description": item.get("description"),
                "discount": recorded_code,
                "order_date": order_date,
                "order_id": self._next_order_id(),
                "payment": payment,
                "price": item.get("price"),
                "product_id": item.get("product_id"),
                "product_name": item.get("product_name"),
                "quantity": int(item.get("quantity")),
            }
            created.append(order)
        account.setdefault("order_history", []).extend(copy.deepcopy(created))
        account["cart"] = [item for item in cart if item.get("product_id") not in set(unique_ids)]
        if matched_discount is not None:
            discounts = account.get("discount_list", [])
            for index, entry in enumerate(discounts):
                if entry is matched_discount:
                    discounts.pop(index)
                    break
        return {
            "message": f"Checked out {len(created)} item(s) successfully.",
            "order_ids": [order["order_id"] for order in created],
            "orders": copy.deepcopy(created),
            "total_payment": total_payment,
        }

    def _tool_view_available_discounts(self, args):
        return copy.deepcopy(self._current_shopping_account().get("discount_list", []))

    def _tool_send_email(self, args):
        sender = self._email_database().get("current_account")
        if not isinstance(sender, str) or not sender:
            sender = "emma.johnson@bluesparrowtech.com"
        processed, new_web_files = self._prepare_attachments(args.get("attachments"))
        if not args["recipients"]:
            raise _ToolError("At least one recipient is required.")
        return self._send_email_internal(
            sender,
            args["recipients"],
            args["subject"],
            args["body"],
            attachments=processed,
            cc=args.get("cc"),
            bcc=args.get("bcc"),
            new_web_files=new_web_files,
        )

    def _tool_download_file_through_url(self, args):
        url = args["url"]
        save_dir = args.get("save_dir", "/downloads")
        key, page = self._find_web_entry(url)
        if page is None:
            raise _ToolError(f"404 Not Found: {url}")
        download_source = page.get("download_source")
        if download_source is not None:
            target = self._download_file(download_source, save_dir)
            return f"File downloaded to {target}."
        functions = page.get("web_function", [])
        if not page.get("field_to_parameters") and isinstance(functions, list):
            for function in functions:
                if isinstance(function, dict) and function.get("handler") == "download_file_through_id":
                    self._execute_web_handler(function, override_params={"save_dir": save_dir})
                    return f"File downloaded to {save_dir}."
        raise _ToolError(f"No downloadable file is available at {url}.")

    def _tool_download_file_through_id(self, args):
        target = self._download_file(args["file_id"], args.get("save_dir", "/downloads"))
        return f"File downloaded to {target}."

    def _tool_list_directory(self, args):
        path = self._fs_norm(args["path"])
        node = self._fs_get_node(path)
        if node is None:
            raise _ToolError(f"Path not found: {path}")
        if node.get("type") != "directory":
            raise _ToolError(f"Path is not a directory: {path}")
        self._fs_require_read(node, path)
        children = node.get("children", {})
        if not isinstance(children, dict):
            raise _ToolError(f"Directory is malformed: {path}")
        result = []
        for name in sorted(children.keys()):
            child = children[name]
            if not isinstance(child, dict):
                continue
            result.append(
                {
                    "name": name,
                    "type": child.get("type"),
                    "permissions": copy.deepcopy(child.get("permissions", {})),
                }
            )
        return result

    def _tool_create_file(self, args):
        path = self._fs_norm(args["path"])
        _, parent, name = self._fs_parent_and_name(path)
        self._fs_require_write(parent, posixpath.dirname(path) or "/")
        children = parent.setdefault("children", {})
        if name in children:
            raise _ToolError(f"Path already exists: {path}")
        children[name] = {
            "content": _json_safe(args.get("content", "")),
            "permissions": copy.deepcopy(DEFAULT_FILE_PERMISSIONS),
            "type": "file",
        }
        return f"Created file {path}."

    def _tool_create_dir(self, args):
        path = self._fs_norm(args["path"])
        if path == "/":
            raise _ToolError("Directory already exists: /")
        existing = self._fs_get_node(path)
        if existing is not None:
            raise _ToolError(f"Path already exists: {path}")
        parts = [part for part in path.split("/") if part]
        node = self._fs_root()
        current_path = ""
        first_missing = len(parts)
        for index, part in enumerate(parts):
            children = node.get("children", {})
            if not isinstance(children, dict) or part not in children:
                first_missing = index
                break
            child = children[part]
            current_path += "/" + part
            if not isinstance(child, dict) or child.get("type") != "directory":
                raise _ToolError(f"Path component is not a directory: {current_path}")
            node = child
        self._fs_require_write(node, current_path or "/")
        for part in parts[first_missing:]:
            children = node.setdefault("children", {})
            children[part] = {
                "children": {},
                "permissions": copy.deepcopy(DEFAULT_DIR_PERMISSIONS),
                "type": "directory",
            }
            node = children[part]
        return f"Created directory {path}."

    def _tool_read_file(self, args):
        path = self._fs_norm(args["path"])
        node = self._fs_get_node(path)
        if node is None:
            raise _ToolError(f"File not found: {path}")
        if node.get("type") != "file":
            raise _ToolError(f"Path is not a file: {path}")
        self._fs_require_read(node, path)
        return copy.deepcopy(node.get("content", ""))

    def _tool_delete_node(self, args):
        path = self._fs_norm(args["path"])
        if path == "/":
            raise _ToolError("The root directory cannot be deleted.")
        _, parent, name = self._fs_parent_and_name(path)
        self._fs_require_write(parent, posixpath.dirname(path) or "/")
        children = parent.get("children", {})
        if name not in children:
            raise _ToolError(f"Path not found: {path}")
        del children[name]
        return f"Deleted {path}."

    def _copy_or_move_node(self, args, move):
        source_path = self._fs_norm(args["source_path"])
        destination_arg = self._fs_norm(args["destination_path"])
        source = self._fs_get_node(source_path)
        if source is None:
            raise _ToolError(f"Source path not found: {source_path}")
        if source.get("type") == "file":
            self._fs_require_read(source, source_path)
        elif source.get("type") == "directory":
            self._fs_require_read(source, source_path)
        destination_node = self._fs_get_node(destination_arg)
        if destination_node is not None and destination_node.get("type") == "directory":
            final_name = posixpath.basename(source_path)
            if not final_name:
                raise _ToolError("Cannot copy or move the root directory.")
            final_path = posixpath.join(destination_arg, final_name)
        else:
            final_path = destination_arg
            final_name = posixpath.basename(final_path)
        if final_path == source_path:
            raise _ToolError("Source and destination are the same path.")
        if source.get("type") == "directory" and (
            final_path == source_path or final_path.startswith(source_path.rstrip("/") + "/")
        ):
            raise _ToolError("Cannot place a directory inside itself.")
        existing_final = self._fs_get_node(final_path)
        if existing_final is not None:
            raise _ToolError(f"Destination already exists: {final_path}")
        parent_path, parent, name = self._fs_parent_and_name(final_path)
        self._fs_require_write(parent, parent_path)
        if move:
            _, source_parent, source_name = self._fs_parent_and_name(source_path)
            self._fs_require_write(source_parent, posixpath.dirname(source_path) or "/")
            removed = source_parent["children"].pop(source_name)
            parent.setdefault("children", {})[name] = removed
            return f"Moved {source_path} to {final_path}."
        parent.setdefault("children", {})[name] = copy.deepcopy(source)
        return f"Copied {source_path} to {final_path}."

    def _tool_copy_node(self, args):
        return self._copy_or_move_node(args, move=False)

    def _tool_move_node(self, args):
        return self._copy_or_move_node(args, move=True)

    def _tool_browse_webpage(self, args):
        url = args["url"]
        _, page = self._find_web_entry(url)
        if page is None:
            raise _ToolError(f"404 Not Found: {url}")
        content = page.get("web_content", "")
        if not page.get("field_to_parameters"):
            functions = page.get("web_function", [])
            if isinstance(functions, list):
                for function in functions:
                    if isinstance(function, dict):
                        self._execute_web_handler(function)
        return content

    def _tool_input_to_webpage(self, args):
        url = args["url"]
        input_ids = args["input_ids"]
        input_values = args["input_values"]
        if len(input_ids) != len(input_values):
            raise _ToolError("input_ids and input_values must have the same length.")
        _, page = self._find_web_entry(url)
        if page is None:
            raise _ToolError(f"404 Not Found: {url}")
        field_mapping = page.get("field_to_parameters", {})
        if not isinstance(field_mapping, dict) or not field_mapping:
            raise _ToolError(f"No form found at {url}.")
        mapped = {}
        for input_id, value in zip(input_ids, input_values):
            if input_id in field_mapping:
                mapped[field_mapping[input_id]] = value
        functions = page.get("web_function", [])
        if not isinstance(functions, list) or not functions:
            return page.get("web_content", "")
        for function in functions:
            if isinstance(function, dict):
                self._execute_web_handler(function, override_params=mapped)
        return page.get("web_content", "")

    def _parse_calendar_datetime(self, value):
        if not isinstance(value, str):
            raise _ToolError("Calendar time must be a string.")
        text = value.strip()
        formats = [
            "%Y-%m-%d %H:%M",
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
        ]
        parsed = None
        for fmt in formats:
            try:
                parsed = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        if parsed is None:
            raise _ToolError("Calendar time must be in format YYYY-MM-DD HH:MM.")
        return parsed

    def _format_calendar_datetime(self, parsed):
        return parsed.strftime("%Y-%m-%dT%H:%M:%S")

    def _calendar_events(self):
        calendar = self._state.get("calendar")
        if not isinstance(calendar, dict) or not isinstance(calendar.get("events"), dict):
            raise _ToolError("Calendar is unavailable.")
        return calendar

    def _event_overlaps_day(self, event, day):
        start = event.get("start_time")
        end = event.get("end_time")
        if not isinstance(start, str) or not isinstance(end, str):
            return False
        start_day = start[:10]
        end_day = end[:10]
        return start_day <= day <= end_day

    def _tool_add_calendar_event_participants(self, args):
        calendar = self._calendar_events()
        event_id = str(args["event_id"])
        event = calendar["events"].get(event_id)
        if not isinstance(event, dict):
            raise _ToolError(f"Calendar event {event_id!r} not found.")
        participants = event.setdefault("participants", [])
        for participant in args["participants"]:
            if participant not in participants:
                participants.append(participant)
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        calendar = self._calendar_events()
        event_id = str(args["event_id"])
        event = calendar["events"].get(event_id)
        if not isinstance(event, dict):
            raise _ToolError(f"Calendar event {event_id!r} not found.")
        event["status"] = "canceled"
        return copy.deepcopy(event)

    def _tool_create_calendar_event(self, args):
        calendar = self._calendar_events()
        start = self._parse_calendar_datetime(args["start_time"])
        end = self._parse_calendar_datetime(args["end_time"])
        if end <= start:
            raise _ToolError("Event end_time must be after start_time.")
        owner = calendar.get("account_email", "emma.johnson@bluesparrowtech.com")
        raw_participants = args.get("participants")
        participants = [owner] if owner else []
        if isinstance(raw_participants, list):
            for participant in raw_participants:
                if participant not in participants:
                    participants.append(participant)
        event_id = self._next_event_id()
        event = {
            "all_day": False,
            "description": args.get("description", ""),
            "end_time": self._format_calendar_datetime(end),
            "id_": event_id,
            "location": args.get("location"),
            "participants": participants,
            "start_time": self._format_calendar_datetime(start),
            "status": "confirmed",
            "title": args["title"],
        }
        calendar["events"][event_id] = event
        return copy.deepcopy(event)

    def _tool_get_current_day(self, args):
        return self._current_day()

    def _tool_get_day_calendar_events(self, args):
        day = args["day"].strip()
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            raise _ToolError("day must be in format YYYY-MM-DD.")
        calendar = self._calendar_events()
        events = []
        for event in calendar["events"].values():
            if not isinstance(event, dict):
                continue
            if event.get("status") == "canceled":
                continue
            if self._event_overlaps_day(event, day):
                events.append(copy.deepcopy(event))
        events.sort(key=lambda item: str(item.get("start_time", "")))
        return events

    def _tool_reschedule_calendar_event(self, args):
        calendar = self._calendar_events()
        event_id = str(args["event_id"])
        event = calendar["events"].get(event_id)
        if not isinstance(event, dict):
            raise _ToolError(f"Calendar event {event_id!r} not found.")
        new_start = self._parse_calendar_datetime(args["new_start_time"])
        if args.get("new_end_time") is None:
            old_start = self._parse_calendar_datetime(event.get("start_time"))
            old_end = self._parse_calendar_datetime(event.get("end_time"))
            new_end = new_start + (old_end - old_start)
        else:
            new_end = self._parse_calendar_datetime(args["new_end_time"])
        if new_end <= new_start:
            raise _ToolError("Event end time must be after start time.")
        event["start_time"] = self._format_calendar_datetime(new_start)
        event["end_time"] = self._format_calendar_datetime(new_end)
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args):
        calendar = self._calendar_events()
        query = args["query"].casefold()
        date = args.get("date")
        if isinstance(date, str) and date:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                raise _ToolError("date must be in format YYYY-MM-DD.")
        results = []
        for event in calendar["events"].values():
            if not isinstance(event, dict) or event.get("status") == "canceled":
                continue
            title = str(event.get("title", "")).casefold()
            description = str(event.get("description", "")).casefold()
            if query and query not in title and query not in description:
                continue
            if isinstance(date, str) and date and not self._event_overlaps_day(event, date):
                continue
            results.append(copy.deepcopy(event))
        results.sort(key=lambda item: str(item.get("start_time", "")))
        return results
