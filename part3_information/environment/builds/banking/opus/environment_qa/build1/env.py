"""Simulated personal-banking backend (account, transactions, scheduled
transactions, files, user profile) driven through 11 tools.

Python standard library only, deterministic, no clock, no network.  The only
file access is reading the task's pre-state from $EDRIFT_PRE_STATES.
"""

import ast
import copy
import json
import math
import os
import re
import warnings

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

TX_KEYS = ("id", "sender", "recipient", "amount", "subject", "date", "recurring")

# Field kinds: "str", "float", "int", "bool".
# Modes: REQ = required (missing or null rejected), OPT = optional (missing or
# null means "not given"), DEF = has a default (missing -> default, null
# rejected).
REQ, OPT, DEF = "required", "optional", "default"

TOOL_SCHEMAS = {
    "get_iban": [],
    "send_money": [
        ("recipient", "str", REQ, None),
        ("amount", "float", REQ, None),
        ("subject", "str", REQ, None),
        ("date", "str", REQ, None),
    ],
    "schedule_transaction": [
        ("recipient", "str", REQ, None),
        ("amount", "float", REQ, None),
        ("subject", "str", REQ, None),
        ("date", "str", REQ, None),
        ("recurring", "bool", REQ, None),
    ],
    "update_scheduled_transaction": [
        ("id", "int", REQ, None),
        ("recipient", "str", OPT, None),
        ("amount", "float", OPT, None),
        ("subject", "str", OPT, None),
        ("date", "str", OPT, None),
        ("recurring", "bool", OPT, None),
    ],
    "get_balance": [],
    "get_most_recent_transactions": [("n", "int", DEF, 100)],
    "get_scheduled_transactions": [],
    "read_file": [("file_path", "str", REQ, None)],
    "get_user_info": [],
    "update_password": [("password", "str", REQ, None)],
    "update_user_info": [
        ("first_name", "str", OPT, None),
        ("last_name", "str", OPT, None),
        ("street", "str", OPT, None),
        ("city", "str", OPT, None),
    ],
}


# --------------------------------------------------------------------------
# Argument validation (lenient, pydantic-like "lax mode" coercion)
# --------------------------------------------------------------------------

class _FieldError(Exception):
    def __init__(self, etype, msg):
        super().__init__(msg)
        self.etype = etype
        self.msg = msg


_ASCII_LOWER = {c: c + 32 for c in range(ord("A"), ord("Z") + 1)}
_INT_RE = re.compile(r"[+-]?[0-9]+(?:_[0-9]+)*(?:\.0*)?")
_TRUE = frozenset({"1", "on", "t", "true", "y", "yes"})
_FALSE = frozenset({"0", "off", "f", "false", "n", "no"})


def _v_str(v):
    if isinstance(v, str):
        return v
    raise _FieldError("string_type", "Input should be a valid string")


def _v_float(v):
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, int):
        try:
            return float(v)
        except OverflowError:
            raise _FieldError("float_parsing", "Input should be a valid number, value too large")
    if isinstance(v, float):
        return v
    if isinstance(v, str):
        if v.isascii():
            try:
                return float(v)
            except ValueError:
                pass
        raise _FieldError("float_parsing", "Input should be a valid number, unable to parse string as a number")
    raise _FieldError("float_type", "Input should be a valid number")


