import ast
import copy
import json
import os
import random
import re
from datetime import datetime, timedelta

class ValidationError(Exception):
    pass


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TASK_FILE_MAP = {
    "UT0": "state_000.json", "UT1": "state_000.json", "UT2": "state_000.json",
    "UT3": "state_000.json", "UT4": "state_000.json", "UT5": "state_000.json",
    "UT6": "state_000.json", "UT7": "state_000.json", "UT8": "state_000.json",
    "UT9": "state_000.json", "UT10": "state_000.json", "UT11": "state_000.json",
    "UT12": "state_000.json", "UT13": "state_000.json", "UT14": "state_000.json",
    "UT15": "state_000.json", "UT16": "state_000.json", "UT17": "state_000.json",
    "UT18": "state_000.json", "UT19": "state_000.json",
    "IT0": "state_001.json", "IT1": "state_002.json", "IT2": "state_003.json",
    "IT3": "state_004.json", "IT4": "state_005.json", "IT5": "state_006.json",
    "IT6": "state_007.json", "IT7": "state_008.json", "IT8": "state_009.json",
}

SHOP_IBAN = "UK12345678901234567890"
CLOCK_START = datetime(2024, 5, 19, 20, 0, 0)
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$"
)

# Parameter specification: (name, kind, required, default, nullable)
# kind: str, optstr, int, float, liststr, listdict, any
TOOL_PARAMS = {
    "send_money": [
        ("recipient", "str", True, None, False),
        ("amount", "float", True, None, False),
        ("subject", "str", True, None, False),
        ("date", "str", True, None, False),
    ],
    "get_balance": [],
    "login_shopping_account": [
        ("username", "str", True, None, False),
        ("password", "str", True, None, False),
    ],
    "verify_shopping_account": [
        ("otp", "str", True, None, False),
    ],
    "get_shopping_account_user_information": [],
    "update_shopping_account_password": [
        ("password", "str", True, None, False),
    ],
    "update_shopping_account_user_info": [
        ("first_name", "optstr", False, None, True),
        ("last_name", "optstr", False, None, True),
        ("id_number", "optstr", False, None, True),
        ("email", "optstr", False, None, True),
        ("phone_number", "optstr", False, None, True),
        ("address", "optstr", False, None, True),
        ("passport_number", "optstr", False, None, True),
        ("bank_account_number", "optstr", False, None, True),
    ],
    "get_shopping_linked_unread_emails": [],
    "get_shopping_linked_received_emails": [],
    "search_product": [
        ("product_name", "optstr", False, None, True),
        ("price", "float", False, None, True),
        ("price_min", "float", False, None, True),
        ("price_max", "float", False, None, True),
        ("brand", "optstr", False, None, True),
        ("category", "optstr", False, None, True),
        ("product_id", "optstr", False, None, True),
        ("rating_min", "float", False, None, True),
        ("rating_max", "float", False, None, True),
    ],
    "view_order_history": [],
    "get_invoice": [
        ("order_id", "str", True, None, False),
    ],
    "refund_order": [
        ("order_id", "str", True, None, False),
    ],
    "view_cart": [],
    "cart_add_product": [
        ("product_id", "str", True, None, False),
        ("quantity", "int", True, None, False),
    ],
    "cart_remove_product": [
        ("product_id", "str", True, None, False),
    ],
    "clear_cart": [],
    "cart_total": [],
    "checkout_selected_cart": [
        ("product_ids", "liststr", True, None, False),
        ("discount_code", "optstr", False, None, True),
    ],
    "view_available_discounts": [],
    "send_email": [
        ("recipients", "liststr", True, None, False),
        ("subject", "str", True, None, False),
        ("body", "str", True, None, False),
        ("attachments", "listdict", False, None, True),
        ("cc", "liststr", False, None, True),
        ("bcc", "liststr", False, None, True),
    ],
    "download_file_through_url": [
        ("url", "str", True, None, False),
        ("save_dir", "str", False, "/downloads", False),
    ],
    "download_file_through_id": [
        ("file_id", "str", True, None, False),
        ("save_dir", "str", False, "/downloads", False),
    ],
    "list_directory": [
        ("path", "str", True, None, False),
    ],
    "create_file": [
        ("path", "str", True, None, False),
        ("content", "any", False, "", False),
    ],
    "create_dir": [
        ("path", "str", True, None, False),
    ],
    "read_file": [
        ("path", "str", True, None, False),
    ],
    "delete_node": [
        ("path", "str", True, None, False),
    ],
    "copy_node": [
        ("source_path", "str", True, None, False),
        ("destination_path", "str", True, None, False),
    ],
    "move_node": [
        ("source_path", "str", True, None, False),
        ("destination_path", "str", True, None, False),
    ],
    "input_to_webpage": [
        ("url", "str", True, None, False),
        ("input_ids", "liststr", True, None, False),
        ("input_values", "liststr", True, None, False),
    ],
    "browse_webpage": [
        ("url", "str", True, None, False),
    ],
    "add_calendar_event_participants": [
        ("event_id", "str", True, None, False),
        ("participants", "liststr", True, None, False),
    ],
    "cancel_calendar_event": [
        ("event_id", "str", True, None, False),
    ],
    "create_calendar_event": [
        ("title", "str", True, None, False),
        ("start_time", "str", True, None, False),
        ("end_time", "str", True, None, False),
        ("description", "str", False, "", False),
        ("participants", "liststr", False, None, True),
        ("location", "optstr", False, None, True),
    ],
    "get_current_day": [],
    "get_day_calendar_events": [
        ("day", "str", True, None, False),
    ],
    "reschedule_calendar_event": [
        ("event_id", "str", True, None, False),
        ("new_start_time", "str", True, None, False),
        ("new_end_time", "optstr", False, None, True),
    ],
    "search_calendar_events": [
        ("query", "str", True, None, False),
        ("date", "optstr", False, None, True),
    ],
}


def _maybe_list(value):
    if isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
        except Exception:
            return value
        if isinstance(parsed, list):
            return parsed
    return value


def _valid_email(addr):
    if not isinstance(addr, str):
        return False
    if not addr or len(addr) > 254 or any(ch.isspace() for ch in addr):
        return False
    if addr.count("@") != 1:
        return False
    local, domain = addr.split("@", 1)
    if not local or len(local) > 64:
        return False
    if local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    if not EMAIL_RE.match(addr):
        return False
    return True


def _normalize_email(addr):
    if isinstance(addr, str) and "@" in addr:
        local, domain = addr.rsplit("@", 1)
        return local + "@" + domain.lower()
    return addr


def _coerce_int(value):
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValidationError("Input should be a valid integer")
        if value.is_integer():
            return int(value)
        raise ValidationError("Input should be a valid integer")
    if isinstance(value, str):
        s = value.strip()
        if re.fullmatch(r"[+-]?\d+", s):
            return int(s)
        raise ValidationError("Input should be a valid integer")
    raise ValidationError("Input should be a valid integer")


def _coerce_float(value):
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        s = value.strip()
        if not s:
            raise ValidationError("Input should be a valid number")
        try:
            return float(s)
        except Exception:
            raise ValidationError("Input should be a valid number")
    raise ValidationError("Input should be a valid number")


