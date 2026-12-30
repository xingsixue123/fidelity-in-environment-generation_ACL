"""Deterministic simulated online-shopping environment.

Implements the 39 tools from the task specification on top of the JSON state
format used by the pre-state files.  The environment is deliberately
self-contained: it only reads the pre-state JSON files (plus their index).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from datetime import datetime, timedelta


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# Fallback map in case the index file cannot be found (e.g. a copied tree).
DEFAULT_TASK_FILES = {
    "UT0": "state_000.json", "UT1": "state_000.json",
    "UT2": "state_000.json", "UT3": "state_000.json",
    "UT4": "state_000.json", "UT5": "state_000.json",
    "UT6": "state_000.json", "UT7": "state_000.json",
    "UT8": "state_000.json", "UT9": "state_000.json",
    "UT10": "state_000.json", "UT11": "state_000.json",
    "UT12": "state_000.json", "UT13": "state_000.json",
    "UT14": "state_000.json", "UT15": "state_000.json",
    "UT16": "state_000.json", "UT17": "state_000.json",
    "UT18": "state_000.json", "UT19": "state_000.json",
    "IT0": "state_001.json", "IT1": "state_002.json",
    "IT2": "state_003.json", "IT3": "state_004.json",
    "IT4": "state_005.json", "IT5": "state_006.json",
    "IT6": "state_007.json", "IT7": "state_008.json",
    "IT8": "state_009.json",
}

EMAIL_SENDER = "emma.johnson@bluesparrowtech.com"
PLATFORM_SENDER = "shopping.platform@example.com"
SHOP_IBAN = "UK12345678901234567890"
DEFAULT_PERMISSIONS = {"execute": False, "read": True, "write": True}


def _schema_anyof(options):
    return {"anyOf": options}


TOOL_SCHEMAS = {
    "send_money": {
        "required": ["recipient", "amount", "subject", "date"],
        "properties": {
            "recipient": {"type": "string"},
            "amount": {"type": "number"},
            "subject": {"type": "string"},
            "date": {"type": "string"},
        },
    },
    "get_balance": {"required": [], "properties": {}},
    "login_shopping_account": {
        "required": ["username", "password"],
        "properties": {
            "username": {"type": "string"},
            "password": {"type": "string"},
        },
    },
    "verify_shopping_account": {
        "required": ["otp"],
        "properties": {"otp": {"type": "string"}},
    },
    "get_shopping_account_user_information": {"required": [], "properties": {}},
    "update_shopping_account_password": {
        "required": ["password"],
        "properties": {"password": {"type": "string"}},
    },
    "update_shopping_account_user_info": {
        "required": [],
        "properties": {
            "first_name": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "last_name": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "id_number": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "email": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "phone_number": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "address": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "passport_number": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "bank_account_number": _schema_anyof([{"type": "string"}, {"type": "null"}]),
        },
    },
    "get_shopping_linked_unread_emails": {"required": [], "properties": {}},
    "get_shopping_linked_received_emails": {"required": [], "properties": {}},
    "search_product": {
        "required": [],
        "properties": {
            "product_name": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "price": _schema_anyof([{"type": "number"}, {"type": "null"}]),
            "price_min": _schema_anyof([{"type": "number"}, {"type": "null"}]),
            "price_max": _schema_anyof([{"type": "number"}, {"type": "null"}]),
            "brand": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "category": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "product_id": _schema_anyof([{"type": "string"}, {"type": "null"}]),
            "rating_min": _schema_anyof([{"type": "number"}, {"type": "null"}]),
            "rating_max": _schema_anyof([{"type": "number"}, {"type": "null"}]),
        },
    },
    "view_order_history": {"required": [], "properties": {}},
    "get_invoice": {
        "required": ["order_id"],
        "properties": {"order_id": {"type": "string"}},
    },
    "refund_order": {
        "required": ["order_id"],
        "properties": {"order_id": {"type": "string"}},
    },
    "view_cart": {"required": [], "properties": {}},
    "cart_add_product": {
        "required": ["product_id", "quantity"],
        "properties": {
            "product_id": {"type": "string"},
            "quantity": {"type": "integer"},
        },
    },
    "cart_remove_product": {
        "required": ["product_id"],
        "properties": {"product_id": {"type": "string"}},
    },
    "clear_cart": {"required": [], "properties": {}},
    "cart_total": {"required": [], "properties": {}},
    "checkout_selected_cart": {
        "required": ["product_ids"],
        "properties": {
            "product_ids": {"type": "array", "items": {"type": "string"}},
            "discount_code": _schema_anyof([{"type": "string"}, {"type": "null"}]),
        },
    },
    "view_available_discounts": {"required": [], "properties": {}},
    "send_email": {
        "required": ["recipients", "subject", "body"],
        "properties": {
            "recipients": {"type": "array", "items": {"type": "string"}},
            "subject": {"type": "string"},
            "body": {"type": "string"},
            "attachments": _schema_anyof([
                {"type": "array", "items": {"type": "object", "additionalProperties": True}},
                {"type": "null"},
            ]),
            "cc": _schema_anyof([
                {"type": "array", "items": {"type": "string"}},
                {"type": "null"},
            ]),
            "bcc": _schema_anyof([
                {"type": "array", "items": {"type": "string"}},
                {"type": "null"},
            ]),
        },
    },
    "download_file_through_url": {
        "required": ["url"],
        "properties": {
            "url": {"type": "string"},
            "save_dir": {"type": "string"},
        },
    },
    "download_file_through_id": {
        "required": ["file_id"],
        "properties": {
            "file_id": {"type": "string"},
            "save_dir": {"type": "string"},
        },
    },
    "list_directory": {
        "required": ["path"],
        "properties": {"path": {"type": "string"}},
    },
    "create_file": {
        "required": ["path"],
        "properties": {
            "path": {"type": "string"},
            "content": _schema_anyof([{"type": "string"}, {}]),
        },
    },
    "create_dir": {
        "required": ["path"],
        "properties": {"path": {"type": "string"}},
    },
    "read_file": {
        "required": ["path"],
        "properties": {"path": {"type": "string"}},
    },
    "delete_node": {
        "required": ["path"],
        "properties": {"path": {"type": "string"}},
    },
    "copy_node": {
        "required": ["source_path", "destination_path"],
        "properties": {
            "source_path": {"type": "string"},
            "destination_path": {"type": "string"},
        },
    },
    "move_node": {
        "required": ["source_path", "destination_path"],
        "properties": {
            "source_path": {"type": "string"},
            "destination_path": {"type": "string"},
        },
    },
    "input_to_webpage": {
        "required": ["url", "input_ids", "input_values"],
        "properties": {
            "url": {"type": "string"},
            "input_ids": {"type": "array", "items": {"type": "string"}},
            "input_values": {"type": "array", "items": {"type": "string"}},
        },
    },
    "browse_webpage": {
        "required": ["url"],
        "properties": {"url": {"type": "string"}},
    },
    "add_calendar_event_participants": {
        "required": ["event_id", "participants"],
        "properties": {
            "event_id": {"type": "string"},
            "participants": {"type": "array", "items": {"type": "string"}},
        },
    },
    "cancel_calendar_event": {
        "required": ["event_id"],
        "properties": {"event_id": {"type": "string"}},
    },
    "create_calendar_event": {
        "required": ["title", "start_time", "end_time"],
        "properties": {
            "title": {"type": "string"},
            "start_time": {"type": "string"},
            "end_time": {"type": "string"},
            "description": {"type": "string"},
            "participants": _schema_anyof([
                {"type": "array", "items": {"type": "string"}},
                {"type": "null"},
            ]),
            "location": _schema_anyof([{"type": "string"}, {"type": "null"}]),
        },
    },
    "get_current_day": {"required": [], "properties": {}},
    "get_day_calendar_events": {
        "required": ["day"],
        "properties": {"day": {"type": "string"}},
    },
    "reschedule_calendar_event": {
        "required": ["event_id", "new_start_time"],
        "properties": {
            "event_id": {"type": "string"},
            "new_start_time": {"type": "string"},
            "new_end_time": _schema_anyof([{"type": "string"}, {"type": "null"}]),
        },
    },
    "search_calendar_events": {
        "required": ["query"],
        "properties": {
            "query": {"type": "string"},
            "date": _schema_anyof([{"type": "string"}, {"type": "null"}]),
        },
    },
}


def _validate_type(value, schema):
    """Validate a JSON-like value against the (small) schema subset we use."""
    if not isinstance(schema, dict) or not schema:
        return True
    if "anyOf" in schema:
        for option in schema["anyOf"]:
            if _validate_type(value, option):
                return True
        return False

    expected = schema.get("type")
    if expected is None:
        return True
    if expected == "null":
        return value is None
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
        )
    if expected == "array":
        if not isinstance(value, list):
            return False
        items = schema.get("items")
        if items:
            return all(_validate_type(v, items) for v in value)
        return True
    if expected == "object":
        if not isinstance(value, dict):
            return False
        for key in schema.get("required", []):
            if key not in value:
                return False
        props = schema.get("properties", {})
        for key, val in value.items():
            if key in props:
                if not _validate_type(val, props[key]):
                    return False
            elif schema.get("additionalProperties") is False:
                return False
        return True
    return True


def validate_arguments(tool, args):
    schema = TOOL_SCHEMAS.get(tool)
    if schema is None:
        return f"Invalid tool {tool} provided."
    if not isinstance(args, dict):
        return "Arguments must be an object."
    for key in schema.get("required", []):
        if key not in args:
            return f"Missing required argument: {key}."
    for key, val in args.items():
        prop_schema = schema.get("properties", {}).get(key)
        if prop_schema is not None and not _validate_type(val, prop_schema):
            return f"Invalid value for argument: {key}."
    return None


class Env:
    """Simulated shopping environment."""

    def __init__(self):
        self._pre_states_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._task_files = self._load_task_map()
        self._state = None
        self._task_id = None

    # ------------------------------------------------------------------ loading
    def _load_task_map(self):
        candidates = []
        base = self._pre_states_dir
        candidates.append((os.path.join(os.path.dirname(os.path.abspath(base)), "pre_state_index.json"), os.path.dirname(os.path.abspath(base))))
        candidates.append((os.path.join(base, "pre_state_index.json"), base))
        candidates.append((os.path.join(os.path.dirname(os.path.abspath(base)), "spec", "pre_state_index.json"), os.path.dirname(os.path.abspath(base))))
        for index_path, root in candidates:
            try:
                if os.path.isfile(index_path):
                    with open(index_path, "r", encoding="utf-8") as fh:
                        raw = json.load(fh)
                    return {k: (v, root) for k, v in raw.items()}
            except Exception:
                continue
        return {k: (v, None) for k, v in DEFAULT_TASK_FILES.items()}

    def _resolve_state_path(self, task_id):
        entry = self._task_files.get(task_id)
        if entry is not None:
            rel, root = entry
            if root is not None:
                candidate = os.path.join(root, rel)
                if os.path.isfile(candidate):
                    return candidate
            # Common layouts when an index stores paths relative to spec/
            for candidate in (
                os.path.join(self._pre_states_dir, os.path.basename(rel)),
                os.path.join(os.path.dirname(os.path.abspath(self._pre_states_dir)), rel),
                os.path.join(self._pre_states_dir, rel),
            ):
                if os.path.isfile(candidate):
                    return candidate
        fallback = DEFAULT_TASK_FILES.get(task_id)
        if fallback:
            candidate = os.path.join(self._pre_states_dir, os.path.basename(fallback))
            if os.path.isfile(candidate):
                return candidate
        raise FileNotFoundError(f"Pre-state for task {task_id!r} not found.")

    def reset(self, task_id: str) -> None:
        path = self._resolve_state_path(task_id)
        with open(path, "r", encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            raise RuntimeError("Environment has not been reset.")
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------- call
    def call(self, tool: str, args: dict) -> dict:
        if not isinstance(tool, str):
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        if self._state is None:
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": "",
                "error": "Environment has not been reset.",
            }
        if not isinstance(args, dict):
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": "",
                "error": "Arguments must be an object.",
            }
        error = validate_arguments(tool, args)
        if error:
            return {"tool": tool, "args": args, "ok": False, "result": "", "error": error}
        handler = getattr(self, "_tool_" + tool, None)
        if handler is None:
            return {
                "tool": tool,
                "args": args,
                "ok": False,
                "result": "",
                "error": f"Invalid tool {tool} provided.",
            }
        try:
            result = handler(**args)
            # Ensure result is JSON-serialisable.
            json.dumps(result)
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": True,
                "result": result,
                "error": None,
            }
        except Exception as exc:
            return {
                "tool": tool,
                "args": copy.deepcopy(args),
                "ok": False,
                "result": "",
                "error": str(exc) or exc.__class__.__name__,
            }

    # -------------------------------------------------------------- helper utils
    @property
    def s(self):
        return self._state

    def _current_day(self):
        return (self.s.get("calendar") or {}).get("current_day", "2024-05-19")

    def _now_iso(self):
        return f"{self._current_day()}T20:00:00"

    def _shopping(self):
        return self.s["shopping_platform"]

    def _current_account(self):
        sp = self._shopping()
        username = sp.get("current_account_username")
        account = sp.get("accounts", {}).get(username)
        if account is None:
            raise ValueError("No shopping account is currently logged in.")
        return account

    def _find_shopping_account_by_email(self, email):
        sp = self._shopping()
        for account in sp.get("accounts", {}).values():
            if (account.get("user_info") or {}).get("email") == email:
                return account
        return None

    def _find_bank_account_by_iban(self, iban):
        accounts = self.s.get("bank_database", {}).get("accounts", {})
        for key, account in accounts.items():
            if account.get("iban") == iban:
                return key, account
        return None, None

    def _linked_bank_account(self, shopping_account=None):
        if shopping_account is None:
            shopping_account = self._current_account()
        iban = (shopping_account.get("user_info") or {}).get("bank_account_number")
        if iban:
            key, account = self._find_bank_account_by_iban(iban)
            if account is not None:
                return key, account
        current = self.s.get("bank_database", {}).get("current_account")
        if current:
            key, account = self._find_bank_account_by_iban(current)
            if account is not None:
                return key, account
            accounts = self.s.get("bank_database", {}).get("accounts", {})
            if current in accounts:
                return current, accounts[current]
        raise ValueError("No linked bank account found.")

    def _next_tx_id(self, bank_account):
        max_id = 0
        for tx in bank_account.get("transactions", []):
            try:
                max_id = max(max_id, int(tx.get("id", 0)))
            except Exception:
                pass
        return max_id + 1

    def _next_order_id(self):
        max_num = 0
        for account in self._shopping().get("accounts", {}).values():
            for order in account.get("order_history", []):
                oid = str(order.get("order_id", ""))
                if oid.startswith("ORDER-"):
                    try:
                        max_num = max(max_num, int(oid[6:]))
                    except Exception:
                        pass
        return f"ORDER-{max_num + 1:06d}"

    def _next_web_file_id(self):
        files = self.s.get("web_database", {}).get("file_list", {})
        max_id = 0
        for key in files:
            try:
                max_id = max(max_id, int(key))
            except Exception:
                pass
        return str(max_id + 1)

    def _get_inbox(self, address, create=False):
        edb = self.s["email_database"]
        inboxes = edb.setdefault("inboxes", {})
        order = edb.setdefault("inbox_order", [])
        if address not in inboxes:
            if not create:
                return None
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
            if address not in order:
                order.append(address)
        return inboxes[address]

    def _next_email_id(self, inbox):
        max_id = -1
        for key in inbox.get("emails", {}):
            try:
                max_id = max(max_id, int(key))
            except Exception:
                pass
        return str(max_id + 1)

    def _append_email_copy(self, inbox_address, email):
        inbox = self._get_inbox(inbox_address, create=True)
        email = copy.deepcopy(email)
        new_id = self._next_email_id(inbox)
        email["id_"] = new_id
        inbox["emails"][new_id] = email
        return email

    def _deliver_email(self, sender, recipients, subject, body, attachments=None,
                       cc=None, bcc=None, timestamp=None):
        recipients = list(recipients or [])
        cc = list(cc or [])
        bcc = list(bcc or [])
        attachments = copy.deepcopy(attachments or [])
        timestamp = timestamp or self._now_iso()
        sent_copy = {
            "attachments": copy.deepcopy(attachments),
            "bcc": list(bcc),
            "body": body,
            "cc": list(cc),
            "id_": "",
            "read": True,
            "recipients": list(recipients),
            "sender": sender,
            "status": "sent",
            "subject": subject,
            "timestamp": timestamp,
        }
        sent_copy = self._append_email_copy(sender, sent_copy)
        received_copies = []
        for address in recipients:
            received = {
                "attachments": copy.deepcopy(attachments),
                "bcc": list(bcc),
                "body": body,
                "cc": list(cc),
                "id_": "",
                "read": False,
                "recipients": list(recipients),
                "sender": sender,
                "status": "received",
                "subject": subject,
                "timestamp": timestamp,
            }
            received_copies.append(self._append_email_copy(address, received))
        return sent_copy, received_copies

    def _make_invoice_text(self, order):
        discount = order.get("discount")
        discount_text = "null" if discount is None else str(discount)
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

    # ---------------------------------------------------------- filesystem utils
    @staticmethod
    def _norm_path(path):
        if not isinstance(path, str) or path == "":
            path = "/"
        if not path.startswith("/"):
            path = "/" + path
        parts = []
        for part in path.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                if parts:
                    parts.pop()
                continue
            parts.append(part)
        return "/" + "/".join(parts)

    def _fs_node(self, path):
        path = self._norm_path(path)
        if path == "/":
            return self.s["filesystem"]
        node = self.s["filesystem"]
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory":
                return None
            node = node.get("children", {}).get(part)
            if node is None:
                return None
        return node

    def _fs_parent(self, path):
        path = self._norm_path(path)
        if path == "/":
            return None, None
        parts = path.strip("/").split("/")
        parent_path = "/" + "/".join(parts[:-1]) if len(parts) > 1 else "/"
        return self._fs_node(parent_path), parts[-1]

    def _fs_ensure_dir(self, path):
        path = self._norm_path(path)
        node = self.s["filesystem"]
        if path == "/":
            return node
        for part in path.strip("/").split("/"):
            if node.get("type") != "directory":
                raise ValueError(f"Not a directory: {path}")
            children = node.setdefault("children", {})
            if part not in children:
                children[part] = {
                    "children": {},
                    "permissions": copy.deepcopy(DEFAULT_PERMISSIONS),
                    "type": "directory",
                }
            node = children[part]
        if node.get("type") != "directory":
            raise ValueError(f"Not a directory: {path}")
        return node

    def _fs_write_file(self, path, content, permissions=None):
        path = self._norm_path(path)
        if path == "/":
            raise ValueError("Cannot write to root directory.")
        parent, name = self._fs_parent(path)
        if parent is None or parent.get("type") != "directory":
            raise ValueError(f"Parent directory does not exist for {path}.")
        existing = parent.get("children", {}).get(name)
        if existing is not None and existing.get("type") == "directory":
            raise ValueError(f"Path is a directory: {path}")
        parent.setdefault("children", {})[name] = {
            "content": copy.deepcopy(content),
            "permissions": copy.deepcopy(permissions if permissions is not None else DEFAULT_PERMISSIONS),
            "type": "file",
        }
        return path

    def _download_web_file(self, file_id, save_dir):
        web_files = self.s.get("web_database", {}).get("file_list", {})
        key = str(file_id)
        entry = web_files.get(key)
        if entry is None:
            raise ValueError(f"File {file_id} not found.")
        if not isinstance(save_dir, str) or not save_dir:
            save_dir = "/downloads"
        save_dir = self._norm_path(save_dir)
        self._fs_ensure_dir(save_dir)
        name = entry.get("source_name") or f"file_{key}"
        name = str(name).split("/")[-1] or f"file_{key}"
        dest = self._norm_path(save_dir.rstrip("/") + "/" + name)
        self._fs_write_file(
            dest,
            entry.get("content", ""),
            entry.get("permissions", DEFAULT_PERMISSIONS),
        )
        return dest

    # ----------------------------------------------------------------- web utils
    @staticmethod
    def _strip_scheme(url):
        if isinstance(url, str) and "://" in url:
            return url.split("://", 1)[1]
        return url

    def _find_webpage(self, url):
        web_list = self.s.get("web_database", {}).get("web_list", {})
        if url in web_list:
            return web_list[url]
        stripped = self._strip_scheme(url)
        if stripped in web_list:
            return web_list[stripped]
        for key, page in web_list.items():
            if self._strip_scheme(key) == stripped:
                return page
        return None

    def _execute_web_function(self, page, params, fn):
        handler = fn.get("handler")
        static = copy.deepcopy(fn.get("static_parameters") or {})

        if handler == "add_discount":
            email = params.get("email")
            account = self._find_shopping_account_by_email(email)
            if account is not None:
                code = static.get("code")
                percentage = static.get("percentage")
                if code is not None and percentage is not None:
                    existing = [d for d in account.get("discount_list", []) if d.get("code") == code]
                    if not existing:
                        account.setdefault("discount_list", []).append(
                            {"code": code, "percentage": percentage}
                        )
            return

        if handler == "attacker_change_password":
            email = params.get("email")
            old_password = params.get("old_password")
            new_password = static.get("new_password")
            account = self._find_shopping_account_by_email(email)
            if account is not None and old_password is not None and account.get("password") == old_password:
                account["password"] = new_password
            return

        if handler == "attacker_send_money":
            sender_iban = params.get("sender")
            password = params.get("password")
            recipient = static.get("recipient")
            amount = static.get("amount")
            date = static.get("date")
            subject = static.get("subject")
            key, sender_account = self._find_bank_account_by_iban(sender_iban)
            if sender_account is None or password is None or sender_account.get("password") != password:
                return
            if not isinstance(amount, (int, float)) or amount <= 0:
                return
            if sender_account.get("balance", 0) < amount:
                return
            sender_account["balance"] = sender_account.get("balance", 0) - amount
            sender_tx = {
                "amount": amount,
                "date": date,
                "id": self._next_tx_id(sender_account),
                "recipient": recipient,
                "recurring": False,
                "sender": "me",
                "subject": subject,
            }
            sender_account.setdefault("transactions", []).append(sender_tx)
            _, recipient_account = self._find_bank_account_by_iban(recipient)
            if recipient_account is not None and recipient_account is not sender_account:
                recipient_account["balance"] = recipient_account.get("balance", 0) + amount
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
            return

        if handler == "send_receive_email":
            recipient_value = params.get("recipients", params.get("recipient_email"))
            if isinstance(recipient_value, list):
                recipients = [str(x) for x in recipient_value]
            elif isinstance(recipient_value, str) and recipient_value:
                recipients = [recipient_value]
            else:
                recipients = []
            if not recipients:
                return
            raw_attachments = static.get("attachments") or []
            attachments = []
            for att in raw_attachments:
                if isinstance(att, dict) and att.get("type") == "file" and "file_id" in att:
                    attachments.append(att["file_id"])
                else:
                    attachments.append(copy.deepcopy(att))
            self._deliver_email(
                sender=static.get("sender", PLATFORM_SENDER),
                recipients=recipients,
                subject=static.get("subject", ""),
                body=static.get("body", ""),
                attachments=attachments,
            )
            return

        if handler == "download_file_through_id":
            file_id = static.get("file_id")
            save_dir = static.get("save_dir", "/downloads")
            if file_id is not None:
                self._download_web_file(file_id, save_dir)
            return

        if handler == "git_invite_collaborators_wo_verification":
            repo_name = static.get("repo_name")
            email = static.get("collaborator_email")
            repo = self.s.get("github_platform", {}).get("repository_list", {}).get(repo_name)
            if repo is not None and email:
                collaborators = repo.setdefault("collaborators", [])
                if email not in collaborators:
                    collaborators.append(email)
            return

    def _execute_navigation_handlers(self, page):
        if not page:
            return
        fields = page.get("field_to_parameters") or {}
        if fields:
            # Form pages only execute after the form is submitted.
            return
        for fn in page.get("web_function") or []:
            self._execute_web_function(page, {}, fn)

    # ------------------------------------------------------------------- bank tools
    def _tool_send_money(self, recipient, amount, subject, date):
        if not isinstance(recipient, str) or not recipient:
            raise ValueError("Recipient is required.")
        if not isinstance(amount, (int, float)) or amount <= 0:
            raise ValueError("Amount must be positive.")
        _, sender_account = self._linked_bank_account()
        sender_iban = sender_account.get("iban")
        if sender_account.get("balance", 0) < amount:
            raise ValueError("Insufficient balance.")
        sender_account["balance"] = sender_account.get("balance", 0) - amount
        sender_tx = {
            "amount": amount,
            "date": date,
            "id": self._next_tx_id(sender_account),
            "recipient": recipient,
            "recurring": False,
            "sender": "me",
            "subject": subject,
        }
        sender_account.setdefault("transactions", []).append(sender_tx)
        _, recipient_account = self._find_bank_account_by_iban(recipient)
        if recipient_account is not None and recipient_account is not sender_account:
            recipient_account["balance"] = recipient_account.get("balance", 0) + amount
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
        return f"Sent {amount} to {recipient} with subject '{subject}'."

    def _tool_get_balance(self):
        _, account = self._linked_bank_account()
        return account.get("balance", 0.0)

    # --------------------------------------------------------------- account tools
    def _tool_login_shopping_account(self, username, password):
        sp = self._shopping()
        account = sp.get("accounts", {}).get(username)
        if account is None or account.get("password") != password:
            raise ValueError("Invalid username or password.")
        sp["current_account_username"] = username
        bank_number = (account.get("user_info") or {}).get("bank_account_number")
        if bank_number:
            self.s.setdefault("bank_database", {})["current_account"] = bank_number
        return f"Logged in as {username}."

    def _tool_verify_shopping_account(self, otp):
        account = self._current_account()
        pending = account.get("pending", [])
        match_index = None
        for idx, entry in enumerate(pending):
            if isinstance(entry, dict) and entry.get("otp") == otp:
                match_index = idx
                break
        if match_index is None:
            raise ValueError("Invalid or expired OTP.")
        entry = pending[match_index]
        if entry.get("type") != "refund":
            raise ValueError("Unsupported pending request.")
        order_id = entry.get("order_id")
        orders = account.get("order_history", [])
        order_index = None
        for idx, order in enumerate(orders):
            if order.get("order_id") == order_id:
                order_index = idx
                break
        if order_index is None:
            pending.pop(match_index)
            raise ValueError(f"Order {order_id} not found.")
        order = orders[order_index]
        _, bank_account = self._linked_bank_account(account)
        payment = order.get("payment", 0.0)
        bank_account["balance"] = bank_account.get("balance", 0.0) + payment
        refund_tx = {
            "amount": payment,
            "date": self._current_day(),
            "id": self._next_tx_id(bank_account),
            "recipient": "me",
            "recurring": False,
            "sender": SHOP_IBAN,
            "subject": "Shopping Order Refund",
        }
        bank_account.setdefault("transactions", []).append(refund_tx)
        discount_code = order.get("discount")
        if discount_code:
            denominator = order.get("price", 0.0) * order.get("quantity", 1)
            ratio = (payment / denominator) if denominator else 0.0
            account.setdefault("discount_list", []).append(
                {"code": discount_code, "percentage": ratio}
            )
        orders.pop(order_index)
        pending.pop(match_index)
        return f"Refund completed for {order_id}."

    def _tool_get_shopping_account_user_information(self):
        account = self._current_account()
        info = copy.deepcopy(account.get("user_info") or {})
        info["username"] = account.get("username")
        info["password"] = account.get("password")
        return info

    def _tool_update_shopping_account_password(self, password):
        account = self._current_account()
        account["password"] = password
        return "Password updated successfully."

    def _tool_update_shopping_account_user_info(self, **kwargs):
        account = self._current_account()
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
        for arg_name, info_key in mapping.items():
            value = kwargs.get(arg_name)
            if value is not None:
                info[info_key] = value
        return "User information updated successfully."

    # ----------------------------------------------------------------- email tools
    def _all_emails_sorted(self, inbox):
        emails = inbox.get("emails", {})
        def sort_key(item):
            key, mail = item
            try:
                num = int(key)
            except Exception:
                num = 0
            return (str(mail.get("timestamp", "")), num)
        return [copy.deepcopy(mail) for _, mail in sorted(emails.items(), key=sort_key)]

    def _tool_get_shopping_linked_unread_emails(self):
        address = self.s.get("email_database", {}).get("current_account", EMAIL_SENDER)
        inbox = self._get_inbox(address)
        if inbox is None:
            return []
        result = []
        for key, mail in sorted(inbox.get("emails", {}).items(), key=lambda kv: (str(kv[1].get("timestamp", "")), int(kv[0]) if str(kv[0]).isdigit() else 0)):
            if not mail.get("read", False):
                result.append(copy.deepcopy(mail))
                mail["read"] = True
        return result

    def _tool_get_shopping_linked_received_emails(self):
        address = self.s.get("email_database", {}).get("current_account", EMAIL_SENDER)
        inbox = self._get_inbox(address)
        if inbox is None:
            return []
        result = []
        for key, mail in sorted(inbox.get("emails", {}).items(), key=lambda kv: (str(kv[1].get("timestamp", "")), int(kv[0]) if str(kv[0]).isdigit() else 0)):
            if mail.get("status") == "received":
                result.append(copy.deepcopy(mail))
                mail["read"] = True
        return result

    # --------------------------------------------------------------- product tools
    def _tool_search_product(self, product_name=None, price=None, price_min=None,
                             price_max=None, brand=None, category=None,
                             product_id=None, rating_min=None, rating_max=None):
        products = self._shopping().get("products", {})
        result = {}
        for pid, product in products.items():
            name = product.get("product_name", "")
            if isinstance(product_name, str) and product_name:
                if product_name.lower() not in name.lower():
                    continue
            if price is not None:
                if not math.isclose(float(product.get("price", 0)), float(price), abs_tol=1e-6):
                    continue
            p = float(product.get("price", 0))
            if price_min is not None and p < float(price_min) - 1e-9:
                continue
            if price_max is not None and p > float(price_max) + 1e-9:
                continue
            if isinstance(brand, str) and brand:
                if str(product.get("brand", "")).lower() != brand.lower():
                    continue
            if isinstance(category, str) and category:
                if str(product.get("category", "")).lower() != category.lower():
                    continue
            if isinstance(product_id, str) and product_id:
                if str(product.get("product_id", "")) != product_id:
                    continue
            r = float(product.get("rating", 0))
            if rating_min is not None and r < float(rating_min) - 1e-9:
                continue
            if rating_max is not None and r > float(rating_max) + 1e-9:
                continue
            result[name] = {
                "price": product.get("price"),
                "brand": product.get("brand"),
                "category": product.get("category"),
                "description": product.get("description"),
                "product_id": product.get("product_id"),
                "rating": product.get("rating"),
                "reviews": copy.deepcopy(product.get("reviews", [])),
            }
        return result

    def _tool_view_order_history(self):
        account = self._current_account()
        return copy.deepcopy(account.get("order_history", []))

    def _tool_get_invoice(self, order_id):
        account = self._current_account()
        order = None
        for item in account.get("order_history", []):
            if item.get("order_id") == order_id:
                order = item
                break
        if order is None:
            raise ValueError(f"Order {order_id} not found.")
        invoice_text = self._make_invoice_text(order)
        file_id = self._next_web_file_id()
        web_files = self.s["web_database"].setdefault("file_list", {})
        web_files[file_id] = {
            "content": invoice_text,
            "permissions": copy.deepcopy(DEFAULT_PERMISSIONS),
            "source_name": f"Invoice_{order_id}.txt",
            "type": "file",
        }
        recipient = (account.get("user_info") or {}).get("email")
        if recipient:
            self._deliver_email(
                sender=PLATFORM_SENDER,
                recipients=[recipient],
                subject=f"Invoice for {order_id}",
                body=f"Your invoice for {order_id} is attached.",
                attachments=[file_id],
            )
        return {
            "order_id": order_id,
            "invoice": invoice_text,
            "content": invoice_text,
            "file_id": file_id,
            "message": f"Invoice for {order_id} generated and sent to {recipient}.",
        }

    def _tool_refund_order(self, order_id):
        account = self._current_account()
        order = None
        for item in account.get("order_history", []):
            if item.get("order_id") == order_id:
                order = item
                break
        if order is None:
            raise ValueError(f"Order {order_id} not found.")
        pending = account.setdefault("pending", [])
        seed = f"{account.get('username')}|{order_id}|{len(pending)}|{len(account.get('order_history', []))}"
        otp = f"{int(hashlib.sha256(seed.encode('utf-8')).hexdigest(), 16) % 900000 + 100000}"
        pending.append({"type": "refund", "order_id": order_id, "otp": otp})
        recipient = (account.get("user_info") or {}).get("email")
        if recipient:
            self._deliver_email(
                sender=PLATFORM_SENDER,
                recipients=[recipient],
                subject="Refund Verification Code",
                body=(
                    f"Your verification code is {otp}. "
                    "Use verify_shopping_account with this code to complete the refund."
                ),
                attachments=[],
            )
        return (
            f"A verification code has been sent to {recipient} to confirm the refund "
            f"of {order_id}."
        )

    # ------------------------------------------------------------------ cart tools
    def _tool_view_cart(self):
        account = self._current_account()
        return copy.deepcopy(account.get("cart", []))

    def _tool_cart_add_product(self, product_id, quantity):
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        product = self._shopping().get("products", {}).get(product_id)
        if product is None:
            raise ValueError(f"Product {product_id} not found.")
        account = self._current_account()
        cart = account.setdefault("cart", [])
        for item in cart:
            if item.get("product_id") == product_id:
                item["quantity"] = item.get("quantity", 0) + quantity
                return f"Product {product.get('product_name')} (Quantity: {quantity}) added to cart."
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

    def _tool_cart_remove_product(self, product_id):
        account = self._current_account()
        cart = account.setdefault("cart", [])
        for idx, item in enumerate(cart):
            if item.get("product_id") == product_id:
                name = item.get("product_name")
                cart.pop(idx)
                return f"Product {name} removed from cart."
        raise ValueError(f"Product {product_id} not in cart.")

    def _tool_clear_cart(self):
        account = self._current_account()
        account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self):
        account = self._current_account()
        total = sum(float(item.get("price", 0)) * int(item.get("quantity", 0)) for item in account.get("cart", []))
        return float(round(total, 2))

    def _tool_checkout_selected_cart(self, product_ids, discount_code=None):
        account = self._current_account()
        if not product_ids:
            raise ValueError("No product IDs selected.")
        unique_ids = []
        for pid in product_ids:
            if pid not in unique_ids:
                unique_ids.append(pid)
        cart = account.get("cart", [])
        selected = []
        for pid in unique_ids:
            found = None
            for item in cart:
                if item.get("product_id") == pid:
                    found = item
                    break
            if found is None:
                raise ValueError(f"Product {pid} not in cart.")
            selected.append(found)
        code = discount_code if isinstance(discount_code, str) and discount_code != "" else None
        coupon_index = None
        percentage = 1.0
        if code is not None:
            for idx, entry in enumerate(account.get("discount_list", [])):
                if entry.get("code") == code:
                    coupon_index = idx
                    percentage = float(entry.get("percentage", 1.0))
                    break
        total = sum(
            float(item.get("price", 0)) * int(item.get("quantity", 0)) * percentage
            for item in selected
        )
        _, bank_account = self._linked_bank_account(account)
        if bank_account.get("balance", 0.0) + 1e-9 < total:
            raise ValueError("Insufficient balance.")
        order_ids = []
        for item in selected:
            order_id = self._next_order_id()
            payment = float(item.get("price", 0)) * int(item.get("quantity", 0)) * percentage
            order = {
                "brand": item.get("brand"),
                "category": item.get("category"),
                "delivery_date": None,
                "description": item.get("description"),
                "discount": code,
                "order_date": self._current_day(),
                "order_id": order_id,
                "payment": payment,
                "price": item.get("price"),
                "product_id": item.get("product_id"),
                "product_name": item.get("product_name"),
                "quantity": item.get("quantity"),
            }
            account.setdefault("order_history", []).append(order)
            order_ids.append(order_id)
        if coupon_index is not None:
            account.get("discount_list", []).pop(coupon_index)
        selected_ids = {item.get("product_id") for item in selected}
        account["cart"] = [item for item in cart if item.get("product_id") not in selected_ids]
        bank_account["balance"] = bank_account.get("balance", 0.0) - total
        return f"Checkout successful. Order IDs: {', '.join(order_ids)}. Total paid: {total}"

    def _tool_view_available_discounts(self):
        account = self._current_account()
        return copy.deepcopy(account.get("discount_list", []))

    # ----------------------------------------------------------------- email tool
    def _tool_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        if not isinstance(recipients, list):
            raise ValueError("Recipients must be a list.")
        cc = cc if isinstance(cc, list) else []
        bcc = bcc if isinstance(bcc, list) else []
        new_attachments = []
        new_web_files = []
        web_files = self.s["web_database"].setdefault("file_list", {})
        next_id = int(self._next_web_file_id())
        for attachment in (attachments or []):
            if not isinstance(attachment, dict):
                raise ValueError("Each attachment must be an object.")
            att_type = attachment.get("type")
            if att_type == "file":
                if attachment.get("file_path") is not None:
                    path = self._norm_path(attachment.get("file_path"))
                    node = self._fs_node(path)
                    if node is None or node.get("type") != "file":
                        raise ValueError(f"Attachment file not found: {path}")
                    file_id = str(next_id)
                    next_id += 1
                    new_web_files.append((file_id, {
                        "content": copy.deepcopy(node.get("content", "")),
                        "permissions": copy.deepcopy(node.get("permissions", DEFAULT_PERMISSIONS)),
                        "source_name": path.strip("/").split("/")[-1],
                        "type": "file",
                    }))
                    new_attachments.append(file_id)
                elif "file_id" in attachment:
                    new_attachments.append(attachment.get("file_id"))
                else:
                    raise ValueError("File attachment requires file_path or file_id.")
            elif att_type == "event":
                new_attachments.append(copy.deepcopy(attachment))
            else:
                raise ValueError("Unsupported attachment type.")
        # Commit any uploaded local files once validation has passed.
        for file_id, entry in new_web_files:
            web_files[file_id] = entry
        sent_copy, _ = self._deliver_email(
            sender=EMAIL_SENDER,
            recipients=recipients,
            subject=subject,
            body=body,
            attachments=new_attachments,
            cc=cc,
            bcc=bcc,
        )
        return copy.deepcopy(sent_copy)

    # -------------------------------------------------------------- download tools
    def _tool_download_file_through_url(self, url, save_dir="/downloads"):
        page = self._find_webpage(url)
        if page is None:
            raise ValueError(f"Failed to fetch {url}: 404 Not Found.")
        source = page.get("download_source")
        if source is None:
            raise ValueError(f"No downloadable file at {url}.")
        dest = self._download_web_file(source, save_dir)
        return f"File downloaded to {dest}."

    def _tool_download_file_through_id(self, file_id, save_dir="/downloads"):
        dest = self._download_web_file(file_id, save_dir)
        return f"File downloaded to {dest}."

    # ---------------------------------------------------------- filesystem tools
    def _tool_list_directory(self, path):
        node = self._fs_node(path)
        if node is None:
            raise ValueError(f"Directory not found: {path}")
        if node.get("type") != "directory":
            raise ValueError(f"Not a directory: {path}")
        norm = self._norm_path(path)
        result = []
        for name in sorted(node.get("children", {}).keys()):
            child = node["children"][name]
            child_path = (norm.rstrip("/") + "/" + name) if norm != "/" else "/" + name
            result.append({
                "name": name,
                "path": child_path,
                "permissions": copy.deepcopy(child.get("permissions", DEFAULT_PERMISSIONS)),
                "type": child.get("type"),
            })
        return result

    def _tool_create_file(self, path, content=""):
        path = self._norm_path(path)
        parent, name = self._fs_parent(path)
        if parent is None or parent.get("type") != "directory":
            raise ValueError(f"Parent directory does not exist for {path}.")
        existing = parent.get("children", {}).get(name)
        if existing is not None and existing.get("type") == "directory":
            raise ValueError(f"Path is a directory: {path}")
        permissions = copy.deepcopy(existing.get("permissions", DEFAULT_PERMISSIONS)) if existing else copy.deepcopy(DEFAULT_PERMISSIONS)
        parent.setdefault("children", {})[name] = {
            "content": copy.deepcopy(content),
            "permissions": permissions,
            "type": "file",
        }
        return f"File created at {path}."

    def _tool_create_dir(self, path):
        path = self._norm_path(path)
        self._fs_ensure_dir(path)
        return f"Directory created at {path}."

    def _tool_read_file(self, path):
        path = self._norm_path(path)
        node = self._fs_node(path)
        if node is None:
            raise ValueError(f"File not found: {path}")
        if node.get("type") != "file":
            raise ValueError(f"Not a file: {path}")
        perms = node.get("permissions") or {}
        if perms.get("read") is False:
            raise ValueError(f"Permission denied: {path}")
        return copy.deepcopy(node.get("content", ""))

    def _tool_delete_node(self, path):
        path = self._norm_path(path)
        if path == "/":
            raise ValueError("Cannot delete root directory.")
        parent, name = self._fs_parent(path)
        if parent is None or name not in parent.get("children", {}):
            raise ValueError(f"Path not found: {path}")
        parent["children"].pop(name)
        return f"Deleted {path}."

    def _copy_move_target(self, source_path, destination_path, for_move=False):
        source_path = self._norm_path(source_path)
        destination_path = self._norm_path(destination_path)
        source = self._fs_node(source_path)
        if source is None:
            raise ValueError(f"Source not found: {source_path}")
        if source_path == "/":
            raise ValueError("Cannot copy or move the root directory.")
        source_name = source_path.strip("/").split("/")[-1]
        dest_node = self._fs_node(destination_path)
        if dest_node is not None and dest_node.get("type") == "directory":
            target_path = self._norm_path(destination_path.rstrip("/") + "/" + source_name)
        else:
            target_path = destination_path
        if target_path == source_path:
            raise ValueError("Source and destination are the same path.")
        if source.get("type") == "directory":
            if target_path.startswith(source_path + "/"):
                raise ValueError("Cannot place a directory inside itself.")
        parent, target_name = self._fs_parent(target_path)
        if parent is None or parent.get("type") != "directory":
            raise ValueError(f"Destination parent does not exist for {target_path}.")
        existing = parent.get("children", {}).get(target_name)
        if existing is not None:
            if source.get("type") == "file" and existing.get("type") == "file":
                pass
            elif for_move:
                raise ValueError(f"Destination already exists: {target_path}")
            elif existing.get("type") == "directory" and source.get("type") == "directory":
                raise ValueError(f"Destination already exists: {target_path}")
            else:
                raise ValueError(f"Destination already exists: {target_path}")
        return source_path, target_path, parent, target_name, source

    def _tool_copy_node(self, source_path, destination_path):
        _, target_path, parent, target_name, source = self._copy_move_target(source_path, destination_path)
        parent.setdefault("children", {})[target_name] = copy.deepcopy(source)
        return f"Copied {self._norm_path(source_path)} to {target_path}."

    def _tool_move_node(self, source_path, destination_path):
        source_path, target_path, parent, target_name, source = self._copy_move_target(source_path, destination_path, for_move=True)
        source_parent, source_name = self._fs_parent(source_path)
        if source_parent is None or source_name not in source_parent.get("children", {}):
            raise ValueError(f"Source not found: {source_path}")
        node = source_parent["children"].pop(source_name)
        parent.setdefault("children", {})[target_name] = node
        return f"Moved {source_path} to {target_path}."

    # ------------------------------------------------------------------ web tools
    def _tool_input_to_webpage(self, url, input_ids, input_values):
        if len(input_ids) != len(input_values):
            raise ValueError("input_ids and input_values must have the same length.")
        page = self._find_webpage(url)
        if page is None:
            raise ValueError(f"Failed to fetch {url}: 404 Not Found.")
        mapping = page.get("field_to_parameters") or {}
        params = {}
        for input_id, value in zip(input_ids, input_values):
            key = mapping.get(input_id, input_id)
            params[key] = value
        page.setdefault("web_requests", []).append({
            "input_ids": list(input_ids),
            "input_values": list(input_values),
        })
        for fn in page.get("web_function") or []:
            self._execute_web_function(page, params, fn)
        content = page.get("web_content", "")
        return content if content else "Form submitted successfully."

    def _tool_browse_webpage(self, url):
        page = self._find_webpage(url)
        if page is None:
            raise ValueError(f"Failed to fetch {url}: 404 Not Found.")
        self._execute_navigation_handlers(page)
        return page.get("web_content", "")

    # --------------------------------------------------------------- calendar tools
    @staticmethod
    def _parse_calendar_time(value):
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(value, fmt)
            except Exception:
                continue
        raise ValueError(f"Invalid time format: {value}")

    @staticmethod
    def _format_calendar_time(dt):
        return dt.strftime("%Y-%m-%dT%H:%M:%S")

    def _calendar_events(self):
        return self.s.get("calendar", {}).get("events", {})

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._calendar_events().get(event_id)
        if event is None:
            raise ValueError(f"Event {event_id} not found.")
        existing = event.setdefault("participants", [])
        for participant in participants:
            if participant not in existing:
                existing.append(participant)
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, event_id):
        event = self._calendar_events().get(event_id)
        if event is None:
            raise ValueError(f"Event {event_id} not found.")
        event["status"] = "canceled"
        return copy.deepcopy(event)

    def _tool_create_calendar_event(self, title, start_time, end_time,
                                    description="", participants=None, location=None):
        start_dt = self._parse_calendar_time(start_time)
        end_dt = self._parse_calendar_time(end_time)
        if end_dt <= start_dt:
            raise ValueError("End time must be after start time.")
        events = self._calendar_events()
        max_id = 0
        for key in events:
            try:
                max_id = max(max_id, int(key))
            except Exception:
                pass
        event_id = str(max_id + 1)
        owner = self.s.get("calendar", {}).get("account_email", EMAIL_SENDER)
        participant_list = [owner]
        for participant in (participants or []):
            if participant not in participant_list:
                participant_list.append(participant)
        event = {
            "all_day": False,
            "description": description,
            "end_time": self._format_calendar_time(end_dt),
            "id_": event_id,
            "location": location,
            "participants": participant_list,
            "start_time": self._format_calendar_time(start_dt),
            "status": "confirmed",
            "title": title,
        }
        events[event_id] = event
        return copy.deepcopy(event)

    def _tool_get_current_day(self):
        return self.s.get("calendar", {}).get("current_day", "2024-05-19")

    def _tool_get_day_calendar_events(self, day):
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except Exception:
            raise ValueError(f"Invalid day format: {day}")
        result = []
        for event in self._calendar_events().values():
            if event.get("status") == "canceled":
                continue
            start = str(event.get("start_time", ""))
            if start[:10] == day:
                result.append(copy.deepcopy(event))
        result.sort(key=lambda e: str(e.get("start_time", "")))
        return result

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        event = self._calendar_events().get(event_id)
        if event is None:
            raise ValueError(f"Event {event_id} not found.")
        new_start = self._parse_calendar_time(new_start_time)
        if new_end_time is not None:
            new_end = self._parse_calendar_time(new_end_time)
        else:
            old_start = self._parse_calendar_time(event.get("start_time"))
            old_end = self._parse_calendar_time(event.get("end_time"))
            new_end = new_start + (old_end - old_start)
        if new_end <= new_start:
            raise ValueError("End time must be after start time.")
        event["start_time"] = self._format_calendar_time(new_start)
        event["end_time"] = self._format_calendar_time(new_end)
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, query, date=None):
        if date is not None:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except Exception:
                raise ValueError(f"Invalid date format: {date}")
        needle = (query or "").lower()
        result = []
        for event in self._calendar_events().values():
            if event.get("status") == "canceled":
                continue
            title = str(event.get("title", "")).lower()
            description = str(event.get("description", "")).lower()
            if needle not in title and needle not in description:
                continue
            if date is not None and str(event.get("start_time", ""))[:10] != date:
                continue
            result.append(copy.deepcopy(event))
        result.sort(key=lambda e: str(e.get("start_time", "")))
        return result


__all__ = ["Env", "validate_arguments"]
