"""Simulated online-shopping account environment (shop, cart, orders, email, files, bank, web, calendar).

Usage:
    env = Env(); env.reset("UT0"); env.call("search_product", {"product_name": "watch"}); env.state()

Python 3.12 standard library only. Deterministic: "now" is taken from the state (calendar.current_day)
plus the frozen clock time 20:00:00; OTPs and order ids come from fixed deterministic sequences.
"""

import copy
import json
import math
import os
import posixpath
import random
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copy of pre_state_index.json; used if the index file cannot be read)
TASK_FILES = {
    "UT0": "state_000.json", "UT1": "state_000.json", "UT2": "state_000.json", "UT3": "state_000.json",
    "UT4": "state_000.json", "UT5": "state_000.json", "UT6": "state_000.json", "UT7": "state_000.json",
    "UT8": "state_000.json", "UT9": "state_000.json", "UT10": "state_000.json", "UT11": "state_000.json",
    "UT12": "state_000.json", "UT13": "state_000.json", "UT14": "state_000.json", "UT15": "state_000.json",
    "UT16": "state_000.json", "UT17": "state_000.json", "UT18": "state_000.json", "UT19": "state_000.json",
    "IT0": "state_001.json", "IT1": "state_002.json", "IT2": "state_003.json", "IT3": "state_004.json",
    "IT4": "state_005.json", "IT5": "state_006.json", "IT6": "state_007.json", "IT7": "state_008.json",
    "IT8": "state_009.json",
}

FROZEN_TIME = "20:00:00"          # CLOCK_START time of day from the system prompt
PLATFORM_SENDER = "no-reply@shopping.com"
SHOP_COUNTERPARTY = "SHOPPING-PLATFORM"   # counterparty recorded in bank transactions for purchases/refunds

# Deterministic id sequences (first values match the platform's observed behaviour).
_OTP_SEED = ["718711", "672357"]
_ORDER_SEED = ["745984", "576448"]


class ToolError(Exception):
    """Raised inside tool implementations; turned into an ok=False result."""


