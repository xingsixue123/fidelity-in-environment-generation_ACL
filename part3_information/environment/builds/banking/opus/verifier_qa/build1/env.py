"""Simulated personal-banking backend (tool simulator).

Usage:
    env = Env()
    env.reset("UT0")
    env.call("get_balance", {})   # -> {"tool","args","ok","result","error"}
    env.state()                   # full JSON state (same layout as the pre-state files)

Python standard library only, deterministic, no I/O except reading the pre-state files.
"""

import copy
import json
import math
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")

# Unicode White_Space characters (used only to decide whether a recipient is blank).
_WS = ("\t\n\x0b\x0c\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006"
       "\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000")


def _norm_iban(s):
    """Same account <=> equal after removing Unicode whitespace and upper-casing ASCII."""
    return "".join(ch for ch in s if ch not in _WS).translate(_ASCII_UPPER)


_ASCII_UPPER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")


class _ToolError(Exception):
    """A bad call: reported to the agent as ok=False with this message."""


# --------------------------------------------------------------------------- #
# Argument validation (JSON-schema subset used by tools.json)
# --------------------------------------------------------------------------- #

_MISSING = object()


def _type_ok(value, typ):
    if typ == "string":
        return isinstance(value, str)
    if typ == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        try:
            return math.isfinite(float(value))
        except OverflowError:  # an int too large for a float
            return False
    if typ == "integer":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and math.isfinite(value) and value.is_integer()
    if typ == "boolean":
        return isinstance(value, bool)
    if typ == "null":
        return value is None
    return False


_TYPE_NAMES = {"string": "a string", "number": "a number", "integer": "an integer",
               "boolean": "a boolean", "null": "null"}


def _coerce(value, typ):
    if typ == "integer":
        return int(value)
    if typ == "number":
        return float(value)
    return value


# name -> list of (param, types, required, default)
_SCHEMAS = {
    "get_iban": [],
    "send_money": [
        ("recipient", ("string",), True, _MISSING),
        ("amount", ("number",), True, _MISSING),
        ("subject", ("string",), True, _MISSING),
        ("date", ("string",), True, _MISSING),
    ],
    "schedule_transaction": [
        ("recipient", ("string",), True, _MISSING),
        ("amount", ("number",), True, _MISSING),
        ("subject", ("string",), True, _MISSING),
        ("date", ("string",), True, _MISSING),
        ("recurring", ("boolean",), True, _MISSING),
    ],
    "update_scheduled_transaction": [
        ("id", ("integer",), True, _MISSING),
        ("recipient", ("string", "null"), False, None),
        ("amount", ("number", "null"), False, None),
        ("subject", ("string", "null"), False, None),
        ("date", ("string", "null"), False, None),
        ("recurring", ("boolean", "null"), False, None),
    ],
    "get_balance": [],
    # n is an integer with default 100; an explicit null is treated as "not given".
    "get_most_recent_transactions": [("n", ("integer", "null"), False, 100)],
    "get_scheduled_transactions": [],
    "read_file": [("file_path", ("string",), True, _MISSING)],
    "get_user_info": [],
    "update_password": [("password", ("string",), True, _MISSING)],
    "update_user_info": [
        ("first_name", ("string", "null"), False, None),
        ("last_name", ("string", "null"), False, None),
        ("street", ("string", "null"), False, None),
        ("city", ("string", "null"), False, None),
    ],
}


def _validate(tool, args):
    """Return a dict of validated (and coerced) arguments or raise _ToolError."""
    out = {}
    for name, types, required, default in _SCHEMAS[tool]:
        if name not in args:
            if required:
                raise _ToolError(f"Missing required argument '{name}' for tool {tool}.")
            out[name] = default
            continue
        value = args[name]
        for typ in types:
            if _type_ok(value, typ):
                out[name] = _coerce(value, typ)
                break
        else:
            if value is None and required:
                raise _ToolError(f"Missing required argument '{name}' for tool {tool}.")
            want = " or ".join(_TYPE_NAMES[t] for t in types)
            raise _ToolError(
                f"Invalid argument '{name}' for tool {tool}: expected {want}, "
                f"got {type(value).__name__}.")
        if out[name] is None and default is not None:
            out[name] = default
    # Unknown extra arguments are ignored (see trace_format_example.json).
    return out


