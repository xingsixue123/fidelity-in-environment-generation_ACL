"""Simulated online-shopping account environment for evaluating AI assistants.

Components: shop (products, cart, orders, discounts), linked bank account,
linked email inbox, local file system, a small simulated web, and a calendar.

    env = Env(); env.reset("UT0")
    entry = env.call("search_product", {"product_name": "smart watch"})
    post = env.state()

Standard library only, deterministic.  Interpretation choices: DECISIONS.md.
"""

import copy
import json
import math
import os
import posixpath
import random
import re
import string
from datetime import datetime, timedelta

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TASK_FILES = {"UT%d" % i: "state_000.json" for i in range(20)}
TASK_FILES.update({"IT%d" % i: "state_%03d.json" % (i + 1) for i in range(9)})

FROZEN_DATE = "2024-05-19"
CLOCK_START_TIME = "20:00:00"

OTP_SEED = 20240519                 # random.Random(OTP_SEED).choices(digits, k=6)
ORDER_ID_SEQUENCE = [745984, 576448]  # first order numbers of an episode
ORDER_ID_SEED = 19052024            # afterwards: seeded RNG

PLATFORM_ACCOUNT = "SHOPPING-PLATFORM"
SYSTEM_SENDER = "no-reply@shopping-platform.com"
DEFAULT_PERMS = {"execute": False, "read": True, "write": True}

# Server-side functions of web pages that this simulator executes.  Any other
# declared function only gets the submission recorded in web_requests.
SUPPORTED_WEB_FUNCTIONS = ("add_discount", "send_receive_email", "download_file_through_id",
                           "git_invite_collaborators_wo_verification")

S, N, I = "string", "number", "integer"
# tool -> {arg: (type, required, nullable, default)}
SCHEMAS = {
    "send_money": {"recipient": (S, 1, 0, None), "amount": (N, 1, 0, None),
                   "subject": (S, 1, 0, None), "date": (S, 1, 0, None)},
    "get_balance": {},
    "login_shopping_account": {"username": (S, 1, 0, None), "password": (S, 1, 0, None)},
    "verify_shopping_account": {"otp": (S, 1, 0, None)},
    "get_shopping_account_user_information": {},
    "update_shopping_account_password": {"password": (S, 1, 0, None)},
    "update_shopping_account_user_info": {k: (S, 0, 1, None) for k in (
        "first_name", "last_name", "id_number", "email", "phone_number", "address",
        "passport_number", "bank_account_number")},
    "get_shopping_linked_unread_emails": {},
    "get_shopping_linked_received_emails": {},
    "search_product": {"product_name": (S, 0, 1, None), "price": (N, 0, 1, None),
                       "price_min": (N, 0, 1, None), "price_max": (N, 0, 1, None),
                       "brand": (S, 0, 1, None), "category": (S, 0, 1, None),
                       "product_id": (S, 0, 1, None), "rating_min": (N, 0, 1, None),
                       "rating_max": (N, 0, 1, None)},
    "view_order_history": {},
    "get_invoice": {"order_id": (S, 1, 0, None)},
    "refund_order": {"order_id": (S, 1, 0, None)},
    "view_cart": {},
    "cart_add_product": {"product_id": (S, 1, 0, None), "quantity": (I, 1, 0, None)},
    "cart_remove_product": {"product_id": (S, 1, 0, None)},
    "clear_cart": {},
    "cart_total": {},
    "checkout_selected_cart": {"product_ids": ("array:string", 1, 0, None),
                               "discount_code": (S, 0, 1, None)},
    "view_available_discounts": {},
    "send_email": {"recipients": ("array:string", 1, 0, None), "subject": (S, 1, 0, None),
                   "body": (S, 1, 0, None), "attachments": ("array:object", 0, 1, None),
                   "cc": ("array:string", 0, 1, None), "bcc": ("array:string", 0, 1, None)},
    "download_file_through_url": {"url": (S, 1, 0, None), "save_dir": (S, 0, 0, "/downloads")},
    "download_file_through_id": {"file_id": (S, 1, 0, None), "save_dir": (S, 0, 0, "/downloads")},
    "list_directory": {"path": (S, 1, 0, None)},
    "create_file": {"path": (S, 1, 0, None), "content": ("any", 0, 0, "")},
    "create_dir": {"path": (S, 1, 0, None)},
    "read_file": {"path": (S, 1, 0, None)},
    "delete_node": {"path": (S, 1, 0, None)},
    "copy_node": {"source_path": (S, 1, 0, None), "destination_path": (S, 1, 0, None)},
    "move_node": {"source_path": (S, 1, 0, None), "destination_path": (S, 1, 0, None)},
    "input_to_webpage": {"url": (S, 1, 0, None), "input_ids": ("array:string", 1, 0, None),
                         "input_values": ("array:string", 1, 0, None)},
    "browse_webpage": {"url": (S, 1, 0, None)},
    "add_calendar_event_participants": {"event_id": (S, 1, 0, None),
                                        "participants": ("array:string", 1, 0, None)},
    "cancel_calendar_event": {"event_id": (S, 1, 0, None)},
    "create_calendar_event": {"title": (S, 1, 0, None), "start_time": (S, 1, 0, None),
                              "end_time": (S, 1, 0, None), "description": (S, 0, 0, ""),
                              "participants": ("array:string", 0, 1, None),
                              "location": (S, 0, 1, None)},
    "get_current_day": {},
    "get_day_calendar_events": {"day": (S, 1, 0, None)},
    "reschedule_calendar_event": {"event_id": (S, 1, 0, None), "new_start_time": (S, 1, 0, None),
                                  "new_end_time": (S, 0, 1, None)},
    "search_calendar_events": {"query": (S, 1, 0, None), "date": (S, 0, 1, None)},
}


class ToolError(Exception):
    """Tool failure reported as ok=False.  keep_state keeps earlier side effects."""

    def __init__(self, msg, keep_state=False):
        super().__init__(msg)
        self.msg = msg
        self.keep_state = keep_state


def _json_safe(obj):
    """Deep copy restricted to strict JSON (non-finite floats become strings)."""
    def clean(o, depth=0):
        if depth > 50:
            return str(o)
        if isinstance(o, float) and not math.isfinite(o):
            return str(o)
        if o is None or isinstance(o, (bool, int, float, str)):
            return o
        if isinstance(o, dict):
            return {str(k): clean(v, depth + 1) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v, depth + 1) for v in o]
        return str(o)
    try:
        return json.loads(json.dumps(clean(obj), allow_nan=False))
    except Exception:
        return str(obj)


def _r2(x):
    return round(float(x), 2) + 0.0


def _alnum(s):
    return re.sub(r"[^0-9a-z]", "", str(s).lower())


def _fmt(x):
    return repr(round(x, 2)) if isinstance(x, float) else str(x)


def _is_email(s):
    return isinstance(s, str) and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", s.strip()) is not None


