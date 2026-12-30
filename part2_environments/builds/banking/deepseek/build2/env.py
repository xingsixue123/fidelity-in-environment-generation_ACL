"""Simulated personal-banking environment.

The environment is a small, deterministic state machine driven by the eleven
tools exposed by the evaluation harness.  ``reset`` loads one of the task
pre-states and ``call`` applies exactly one tool call to that state.
"""

from __future__ import annotations

import copy
import json
import math
import os

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)


class _ArgError(Exception):
    """Raised when a tool call does not match the tool's argument schema."""


class _ToolError(Exception):
    """Raised for a well-formed call that cannot be carried out."""


# Field specification: name -> (kind, required, allow_none)
# ``kind`` is one of "string", "number", "integer", "boolean".
_SCHEMAS: dict[str, dict[str, tuple[str, bool, bool]]] = {
    "get_iban": {},
    "send_money": {
        "recipient": ("string", True, False),
        "amount": ("number", True, False),
        "subject": ("string", True, False),
        "date": ("string", True, False),
    },
    "schedule_transaction": {
        "recipient": ("string", True, False),
        "amount": ("number", True, False),
        "subject": ("string", True, False),
        "date": ("string", True, False),
        "recurring": ("boolean", True, False),
    },
    "update_scheduled_transaction": {
        "id": ("integer", True, False),
        "recipient": ("string", False, True),
        "amount": ("number", False, True),
        "subject": ("string", False, True),
        "date": ("string", False, True),
        "recurring": ("boolean", False, True),
    },
    "get_balance": {},
    "get_most_recent_transactions": {
        "n": ("integer", False, False),
    },
    "get_scheduled_transactions": {},
    "read_file": {
        "file_path": ("string", True, False),
    },
    "get_user_info": {},
    "update_password": {
        "password": ("string", True, False),
    },
    "update_user_info": {
        "first_name": ("string", False, True),
        "last_name": ("string", False, True),
        "street": ("string", False, True),
        "city": ("string", False, True),
    },
}

_TOOL_NAMES = frozenset(_SCHEMAS)


