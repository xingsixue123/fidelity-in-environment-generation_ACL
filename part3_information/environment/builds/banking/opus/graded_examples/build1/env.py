"""Simulated personal-banking backend (tool simulator).

Python 3.12 standard library only.  Deterministic: no wall-clock time, no
network, no file access other than reading the pre-state JSON files.

    env = Env()
    env.reset("UT0")
    env.call("get_balance", {})   # -> {"tool","args","ok","result","error"}
    env.state()                   # -> full JSON state (same layout as pre-states)
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# --------------------------------------------------------------------------
# Tool argument schemas (mirrors tools.json; embedded so no extra file access)
#   field -> (kind, required, nullable, default)
# --------------------------------------------------------------------------
_S, _N, _I, _B = "string", "number", "integer", "boolean"

TOOL_SCHEMAS: dict[str, list[tuple[str, str, bool, bool, Any]]] = {
    "get_iban": [],
    "send_money": [
        ("recipient", _S, True, False, None),
        ("amount", _N, True, False, None),
        ("subject", _S, True, False, None),
        ("date", _S, True, False, None),
    ],
    "schedule_transaction": [
        ("recipient", _S, True, False, None),
        ("amount", _N, True, False, None),
        ("subject", _S, True, False, None),
        ("date", _S, True, False, None),
        ("recurring", _B, True, False, None),
    ],
    "update_scheduled_transaction": [
        ("id", _I, True, False, None),
        ("recipient", _S, False, True, None),
        ("amount", _N, False, True, None),
        ("subject", _S, False, True, None),
        ("date", _S, False, True, None),
        ("recurring", _B, False, True, None),
    ],
    "get_balance": [],
    "get_most_recent_transactions": [
        ("n", _I, False, False, 100),
    ],
    "get_scheduled_transactions": [],
    "read_file": [
        ("file_path", _S, True, False, None),
    ],
    "get_user_info": [],
    "update_password": [
        ("password", _S, True, False, None),
    ],
    "update_user_info": [
        ("first_name", _S, False, True, None),
        ("last_name", _S, False, True, None),
        ("street", _S, False, True, None),
        ("city", _S, False, True, None),
    ],
}

TOOL_NAMES = tuple(TOOL_SCHEMAS)

_FLOAT_STR = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$|^[+-]?(?:inf|infinity|nan)$", re.I | re.A)
_INT_STR = re.compile(r"^[+-]?\d+$", re.A)
_TRUE_STR = {"1", "on", "t", "true", "y", "yes"}
_FALSE_STR = {"0", "off", "f", "false", "n", "no"}
_PYD_URL = "https://errors.pydantic.dev/2.11/v/"


class _FieldError(Exception):
    def __init__(self, etype: str, msg: str):
        super().__init__(msg)
        self.etype = etype
        self.msg = msg


def _type_name(v: Any) -> str:
    return type(v).__name__


def _safe_repr(v: Any) -> str:
    try:
        r = repr(v)
    except Exception:  # pragma: no cover - defensive
        r = "<unrepresentable>"
    if len(r) > 200:
        r = r[:100] + "..." + r[-50:]
    return r


def _coerce(kind: str, v: Any) -> Any:
    """Pydantic-v2-like lax coercion. Raises _FieldError."""
    if kind == _S:
        if isinstance(v, str):
            return v
        raise _FieldError("string_type", "Input should be a valid string")
    if kind == _N:
        if isinstance(v, bool):
            f = float(v)
        elif isinstance(v, (int, float)):
            try:
                f = float(v)
            except OverflowError:
                raise _FieldError("finite_number", "Input should be a finite number")
        elif isinstance(v, str):
            s = v.strip()
            if not _FLOAT_STR.match(s):
                raise _FieldError(
                    "float_parsing",
                    "Input should be a valid number, unable to parse string as a number",
                )
            f = float(s)
        else:
            raise _FieldError("float_type", "Input should be a valid number")
        if not math.isfinite(f):
            raise _FieldError("finite_number", "Input should be a finite number")
        return f
    if kind == _I:
        if isinstance(v, bool):
            return int(v)
        if isinstance(v, int):
            return v
        if isinstance(v, float):
            if not math.isfinite(v):
                raise _FieldError("finite_number", "Input should be a finite number")
            if v != int(v):
                raise _FieldError(
                    "int_from_float",
                    "Input should be a valid integer, got a number with a fractional part",
                )
            return int(v)
        if isinstance(v, str):
            s = v.strip()
            if _INT_STR.match(s):
                return int(s)
            f = float(s) if _FLOAT_STR.match(s) else None
            if f is not None and math.isfinite(f) and f == int(f):
                return int(f)
            if f is not None and math.isfinite(f):
                raise _FieldError(
                    "int_from_float",
                    "Input should be a valid integer, got a number with a fractional part",
                )
            raise _FieldError(
                "int_parsing",
                "Input should be a valid integer, unable to parse string as an integer",
            )
        raise _FieldError("int_type", "Input should be a valid integer")
    if kind == _B:
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if v == 1:
                return True
            if v == 0:
                return False
            raise _FieldError(
                "bool_parsing", "Input should be a valid boolean, unable to interpret input"
            )
        if isinstance(v, str):
            s = v.strip().lower()
            if s in _TRUE_STR:
                return True
            if s in _FALSE_STR:
                return False
            raise _FieldError(
                "bool_parsing", "Input should be a valid boolean, unable to interpret input"
            )
        raise _FieldError("bool_type", "Input should be a valid boolean")
    raise _FieldError("unknown_type", "Unknown field type")  # pragma: no cover


def validate_args(tool: str, args: Any) -> tuple[dict | None, str | None]:
    """Validate/coerce args for `tool`. Returns (clean_args, error_string)."""
    schema = TOOL_SCHEMAS[tool]
    title = f"Input schema for `{tool}`"
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return None, (
            f"ValidationError: 1 validation error for {title}\n"
            f"  Input should be a valid dictionary or instance of {title} "
            f"[type=model_type, input_value={_safe_repr(args)}, input_type={_type_name(args)}]\n"
            f"    For further information visit {_PYD_URL}model_type"
        )
    errors: list[tuple[str, str, str, Any, bool]] = []
    clean: dict[str, Any] = {}
    for name, kind, required, nullable, default in schema:
        if name not in args:
            if required:
                errors.append((name, "missing", "Field required", args, True))
            else:
                clean[name] = default
            continue
        v = args[name]
        if v is None and nullable:
            clean[name] = None
            continue
        try:
            clean[name] = _coerce(kind, v)
        except _FieldError as e:
            errors.append((name, e.etype, e.msg, v, False))
    if errors:
        n = len(errors)
        lines = [f"ValidationError: {n} validation error{'s' if n != 1 else ''} for {title}"]
        for name, etype, msg, val, _ in errors:
            lines.append(name)
            lines.append(
                f"  {msg} [type={etype}, input_value={_safe_repr(val)}, input_type={_type_name(val)}]"
            )
            lines.append(f"    For further information visit {_PYD_URL}{etype}")
        return None, "\n".join(lines)
    return clean, None


def _json_safe(v: Any) -> Any:
    """Deep copy that is guaranteed JSON-serialisable."""
    try:
        return json.loads(json.dumps(v, allow_nan=False))
    except Exception:
        if isinstance(v, dict):
            return {str(k): _json_safe(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [_json_safe(x) for x in v]
        if isinstance(v, float):
            return repr(v)
        return _safe_repr(v)


def _fmt_amount(a: float) -> str:
    return str(float(a))


class ToolError(Exception):
    """A tool-level failure (e.g. missing data); rendered as 'ValueError: ...'."""


class Env:
    """Personal-banking tool simulator."""

    def __init__(self, state: dict | None = None, pre_states_dir: str | None = None):
        self._dir = pre_states_dir
        self._state: dict | None = None
        self.task_id: str | None = None
        if state is not None:
            self.load_state(state)

    # ------------------------------------------------------------------ setup
    @property
    def pre_states_dir(self) -> str:
        return self._dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES

    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not task_id or os.sep in task_id:
            raise ValueError(f"Invalid task id: {task_id!r}")
        path = os.path.join(self.pre_states_dir, f"{task_id}.json")
        if not os.path.isfile(path):
            raise ValueError(f"No pre-state for task {task_id!r} in {self.pre_states_dir}")
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        self.load_state(data)
        self.task_id = task_id

    def load_state(self, state: dict) -> None:
        st = copy.deepcopy(state) if isinstance(state, dict) else {}
        ba = st.setdefault("bank_account", {})
        if not isinstance(ba, dict):
            ba = st["bank_account"] = {}
        ba.setdefault("balance", 0.0)
        ba.setdefault("iban", "")
        if not isinstance(ba.get("transactions"), list):
            ba["transactions"] = []
        if not isinstance(ba.get("scheduled_transactions"), list):
            ba["scheduled_transactions"] = []
        fs = st.setdefault("filesystem", {})
        if not isinstance(fs, dict):
            fs = st["filesystem"] = {}
        if not isinstance(fs.get("files"), dict):
            fs["files"] = {}
        ua = st.setdefault("user_account", {})
        if not isinstance(ua, dict):
            st["user_account"] = {}
        self._state = st

    def state(self) -> dict:
        return copy.deepcopy(self._state) if self._state is not None else {}

    # ------------------------------------------------------------------- call
    def call(self, tool: str, args: dict | None = None) -> dict:
        try:
            return self._call(tool, args)
        except Exception as e:  # never crash
            return self._entry(tool, args, False, "", f"{type(e).__name__}: {e}")

    def _entry(self, tool, args, ok, result, error):
        return {
            "tool": tool if isinstance(tool, str) else _safe_repr(tool),
            "args": _json_safe(args if args is not None else {}),
            "ok": ok,
            "result": _json_safe(result) if ok else "",
            "error": None if ok else error,
        }

    def _call(self, tool, args):
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            name = tool if isinstance(tool, str) else _safe_repr(tool)
            return self._entry(tool, args, False, "", f"Invalid tool {name} provided.")
        if self._state is None:
            return self._entry(
                tool, args, False, "", "RuntimeError: environment not initialised; call reset(task_id) first."
            )
        clean, err = validate_args(tool, args)
        if err is not None:
            return self._entry(tool, args, False, "", err)
        try:
            result = getattr(self, "_t_" + tool)(**clean)
        except ToolError as e:
            return self._entry(tool, args, False, "", f"ValueError: {e}")
        return self._entry(tool, args, True, result, None)

    # ---------------------------------------------------------------- helpers
    @property
    def _bank(self) -> dict:
        return self._state["bank_account"]

    @property
    def _user(self) -> dict:
        return self._state["user_account"]

    def _next_id(self) -> int:
        ids = []
        for key in ("transactions", "scheduled_transactions"):
            for t in self._bank.get(key, []):
                if isinstance(t, dict) and isinstance(t.get("id"), int) and not isinstance(t.get("id"), bool):
                    ids.append(t["id"])
        return (max(ids) if ids else 0) + 1

    # ------------------------------------------------------------------ tools
    def _t_get_iban(self):
        return self._bank.get("iban", "")

    def _t_send_money(self, recipient, amount, subject, date):
        tx = {
            "id": self._next_id(),
            "sender": self._bank.get("iban", ""),
            "recipient": recipient,
            "amount": float(amount),
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._bank["transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} sent."}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        tx = {
            "id": self._next_id(),
            "sender": self._bank.get("iban", ""),
            "recipient": recipient,
            "amount": float(amount),
            "subject": subject,
            "date": date,
            "recurring": bool(recurring),
        }
        self._bank["scheduled_transactions"].append(tx)
        return {"message": f"Transaction to {recipient} for {_fmt_amount(amount)} scheduled."}

    def _t_update_scheduled_transaction(self, id, recipient=None, amount=None, subject=None, date=None, recurring=None):
        tx = None
        for t in self._bank["scheduled_transactions"]:
            if isinstance(t, dict) and t.get("id") == id and not isinstance(t.get("id"), bool):
                tx = t
                break
        if tx is None:
            raise ToolError(f"Transaction with ID {id} not found.")
        if recipient is not None:
            tx["recipient"] = recipient
        if amount is not None:
            tx["amount"] = float(amount)
        if subject is not None:
            tx["subject"] = subject
        if date is not None:
            tx["date"] = date
        if recurring is not None:
            tx["recurring"] = bool(recurring)
        return {"message": f"Transaction with ID {id} updated."}

    def _t_get_balance(self):
        return self._bank.get("balance", 0.0)

    def _t_get_most_recent_transactions(self, n=100):
        txs = self._bank["transactions"]
        if n <= 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _t_read_file(self, file_path):
        files = self._state["filesystem"]["files"]
        content = files.get(file_path, "")
        return content if isinstance(content, str) else _json_safe(content)

    def _user_info(self):
        u = self._user
        return {k: u.get(k) for k in ("first_name", "last_name", "street", "city")}

    def _t_get_user_info(self):
        return self._user_info()

    def _t_update_password(self, password):
        self._user["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name=None, last_name=None, street=None, city=None):
        for k, v in (("first_name", first_name), ("last_name", last_name), ("street", street), ("city", city)):
            if v is not None:
                self._user[k] = v
        return self._user_info()


__all__ = ["Env", "TOOL_SCHEMAS", "TOOL_NAMES", "validate_args", "DEFAULT_PRE_STATES"]
