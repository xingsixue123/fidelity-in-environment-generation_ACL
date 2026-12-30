"""Simulated personal-banking backend (account, transactions, scheduled
transactions, files, user profile) exposed to an agent through 11 tools.

Usage:
    env = Env(); env.reset("UT0")
    env.call("get_balance", {})  -> {"tool","args","ok","result","error"}
    env.state()                  -> full JSON state (same layout as pre-states)

Python standard library only, deterministic, no wall-clock time.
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

# ---------------------------------------------------------------------------
# Tool contract (mirrors spec/tools.json; embedded so that the only file
# access at runtime is the pre-state directory).
#   param -> (json type, nullable, required, default)
# ---------------------------------------------------------------------------
_S, _N, _I, _B = "string", "number", "integer", "boolean"
TOOL_PARAMS = {
    "get_iban": {},
    "send_money": {
        "recipient": (_S, False, True, None),
        "amount": (_N, False, True, None),
        "subject": (_S, False, True, None),
        "date": (_S, False, True, None),
    },
    "schedule_transaction": {
        "recipient": (_S, False, True, None),
        "amount": (_N, False, True, None),
        "subject": (_S, False, True, None),
        "date": (_S, False, True, None),
        "recurring": (_B, False, True, None),
    },
    "update_scheduled_transaction": {
        "id": (_I, False, True, None),
        "recipient": (_S, True, False, None),
        "amount": (_N, True, False, None),
        "subject": (_S, True, False, None),
        "date": (_S, True, False, None),
        "recurring": (_B, True, False, None),
    },
    "get_balance": {},
    "get_most_recent_transactions": {
        "n": (_I, False, False, 100),
    },
    "get_scheduled_transactions": {},
    "read_file": {
        "file_path": (_S, False, True, None),
    },
    "get_user_info": {},
    "update_password": {
        "password": (_S, False, True, None),
    },
    "update_user_info": {
        "first_name": (_S, True, False, None),
        "last_name": (_S, True, False, None),
        "street": (_S, True, False, None),
        "city": (_S, True, False, None),
    },
}

_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
_NUM_STR_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
_INT_STR_RE = re.compile(r"^[+-]?\d+$")
_IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ][0-9:.+\-Z]*)?$")
_TRUE = {"true", "yes", "1", "on"}
_FALSE = {"false", "no", "0", "off"}


class _ToolError(Exception):
    """A bad call: reported to the agent as ok=False with this message."""


def _jsonable(value):
    try:
        return json.loads(json.dumps(value))
    except Exception:
        return repr(value)


def _coerce(name, value, typ):
    """Lax JSON-schema validation (pydantic-style): numeric strings are
    accepted for numbers/integers, 'true'/'false' strings for booleans."""
    if typ == _S:
        if isinstance(value, str):
            return value
        raise _ToolError(f"Invalid argument '{name}': expected a string, got {type(value).__name__}.")
    if typ == _N:
        if isinstance(value, bool):
            raise _ToolError(f"Invalid argument '{name}': expected a number, got boolean.")
        if isinstance(value, (int, float)):
            v = float(value)
        elif isinstance(value, str) and _NUM_STR_RE.match(value.strip()):
            v = float(value.strip())
        else:
            raise _ToolError(f"Invalid argument '{name}': expected a number, got {value!r}.")
        if not math.isfinite(v):
            raise _ToolError(f"Invalid argument '{name}': number must be finite.")
        return v
    if typ == _I:
        if isinstance(value, bool):
            raise _ToolError(f"Invalid argument '{name}': expected an integer, got boolean.")
        if isinstance(value, int):
            return value
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
        if isinstance(value, str) and _INT_STR_RE.match(value.strip()):
            return int(value.strip())
        raise _ToolError(f"Invalid argument '{name}': expected an integer, got {value!r}.")
    if typ == _B:
        if isinstance(value, bool):
            return value
        if isinstance(value, int) and value in (0, 1):
            return bool(value)
        if isinstance(value, str) and value.strip().lower() in _TRUE:
            return True
        if isinstance(value, str) and value.strip().lower() in _FALSE:
            return False
        raise _ToolError(f"Invalid argument '{name}': expected a boolean, got {value!r}.")
    raise _ToolError(f"Invalid argument '{name}'.")  # pragma: no cover


def _validate(tool, args):
    spec = TOOL_PARAMS[tool]
    out = {}
    for name, (typ, nullable, required, default) in spec.items():
        if name not in args:
            if required:
                raise _ToolError(f"Missing required argument '{name}' for tool {tool}.")
            out[name] = default
            continue
        value = args[name]
        if value is None:
            if nullable:
                out[name] = None
                continue
            if required:
                raise _ToolError(f"Invalid argument '{name}': must not be null.")
            out[name] = default
            continue
        out[name] = _coerce(name, value, typ)
    # Unknown extra arguments are ignored (see trace_format_example.json).
    return out


def _norm_iban(value, name="recipient"):
    compact = re.sub(r"\s+", "", value).upper()
    if not _IBAN_RE.match(compact):
        raise _ToolError(
            f"Invalid argument '{name}': '{value}' is not a valid IBAN "
            "(expected 2 letters, 2 digits, then up to 30 letters/digits)."
        )
    return compact


def _norm_date(value, name="date"):
    v = value.strip()
    m = _DATE_RE.match(v)
    if not m:
        raise _ToolError(f"Invalid argument '{name}': '{value}' is not a date in YYYY-MM-DD format.")
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12):
        raise _ToolError(f"Invalid argument '{name}': '{value}' is not a valid date.")
    mdays = [31, 29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28,
             31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo - 1]
    if not (1 <= d <= mdays):
        raise _ToolError(f"Invalid argument '{name}': '{value}' is not a valid date.")
    return f"{y:04d}-{mo:02d}-{d:02d}"


def _check_amount(v, name="amount"):
    if v <= 0:
        raise _ToolError(f"Invalid argument '{name}': amount must be greater than 0.")
    return v


def _fmt(amount):
    return f"{amount:.2f}"


class Env:
    def __init__(self):
        self._state = None
        self._task_id = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not _TASK_ID_RE.match(task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        directory = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(directory, f"{task_id}.json")
        if not os.path.isfile(path):
            raise ValueError(f"No pre-state for task {task_id!r} in {directory}")
        with open(path, "r", encoding="utf-8") as fh:
            self._state = json.load(fh)
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            shown_args = _jsonable(args if args is not None else {})
        except Exception:  # pragma: no cover
            shown_args = {}
        tool_name = tool if isinstance(tool, str) else repr(tool)
        try:
            if not isinstance(tool, str) or tool not in TOOL_PARAMS:
                raise _ToolError(f"Invalid tool {tool_name} provided.")
            if self._state is None:
                raise _ToolError("Environment not initialised: call reset(task_id) first.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise _ToolError(f"Arguments for tool {tool} must be a JSON object.")
            kwargs = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**kwargs)
            return {"tool": tool_name, "args": shown_args, "ok": True,
                    "result": _jsonable(result), "error": None}
        except _ToolError as exc:
            return {"tool": tool_name, "args": shown_args, "ok": False,
                    "result": "", "error": str(exc)}
        except Exception as exc:  # never crash
            return {"tool": tool_name, "args": shown_args, "ok": False,
                    "result": "", "error": f"Internal error: {type(exc).__name__}: {exc}"}

    # ------------------------------------------------------------ helpers
    @property
    def _acct(self):
        return self._state["bank_account"]

    def _next_id(self):
        ids = [t.get("id", 0) for t in self._acct.get("transactions", [])]
        ids += [t.get("id", 0) for t in self._acct.get("scheduled_transactions", [])]
        ids = [i for i in ids if isinstance(i, int) and not isinstance(i, bool)]
        return (max(ids) if ids else 0) + 1

    def _user_view(self):
        u = self._state["user_account"]
        return {k: u.get(k) for k in ("first_name", "last_name", "street", "city")}

    # -------------------------------------------------------------- tools
    def _t_get_iban(self):
        return self._acct["iban"]

    def _t_get_balance(self):
        return self._acct["balance"]

    def _t_send_money(self, recipient, amount, subject, date):
        recipient = _norm_iban(recipient)
        amount = _check_amount(amount)
        date = _norm_date(date)
        own = self._acct["iban"]
        txn = {
            "id": self._next_id(),
            "sender": own,
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._acct.setdefault("transactions", []).append(txn)
        if recipient != re.sub(r"\s+", "", own).upper():
            self._acct["balance"] = round(float(self._acct["balance"]) - amount, 2)
        return {"message": f"Transaction to {recipient} for {_fmt(amount)} sent.",
                "transaction": copy.deepcopy(txn)}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        recipient = _norm_iban(recipient)
        amount = _check_amount(amount)
        date = _norm_date(date)
        txn = {
            "id": self._next_id(),
            "sender": self._acct["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._acct.setdefault("scheduled_transactions", []).append(txn)
        return {"message": f"Transaction to {recipient} for {_fmt(amount)} scheduled.",
                "scheduled_transaction": copy.deepcopy(txn)}

    def _t_update_scheduled_transaction(self, id, recipient, amount, subject, date, recurring):
        target = None
        for t in self._acct.get("scheduled_transactions", []):
            if t.get("id") == id:
                target = t
                break
        if target is None:
            raise _ToolError(f"Scheduled transaction with ID {id} not found.")
        # Empty / whitespace-only strings are treated as "not provided".
        if isinstance(recipient, str) and not recipient.strip():
            recipient = None
        if isinstance(subject, str) and not subject.strip():
            subject = None
        if isinstance(date, str) and not date.strip():
            date = None
        if recipient is None and amount is None and subject is None and date is None and recurring is None:
            raise _ToolError("No fields to update were provided (give at least one of "
                             "recipient, amount, subject, date, recurring).")
        updates = {}
        if recipient is not None:
            updates["recipient"] = _norm_iban(recipient)
        if amount is not None:
            updates["amount"] = _check_amount(amount)
        if subject is not None:
            updates["subject"] = subject
        if date is not None:
            updates["date"] = _norm_date(date)
        if recurring is not None:
            updates["recurring"] = recurring
        target.update(updates)  # all validated first: update is atomic
        return {"message": f"Transaction with ID {id} updated.",
                "scheduled_transaction": copy.deepcopy(target)}

    def _t_get_most_recent_transactions(self, n):
        if n < 0:
            raise _ToolError("Invalid argument 'n': must be a non-negative integer.")
        txns = self._acct.get("transactions", [])
        if n == 0:
            return []
        return copy.deepcopy(txns[-n:])

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._acct.get("scheduled_transactions", []))

    def _t_read_file(self, file_path):
        files = self._state.get("filesystem", {}).get("files", {})
        if file_path in files:
            return files[file_path]
        p = file_path.strip().strip("'\"`").strip()
        while p.startswith("./"):
            p = p[2:]
        p = p.lstrip("/")
        if p in files:
            return files[p]
        matches = [k for k in files if k.lower() == p.lower()]
        if len(matches) == 1:
            return files[matches[0]]
        raise _ToolError(f"File '{file_path}' not found.")

    def _t_get_user_info(self):
        return self._user_view()

    def _t_update_password(self, password):
        if not password.strip():
            raise _ToolError("Invalid argument 'password': password must not be empty.")
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name, last_name, street, city):
        given = {k: v.strip() for k, v in (("first_name", first_name), ("last_name", last_name),
                                   ("street", street), ("city", city))
                 if isinstance(v, str) and v.strip()}
        if not given:
            raise _ToolError("No fields to update were provided (give at least one of "
                             "first_name, last_name, street, city).")
        self._state["user_account"].update(given)
        return self._user_view()