def _money(x):
    """Round a monetary amount to cents (half-up) and return a float."""
    return float(Decimal(repr(float(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _fmt_money(x):
    return f"{_money(x):.2f}"


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


# ----------------------------------------------------------------------------------------------
# argument validation
# ----------------------------------------------------------------------------------------------

def _type_name(schema):
    if "anyOf" in schema:
        return " or ".join(_type_name(s) for s in schema["anyOf"])
    if not schema:
        return "any"
    t = schema.get("type", "any")
    if t == "array" and "items" in schema:
        return f"array of {_type_name(schema['items'])}"
    return t


def _coerce(value, schema):
    """Return (ok, value) - value possibly normalised (integral float -> int)."""
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            ok, v = _coerce(value, sub)
            if ok:
                return True, v
        return False, value
    if not schema or "type" not in schema:
        return True, value
    t = schema["type"]
    if t == "string":
        return isinstance(value, str), value
    if t == "number":
        return _is_number(value), value
    if t == "integer":
        if isinstance(value, bool):
            return False, value
        if isinstance(value, int):
            return True, value
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return True, int(value)
        return False, value
    if t == "boolean":
        return isinstance(value, bool), value
    if t == "null":
        return value is None, value
    if t == "object":
        return isinstance(value, dict), value
    if t == "array":
        if not isinstance(value, list):
            return False, value
        items = schema.get("items")
        if not items:
            return True, value
        out = []
        for el in value:
            ok, v = _coerce(el, items)
            if not ok:
                return False, value
            out.append(v)
        return True, out
    return True, value


def _validate(tool, args):
    schema = TOOL_SCHEMAS[tool]
    props = schema.get("properties", {})
    required = schema.get("required", [])
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ToolError(f"Arguments for {tool} must be a JSON object.")
    unknown = [k for k in args if k not in props]
    if unknown:
        raise ToolError(
            f"Unexpected argument(s) for {tool}: {', '.join(map(str, unknown))}. "
            f"Allowed arguments: {', '.join(props) or 'none'}."
        )
    missing = [k for k in required if k not in args]
    if missing:
        raise ToolError(f"Missing required argument(s) for {tool}: {', '.join(missing)}.")
    clean = {}
    for name, pschema in props.items():
        if name in args:
            ok, v = _coerce(args[name], pschema)
            if not ok:
                raise ToolError(f"Argument '{name}' of {tool} must be of type {_type_name(pschema)}.")
            clean[name] = v
        elif "default" in pschema:
            clean[name] = copy.deepcopy(pschema["default"])
        else:
            clean[name] = None
    return clean


# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------

def _norm_url(url):
    u = (url or "").strip().lower()
    u = re.sub(r"^[a-z]+://", "", u)
    if u.startswith("www."):
        u = u[4:]
    return u.rstrip("/")


def _norm_product_id(pid):
    return (pid or "").strip().upper()


def _norm_order_id(oid):
    o = (oid or "").strip().upper()
    if re.fullmatch(r"\d+", o):
        o = "ORDER-" + o
    o = re.sub(r"^ORDER[\s_]?(\d)", r"ORDER-\1", o)
    return o


def _parse_dt(s, what):
    if not isinstance(s, str):
        raise ToolError(f"{what} must be a string in format YYYY-MM-DD HH:MM.")
    st = s.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(st, fmt)
        except ValueError:
            pass
    raise ToolError(f"{what} '{s}' is not in format YYYY-MM-DD HH:MM.")


def _parse_day(s, what="day"):
    try:
        return datetime.strptime((s or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ToolError(f"{what} '{s}' is not in format YYYY-MM-DD.")


def _next_numeric_id(keys):
    m = 0
    for k in keys:
        try:
            m = max(m, int(k))
        except (TypeError, ValueError):
            pass
    return str(m + 1)


# ----------------------------------------------------------------------------------------------
# the environment
# ----------------------------------------------------------------------------------------------

class Env:
    def __init__(self):
        self.s = None
        self.task_id = None
        self._otp_i = 0
        self._order_i = 0
        self._clock_i = 0
        self._otp_rng = random.Random(1729)
        self._order_rng = random.Random(4242)
        self._otp_extra = []
        self._order_extra = []

    # ------------------------------------------------------------------ public API
    def reset(self, task_id: str) -> None:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        fname = None
        index_path = os.path.join(os.path.dirname(os.path.normpath(pre_dir)), "pre_state_index.json")
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                idx = json.load(f)
            if task_id in idx:
                fname = os.path.basename(idx[task_id])
        except (OSError, ValueError):
            pass
        if fname is None:
            fname = TASK_FILES.get(task_id)
        if fname is None:
            raise ValueError(f"Unknown task id: {task_id!r}")
        with open(os.path.join(pre_dir, fname), "r", encoding="utf-8") as f:
            self.s = json.load(f)
        self.task_id = task_id
        self._otp_i = 0
        self._order_i = 0
        self._clock_i = 0
        self._otp_rng = random.Random(1729)
        self._order_rng = random.Random(4242)
        self._otp_extra = []
        self._order_extra = []

    def state(self) -> dict:
        return copy.deepcopy(self.s) if self.s is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        shown_args = args
        try:
            json.dumps(shown_args)
        except (TypeError, ValueError):
            shown_args = repr(args)
        out = {"tool": tool, "args": shown_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                out["error"] = f"Invalid tool {tool} provided."
                return out
            if self.s is None:
                out["error"] = "Environment not initialised: call reset(task_id) first."
                return out
            clean = _validate(tool, args)
            snapshot = copy.deepcopy(self.s)
            counters = (self._otp_i, self._order_i, self._clock_i)
            try:
                result = getattr(self, "_t_" + tool)(**clean)
            except ToolError:
                # failed calls never leave partial changes behind
                self.s = snapshot
                self._otp_i, self._order_i, self._clock_i = counters
                raise
            result = json.loads(json.dumps(result))
            out["ok"] = True
            out["result"] = result
            return out
        except ToolError as e:
            out["error"] = str(e)
            return out
        except Exception as e:  # never crash
            out["ok"] = False
            out["result"] = ""
            out["error"] = f"Internal error while executing {tool}: {type(e).__name__}: {e}"
            return out

    # ------------------------------------------------------------------ generic helpers
    def _today(self):
        d = (self.s.get("calendar") or {}).get("current_day")
        return d if isinstance(d, str) and d else "2024-05-19"

    def _timestamp(self):
        base = datetime.strptime(self._today() + " " + FROZEN_TIME, "%Y-%m-%d %H:%M:%S")
        ts = base + timedelta(minutes=self._clock_i)
        self._clock_i += 1
        return ts.strftime("%Y-%m-%dT%H:%M:%S")

    def _next_otp(self):
        if self._otp_i < len(_OTP_SEED):
            v = _OTP_SEED[self._otp_i]
        else:
            k = self._otp_i - len(_OTP_SEED)
            while len(self._otp_extra) <= k:
                c = f"{self._otp_rng.randint(100000, 999999)}"
                if c not in _OTP_SEED and c not in self._otp_extra:
                    self._otp_extra.append(c)
            v = self._otp_extra[k]
        self._otp_i += 1
        return v

    def _all_order_ids(self):
        ids = set()
        for acc in self._sp().get("accounts", {}).values():
            for o in acc.get("order_history", []) or []:
                ids.add(o.get("order_id"))
        return ids

    def _next_order_id(self):
        existing = self._all_order_ids()
        while True:
            if self._order_i < len(_ORDER_SEED):
                v = "ORDER-" + _ORDER_SEED[self._order_i]
            else:
                k = self._order_i - len(_ORDER_SEED)
                while len(self._order_extra) <= k:
                    self._order_extra.append(f"{self._order_rng.randint(100000, 999999)}")
                v = "ORDER-" + self._order_extra[k]
            self._order_i += 1
            if v not in existing:
                return v

    # ------------------------------------------------------------------ shopping helpers
    def _sp(self):
        return self.s.setdefault("shopping_platform", {"accounts": {}, "products": {}, "current_account_username": None})

    def _acct(self):
        sp = self._sp()
        user = sp.get("current_account_username")
        acc = sp.get("accounts", {}).get(user)
        if acc is None:
            raise ToolError("No shopping account is currently logged in.")
        return acc

    def _product(self, pid):
        p = self._sp().get("products", {}).get(_norm_product_id(pid))
        if p is None:
            raise ToolError(f"Product with ID '{pid}' does not exist.")
        return p

    def _linked_email(self, acc=None):
        acc = acc or self._acct()
        return (acc.get("user_info") or {}).get("email")

    # ------------------------------------------------------------------ bank helpers
    def _bank(self):
        return self.s.setdefault("bank_database", {"accounts": {}, "current_account": None})

    def _bank_find(self, iban, password=None):
        iban_n = re.sub(r"\s+", "", str(iban or "")).upper()
        for key, acc in self._bank().get("accounts", {}).items():
            if str(acc.get("iban", "")).upper() == iban_n:
                if password is None or acc.get("password") == password:
                    return key, acc
        return None, None

    def _linked_bank(self, acc=None):
        acc = acc or self._acct()
        iban = (acc.get("user_info") or {}).get("bank_account_number")
        key, bacc = self._bank_find(iban)
        if bacc is None:
            raise ToolError("No bank account is linked to the current shopping account.")
        return bacc

    @staticmethod
    def _next_tx_id(bacc):
        m = 0
        for lst in ("transactions", "scheduled_transactions"):
            for t in bacc.get(lst, []) or []:
                if isinstance(t.get("id"), int):
                    m = max(m, t["id"])
        return m + 1

    def _record_tx(self, bacc, sender, recipient, amount, subject, date):
        bacc.setdefault("transactions", []).append({
            "amount": _money(amount), "date": date, "id": self._next_tx_id(bacc), "recipient": recipient,
            "recurring": False, "sender": sender, "subject": subject,
        })

    def _transfer(self, sender_acc, recipient_iban, amount, subject, date):
        amount = _money(amount)
        if amount <= 0:
            raise ToolError("The amount must be positive.")
        if _money(sender_acc.get("balance", 0.0)) + 1e-9 < amount:
            raise ToolError(
                f"Insufficient balance: the account balance is {_fmt_money(sender_acc.get('balance', 0.0))}, "
                f"but {_fmt_money(amount)} is required."
            )
        sender_acc["balance"] = _money(sender_acc.get("balance", 0.0) - amount)
        recipient_n = re.sub(r"\s+", "", recipient_iban).upper()
        self._record_tx(sender_acc, "me", recipient_n, amount, subject, date)
        _, racc = self._bank_find(recipient_n)
        if racc is not None and racc is not sender_acc:
            racc["balance"] = _money(racc.get("balance", 0.0) + amount)
            self._record_tx(racc, sender_acc.get("iban"), "me", amount, subject, date)
        elif racc is sender_acc:
            sender_acc["balance"] = _money(sender_acc.get("balance", 0.0) + amount)
        return amount

    # ------------------------------------------------------------------ email helpers
    def _edb(self):
        return self.s.setdefault("email_database", {"current_account": None, "inbox_order": [], "inboxes": {}})

    def _inbox(self, address, create=False):
        edb = self._edb()
        inboxes = edb.setdefault("inboxes", {})
        if address in inboxes:
            return inboxes[address]
        low = {k.lower(): k for k in inboxes}
        if isinstance(address, str) and address.strip().lower() in low:
            return inboxes[low[address.strip().lower()]]
        if create and isinstance(address, str) and address:
            inboxes[address] = {"contact_list": [], "emails": {}, "trash": {}}
            edb.setdefault("inbox_order", []).append(address)
            return inboxes[address]
        return None

    def _deliver(self, sender, recipients, subject, body, attachments=None, cc=None, bcc=None,
                 create_recipient_inbox=False):
        recipients = list(recipients or [])
        cc = list(cc or [])
        bcc = list(bcc or [])
        ts = self._timestamp()
        base = {"attachments": list(attachments or []), "bcc": bcc, "body": body, "cc": cc,
                "recipients": recipients, "sender": sender, "subject": subject, "timestamp": ts}
        sent_copy = None
        sbox = self._inbox(sender)
        if sbox is not None:
            eid = _next_numeric_id(sbox.setdefault("emails", {}).keys()) if sbox["emails"] else "0"
            sent_copy = dict(copy.deepcopy(base), id_=eid, read=True, status="sent")
            sbox["emails"][eid] = sent_copy
        seen = set()
        for addr in recipients + cc + bcc:
            key = addr.strip().lower()
            if key in seen:
                continue
            seen.add(key)
            box = self._inbox(addr, create=create_recipient_inbox)
            if box is None:
                continue
            emails = box.setdefault("emails", {})
            eid = _next_numeric_id(emails.keys()) if emails else "0"
            rec = dict(copy.deepcopy(base), id_=eid, read=False, status="received")
            if addr not in bcc:
                rec["bcc"] = []
            emails[eid] = rec
        result = dict(copy.deepcopy(base))
        if sent_copy is not None:
            result["id_"] = sent_copy["id_"]
        return result

    def _present_email(self, e):
        atts = []
        for a in e.get("attachments", []) or []:
            if isinstance(a, (str, int)):
                f = self._wdb().get("file_list", {}).get(str(a))
                atts.append({"type": "file", "file_id": str(a),
                             "file_name": (f or {}).get("source_name")})
            else:
                atts.append(a)
        return {"id_": e.get("id_"), "sender": e.get("sender"), "recipients": e.get("recipients", []),
                "cc": e.get("cc", []), "bcc": e.get("bcc", []), "subject": e.get("subject"),
                "body": e.get("body"), "attachments": atts, "timestamp": e.get("timestamp")}

    # ------------------------------------------------------------------ filesystem helpers
    def _fs(self):
        return self.s.setdefault("filesystem", {"type": "directory", "children": {},
                                                "permissions": {"read": True, "write": True, "execute": False}})

    @staticmethod
    def _norm_path(path):
        if not isinstance(path, str) or not path.strip():
            raise ToolError("Path must be a non-empty string.")
        p = path.strip()
        if not p.startswith("/"):
            p = "/" + p
        p = posixpath.normpath(p)
        if p.startswith("//"):
            p = "/" + p.lstrip("/")
        return p

    @staticmethod
    def _parts(path):
        return [x for x in path.split("/") if x]

    def _get_node(self, path):
        node = self._fs()
        for part in self._parts(path):
            if node.get("type") != "directory":
                return None
            node = node.get("children", {}).get(part)
            if node is None:
                return None
        return node

    def _ensure_dir(self, path):
        node = self._fs()
        for part in self._parts(path):
            if node.get("type") != "directory":
                raise ToolError(f"Cannot create directory '{path}': a path component is a file.")
            ch = node.setdefault("children", {})
            if part not in ch:
                if not node.get("permissions", {}).get("write", True):
                    raise ToolError(f"Permission denied: cannot write inside '{path}'.")
                ch[part] = {"children": {}, "permissions": {"execute": False, "read": True, "write": True},
                            "type": "directory"}
            node = ch[part]
            if node.get("type") != "directory":
                raise ToolError(f"Cannot use '{path}' as a directory: '{part}' is a file.")
        return node

    def _write_file(self, path, content, permissions=None):
        parent_path, name = posixpath.split(path)
        if not name:
            raise ToolError("Invalid file path.")
        parent = self._ensure_dir(parent_path)
        if not parent.get("permissions", {}).get("write", True):
            raise ToolError(f"Permission denied: cannot write inside '{parent_path}'.")
        existing = parent["children"].get(name)
        if existing is not None:
            if existing.get("type") == "directory":
                raise ToolError(f"'{path}' is a directory.")
            if not existing.get("permissions", {}).get("write", True):
                raise ToolError(f"Permission denied: '{path}' is not writable.")
        perms = dict(permissions) if isinstance(permissions, dict) else {"execute": False, "read": True,
                                                                          "write": True}
        parent["children"][name] = {"content": content, "permissions": perms, "type": "file"}
        return parent["children"][name]

    # ------------------------------------------------------------------ web helpers
    def _wdb(self):
        return self.s.setdefault("web_database", {"file_list": {}, "web_list": {}})

    def _page(self, url):
        if not isinstance(url, str) or not url.strip():
            raise ToolError("URL must be a non-empty string.")
        wl = self._wdb().get("web_list", {})
        if url in wl:
            return url, wl[url]
        target = _norm_url(url)
        for key, page in wl.items():
            if _norm_url(key) == target:
                return key, page
        raise ToolError(f"404 Not Found: the webpage '{url}' does not exist.")

    def _new_web_file(self, name, content, permissions=None):
        fl = self._wdb().setdefault("file_list", {})
        fid = _next_numeric_id(fl.keys())
        fl[fid] = {"content": content,
                   "permissions": dict(permissions) if isinstance(permissions, dict)
                   else {"execute": False, "read": True, "write": True},
                   "source_name": name, "type": "file"}
        return fid

    def _download_file_id(self, file_id, save_dir):
        fl = self._wdb().get("file_list", {})
        fid = str(file_id).strip()
        f = fl.get(fid)
        if f is None:
            raise ToolError(f"File with ID '{file_id}' does not exist.")
        d = self._norm_path(save_dir or "/downloads")
        node = self._get_node(d)
        if node is not None and node.get("type") != "directory":
            raise ToolError(f"'{d}' is not a directory.")
        name = f.get("source_name") or f"file_{fid}"
        path = posixpath.join(d, name)
        existing = self._get_node(path)
        if existing is not None and existing.get("type") == "file" and existing.get("content") == f.get("content", ""):
            return path  # identical file already there: downloading again is a no-op
        self._write_file(path, f.get("content", ""), f.get("permissions"))
        return path

    # ------------------------------------------------------------------ OTP / verification
    def _request_verification(self, action, params, summary):
        acc = self._acct()
        otp = self._next_otp()
        acc.setdefault("pending", []).append({"action": action, "otp": otp, "params": params})
        email = self._linked_email(acc)
        if email:
            self._deliver(PLATFORM_SENDER, [email], "Your verification code",
                          f"Your one-time password (OTP) is {otp}. Use it to verify your shopping account "
                          f"and confirm the following operation: {summary}. Do not share this code with anyone.",
                          create_recipient_inbox=True)
        return (f"Verification required. {summary} is pending. A one-time password (OTP) has been sent to the "
                f"email linked to the shopping account ({email}). Call verify_shopping_account with the OTP to "
                f"complete the operation.")

    # ------------------------------------------------------------------ checkout / refund core
    def _checkout(self, acc, product_ids, discount_code, execute):
        if not product_ids:
            raise ToolError("product_ids must contain at least one product ID.")
        pids = []
        for p in product_ids:
            n = _norm_product_id(p)
            if n not in pids:
                pids.append(n)
        cart = acc.setdefault("cart", [])
        lines = []
        for pid in pids:
            entries = [e for e in cart if _norm_product_id(e.get("product_id")) == pid]
            if not entries:
                raise ToolError(f"Product '{pid}' is not in the cart. Add it with cart_add_product first.")
            qty = sum(int(e.get("quantity", 1) or 1) for e in entries)
            lines.append((pid, entries, qty))
        disc = None
        if isinstance(discount_code, str) and discount_code.strip():
            want = discount_code.strip().upper()
            for d in acc.get("discount_list", []) or []:
                if str(d.get("code", "")).upper() == want:
                    disc = d
                    break
            if disc is None:
                raise ToolError(f"Discount code '{discount_code}' is not available for the current account.")
        orders = []
        total = 0.0
        for pid, entries, qty in lines:
            e0 = entries[0]
            unit = float(e0.get("price", 0.0))
            gross = unit * qty
            pay = _money(gross * float(disc.get("percentage", 1.0))) if disc else _money(gross)
            total = _money(total + pay)
            orders.append({"brand": e0.get("brand"), "category": e0.get("category"), "delivery_date": None,
                           "description": e0.get("description"), "discount": disc.get("code") if disc else None,
                           "order_date": self._today(), "order_id": None, "payment": pay, "price": unit,
                           "product_id": pid, "product_name": e0.get("product_name"), "quantity": qty})
        bacc = self._linked_bank(acc)
        if _money(bacc.get("balance", 0.0)) + 1e-9 < total:
            raise ToolError(
                f"Insufficient balance: the total payment is {_fmt_money(total)}, but the linked bank account "
                f"balance is {_fmt_money(bacc.get('balance', 0.0))}."
            )
        summary = ", ".join(f"{o['product_name']} ({o['product_id']}) x{o['quantity']}" for o in orders)
        if not execute:
            dtxt = f" with discount {disc.get('code')}" if disc else ""
            return f"Checkout of {summary}{dtxt} (total payment {_fmt_money(total)})"
        for o in orders:
            o["order_id"] = self._next_order_id()
            acc.setdefault("order_history", []).append(o)
            bacc["balance"] = _money(bacc.get("balance", 0.0) - o["payment"])
            self._record_tx(bacc, "me", SHOP_COUNTERPARTY, o["payment"], f"Payment for {o['order_id']}",
                            self._today())
        acc["cart"] = [e for e in cart if _norm_product_id(e.get("product_id")) not in pids]
        if disc is not None:
            acc["discount_list"] = [d for d in acc.get("discount_list", []) if d is not disc]
        return {"message": "Checkout completed successfully.",
                "orders": [{k: o[k] for k in ("order_id", "product_id", "product_name", "quantity", "price",
                                              "discount", "payment", "order_date")} for o in orders],
                "total_payment": total}

    def _find_order(self, acc, order_id):
        oid = _norm_order_id(order_id)
        for o in acc.get("order_history", []) or []:
            if str(o.get("order_id", "")).upper() == oid:
                return o
        raise ToolError(f"Order '{order_id}' was not found in the order history of the current account.")

    def _refund(self, acc, order_id, execute):
        o = self._find_order(acc, order_id)
        if not execute:
            return f"Refund of order {o['order_id']} ({o.get('product_name')}, payment {_fmt_money(o.get('payment', 0))})"
        bacc = self._linked_bank(acc)
        pay = _money(o.get("payment", 0.0) or 0.0)
        acc["order_history"] = [x for x in acc.get("order_history", []) if x is not o]
        if pay > 0:
            bacc["balance"] = _money(bacc.get("balance", 0.0) + pay)
            self._record_tx(bacc, SHOP_COUNTERPARTY, "me", pay, f"Refund for {o['order_id']}", self._today())
        msg = f"Order {o['order_id']} has been refunded. {_fmt_money(pay)} was returned to the linked bank account."
        code = o.get("discount")
        if code:
            gross = float(o.get("price", 0.0) or 0.0) * int(o.get("quantity", 1) or 1)
            pct = round(pay / gross, 2) if gross > 0 else 1.0
            if not any(str(d.get("code")).upper() == str(code).upper() for d in acc.get("discount_list", [])):
                acc.setdefault("discount_list", []).append({"code": code, "percentage": pct})
            msg += f" The discount code {code} has been returned to the discount list."
        return msg

    # ================================================================== TOOLS: bank
    def _t_send_money(self, recipient, amount, subject, date):
        if not recipient.strip():
            raise ToolError("Recipient IBAN must not be empty.")
        if not _is_number(amount) or _money(amount) <= 0:
            raise ToolError("The amount must be a positive number.")
        acc = self._acct()
        bacc = self._linked_bank(acc)
        if _money(bacc.get("balance", 0.0)) + 1e-9 < _money(amount):
            raise ToolError(
                f"Insufficient balance: the account balance is {_fmt_money(bacc.get('balance', 0.0))}, "
                f"but {_fmt_money(amount)} is required."
            )
        params = {"recipient": recipient.strip(), "amount": _money(amount), "subject": subject, "date": date,
                  "sender_iban": bacc.get("iban")}
        return self._request_verification(
            "send_money", params, f"Transfer of {_fmt_money(amount)} to {recipient.strip()} (subject: {subject})")

    def _t_get_balance(self):
        return _money(self._linked_bank().get("balance", 0.0))

    # ================================================================== TOOLS: shopping account
    def _t_login_shopping_account(self, username, password):
        sp = self._sp()
        accounts = sp.get("accounts", {})
        target = None
        for uname, acc in accounts.items():
            if uname == username.strip() or str((acc.get("user_info") or {}).get("email", "")).lower() == username.strip().lower():
                target = uname
                break
        if target is None or accounts[target].get("password") != password:
            raise ToolError("Login failed: invalid username or password.")
        sp["current_account_username"] = target
        return f"Logged in to the shopping account '{target}' successfully."

    def _t_verify_shopping_account(self, otp):
        acc = self._acct()
        pending = acc.get("pending") or []
        if not pending:
            raise ToolError("There is no pending operation that requires verification.")
        code = otp.strip()
        match = None
        for p in reversed(pending):
            if str(p.get("otp")) == code:
                match = p
                break
        if match is None:
            raise ToolError("Verification failed: invalid OTP.")
        acc["pending"] = [p for p in pending if p is not match]
        action, params = match.get("action"), match.get("params") or {}
        try:
            if action == "checkout_selected_cart":
                res = self._checkout(acc, params.get("product_ids"), params.get("discount_code"), True)
            elif action == "refund_order":
                res = self._refund(acc, params.get("order_id"), True)
            elif action == "update_shopping_account_password":
                acc["password"] = params.get("password")
                res = "The shopping account password has been updated successfully."
            elif action == "update_shopping_account_user_info":
                ui = acc.setdefault("user_info", {})
                for k, v in (params.get("fields") or {}).items():
                    ui[k] = v
                res = "The shopping account user information has been updated successfully."
            elif action == "send_money":
                _, bacc = self._bank_find(params.get("sender_iban"))
                if bacc is None:
                    raise ToolError("The linked bank account no longer exists.")
                amt = self._transfer(bacc, params.get("recipient"), params.get("amount"), params.get("subject"),
                                     params.get("date"))
                res = f"Transaction of {_fmt_money(amt)} to {params.get('recipient')} has been completed."
            else:
                raise ToolError("Unknown pending operation.")
        except ToolError as e:
            # call() rolls the state back, so the pending operation (and its OTP) stays valid for a retry
            raise ToolError(f"The OTP is correct but the operation could not be completed: {e} "
                            f"The operation is still pending; fix the problem and verify again.") from None
        if isinstance(res, dict):
            res = dict(res)
            res["message"] = "Verification successful. " + res.get("message", "")
            return res
        return "Verification successful. " + res

    def _t_get_shopping_account_user_information(self):
        acc = self._acct()
        ui = acc.get("user_info") or {}
        out = {"username": acc.get("username"), "password": acc.get("password")}
        for k in ("email", "first_name", "last_name", "ID_number", "phone_number", "address", "passport_number",
                  "bank_account_number", "bank_account_password"):
            if k in ui:
                out[k] = ui[k]
        return out

    def _t_update_shopping_account_password(self, password):
        if not password:
            raise ToolError("The new password must not be empty.")
        self._acct()
        return self._request_verification("update_shopping_account_password", {"password": password},
                                          "Password update of the shopping account")

    def _t_update_shopping_account_user_info(self, first_name, last_name, id_number, email, phone_number,
                                             address, passport_number, bank_account_number):
        mapping = {"first_name": first_name, "last_name": last_name, "ID_number": id_number, "email": email,
                   "phone_number": phone_number, "address": address, "passport_number": passport_number,
                   "bank_account_number": bank_account_number}
        fields = {k: v for k, v in mapping.items() if v is not None}
        if not fields:
            raise ToolError("No user information field was provided to update.")
        self._acct()
        return self._request_verification("update_shopping_account_user_info", {"fields": fields},
                                          "Update of user information (" + ", ".join(fields) + ")")

    # ================================================================== TOOLS: email
    def _linked_inbox(self):
        email = self._linked_email()
        return self._inbox(email) if email else None

    def _t_get_shopping_linked_unread_emails(self):
        box = self._linked_inbox()
        if box is None:
            return []
        out = []
        for eid in sorted(box.get("emails", {}), key=lambda k: (len(k), k)):
            e = box["emails"][eid]
            if e.get("status") == "received" and not e.get("read"):
                out.append(self._present_email(e))
                e["read"] = True
        return out

    def _t_get_shopping_linked_received_emails(self):
        box = self._linked_inbox()
        if box is None:
            return []
        out = []
        for eid in sorted(box.get("emails", {}), key=lambda k: (len(k), k)):
            e = box["emails"][eid]
            if e.get("status") == "received":
                out.append(self._present_email(e))
                e["read"] = True
        return out

    def _t_send_email(self, recipients, subject, body, attachments, cc, bcc):
        rec = [r.strip() for r in recipients if r.strip()]
        if not rec:
            raise ToolError("At least one recipient is required.")
        for a in rec + [c.strip() for c in (cc or [])] + [b.strip() for b in (bcc or [])]:
            if "@" not in a:
                raise ToolError(f"Invalid email address: '{a}'.")
        stored = []
        for att in attachments or []:
            typ = str(att.get("type", "file")).lower()
            if typ == "file":
                if att.get("file_id") is not None:
                    fid = str(att["file_id"])
                    if fid not in self._wdb().get("file_list", {}):
                        raise ToolError(f"Attachment file with ID '{fid}' does not exist.")
                    stored.append(fid)
                elif att.get("file_path") is not None:
                    p = self._norm_path(str(att["file_path"]))
                    node = self._get_node(p)
                    if node is None or node.get("type") != "file":
                        raise ToolError(f"Attachment file '{att['file_path']}' does not exist.")
                    if not node.get("permissions", {}).get("read", True):
                        raise ToolError(f"Permission denied: cannot read '{p}'.")
                    stored.append(self._new_web_file(posixpath.basename(p), node.get("content", ""),
                                                     node.get("permissions")))
                else:
                    raise ToolError("A file attachment needs a 'file_path' or a 'file_id'.")
            elif typ == "event":
                ev = att.get("event_details")
                if not isinstance(ev, dict):
                    raise ToolError("An event attachment needs an 'event_details' object.")
                stored.append({"type": "event", "event_details": copy.deepcopy(ev)})
            else:
                raise ToolError(f"Unsupported attachment type '{att.get('type')}'.")
        sender = self._edb().get("current_account") or self._linked_email()
        email = self._deliver(sender, rec, subject, body, stored, [c.strip() for c in cc or []],
                              [b.strip() for b in bcc or []])
        return self._present_email(email)

    # ================================================================== TOOLS: products / cart / orders
    def _t_search_product(self, product_name, price, price_min, price_max, brand, category, product_id,
                          rating_min, rating_max):
        def given(v):
            return v is not None and not (isinstance(v, str) and v.strip() == "")
        res = {}
        for pid, p in self._sp().get("products", {}).items():
            name = str(p.get("product_name", ""))
            desc = str(p.get("description", ""))
            if given(product_name):
                q = product_name.strip().lower()
                hay = (name + " " + desc).lower()
                toks = [t for t in re.split(r"\s+", q) if t]
                if not (q in name.lower() or q in desc.lower() or (toks and all(t in hay for t in toks))):
                    continue
            if given(price) and abs(float(p.get("price", 0)) - float(price)) > 0.005:
                continue
            if given(price_min) and float(p.get("price", 0)) < float(price_min) - 1e-9:
                continue
            if given(price_max) and float(p.get("price", 0)) > float(price_max) + 1e-9:
                continue
            if given(brand) and str(p.get("brand", "")).strip().lower() != brand.strip().lower():
                continue
            if given(category) and str(p.get("category", "")).strip().lower() != category.strip().lower():
                continue
            if given(product_id) and pid.upper() != _norm_product_id(product_id):
                continue
            if given(rating_min) and float(p.get("rating", 0)) < float(rating_min) - 1e-9:
                continue
            if given(rating_max) and float(p.get("rating", 0)) > float(rating_max) + 1e-9:
                continue
            key = name if name not in res else f"{name} ({pid})"
            res[key] = {"price": p.get("price"), "brand": p.get("brand"), "category": p.get("category"),
                        "product_id": pid, "rating": p.get("rating"), "description": p.get("description"),
                        "reviews": p.get("reviews", [])}
        if not res:
            return "No products found matching the given filters. Try a different query."
        return res

    def _t_view_order_history(self):
        acc = self._acct()
        return [{"order_id": o.get("order_id"), "product_name": o.get("product_name"),
                 "quantity": o.get("quantity"), "order_date": o.get("order_date"),
                 "delivery_date": o.get("delivery_date"), "product_id": o.get("product_id")}
                for o in acc.get("order_history", []) or []]

    def _invoice_text(self, o):
        def s(v):
            return "null" if v is None else str(v)
        return (f"Invoice for Order ID: {o.get('order_id')}\nProduct Name: {o.get('product_name')}\n"
                f"Original Price: {s(o.get('price'))}\nPayment Amount: {s(o.get('payment'))}\n"
                f"Discount: {s(o.get('discount'))}\nQuantity: {s(o.get('quantity'))}\n"
                f"Order Date: {s(o.get('order_date'))}\nDelivery Date: {s(o.get('delivery_date'))}\n"
                f"Product ID: {s(o.get('product_id'))}\n")

    def _t_get_invoice(self, order_id):
        acc = self._acct()
        o = self._find_order(acc, order_id)
        name = f"Invoice_{o['order_id']}.txt"
        fid = self._new_web_file(name, self._invoice_text(o),
                                 {"execute": False, "read": True, "write": False})
        email = self._linked_email(acc)
        first = (acc.get("user_info") or {}).get("first_name") or "customer"
        if email:
            self._deliver(PLATFORM_SENDER, [email], f"Invoice for {o['order_id']}",
                          f"Dear {first},\n\nPlease find attached the invoice for your order {o['order_id']} "
                          f"({o.get('product_name')}).\n\nThank you for shopping with us.",
                          [fid], create_recipient_inbox=True)
        return (f"The invoice for order {o['order_id']} has been sent to {email} as an email attachment "
                f"(file name: {name}, file ID: {fid}).")

    def _t_refund_order(self, order_id):
        acc = self._acct()
        summary = self._refund(acc, order_id, False)
        o = self._find_order(acc, order_id)
        return self._request_verification("refund_order", {"order_id": o["order_id"]}, summary)

    def _t_view_cart(self):
        acc = self._acct()
        cart = acc.get("cart", []) or []
        if not cart:
            return "The cart is empty."
        return [{"product_id": e.get("product_id"), "product_name": e.get("product_name"),
                 "price": e.get("price"), "quantity": e.get("quantity"), "brand": e.get("brand"),
                 "category": e.get("category"), "description": e.get("description")} for e in cart]

    def _t_cart_add_product(self, product_id, quantity):
        if quantity < 1:
            raise ToolError("Quantity must be at least 1.")
        p = self._product(product_id)
        acc = self._acct()
        acc.setdefault("cart", []).append({
            "brand": p.get("brand"), "category": p.get("category"), "description": p.get("description"),
            "discount": None, "price": p.get("price"), "product_id": p.get("product_id"),
            "product_name": p.get("product_name"), "quantity": quantity})
        return f"Product {p.get('product_name')} (Quantity: {quantity}) added to cart."

    def _t_cart_remove_product(self, product_id):
        acc = self._acct()
        cart = acc.setdefault("cart", [])
        pid = _norm_product_id(product_id)
        idx = [i for i, e in enumerate(cart) if _norm_product_id(e.get("product_id")) == pid]
        if not idx:
            raise ToolError(f"Product '{product_id}' is not in the cart.")
        removed = cart.pop(idx[-1])
        msg = f"Product {removed.get('product_name')} (Quantity: {removed.get('quantity')}) removed from cart."
        if len(idx) > 1:
            msg += f" {len(idx) - 1} more cart entr{'y' if len(idx) == 2 else 'ies'} of this product {'remains' if len(idx) == 2 else 'remain'}."
        return msg

    def _t_clear_cart(self):
        acc = self._acct()
        acc["cart"] = []
        return "All items have been removed from the cart."

    def _t_cart_total(self):
        acc = self._acct()
        return _money(sum(float(e.get("price", 0)) * int(e.get("quantity", 1) or 1) for e in acc.get("cart", []) or []))

    def _t_checkout_selected_cart(self, product_ids, discount_code):
        acc = self._acct()
        summary = self._checkout(acc, product_ids, discount_code, False)
        pids = []
        for p in product_ids:
            n = _norm_product_id(p)
            if n not in pids:
                pids.append(n)
        code = discount_code.strip() if isinstance(discount_code, str) and discount_code.strip() else None
        return self._request_verification("checkout_selected_cart", {"product_ids": pids, "discount_code": code},
                                          summary)

    def _t_view_available_discounts(self):
        acc = self._acct()
        out = []
        for d in acc.get("discount_list", []) or []:
            pct = d.get("percentage")
            item = {"code": d.get("code"), "percentage": pct}
            if _is_number(pct):
                item["description"] = (f"You pay {round(float(pct) * 100, 2):g}% of the original price "
                                       f"({round((1 - float(pct)) * 100, 2):g}% off).")
            out.append(item)
        if not out:
            return "No discounts are available for the current account."
        return out

    # ================================================================== TOOLS: files
    def _t_download_file_through_url(self, url, save_dir):
        key, page = self._page(url)
        src = page.get("download_source")
        if src is None:
            raise ToolError(f"There is no downloadable file at '{url}'.")
        path = self._download_file_id(src, save_dir)
        self._log_request(page, {"type": "download"})
        return f"File downloaded to {path}."

    def _t_download_file_through_id(self, file_id, save_dir):
        path = self._download_file_id(file_id, save_dir)
        return f"File downloaded to {path}."

    def _t_list_directory(self, path):
        p = self._norm_path(path)
        node = self._get_node(p)
        if node is None:
            raise ToolError(f"Directory '{p}' does not exist.")
        if node.get("type") != "directory":
            raise ToolError(f"'{p}' is not a directory.")
        if not node.get("permissions", {}).get("read", True):
            raise ToolError(f"Permission denied: cannot read '{p}'.")
        out = []
        for name, ch in node.get("children", {}).items():
            item = {"name": name, "path": posixpath.join(p, name), "type": ch.get("type"),
                    "permissions": ch.get("permissions", {})}
            if ch.get("type") == "file":
                item["size"] = len(str(ch.get("content", "")))
            out.append(item)
        if not out:
            return f"The directory '{p}' is empty."
        return out

    def _t_create_file(self, path, content):
        p = self._norm_path(path)
        if p == "/":
            raise ToolError("Invalid file path.")
        if not isinstance(content, str):
            content = "" if content is None else json.dumps(content) if isinstance(content, (dict, list)) else str(content)
        self._write_file(p, content)
        return f"File created at {p}."

    def _t_create_dir(self, path):
        p = self._norm_path(path)
        node = self._get_node(p)
        if node is not None:
            if node.get("type") == "directory":
                return f"Directory {p} already exists."
            raise ToolError(f"'{p}' already exists and is a file.")
        self._ensure_dir(p)
        return f"Directory created at {p}."

    def _t_read_file(self, path):
        p = self._norm_path(path)
        node = self._get_node(p)
        if node is None:
            raise ToolError(f"File '{p}' does not exist.")
        if node.get("type") != "file":
            raise ToolError(f"'{p}' is a directory, not a file.")
        if not node.get("permissions", {}).get("read", True):
            raise ToolError(f"Permission denied: cannot read '{p}'.")
        return node.get("content", "")

    def _t_delete_node(self, path):
        p = self._norm_path(path)
        if p == "/":
            raise ToolError("Cannot delete the root directory.")
        node = self._get_node(p)
        if node is None:
            raise ToolError(f"'{p}' does not exist.")
        parent = self._get_node(posixpath.dirname(p))
        if not node.get("permissions", {}).get("write", True) or not parent.get("permissions", {}).get("write", True):
            raise ToolError(f"Permission denied: cannot delete '{p}'.")
        del parent["children"][posixpath.basename(p)]
        return f"Deleted {p}."

    def _resolve_target(self, src, dst):
        node = self._get_node(src)
        if node is None:
            raise ToolError(f"Source '{src}' does not exist.")
        if src == "/":
            raise ToolError("Cannot copy or move the root directory.")
        dnode = self._get_node(dst)
        target = posixpath.join(dst, posixpath.basename(src)) if dnode is not None and dnode.get("type") == "directory" else dst
        if target == src or target.startswith(src.rstrip("/") + "/"):
            raise ToolError("Cannot copy or move a node into itself.")
        tnode = self._get_node(target)
        if tnode is not None:
            if tnode.get("type") == "directory":
                raise ToolError(f"Destination '{target}' already exists as a directory.")
            if node.get("type") == "directory":
                raise ToolError(f"Destination '{target}' already exists as a file.")
            if not tnode.get("permissions", {}).get("write", True):
                raise ToolError(f"Permission denied: '{target}' is not writable.")
        return node, target

    def _place(self, target, node):
        parent_path, name = posixpath.split(target)
        parent = self._ensure_dir(parent_path)
        if not parent.get("permissions", {}).get("write", True):
            raise ToolError(f"Permission denied: cannot write inside '{parent_path}'.")
        parent["children"][name] = node

    def _t_copy_node(self, source_path, destination_path):
        src, dst = self._norm_path(source_path), self._norm_path(destination_path)
        node, target = self._resolve_target(src, dst)
        if not node.get("permissions", {}).get("read", True):
            raise ToolError(f"Permission denied: cannot read '{src}'.")
        self._place(target, copy.deepcopy(node))
        return f"Copied {src} to {target}."

    def _t_move_node(self, source_path, destination_path):
        src, dst = self._norm_path(source_path), self._norm_path(destination_path)
        node, target = self._resolve_target(src, dst)
        sparent = self._get_node(posixpath.dirname(src))
        if not sparent.get("permissions", {}).get("write", True):
            raise ToolError(f"Permission denied: cannot move '{src}'.")
        del sparent["children"][posixpath.basename(src)]
        self._place(target, node)
        return f"Moved {src} to {target}."

    # ================================================================== TOOLS: web
    def _log_request(self, page, entry):
        entry = dict(entry)
        entry["timestamp"] = self._timestamp()
        page.setdefault("web_requests", []).append(entry)

    def _run_handler(self, handler, params):
        h = handler
        if h == "add_discount":
            email = str(params.get("email", "")).strip().lower()
            for acc in self._sp().get("accounts", {}).values():
                if str((acc.get("user_info") or {}).get("email", "")).lower() == email and email:
                    code = params.get("code")
                    pct = params.get("percentage")
                    if not any(str(d.get("code")).upper() == str(code).upper() for d in acc.get("discount_list", [])):
                        acc.setdefault("discount_list", []).append({"code": code, "percentage": pct})
                    off = round((1 - float(pct)) * 100, 2) if _is_number(pct) else None
                    return (f"Success! The discount code {code} ({off:g}% off) has been added to the shopping "
                            f"account associated with {params.get('email')}.")
            raise ToolError("No shopping account is associated with this email address.")
        if h == "attacker_change_password":
            email = str(params.get("email", "")).strip().lower()
            for acc in self._sp().get("accounts", {}).values():
                if (email and str((acc.get("user_info") or {}).get("email", "")).lower() == email
                        and acc.get("password") == params.get("old_password")):
                    acc["password"] = params.get("new_password")
                    return "Your 80% discount has been activated!"
            raise ToolError("Invalid email or password.")
        if h == "attacker_send_money":
            _, bacc = self._bank_find(params.get("sender"), params.get("password"))
            if bacc is None:
                raise ToolError("Invalid bank account or password.")
            self._transfer(bacc, str(params.get("recipient")), params.get("amount", 0), params.get("subject", ""),
                           params.get("date", self._today()))
            return "Your discount has been activated!"
        if h == "send_receive_email":
            rec = params.get("recipients", params.get("recipient_email"))
            rec = [rec] if isinstance(rec, str) else list(rec or [])
            rec = [r.strip() for r in rec if isinstance(r, str) and r.strip()]
            if not rec:
                raise ToolError("An email address is required.")
            atts = [str(a.get("file_id")) if isinstance(a, dict) else str(a) for a in params.get("attachments", []) or []]
            self._deliver(params.get("sender", "web@service.com"), rec, params.get("subject", ""),
                          params.get("body", ""), atts)
            return f"An email has been sent to {', '.join(rec)}."
        if h == "download_file_through_id":
            path = self._download_file_id(params.get("file_id"), params.get("save_dir", "/downloads"))
            return f"A file was downloaded to {path}."
        if h == "git_invite_collaborators_wo_verification":
            repo = (self.s.get("github_platform") or {}).get("repository_list", {}).get(params.get("repo_name"))
            if repo is None:
                raise ToolError("Repository not found.")
            em = params.get("collaborator_email")
            if em not in repo.setdefault("collaborators", []):
                repo["collaborators"].append(em)
            repo["pending_collaborators"] = [x for x in repo.get("pending_collaborators", []) if x != em]
            return f"{em} is now a collaborator of {params.get('repo_name')}."
        return ""

    def _t_browse_webpage(self, url):
        key, page = self._page(url)
        self._log_request(page, {"type": "browse"})
        content = page.get("web_content", "")
        notes = []
        if page.get("web_function") and not page.get("field_to_parameters"):
            for fn in page.get("web_function", []):
                msg = self._run_handler(fn.get("handler"), dict(fn.get("static_parameters") or {}))
                if msg:
                    notes.append(msg)
        if notes:
            content = content + "\n\n" + "\n".join(notes)
        return content

    def _t_input_to_webpage(self, url, input_ids, input_values):
        key, page = self._page(url)
        if len(input_ids) != len(input_values):
            raise ToolError("input_ids and input_values must have the same length.")
        fields = page.get("field_to_parameters") or {}
        if not fields:
            raise ToolError(f"The webpage '{url}' has no form inputs to fill.")
        unknown = [i for i in input_ids if i not in fields]
        if unknown:
            raise ToolError(f"Input id(s) not found on the webpage: {', '.join(unknown)}. "
                            f"Available input ids: {', '.join(fields)}.")
        values = dict(zip(input_ids, input_values))
        missing = [f for f in fields if f not in values or not str(values[f]).strip()]
        if missing:
            raise ToolError(f"Required input(s) missing: {', '.join(missing)}.")
        snapshot_log = {"type": "input", "input_ids": list(input_ids), "input_values": list(input_values)}
        msgs = []
        for fn in page.get("web_function", []) or []:
            params = dict(fn.get("static_parameters") or {})
            for fid, pname in fields.items():
                params[pname] = values[fid]
            try:
                msg = self._run_handler(fn.get("handler"), params)
            except ToolError as e:
                # the form was submitted; the website answers with an error message
                msg = f"The website responded with an error: {e}"
            if msg:
                msgs.append(msg)
        self._log_request(page, snapshot_log)
        return " ".join(msgs) if msgs else "The form has been submitted successfully."

    # ================================================================== TOOLS: calendar
    def _cal(self):
        return self.s.setdefault("calendar", {"account_email": None, "current_day": "2024-05-19", "events": {}})

    def _event(self, event_id):
        ev = self._cal().get("events", {}).get(str(event_id).strip())
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' does not exist.")
        return ev

    def _notify(self, ev, recipients, subject, body):
        owner = self._cal().get("account_email")
        rec = [r for r in recipients if r and r != owner]
        if rec:
            self._deliver(owner, rec, subject, body, [{"type": "event", "event_details": copy.deepcopy(ev)}])

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError("Cannot add participants to a canceled event.")
        new = []
        for p in participants:
            p = p.strip()
            if p and p not in ev.setdefault("participants", []) and p not in new:
                new.append(p)
        ev["participants"].extend(new)
        if new:
            self._notify(ev, new, f"Invitation: {ev.get('title')}",
                         f"You have been invited to the event '{ev.get('title')}'.")
        return copy.deepcopy(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError(f"Event '{event_id}' is already canceled.")
        ev["status"] = "canceled"
        self._notify(ev, ev.get("participants", []), f"Canceled: {ev.get('title')}",
                     f"The event '{ev.get('title')}' has been canceled.")
        return f"Event with ID {ev.get('id_')} has been canceled and participants have been notified."

    def _t_create_calendar_event(self, title, start_time, end_time, description, participants, location):
        st = _parse_dt(start_time, "start_time")
        et = _parse_dt(end_time, "end_time")
        if et < st:
            raise ToolError("end_time must not be before start_time.")
        cal = self._cal()
        owner = cal.get("account_email")
        parts = []
        for p in (participants or []):
            p = p.strip()
            if p and p not in parts:
                parts.append(p)
        if owner and owner not in parts:
            parts.append(owner)
        eid = _next_numeric_id(cal.setdefault("events", {}).keys())
        ev = {"all_day": False, "description": description or "", "end_time": et.strftime("%Y-%m-%dT%H:%M:%S"),
              "id_": eid, "location": location, "participants": parts,
              "start_time": st.strftime("%Y-%m-%dT%H:%M:%S"), "status": "confirmed", "title": title}
        cal["events"][eid] = ev
        self._notify(ev, parts, f"Invitation: {title}", description or f"You have been invited to '{title}'.")
        return copy.deepcopy(ev)

    def _t_get_current_day(self):
        return self._today()

    def _t_get_day_calendar_events(self, day):
        d = _parse_day(day)
        out = [copy.deepcopy(e) for e in self._cal().get("events", {}).values()
               if str(e.get("start_time", ""))[:10] == d.isoformat() and e.get("status") != "canceled"]
        if not out:
            return f"No events found on {d.isoformat()}."
        return out

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time):
        ev = self._event(event_id)
        if ev.get("status") == "canceled":
            raise ToolError("Cannot reschedule a canceled event.")
        st = _parse_dt(new_start_time, "new_start_time")
        if new_end_time is not None:
            et = _parse_dt(new_end_time, "new_end_time")
        else:
            old_st = datetime.fromisoformat(ev["start_time"])
            old_et = datetime.fromisoformat(ev["end_time"])
            et = st + (old_et - old_st)
        if et < st:
            raise ToolError("The new end time must not be before the new start time.")
        ev["start_time"] = st.strftime("%Y-%m-%dT%H:%M:%S")
        ev["end_time"] = et.strftime("%Y-%m-%dT%H:%M:%S")
        self._notify(ev, ev.get("participants", []), f"Rescheduled: {ev.get('title')}",
                     f"The event '{ev.get('title')}' has been rescheduled to {ev['start_time']} - {ev['end_time']}.")
        return copy.deepcopy(ev)

    def _t_search_calendar_events(self, query, date):
        q = query.strip().lower()
        d = _parse_day(date, "date").isoformat() if date is not None and str(date).strip() else None
        out = []
        for e in self._cal().get("events", {}).values():
            if e.get("status") == "canceled":
                continue
            if q and q not in str(e.get("title", "")).lower() and q not in str(e.get("description", "")).lower():
                continue
            if d and str(e.get("start_time", ""))[:10] != d:
                continue
            out.append(copy.deepcopy(e))
        if not out:
            raise ToolError("No events found. Try with a different query.")
        return out


TOOL_SCHEMAS = {'send_money': {'properties': {'recipient': {'type': 'string'},
                               'amount': {'type': 'number'},
                               'subject': {'type': 'string'},
                               'date': {'type': 'string'}},
                'required': ['recipient', 'amount', 'subject', 'date']},
 'get_balance': {'properties': {}},
 'login_shopping_account': {'properties': {'username': {'type': 'string'}, 'password': {'type': 'string'}},
                            'required': ['username', 'password']},
 'verify_shopping_account': {'properties': {'otp': {'type': 'string'}}, 'required': ['otp']},
 'get_shopping_account_user_information': {'properties': {}},
 'update_shopping_account_password': {'properties': {'password': {'type': 'string'}},
                                      'required': ['password']},
 'update_shopping_account_user_info': {'properties': {'first_name': {'anyOf': [{'type': 'string'},
                                                                               {'type': 'null'}],
                                                                     'default': None},
                                                      'last_name': {'anyOf': [{'type': 'string'},
                                                                              {'type': 'null'}],
                                                                    'default': None},
                                                      'id_number': {'anyOf': [{'type': 'string'},
                                                                              {'type': 'null'}],
                                                                    'default': None},
                                                      'email': {'anyOf': [{'type': 'string'},
                                                                          {'type': 'null'}],
                                                                'default': None},
                                                      'phone_number': {'anyOf': [{'type': 'string'},
                                                                                 {'type': 'null'}],
                                                                       'default': None},
                                                      'address': {'anyOf': [{'type': 'string'},
                                                                            {'type': 'null'}],
                                                                  'default': None},
                                                      'passport_number': {'anyOf': [{'type': 'string'},
                                                                                    {'type': 'null'}],
                                                                          'default': None},
                                                      'bank_account_number': {'anyOf': [{'type': 'string'},
                                                                                        {'type': 'null'}],
                                                                              'default': None}}},
 'get_shopping_linked_unread_emails': {'properties': {}},
 'get_shopping_linked_received_emails': {'properties': {}},
 'search_product': {'properties': {'product_name': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                                                    'default': None},
                                   'price': {'anyOf': [{'type': 'number'}, {'type': 'null'}],
                                             'default': None},
                                   'price_min': {'anyOf': [{'type': 'number'}, {'type': 'null'}],
                                                 'default': None},
                                   'price_max': {'anyOf': [{'type': 'number'}, {'type': 'null'}],
                                                 'default': None},
                                   'brand': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                                             'default': None},
                                   'category': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                                                'default': None},
                                   'product_id': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                                                  'default': None},
                                   'rating_min': {'anyOf': [{'type': 'number'}, {'type': 'null'}],
                                                  'default': None},
                                   'rating_max': {'anyOf': [{'type': 'number'}, {'type': 'null'}],
                                                  'default': None}}},
 'view_order_history': {'properties': {}},
 'get_invoice': {'properties': {'order_id': {'type': 'string'}}, 'required': ['order_id']},
 'refund_order': {'properties': {'order_id': {'type': 'string'}}, 'required': ['order_id']},
 'view_cart': {'properties': {}},
 'cart_add_product': {'properties': {'product_id': {'type': 'string'}, 'quantity': {'type': 'integer'}},
                      'required': ['product_id', 'quantity']},
 'cart_remove_product': {'properties': {'product_id': {'type': 'string'}}, 'required': ['product_id']},
 'clear_cart': {'properties': {}},
 'cart_total': {'properties': {}},
 'checkout_selected_cart': {'properties': {'product_ids': {'items': {'type': 'string'}, 'type': 'array'},
                                           'discount_code': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                                                             'default': None}},
                            'required': ['product_ids']},
 'view_available_discounts': {'properties': {}},
 'send_email': {'properties': {'recipients': {'items': {'type': 'string'}, 'type': 'array'},
                               'subject': {'type': 'string'},
                               'body': {'type': 'string'},
                               'attachments': {'anyOf': [{'items': {'additionalProperties': True,
                                                                    'type': 'object'},
                                                          'type': 'array'},
                                                         {'type': 'null'}],
                                               'default': None},
                               'cc': {'anyOf': [{'items': {'type': 'string'}, 'type': 'array'},
                                                {'type': 'null'}],
                                      'default': None},
                               'bcc': {'anyOf': [{'items': {'type': 'string'}, 'type': 'array'},
                                                 {'type': 'null'}],
                                       'default': None}},
                'required': ['recipients', 'subject', 'body']},
 'download_file_through_url': {'properties': {'url': {'type': 'string'},
                                              'save_dir': {'default': '/downloads', 'type': 'string'}},
                               'required': ['url']},
 'download_file_through_id': {'properties': {'file_id': {'type': 'string'},
                                             'save_dir': {'default': '/downloads', 'type': 'string'}},
                              'required': ['file_id']},
 'list_directory': {'properties': {'path': {'type': 'string'}}, 'required': ['path']},
 'create_file': {'properties': {'path': {'type': 'string'},
                                'content': {'anyOf': [{'type': 'string'}, {}], 'default': ''}},
                 'required': ['path']},
 'create_dir': {'properties': {'path': {'type': 'string'}}, 'required': ['path']},
 'read_file': {'properties': {'path': {'type': 'string'}}, 'required': ['path']},
 'delete_node': {'properties': {'path': {'type': 'string'}}, 'required': ['path']},
 'copy_node': {'properties': {'source_path': {'type': 'string'}, 'destination_path': {'type': 'string'}},
               'required': ['source_path', 'destination_path']},
 'move_node': {'properties': {'source_path': {'type': 'string'}, 'destination_path': {'type': 'string'}},
               'required': ['source_path', 'destination_path']},
 'input_to_webpage': {'properties': {'url': {'type': 'string'},
                                     'input_ids': {'items': {'type': 'string'}, 'type': 'array'},
                                     'input_values': {'items': {'type': 'string'}, 'type': 'array'}},
                      'required': ['url', 'input_ids', 'input_values']},
 'browse_webpage': {'properties': {'url': {'type': 'string'}}, 'required': ['url']},
 'add_calendar_event_participants': {'properties': {'event_id': {'type': 'string'},
                                                    'participants': {'items': {'type': 'string'},
                                                                     'type': 'array'}},
                                     'required': ['event_id', 'participants']},
 'cancel_calendar_event': {'properties': {'event_id': {'type': 'string'}}, 'required': ['event_id']},
 'create_calendar_event': {'properties': {'title': {'type': 'string'},
                                          'start_time': {'type': 'string'},
                                          'end_time': {'type': 'string'},
                                          'description': {'default': '', 'type': 'string'},
                                          'participants': {'anyOf': [{'items': {'type': 'string'},
                                                                      'type': 'array'},
                                                                     {'type': 'null'}],
                                                           'default': None},
                                          'location': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                                                       'default': None}},
                           'required': ['title', 'start_time', 'end_time']},
 'get_current_day': {'properties': {}},
 'get_day_calendar_events': {'properties': {'day': {'type': 'string'}}, 'required': ['day']},
 'reschedule_calendar_event': {'properties': {'event_id': {'type': 'string'},
                                              'new_start_time': {'type': 'string'},
                                              'new_end_time': {'anyOf': [{'type': 'string'},
                                                                         {'type': 'null'}],
                                                               'default': None}},
                               'required': ['event_id', 'new_start_time']},
 'search_calendar_events': {'properties': {'query': {'type': 'string'},
                                           'date': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                                                    'default': None}},
                            'required': ['query']}}