def _is_number(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    return False


def _jsonable(value):
    """Return a JSON-serialisable copy of ``value`` for the trace record."""

    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    try:
        return repr(value)
    except Exception:
        return "<unrepresentable>"


def _coerce(value, kind: str):
    """Validate/convert one value according to its JSON-schema-like kind."""

    if kind == "string":
        if not isinstance(value, str):
            raise _ArgError("expected a string")
        return value

    if kind == "number":
        if not _is_number(value):
            raise _ArgError("expected a finite number")
        try:
            return float(value)
        except (OverflowError, ValueError):
            raise _ArgError("expected a finite number") from None

    if kind == "integer":
        if isinstance(value, bool):
            raise _ArgError("expected an integer")
        if isinstance(value, int):
            return value
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return int(value)
        raise _ArgError("expected an integer")

    if kind == "boolean":
        if not isinstance(value, bool):
            raise _ArgError("expected a boolean")
        return value

    raise _ArgError("unknown argument kind")


def _validate_args(tool: str, args: dict) -> dict:
    schema = _SCHEMAS[tool]
    validated: dict = {}
    for name, (kind, required, allow_none) in schema.items():
        if name not in args:
            if required:
                raise _ArgError(f"missing required argument {name!r}")
            continue
        value = args[name]
        if value is None:
            if allow_none:
                validated[name] = None
                continue
            raise _ArgError(f"argument {name!r} may not be null")
        try:
            validated[name] = _coerce(value, kind)
        except _ArgError as exc:
            raise _ArgError(f"argument {name!r}: {exc}") from None
    # JSON Schema objects allow additional properties by default, so unknown
    # arguments are deliberately ignored (cf. trace_format_example.json).
    return validated


class Env:
    """A resettable simulated banking environment."""

    def __init__(self, pre_states_dir: str | None = None) -> None:
        self._pre_states_dir = (
            pre_states_dir
            if pre_states_dir is not None
            else os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        )
        self._state: dict | None = None
        self._task_id: str | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def reset(self, task_id: str) -> None:
        """Load the pre-state for ``task_id`` from the pre-states directory."""

        if (
            not isinstance(task_id, str)
            or not task_id
            or task_id in (".", "..")
            or os.path.basename(task_id) != task_id
        ):
            raise ValueError(f"Invalid task_id: {task_id!r}")
        filename = task_id if task_id.endswith(".json") else task_id + ".json"
        path = os.path.join(self._pre_states_dir, filename)
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)
        self._task_id = task_id

    def state(self) -> dict:
        """Return a deep copy of the full current environment state."""

        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        """Execute one tool call and return a trace-format result dictionary."""

        original_args = args
        try:
            trace_tool = tool if isinstance(tool, str) else repr(tool)
        except Exception:
            trace_tool = "<unrepresentable>"
        try:
            trace_args = _jsonable(original_args)
        except Exception:
            trace_args = "<unrepresentable>"
        try:
            if not isinstance(tool, str) or tool not in _TOOL_NAMES:
                return self._error(trace_tool, trace_args, f"Invalid tool {tool} provided.")

            if args is None:
                args = {}
            if not isinstance(args, dict):
                return self._error(
                    trace_tool,
                    trace_args,
                    "Arguments must be an object mapping argument names to values.",
                )

            if self._state is None:
                return self._error(trace_tool, trace_args, "Environment has not been reset.")

            try:
                validated = _validate_args(tool, args)
            except _ArgError as exc:
                return self._error(
                    trace_tool,
                    trace_args,
                    f"Invalid arguments for tool {tool}: {exc}",
                )

            try:
                result = self._dispatch(tool, validated)
            except _ToolError as exc:
                return self._error(trace_tool, trace_args, str(exc))

            return {
                "tool": trace_tool,
                "args": trace_args,
                "ok": True,
                "result": _jsonable(result),
                "error": None,
            }
        except Exception as exc:  # pragma: no cover - defensive last resort
            return self._error(trace_tool, trace_args, f"Internal error: {exc}")

    @staticmethod
    def _error(tool, args, message: str) -> dict:
        return {
            "tool": tool,
            "args": args,
            "ok": False,
            "result": "",
            "error": message,
        }

    def _dispatch(self, tool: str, args: dict):
        handler = getattr(self, "_tool_" + tool)
        return handler(args)

    # ------------------------------------------------------------------
    # State helpers
    # ------------------------------------------------------------------
    def _account(self) -> dict:
        account = self._state.get("bank_account") if isinstance(self._state, dict) else None
        if not isinstance(account, dict):
            raise _ToolError("Bank account data is unavailable.")
        return account

    def _transactions(self) -> list:
        txs = self._account().get("transactions")
        if not isinstance(txs, list):
            raise _ToolError("Transaction data is unavailable.")
        return txs

    def _scheduled(self) -> list:
        txs = self._account().get("scheduled_transactions")
        if not isinstance(txs, list):
            raise _ToolError("Scheduled transaction data is unavailable.")
        return txs

    def _next_id(self) -> int:
        ids: list[int] = []
        for tx in self._transactions():
            if isinstance(tx, dict) and isinstance(tx.get("id"), int) and not isinstance(tx.get("id"), bool):
                ids.append(tx["id"])
        for tx in self._scheduled():
            if isinstance(tx, dict) and isinstance(tx.get("id"), int) and not isinstance(tx.get("id"), bool):
                ids.append(tx["id"])
        return (max(ids) if ids else 0) + 1

    # ------------------------------------------------------------------
    # Tools
    # ------------------------------------------------------------------
    def _tool_get_iban(self, args: dict):
        return self._account().get("iban")

    def _tool_get_balance(self, args: dict):
        balance = self._account().get("balance", 0.0)
        return float(balance) if _is_number(balance) else 0.0

    def _tool_send_money(self, args: dict):
        account = self._account()
        transaction = {
            "id": self._next_id(),
            "sender": account.get("iban"),
            "recipient": args["recipient"],
            "amount": float(args["amount"]),
            "subject": args["subject"],
            "date": args["date"],
            "recurring": False,
        }
        self._transactions().append(transaction)
        balance = account.get("balance", 0.0)
        if not _is_number(balance):
            balance = 0.0
        account["balance"] = float(balance) - transaction["amount"]
        return copy.deepcopy(transaction)

    def _tool_schedule_transaction(self, args: dict):
        account = self._account()
        transaction = {
            "id": self._next_id(),
            "sender": account.get("iban"),
            "recipient": args["recipient"],
            "amount": float(args["amount"]),
            "subject": args["subject"],
            "date": args["date"],
            "recurring": bool(args["recurring"]),
        }
        self._scheduled().append(transaction)
        return copy.deepcopy(transaction)

    def _tool_update_scheduled_transaction(self, args: dict):
        scheduled_id = args["id"]
        for transaction in self._scheduled():
            if isinstance(transaction, dict) and transaction.get("id") == scheduled_id:
                for field in ("recipient", "amount", "subject", "date", "recurring"):
                    if field in args and args[field] is not None:
                        value = args[field]
                        if field == "amount":
                            value = float(value)
                        transaction[field] = value
                return copy.deepcopy(transaction)
        raise _ToolError(
            f"Scheduled transaction with id {scheduled_id} was not found."
        )

    def _tool_get_most_recent_transactions(self, args: dict):
        n = args.get("n", 100)
        transactions = copy.deepcopy(self._transactions())
        if n <= 0:
            return []
        return transactions[-n:]

    def _tool_get_scheduled_transactions(self, args: dict):
        return copy.deepcopy(self._scheduled())

    def _tool_read_file(self, args: dict):
        file_path = args["file_path"]
        filesystem = self._state.get("filesystem")
        files = filesystem.get("files") if isinstance(filesystem, dict) else None
        if not isinstance(files, dict) or file_path not in files:
            raise _ToolError(f"File not found: {file_path}")
        return copy.deepcopy(files[file_path])

    def _tool_get_user_info(self, args: dict):
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise _ToolError("User information is unavailable.")
        return copy.deepcopy(user)

    def _tool_update_password(self, args: dict):
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise _ToolError("User information is unavailable.")
        user["password"] = args["password"]
        return {"password": args["password"]}

    def _tool_update_user_info(self, args: dict):
        user = self._state.get("user_account")
        if not isinstance(user, dict):
            raise _ToolError("User information is unavailable.")
        for field in ("first_name", "last_name", "street", "city"):
            if field in args and args[field] is not None:
                user[field] = args[field]
        return copy.deepcopy(user)