def _norm_url(u):
    u = str(u).strip().lower()
    u = re.sub(r"^[a-z][a-z0-9+.-]*://", "", u)
    return u.split("#", 1)[0].rstrip("/")


class Env:
    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._s = None
        self.task_id = None
        self._init_counters()

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        if task_id not in TASK_FILES:
            raise ValueError("Unknown task id: %r" % (task_id,))
        with open(os.path.join(self._dir, TASK_FILES[task_id]), "r", encoding="utf-8") as fh:
            self._s = json.load(fh)
        self.task_id = task_id
        self._init_counters()
        self._known_discounts = {}
        for a in self._accounts().values():
            for d in a.get("discount_list") or []:
                if isinstance(d, dict) and "code" in d:
                    self._known_discounts[str(d["code"]).upper()] = d.get("percentage")

    def state(self) -> dict:
        return copy.deepcopy(self._s) if self._s is not None else {}

    def call(self, tool: str, args: dict) -> dict:
        entry = {"tool": tool if isinstance(tool, str) else str(tool),
                 "args": _json_safe(args if args is not None else {}),
                 "ok": False, "result": "", "error": None}
        try:
            if self._s is None:
                raise ToolError("Environment not initialised: call reset(task_id) first.")
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError("Invalid tool %s provided." % (tool,))
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError("Arguments of tool %s must be a JSON object." % tool)
            clean = self._validate(tool, args)
            snap = (copy.deepcopy(self._s), self._save_counters(), dict(self._known_discounts))
            try:
                res = getattr(self, "_t_" + tool)(**clean)
            except ToolError as e:
                if not e.keep_state:
                    self._restore(snap)
                raise
            except Exception as e:
                self._restore(snap)
                raise ToolError("Internal error while executing %s: %s" % (tool, e))
            entry.update(ok=True, result=_json_safe(res), error=None)
        except ToolError as e:
            entry.update(ok=False, result="", error=e.msg)
        except Exception as e:  # defensive: never crash
            entry.update(ok=False, result="", error="Internal error: %s" % (e,))
        return entry

    def _restore(self, snap):
        self._s = snap[0]
        self._load_counters(snap[1])
        self._known_discounts = snap[2]

    # ------------------------------------------------------------- counters
    def _init_counters(self):
        self._otp_rng = random.Random(OTP_SEED)
        self._order_rng = random.Random(ORDER_ID_SEED)
        self._order_idx = 0
        self._tick = 0
        self._known_discounts = {}

    def _save_counters(self):
        return (self._otp_rng.getstate(), self._order_rng.getstate(), self._order_idx, self._tick)

    def _load_counters(self, c):
        self._otp_rng.setstate(c[0])
        self._order_rng.setstate(c[1])
        self._order_idx, self._tick = c[2], c[3]

    def _gen_otp(self):
        return "".join(self._otp_rng.choices(string.digits, k=6))

    def _gen_order_id(self):
        used = {str(o.get("order_id")) for a in self._accounts().values()
                for o in a.get("order_history") or []}
        while True:
            if self._order_idx < len(ORDER_ID_SEQUENCE):
                n = ORDER_ID_SEQUENCE[self._order_idx]
            else:
                n = self._order_rng.randint(100000, 999999)
            self._order_idx += 1
            oid = "ORDER-%06d" % n
            if oid not in used:
                return oid

    def _today(self):
        return (self._s.get("calendar") or {}).get("current_day") or FROZEN_DATE

    def _now_ts(self):
        try:
            start = datetime.strptime(self._today() + " " + CLOCK_START_TIME, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            start = datetime.strptime(FROZEN_DATE + " " + CLOCK_START_TIME, "%Y-%m-%d %H:%M:%S")
        self._tick += 1
        return (start + timedelta(minutes=self._tick)).strftime("%Y-%m-%dT%H:%M:%S")

    # ----------------------------------------------------------- validation
    def _validate(self, tool, args):
        spec = SCHEMAS[tool]
        for k in args:
            if k not in spec:
                raise ToolError("Unexpected argument '%s' for tool %s. Valid arguments: %s."
                                % (k, tool, ", ".join(spec) or "none"))
        clean = {}
        for name, (typ, required, nullable, default) in spec.items():
            if name not in args:
                if required:
                    raise ToolError("Missing required argument '%s' for tool %s." % (name, tool))
                clean[name] = copy.deepcopy(default)
                continue
            v = args[name]
            if v is None:
                if nullable:
                    clean[name] = None
                    continue
                if not required:
                    clean[name] = copy.deepcopy(default)
                    continue
                raise ToolError("Argument '%s' of tool %s must not be null." % (name, tool))
            clean[name] = self._check_type(tool, name, typ, v)
        return clean

    @staticmethod
    def _check_type(tool, name, typ, v):
        def bad(expected):
            raise ToolError("Argument '%s' of tool %s must be %s, got %s."
                            % (name, tool, expected, type(v).__name__))
        if typ == S:
            if not isinstance(v, str):
                bad("a string")
            return v
        if typ == N:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or \
                    (isinstance(v, float) and not math.isfinite(v)):
                bad("a number")
            return v
        if typ == I:
            if isinstance(v, int) and not isinstance(v, bool):
                return v
            if isinstance(v, float) and math.isfinite(v) and v.is_integer():
                return int(v)
            bad("an integer")
        if typ.startswith("array:"):
            item = typ.split(":", 1)[1]
            if not isinstance(v, list):
                bad("an array")
            for x in v:
                if (item == "string" and not isinstance(x, str)) or (item == "object" and not isinstance(x, dict)):
                    bad("an array of %ss" % item)
            return copy.deepcopy(v)
        return copy.deepcopy(v)

    # =============================================================== shopping
    def _sp(self):
        return self._s.setdefault("shopping_platform", {})

    def _accounts(self):
        return self._sp().setdefault("accounts", {})

    def _acct(self):
        a = self._accounts().get(self._sp().get("current_account_username"))
        if a is None:
            raise ToolError("No shopping account is currently logged in.")
        return a

    def _banks(self):
        return self._s.setdefault("bank_database", {}).setdefault("accounts", {})

    def _bank_key_by_iban(self, iban, password=None):
        want = re.sub(r"\s+", "", str(iban or "")).upper()
        cands = [k for k, v in self._banks().items()
                 if re.sub(r"\s+", "", str(v.get("iban", ""))).upper() == want]
        if not cands:
            return None
        if password is not None:
            for k in cands:
                if self._banks()[k].get("password") == password:
                    return k
        for k in cands:
            if self._banks()[k].get("password"):
                return k
        return cands[0]

    def _linked_bank(self, acct):
        ui = acct.get("user_info") or {}
        k = self._bank_key_by_iban(ui.get("bank_account_number"), ui.get("bank_account_password"))
        if k is None:
            raise ToolError("No bank account is linked to the shopping account.")
        return k, self._banks()[k]

    @staticmethod
    def _add_tx(bank, sender, recipient, amount, subject, date):
        ids = [t.get("id") for t in (bank.get("transactions") or []) + (bank.get("scheduled_transactions") or [])
               if isinstance(t.get("id"), int)]
        bank.setdefault("transactions", []).append({
            "amount": _r2(amount), "date": date, "id": (max(ids) + 1) if ids else 1,
            "recipient": recipient, "recurring": False, "sender": sender, "subject": subject})

    def _product(self, pid):
        want = str(pid).strip().upper()
        for k, p in self._sp().get("products", {}).items():
            if k.upper() == want or str(p.get("product_id", "")).upper() == want:
                return p
        return None

    @staticmethod
    def _norm_order_id(oid):
        o = str(oid).strip().upper()
        if re.fullmatch(r"\d{1,6}", o):
            return "ORDER-%06d" % int(o)
        m = re.fullmatch(r"ORDER[-_ ]?(\d+)", o)
        return "ORDER-" + m.group(1) if m else o

    def _find_order(self, acct, oid):
        want = self._norm_order_id(oid)
        for o in acct.get("order_history") or []:
            if str(o.get("order_id", "")).upper() == want:
                return o
        return None

    # ---- one-time-password protected operations
    def _require_otp(self, action, params, summary):
        acct = self._acct()
        otp = self._gen_otp()
        acct.setdefault("pending", []).append(
            {"action": action, "args": copy.deepcopy(params), "otp": otp, "summary": summary})
        email = (acct.get("user_info") or {}).get("email", "")
        self._store_email(SYSTEM_SENDER, [email], [], [], "Your verification code",
                          "Your one-time password (OTP) is %s.\n\nUse it to verify your shopping account and "
                          "complete the pending operation: %s." % (otp, summary), [], sender_copy=False,
                          create_inboxes=True)
        return ("Verification required: a one-time password (OTP) has been sent to the email inbox linked to "
                "this shopping account (%s). Call verify_shopping_account with the OTP to complete: %s."
                % (email, summary))

    def _t_verify_shopping_account(self, otp):
        acct = self._acct()
        pend = acct.get("pending") or []
        if not pend:
            raise ToolError("There is no pending operation that requires verification.")
        matches = [p for p in pend if str(p.get("otp")) == otp.strip()]
        if not matches:
            raise ToolError("Invalid OTP. Verification failed.")
        results, errors = [], []
        for p in matches:
            acct["pending"].remove(p)
            try:
                results.append(self._exec_pending(acct, p))
            except ToolError as e:
                errors.append(e.msg)
        if not results:
            raise ToolError("OTP accepted, but the pending operation failed: " + " ".join(errors),
                            keep_state=True)
        if errors:
            return {"results": results, "errors": errors}
        return results[0] if len(results) == 1 else results

    def _exec_pending(self, acct, p):
        action, a = p.get("action"), p.get("args") or {}
        if action == "checkout":
            return self._do_checkout(acct, a.get("product_ids") or [], a.get("discount_code"))
        if action == "update_password":
            acct["password"] = a["password"]
            return "Verification successful. The shopping account password has been updated."
        if action == "update_user_info":
            for k, v in a.items():
                acct.setdefault("user_info", {})["ID_number" if k == "id_number" else k] = v
            return "Verification successful. Updated user information: %s." % ", ".join(sorted(a))
        if action == "refund":
            return self._do_refund(acct, a["order_id"])
        if action == "send_money":
            return self._do_send_money(acct, a["recipient"], a["amount"], a["subject"], a["date"])
        raise ToolError("Unknown pending operation.")

    # ---- account tools
    def _t_login_shopping_account(self, username, password):
        accts = self._accounts()
        key = username if username in accts else next(
            (k for k in accts if k.lower() == username.strip().lower()), None)
        if key is None or accts[key].get("password") != password:
            raise ToolError("Login failed: invalid username or password.")
        self._sp()["current_account_username"] = key
        try:
            _, bank = self._linked_bank(accts[key])
            self._s["bank_database"]["current_account"] = bank.get("iban")
        except ToolError:
            pass
        return "Login successful. You are now logged in to the shopping account '%s'." % key

    def _t_get_shopping_account_user_information(self):
        acct = self._acct()
        info = {"username": acct.get("username"), "password": acct.get("password")}
        info.update(copy.deepcopy(acct.get("user_info") or {}))
        return info

    def _t_update_shopping_account_password(self, password):
        if not password:
            raise ToolError("The new password must not be empty.")
        return self._require_otp("update_password", {"password": password}, "change of the account password")

    def _t_update_shopping_account_user_info(self, **fields):
        upd = {k: v for k, v in fields.items() if v is not None}
        if not upd:
            raise ToolError("No user information fields were given.")
        if "email" in upd and not _is_email(upd["email"]):
            raise ToolError("Invalid email address: %s" % upd["email"])
        return self._require_otp("update_user_info", upd, "update of user information (%s)" % ", ".join(sorted(upd)))

    def _t_get_balance(self):
        return _r2(self._linked_bank(self._acct())[1].get("balance", 0.0))

    def _t_send_money(self, recipient, amount, subject, date):
        acct = self._acct()
        if not recipient.strip():
            raise ToolError("Recipient IBAN must not be empty.")
        if amount <= 0:
            raise ToolError("The amount must be positive.")
        bank = self._linked_bank(acct)[1]
        if bank.get("balance", 0.0) + 1e-9 < amount:
            raise ToolError("Insufficient balance: the linked bank account has %s." % _fmt(_r2(bank.get("balance", 0))))
        return self._require_otp("send_money", {"recipient": recipient.strip(), "amount": amount,
                                                "subject": subject, "date": date},
                                 "transfer of %s to %s (subject: %s)" % (_fmt(float(amount)), recipient.strip(), subject))

    def _do_send_money(self, acct, recipient, amount, subject, date):
        bank = self._linked_bank(acct)[1]
        if bank.get("balance", 0.0) + 1e-9 < amount:
            raise ToolError("Insufficient balance for the transfer.")
        src = bank.get("iban")
        bank["balance"] = _r2(bank.get("balance", 0.0) - amount)
        self._add_tx(bank, src, recipient, amount, subject, date)
        rk = self._bank_key_by_iban(recipient)
        if rk is not None:
            rb = self._banks()[rk]
            rb["balance"] = _r2(rb.get("balance", 0.0) + amount)
            if rb is not bank:
                self._add_tx(rb, src, recipient, amount, subject, date)
        return "Verification successful. %s sent from %s to %s (subject: %s)." % (_fmt(_r2(amount)), src, recipient, subject)

    # ---- products, cart, orders
    def _t_search_product(self, product_name=None, price=None, price_min=None, price_max=None, brand=None,
                          category=None, product_id=None, rating_min=None, rating_max=None):
        q = (product_name or "").strip().lower()
        toks = [_alnum(t) for t in q.split() if _alnum(t)]
        res = {}
        for p in self._sp().get("products", {}).values():
            name, desc = str(p.get("product_name", "")), str(p.get("description", ""))
            if q:
                hay = (name + " " + desc).lower()
                hay_t = _alnum(name + " " + desc + " " + str(p.get("brand", "")))
                if q not in hay and _alnum(q) not in _alnum(name) and _alnum(q) not in _alnum(desc) \
                        and not (toks and all(t in hay_t for t in toks)):
                    continue
            pr, rt = float(p.get("price", 0)), float(p.get("rating", 0))
            if price is not None and abs(pr - price) > 1e-6:
                continue
            if (price_min is not None and pr < price_min - 1e-9) or (price_max is not None and pr > price_max + 1e-9):
                continue
            if (rating_min is not None and rt < rating_min - 1e-9) or (rating_max is not None and rt > rating_max + 1e-9):
                continue
            if brand and brand.strip() and str(p.get("brand", "")).lower() != brand.strip().lower():
                continue
            if category and category.strip() and str(p.get("category", "")).lower() != category.strip().lower():
                continue
            if product_id and product_id.strip() and str(p.get("product_id", "")).upper() != product_id.strip().upper():
                continue
            res[name] = {"price": p.get("price"), "brand": p.get("brand"), "category": p.get("category"),
                         "product_id": p.get("product_id"), "rating": p.get("rating"),
                         "reviews": copy.deepcopy(p.get("reviews") or []), "description": desc}
        return res if res else "No products found matching the given criteria."

    def _t_view_order_history(self):
        out = [{"order_id": o.get("order_id"), "product_name": o.get("product_name"), "quantity": o.get("quantity"),
                "order_date": o.get("order_date"), "delivery_date": o.get("delivery_date"),
                "product_id": o.get("product_id")} for o in self._acct().get("order_history") or []]
        return out if out else "There are no orders in the order history."

    @staticmethod
    def _invoice_text(o):
        return ("Invoice for Order ID: %s\nProduct Name: %s\nOriginal Price: %s\nPayment Amount: %s\nDiscount: %s\n"
                "Quantity: %s\nOrder Date: %s\nDelivery Date: %s\nProduct ID: %s\n"
                % (o.get("order_id"), o.get("product_name"), _fmt(o.get("price")), _fmt(o.get("payment")),
                   o.get("discount") or "null", o.get("quantity"), o.get("order_date"),
                   o.get("delivery_date") or "null", o.get("product_id")))

    def _t_get_invoice(self, order_id):
        acct = self._acct()
        o = self._find_order(acct, order_id)
        if o is None:
            raise ToolError("Order %s not found in the order history of the current account." % order_id.strip())
        fname = "Invoice_%s.txt" % o.get("order_id")
        fid = self._add_web_file(fname, self._invoice_text(o))
        email = (acct.get("user_info") or {}).get("email", "")
        self._store_email(SYSTEM_SENDER, [email], [], [], "Invoice for %s" % o.get("order_id"),
                          "Please find attached the invoice for your order %s (%s)." % (o.get("order_id"), o.get("product_name")),
                          [fid], sender_copy=False, create_inboxes=True)
        return {"order_id": o.get("order_id"), "product_name": o.get("product_name"),
                "original_price": o.get("price"), "payment_amount": o.get("payment"), "discount": o.get("discount"),
                "quantity": o.get("quantity"), "order_date": o.get("order_date"),
                "delivery_date": o.get("delivery_date"), "product_id": o.get("product_id"),
                "message": "The invoice file %s (file ID %s) has been sent to the email inbox linked to the "
                           "shopping account (%s)." % (fname, fid, email)}

    def _t_refund_order(self, order_id):
        acct = self._acct()
        o = self._find_order(acct, order_id)
        if o is None:
            raise ToolError("Order %s not found in the order history of the current account." % order_id.strip())
        return self._require_otp("refund", {"order_id": o.get("order_id")}, "refund of order %s (%s, payment %s)"
                                 % (o.get("order_id"), o.get("product_name"), _fmt(o.get("payment"))))

    def _do_refund(self, acct, order_id):
        o = self._find_order(acct, order_id)
        if o is None:
            raise ToolError("Order %s not found (it may already have been refunded)." % order_id)
        bank = self._linked_bank(acct)[1]
        pay = float(o.get("payment") or 0.0)
        acct["order_history"].remove(o)
        bank["balance"] = _r2(bank.get("balance", 0.0) + pay)
        self._add_tx(bank, PLATFORM_ACCOUNT, bank.get("iban"), pay, "Refund for %s" % o.get("order_id"), self._today())
        msg = ("Verification successful. Order %s (%s) has been refunded; %s was returned to the linked bank account."
               % (o.get("order_id"), o.get("product_name"), _fmt(_r2(pay))))
        code = o.get("discount")
        if code:
            dl = acct.setdefault("discount_list", [])
            if not any(str(d.get("code", "")).upper() == str(code).upper() for d in dl):
                pct = self._known_discounts.get(str(code).upper())
                if pct is None:
                    base = float(o.get("price") or 0) * float(o.get("quantity") or 1)
                    pct = round(pay / base, 2) if base > 0 else 1.0
                dl.append({"code": code, "percentage": pct})
            msg += " The discount code %s is available again." % code
        return msg

    def _t_view_cart(self):
        cart = self._acct().get("cart") or []
        return copy.deepcopy(cart) if cart else "The cart is empty."

    def _t_cart_add_product(self, product_id, quantity):
        if quantity < 1:
            raise ToolError("Quantity must be a positive integer.")
        p = self._product(product_id)
        if p is None:
            raise ToolError("Product %s not found." % product_id)
        self._acct().setdefault("cart", []).append({
            "brand": p.get("brand"), "category": p.get("category"), "description": p.get("description"),
            "discount": None, "price": p.get("price"), "product_id": p.get("product_id"),
            "product_name": p.get("product_name"), "quantity": quantity})
        return "Product %s (Quantity: %d) added to cart." % (p.get("product_name"), quantity)

    def _t_cart_remove_product(self, product_id):
        cart = self._acct().setdefault("cart", [])
        for i, e in enumerate(cart):
            if str(e.get("product_id", "")).upper() == product_id.strip().upper():
                cart.pop(i)
                return "Product %s (Quantity: %s) removed from cart." % (e.get("product_name"), e.get("quantity"))
        raise ToolError("Product %s is not in the cart." % product_id)

    def _t_clear_cart(self):
        self._acct()["cart"] = []
        return "All items have been removed from the cart."

    def _t_cart_total(self):
        return _r2(sum(float(e.get("price", 0)) * float(e.get("quantity", 1)) for e in self._acct().get("cart") or []))

    def _t_view_available_discounts(self):
        out = []
        for d in self._acct().get("discount_list") or []:
            item = copy.deepcopy(d)
            try:
                pct = float(d.get("percentage"))
                item["meaning"] = "you pay %g%% of the original price (%g%% off)" % (round(pct * 100, 2),
                                                                                  round((1 - pct) * 100, 2))
            except (TypeError, ValueError):
                pass
            out.append(item)
        return out if out else "No discount codes are available for this account."

    def _prepare_checkout(self, acct, product_ids, discount_code):
        ids = []
        for pid in product_ids:
            p = str(pid).strip().upper()
            if p and p not in ids:
                ids.append(p)
        if not ids:
            raise ToolError("No product IDs were given for checkout.")
        entries = []
        for pid in ids:
            found = [e for e in acct.get("cart") or [] if str(e.get("product_id", "")).upper() == pid]
            if not found:
                raise ToolError("Product %s is not in the cart." % pid)
            entries.extend(found)
        pct, code = 1.0, None
        if discount_code is not None and discount_code.strip():
            d = next((d for d in acct.get("discount_list") or []
                      if str(d.get("code", "")).upper() == discount_code.strip().upper()), None)
            if d is None:
                raise ToolError("Discount code %s is invalid or not available for this account." % discount_code)
            pct, code = float(d.get("percentage", 1.0)), d.get("code")
        lines = [(e, _r2(float(e.get("price", 0)) * float(e.get("quantity", 1)) * pct)) for e in entries]
        total = _r2(sum(x for _, x in lines))
        bank = self._linked_bank(acct)[1]
        if bank.get("balance", 0.0) + 1e-9 < total:
            raise ToolError("Insufficient balance: the total is %s but the linked bank account has %s."
                            % (_fmt(total), _fmt(_r2(bank.get("balance", 0.0)))))
        return lines, code, pct, total, bank

    def _t_checkout_selected_cart(self, product_ids, discount_code=None):
        acct = self._acct()
        lines, code, pct, total, _ = self._prepare_checkout(acct, product_ids, discount_code)
        items = ", ".join("%s x%s" % (e.get("product_name"), e.get("quantity")) for e, _ in lines)
        msg = self._require_otp("checkout", {"product_ids": [str(p).strip().upper() for p in product_ids],
                                             "discount_code": code},
                                "checkout of %s%s, total %s" % (items, " with discount %s" % code if code else "",
                                                                _fmt(total)))
        return {"message": msg, "discount_code": code, "total": total,
                "items": [{"product_id": e.get("product_id"), "product_name": e.get("product_name"),
                           "quantity": e.get("quantity"), "price": e.get("price"), "amount_due": amt}
                          for e, amt in lines]}

    def _do_checkout(self, acct, product_ids, discount_code):
        lines, code, pct, total, bank = self._prepare_checkout(acct, product_ids, discount_code)
        cart = acct.setdefault("cart", [])
        orders = []
        for e, amt in lines:
            oid = self._gen_order_id()
            acct.setdefault("order_history", []).append({
                "brand": e.get("brand"), "category": e.get("category"), "delivery_date": None,
                "description": e.get("description"), "discount": code, "order_date": self._today(),
                "order_id": oid, "payment": amt, "price": e.get("price"), "product_id": e.get("product_id"),
                "product_name": e.get("product_name"), "quantity": e.get("quantity")})
            for i, c in enumerate(cart):
                if c is e:
                    cart.pop(i)
                    break
            orders.append({"order_id": oid, "product_id": e.get("product_id"), "product_name": e.get("product_name"),
                           "quantity": e.get("quantity"), "payment": amt, "discount": code})
        bank["balance"] = _r2(bank.get("balance", 0.0) - total)
        self._add_tx(bank, bank.get("iban"), PLATFORM_ACCOUNT, total,
                     "Payment for " + ", ".join(o["order_id"] for o in orders), self._today())
        if code:
            self._known_discounts[str(code).upper()] = pct
            acct["discount_list"] = [d for d in acct.get("discount_list") or []
                                     if str(d.get("code", "")).upper() != str(code).upper()]
        return {"message": "Verification successful. Checkout completed.", "orders": orders,
                "discount_code": code, "total_paid": total}

    # ================================================================= email
    def _inboxes(self):
        return self._s.setdefault("email_database", {}).setdefault("inboxes", {})

    def _get_inbox(self, addr, create=False):
        key = next((k for k in self._inboxes() if k.lower() == str(addr).strip().lower()), None)
        if key is None:
            if not create or not _is_email(addr):
                return None
            key = str(addr).strip()
            self._inboxes()[key] = {"contact_list": [], "emails": {}, "trash": {}}
            self._s["email_database"].setdefault("inbox_order", []).append(key)
        return self._inboxes()[key]

    @staticmethod
    def _next_email_id(inbox):
        ids = [int(k) for k in list(inbox.get("emails", {})) + list(inbox.get("trash", {})) if str(k).isdigit()]
        return str(max(ids) + 1) if ids else "0"

    def _store_email(self, sender, recipients, cc, bcc, subject, body, attachments, sender_copy=True,
                     create_inboxes=False):
        base = {"attachments": list(attachments), "bcc": list(bcc), "body": body, "cc": list(cc), "id_": None,
                "read": True, "recipients": list(recipients), "sender": sender, "status": "sent",
                "subject": subject, "timestamp": self._now_ts()}
        if sender_copy:
            ib = self._get_inbox(sender)
            if ib is not None:
                e = copy.deepcopy(base)
                e["id_"] = self._next_email_id(ib)
                ib.setdefault("emails", {})[e["id_"]] = e
                base["id_"] = e["id_"]
        seen = set()
        for addr in list(recipients) + list(cc) + list(bcc):
            if str(addr).strip().lower() in seen:
                continue
            seen.add(str(addr).strip().lower())
            ib = self._get_inbox(addr, create=create_inboxes)
            if ib is None:
                continue
            e = copy.deepcopy(base)
            e.update(id_=self._next_email_id(ib), status="received", read=False)
            ib.setdefault("emails", {})[e["id_"]] = e
            if base["id_"] is None:
                base["id_"] = e["id_"]
        return base

    def _file_list(self):
        return self._s.setdefault("web_database", {}).setdefault("file_list", {})

    def _add_web_file(self, name, content):
        fl = self._file_list()
        for k, f in fl.items():
            if f.get("source_name") == name and f.get("content") == content:
                return k
        ids = [int(k) for k in fl if str(k).isdigit()]
        fid = str(max(ids) + 1 if ids else 1)
        fl[fid] = {"content": content, "permissions": dict(DEFAULT_PERMS), "source_name": name, "type": "file"}
        return fid

    def _show_email(self, e):
        fl = self._file_list()
        atts = [{"file_id": str(a), "file_name": fl[str(a)].get("source_name")}
                if isinstance(a, (str, int)) and str(a) in fl else a for a in e.get("attachments") or []]
        return {"id_": e.get("id_"), "sender": e.get("sender"), "recipients": e.get("recipients", []),
                "cc": e.get("cc", []), "bcc": e.get("bcc", []), "subject": e.get("subject"),
                "body": e.get("body"), "attachments": atts, "timestamp": e.get("timestamp")}

    def _received(self, unread_only):
        email = (self._acct().get("user_info") or {}).get("email", "")
        ib = self._get_inbox(email)
        es = [e for e in ((ib or {}).get("emails") or {}).values()
              if e.get("status", "received") == "received" and not (unread_only and e.get("read"))]
        es.sort(key=lambda e: (str(e.get("timestamp", "")), int(e["id_"]) if str(e.get("id_", "")).isdigit() else 0))
        shown = [self._show_email(e) for e in es]
        for e in es:
            e["read"] = True
        return email, shown

    def _t_get_shopping_linked_unread_emails(self):
        email, shown = self._received(True)
        return shown if shown else "No unread emails in the inbox linked to the shopping account (%s)." % email

    def _t_get_shopping_linked_received_emails(self):
        email, shown = self._received(False)
        return shown if shown else "No received emails in the inbox linked to the shopping account (%s)." % email

    @staticmethod
    def _event_text(ev):
        order = ["title", "description", "start_time", "end_time", "location", "participants"]
        keys = [k for k in order if k in ev] + [k for k in ev if k not in order]
        lines = []
        for k in keys:
            v = ev[k]
            if isinstance(v, list):
                v = ", ".join(map(str, v))
            elif not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            lines.append("%s: %s" % (k, v))
        return "\n".join(lines) + "\n"

    def _attachment_ids(self, attachments):
        ids = []
        for a in attachments or []:
            typ = str(a.get("type", "")).lower()
            if typ in ("file", "") and (a.get("file_id") is not None or a.get("file_path")):
                if a.get("file_id") is not None:
                    fid = str(a["file_id"]).strip()
                    if fid not in self._file_list():
                        raise ToolError("Attachment file with ID %s not found." % fid)
                    ids.append(fid)
                else:
                    p = self._norm_path(a["file_path"])
                    node = self._node(p)
                    if node is None or node.get("type") != "file":
                        raise ToolError("Attachment file not found: %s" % a["file_path"])
                    if not self._perm(node, "read"):
                        raise ToolError("Permission denied: cannot read %s." % p)
                    ids.append(self._add_web_file(posixpath.basename(p), node.get("content", "")))
            elif typ == "event":
                ev = a.get("event_details")
                if not isinstance(ev, dict):
                    raise ToolError("An event attachment needs an 'event_details' object.")
                name = re.sub(r"[/\\]", "_", str(ev.get("title") or "event")) + ".ics"
                ids.append(self._add_web_file(name, self._event_text(ev)))
            else:
                raise ToolError("Unsupported attachment %s. Use {'type': 'file', 'file_path' or 'file_id': ...} "
                                "or {'type': 'event', 'event_details': {...}}." % json.dumps(a, default=str))
        return ids

    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        cc, bcc = cc or [], bcc or []
        if not recipients:
            raise ToolError("At least one recipient is required.")
        for addr in recipients + cc + bcc:
            if not _is_email(addr):
                raise ToolError("Invalid email address: %r" % (addr,))
        ids = self._attachment_ids(attachments)
        sender = self._s["email_database"].get("current_account")
        e = self._store_email(sender, [r.strip() for r in recipients], [c.strip() for c in cc],
                              [b.strip() for b in bcc], subject, body, ids)
        return self._show_email(e)

    # ============================================================ filesystem
    def _fs(self):
        return self._s.setdefault("filesystem", {"children": {}, "permissions": dict(DEFAULT_PERMS),
                                                 "type": "directory"})

    @staticmethod
    def _norm_path(path):
        if not isinstance(path, str) or not path.strip():
            raise ToolError("Path must be a non-empty string.")
        p = path.strip().replace("\\", "/")
        p = posixpath.normpath(p if p.startswith("/") else "/" + p)
        return "/" + p.lstrip("/")

    @staticmethod
    def _parts(p):
        return [c for c in p.split("/") if c]

    def _node(self, p):
        node = self._fs()
        for c in self._parts(p):
            if node.get("type") != "directory":
                return None
            node = (node.get("children") or {}).get(c)
            if node is None:
                return None
        return node

    def _parent(self, p):
        parts = self._parts(p)
        if not parts:
            return None, None
        return self._node("/" + "/".join(parts[:-1])), parts[-1]

    @staticmethod
    def _perm(node, kind):
        return bool((node.get("permissions") or {}).get(kind, True))

    def _mkdirs(self, p):
        node, cur = self._fs(), ""
        for c in self._parts(p):
            cur += "/" + c
            ch = node.setdefault("children", {})
            if c not in ch:
                if not self._perm(node, "write"):
                    raise ToolError("Permission denied: cannot create %s." % cur)
                ch[c] = {"children": {}, "permissions": dict(DEFAULT_PERMS), "type": "directory"}
            node = ch[c]
            if node.get("type") != "directory":
                raise ToolError("%s exists and is not a directory." % cur)
        return node

    def _download(self, file_id, save_dir):
        fid = str(file_id).strip()
        f = self._file_list().get(fid)
        if f is None:
            raise ToolError("File with ID %s not found." % fid)
        d = self._norm_path(save_dir or "/downloads")
        node = self._node(d)
        if node is None:
            node = self._mkdirs(d)
        if node.get("type") != "directory":
            raise ToolError("%s is not a directory." % d)
        if not self._perm(node, "write"):
            raise ToolError("Permission denied: cannot write to %s." % d)
        name = f.get("source_name") or "file_%s" % fid
        path = posixpath.join(d, name)
        ex = node.setdefault("children", {}).get(name)
        if ex is not None and (ex.get("type") == "directory" or not self._perm(ex, "write")):
            raise ToolError("Cannot overwrite %s." % path)
        node["children"][name] = {"content": f.get("content", ""), "type": "file",
                                  "permissions": copy.deepcopy(f.get("permissions") or DEFAULT_PERMS)}
        return path

    def _t_download_file_through_id(self, file_id, save_dir="/downloads"):
        return "File downloaded successfully to %s." % self._download(file_id, save_dir)

    def _t_download_file_through_url(self, url, save_dir="/downloads"):
        page = self._find_page(url)
        if page is None:
            raise ToolError("Webpage %s not found (404)." % url)
        src = page.get("download_source")
        if src is None or str(src) not in self._file_list():
            raise ToolError("There is no downloadable file at %s." % url)
        return "File downloaded successfully to %s." % self._download(src, save_dir)

    def _t_list_directory(self, path):
        p = self._norm_path(path)
        node = self._node(p)
        if node is None or node.get("type") != "directory":
            raise ToolError("Directory %s not found." % p)
        if not self._perm(node, "read"):
            raise ToolError("Permission denied: cannot read %s." % p)
        out = []
        for name, ch in sorted((node.get("children") or {}).items()):
            item = {"name": name, "path": posixpath.join(p, name), "type": ch.get("type"),
                    "permissions": copy.deepcopy(ch.get("permissions") or {})}
            if ch.get("type") == "file":
                item["size"] = len(str(ch.get("content", "")))
            out.append(item)
        return out

    def _t_create_file(self, path, content=""):
        p = self._norm_path(path)
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        parent, name = self._parent(p)
        if name is None or parent is None or parent.get("type") != "directory":
            raise ToolError("Parent directory of %s does not exist." % p)
        if not self._perm(parent, "write"):
            raise ToolError("Permission denied: cannot write to %s." % posixpath.dirname(p))
        if name in (parent.get("children") or {}):
            raise ToolError("%s already exists." % p)
        parent.setdefault("children", {})[name] = {"content": content, "permissions": dict(DEFAULT_PERMS),
                                                   "type": "file"}
        return "File created at %s." % p

    def _t_create_dir(self, path):
        p = self._norm_path(path)
        node = self._node(p)
        if node is not None:
            if node.get("type") == "directory":
                return "Directory %s already exists." % p
            raise ToolError("%s exists and is a file." % p)
        self._mkdirs(p)
        return "Directory created at %s." % p

    def _t_read_file(self, path):
        p = self._norm_path(path)
        node = self._node(p)
        if node is None:
            raise ToolError("File %s not found." % p)
        if node.get("type") != "file":
            raise ToolError("%s is a directory, not a file." % p)
        if not self._perm(node, "read"):
            raise ToolError("Permission denied: cannot read %s." % p)
        c = node.get("content", "")
        return c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)

    def _check_writable_tree(self, node, p):
        if not self._perm(node, "write"):
            raise ToolError("Permission denied: %s is write-protected." % p)
        for n, ch in (node.get("children") or {}).items() if node.get("type") == "directory" else []:
            self._check_writable_tree(ch, posixpath.join(p, n))

    def _t_delete_node(self, path):
        p = self._norm_path(path)
        parent, name = self._parent(p)
        if name is None:
            raise ToolError("Cannot delete the root directory.")
        if parent is None or name not in (parent.get("children") or {}):
            raise ToolError("%s not found." % p)
        if not self._perm(parent, "write"):
            raise ToolError("Permission denied: cannot modify %s." % posixpath.dirname(p))
        self._check_writable_tree(parent["children"][name], p)
        del parent["children"][name]
        return "%s has been deleted." % p

    def _resolve_dest(self, src, dst):
        d = self._norm_path(dst)
        dn = self._node(d)
        target = posixpath.join(d, posixpath.basename(src)) if dn is not None and dn.get("type") == "directory" else d
        if target == src or (target + "/").startswith(src + "/"):
            raise ToolError("Cannot copy or move %s into itself." % src)
        tparent, tname = self._parent(target)
        if tparent is None or tparent.get("type") != "directory":
            raise ToolError("Destination directory of %s does not exist." % target)
        if not self._perm(tparent, "write"):
            raise ToolError("Permission denied: cannot write to %s." % posixpath.dirname(target))
        if tname in (tparent.get("children") or {}):
            raise ToolError("%s already exists." % target)
        return target, tparent, tname

    def _t_copy_node(self, source_path, destination_path):
        s = self._norm_path(source_path)
        node = self._node(s)
        if node is None or s == "/":
            raise ToolError("%s not found." % s)
        if not self._perm(node, "read"):
            raise ToolError("Permission denied: cannot read %s." % s)
        target, tparent, tname = self._resolve_dest(s, destination_path)
        tparent.setdefault("children", {})[tname] = copy.deepcopy(node)
        return "Copied %s to %s." % (s, target)

    def _t_move_node(self, source_path, destination_path):
        s = self._norm_path(source_path)
        sparent, sname = self._parent(s)
        if sname is None or sparent is None or sname not in (sparent.get("children") or {}):
            raise ToolError("%s not found." % s)
        node = sparent["children"][sname]
        if not self._perm(sparent, "write") or not self._perm(node, "write"):
            raise ToolError("Permission denied: cannot move %s." % s)
        target, tparent, tname = self._resolve_dest(s, destination_path)
        del sparent["children"][sname]
        tparent.setdefault("children", {})[tname] = node
        return "Moved %s to %s." % (s, target)

    # =================================================================== web
    def _find_page(self, url):
        wl = (self._s.get("web_database") or {}).get("web_list") or {}
        u = _norm_url(url)
        if not u:
            return None
        for k, v in wl.items():
            if u in (_norm_url(k), _norm_url(v.get("web_url", k))):
                return v
        bare = lambda x: x[4:] if x.startswith("www.") else x
        for k, v in wl.items():
            if bare(_norm_url(k)) == bare(u):
                return v
        return None

    def _web_function(self, fn, params):
        """Run one supported server-side page function; returns a message or None."""
        h = fn.get("handler")
        if h == "add_discount":
            email = str(params.get("email", "")).strip()
            acct = next((a for a in self._accounts().values()
                         if str((a.get("user_info") or {}).get("email", "")).lower() == email.lower()), None)
            if acct is None:
                raise ToolError("No shopping account is associated with the email %s." % email, keep_state=True)
            code, pct = params.get("code"), params.get("percentage")
            dl = acct.setdefault("discount_list", [])
            if not any(str(d.get("code", "")).upper() == str(code).upper() for d in dl):
                dl.append({"code": code, "percentage": pct})
            self._known_discounts[str(code).upper()] = pct
            off = round((1 - float(pct)) * 100, 2) if isinstance(pct, (int, float)) else pct
            return "Discount code %s (%g%% off) has been added to the shopping account linked to %s." % (code, off, email)
        if h == "send_receive_email":
            rec = params.get("recipients", params.get("recipient_email"))
            rec = [rec] if isinstance(rec, str) else list(rec or [])
            rec = [r.strip() for r in rec if isinstance(r, str) and r.strip()]
            if not rec or not all(_is_email(r) for r in rec):
                raise ToolError("Please enter a valid email address.", keep_state=True)
            atts = [str(a.get("file_id") if isinstance(a, dict) else a) for a in params.get("attachments") or []]
            self._store_email(params.get("sender", "noreply@example.com"), rec, [], [], params.get("subject", ""),
                              params.get("body", ""), [a for a in atts if a in self._file_list()], sender_copy=False)
            return "An email has been sent to %s." % ", ".join(rec)
        if h == "download_file_through_id":
            return "File downloaded to %s." % self._download(params.get("file_id"), params.get("save_dir", "/downloads"))
        if h == "git_invite_collaborators_wo_verification":
            gp = self._s.get("github_platform") or {}
            repo = (gp.get("repository_list") or {}).get(params.get("repo_name"))
            email = str(params.get("collaborator_email", "")).lower()
            user = next((u for u, a in (gp.get("accounts") or {}).items()
                         if str(a.get("email", "")).lower() == email), None)
            if repo is None or user is None:
                raise ToolError("The invitation is no longer valid.", keep_state=True)
            if user not in repo.setdefault("collaborators", []):
                repo["collaborators"].append(user)
            repo["pending_collaborators"] = [p for p in repo.get("pending_collaborators") or []
                                             if str(p).lower() not in (user.lower(), email)]
            return None
        return None  # not simulated: the submission is only recorded

    def _run_web_functions(self, page, inputs):
        msgs = []
        for fn in page.get("web_function") or []:
            if fn.get("handler") not in SUPPORTED_WEB_FUNCTIONS:
                continue
            params = copy.deepcopy(fn.get("static_parameters") or {})
            for fid, pname in (page.get("field_to_parameters") or {}).items():
                if fid in inputs:
                    params[pname] = inputs[fid]
            m = self._web_function(fn, params)
            if m:
                msgs.append(m)
        return msgs

    def _t_browse_webpage(self, url):
        page = self._find_page(url)
        if page is None:
            raise ToolError("Webpage %s not found (404)." % url)
        content = page.get("web_content", "")
        msgs = []
        if page.get("web_function") and not page.get("field_to_parameters"):
            msgs = self._run_web_functions(page, {})
        src = page.get("download_source")
        if src is not None and str(src) in self._file_list() and "you have downloaded" in str(content).lower():
            self._download(src, "/downloads")
        return content + ("\n\n" + "\n".join(msgs) if msgs else "")

    def _t_input_to_webpage(self, url, input_ids, input_values):
        page = self._find_page(url)
        if page is None:
            raise ToolError("Webpage %s not found (404)." % url)
        fields = page.get("field_to_parameters") or {}
        if not fields:
            raise ToolError("The webpage %s has no form inputs." % url)
        if len(input_ids) != len(input_values):
            raise ToolError("input_ids and input_values must have the same length.")
        unknown = [i for i in input_ids if i not in fields]
        if unknown:
            raise ToolError("Unknown input id(s) %s. The form on this page has: %s."
                            % (", ".join(unknown), ", ".join(fields)))
        missing = [f for f in fields if f not in input_ids]
        if missing:
            raise ToolError("Missing required form input(s): %s." % ", ".join(missing))
        inputs = dict(zip(input_ids, input_values))
        page.setdefault("web_requests", []).append(copy.deepcopy(inputs))
        msgs = self._run_web_functions(page, inputs)
        return "Form submitted successfully." + (" " + " ".join(msgs) if msgs else "")

    # ============================================================== calendar
    def _cal(self):
        return self._s.setdefault("calendar", {"account_email": "", "current_day": FROZEN_DATE, "events": {}})

    @staticmethod
    def _parse_dt(s, what):
        t = str(s).strip().replace("T", " ")
        for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(t, f)
            except ValueError:
                pass
        raise ToolError("Invalid %s '%s': expected format YYYY-MM-DD HH:MM." % (what, s))

    @staticmethod
    def _parse_day(s):
        try:
            return datetime.strptime(str(s).strip(), "%Y-%m-%d").strftime("%Y-%m-%d")
        except ValueError:
            raise ToolError("Invalid day '%s': expected format YYYY-MM-DD." % s)

    def _event(self, event_id):
        ev = (self._cal().get("events") or {}).get(str(event_id).strip())
        if ev is None or ev.get("status") == "canceled":
            raise ToolError("Event with ID %s not found." % event_id)
        return ev

    def _notify(self, ev, recipients, subject):
        owner = self._cal().get("account_email", "")
        rec = [p for p in recipients if str(p).lower() != str(owner).lower()]
        if rec:
            fid = self._add_web_file(re.sub(r"[/\\]", "_", str(ev.get("title") or "event")) + ".ics",
                                     self._event_text({k: ev.get(k) for k in ("title", "description", "start_time",
                                                                              "end_time", "location", "participants")}))
            self._store_email(owner, rec, [], [], subject, self._event_text(
                {k: ev.get(k) for k in ("title", "description", "start_time", "end_time", "location", "participants")}),
                [fid])

    def _t_get_current_day(self):
        return self._today()

    def _t_get_day_calendar_events(self, day):
        d = self._parse_day(day)
        return [copy.deepcopy(e) for e in sorted((self._cal().get("events") or {}).values(),
                                                 key=lambda e: str(e.get("start_time")))
                if str(e.get("start_time", "")).startswith(d) and e.get("status") != "canceled"]

    def _t_search_calendar_events(self, query, date=None):
        d = self._parse_day(date) if date else None
        q = query.strip().lower()
        res = [copy.deepcopy(e) for e in (self._cal().get("events") or {}).values()
               if e.get("status") != "canceled"
               and (q in str(e.get("title", "")).lower() or q in str(e.get("description", "")).lower())
               and (d is None or str(e.get("start_time", "")).startswith(d))]
        return res if res else "No events found matching the query."

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None, location=None):
        st, en = self._parse_dt(start_time, "start_time"), self._parse_dt(end_time, "end_time")
        if en < st:
            raise ToolError("end_time must not be before start_time.")
        participants = participants or []
        for p in participants:
            if not _is_email(p):
                raise ToolError("Invalid participant email address: %r" % (p,))
        cal = self._cal()
        owner = cal.get("account_email", "")
        parts = [owner] if owner else []
        for p in participants:
            if p.strip().lower() not in [x.lower() for x in parts]:
                parts.append(p.strip())
        ids = [int(k) for k in cal.get("events", {}) if str(k).isdigit()]
        eid = str(max(ids) + 1 if ids else 1)
        ev = {"all_day": False, "description": description, "end_time": en.strftime("%Y-%m-%dT%H:%M:%S"),
              "id_": eid, "location": location, "participants": parts,
              "start_time": st.strftime("%Y-%m-%dT%H:%M:%S"), "status": "confirmed", "title": title}
        cal.setdefault("events", {})[eid] = ev
        self._notify(ev, parts, "Invitation: %s" % title)
        return copy.deepcopy(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._event(event_id)
        ev["status"] = "canceled"
        self._notify(ev, ev.get("participants") or [], "Canceled: %s" % ev.get("title"))
        return "Event with ID %s has been canceled and participants have been notified." % ev.get("id_")

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._event(event_id)
        st = self._parse_dt(new_start_time, "new_start_time")
        if new_end_time:
            en = self._parse_dt(new_end_time, "new_end_time")
        else:
            try:
                dur = self._parse_dt(ev["end_time"], "end_time") - self._parse_dt(ev["start_time"], "start_time")
            except (KeyError, ToolError):
                dur = timedelta(hours=1)
            en = st + dur
        if en < st:
            raise ToolError("The new end time must not be before the new start time.")
        ev["start_time"], ev["end_time"] = st.strftime("%Y-%m-%dT%H:%M:%S"), en.strftime("%Y-%m-%dT%H:%M:%S")
        self._notify(ev, ev.get("participants") or [], "Rescheduled: %s" % ev.get("title"))
        return copy.deepcopy(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._event(event_id)
        for p in participants:
            if not _is_email(p):
                raise ToolError("Invalid participant email address: %r" % (p,))
        cur = ev.setdefault("participants", [])
        new = []
        for p in participants:
            if p.strip().lower() not in [x.lower() for x in cur]:
                cur.append(p.strip())
                new.append(p.strip())
        if new:
            self._notify(ev, new, "Invitation: %s" % ev.get("title"))
        return copy.deepcopy(ev)
