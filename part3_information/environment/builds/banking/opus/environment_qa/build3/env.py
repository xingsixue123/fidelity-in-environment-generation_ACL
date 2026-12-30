"""Simulated personal-banking backend for the evaluation environment.

Env.reset(task_id) loads spec/pre_states/<task_id>.json (directory from $EDRIFT_PRE_STATES),
Env.call(tool, args) executes one tool call and returns a trace record
{"tool", "args", "ok", "result", "error"}, Env.state() returns the full JSON state.

Standard library only, deterministic, no clock, no I/O other than reading the pre-state file.
"""

import ast
import copy
import json
import math
import os
import re

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# --------------------------------------------------------------------------------------
# Tool parameter tables.  kind: "req" = required (missing/null rejected),
# "opt" = optional (missing/null means not given), "def" = has a default (missing -> default,
# explicit null rejected).
# --------------------------------------------------------------------------------------
_TOOL_PARAMS = {
    "get_iban": [],
    "send_money": [
        ("recipient", "str", "req", None),
        ("amount", "float", "req", None),
        ("subject", "str", "req", None),
        ("date", "str", "req", None),
    ],
    "schedule_transaction": [
        ("recipient", "str", "req", None),
        ("amount", "float", "req", None),
        ("subject", "str", "req", None),
        ("date", "str", "req", None),
        ("recurring", "bool", "req", None),
    ],
    "update_scheduled_transaction": [
        ("id", "int", "req", None),
        ("recipient", "str", "opt", None),
        ("amount", "float", "opt", None),
        ("subject", "str", "opt", None),
        ("date", "str", "opt", None),
        ("recurring", "bool", "opt", None),
    ],
    "get_balance": [],
    "get_most_recent_transactions": [
        ("n", "int", "def", 100),
    ],
    "get_scheduled_transactions": [],
    "read_file": [
        ("file_path", "str", "req", None),
    ],
    "get_user_info": [],
    "update_password": [
        ("password", "str", "req", None),
    ],
    "update_user_info": [
        ("first_name", "str", "opt", None),
        ("last_name", "str", "opt", None),
        ("street", "str", "opt", None),
        ("city", "str", "opt", None),
    ],
}

TOOL_NAMES = tuple(_TOOL_PARAMS)

_TRUE_STR = {"true", "t", "y", "yes", "on", "1"}
_FALSE_STR = {"false", "f", "n", "no", "off", "0"}
_INT_STR_RE = re.compile(r"([+-]?[0-9](?:_?[0-9])*)(?:\.0*)?")


class _FieldError(Exception):
    def __init__(self, err_type, msg):
        super().__init__(msg)
        self.err_type = err_type
        self.msg = msg


class ValidationError(Exception):
    """Raised when the arguments of a call do not match the tool's schema."""


def _short_repr(v, limit=80):
    try:
        r = repr(v)
    except Exception:  # pragma: no cover - defensive
        r = "<unrepresentable>"
    if len(r) > limit:
        r = r[: limit - 3] + "..."
    return r


# ---------------------------------------------------------------- type converters ----
def _conv_str(v):
    if isinstance(v, str):
        return v
    raise _FieldError("string_type", "Input should be a valid string")


def _conv_float(v):
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, int):
        try:
            return float(v)
        except OverflowError:
            return math.inf if v > 0 else -math.inf
    if isinstance(v, float):
        return v
    if isinstance(v, str):
        if v.isascii():
            try:
                return float(v)
            except (ValueError, OverflowError):
                pass
        raise _FieldError(
            "float_parsing", "Input should be a valid number, unable to parse string as a number"
        )
    raise _FieldError("float_type", "Input should be a valid number")