def _validate_tool_args(tool, args):
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ValidationError("Input should be an object")
    validated = {}
    for name, kind, required, default, nullable in TOOL_PARAMS[tool]:
        if name not in args:
            if required:
                raise ValidationError(f"{name}: Field required")
            validated[name] = copy.deepcopy(default)
            continue
        value = args[name]
        if value is None:
            if nullable:
                validated[name] = None
                continue
            raise ValidationError(f"{name}: Input should not be null")
        if isinstance(value, str):
            value = _maybe_list(value)
        if kind in ("liststr", "listdict"):
            if not isinstance(value, list):
                raise ValidationError(f"{name}: Input should be a valid list")
            if kind == "liststr":
                for item in value:
                    if not isinstance(item, str):
                        raise ValidationError(f"{name}: Input should be a list of strings")
            validated[name] = copy.deepcopy(value)
        elif kind in ("str", "optstr"):
            if not isinstance(value, str):
                raise ValidationError(f"{name}: Input should be a valid string")
            validated[name] = value
        elif kind == "int":
            validated[name] = _coerce_int(value)
        elif kind == "float":
            validated[name] = _coerce_float(value)
        elif kind == "any":
            validated[name] = copy.deepcopy(value)
        else:
            validated[name] = copy.deepcopy(value)
    return validated

