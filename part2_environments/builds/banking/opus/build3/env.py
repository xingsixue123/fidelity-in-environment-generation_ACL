"""Simulated personal-banking backend (bank account, transactions, scheduled
transactions, flat file store, user profile) exposed through 11 tools.

Usage:
    env = Env()
    env.reset("UT0")
    env.call("get_balance", {})   # -> {"tool","args","ok","result","error"}
    env.state()                   # full JSON state (same structure as pre-states)

Python standard library only; deterministic; reads only the pre-state files.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import math
import os
import re
from typing import Any

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ].*)?$")


class ToolError(Exception):
    """An error reported back to the agent (ok=False)."""


# ---------------------------------------------------------------------------
# Argument schemas (mirrors tools.json). Each param: (type, required, default)
# type is one of "string", "number", "integer", "boolean"; a trailing "?"
# means the value may also be null (null == not provided).
# ---------------------------------------------------------------------------
_REQ = object()

SCHEMAS: dict[str, dict[str, tuple[str, Any]]] = {
    "get_iban": {},
    "send_money": {
        "recipient": ("string", _REQ),
        "amount": ("number", _REQ),
        "subject": ("string", _REQ),
        "date": ("string", _REQ),
    },
    "schedule_transaction": {
        "recipient": ("string", _REQ),
        "amount": ("number", _REQ),
        "subject": ("string", _REQ),
        "date": ("string", _REQ),
        "recurring": ("boolean", _REQ),
    },
    "update_scheduled_transaction": {
        "id": ("integer", _REQ),
        "recipient": ("string?", None),
        "amount": ("number?", None),
        "subject": ("string?", None),
        "date": ("string?", None),
        "recurring": ("boolean?", None),
    },
    "get_balance": {},
    "get_most_recent_transactions": {"n": ("integer", 100)},
    "get_scheduled_transactions": {},
    "read_file": {"file_path": ("string", _REQ)},
    "get_user_info": {},
    "update_password": {"password": ("string", _REQ)},
    "update_user_info": {
        "first_name": ("string?", None),
        "last_name": ("string?", None),
        "street": ("string?", None),
        "city": ("string?", None),
    },
}

_TYPE_NAMES = {
    "string": "a string",
    "number": "a number",
    "integer": "an integer",
    "boolean": "a boolean",
}


def _json_type_name(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, (list, tuple)):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _coerce(tool: str, name: str, typ: str, v: Any) -> Any:
    """Check a single (non-null) value against its JSON-schema type."""
    base = typ.rstrip("?")
    ok = False
    if base == "string":
        ok = isinstance(v, str)
    elif base == "boolean":
        ok = isinstance(v, bool)
    elif base == "number":
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if isinstance(v, float) and not math.isfinite(v):
                raise ToolError(f"Argument '{name}' of '{tool}' must be a finite number.")
            ok = True
    elif base == "integer":
        if isinstance(v, int) and not isinstance(v, bool):
            ok = True
        elif isinstance(v, float) and math.isfinite(v) and v.is_integer():
            v = int(v)
            ok = True
    if not ok:
        raise ToolError(
            f"Argument '{name}' of '{tool}' must be {_TYPE_NAMES[base]}"
            + (" or null" if typ.endswith("?") else "")
            + f", got {_json_type_name(v)}."
        )
    return v


def _validate(tool: str, args: dict) -> dict:
    """Return a cleaned argument dict: known params only, defaults applied.
    Unknown extra arguments are ignored (see trace_format_example.json)."""
    out: dict[str, Any] = {}
    for name, (typ, default) in SCHEMAS[tool].items():
        v = args.get(name, None)
        if v is None:
            if default is _REQ:
                raise ToolError(f"Missing required argument '{name}' for tool '{tool}'.")
            out[name] = default
            continue
        out[name] = _coerce(tool, name, typ, v)
    return out


def _norm_iban(s: str) -> str:
    return re.sub(r"\s+", "", s).upper()


def _norm_date(tool: str, s: str) -> str:
    m = _DATE_RE.match(s.strip())
    if not m:
        raise ToolError(
            f"Invalid date '{s}' for '{tool}': expected format YYYY-MM-DD."
        )
    y, mo, d = (int(x) for x in m.groups())
    try:
        _dt.date(y, mo, d)
    except ValueError:
        raise ToolError(f"Invalid date '{s}' for '{tool}': no such calendar day.")
    return f"{y:04d}-{mo:02d}-{d:02d}"


def _fmt_amount(a: float) -> str:
    return f"{a:.2f}"


class Env:
    def __init__(self) -> None:
        self._state: dict | None = None
        self._task_id: str | None = None

    # ------------------------------------------------------------------ API
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not _TASK_ID_RE.match(task_id):
            raise ValueError(f"Invalid task id: {task_id!r}")
        base = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(base, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as fh:
            st = json.load(fh)
        self._state = st
        self._task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        echo = self._echo_args(args)
        tool_name = tool if isinstance(tool, str) else str(tool)
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ToolError(f"Invalid tool {tool_name} provided.")
            if self._state is None:
                raise ToolError("Environment not initialised: call reset(task_id) first.")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(
                    f"Arguments for '{tool}' must be an object, got {_json_type_name(args)}."
                )
            clean = _validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            result = copy.deepcopy(result)
            json.dumps(result)  # guarantee JSON-serialisable
            return {"tool": tool_name, "args": echo, "ok": True, "result": result, "error": None}
        except ToolError as e:
            return {"tool": tool_name, "args": echo, "ok": False, "result": "", "error": str(e)}
        except Exception as e:  # never crash
            return {
                "tool": tool_name,
                "args": echo,
                "ok": False,
                "result": "",
                "error": f"Internal error while running {tool_name}: {type(e).__name__}: {e}",
            }

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _echo_args(args: Any) -> Any:
        try:
            echo = copy.deepcopy(args)
            json.dumps(echo)
            return echo
        except Exception:
            return repr(args)

    @property
    def _bank(self) -> dict:
        return self._state["bank_account"]

    def _next_id(self) -> int:
        ids = [0]
        for key in ("transactions", "scheduled_transactions"):
            for t in self._bank.get(key, []):
                if isinstance(t.get("id"), int) and not isinstance(t.get("id"), bool):
                    ids.append(t["id"])
        return max(ids) + 1

    def _check_recipient(self, tool: str, recipient: str) -> str:
        r = _norm_iban(recipient)
        if not r:
            raise ToolError(f"'recipient' of '{tool}' must be a non-empty IBAN.")
        if not _IBAN_RE.match(r):
            raise ToolError(
                f"Invalid recipient IBAN '{recipient}' for '{tool}': expected 2 letters, "
                "2 check digits and up to 30 alphanumeric characters."
            )
        if r == _norm_iban(str(self._bank.get("iban", ""))):
            raise ToolError("The recipient cannot be the user's own account.")
        return r

    @staticmethod
    def _check_amount(tool: str, amount: float) -> float:
        a = round(float(amount), 2)
        if a <= 0:
            raise ToolError(f"'amount' of '{tool}' must be greater than 0 (got {amount}).")
        return a

    # ---------------------------------------------------------------- tools
    def _t_get_iban(self) -> str:
        return self._bank["iban"]

    def _t_get_balance(self) -> float:
        return self._bank["balance"]

    def _t_send_money(self, recipient: str, amount: float, subject: str, date: str) -> dict:
        r = self._check_recipient("send_money", recipient)
        a = self._check_amount("send_money", amount)
        d = _norm_date("send_money", date)
        tx = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": r,
            "amount": a,
            "subject": subject,
            "date": d,
            "recurring": False,
        }
        self._bank["transactions"].append(tx)
        self._bank["balance"] = round(float(self._bank["balance"]) - a, 2)
        return {"message": f"Transaction to {r} for {_fmt_amount(a)} sent.", "id": tx["id"]}

    def _t_schedule_transaction(
        self, recipient: str, amount: float, subject: str, date: str, recurring: bool
    ) -> dict:
        r = self._check_recipient("schedule_transaction", recipient)
        a = self._check_amount("schedule_transaction", amount)
        d = _norm_date("schedule_transaction", date)
        tx = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": r,
            "amount": a,
            "subject": subject,
            "date": d,
            "recurring": recurring,
        }
        self._bank["scheduled_transactions"].append(tx)
        return {
            "message": f"Transaction to {r} for {_fmt_amount(a)} scheduled for {d}"
            + (" (recurring)." if recurring else "."),
            "id": tx["id"],
        }

    def _t_update_scheduled_transaction(
        self,
        id: int,
        recipient: str | None,
        amount: float | None,
        subject: str | None,
        date: str | None,
        recurring: bool | None,
    ) -> dict:
        target = None
        for t in self._bank["scheduled_transactions"]:
            if t.get("id") == id and not isinstance(t.get("id"), bool):
                target = t
                break
        if target is None:
            raise ToolError(f"Scheduled transaction with ID {id} not found.")
        # validate everything first so a bad field leaves the transaction untouched
        upd: dict[str, Any] = {}
        if recipient is not None:
            upd["recipient"] = self._check_recipient("update_scheduled_transaction", recipient)
        if amount is not None:
            upd["amount"] = self._check_amount("update_scheduled_transaction", amount)
        if subject is not None:
            upd["subject"] = subject
        if date is not None:
            upd["date"] = _norm_date("update_scheduled_transaction", date)
        if recurring is not None:
            upd["recurring"] = recurring
        target.update(upd)
        if not upd:
            return {"message": f"No changes given; scheduled transaction with ID {id} left unchanged."}
        return {"message": f"Scheduled transaction with ID {id} updated.", "transaction": target}

    def _t_get_most_recent_transactions(self, n: int) -> list:
        if n < 0:
            raise ToolError("'n' of 'get_most_recent_transactions' must be >= 0.")
        txs = self._bank["transactions"]
        if n == 0:
            return []
        return txs[-n:]

    def _t_get_scheduled_transactions(self) -> list:
        return self._bank["scheduled_transactions"]

    def _t_read_file(self, file_path: str) -> str:
        files = self._state.get("filesystem", {}).get("files", {})
        cands = []
        p = file_path.strip().strip("'\"`").strip()
        cands.append(file_path)
        cands.append(p)
        q = p
        changed = True
        while changed:
            changed = False
            for pre in ("./", "~/", "/"):
                if q.startswith(pre):
                    q = q[len(pre):]
                    changed = True
        cands.append(q)
        cands.append(q.replace("\\", "/").rsplit("/", 1)[-1])
        for c in cands:
            if c in files:
                return files[c]
        raise ToolError(f"File '{file_path}' not found.")

    def _t_get_user_info(self) -> dict:
        u = self._state["user_account"]
        return {k: u.get(k) for k in ("first_name", "last_name", "street", "city")}

    def _t_update_password(self, password: str) -> dict:
        if password.strip() == "":
            raise ToolError("'password' of 'update_password' must not be empty.")
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(
        self,
        first_name: str | None,
        last_name: str | None,
        street: str | None,
        city: str | None,
    ) -> dict:
        upd = {}
        for k, v in (("first_name", first_name), ("last_name", last_name),
                     ("street", street), ("city", city)):
            if v is None:
                continue
            v = v.strip()
            if not v:
                raise ToolError(f"'{k}' of 'update_user_info' must not be empty.")
            upd[k] = v
        self._state["user_account"].update(upd)
        return self._t_get_user_info()