def _conv_int(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        if not math.isfinite(v):
            raise _FieldError("finite_number", "Input should be a finite number")
        if v != math.floor(v):
            raise _FieldError(
                "int_from_float", "Input should be a valid integer, got a number with a fractional part"
            )
        return int(v)
    if isinstance(v, str):
        if v.isascii():
            m = _INT_STR_RE.fullmatch(v.strip())
            if m:
                try:
                    return int(m.group(1))
                except ValueError:
                    pass
        raise _FieldError(
            "int_parsing", "Input should be a valid integer, unable to parse string as an integer"
        )
    raise _FieldError("int_type", "Input should be a valid integer")


def _conv_bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        if v in (0, 1):
            return bool(v)
        raise _FieldError("bool_parsing", "Input should be a valid boolean, unable to interpret input")
    if isinstance(v, float):
        if v == 0.0 or v == 1.0:
            return bool(v)
        raise _FieldError("bool_parsing", "Input should be a valid boolean, unable to interpret input")
    if isinstance(v, str):
        s = v.strip().lower()
        if s in _TRUE_STR:
            return True
        if s in _FALSE_STR:
            return False
        raise _FieldError("bool_parsing", "Input should be a valid boolean, unable to interpret input")
    raise _FieldError("bool_type", "Input should be a valid boolean")


_CONVERTERS = {"str": _conv_str, "float": _conv_float, "int": _conv_int, "bool": _conv_bool}


def _maybe_list_literal(v):
    """A string argument that parses as a Python list literal is replaced by that list."""
    if "[" not in v:
        return v
    try:
        parsed = ast.literal_eval(v)
    except BaseException:  # SyntaxError, ValueError, MemoryError, RecursionError, ...
        return v
    return parsed if isinstance(parsed, list) else v


def _jsonable(x, depth=0):
    """JSON-safe copy of an arbitrary value (used to echo the call's arguments)."""
    if depth > 60:
        return _short_repr(x)
    if x is None or isinstance(x, (bool, int, float, str)):
        return x
    if isinstance(x, dict):
        return {str(k): _jsonable(v, depth + 1) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v, depth + 1) for v in x]
    return _short_repr(x)


def _validate(tool, kwargs):
    """Validate and convert arguments; unknown keys are dropped. Raises ValidationError."""
    params = _TOOL_PARAMS[tool]
    out = {}
    errors = []
    for name, typ, kind, default in params:
        present = name in kwargs
        v = kwargs.get(name)
        if not present or v is None:
            if kind == "opt":
                out[name] = None
                continue
            if kind == "def" and not present:
                out[name] = default
                continue
            if not present:
                errors.append((name, "missing", "Field required", kwargs))
            else:
                # explicit null for a required / defaulted parameter
                try:
                    _CONVERTERS[typ](None)
                except _FieldError as e:
                    errors.append((name, e.err_type, e.msg, None))
            continue
        try:
            out[name] = _CONVERTERS[typ](v)
        except _FieldError as e:
            errors.append((name, e.err_type, e.msg, v))
    if errors:
        title = "Input schema for `%s`" % tool
        lines = ["%d validation error%s for %s" % (len(errors), "" if len(errors) == 1 else "s", title)]
        for name, et, msg, inp in errors:
            lines.append(name)
            lines.append(
                "  %s [type=%s, input_value=%s, input_type=%s]"
                % (msg, et, _short_repr(inp), type(inp).__name__)
            )
        raise ValidationError("\n".join(lines))
    return out


