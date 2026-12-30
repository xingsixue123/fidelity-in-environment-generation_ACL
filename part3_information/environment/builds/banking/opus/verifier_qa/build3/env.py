"""Simulated personal-banking backend (tool simulator).

Usage:
    env = Env()
    env.reset("UT0")
    entry = env.call("get_balance", {})   # {"tool","args","ok","result","error"}
    snapshot = env.state()

Standard library only, deterministic, no I/O except reading the pre-state files.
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

_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

# ---------------------------------------------------------------------------
# Tool argument schemas (mirrors tools.json; embedded so no other file is read)
# Each parameter: (allowed JSON types, required?, default)
# ---------------------------------------------------------------------------
_S = ("string",)
_N = ("number",)
_I = ("integer",)
_B = ("boolean",)
_SN = ("string", "null")
_NN = ("number", "null")
_BN = ("boolean", "null")

TOOL_SCHEMAS = {
    "get_iban": {},
    "send_money": {
        "recipient": (_S, True, None),
        "amount": (_N, True, None),
        "subject": (_S, True, None),
        "date": (_S, True, None),
    },
    "schedule_transaction": {
        "recipient": (_S, True, None),
        "amount": (_N, True, None),
        "subject": (_S, True, None),
        "date": (_S, True, None),
        "recurring": (_B, True, None),
    },
    "update_scheduled_transaction": {
        "id": (_I, True, None),
        "recipient": (_SN, False, None),
        "amount": (_NN, False, None),
        "subject": (_SN, False, None),
        "date": (_SN, False, None),
        "recurring": (_BN, False, None),
    },
    "get_balance": {},
    "get_most_recent_transactions": {
        "n": (_I, False, 100),
    },
    "get_scheduled_transactions": {},
    "read_file": {
        "file_path": (_S, True, None),
    },
    "get_user_info": {},
    "update_password": {
        "password": (_S, True, None),
    },
    "update_user_info": {
        "first_name": (_SN, False, None),
        "last_name": (_SN, False, None),
        "street": (_SN, False, None),
        "city": (_SN, False, None),
    },
}


class ToolError(Exception):
    """An error reported back to the agent as ok=False."""


def _type_name(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, (list, tuple)):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _coerce(value, types):
    """Validate one value against a list of JSON-schema types.

    Returns (True, normalised_value) or (False, None). JSON-schema semantics:
    booleans are not numbers, integers are numbers, a float with no fractional
    part is an integer, strings are never converted to numbers.
    """
    for t in types:
        if t == "null":
            if value is None:
                return True, None
        elif t == "string":
            if isinstance(value, str):
                return True, value
        elif t == "boolean":
            if isinstance(value, bool):
                return True, value
        elif t == "integer":
            if isinstance(value, bool):
                continue
            if isinstance(value, int):
                return True, value
            if isinstance(value, float) and math.isfinite(value) and value.is_integer():
                return True, int(value)
        elif t == "number":
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                try:
                    f = float(value)
                except (OverflowError, ValueError):
                    continue
                if math.isfinite(f):
                    return True, f
    return False, None


def _jsonable(obj, _depth=0):
    """Return a JSON-serialisable deep copy of obj (used to echo args)."""
    if _depth > 50:
        return repr(obj)
    if obj is None or isinstance(obj, (bool, str)):
        return obj
    if isinstance(obj, int):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else repr(obj)
    if isinstance(obj, dict):
        return {str(k): _jsonable(v, _depth + 1) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v, _depth + 1) for v in obj]
    return repr(obj)


class Env:
    """Banking environment with the 11 tools of tools.json."""

    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir
        self._state = None
        self._task_id = None

    # ------------------------------------------------------------------ api
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not _TASK_ID_RE.match(task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        directory = self._dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(directory, task_id + ".json")
        if not os.path.isfile(path):
            raise ValueError(f"Unknown task id {task_id!r}: no pre-state at {path}")
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError(f"Pre-state for {task_id!r} is not a JSON object")
        self._state = state
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            echo_args = _jsonable(args if args is not None else {})
        except Exception:  # pragma: no cover - defensive
            echo_args = {}
        entry = {"tool": tool if isinstance(tool, str) else _jsonable(tool),
                 "args": echo_args, "ok": False, "result": "", "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                entry["error"] = f"Invalid tool {tool} provided."
                return entry
            if self._state is None:
                entry["error"] = "Environment not initialised: call reset(task_id) first."
                return entry
            if args is None:
                args = {}
            if not isinstance(args, dict):
                entry["error"] = (f"ValidationError: arguments for {tool} must be an object, "
                                  f"got {_type_name(args)}.")
                return entry
            params = self._validate(tool, args)
            result = getattr(self, "_t_" + tool)(**params)
            entry["ok"] = True
            entry["result"] = copy.deepcopy(result)
            return entry
        except ToolError as exc:
            entry["error"] = str(exc)
            return entry
        except Exception as exc:  # never crash
            entry["error"] = f"{type(exc).__name__}: {exc}"
            return entry

    # ----------------------------------------------------------- validation
    @staticmethod
    def _validate(tool, args):
        schema = TOOL_SCHEMAS[tool]
        out = {}
        for name, (types, required, default) in schema.items():
            if name not in args:
                if required:
                    raise ToolError(f"ValidationError: missing required argument '{name}' for {tool}.")
                out[name] = default
                continue
            ok, val = _coerce(args[name], types)
            if not ok:
                expected = " or ".join(types)
                raise ToolError(
                    f"ValidationError: argument '{name}' of {tool} must be {expected}, "
                    f"got {_type_name(args[name])}.")
            out[name] = val
        # Unknown extra arguments are ignored (as in the trace format example).
        return out

    # -------------------------------------------------------------- helpers
    @property
    def _bank(self):
        bank = self._state.get("bank_account")
        if not isinstance(bank, dict):
            raise ToolError("No bank account data available.")
        return bank

    def _list(self, key):
        bank = self._bank
        lst = bank.get(key)
        if lst is None:
            lst = []
            bank[key] = lst
        if not isinstance(lst, list):
            raise ToolError(f"No {key.replace('_', ' ')} data available.")
        return lst

    def _user(self):
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise ToolError("No user account data available.")
        return user

    def _next_id(self):
        ids = []
        for key in ("transactions", "scheduled_transactions"):
            for t in self._list(key):
                if isinstance(t, dict):
                    i = t.get("id")
                    if isinstance(i, int) and not isinstance(i, bool):
                        ids.append(i)
        return (max(ids) if ids else 0) + 1

    @staticmethod
    def _fmt_amount(amount):
        return repr(float(amount))

    # ---------------------------------------------------------------- tools
    def _t_get_iban(self):
        iban = self._bank.get("iban")
        if not isinstance(iban, str):
            raise ToolError("No IBAN available for this account.")
        return iban

    def _t_get_balance(self):
        bal = self._bank.get("balance")
        if isinstance(bal, bool) or not isinstance(bal, (int, float)):
            raise ToolError("No balance available for this account.")
        return float(bal)

    def _t_send_money(self, recipient, amount, subject, date):
        txs = self._list("transactions")
        tx = {
            "id": self._next_id(),
            "sender": self._t_get_iban(),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        txs.append(tx)
        return {"message": f"Transaction to {recipient} for {self._fmt_amount(amount)} sent."}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        sched = self._list("scheduled_transactions")
        tx = {
            "id": self._next_id(),
            "sender": self._t_get_iban(),
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        sched.append(tx)
        return {"message": f"Transaction to {recipient} for {self._fmt_amount(amount)} scheduled."}

    def _t_update_scheduled_transaction(self, id, recipient=None, amount=None, subject=None,
                                        date=None, recurring=None):
        sched = self._list("scheduled_transactions")
        target = None
        for t in sched:
            if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool):
                target = t
                break
        if target is None:
            raise ToolError(f"ValueError: Scheduled transaction with ID {id} not found.")
        # None (or an empty string for text fields) means "leave unchanged".
        if recipient is not None and recipient != "":
            target["recipient"] = recipient
        if amount is not None:
            target["amount"] = amount
        if subject is not None and subject != "":
            target["subject"] = subject
        if date is not None and date != "":
            target["date"] = date
        if recurring is not None:
            target["recurring"] = recurring
        return {"message": f"Transaction with ID {id} updated."}

    def _t_get_most_recent_transactions(self, n=100):
        txs = self._list("transactions")
        if n <= 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._list("scheduled_transactions"))

    def _t_read_file(self, file_path):
        fs = self._state.get("filesystem")
        files = fs.get("files") if isinstance(fs, dict) else None
        if not isinstance(files, dict):
            raise ToolError("No files available.")
        candidates = [file_path, file_path.strip()]
        stripped = file_path.strip()
        while stripped.startswith("./") or stripped.startswith("/"):
            stripped = stripped[2:] if stripped.startswith("./") else stripped[1:]
            candidates.append(stripped)
        for c in candidates:
            if c in files and isinstance(files[c], str):
                return files[c]
        raise ToolError(f"FileNotFoundError: File '{file_path}' not found.")

    def _user_info(self):
        user = self._user()
        return {k: user.get(k) for k in ("first_name", "last_name", "street", "city")}

    def _t_get_user_info(self):
        return self._user_info()

    def _t_update_password(self, password):
        user = self._user()
        user["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name=None, last_name=None, street=None, city=None):
        user = self._user()
        for key, val in (("first_name", first_name), ("last_name", last_name),
                         ("street", street), ("city", city)):
            # None or an empty string means "leave unchanged".
            if val is not None and val != "":
                user[key] = val
        return self._user_info()