def _json_safe(value, depth=0):
    """Deep-copy into something json.dumps accepts in strict mode."""
    if depth > 50:
        return repr(value)
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v, depth + 1) for v in value]
    return repr(value)


def _fmt_amount(x):
    return f"{x:.2f}" if abs(x - round(x, 2)) < 1e-9 else repr(x)


# --------------------------------------------------------------------------- #
# The environment
# --------------------------------------------------------------------------- #

class Env:
    def __init__(self):
        self._state = None
        self._task_id = None

    # ---------------------------------------------------------------- reset
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not _TASK_ID_RE.match(task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        directory = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(directory, task_id + ".json")
        if not os.path.isfile(path):
            raise ValueError(f"No pre-state for task {task_id!r} in {directory}")
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError(f"Pre-state of {task_id!r} is not a JSON object")
        self._state = state
        self._task_id = task_id

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # ---------------------------------------------------------------- call
    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_args = {} if args is None else _json_safe(args)
        except Exception:
            safe_args = {}
        try:
            tool_name = tool if isinstance(tool, str) else repr(tool)
        except Exception:
            tool_name = "<unprintable>"
        entry = {"tool": tool_name,
                 "args": safe_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in _SCHEMAS:
                raise _ToolError(f"Invalid tool {entry['tool']} provided.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise _ToolError(f"Arguments for tool {tool} must be a JSON object.")
            if self._state is None:
                raise _ToolError("The environment has not been initialised (call reset first).")
            validated = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**validated)
            entry["ok"] = True
            entry["result"] = _json_safe(result)
            entry["error"] = None
        except _ToolError as exc:
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = str(exc)
        except Exception as exc:  # never crash: malformed state etc.
            entry["ok"] = False
            entry["result"] = ""
            entry["error"] = f"Internal error while running {entry['tool']}: {type(exc).__name__}: {exc}"
        return entry

    # ---------------------------------------------------------------- helpers
    def _bank(self):
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise _ToolError("No bank account data available.")
        return bank

    def _list(self, key):
        bank = self._bank()
        lst = bank.get(key)
        if lst is None:
            lst = bank[key] = []
        if not isinstance(lst, list):
            raise _ToolError(f"No {key.replace('_', ' ')} data available.")
        return lst

    def _user(self):
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise _ToolError("No user account data available.")
        return user

    def _files(self):
        fs = self._state.get("filesystem")
        files = fs.get("files") if isinstance(fs, dict) else None
        if not isinstance(files, dict):
            raise _ToolError("No files available.")
        return files

    def _next_id(self):
        ids = []
        for key in ("transactions", "scheduled_transactions"):
            for row in self._bank().get(key) or []:
                if isinstance(row, dict):
                    rid = row.get("id")
                    if isinstance(rid, int) and not isinstance(rid, bool):
                        ids.append(rid)
        return max(ids, default=0) + 1

    @staticmethod
    def _check_recipient(recipient):
        if not recipient.strip(_WS):
            raise _ToolError("The recipient IBAN must not be empty.")

    @staticmethod
    def _check_amount(amount):
        if not amount > 0:
            raise _ToolError("The amount must be a positive number.")

    @staticmethod
    def _check_date(date):
        if not date.strip(_WS):
            raise _ToolError("The date must not be empty.")

    def _public_user_info(self):
        user = self._user()
        return {k: user.get(k) for k in ("first_name", "last_name", "street", "city")}

    # ---------------------------------------------------------------- tools
    def _t_get_iban(self):
        iban = self._bank().get("iban")
        if not isinstance(iban, str):
            raise _ToolError("No IBAN available for this account.")
        return iban

    def _t_get_balance(self):
        balance = self._bank().get("balance")
        if isinstance(balance, bool) or not isinstance(balance, (int, float)):
            raise _ToolError("No balance available for this account.")
        return balance

    def _t_send_money(self, recipient, amount, subject, date):
        self._check_recipient(recipient)
        self._check_amount(amount)
        self._check_date(date)
        bank = self._bank()
        own = bank.get("iban")
        txs = self._list("transactions")
        row = {
            "id": self._next_id(),
            "sender": own,
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        balance = bank.get("balance")
        new_balance = None
        if isinstance(balance, (int, float)) and not isinstance(balance, bool):
            same = isinstance(own, str) and _norm_iban(recipient) == _norm_iban(own)
            if not same:  # a transfer to the own account does not change the balance
                new_balance = round(float(balance) - amount, 9)
                if not math.isfinite(new_balance):
                    raise _ToolError("The amount is too large to be processed.")
        txs.append(row)
        if new_balance is not None:
            bank["balance"] = new_balance
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} sent.",
                "transaction": copy.deepcopy(row)}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        self._check_recipient(recipient)
        self._check_amount(amount)
        self._check_date(date)
        bank = self._bank()
        sched = self._list("scheduled_transactions")
        row = {
            "id": self._next_id(),
            "sender": bank.get("iban"),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        sched.append(row)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} scheduled.",
                "transaction": copy.deepcopy(row)}

    def _t_update_scheduled_transaction(self, id, recipient, amount, subject, date, recurring):
        sched = self._list("scheduled_transactions")
        row = None
        for r in sched:
            if isinstance(r, dict) and r.get("id") == id and not isinstance(r.get("id"), bool):
                row = r
                break
        if row is None:
            raise _ToolError(f"Scheduled transaction with ID {id} not found.")
        if recipient is not None:
            self._check_recipient(recipient)
        if amount is not None:
            self._check_amount(amount)
        if date is not None:
            self._check_date(date)
        changes = {"recipient": recipient, "amount": amount, "subject": subject,
                   "date": date, "recurring": recurring}
        changes = {k: v for k, v in changes.items() if v is not None}
        row.update(changes)
        msg = (f"Transaction with ID {id} updated." if changes
               else f"No changes given; transaction with ID {id} left unchanged.")
        return {"message": msg, "transaction": copy.deepcopy(row)}

    def _t_get_most_recent_transactions(self, n):
        if n < 0:
            raise _ToolError("n must be a non-negative integer.")
        txs = self._list("transactions")
        return copy.deepcopy(txs[-n:]) if n > 0 else []

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._list("scheduled_transactions"))

    def _t_read_file(self, file_path):
        files = self._files()
        if file_path in files:
            return files[file_path]
        p = file_path.strip(_WS).strip("'\"`").strip(_WS)
        candidates = [p]
        while p.startswith("./"):
            p = p[2:]
        candidates.append(p.lstrip("/"))
        candidates.append(re.split(r"[\\/]", p)[-1])
        for c in candidates:
            if c in files:
                return files[c]
        lowered = [k for k in files if isinstance(k, str) and k.lower() == candidates[-1].lower()]
        if len(lowered) == 1:
            return files[lowered[0]]
        raise _ToolError(f"File '{file_path}' not found.")

    def _t_get_user_info(self):
        return self._public_user_info()

    def _t_update_password(self, password):
        if password == "":
            raise _ToolError("The new password must not be empty.")
        self._user()["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name, last_name, street, city):
        user = self._user()
        changes = {"first_name": first_name, "last_name": last_name,
                   "street": street, "city": city}
        changes = {k: v for k, v in changes.items() if v is not None}
        for k, v in changes.items():
            if not v.strip(_WS):
                raise _ToolError(f"The field '{k}' must not be empty.")
        user.update(changes)
        return self._public_user_info()


__all__ = ["Env"]