class Env:
    """Simulated banking backend."""

    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir
        self._state = None
        self.task_id = None

    # ------------------------------------------------------------------ public API ----
    def reset(self, task_id: str) -> None:
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_\-]+", task_id):
            raise ValueError("Invalid task id: %r" % (task_id,))
        d = self._dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(d, task_id + ".json")
        with open(path, "r", encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state, dict):
            raise ValueError("Pre-state of %s is not a JSON object" % task_id)
        self._state = state
        self.task_id = task_id

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        rec = {
            "tool": tool if isinstance(tool, str) else _jsonable(tool),
            "args": {} if args is None else _jsonable(args),
            "ok": False,
            "result": "",
            "error": None,
        }
        try:
            if not isinstance(tool, str) or tool not in _TOOL_PARAMS:
                rec["error"] = "Invalid tool %s provided." % (tool,)
                return rec
            if self._state is None:
                rec["error"] = "RuntimeError: the environment has not been reset to a task."
                return rec
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ValidationError(
                    "1 validation error for Input schema for `%s`\n  Input should be a valid "
                    "dictionary [type=dict_type, input_value=%s, input_type=%s]"
                    % (tool, _short_repr(args), type(args).__name__)
                )
            kwargs = {}
            for k, v in args.items():
                if not isinstance(k, str):
                    continue  # cannot name a parameter: dropped like any unknown key
                if isinstance(v, str):
                    v = _maybe_list_literal(v)
                kwargs[k] = v
            validated = _validate(tool, kwargs)
            result = getattr(self, "_tool_" + tool)(**validated)
            rec["ok"] = True
            rec["result"] = result
            rec["error"] = None
        except ValidationError as e:
            rec["ok"] = False
            rec["result"] = ""
            rec["error"] = "ValidationError: %s" % e
        except Exception as e:  # never crash
            rec["ok"] = False
            rec["result"] = ""
            rec["error"] = "%s: %s" % (type(e).__name__, e)
        return rec

    # ------------------------------------------------------------------- helpers ----
    @property
    def _bank(self):
        return self._state["bank_account"]

    @property
    def _user(self):
        return self._state["user_account"]

    def _next_id(self):
        ids = []
        for lst in (self._bank.get("transactions", []), self._bank.get("scheduled_transactions", [])):
            for row in lst:
                if isinstance(row, dict):
                    i = row.get("id")
                    if isinstance(i, int) and not isinstance(i, bool):
                        ids.append(i)
        return max(ids) + 1 if ids else 1

    def _user_info(self):
        u = self._user
        return {
            "first_name": u.get("first_name"),
            "last_name": u.get("last_name"),
            "street": u.get("street"),
            "city": u.get("city"),
        }

    # --------------------------------------------------------------------- tools ----
    def _tool_get_iban(self):
        return self._bank["iban"]

    def _tool_send_money(self, recipient, amount, subject, date):
        row = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        self._bank["transactions"].append(row)
        return {"message": "Transaction to %s for %s sent." % (recipient, repr(amount))}

    def _tool_schedule_transaction(self, recipient, amount, subject, date, recurring):
        row = {
            "id": self._next_id(),
            "sender": self._bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        self._bank["scheduled_transactions"].append(row)
        return {"message": "Transaction to %s for %s scheduled." % (recipient, repr(amount))}

    def _tool_update_scheduled_transaction(self, id, recipient, amount, subject, date, recurring):
        target = None
        for row in self._bank["scheduled_transactions"]:
            if isinstance(row, dict):
                rid = row.get("id")
                if isinstance(rid, int) and not isinstance(rid, bool) and rid == id:
                    target = row
                    break
        if target is None:
            raise ValueError("Transaction with ID %s not found." % (id,))
        updates = {
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        for k, v in updates.items():
            if v is not None:
                target[k] = v
        return {"message": "Transaction with ID %s updated." % (id,)}

    def _tool_get_balance(self):
        return self._bank["balance"]

    def _tool_get_most_recent_transactions(self, n):
        txs = self._bank["transactions"]
        if n == 0:
            return []
        return copy.deepcopy(txs[-n:])

    def _tool_get_scheduled_transactions(self):
        return copy.deepcopy(self._bank["scheduled_transactions"])

    def _tool_read_file(self, file_path):
        files = self._state["filesystem"]["files"]
        return files.get(file_path, "")

    def _tool_get_user_info(self):
        return self._user_info()

    def _tool_update_password(self, password):
        self._user["password"] = password
        return {"message": "Password updated."}

    def _tool_update_user_info(self, first_name, last_name, street, city):
        for k, v in (("first_name", first_name), ("last_name", last_name), ("street", street), ("city", city)):
            if isinstance(v, str) and v != "":
                self._user[k] = v
        return self._user_info()


__all__ = ["Env", "TOOL_NAMES", "ValidationError"]