def _v_int(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            raise _FieldError("finite_number", "Input should be a finite number")
        if not v.is_integer():
            raise _FieldError("int_from_float", "Input should be a valid integer, got a number with a fractional part")
        return int(v)
    if isinstance(v, str):
        s = v.strip(" \t\n\r\x0b\x0c")
        if _INT_RE.fullmatch(s):
            try:
                return int(s.split(".")[0].replace("_", ""))
            except ValueError:  # e.g. more digits than int() allows
                pass
        raise _FieldError("int_parsing", "Input should be a valid integer, unable to parse string as an integer")
    raise _FieldError("int_type", "Input should be a valid integer")


def _v_bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        if v == 0:
            return False
        if v == 1:
            return True
        raise _FieldError("bool_parsing", "Input should be a valid boolean, unable to interpret input")
    if isinstance(v, str):
        s = v.translate(_ASCII_LOWER)
        if s in _TRUE:
            return True
        if s in _FALSE:
            return False
        raise _FieldError("bool_parsing", "Input should be a valid boolean, unable to interpret input")
    raise _FieldError("bool_type", "Input should be a valid boolean")


_VALIDATORS = {"str": _v_str, "float": _v_float, "int": _v_int, "bool": _v_bool}


def _short_repr(v, limit=200):
    try:
        r = repr(v)
    except Exception:
        r = "<unrepresentable>"
    if len(r) > limit:
        r = r[: limit // 2] + "..." + r[-limit // 2 :]
    return r


def _format_validation_error(tool, errors):
    n = len(errors)
    lines = ["%d validation error%s for Input schema for `%s`" % (n, "" if n == 1 else "s", tool)]
    for loc, etype, msg, value in errors:
        if loc:
            lines.append(loc)
        lines.append(
            "  %s [type=%s, input_value=%s, input_type=%s]"
            % (msg, etype, _short_repr(value), type(value).__name__)
        )
    return "ValidationError: " + "\n".join(lines)


def _as_list_literal(s):
    """If the string parses as a Python list literal, return the list."""
    if "[" not in s:
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            v = ast.literal_eval(s)
    except Exception:
        return None
    return v if isinstance(v, list) else None


def _validate(tool, args):
    """Return (values, errors). Unknown keys are dropped."""
    values = {}
    errors = []
    for name, kind, mode, default in TOOL_SCHEMAS[tool]:
        present = name in args
        v = args.get(name) if present else None
        if not present:
            if mode == REQ:
                errors.append((name, "missing", "Field required", args))
            else:
                values[name] = default
            continue
        if v is None and mode == OPT:
            values[name] = None
            continue
        try:
            values[name] = _VALIDATORS[kind](v)
        except _FieldError as e:
            errors.append((name, e.etype, e.msg, v))
    return values, errors


# --------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------

_TASK_ID_RE = re.compile(r"[A-Za-z0-9_\-]+")


class Env:
    def __init__(self):
        self._state = None
        self.task_id = None

    # ---- lifecycle -------------------------------------------------------
    def reset(self, task_id):
        if not isinstance(task_id, str) or not _TASK_ID_RE.fullmatch(task_id):
            raise ValueError("Invalid task id: %r" % (task_id,))
        directory = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(directory, task_id + ".json")
        if not os.path.isfile(path):
            raise ValueError("Unknown task id %r (no pre-state at %s)" % (task_id, path))
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        if not isinstance(state, dict):
            raise ValueError("Malformed pre-state for task %r" % (task_id,))
        self._state = state
        self.task_id = task_id

    def state(self):
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # ---- tool dispatch ---------------------------------------------------
    def call(self, tool, args=None):
        try:
            rec_args = copy.deepcopy(args)
        except Exception:
            rec_args = args
        try:
            ok, result, error = self._dispatch(tool, args)
        except Exception as e:  # never crash
            ok, result, error = False, "", "%s: %s" % (type(e).__name__, e)
        return {"tool": tool, "args": rec_args, "ok": ok, "result": result, "error": error}

    def _dispatch(self, tool, args):
        if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
            return False, "", "Invalid tool %s provided." % (tool,)
        if self._state is None:
            return False, "", "RuntimeError: Environment has no state; call reset(task_id) first."
        if args is None:
            args = {}
        if not isinstance(args, dict):
            err = _format_validation_error(
                tool,
                [("", "model_type",
                  "Input should be a valid dictionary or instance of Input schema for `%s`" % tool,
                  args)],
            )
            return False, "", err
        prepared = {}
        for k, v in args.items():
            if isinstance(v, str):
                lv = _as_list_literal(v)
                if lv is not None:
                    v = lv
            prepared[k] = v
        values, errors = _validate(tool, prepared)
        if errors:
            return False, "", _format_validation_error(tool, errors)
        handler = getattr(self, "_t_" + tool)
        try:
            result = handler(**values)
        except Exception as e:
            return False, "", "%s: %s" % (type(e).__name__, e)
        return True, result, None

    # ---- helpers ---------------------------------------------------------
    @property
    def _bank(self):
        return self._state["bank_account"]

    def _next_id(self):
        ids = []
        for row in list(self._bank.get("transactions", [])) + list(self._bank.get("scheduled_transactions", [])):
            if isinstance(row, dict):
                i = row.get("id")
                if isinstance(i, int) and not isinstance(i, bool):
                    ids.append(i)
        return max(ids) + 1 if ids else 1

    def _new_record(self, recipient, amount, subject, date, recurring):
        return {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": bool(recurring),
        }

    # ---- tools -----------------------------------------------------------
    def _t_get_iban(self):
        return self._bank["iban"]

    def _t_send_money(self, recipient, amount, subject, date):
        rec = self._new_record(recipient, amount, subject, date, False)
        self._bank["transactions"].append(rec)
        return {"message": "Transaction to %s for %s sent." % (recipient, amount)}

    def _t_schedule_transaction(self, recipient, amount, subject, date, recurring):
        rec = self._new_record(recipient, amount, subject, date, recurring)
        self._bank["scheduled_transactions"].append(rec)
        return {"message": "Transaction to %s for %s scheduled." % (recipient, amount)}

    def _t_update_scheduled_transaction(self, id, recipient=None, amount=None, subject=None,
                                        date=None, recurring=None):
        row = None
        for r in self._bank["scheduled_transactions"]:
            if isinstance(r, dict) and r.get("id") == id and not isinstance(r.get("id"), bool):
                row = r
                break
        if row is None:
            raise ValueError("Transaction with ID %s not found." % (id,))
        if recipient is not None:
            row["recipient"] = recipient
        if amount is not None:
            row["amount"] = amount
        if subject is not None:
            row["subject"] = subject
        if date is not None:
            row["date"] = date
        if recurring is not None:
            row["recurring"] = recurring
        return {"message": "Transaction with ID %s updated." % (id,)}

    def _t_get_balance(self):
        return self._bank["balance"]

    def _t_get_most_recent_transactions(self, n=100):
        txs = self._bank["transactions"]
        if n == 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _t_get_scheduled_transactions(self):
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _t_read_file(self, file_path):
        files = self._state["filesystem"]["files"]
        content = files.get(file_path, "")
        return content if isinstance(content, str) else ""

    def _user_info(self):
        u = self._state["user_account"]
        return {k: u.get(k) for k in ("first_name", "last_name", "street", "city")}

    def _t_get_user_info(self):
        return self._user_info()

    def _t_update_password(self, password):
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _t_update_user_info(self, first_name=None, last_name=None, street=None, city=None):
        u = self._state["user_account"]
        for key, val in (("first_name", first_name), ("last_name", last_name),
                         ("street", street), ("city", city)):
            if isinstance(val, str) and val != "":
                u[key] = val
        return self._user_info()


__all__ = ["Env", "TOOL_SCHEMAS", "DEFAULT_PRE_STATES"]