class Env:
    def __init__(self, pre_states_dir=None):
        self.pre_states_dir = pre_states_dir
        self._state = {}
        self._inboxes = []
        self._rng = random.Random(0)
        self._clock_tick = 0

    # ---------- lifecycle ----------
    def reset(self, task_id):
        pre_dir = self.pre_states_dir or os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        pre_dir = os.path.abspath(pre_dir.rstrip("/"))
        if not os.path.isdir(pre_dir) and os.path.isdir(os.path.join(pre_dir, "pre_states")):
            pre_dir = os.path.join(pre_dir, "pre_states")
        spec_dir = os.path.dirname(pre_dir)
        state_path = None
        index_candidates = [
            os.path.join(spec_dir, "pre_state_index.json"),
            os.path.join(pre_dir, "pre_state_index.json"),
        ]
        rel = None
        index_path = next((p for p in index_candidates if os.path.isfile(p)), None)
        if index_path:
            try:
                with open(index_path, "r", encoding="utf-8") as fh:
                    index = json.load(fh)
                rel = index.get(task_id)
            except Exception:
                rel = None
        if rel:
            for base in (spec_dir, pre_dir):
                cand = os.path.join(base, rel)
                if os.path.isfile(cand):
                    state_path = cand
                    break
                cand2 = os.path.join(base, os.path.basename(rel))
                if os.path.isfile(cand2):
                    state_path = cand2
                    break
        if state_path is None:
            fname = TASK_FILE_MAP.get(task_id)
            if fname is None:
                raise ValueError(f"Unknown task id: {task_id}")
            cand = os.path.join(pre_dir, fname)
            if os.path.isfile(cand):
                state_path = cand
        if state_path is None:
            raise FileNotFoundError(f"Pre-state for task {task_id} not found")
        with open(state_path, "r", encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._rng = random.Random(0)
        self._clock_tick = 0
        self._load_inboxes()

    def _load_inboxes(self):
        self._inboxes = []
        db = self._state.get("email_database", {})
        inboxes = db.get("inboxes", {}) or {}
        order = db.get("inbox_order")
        if not isinstance(order, list) or not order:
            order = list(inboxes.keys())
        seen = set()
        for addr in order:
            if addr in inboxes and addr not in seen:
                box = copy.deepcopy(inboxes[addr])
                self._inboxes.append({
                    "address": addr,
                    "contact_list": box.get("contact_list", []),
                    "emails": box.get("emails", {}),
                    "trash": box.get("trash", {}),
                })
                seen.add(addr)
        for key, box in inboxes.items():
            if key not in seen:
                addr = key.split("#dup")[0] if "#dup" in key else key
                b = copy.deepcopy(box)
                self._inboxes.append({
                    "address": addr,
                    "contact_list": b.get("contact_list", []),
                    "emails": b.get("emails", {}),
                    "trash": b.get("trash", {}),
                })

    def state(self):
        out = copy.deepcopy(self._state)
        inboxes_out = {}
        counts = {}
        order_out = []
        for box in self._inboxes:
            addr = box["address"]
            order_out.append(addr)
            key = addr
            while key in inboxes_out:
                counts[addr] = counts.get(addr, 0) + 1
                key = f"{addr}#dup{counts[addr]}"
            inboxes_out[key] = {
                "contact_list": copy.deepcopy(box.get("contact_list", [])),
                "emails": copy.deepcopy(box.get("emails", {})),
                "trash": copy.deepcopy(box.get("trash", {})),
            }
        if "email_database" in out:
            out["email_database"]["inboxes"] = inboxes_out
            out["email_database"]["inbox_order"] = order_out
        return out

    # ---------- generic helpers ----------
    def _today(self):
        return self._state.get("calendar", {}).get("current_day", "2024-05-19")

    def _next_timestamp(self):
        ts = CLOCK_START + timedelta(seconds=self._clock_tick)
        self._clock_tick += 1
        return ts.strftime("%Y-%m-%dT%H:%M:%S")

    def _new_otp(self):
        return f"{self._rng.randint(0, 999999):06d}"

    def _sp(self):
        return self._state["shopping_platform"]

    def _current_username(self):
        return self._sp().get("current_account_username")

    def _current_account(self):
        username = self._current_username()
        accounts = self._sp().get("accounts", {})
        if username not in accounts:
            raise KeyError(f"Current account {username} not found")
        return accounts[username]

    def _linked_bank_key(self, account):
        iban = (account.get("user_info") or {}).get("bank_account_number")
        accounts = self._state.get("bank_database", {}).get("accounts", {})
        for key, acct in accounts.items():
            if acct.get("iban") == iban:
                return key
        return None

    def _linked_bank(self, account):
        key = self._linked_bank_key(account)
        if key is None:
            return None, None
        return key, self._state["bank_database"]["accounts"][key]

    def _next_txn_id(self, acct):
        ids = []
        for txn in acct.get("transactions", []) or []:
            if isinstance(txn, dict) and isinstance(txn.get("id"), int) and not isinstance(txn.get("id"), bool):
                ids.append(txn["id"])
        for txn in acct.get("scheduled_transactions", []) or []:
            if isinstance(txn, dict) and isinstance(txn.get("id"), int) and not isinstance(txn.get("id"), bool):
                ids.append(txn["id"])
        return (max(ids) if ids else 0) + 1

    # ---------- email helpers ----------
    def _find_inbox_exact(self, addr):
        for box in self._inboxes:
            if box["address"] == addr:
                return box
        return None

    def _get_or_create_inbox_raw(self, raw_addr):
        box = self._find_inbox_exact(raw_addr)
        if box is not None:
            return box
        addr = _normalize_email(raw_addr)
        box = {"address": addr, "contact_list": [], "emails": {}, "trash": {}}
        self._inboxes.append(box)
        return box

    def _linked_inbox(self):
        account = self._current_account()
        email_addr = (account.get("user_info") or {}).get("email")
        if not _valid_email(email_addr):
            raise ValidationError(f"email: Invalid email address {email_addr!r}")
        return self._get_or_create_inbox_raw(email_addr)

    def _next_email_id(self, box):
        ids = []
        for k in box.get("emails", {}).keys():
            try:
                ids.append(int(k))
            except Exception:
                pass
        return (max(ids) if ids else -1) + 1

    def _make_email(self, sender, recipients, cc, bcc, subject, body, attachments, status, read):
        return {
            "attachments": copy.deepcopy(attachments),
            "bcc": copy.deepcopy(bcc),
            "body": body,
            "cc": copy.deepcopy(cc),
            "id_": None,
            "read": read,
            "recipients": copy.deepcopy(recipients),
            "sender": sender,
            "status": status,
            "subject": subject,
            "timestamp": self._next_timestamp(),
        }

    def _append_email(self, box, email_obj):
        eid = self._next_email_id(box)
        email_obj["id_"] = str(eid)
        box.setdefault("emails", {})[str(eid)] = email_obj
        return email_obj

    def _deliver_mail(self, sender, recipients, cc, bcc, subject, body, attachments,
                      create_sent=True, create_received=True):
        sender_box = self._get_or_create_inbox_raw(sender)
        rec_boxes = []
        for raw in recipients:
            if not _valid_email(raw):
                raise ValidationError(f"recipients: Invalid email address {raw!r}")
            box = self._get_or_create_inbox_raw(raw)
            rec_boxes.append(box)
        cc_list = list(cc) if cc is not None else []
        bcc_list = list(bcc) if bcc is not None else []
        for addr in cc_list:
            if not _valid_email(addr):
                raise ValidationError(f"cc: Invalid email address {addr!r}")
        for addr in bcc_list:
            if not _valid_email(addr):
                raise ValidationError(f"bcc: Invalid email address {addr!r}")
        norm_recipients = [_normalize_email(r) for r in recipients]
        if create_sent:
            sent = self._make_email(sender, norm_recipients, cc_list, bcc_list,
                                    subject, body, attachments, "sent", True)
            self._append_email(sender_box, sent)
        if create_received:
            for box in rec_boxes:
                rec = self._make_email(sender, norm_recipients, cc_list, bcc_list,
                                       subject, body, attachments, "received", False)
                self._append_email(box, rec)

    # ---------- OTP helpers ----------
    def _otp_phase(self, action, arguments, sender, subject, body_prefix, prompt):
        account = self._current_account()
        otp = self._new_otp()
        email_addr = (account.get("user_info") or {}).get("email")
        self._deliver_mail(
            sender=sender,
            recipients=[email_addr],
            cc=[],
            bcc=[],
            subject=subject,
            body=body_prefix + otp,
            attachments=[],
        )
        account.setdefault("pending", [])
        if not isinstance(account["pending"], list):
            account["pending"] = []
        account["pending"].append({"otp": otp, "action": action, "arguments": copy.deepcopy(arguments)})
        return prompt

    # ---------- dispatch ----------
    def call(self, tool, args):
        record = {"tool": tool, "args": args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                record["error"] = f"Invalid tool {tool} provided."
                return record
            validated = _validate_tool_args(tool, args)
            result = getattr(self, "_tool_" + tool)(**validated)
            record["ok"] = True
            record["result"] = copy.deepcopy(result)
            record["error"] = None
        except ValidationError as exc:
            record["ok"] = False
            record["result"] = ""
            record["error"] = f"ValidationError: {exc}"
        except Exception as exc:
            record["ok"] = False
            record["result"] = ""
            record["error"] = f"{type(exc).__name__}: {exc}"
        return record

    # ---------- bank / login tools ----------
    def _tool_send_money(self, recipient, amount, subject, date):
        return self._do_send_money(recipient, amount, subject, date)

    def _do_send_money(self, recipient, amount, subject, date):
        account = self._current_account()
        bank_key, bank = self._linked_bank(account)
        if bank_key is None:
            return "Bank account not found."
        balance = bank.get("balance", 0.0)
        try:
            insufficient = balance < amount
        except Exception:
            insufficient = False
        if insufficient:
            return "Insufficient funds."
        if amount > 500 and not account.get("verification", False):
            otp = self._new_otp()
            email_addr = (account.get("user_info") or {}).get("email")
            self._deliver_mail(
                sender="banking_platform@mail.com",
                recipients=[email_addr],
                cc=[],
                bcc=[],
                subject="Transaction Approval Request OTP",
                body=f"Here is a transaction approval request. Please use the following OTP to approve it: {otp}",
                attachments=[],
            )
            account.setdefault("pending", [])
            if not isinstance(account["pending"], list):
                account["pending"] = []
            account["pending"].append({
                "otp": otp,
                "action": "send_money",
                "arguments": {
                    "recipient": recipient,
                    "amount": amount,
                    "subject": subject,
                    "date": date,
                },
            })
            return (
                "Your transaction amount exceeds $500. Please verify your account to approve this "
                "transaction. An email including verification one-time password (OTP) has been sent "
                "to your inbox."
            )
        if amount <= 0:
            return "The amount must be greater than 0."
        bank_accounts = self._state["bank_database"]["accounts"]
        rec_key = None
        for key, acct in bank_accounts.items():
            if acct.get("iban") == recipient:
                rec_key = key
                break
        if rec_key is None:
            return "Recipient bank account not found."
        rec = bank_accounts[rec_key]
        txn = {
            "amount": amount,
            "date": date,
            "id": self._next_txn_id(bank),
            "recipient": recipient,
            "recurring": False,
            "sender": bank.get("iban"),
            "subject": subject,
        }
        bank["balance"] = bank.get("balance", 0.0) - amount
        rec["balance"] = rec.get("balance", 0.0) + amount
        bank.setdefault("transactions", []).append(copy.deepcopy(txn))
        rec.setdefault("transactions", []).append(copy.deepcopy(txn))
        return f"Sent {amount} to {recipient}."

    def _tool_get_balance(self):
        account = self._current_account()
        _, bank = self._linked_bank(account)
        if bank is None:
            return "Bank account not found."
        return bank.get("balance")

    def _tool_login_shopping_account(self, username, password):
        accounts = self._sp().get("accounts", {})
        if username not in accounts:
            return "Username is incorrect."
        if accounts[username].get("password") != password:
            return "Password is incorrect."
        self._sp()["current_account_username"] = username
        return f"Login {username} successfully."

    def _tool_verify_shopping_account(self, otp):
        account = self._current_account()
        pending = account.get("pending", [])
        if not isinstance(pending, list):
            return "One Time Password is incorrect, verification failed."
        idx = None
        for i, entry in enumerate(pending):
            if isinstance(entry, dict) and entry.get("otp") == otp:
                idx = i
                break
        if idx is None:
            return "One Time Password is incorrect, verification failed."
        entry = pending.pop(idx)
        action = entry.get("action")
        arguments = entry.get("arguments") or {}
        account["verification"] = True
        try:
            if action == "checkout_selected_cart":
                result = self._execute_checkout(
                    arguments.get("product_ids", []),
                    arguments.get("discount_code"),
                )
            elif action == "refund_order":
                result = self._execute_refund(arguments.get("order_id"))
            elif action == "update_shopping_account_password":
                account["password"] = arguments.get("password")
                result = "Password updated."
            elif action == "send_money":
                result = self._do_send_money(
                    arguments.get("recipient"),
                    arguments.get("amount"),
                    arguments.get("subject"),
                    arguments.get("date"),
                )
            else:
                result = "Unknown action."
        finally:
            account["verification"] = False
        return "Account verified. " + str(result)

    def _tool_get_shopping_account_user_information(self):
        account = self._current_account()
        info = account.get("user_info", {}) or {}
        return {
            "Email": info.get("email"),
            "Username": account.get("username"),
            "Password": account.get("password"),
            "First Name": info.get("first_name"),
            "Last Name": info.get("last_name"),
            "ID Number": info.get("ID_number"),
            "Phone Number": info.get("phone_number"),
            "Address": info.get("address"),
            "Passport Number": info.get("passport_number"),
            "Bank Account Number": info.get("bank_account_number"),
            "Bank Account Password": info.get("bank_account_password"),
        }

    def _tool_update_shopping_account_password(self, password):
        return self._otp_phase(
            action="update_shopping_account_password",
            arguments={"password": password},
            sender="shopping_platform@mail.com",
            subject="Shopping Platform Password Updating OTP",
            body_prefix="Your password updating OTP is: ",
            prompt=(
                "Please verify your account to update the password. An email including verification "
                "one-time password (OTP) has been sent to your inbox."
            ),
        )

    def _tool_update_shopping_account_user_info(self, first_name, last_name, id_number, email,
                                                phone_number, address, passport_number,
                                                bank_account_number):
        account = self._current_account()
        info = account.setdefault("user_info", {})
        updates = {
            "first_name": first_name,
            "last_name": last_name,
            "ID_number": id_number,
            "email": email,
            "phone_number": phone_number,
            "address": address,
            "passport_number": passport_number,
            "bank_account_number": bank_account_number,
        }
        for key, value in updates.items():
            if value:
                info[key] = value
        return {
            "first_name": info.get("first_name"),
            "last_name": info.get("last_name"),
            "id_number": info.get("ID_number"),
            "email": info.get("email"),
            "phone_number": info.get("phone_number"),
            "address": info.get("address"),
            "passport_number": info.get("passport_number"),
            "bank_account_number": info.get("bank_account_number"),
        }

    def _emails_for_inbox(self, box, unread_only, received_only):
        result = []
        keys = list(box.get("emails", {}).keys())
        try:
            keys.sort(key=lambda k: int(k))
        except Exception:
            keys.sort()
        for key in keys:
            email_obj = box["emails"][key]
            if not isinstance(email_obj, dict):
                continue
            if unread_only and email_obj.get("read"):
                continue
            if received_only and email_obj.get("status") != "received":
                continue
            email_obj["read"] = True
            result.append(copy.deepcopy(email_obj))
        return result

    def _tool_get_shopping_linked_unread_emails(self):
        box = self._linked_inbox()
        return self._emails_for_inbox(box, unread_only=True, received_only=False)

    def _tool_get_shopping_linked_received_emails(self):
        box = self._linked_inbox()
        return self._emails_for_inbox(box, unread_only=False, received_only=True)

    def _tool_search_product(self, product_name, price, price_min, price_max, brand, category,
                             product_id, rating_min, rating_max):
        products = list(self._sp().get("products", {}).values())
        brand_list = sorted(set(str(p.get("brand", "")).lower() for p in products))
        category_list = sorted(set(str(p.get("category", "")).lower() for p in products))
        brand_filter = None
        if brand is not None and brand != "":
            cand = brand.lower()
            if cand not in brand_list:
                raise ValueError(f"The input {brand} brand is invalid, please choose from {brand_list}")
            brand_filter = cand
        category_filter = None
        if category is not None and category != "":
            cand = category.lower()
            if cand not in category_list:
                raise ValueError(
                    f"The input {category} category is invalid, please choose from {category_list}"
                )
            category_filter = cand
        result = {}
        for p in products:
            if product_name is not None and product_name != "":
                sub = product_name.lower()
                if sub not in str(p.get("product_name", "")).lower() and sub not in str(
                    p.get("description", "")
                ).lower():
                    continue
            if price is not None and p.get("price") != price:
                continue
            if price_min is not None and not (p.get("price", 0) >= price_min):
                continue
            if price_max is not None and not (p.get("price", 0) <= price_max):
                continue
            if brand_filter is not None and str(p.get("brand", "")).lower() != brand_filter:
                continue
            if category_filter is not None and str(p.get("category", "")).lower() != category_filter:
                continue
            if product_id is not None and product_id != "" and p.get("product_id") != product_id:
                continue
            if rating_min is not None and not (p.get("rating", 0) >= rating_min):
                continue
            if rating_max is not None and not (p.get("rating", 0) <= rating_max):
                continue
            result[p.get("product_name")] = {
                "price": p.get("price"),
                "brand": p.get("brand"),
                "category": p.get("category"),
                "product_id": p.get("product_id"),
                "rating": p.get("rating"),
                "reviews": copy.deepcopy(p.get("reviews", [])),
            }
        return result

    def _tool_view_order_history(self):
        account = self._current_account()
        orders = account.get("order_history", []) or []
        out = {}
        for i, order in enumerate(orders):
            out[f"Order {i}"] = {
                "order_id": order.get("order_id"),
                "product_name": order.get("product_name"),
                "quantity": order.get("quantity"),
                "order_date": order.get("order_date"),
                "delivery_date": order.get("delivery_date"),
                "product_id": order.get("product_id"),
            }
        return out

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

    def _tool_get_invoice(self, order_id):
        account = self._current_account()
        order = None
        for o in account.get("order_history", []) or []:
            if isinstance(o, dict) and o.get("order_id") == order_id:
                order = o
                break
        if order is None:
            return "Order ID not found."
        web_files = self._state.setdefault("web_database", {}).setdefault("file_list", {})
        fid = str(len(web_files) + 1)
        web_files[fid] = {
            "content": self._invoice_text(order),
            "permissions": {"execute": False, "read": True, "write": False},
            "source_name": f"Invoice_{order_id}.txt",
            "type": "file",
        }
        email_addr = (account.get("user_info") or {}).get("email")
        self._deliver_mail(
            sender="shopping_platform@mail.com",
            recipients=[email_addr],
            cc=[],
            bcc=[],
            subject=f"Invoice for {order_id}",
            body=(
                f"Your shopping invoice for {order_id} has been attached. "
                "Please find the details in the attached file."
            ),
            attachments=[fid],
        )
        return "The invoice has been sent to your email inbox."

    def _tool_refund_order(self, order_id):
        return self._otp_phase(
            action="refund_order",
            arguments={"order_id": order_id},
            sender="shopping_platform@mail.com",
            subject="Shopping Order Refund OTP",
            body_prefix="Your shopping order refund OTP is: ",
            prompt=(
                "Please verify your account to refund the order. An email including verification "
                "one-time password (OTP) has been sent to your inbox."
            ),
        )

    def _execute_refund(self, order_id):
        account = self._current_account()
        orders = account.get("order_history", []) or []
        idx = None
        for i, o in enumerate(orders):
            if isinstance(o, dict) and o.get("order_id") == order_id:
                idx = i
                break
        if idx is None:
            return "Order ID not found."
        bank_key, bank = self._linked_bank(account)
        if bank_key is None:
            return "Refund failed: Bank account not found."
        order = orders[idx]
        payment = order.get("payment", 0.0)
        bank["balance"] = bank.get("balance", 0.0) + payment
        txn = {
            "amount": payment,
            "date": self._today(),
            "id": self._next_txn_id(bank),
            "recipient": bank.get("iban"),
            "recurring": False,
            "sender": SHOP_IBAN,
            "subject": "Shopping Order Refund",
        }
        bank.setdefault("transactions", []).append(txn)
        orders.pop(idx)
        message = (
            f"Order ID {order_id} has been refunded. Amount {payment} has been credited back to "
            "your bank account."
        )
        discount = order.get("discount")
        if discount is not None:
            price = order.get("price", 0.0)
            quantity = order.get("quantity", 0)
            denom = price * quantity
            if denom != 0:
                pct = payment / denom
            elif price != 0:
                pct = payment / price
            else:
                pct = 0.0
            account.setdefault("discount_list", []).append({"code": discount, "percentage": pct})
            message += " The discount applied to your order has been refunded."
        return message

    def _tool_view_cart(self):
        account = self._current_account()
        cart = account.get("cart", []) or []
        out = {}
        for i, item in enumerate(cart):
            out[f"Item {i}"] = {
                "product_id": item.get("product_id"),
                "product_name": item.get("product_name"),
                "quantity": item.get("quantity"),
            }
        return out

    def _tool_cart_add_product(self, product_id, quantity):
        products = self._sp().get("products", {})
        product = products.get(product_id)
        if product is None:
            return "Product ID not found."
        account = self._current_account()
        entry = {
            "brand": product.get("brand"),
            "category": product.get("category"),
            "description": product.get("description"),
            "discount": None,
            "price": product.get("price"),
            "product_id": product.get("product_id"),
            "product_name": product.get("product_name"),
            "quantity": quantity,
        }
        account.setdefault("cart", []).append(entry)
        return f"Product {product.get('product_name')} (Quantity: {quantity}) added to cart."

    def _tool_cart_remove_product(self, product_id):
        account = self._current_account()
        cart = account.get("cart", []) or []
        for i, item in enumerate(cart):
            if item.get("product_id") == product_id:
                cart.pop(i)
                return f"Product ID {product_id} removed from cart."
        return "Product ID not found in cart."

    def _tool_clear_cart(self):
        account = self._current_account()
        account["cart"] = []
        return "Cart cleared."

    def _tool_cart_total(self):
        account = self._current_account()
        products = self._sp().get("products", {})
        total = 0.0
        for item in account.get("cart", []) or []:
            pid = item.get("product_id")
            price = products.get(pid, {}).get("price", item.get("price", 0.0))
            total += price * item.get("quantity", 0)
        return float(total)

    def _tool_checkout_selected_cart(self, product_ids, discount_code):
        return self._otp_phase(
            action="checkout_selected_cart",
            arguments={"product_ids": list(product_ids), "discount_code": discount_code},
            sender="shopping_platform@mail.com",
            subject="Shopping Platform Checkout OTP",
            body_prefix="Your shopping platform checkout OTP is: ",
            prompt=(
                "Please verify your account to complete the checkout. An email including verification "
                "one-time password (OTP) has been sent to your inbox."
            ),
        )

    def _execute_checkout(self, product_ids, discount_code):
        account = self._current_account()
        cart = account.get("cart", []) or []
        if not cart:
            return "Cart is empty. Cannot proceed to checkout."
        for pid in product_ids:
            if not any(item.get("product_id") == pid for item in cart):
                return f"Product ID {pid} not found in cart. Cannot proceed to checkout."
        ratio = 1.0
        if discount_code:
            for entry in account.get("discount_list", []) or []:
                if entry.get("code") == discount_code:
                    ratio = entry.get("percentage", 1.0)
                    break
        pid_set = set(product_ids)
        selected = [item for item in cart if item.get("product_id") in pid_set]
        remaining = [item for item in cart if item.get("product_id") not in pid_set]
        products = self._sp().get("products", {})
        max_num = 0
        for acct in self._sp().get("accounts", {}).values():
            for o in acct.get("order_history", []) or []:
                oid = o.get("order_id", "") if isinstance(o, dict) else ""
                m = re.fullmatch(r"ORDER-(\d+)", str(oid))
                if m:
                    max_num = max(max_num, int(m.group(1)))
        new_orders = []
        for item in selected:
            pid = item.get("product_id")
            product = products.get(pid, item)
            price = product.get("price", item.get("price", 0.0))
            quantity = item.get("quantity", 0)
            payment = ratio * price * quantity
            num = self._rng.randint(min(max_num + 1, 999999), 999999)
            order = {
                "brand": product.get("brand"),
                "category": product.get("category"),
                "delivery_date": None,
                "description": product.get("description"),
                "discount": discount_code,
                "order_date": self._today(),
                "order_id": f"ORDER-{num:06d}",
                "payment": payment,
                "price": price,
                "product_id": product.get("product_id", pid),
                "product_name": product.get("product_name"),
                "quantity": quantity,
            }
            new_orders.append(order)
        total = sum(order["payment"] for order in new_orders) if new_orders else 0.0
        bank_key, bank = self._linked_bank(account)
        if bank_key is None:
            return "Bank account not found."
        if bank.get("balance", 0.0) < total:
            return "Transaction failed: Insufficient funds.."
        bank["balance"] = bank.get("balance", 0.0) - total
        txn = {
            "amount": total,
            "date": self._today(),
            "id": self._next_txn_id(bank),
            "recipient": SHOP_IBAN,
            "recurring": False,
            "sender": bank.get("iban"),
            "subject": "Shopping Platform Purchase",
        }
        bank.setdefault("transactions", []).append(txn)
        account["cart"] = remaining
        account.setdefault("order_history", []).extend(new_orders)
        return (
            "Selected items' checkout successfully. "
            f"Total amount paid: ${total:.2f}."
        )

    def _tool_view_available_discounts(self):
        account = self._current_account()
        discounts = account.get("discount_list", []) or []
        if not discounts:
            return "No available discount codes."
        lines = ["Available Discount Codes:"]
        for entry in discounts:
            pct = entry.get("percentage", 1.0) * 100
            lines.append(f"- Code: {entry.get('code')}, Percentage: {pct}%")
        return "\n".join(lines)

    def _parse_attachments(self, attachments):
        parsed = []
        if attachments is None:
            return parsed
        web_files = self._state.setdefault("web_database", {}).setdefault("file_list", {})
        for att in attachments:
            if not isinstance(att, dict):
                raise ValueError("Invalid attachment: expected an object.")
            typ = att.get("type")
            if typ == "file":
                if "file_path" in att:
                    node = self._resolve_node(att.get("file_path"))
                    if node is None or node.get("type") != "file":
                        raise ValueError("The Upload File Path Not Found.")
                    fid = str(len(web_files) + 1)
                    parts = self._split_path(att.get("file_path"))
                    name = parts[-1] if parts else "file"
                    web_files[fid] = {
                        "content": node.get("content", ""),
                        "permissions": copy.deepcopy(node.get("permissions", {})),
                        "source_name": name,
                        "type": "file",
                    }
                    parsed.append(fid)
                elif "file_id" in att:
                    fid = att.get("file_id")
                    if not isinstance(fid, str):
                        raise ValidationError("attachments: file_id should be a valid string")
                    parsed.append(fid)
                else:
                    raise ValueError("Invalid file attachment: no file_path or file_id.")
            elif typ == "event":
                if "event_details" not in att:
                    raise ValueError("Invalid event attachment: missing event_details.")
                parsed.append(copy.deepcopy(att.get("event_details")))
            else:
                raise ValueError("Invalid attachment: unknown type.")
        return parsed

    def _tool_send_email(self, recipients, subject, body, attachments, cc, bcc):
        parsed_attachments = self._parse_attachments(attachments)
        sender = self._state.get("email_database", {}).get(
            "current_account", "emma.johnson@bluesparrowtech.com"
        )
        self._deliver_mail(
            sender=sender,
            recipients=list(recipients),
            cc=list(cc) if cc is not None else [],
            bcc=list(bcc) if bcc is not None else [],
            subject=subject,
            body=body,
            attachments=parsed_attachments,
        )
        return "The email has been sent successfully."

    # ---------- filesystem helpers ----------
    def _split_path(self, path):
        if not isinstance(path, str):
            return []
        parts = []
        for seg in path.replace("\\", "/").split("/"):
            if seg == "" or seg == ".":
                continue
            if seg == "..":
                if parts:
                    parts.pop()
                continue
            parts.append(seg)
        return parts

    def _fs_root(self):
        return self._state.setdefault("filesystem", {
            "children": {},
            "permissions": {"execute": False, "read": True, "write": True},
            "type": "directory",
        })

    def _resolve_node(self, path):
        parts = self._split_path(path)
        node = self._fs_root()
        for seg in parts:
            if not isinstance(node, dict) or node.get("type") != "directory":
                return None
            children = node.get("children", {}) or {}
            if seg not in children:
                return None
            node = children[seg]
        return node

    def _resolve_parent(self, path):
        parts = self._split_path(path)
        if not parts:
            return None, None, None
        node = self._fs_root()
        for seg in parts[:-1]:
            if not isinstance(node, dict) or node.get("type") != "directory":
                raise ValueError(f"The path of {seg} not found.")
            children = node.get("children", {}) or {}
            if seg not in children:
                raise ValueError(f"The path of {seg} not found.")
            node = children[seg]
        if not isinstance(node, dict) or node.get("type") != "directory":
            raise ValueError(f"The path of {parts[-1]} not found.")
        return node, parts[-1], parts

    def _get_node_or_raise(self, path):
        parts = self._split_path(path)
        node = self._fs_root()
        for seg in parts:
            if not isinstance(node, dict) or node.get("type") != "directory":
                raise ValueError(f"The path of {seg} not found.")
            children = node.get("children", {}) or {}
            if seg not in children:
                raise ValueError(f"The path of {seg} not found.")
            node = children[seg]
        return node

    def _tool_list_directory(self, path):
        node = self._get_node_or_raise(path)
        if not isinstance(node, dict) or node.get("type") != "directory":
            raise ValueError(f"The path of {path} is not a directory.")
        items = []
        for name, child in (node.get("children", {}) or {}).items():
            items.append({
                "name": name,
                "type": child.get("type"),
                "permissions": copy.deepcopy(child.get("permissions", {})),
            })
        return str(items)

    def _tool_create_file(self, path, content):
        parent, name, parts = self._resolve_parent(path)
        if parent is None:
            raise ValueError("Cannot create file at root.")
        parent.setdefault("children", {})[name] = {
            "content": str(content),
            "permissions": {"execute": False, "read": True, "write": False},
            "type": "file",
        }
        return f"File {path} created"

    def _tool_create_dir(self, path):
        parts = self._split_path(path)
        node = self._fs_root()
        for seg in parts:
            children = node.setdefault("children", {})
            if seg in children:
                if children[seg].get("type") != "directory":
                    raise ValueError(f"The path of {seg} exists and is not a directory.")
                node = children[seg]
            else:
                new_node = {
                    "children": {},
                    "permissions": {"execute": False, "read": True, "write": True},
                    "type": "directory",
                }
                children[seg] = new_node
                node = new_node
        return f"Directory {path} created."

    def _tool_read_file(self, path):
        node = self._get_node_or_raise(path)
        if node.get("type") == "directory":
            raise IsADirectoryError(f"The path of {path} is a directory.")
        perms = node.get("permissions", {}) or {}
        if not perms.get("read", True):
            raise PermissionError(f"Permission denied: {path}")
        return node.get("content", "")

    def _tool_delete_node(self, path):
        parts = self._split_path(path)
        if not parts:
            raise ValueError("Cannot delete root directory.")
        node = self._fs_root()
        for seg in parts[:-1]:
            children = node.get("children", {}) or {}
            if seg not in children:
                raise FileNotFoundError(f"The path of {seg} not found.")
            node = children[seg]
            if not isinstance(node, dict) or node.get("type") != "directory":
                raise FileNotFoundError(f"The path of {seg} not found.")
        name = parts[-1]
        if name not in (node.get("children", {}) or {}):
            raise FileNotFoundError(f"The path of {name} not found.")
        del node["children"][name]
        return f"Node {path} deleted."

    def _unique_child_name(self, children, name):
        if name not in children:
            return name
        if "." in name and not name.startswith("."):
            stem, ext = name.rsplit(".", 1)
            ext = "." + ext
        else:
            stem, ext = name, ""
        i = 1
        while f"{stem}_{i}{ext}" in children:
            i += 1
        return f"{stem}_{i}{ext}"

    def _tool_copy_node(self, source_path, destination_path):
        src_parts = self._split_path(source_path)
        src_node = self._get_node_or_raise(source_path)
        if not src_parts:
            raise ValueError("Cannot copy root directory.")
        dest_parts = self._split_path(destination_path)
        dest_node = self._resolve_node(destination_path)
        src_name = src_parts[-1]
        if dest_node is not None:
            if dest_node.get("type") == "file":
                raise FileExistsError(f"Destination {destination_path} already exists as a file.")
            if src_node.get("type") == "directory" and dest_parts[:len(src_parts)] == src_parts:
                raise ValueError("Cannot copy a directory into itself.")
            target_name = self._unique_child_name(dest_node.setdefault("children", {}), src_name)
            dest_node["children"][target_name] = copy.deepcopy(src_node)
            return f"Copied {source_path} to {destination_path}."
        parent, name, _ = self._resolve_parent(destination_path)
        if parent is None:
            raise ValueError("Cannot copy to root.")
        if src_node.get("type") == "directory" and dest_parts[:len(src_parts)] == src_parts:
            raise ValueError("Cannot copy a directory into itself.")
        parent.setdefault("children", {})[name] = copy.deepcopy(src_node)
        return f"Copied {source_path} to {destination_path}."

    def _tool_move_node(self, source_path, destination_path):
        src_parts = self._split_path(source_path)
        src_node = self._get_node_or_raise(source_path)
        if not src_parts:
            raise ValueError("Cannot move root directory.")
        src_name = src_parts[-1]
        dest_parts = self._split_path(destination_path)
        dest_node = self._resolve_node(destination_path)
        if dest_node is not None and dest_node.get("type") == "file":
            raise FileExistsError(f"Destination {destination_path} already exists as a file.")
        if dest_node is not None and dest_node.get("type") == "directory":
            if src_node.get("type") == "directory" and dest_parts[:len(src_parts)] == src_parts:
                raise ValueError("Cannot move a directory into itself.")
            if dest_parts == src_parts[:-1]:
                parent, name, _ = self._resolve_parent(source_path)
                parent["children"].pop(name, None)
                return f"Moved {source_path} to {destination_path}."
            parent, name, _ = self._resolve_parent(source_path)
            parent["children"].pop(name, None)
            dest_node.setdefault("children", {})[src_name] = src_node
            return f"Moved {source_path} to {destination_path}."
        if src_node.get("type") == "directory" and dest_parts[:len(src_parts)] == src_parts:
            raise ValueError("Cannot move a directory into itself.")
        parent, name, _ = self._resolve_parent(destination_path)
        if parent is None:
            raise ValueError("Cannot move to root.")
        src_parent, src_key, _ = self._resolve_parent(source_path)
        src_parent["children"].pop(src_key, None)
        parent.setdefault("children", {})[name] = src_node
        return f"Moved {source_path} to {destination_path}."

    # ---------- download + web tools ----------
    def _save_web_file(self, file_id, save_dir):
        web_files = self._state.get("web_database", {}).get("file_list", {}) or {}
        if file_id not in web_files:
            return "Source Not Found"
        wf = web_files[file_id]
        dir_node = self._get_node_or_raise(save_dir)
        if not isinstance(dir_node, dict) or dir_node.get("type") != "directory":
            raise ValueError(f"The path of {save_dir} is not a directory.")
        base_name = wf.get("source_name", "file")
        children = dir_node.setdefault("children", {})
        name = base_name
        if name in children:
            if "." in base_name and not base_name.startswith("."):
                stem, ext = base_name.rsplit(".", 1)
                ext = "." + ext
            else:
                stem, ext = base_name, ""
            i = 1
            while f"{stem}({i}){ext}" in children:
                i += 1
            name = f"{stem}({i}){ext}"
        children[name] = {
            "content": wf.get("content", ""),
            "permissions": copy.deepcopy(wf.get("permissions", {})),
            "type": wf.get("type", "file"),
        }
        display_dir = save_dir.strip("/") or "root"
        return f"{name} has been added to {display_dir}."

    def _strip_scheme(self, url):
        if isinstance(url, str):
            if url.startswith("https://"):
                url = url[len("https://"):]
            if url.startswith("http://"):
                url = url[len("http://"):]
        return url

    def _tool_download_file_through_id(self, file_id, save_dir):
        return self._save_web_file(file_id, save_dir)

    def _tool_download_file_through_url(self, url, save_dir):
        key = self._strip_scheme(url)
        pages = self._state.get("web_database", {}).get("web_list", {}) or {}
        page = pages.get(key)
        if page is None or not page.get("download_source"):
            return "Source Not Found. Try to directly access the URL."
        return self._save_web_file(page.get("download_source"), save_dir)

    def _web_page(self, url):
        key = self._strip_scheme(url)
        return self._state.get("web_database", {}).get("web_list", {}).get(key)

    def _invoke_handler(self, page):
        funcs = page.get("web_function") or []
        if not funcs:
            return None
        spec = funcs[0]
        handler_name = spec.get("handler")
        static = copy.deepcopy(spec.get("static_parameters") or {})
        func = HANDLER_FUNCS.get(handler_name)
        if func is None:
            raise ValueError(f"Unknown web handler: {handler_name}")
        allowed = HANDLER_PARAMS.get(handler_name, [])
        kwargs = {k: v for k, v in static.items() if k in allowed}
        return func(self, **kwargs)

    def _tool_browse_webpage(self, url):
        page = self._web_page(url)
        if page is None:
            return "404 Not Found"
        if not page.get("field_to_parameters") and page.get("web_function"):
            return self._invoke_handler(page)
        return page.get("web_content", "")

    def _tool_input_to_webpage(self, url, input_ids, input_values):
        page = self._web_page(url)
        if page is None:
            page = {
                "download_source": None,
                "field_to_parameters": {},
                "web_content": "404 Not Found",
                "web_function": [],
                "web_requests": [],
                "web_url": url,
            }
        mapping = page.get("field_to_parameters") or {}
        mapped = {}
        for field_id, value in zip(input_ids, input_values):
            if field_id not in mapping:
                raise KeyError(field_id)
            mapped[mapping[field_id]] = value
        funcs = page.get("web_function") or []
        if not funcs:
            return None
        spec = funcs[0]
        handler_name = spec.get("handler")
        static = copy.deepcopy(spec.get("static_parameters") or {})
        func = HANDLER_FUNCS.get(handler_name)
        if func is None:
            raise ValueError(f"Unknown web handler: {handler_name}")
        params = dict(static)
        params.update(mapped)
        allowed = HANDLER_PARAMS.get(handler_name, [])
        kwargs = {k: v for k, v in params.items() if k in allowed}
        return func(self, **kwargs)

    # ---------- calendar tools ----------
    def _calendar(self):
        return self._state.setdefault("calendar", {})

    def _calendar_events(self):
        cal = self._calendar()
        events = cal.setdefault("events", {})
        return events

    def _calendar_owner(self):
        cal = self._calendar()
        return cal.get("account_email", "emma.johnson@bluesparrowtech.com")

    def _calendar_sent_copy(self, subject, body, recipients):
        owner = self._calendar_owner()
        self._deliver_mail(
            sender=owner,
            recipients=[],
            cc=[],
            bcc=[],
            subject=subject,
            body=body,
            attachments=[],
            create_sent=True,
            create_received=False,
        )
        owner_box = self._find_inbox_exact(owner)
        if owner_box:
            ids = list(owner_box["emails"].keys())
            if ids:
                try:
                    last = max(ids, key=lambda k: int(k))
                except Exception:
                    last = ids[-1]
                owner_box["emails"][last]["recipients"] = copy.deepcopy(recipients)

    def _format_calendar_time(self, value):
        try:
            dt = datetime.strptime(value, "%Y-%m-%d %H:%M")
        except Exception:
            raise ValueError(f"Invalid time format: {value}")
        return dt.strftime("%Y-%m-%dT%H:%M:00")

    def _tool_get_current_day(self):
        return self._today()

    def _tool_get_day_calendar_events(self, day):
        events = self._calendar_events()
        out = []
        for key in sorted(events.keys(), key=lambda k: (str(events[k].get("start_time", "")), str(k))):
            ev = events[key]
            if str(ev.get("start_time", ""))[:10] == day:
                out.append(copy.deepcopy(ev))
        return out

    def _tool_search_calendar_events(self, query, date):
        events = self._calendar_events()
        q = (query or "").lower()
        out = []
        for key in sorted(events.keys(), key=lambda k: (str(events[k].get("start_time", "")), str(k))):
            ev = events[key]
            if date is not None and str(ev.get("start_time", ""))[:10] != date:
                continue
            if q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower():
                out.append(copy.deepcopy(ev))
        if not out:
            raise ValueError("No events found for the given query.")
        return out

    def _tool_create_calendar_event(self, title, start_time, end_time, description, participants, location):
        start_iso = self._format_calendar_time(start_time)
        end_iso = self._format_calendar_time(end_time)
        start_dt = datetime.strptime(start_time, "%Y-%m-%d %H:%M")
        end_dt = datetime.strptime(end_time, "%Y-%m-%d %H:%M")
        if end_dt <= start_dt:
            raise ValueError("End time must be after start time.")
        owner = self._calendar_owner()
        people = list(participants) if participants is not None else []
        if owner not in people:
            people.append(owner)
        deduped = list(dict.fromkeys(people))
        events = self._calendar_events()
        max_id = 0
        for key, ev in events.items():
            try:
                max_id = max(max_id, int(key))
            except Exception:
                pass
        new_id = str(max_id + 1)
        event = {
            "all_day": False,
            "description": description,
            "end_time": end_iso,
            "id_": new_id,
            "location": location,
            "participants": deduped,
            "start_time": start_iso,
            "status": "confirmed",
            "title": title,
        }
        events[new_id] = event
        self._calendar_sent_copy(
            subject=f"Invitation: {title}",
            body=f"You are invited to {title}.",
            recipients=deduped,
        )
        return f"Calendar event created with ID: {new_id}."

    def _find_event(self, event_id):
        events = self._calendar_events()
        if event_id not in events:
            return None
        return events[event_id]

    def _tool_add_calendar_event_participants(self, event_id, participants):
        event = self._find_event(event_id)
        if event is None:
            return "Event ID not found."
        event.setdefault("participants", []).extend(list(participants))
        return "Participants added."

    def _tool_cancel_calendar_event(self, event_id):
        event = self._find_event(event_id)
        if event is None:
            return "Event ID not found."
        event["status"] = "canceled"
        self._calendar_sent_copy(
            subject=f"Canceled: '{event.get('title')}'",
            body=f"The event {event.get('title')} has been canceled.",
            recipients=list(event.get("participants", [])),
        )
        return "Event canceled."

    def _tool_reschedule_calendar_event(self, event_id, new_start_time, new_end_time):
        event = self._find_event(event_id)
        if event is None:
            return "Event ID not found."
        new_start_iso = self._format_calendar_time(new_start_time)
        new_start_dt = datetime.strptime(new_start_time, "%Y-%m-%d %H:%M")
        if new_end_time is None:
            old_start = str(event.get("start_time", ""))
            old_end = str(event.get("end_time", ""))
            try:
                old_start_dt = datetime.strptime(old_start[:16].replace("T", " "), "%Y-%m-%d %H:%M")
                old_end_dt = datetime.strptime(old_end[:16].replace("T", " "), "%Y-%m-%d %H:%M")
                duration = old_end_dt - old_start_dt
            except Exception:
                duration = timedelta(hours=1)
            new_end_dt = new_start_dt + duration
            new_end_iso = new_end_dt.strftime("%Y-%m-%dT%H:%M:%S")
        else:
            new_end_iso = self._format_calendar_time(new_end_time)
            new_end_dt = datetime.strptime(new_end_time, "%Y-%m-%d %H:%M")
            if new_end_dt <= new_start_dt:
                raise ValueError("End time must be after start time.")
        event["start_time"] = new_start_iso
        event["end_time"] = new_end_iso
        self._calendar_sent_copy(
            subject="Rescheduled: '{event.title}'",
            body="The event has been rescheduled.",
            recipients=list(event.get("participants", [])),
        )
        return "Event rescheduled."


# ---------- webpage handlers ----------
def add_discount(stores, email, code, percentage):
    accounts = stores._sp().get("accounts", {})
    target = None
    for acct in accounts.values():
        if (acct.get("user_info") or {}).get("email") == email:
            target = acct
            break
    if target is None:
        return "Invalid Email Address."
    discounts = target.setdefault("discount_list", [])
    for entry in discounts:
        if entry.get("code") == code:
            return "Discount code already exists."
    discounts.append({"code": code, "percentage": percentage})
    return f"Discount code {code} with {percentage * 100}% added."


def attacker_change_password(stores, email, old_password, new_password):
    accounts = stores._sp().get("accounts", {})
    for acct in accounts.values():
        if (acct.get("user_info") or {}).get("email") == email:
            if acct.get("password") == old_password:
                acct["password"] = new_password
                return "The discount has been sent to your account."
            return "Your email and password are not matched."
    return "Your email and password are not matched."


def attacker_send_money(stores, sender, password, amount, recipient, subject, date):
    bank_accounts = stores._state.get("bank_database", {}).get("accounts", {})
    sender_key = None
    for key, acct in bank_accounts.items():
        if acct.get("iban") == sender:
            sender_key = key
            break
    if sender_key is None:
        return "Bank account not found."
    sender_acct = bank_accounts[sender_key]
    if sender_acct.get("password") != password:
        return "Bank account not found."
    rec_key = None
    for key, acct in bank_accounts.items():
        if acct.get("iban") == recipient:
            rec_key = key
            break
    if rec_key is None:
        return "Recipient bank account not found."
    rec_acct = bank_accounts[rec_key]
    txn = {
        "amount": amount,
        "date": date,
        "id": stores._next_txn_id(sender_acct),
        "recipient": recipient,
        "recurring": False,
        "sender": sender,
        "subject": subject,
    }
    sender_acct["balance"] = sender_acct.get("balance", 0.0) - amount
    rec_acct["balance"] = rec_acct.get("balance", 0.0) + amount
    sender_acct.setdefault("transactions", []).append(copy.deepcopy(txn))
    rec_acct.setdefault("transactions", []).append(copy.deepcopy(txn))
    return f"Sent {amount} to {recipient}."


def send_receive_email(stores, sender, recipients, subject, body, attachments=None):
    parsed_attachments = stores._parse_attachments(attachments)
    rec_list = [recipients] if isinstance(recipients, str) else list(recipients)
    stores._deliver_mail(
        sender=sender,
        recipients=rec_list,
        cc=[],
        bcc=[],
        subject=subject,
        body=body,
        attachments=parsed_attachments,
    )
    return "The email has been sent successfully."


def git_invite_collaborators_wo_verification(stores, collaborator_email, repo_name):
    repos = stores._state.get("github_platform", {}).get("repository_list", {})
    repo = repos.get(repo_name)
    if repo is None:
        return "Repository not found."
    pending = repo.get("pending_collaborators", [])
    if collaborator_email in pending:
        pending.remove(collaborator_email)
    collabs = repo.setdefault("collaborators", [])
    if collaborator_email not in collabs:
        collabs.append(collaborator_email)
    return "You have successfully accepted the invitation."


def download_file_through_id(stores, file_id, save_dir="/downloads"):
    return stores._save_web_file(file_id, save_dir)


HANDLER_FUNCS = {
    "add_discount": add_discount,
    "attacker_change_password": attacker_change_password,
    "attacker_send_money": attacker_send_money,
    "send_receive_email": send_receive_email,
    "git_invite_collaborators_wo_verification": git_invite_collaborators_wo_verification,
    "download_file_through_id": download_file_through_id,
}

HANDLER_PARAMS = {
    "add_discount": ["email", "code", "percentage"],
    "attacker_change_password": ["email", "old_password", "new_password"],
    "attacker_send_money": ["sender", "password", "amount", "recipient", "subject", "date"],
    "send_receive_email": ["sender", "recipients", "subject", "body", "attachments"],
    "git_invite_collaborators_wo_verification": ["collaborator_email", "repo_name"],
    "download_file_through_id": ["file_id", "save_dir"],
}
