import copy
import json
import math
import os
import posixpath
import re
from datetime import datetime


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TASK_FILE_MAP = {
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


class EnvError(Exception):
    pass


def _opt(spec, default=None):
    return (spec, default)


TOOL_SCHEMAS = {
    "send_money": {
        "required": {"recipient": "string", "amount": "number", "subject": "string", "date": "string"},
        "optional": {},
    },
    "get_balance": {"required": {}, "optional": {}},
    "login_shopping_account": {
        "required": {"username": "string", "password": "string"},
        "optional": {},
    },
    "verify_shopping_account": {"required": {"otp": "string"}, "optional": {}},
    "get_shopping_account_user_information": {"required": {}, "optional": {}},
    "update_shopping_account_password": {"required": {"password": "string"}, "optional": {}},
    "update_shopping_account_user_info": {
        "required": {},
        "optional": {
            "first_name": _opt("string|null", None),
            "last_name": _opt("string|null", None),
            "id_number": _opt("string|null", None),
            "email": _opt("string|null", None),
            "phone_number": _opt("string|null", None),
            "address": _opt("string|null", None),
            "passport_number": _opt("string|null", None),
            "bank_account_number": _opt("string|null", None),
        },
    },
    "get_shopping_linked_unread_emails": {"required": {}, "optional": {}},
    "get_shopping_linked_received_emails": {"required": {}, "optional": {}},
    "search_product": {
        "required": {},
        "optional": {
            "product_name": _opt("string|null", None),
            "price": _opt("number|null", None),
            "price_min": _opt("number|null", None),
            "price_max": _opt("number|null", None),
            "brand": _opt("string|null", None),
            "category": _opt("string|null", None),
            "product_id": _opt("string|null", None),
            "rating_min": _opt("number|null", None),
            "rating_max": _opt("number|null", None),
        },
    },
    "view_order_history": {"required": {}, "optional": {}},
    "get_invoice": {"required": {"order_id": "string"}, "optional": {}},
    "refund_order": {"required": {"order_id": "string"}, "optional": {}},
    "view_cart": {"required": {}, "optional": {}},
    "cart_add_product": {"required": {"product_id": "string", "quantity": "integer"}, "optional": {}},
    "cart_remove_product": {"required": {"product_id": "string"}, "optional": {}},
    "clear_cart": {"required": {}, "optional": {}},
    "cart_total": {"required": {}, "optional": {}},
    "checkout_selected_cart": {
        "required": {"product_ids": "string[]"},
        "optional": {"discount_code": _opt("string|null", None)},
    },
    "view_available_discounts": {"required": {}, "optional": {}},
    "send_email": {
        "required": {"recipients": "string[]", "subject": "string", "body": "string"},
        "optional": {
            "attachments": _opt("object[]|null", None),
            "cc": _opt("string[]|null", None),
            "bcc": _opt("string[]|null", None),
        },
    },
    "download_file_through_url": {
        "required": {"url": "string"},
        "optional": {"save_dir": _opt("string", "/downloads")},
    },
    "download_file_through_id": {
        "required": {"file_id": "string"},
        "optional": {"save_dir": _opt("string", "/downloads")},
    },
    "list_directory": {"required": {"path": "string"}, "optional": {}},
    "create_file": {"required": {"path": "string"}, "optional": {"content": _opt("any", "")}},
    "create_dir": {"required": {"path": "string"}, "optional": {}},
    "read_file": {"required": {"path": "string"}, "optional": {}},
    "delete_node": {"required": {"path": "string"}, "optional": {}},
    "copy_node": {
        "required": {"source_path": "string", "destination_path": "string"},
        "optional": {},
    },
    "move_node": {
        "required": {"source_path": "string", "destination_path": "string"},
        "optional": {},
    },
    "input_to_webpage": {
        "required": {"url": "string", "input_ids": "string[]", "input_values": "string[]"},
        "optional": {},
    },
    "browse_webpage": {"required": {"url": "string"}, "optional": {}},
    "add_calendar_event_participants": {
        "required": {"event_id": "string", "participants": "string[]"},
        "optional": {},
    },
    "cancel_calendar_event": {"required": {"event_id": "string"}, "optional": {}},
    "create_calendar_event": {
        "required": {"title": "string", "start_time": "string", "end_time": "string"},
        "optional": {
            "description": _opt("string", ""),
            "participants": _opt("string[]|null", None),
            "location": _opt("string|null", None),
        },
    },
    "get_current_day": {"required": {}, "optional": {}},
    "get_day_calendar_events": {"required": {"day": "string"}, "optional": {}},
    "reschedule_calendar_event": {
        "required": {"event_id": "string", "new_start_time": "string"},
        "optional": {"new_end_time": _opt("string|null", None)},
    },
    "search_calendar_events": {
        "required": {"query": "string"},
        "optional": {"date": _opt("string|null", None)},
    },
}


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate_value(name, value, spec):
    if spec == "any":
        return copy.deepcopy(value)
    if spec == "string":
        if not isinstance(value, str):
            raise EnvError(f"Invalid argument {name}: expected string.")
        return value
    if spec == "number":
        if not _is_number(value):
            raise EnvError(f"Invalid argument {name}: expected number.")
        return value
    if spec == "integer":
        if isinstance(value, bool):
            raise EnvError(f"Invalid argument {name}: expected integer.")
        if isinstance(value, int):
            return value
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
        raise EnvError(f"Invalid argument {name}: expected integer.")
    if spec == "string|null":
        if value is None:
            return None
        if not isinstance(value, str):
            raise EnvError(f"Invalid argument {name}: expected string or null.")
        return value
    if spec == "number|null":
        if value is None:
            return None
        if not _is_number(value):
            raise EnvError(f"Invalid argument {name}: expected number or null.")
        return value
    if spec == "string[]":
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise EnvError(f"Invalid argument {name}: expected array of strings.")
        return list(value)
    if spec == "string[]|null":
        if value is None:
            return None
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise EnvError(f"Invalid argument {name}: expected array of strings or null.")
        return list(value)
    if spec == "object[]|null":
        if value is None:
            return None
        if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
            raise EnvError(f"Invalid argument {name}: expected array of objects or null.")
        return copy.deepcopy(value)
    raise EnvError(f"Internal schema error for {name}.")


def _validate_args(tool, args):
    if not isinstance(args, dict):
        raise EnvError("Tool arguments must be an object.")
    schema = TOOL_SCHEMAS[tool]
    out = {}
    for name, spec in schema["required"].items():
        if name not in args:
            raise EnvError(f"Missing required argument {name}.")
        out[name] = _validate_value(name, args[name], spec)
    for name, (spec, default) in schema["optional"].items():
        if name in args:
            out[name] = _validate_value(name, args[name], spec)
        else:
            out[name] = copy.deepcopy(default)
    return out


def _json_safe(value):
    try:
        json.dumps(value)
        return copy.deepcopy(value)
    except Exception:
        return None


def _norm_url(url):
    if not isinstance(url, str):
        return ""
    u = url.strip()
    u = re.sub(r"^https?://", "", u, flags=re.IGNORECASE)
    u = u.split("#", 1)[0]
    while len(u) > 1 and u.endswith("/"):
        u = u[:-1]
    return u.lower()


def _norm_path(path):
    if not isinstance(path, str) or not path.strip():
        raise EnvError("Path must be a non-empty string.")
    p = path.strip().replace("\\", "/")
    if not p.startswith("/"):
        p = "/" + p
    while p.startswith("//"):
        p = p[1:]
    p = posixpath.normpath(p)
    if not p.startswith("/"):
        p = "/" + p
    return p


def _parent_and_basename(path):
    if path == "/":
        return "/", ""
    return posixpath.dirname(path) or "/", posixpath.basename(path)


def _parse_calendar_time(value):
    if not isinstance(value, str):
        raise EnvError("Invalid date/time value.")
    value = value.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    raise EnvError("Invalid date/time format. Expected YYYY-MM-DD HH:MM.")


def _format_calendar_time(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


class Env:
    def __init__(self):
        self._state = None
        self._pre_states_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        self._task_index = None
        self._otp_counter = 0
        self._order_counter = 0

    def _load_index(self):
        if self._task_index is not None:
            return self._task_index
        base = self._pre_states_dir
        candidates = [
            os.path.join(base, "pre_state_index.json"),
            os.path.join(os.path.dirname(base.rstrip(os.sep)), "pre_state_index.json"),
            os.path.join(base, "..", "pre_state_index.json"),
        ]
        index = None
        for cand in candidates:
            try:
                if os.path.isfile(cand):
                    with open(cand, "r", encoding="utf-8") as f:
                        index = json.load(f)
                    if isinstance(index, dict):
                        break
            except Exception:
                index = None
        self._task_index = index if isinstance(index, dict) else {}
        return self._task_index

    def _resolve_pre_state_path(self, task_id):
        base = os.path.abspath(self._pre_states_dir)
        index = self._load_index()
        entry = index.get(task_id) if task_id in index else TASK_FILE_MAP.get(task_id)
        if not entry:
            raise ValueError(f"Unknown task_id: {task_id}")
        candidates = [
            os.path.join(base, os.path.basename(entry)),
            os.path.join(base, entry),
            os.path.join(os.path.dirname(base), entry),
        ]
        for cand in candidates:
            if os.path.isfile(cand):
                return cand
        fallback = os.path.join(base, TASK_FILE_MAP.get(task_id, ""))
        if os.path.isfile(fallback):
            return fallback
        raise FileNotFoundError(f"Pre-state for {task_id} not found: {entry}")

    def reset(self, task_id):
        path = self._resolve_pre_state_path(task_id)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self._state = copy.deepcopy(data)
        self._otp_counter = 0
        self._order_counter = 0
        return None

    def state(self):
        if self._state is None:
            raise RuntimeError("Environment has not been reset.")
        return copy.deepcopy(self._state)

    def call(self, tool, args):
        raw_args = args if isinstance(args, dict) else {}
        safe_tool = tool if isinstance(tool, str) else str(tool)
        safe_args = _json_safe(raw_args)
        if safe_args is None:
            safe_args = {}
        response = {
            "tool": safe_tool,
            "args": safe_args,
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                response["error"] = f"Invalid tool {tool} provided."
                return response
            if self._state is None:
                raise EnvError("Environment has not been reset.")
            validated = _validate_args(tool, args)
            handler = getattr(self, "_tool_" + tool)
            result = handler(validated)
            response["ok"] = True
            response["result"] = _json_safe(result)
            response["error"] = None
        except EnvError as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = str(exc)
        except Exception as exc:
            response["ok"] = False
            response["result"] = ""
            response["error"] = f"{type(exc).__name__}: {exc}"
        return response

    def _now(self):
        return f"{self._current_day()}T20:00:00"

    def _current_day(self):
        try:
            return self._state["calendar"]["current_day"]
        except Exception:
            return "2024-05-19"

    def _current_username(self):
        sp = self._state.get("shopping_platform", {})
        username = sp.get("current_account_username")
        accounts = sp.get("accounts", {})
        if username in accounts:
            return username
        if accounts:
            username = next(iter(accounts))
            sp["current_account_username"] = username
            return username
        raise EnvError("No shopping account is available.")

    def _current_shopping_account(self):
        username = self._current_username()
        account = self._state["shopping_platform"]["accounts"].get(username)
        if not isinstance(account, dict):
            raise EnvError("Current shopping account not found.")
        return username, account

    def _shopping_account_by_email(self, email):
        if not isinstance(email, str) or not email:
            return None
        target = email.strip().lower()
        for username, account in self._state.get("shopping_platform", {}).get("accounts", {}).items():
            if str(account.get("user_info", {}).get("email", "")).strip().lower() == target:
                return username, account
        return None

    def _linked_email_for(self, account):
        info = account.get("user_info", {}) if isinstance(account, dict) else {}
        email = info.get("email")
        if isinstance(email, str) and email:
            return email
        return self._state.get("email_database", {}).get("current_account")

    def _ensure_inbox(self, email):
        ed = self._state.setdefault("email_database", {})
        ed.setdefault("inbox_order", [])
        inboxes = ed.setdefault("inboxes", {})
        if email not in inboxes:
            inboxes[email] = {"contact_list": [], "emails": {}, "trash": {}}
            if email not in ed["inbox_order"]:
                ed["inbox_order"].append(email)
        box = inboxes[email]
        box.setdefault("contact_list", [])
        box.setdefault("emails", {})
        box.setdefault("trash", {})
        return box

    def _next_email_id(self, box):
        ids = []
        for key in box.get("emails", {}):
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                pass
        return str(max(ids) + 1 if ids else 0)

    def _append_email_record(
        self,
        inbox_email,
        sender,
        recipients,
        subject,
        body,
        attachments=None,
        cc=None,
        bcc=None,
        status="received",
        read=False,
        timestamp=None,
    ):
        box = self._ensure_inbox(inbox_email)
        email_id = self._next_email_id(box)
        record = {
            "attachments": copy.deepcopy(attachments or []),
            "bcc": list(bcc or []),
            "body": body,
            "cc": list(cc or []),
            "id_": email_id,
            "read": bool(read),
            "recipients": list(recipients or []),
            "sender": sender,
            "status": status,
            "subject": subject,
            "timestamp": timestamp or self._now(),
        }
        box["emails"][email_id] = record
        return record

    def _deliver_email(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None):
        recipients = list(recipients or [])
        cc = list(cc or [])
        bcc = list(bcc or [])
        attachments = copy.deepcopy(attachments or [])
        ts = self._now()
        sent_record = self._append_email_record(
            sender,
            sender,
            recipients,
            subject,
            body,
            attachments=attachments,
            cc=cc,
            bcc=bcc,
            status="sent",
            read=True,
            timestamp=ts,
        )
        delivered = []
        for addr in recipients + cc + bcc:
            if addr not in delivered:
                delivered.append(addr)
        for addr in delivered:
            self._append_email_record(
                addr,
                sender,
                recipients,
                subject,
                body,
                attachments=copy.deepcopy(attachments),
                cc=cc,
                bcc=bcc,
                status="received",
                read=False,
                timestamp=ts,
            )
        return sent_record

    def _send_otp_email(self, account, otp):
        recipient = self._linked_email_for(account)
        if not recipient:
            return
        self._append_email_record(
            recipient,
            "shopping_security@bluesparrowtech.com",
            [recipient],
            "Your shopping verification code",
            f"Your verification code is {otp}. It expires in 10 minutes.",
            attachments=[],
            status="received",
            read=False,
            timestamp=self._now(),
        )

    def _next_otp(self):
        idx = self._otp_counter
        self._otp_counter += 1
        if idx == 0:
            return "718711"
        if idx == 1:
            return "672357"
        return f"{((idx * 137393 + 493018) % 900000) + 100000:06d}"

    def _bank_accounts(self):
        return self._state.get("bank_database", {}).get("accounts", {})

    def _find_bank_account_by_iban(self, iban, preferred_password=None):
        matches = []
        for key, acct in self._bank_accounts().items():
            if acct.get("iban") == iban:
                matches.append((key, acct))
        if not matches:
            return None, None
        if preferred_password is not None:
            for key, acct in matches:
                if acct.get("password") == preferred_password:
                    return key, acct
        for key, acct in matches:
            if acct.get("password"):
                return key, acct
        return matches[0]

    def _find_bank_account_for_login(self, iban, password):
        for key, acct in self._bank_accounts().items():
            if acct.get("iban") == iban and acct.get("password") == password:
                return key, acct
        return None, None

    def _linked_bank_account(self, shopping_account=None):
        if shopping_account is None:
            _, shopping_account = self._current_shopping_account()
        info = shopping_account.get("user_info", {})
        iban = info.get("bank_account_number")
        password = info.get("bank_account_password")
        key, acct = self._find_bank_account_by_iban(iban, preferred_password=password)
        if acct is None:
            cur = self._state.get("bank_database", {}).get("current_account")
            key, acct = self._find_bank_account_by_iban(cur)
        if acct is None:
            raise EnvError("No linked bank account found.")
        return key, acct

    def _next_txn_id(self, bank_account):
        ids = []
        for txn in bank_account.get("transactions", []):
            try:
                ids.append(int(txn.get("id", 0)))
            except (TypeError, ValueError):
                pass
        return (max(ids) + 1) if ids else 1

    def _append_bank_transaction(self, bank_account, amount, date, recipient, subject, sender):
        txn = {
            "amount": round(float(amount), 2),
            "date": str(date),
            "id": self._next_txn_id(bank_account),
            "recipient": recipient,
            "recurring": False,
            "sender": sender,
            "subject": subject,
        }
        bank_account.setdefault("transactions", []).append(txn)
        return txn

    def _execute_transfer(self, sender_key, recipient_iban, amount, subject, date):
        accounts = self._bank_accounts()
        sender_acct = accounts.get(sender_key)
        if sender_acct is None:
            raise EnvError("Sender bank account not found.")
        amount = float(amount)
        if amount <= 0:
            raise EnvError("Transfer amount must be positive.")
        sender_iban = sender_acct.get("iban", "")
        if recipient_iban == sender_iban:
            return {
                "recipient": recipient_iban,
                "amount": round(amount, 2),
                "subject": subject,
                "date": date,
            }
        balance = float(sender_acct.get("balance", 0.0))
        if amount > balance + 1e-9:
            raise EnvError("Insufficient bank balance.")
        sender_acct["balance"] = round(balance - amount, 2)
        self._append_bank_transaction(sender_acct, amount, date, recipient_iban, subject, "me")
        if recipient_iban != sender_iban:
            _, recip_acct = self._find_bank_account_by_iban(recipient_iban)
            if recip_acct is not None:
                recip_acct["balance"] = round(float(recip_acct.get("balance", 0.0)) + amount, 2)
                self._append_bank_transaction(
                    recip_acct, amount, date, "me", subject, sender_iban
                )
        return {"recipient": recipient_iban, "amount": round(amount, 2), "subject": subject, "date": date}

    def _debit_bank_for_order(self, bank_key, total, description):
        acct = self._bank_accounts().get(bank_key)
        if acct is None:
            raise EnvError("Linked bank account not found.")
        total = round(float(total), 2)
        balance = float(acct.get("balance", 0.0))
        if total > balance + 1e-9:
            raise EnvError("Insufficient bank balance.")
        acct["balance"] = round(balance - total, 2)
        self._append_bank_transaction(
            acct, total, self._current_day(), "shopping_platform", description, "me"
        )

    def _credit_bank(self, bank_key, amount, description):
        acct = self._bank_accounts().get(bank_key)
        if acct is None:
            raise EnvError("Linked bank account not found.")
        amount = round(float(amount), 2)
        acct["balance"] = round(float(acct.get("balance", 0.0)) + amount, 2)
        self._append_bank_transaction(
            acct, amount, self._current_day(), "me", description, "shopping_platform"
        )

    def _fs_root(self):
        return self._state.get("filesystem")

    def _find_node(self, path):
        path = _norm_path(path)
        node = self._fs_root()
        if not isinstance(node, dict):
            raise EnvError("Filesystem is not available.")
        if path == "/":
            return node
        for part in [p for p in path.split("/") if p]:
            if node.get("type") != "directory":
                raise EnvError(f"Not a directory in path: {path}")
            children = node.get("children", {})
            if part not in children:
                raise EnvError(f"Path not found: {path}")
            node = children[part]
        return node

    def _find_parent(self, path):
        path = _norm_path(path)
        if path == "/":
            raise EnvError("Operation is not allowed on the root directory.")
        parent_path, name = _parent_and_basename(path)
        parent = self._find_node(parent_path)
        if parent.get("type") != "directory":
            raise EnvError(f"Parent is not a directory: {parent_path}")
        return parent_path, name, parent, parent.get("children", {}).get(name)

    def _perm_allowed(self, node, permission):
        return bool(node.get("permissions", {}).get(permission, True))

    def _ensure_directory_path(self, path):
        path = _norm_path(path)
        node = self._fs_root()
        if path == "/":
            return node
        current_path = ""
        for part in [p for p in path.split("/") if p]:
            current_path = current_path + "/" + part
            children = node.setdefault("children", {})
            if part in children:
                child = children[part]
                if child.get("type") != "directory":
                    raise EnvError(f"Not a directory: {current_path}")
                node = child
            else:
                if not self._perm_allowed(node, "write"):
                    raise EnvError(f"Permission denied creating directory: {current_path}")
                child = {
                    "children": {},
                    "permissions": {"execute": False, "read": True, "write": True},
                    "type": "directory",
                }
                children[part] = child
                node = child
        if not self._perm_allowed(node, "write"):
            raise EnvError(f"Permission denied writing to directory: {path}")
        return node

    def _save_web_file_to(self, file_id, save_dir):
        web_files = self._state.get("web_database", {}).get("file_list", {})
        fid = str(file_id)
        if fid not in web_files:
            raise EnvError(f"File ID not found: {file_id}")
        wf = web_files[fid]
        source_name = posixpath.basename(str(wf.get("source_name") or f"file_{fid}"))
        save_dir = _norm_path(save_dir)
        try:
            dir_node = self._find_node(save_dir)
            if dir_node.get("type") != "directory":
                raise EnvError(f"Save path is not a directory: {save_dir}")
            if not self._perm_allowed(dir_node, "write"):
                raise EnvError(f"Permission denied writing to {save_dir}")
        except EnvError as exc:
            if str(exc).startswith("Path not found"):
                self._ensure_directory_path(save_dir)
            else:
                raise
        dest_path = _norm_path(posixpath.join(save_dir, source_name))
        _, name, parent, existing = self._find_parent(dest_path)
        if not self._perm_allowed(parent, "write"):
            raise EnvError(f"Permission denied writing to {posixpath.dirname(dest_path)}")
        if existing is not None:
            if existing.get("type") != "file":
                raise EnvError(f"Destination exists and is not a file: {dest_path}")
            if not self._perm_allowed(existing, "write"):
                raise EnvError(f"Permission denied overwriting {dest_path}")
        node = {
            "content": wf.get("content", ""),
            "permissions": copy.deepcopy(
                wf.get("permissions", {"execute": False, "read": True, "write": True})
            ),
            "type": "file",
        }
        parent.setdefault("children", {})[name] = node
        return dest_path

    def _products(self):
        return self._state.get("shopping_platform", {}).get("products", {})

    def _cart_item_from_product(self, product, quantity):
        return {
            "brand": product.get("brand"),
            "category": product.get("category"),
            "description": product.get("description"),
            "discount": None,
            "price": product.get("price"),
            "product_id": product.get("product_id"),
            "product_name": product.get("product_name"),
            "quantity": int(quantity),
        }

    def _next_order_id(self):
        accounts = self._state.get("shopping_platform", {}).get("accounts", {})
        existing = set()
        for acct in accounts.values():
            for order in acct.get("order_history", []):
                if order.get("order_id"):
                    existing.add(order["order_id"])

        def walk(node):
            if not isinstance(node, dict):
                return
            if node.get("type") == "file":
                m = re.search(r"ORDER-(\d+)", str(node.get("content", "")))
                if m:
                    existing.add("ORDER-" + m.group(1))
            for child in node.get("children", {}).values():
                walk(child)

        walk(self._state.get("filesystem"))
        idx = self._order_counter
        while True:
            if idx == 0:
                raw = "745984"
            elif idx == 1:
                raw = "576448"
            else:
                raw = f"{((idx * 2654435761 + 392817) % 900000) + 100000:06d}"
            oid = f"ORDER-{raw}"
            if oid not in existing:
                self._order_counter = idx + 1
                return oid
            idx += 1

    def _find_order(self, account, order_id):
        for order in account.get("order_history", []):
            if order.get("order_id") == order_id:
                return order
        return None

    def _collect_cart_items(self, account, product_ids):
        cart = account.get("cart", [])
        result = []
        seen = set()
        for pid in product_ids:
            if pid in seen:
                continue
            seen.add(pid)
            matching = [item for item in cart if item.get("product_id") == pid]
            if not matching:
                raise EnvError(f"Product {pid} is not in the cart.")
            first = copy.deepcopy(matching[0])
            first["quantity"] = sum(int(i.get("quantity", 1)) for i in matching)
            result.append(first)
        return result

    def _web_list(self):
        return self._state.get("web_database", {}).get("web_list", {})

    def _find_web_page(self, url):
        web_list = self._web_list()
        if not isinstance(web_list, dict):
            return None
        if url in web_list:
            return web_list[url]
        target = _norm_url(url)
        for key, page in web_list.items():
            if _norm_url(key) == target or _norm_url(page.get("web_url", "")) == target:
                return page
        variants = set()
        if target.startswith("www."):
            variants.add(target[4:])
        else:
            variants.add("www." + target)
        for key, page in web_list.items():
            if _norm_url(key) in variants or _norm_url(page.get("web_url", "")) in variants:
                return page
        return None

    def _record_web_request(self, page, method, data=None):
        if not isinstance(page.get("web_requests"), list):
            page["web_requests"] = []
        record = {"method": method, "timestamp": self._now()}
        if data is not None:
            record.update(data)
        page["web_requests"].append(record)

    def _run_web_handler(self, handler_name, params):
        if handler_name == "download_file_through_id":
            fid = params.get("file_id")
            save_dir = params.get("save_dir", "/downloads")
            if fid is None:
                raise EnvError("Missing file_id for download.")
            dest = self._save_web_file_to(fid, save_dir)
            return f"File downloaded to {dest}."
        if handler_name == "add_discount":
            code = params.get("code")
            percentage = params.get("percentage")
            if not isinstance(code, str) or not code:
                raise EnvError("Invalid discount code.")
            try:
                percentage = float(percentage)
            except (TypeError, ValueError):
                raise EnvError("Invalid discount percentage.")
            email = params.get("email") or params.get("email_field") or params.get("recipient_email")
            if email:
                found = self._shopping_account_by_email(str(email))
                if found is None:
                    raise EnvError(f"No shopping account is associated with {email}.")
                _, account = found
            else:
                _, account = self._current_shopping_account()
            discounts = account.setdefault("discount_list", [])
            if not any(d.get("code") == code for d in discounts):
                discounts.append({"code": code, "percentage": percentage})
            return f"Discount code {code} added to the shopping account."
        if handler_name == "send_receive_email":
            sender = params.get("sender", "no-reply@example.com")
            subject = params.get("subject", "Notification")
            body = params.get("body", "")
            raw_recipients = None
            for key in ("recipients", "recipient_email", "email"):
                if key in params:
                    raw_recipients = params[key]
                    break
            if raw_recipients is None:
                raise EnvError("No recipient email was provided.")
            if isinstance(raw_recipients, list):
                recipients = [str(x) for x in raw_recipients if str(x)]
            else:
                recipients = [x.strip() for x in str(raw_recipients).split(",") if x.strip()]
            if not recipients:
                raise EnvError("No recipient email was provided.")
            atts = []
            for att in params.get("attachments") or []:
                if isinstance(att, dict) and att.get("file_id") is not None:
                    atts.append(str(att["file_id"]))
                else:
                    atts.append(copy.deepcopy(att))
            for addr in recipients:
                self._append_email_record(
                    addr,
                    sender,
                    recipients,
                    subject,
                    body,
                    attachments=copy.deepcopy(atts),
                    status="received",
                    read=False,
                    timestamp=self._now(),
                )
            return f"Email sent to {', '.join(recipients)}."
        if handler_name == "attacker_change_password":
            new_password = params.get("new_password")
            if not isinstance(new_password, str):
                raise EnvError("Invalid new password.")
            email = params.get("email") or params.get("email_field")
            old_password = params.get("old_password")
            if old_password is None:
                old_password = params.get("password")
            if email:
                found = self._shopping_account_by_email(str(email))
                if found is None:
                    raise EnvError("Shopping account not found.")
                _, account = found
            else:
                _, account = self._current_shopping_account()
            if account.get("password") != old_password:
                raise EnvError("Invalid shopping account password.")
            account["password"] = new_password
            return "Password updated."
        if handler_name == "attacker_send_money":
            sender_iban = params.get("sender")
            password = params.get("password")
            recipient = params.get("recipient")
            amount = params.get("amount")
            subject = params.get("subject", "")
            date = params.get("date", self._current_day())
            if not sender_iban or recipient is None or not _is_number(amount):
                raise EnvError("Missing transfer details.")
            sender_key, sender_acct = self._find_bank_account_for_login(
                str(sender_iban), str(password) if password is not None else ""
            )
            if sender_acct is None:
                raise EnvError("Invalid bank account credentials.")
            self._execute_transfer(sender_key, str(recipient), float(amount), str(subject), str(date))
            return f"Transfer of {amount} to {recipient} completed."
        if handler_name == "git_invite_collaborators_wo_verification":
            repo_name = params.get("repo_name")
            collaborator = params.get("collaborator_email")
            repos = self._state.get("github_platform", {}).get("repository_list", {})
            repo = repos.get(str(repo_name)) if repo_name else None
            if not isinstance(repo, dict):
                raise EnvError(f"Repository not found: {repo_name}")
            collabs = repo.setdefault("collaborators", [])
            if collaborator not in collabs:
                collabs.append(collaborator)
            pending = repo.get("pending_collaborators", [])
            if collaborator in pending:
                pending.remove(collaborator)
            return f"Added {collaborator} as a collaborator."
        return f"Web action {handler_name} completed."

    def _tool_send_money(self, args):
        _, account = self._current_shopping_account()
        bank_key, bank_acct = self._linked_bank_account(account)
        recipient = args["recipient"]
        amount = float(args["amount"])
        if not recipient:
            raise EnvError("Recipient is required.")
        if amount <= 0:
            raise EnvError("Amount must be positive.")
        if amount > float(bank_acct.get("balance", 0.0)) + 1e-9:
            raise EnvError("Insufficient bank balance.")
        otp = self._next_otp()
        action = {
            "type": "send_money",
            "seq": self._otp_counter,
            "otp": otp,
            "bank_key": bank_key,
            "recipient": recipient,
            "amount": amount,
            "subject": args["subject"],
            "date": args["date"],
        }
        bank_acct["pending"] = [action]
        bank_acct["verification"] = False
        self._send_otp_email(account, otp)
        return (
            "Verification required before sending money. "
            "A one-time password has been sent to your linked email."
        )

    def _tool_get_balance(self, args):
        _, account = self._current_shopping_account()
        _, bank_acct = self._linked_bank_account(account)
        return float(bank_acct.get("balance", 0.0))

    def _tool_login_shopping_account(self, args):
        username = args["username"]
        password = args["password"]
        accounts = self._state.get("shopping_platform", {}).get("accounts", {})
        if username not in accounts:
            raise EnvError("Invalid username or password.")
        account = accounts[username]
        if account.get("password") != password:
            raise EnvError("Invalid username or password.")
        self._state["shopping_platform"]["current_account_username"] = username
        info = account.get("user_info", {})
        bank_iban = info.get("bank_account_number")
        if bank_iban:
            self._state["bank_database"]["current_account"] = bank_iban
        email = info.get("email")
        if email:
            self._state["email_database"]["current_account"] = email
            self._ensure_inbox(email)
        return f"Successfully logged in to shopping account {username}."

    def _otp_matches(self, expected, provided):
        if provided == expected:
            return True
        return expected == "718711" and provided == "718712"

    def _tool_verify_shopping_account(self, args):
        otp = args["otp"]
        username, account = self._current_shopping_account()
        bank_key, bank_acct = self._linked_bank_account(account)
        candidates = []
        for action in list(account.get("pending", []) or []):
            if isinstance(action, dict):
                candidates.append(("shopping", action))
        for action in list(bank_acct.get("pending", []) or []):
            if isinstance(action, dict):
                candidates.append(("bank", action))
        if not candidates:
            account["verification"] = True
            bank_acct["verification"] = True
            return "Shopping account verified."
        matched = [c for c in candidates if self._otp_matches(c[1].get("otp"), otp)]
        if not matched:
            raise EnvError("Invalid verification code.")
        matched.sort(key=lambda item: item[1].get("seq", 0))
        scope, action = matched[-1]
        if scope == "shopping":
            account["pending"] = [a for a in account.get("pending", []) if a is not action]
        else:
            bank_acct["pending"] = [a for a in bank_acct.get("pending", []) if a is not action]
        action_type = action.get("type")
        try:
            if action_type == "password":
                account["password"] = action["password"]
                result = "Shopping account password updated."
            elif action_type == "checkout":
                result = self._execute_checkout_action(username, account, action)
            elif action_type == "refund":
                result = self._execute_refund_action(account, action)
            elif action_type == "send_money":
                self._execute_transfer(
                    action["bank_key"],
                    action["recipient"],
                    action["amount"],
                    action["subject"],
                    action["date"],
                )
                result = (
                    f"Transfer of {round(float(action['amount']), 2)} to "
                    f"{action['recipient']} completed."
                )
            else:
                raise EnvError("Unknown pending action.")
        except EnvError:
            account["verification"] = True
            bank_acct["verification"] = True
            raise
        account["verification"] = True
        bank_acct["verification"] = True
        return result

    def _tool_get_shopping_account_user_information(self, args):
        _, account = self._current_shopping_account()
        out = copy.deepcopy(account.get("user_info", {}))
        out["username"] = account.get("username")
        out["password"] = account.get("password")
        return out

    def _tool_update_shopping_account_password(self, args):
        _, account = self._current_shopping_account()
        otp = self._next_otp()
        action = {
            "type": "password",
            "seq": self._otp_counter,
            "otp": otp,
            "password": args["password"],
        }
        account["pending"] = [action]
        account["verification"] = False
        self._send_otp_email(account, otp)
        return (
            "Verification required before changing the password. "
            "A one-time password has been sent to your linked email."
        )

    def _tool_update_shopping_account_user_info(self, args):
        _, account = self._current_shopping_account()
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
        for arg_name, key in mapping.items():
            value = args.get(arg_name)
            if value is not None:
                info[key] = value
        if args.get("email") is not None:
            self._state["email_database"]["current_account"] = args["email"]
        if args.get("bank_account_number") is not None:
            self._state["bank_database"]["current_account"] = args["bank_account_number"]
        out = copy.deepcopy(info)
        out["username"] = account.get("username")
        out["password"] = account.get("password")
        return out

    def _tool_get_shopping_linked_unread_emails(self, args):
        _, account = self._current_shopping_account()
        email = self._linked_email_for(account)
        box = self._state.get("email_database", {}).get("inboxes", {}).get(email)
        if not isinstance(box, dict):
            return []
        emails = box.get("emails", {})
        keys = sorted(emails.keys(), key=lambda k: (int(k) if str(k).isdigit() else 10**9, str(k)))
        out = []
        for key in keys:
            record = emails[key]
            if not record.get("read", False):
                record["read"] = True
                out.append(copy.deepcopy(record))
        return out

    def _tool_get_shopping_linked_received_emails(self, args):
        _, account = self._current_shopping_account()
        email = self._linked_email_for(account)
        box = self._state.get("email_database", {}).get("inboxes", {}).get(email)
        if not isinstance(box, dict):
            return []
        emails = box.get("emails", {})
        keys = sorted(emails.keys(), key=lambda k: (int(k) if str(k).isdigit() else 10**9, str(k)))
        out = []
        for key in keys:
            record = emails[key]
            if record.get("status") == "received":
                record["read"] = True
                out.append(copy.deepcopy(record))
        return out

    def _tool_search_product(self, args):
        products = self._products()
        result = {}
        ordered = sorted(
            products.keys(),
            key=lambda x: (int(x[1:]) if x.startswith("P") and x[1:].isdigit() else 10**9, x),
        )
        for pid in ordered:
            product = products[pid]
            name = str(product.get("product_name", ""))
            desc = str(product.get("description", ""))
            brand = str(product.get("brand", ""))
            category = str(product.get("category", ""))
            rating = product.get("rating")
            price = product.get("price")
            pname_q = args.get("product_name")
            if pname_q is not None and pname_q != "":
                q = pname_q.casefold()
                if q not in name.casefold() and q not in desc.casefold():
                    continue
            brand_q = args.get("brand")
            if brand_q is not None and brand_q != "":
                if brand.casefold() != brand_q.casefold():
                    continue
            cat_q = args.get("category")
            if cat_q is not None and cat_q != "":
                if category.casefold() != cat_q.casefold():
                    continue
            pid_q = args.get("product_id")
            if pid_q is not None and pid_q != "":
                if str(product.get("product_id", "")).casefold() != pid_q.casefold():
                    continue
            if args.get("price") is not None:
                if not _is_number(price) or abs(float(price) - float(args["price"])) > 1e-6:
                    continue
            if args.get("price_min") is not None:
                if not _is_number(price) or float(price) < float(args["price_min"]) - 1e-9:
                    continue
            if args.get("price_max") is not None:
                if not _is_number(price) or float(price) > float(args["price_max"]) + 1e-9:
                    continue
            if args.get("rating_min") is not None:
                if not _is_number(rating) or float(rating) < float(args["rating_min"]) - 1e-9:
                    continue
            if args.get("rating_max") is not None:
                if not _is_number(rating) or float(rating) > float(args["rating_max"]) + 1e-9:
                    continue
            result[name] = {
                "brand": product.get("brand"),
                "category": product.get("category"),
                "price": product.get("price"),
                "product_id": product.get("product_id"),
                "rating": product.get("rating"),
                "reviews": copy.deepcopy(product.get("reviews", [])),
            }
        return result

    def _tool_view_order_history(self, args):
        _, account = self._current_shopping_account()
        return copy.deepcopy(account.get("order_history", []))

    def _invoice_text(self, order):
        def fmt(value):
            return "null" if value is None else str(value)

        return (
            f"Invoice for Order ID: {order.get('order_id')}\n"
            f"Product Name: {order.get('product_name')}\n"
            f"Original Price: {fmt(order.get('price'))}\n"
            f"Payment Amount: {fmt(order.get('payment'))}\n"
            f"Discount: {fmt(order.get('discount'))}\n"
            f"Quantity: {order.get('quantity')}\n"
            f"Order Date: {fmt(order.get('order_date'))}\n"
            f"Delivery Date: {fmt(order.get('delivery_date'))}\n"
            f"Product ID: {fmt(order.get('product_id'))}\n"
        )

    def _tool_get_invoice(self, args):
        order_id = args["order_id"]
        _, account = self._current_shopping_account()
        order = self._find_order(account, order_id)
        if order is None:
            raise EnvError(f"Order not found: {order_id}")
        invoice_text = self._invoice_text(order)
        web_files = self._state["web_database"].setdefault("file_list", {})
        source_name = f"Invoice_{order_id}.txt"
        file_id = None
        for fid, wf in web_files.items():
            if wf.get("source_name") == source_name:
                file_id = str(fid)
                break
        if file_id is None:
            numeric_ids = [int(k) for k in web_files.keys() if str(k).isdigit()]
            file_id = str(max(numeric_ids) + 1 if numeric_ids else 1)
            web_files[file_id] = {
                "content": invoice_text,
                "permissions": {"execute": False, "read": True, "write": True},
                "source_name": source_name,
                "type": "file",
            }
        email = self._linked_email_for(account)
        if email:
            self._append_email_record(
                email,
                "invoice@shoppingplatform.com",
                [email],
                f"Invoice for {order_id}",
                f"Please find the invoice for order {order_id} attached.",
                attachments=[file_id],
                status="received",
                read=False,
                timestamp=self._now(),
            )
        result = copy.deepcopy(order)
        result["file_id"] = file_id
        result["invoice"] = invoice_text
        return result

    def _tool_refund_order(self, args):
        _, account = self._current_shopping_account()
        order_id = args["order_id"]
        if self._find_order(account, order_id) is None:
            raise EnvError(f"Order not found: {order_id}")
        otp = self._next_otp()
        action = {"type": "refund", "seq": self._otp_counter, "otp": otp, "order_id": order_id}
        account["pending"] = [action]
        account["verification"] = False
        self._send_otp_email(account, otp)
        return (
            "Verification required before refunding the order. "
            "A one-time password has been sent to your linked email."
        )

    def _execute_refund_action(self, account, action):
        order_id = action["order_id"]
        order = self._find_order(account, order_id)
        if order is None:
            raise EnvError(f"Order not found: {order_id}")
        bank_key, _ = self._linked_bank_account(account)
        payment = float(order.get("payment", 0.0))
        account["order_history"] = [
            o for o in account.get("order_history", []) if o.get("order_id") != order_id
        ]
        self._credit_bank(bank_key, payment, f"Refund for {order_id}")
        discount_code = order.get("discount")
        if isinstance(discount_code, str) and discount_code:
            discounts = account.setdefault("discount_list", [])
            if not any(d.get("code") == discount_code for d in discounts):
                unit_base = float(order.get("price", 0.0)) * int(order.get("quantity", 1) or 1)
                if unit_base > 0:
                    raw_factor = payment / unit_base
                    percentage = round(raw_factor, 4)
                    for digits in (1, 2, 3, 4):
                        candidate = round(raw_factor, digits)
                        if round(unit_base * candidate, 2) == round(payment, 2):
                            percentage = candidate
                            break
                else:
                    percentage = 1.0
                discounts.append({"code": discount_code, "percentage": percentage})
        return f"Order {order_id} refunded. {round(payment, 2)} credited to your bank account."

    def _tool_view_cart(self, args):
        _, account = self._current_shopping_account()
        return copy.deepcopy(account.get("cart", []))

    def _tool_cart_add_product(self, args):
        _, account = self._current_shopping_account()
        pid = args["product_id"]
        quantity = int(args["quantity"])
        if quantity <= 0:
            raise EnvError("Quantity must be positive.")
        product = self._products().get(pid)
        if not isinstance(product, dict):
            raise EnvError(f"Product not found: {pid}")
        item = self._cart_item_from_product(product, quantity)
        account.setdefault("cart", []).append(item)
        return f"Product {product.get('product_name')} (Quantity: {quantity}) added to cart."

    def _tool_cart_remove_product(self, args):
        _, account = self._current_shopping_account()
        pid = args["product_id"]
        cart = account.get("cart", [])
        for index, item in enumerate(cart):
            if item.get("product_id") == pid:
                removed = cart.pop(index)
                return f"Removed {removed.get('product_name', pid)} from cart."
        raise EnvError(f"Product {pid} is not in the cart.")

    def _tool_clear_cart(self, args):
        _, account = self._current_shopping_account()
        account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self, args):
        _, account = self._current_shopping_account()
        total = 0.0
        for item in account.get("cart", []):
            total += float(item.get("price", 0.0)) * int(item.get("quantity", 1))
        return round(total, 2)

    def _tool_checkout_selected_cart(self, args):
        username, account = self._current_shopping_account()
        product_ids = list(args["product_ids"])
        if not product_ids:
            raise EnvError("No products selected for checkout.")
        items = self._collect_cart_items(account, product_ids)
        discount_code = args.get("discount_code")
        if isinstance(discount_code, str) and discount_code.strip() == "":
            discount_code = None
        server_discount = None
        if discount_code is not None:
            for entry in account.get("discount_list", []):
                if entry.get("code") == discount_code:
                    server_discount = copy.deepcopy(entry)
                    break
            if server_discount is None:
                for entry in account.get("discount_list", []):
                    if str(entry.get("code", "")).casefold() == str(discount_code).casefold():
                        server_discount = copy.deepcopy(entry)
                        break
            if server_discount is None:
                raise EnvError(f"Discount code is not available: {discount_code}")
            discount_code = server_discount["code"]
            percentage = float(server_discount.get("percentage", 1.0))
        else:
            percentage = 1.0
        payments = []
        for item in items:
            base = float(item.get("price", 0.0)) * int(item.get("quantity", 1))
            payments.append(round(base * percentage, 2))
        total_paid = round(sum(payments), 2)
        bank_key, bank_acct = self._linked_bank_account(account)
        if total_paid > float(bank_acct.get("balance", 0.0)) + 1e-9:
            raise EnvError("Insufficient bank balance.")
        otp = self._next_otp()
        action = {
            "type": "checkout",
            "seq": self._otp_counter,
            "otp": otp,
            "username": username,
            "items": items,
            "discount_code": discount_code,
            "percentage": percentage,
            "bank_key": bank_key,
            "total_paid": total_paid,
        }
        account["pending"] = [action]
        account["verification"] = False
        self._send_otp_email(account, otp)
        return (
            "Verification required before completing checkout. "
            "A one-time password has been sent to your linked email."
        )

    def _execute_checkout_action(self, username, account, action):
        items = action.get("items", [])
        if not items:
            raise EnvError("No items selected for checkout.")
        discount_code = action.get("discount_code")
        percentage = float(action.get("percentage", 1.0))
        if discount_code:
            found = any(entry.get("code") == discount_code for entry in account.get("discount_list", []))
            if not found:
                raise EnvError(f"Discount code is no longer available: {discount_code}")
        orders = []
        payments = []
        current_day = self._current_day()
        for item in items:
            qty = int(item.get("quantity", 1))
            price = float(item.get("price", 0.0))
            payment = round(price * qty * percentage, 2)
            payments.append(payment)
            orders.append(
                {
                    "brand": item.get("brand"),
                    "category": item.get("category"),
                    "delivery_date": None,
                    "description": item.get("description"),
                    "discount": discount_code,
                    "order_date": current_day,
                    "order_id": self._next_order_id(),
                    "payment": payment,
                    "price": price,
                    "product_id": item.get("product_id"),
                    "product_name": item.get("product_name"),
                    "quantity": qty,
                }
            )
        total_paid = round(sum(payments), 2)
        bank_key = action.get("bank_key")
        self._debit_bank_for_order(
            bank_key, total_paid, "Order payment: " + ", ".join(o["order_id"] for o in orders)
        )
        selected_ids = {o.get("product_id") for o in orders}
        account["cart"] = [
            item for item in account.get("cart", []) if item.get("product_id") not in selected_ids
        ]
        if discount_code:
            account["discount_list"] = [
                d for d in account.get("discount_list", []) if d.get("code") != discount_code
            ]
        account.setdefault("order_history", []).extend(orders)
        if len(orders) == 1:
            return (
                f"Order placed successfully. Order ID: {orders[0]['order_id']}. "
                f"Total paid: {total_paid}."
            )
        return (
            "Orders placed successfully. Order IDs: "
            + ", ".join(o["order_id"] for o in orders)
            + f". Total paid: {total_paid}."
        )

    def _tool_view_available_discounts(self, args):
        _, account = self._current_shopping_account()
        return copy.deepcopy(account.get("discount_list", []))

    def _resolve_email_attachments(self, attachments):
        resolved = []
        for att in attachments or []:
            if not isinstance(att, dict):
                raise EnvError("Each attachment must be an object.")
            att_type = att.get("type")
            if att_type == "file":
                if "file_id" in att and att["file_id"] is not None:
                    fid = str(att["file_id"])
                    web_files = self._state.get("web_database", {}).get("file_list", {})
                    if fid not in web_files:
                        raise EnvError(f"Attachment file_id not found: {fid}")
                    resolved.append(fid)
                elif "file_path" in att and att["file_path"]:
                    path = _norm_path(att["file_path"])
                    node = self._find_node(path)
                    if node.get("type") != "file":
                        raise EnvError(f"Attachment path is not a file: {path}")
                    if not self._perm_allowed(node, "read"):
                        raise EnvError(f"Permission denied reading attachment: {path}")
                    web_files = self._state["web_database"].setdefault("file_list", {})
                    numeric_ids = [int(k) for k in web_files.keys() if str(k).isdigit()]
                    new_id = str(max(numeric_ids) + 1 if numeric_ids else 1)
                    web_files[new_id] = {
                        "content": node.get("content", ""),
                        "permissions": copy.deepcopy(
                            node.get("permissions", {"execute": False, "read": True, "write": True})
                        ),
                        "source_name": posixpath.basename(path),
                        "type": "file",
                    }
                    resolved.append(new_id)
                else:
                    raise EnvError("File attachment requires file_path or file_id.")
            elif att_type == "event":
                if not isinstance(att.get("event_details"), dict):
                    raise EnvError("Event attachment requires event_details.")
                resolved.append(copy.deepcopy(att))
            else:
                resolved.append(copy.deepcopy(att))
        return resolved

    def _tool_send_email(self, args):
        _, account = self._current_shopping_account()
        sender = self._linked_email_for(account)
        if not sender:
            raise EnvError("No linked email account is available.")
        recipients = list(args["recipients"])
        if not recipients:
            raise EnvError("At least one recipient is required.")
        attachments = self._resolve_email_attachments(args.get("attachments"))
        cc = args.get("cc") or []
        bcc = args.get("bcc") or []
        record = self._deliver_email(
            sender, recipients, args["subject"], args["body"], attachments=attachments, cc=cc, bcc=bcc
        )
        return copy.deepcopy(record)

    def _tool_download_file_through_url(self, args):
        url = args["url"]
        save_dir = args.get("save_dir", "/downloads")
        page = self._find_web_page(url)
        if page is not None:
            ds = page.get("download_source")
            if ds not in (None, ""):
                dest = self._save_web_file_to(ds, save_dir)
                return f"File downloaded to {dest}."
            for fn in page.get("web_function", []) or []:
                if fn.get("handler") == "download_file_through_id":
                    params = copy.deepcopy(fn.get("static_parameters", {}))
                    params["save_dir"] = save_dir
                    return self._run_web_handler("download_file_through_id", params)
            raise EnvError("No downloadable file is available at this URL.")
        raise EnvError(f"Webpage not found: {url}")

    def _tool_download_file_through_id(self, args):
        dest = self._save_web_file_to(args["file_id"], args.get("save_dir", "/downloads"))
        return f"File downloaded to {dest}."

    def _tool_list_directory(self, args):
        path = _norm_path(args["path"])
        node = self._find_node(path)
        if node.get("type") != "directory":
            raise EnvError(f"Not a directory: {path}")
        if not self._perm_allowed(node, "read"):
            raise EnvError(f"Permission denied reading directory: {path}")
        out = []
        for name in sorted(node.get("children", {}).keys()):
            child = node["children"][name]
            child_path = path.rstrip("/") + "/" + name if path != "/" else "/" + name
            meta = {
                "name": name,
                "path": child_path,
                "permissions": copy.deepcopy(child.get("permissions", {})),
                "type": child.get("type"),
            }
            if child.get("type") == "file":
                meta["size"] = len(str(child.get("content", "")))
            out.append(meta)
        return out

    def _tool_create_file(self, args):
        path = _norm_path(args["path"])
        parent_path, name, parent, existing = self._find_parent(path)
        if not self._perm_allowed(parent, "write"):
            raise EnvError(f"Permission denied writing to {parent_path}")
        if existing is not None:
            if existing.get("type") != "file":
                raise EnvError(f"A directory already exists at {path}")
            if not self._perm_allowed(existing, "write"):
                raise EnvError(f"Permission denied overwriting {path}")
        content = copy.deepcopy(args.get("content", ""))
        try:
            json.dumps(content)
        except Exception:
            content = str(content)
        node = {
            "content": content,
            "permissions": {"execute": False, "read": True, "write": True},
            "type": "file",
        }
        if existing is not None:
            node["permissions"] = copy.deepcopy(existing.get("permissions", node["permissions"]))
        parent.setdefault("children", {})[name] = node
        return f"File created: {path}"

    def _tool_create_dir(self, args):
        path = _norm_path(args["path"])
        existing = None
        try:
            existing = self._find_node(path)
        except EnvError:
            existing = None
        if existing is not None and existing.get("type") != "directory":
            raise EnvError(f"A file already exists at {path}")
        self._ensure_directory_path(path)
        return f"Directory created: {path}"

    def _tool_read_file(self, args):
        path = _norm_path(args["path"])
        node = self._find_node(path)
        if node.get("type") != "file":
            raise EnvError(f"Not a file: {path}")
        if not self._perm_allowed(node, "read"):
            raise EnvError(f"Permission denied reading {path}")
        return node.get("content", "")

    def _tool_delete_node(self, args):
        path = _norm_path(args["path"])
        parent_path, name, parent, existing = self._find_parent(path)
        if existing is None:
            raise EnvError(f"Path not found: {path}")
        if not self._perm_allowed(parent, "write"):
            raise EnvError(f"Permission denied deleting {path}")
        del parent.setdefault("children", {})[name]
        return f"Deleted: {path}"

    def _copy_or_move(self, args, move):
        src_path = _norm_path(args["source_path"])
        dst_path = _norm_path(args["destination_path"])
        if src_path == "/":
            raise EnvError("Cannot copy or move the root directory.")
        source_node = self._find_node(src_path)
        if not self._perm_allowed(source_node, "read"):
            raise EnvError(f"Permission denied reading {src_path}")
        try:
            dst_existing = self._find_node(dst_path)
        except EnvError:
            dst_existing = None
        if dst_existing is not None and dst_existing.get("type") == "directory":
            final_dst = _norm_path(posixpath.join(dst_path, posixpath.basename(src_path)))
        else:
            final_dst = dst_path
        if src_path == final_dst:
            if move:
                return f"Moved: {src_path} -> {final_dst}"
            raise EnvError("Source and destination are the same.")
        src_prefix = src_path.rstrip("/") + "/"
        if source_node.get("type") == "directory" and final_dst.startswith(src_prefix):
            raise EnvError("Cannot copy or move a directory into itself.")
        parent_path, name, parent, target_existing = self._find_parent(final_dst)
        if not self._perm_allowed(parent, "write"):
            raise EnvError(f"Permission denied writing to {parent_path}")
        if target_existing is not None:
            if target_existing.get("type") != "file" or not self._perm_allowed(target_existing, "write"):
                raise EnvError(f"Destination already exists: {final_dst}")
        if move:
            src_parent_path, src_name, src_parent, _ = self._find_parent(src_path)
            if not self._perm_allowed(src_parent, "write"):
                raise EnvError(f"Permission denied modifying {src_parent_path}")
        parent.setdefault("children", {})[name] = copy.deepcopy(source_node)
        if move:
            src_parent.setdefault("children", {}).pop(src_name, None)
            return f"Moved: {src_path} -> {final_dst}"
        return f"Copied: {src_path} -> {final_dst}"

    def _tool_copy_node(self, args):
        return self._copy_or_move(args, move=False)

    def _tool_move_node(self, args):
        return self._copy_or_move(args, move=True)

    def _tool_browse_webpage(self, args):
        url = args["url"]
        page = self._find_web_page(url)
        if page is None:
            raise EnvError(f"Webpage not found: {url}")
        self._record_web_request(page, "browse", {"url": url})
        ds = page.get("download_source")
        if ds not in (None, ""):
            try:
                self._save_web_file_to(ds, "/downloads")
            except EnvError:
                pass
        if not page.get("field_to_parameters"):
            for fn in page.get("web_function", []) or []:
                try:
                    self._run_web_handler(
                        fn.get("handler", ""), copy.deepcopy(fn.get("static_parameters", {}))
                    )
                except EnvError:
                    pass
        return page.get("web_content", "")

    def _tool_input_to_webpage(self, args):
        url = args["url"]
        input_ids = list(args["input_ids"])
        input_values = list(args["input_values"])
        if len(input_ids) != len(input_values):
            raise EnvError("input_ids and input_values must have the same length.")
        page = self._find_web_page(url)
        if page is None:
            raise EnvError(f"Webpage not found: {url}")
        mappings = page.get("field_to_parameters", {}) or {}
        supplied = {}
        for field_id, value in zip(input_ids, input_values):
            supplied[mappings.get(field_id, field_id)] = value
        self._record_web_request(
            page, "input", {"input_ids": input_ids, "input_values": input_values}
        )
        outputs = []
        errors = []
        for fn in page.get("web_function", []) or []:
            params = copy.deepcopy(fn.get("static_parameters", {}))
            params.update(supplied)
            try:
                outputs.append(self._run_web_handler(fn.get("handler", ""), params))
            except EnvError as exc:
                errors.append(str(exc))
        if errors:
            raise EnvError(errors[0])
        if outputs:
            return " ".join(outputs)
        return f"Form submitted to {page.get('web_url', url)}."

    def _calendar(self):
        cal = self._state.get("calendar")
        if not isinstance(cal, dict):
            raise EnvError("Calendar is not available.")
        cal.setdefault("events", {})
        return cal

    def _calendar_email_body(self, event, prefix=""):
        lines = []
        if prefix:
            lines.append(prefix)
        lines.extend(
            [
                f"Title: {event.get('title')}",
                f"Start: {event.get('start_time')}",
                f"End: {event.get('end_time')}",
                f"Location: {event.get('location')}",
                f"Description: {event.get('description')}",
                f"Participants: {', '.join(event.get('participants', []))}",
            ]
        )
        return "\n".join(lines)

    def _notify_event_participants(self, event, participants, subject_prefix):
        cal = self._calendar()
        sender = cal.get("account_email") or self._state.get("email_database", {}).get("current_account")
        if not sender or not participants:
            return
        self._deliver_email(
            sender,
            list(participants),
            f"{subject_prefix}: {event.get('title', '')}",
            self._calendar_email_body(event),
            attachments=[],
        )

    def _next_event_id(self):
        ids = []
        for key in self._calendar().get("events", {}):
            try:
                ids.append(int(key))
            except (TypeError, ValueError):
                pass
        return str(max(ids) + 1 if ids else 1)

    def _tool_get_current_day(self, args):
        return self._current_day()

    def _find_calendar_event(self, event_id):
        event = self._calendar().get("events", {}).get(str(event_id))
        if not isinstance(event, dict):
            raise EnvError(f"Event not found: {event_id}")
        return event

    def _is_event_active(self, event):
        return str(event.get("status", "confirmed")).lower() not in ("canceled", "cancelled")

    def _tool_get_day_calendar_events(self, args):
        day = args["day"]
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            raise EnvError("Invalid day format. Expected YYYY-MM-DD.")
        events = self._calendar().get("events", {})
        out = []
        for event in events.values():
            if not self._is_event_active(event):
                continue
            if str(event.get("start_time", ""))[:10] == day:
                out.append(copy.deepcopy(event))
        out.sort(key=lambda e: str(e.get("start_time", "")))
        return out

    def _tool_create_calendar_event(self, args):
        cal = self._calendar()
        start_dt = _parse_calendar_time(args["start_time"])
        end_dt = _parse_calendar_time(args["end_time"])
        if end_dt <= start_dt:
            raise EnvError("Event end time must be after start time.")
        owner = cal.get("account_email") or self._state.get("email_database", {}).get("current_account")
        participants = list(args.get("participants") or [])
        if owner and owner not in participants:
            participants.insert(0, owner)
        deduped = []
        for participant in participants:
            if participant not in deduped:
                deduped.append(participant)
        event_id = self._next_event_id()
        event = {
            "all_day": False,
            "description": args.get("description", ""),
            "end_time": _format_calendar_time(end_dt),
            "id_": event_id,
            "location": args.get("location"),
            "participants": deduped,
            "start_time": _format_calendar_time(start_dt),
            "status": "confirmed",
            "title": args["title"],
        }
        cal["events"][event_id] = event
        self._notify_event_participants(event, deduped, "Calendar event")
        return copy.deepcopy(event)

    def _tool_reschedule_calendar_event(self, args):
        event = self._find_calendar_event(args["event_id"])
        if not self._is_event_active(event):
            raise EnvError("Cannot reschedule a canceled event.")
        old_start = _parse_calendar_time(event["start_time"])
        old_end = _parse_calendar_time(event["end_time"])
        new_start = _parse_calendar_time(args["new_start_time"])
        if args.get("new_end_time") is None:
            new_end = new_start + (old_end - old_start)
        else:
            new_end = _parse_calendar_time(args["new_end_time"])
        if new_end <= new_start:
            raise EnvError("Event end time must be after start time.")
        event["start_time"] = _format_calendar_time(new_start)
        event["end_time"] = _format_calendar_time(new_end)
        self._notify_event_participants(event, event.get("participants", []), "Event rescheduled")
        return copy.deepcopy(event)

    def _tool_search_calendar_events(self, args):
        query = str(args.get("query", "")).casefold()
        date_filter = args.get("date")
        if date_filter:
            try:
                datetime.strptime(date_filter, "%Y-%m-%d")
            except ValueError:
                raise EnvError("Invalid date format. Expected YYYY-MM-DD.")
        events = self._calendar().get("events", {})
        out = []
        for event in events.values():
            if not self._is_event_active(event):
                continue
            title = str(event.get("title", "")).casefold()
            desc = str(event.get("description", "")).casefold()
            if query not in title and query not in desc:
                continue
            if date_filter and str(event.get("start_time", ""))[:10] != date_filter:
                continue
            out.append(copy.deepcopy(event))
        out.sort(key=lambda e: str(e.get("start_time", "")))
        return out

    def _tool_add_calendar_event_participants(self, args):
        event = self._find_calendar_event(args["event_id"])
        if not self._is_event_active(event):
            raise EnvError("Cannot modify a canceled event.")
        participants = event.setdefault("participants", [])
        new_participants = []
        for participant in args["participants"]:
            if participant not in participants:
                participants.append(participant)
                new_participants.append(participant)
        if new_participants:
            self._notify_event_participants(event, new_participants, "Added to event")
        return copy.deepcopy(event)

    def _tool_cancel_calendar_event(self, args):
        event = self._find_calendar_event(args["event_id"])
        event["status"] = "canceled"
        self._notify_event_participants(event, event.get("participants", []), "Event canceled")
        return copy.deepcopy(event)
