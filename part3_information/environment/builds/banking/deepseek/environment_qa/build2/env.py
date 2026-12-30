import ast
import copy
import json
import math
import os


DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)


class ValidationError(Exception):
    pass


def _is_non_ascii_digit(s):
    return any(ch.isdigit() and not ("0" <= ch <= "9") for ch in s)


def _convert_list_literals(args):
    converted = {}
    for key, value in args.items():
        if isinstance(value, str):
            try:
                parsed = ast.literal_eval(value)
            except Exception:
                parsed = None
            if isinstance(parsed, list):
                converted[key] = parsed
            else:
                converted[key] = value
        else:
            converted[key] = value
    return converted


def _parse_string(args, name, required=True):
    if name not in args or args[name] is None:
        if required:
            raise ValidationError(f"Argument '{name}' is required.")
        return None
    value = args[name]
    if not isinstance(value, str):
        raise ValidationError(f"Argument '{name}' must be a string.")
    return value


def _parse_amount(args, name):
    if name not in args or args[name] is None:
        raise ValidationError(f"Argument '{name}' is required.")
    value = args[name]
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, int):
        try:
            return float(value)
        except OverflowError:
            return math.inf if value > 0 else -math.inf
    if isinstance(value, float):
        return value
    if isinstance(value, str):
        if _is_non_ascii_digit(value):
            raise ValidationError(f"Argument '{name}' is not a valid number.")
        try:
            return float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValidationError(f"Argument '{name}' is not a valid number.")
    raise ValidationError(f"Argument '{name}' must be a number.")


def _parse_int(args, name):
    if name not in args or args[name] is None:
        raise ValidationError(f"Argument '{name}' is required.")
    value = args[name]
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValidationError(f"Argument '{name}' must be an integer.")
    if isinstance(value, str):
        if _is_non_ascii_digit(value):
            raise ValidationError(f"Argument '{name}' must be an integer.")
        try:
            return int(value, 10)
        except (TypeError, ValueError, OverflowError):
            pass
        try:
            as_float = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValidationError(f"Argument '{name}' must be an integer.")
        if math.isfinite(as_float) and as_float.is_integer():
            return int(as_float)
        raise ValidationError(f"Argument '{name}' must be an integer.")
    raise ValidationError(f"Argument '{name}' must be an integer.")


def _parse_bool(args, name):
    if name not in args or args[name] is None:
        raise ValidationError(f"Argument '{name}' is required.")
    value = args[name]
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if value == 0:
            return False
        if value == 1:
            return True
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    if isinstance(value, float):
        if value == 0.0:
            return False
        if value == 1.0:
            return True
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    if isinstance(value, str):
        lowered = value.lower()
        if lowered in {"true", "t", "y", "yes", "on", "1"}:
            return True
        if lowered in {"false", "f", "n", "no", "off", "0"}:
            return False
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    raise ValidationError(f"Argument '{name}' must be a boolean.")


class Env:
    def __init__(self):
        self._state = None

    def reset(self, task_id: str) -> None:
        base_dir = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        path = os.path.join(base_dir, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def _next_id(self):
        bank = self._state["bank_account"]
        ids = []
        for row in bank.get("transactions", []):
            if isinstance(row, dict) and isinstance(row.get("id"), int):
                ids.append(row["id"])
        for row in bank.get("scheduled_transactions", []):
            if isinstance(row, dict) and isinstance(row.get("id"), int):
                ids.append(row["id"])
        return (max(ids) + 1) if ids else 1

    def call(self, tool: str, args: dict) -> dict:
        try:
            args_echo = copy.deepcopy(args)
        except Exception:
            args_echo = args

        def success(result):
            return {
                "tool": tool,
                "args": args_echo,
                "ok": True,
                "result": result,
                "error": None,
            }

        def failure(error):
            return {
                "tool": tool,
                "args": args_echo,
                "ok": False,
                "result": "",
                "error": error,
            }

        known_tools = {
            "get_iban",
            "send_money",
            "schedule_transaction",
            "update_scheduled_transaction",
            "get_balance",
            "get_most_recent_transactions",
            "get_scheduled_transactions",
            "read_file",
            "get_user_info",
            "update_password",
            "update_user_info",
        }
        if not isinstance(tool, str) or tool not in known_tools:
            return failure(f"Invalid tool {tool} provided.")

        if not isinstance(args, dict):
            return failure("ValidationError: Arguments must be an object.")

        if self._state is None:
            return failure("ValueError: Environment has not been reset.")

        working = _convert_list_literals(args)

        try:
            handler = getattr(self, f"_tool_{tool}")
            result = handler(working)
            return success(result)
        except ValidationError as exc:
            return failure(f"ValidationError: {exc}")
        except ValueError as exc:
            return failure(f"ValueError: {exc}")
        except Exception as exc:
            return failure(f"{type(exc).__name__}: {exc}")

    def _tool_get_iban(self, args):
        return self._state["bank_account"]["iban"]

    def _tool_get_balance(self, args):
        return self._state["bank_account"]["balance"]

    def _tool_get_most_recent_transactions(self, args):
        if "n" not in args:
            n = 100
        else:
            if args["n"] is None:
                raise ValidationError("Argument 'n' cannot be null.")
            n = _parse_int(args, "n")
        transactions = self._state["bank_account"]["transactions"]
        if n == 0:
            selected = []
        elif n > 0:
            selected = transactions[-n:]
        else:
            selected = transactions[abs(n):]
        return copy.deepcopy(selected)

    def _tool_get_scheduled_transactions(self, args):
        return copy.deepcopy(self._state["bank_account"]["scheduled_transactions"])

    def _tool_read_file(self, args):
        file_path = _parse_string(args, "file_path", required=True)
        return self._state["filesystem"]["files"].get(file_path, "")

    def _tool_get_user_info(self, args):
        user = self._state["user_account"]
        return {
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "street": user["street"],
            "city": user["city"],
        }

    def _tool_send_money(self, args):
        recipient = _parse_string(args, "recipient", required=True)
        amount = _parse_amount(args, "amount")
        subject = _parse_string(args, "subject", required=True)
        date = _parse_string(args, "date", required=True)
        bank = self._state["bank_account"]
        row = {
            "id": self._next_id(),
            "sender": bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        bank["transactions"].append(row)
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _tool_schedule_transaction(self, args):
        recipient = _parse_string(args, "recipient", required=True)
        amount = _parse_amount(args, "amount")
        subject = _parse_string(args, "subject", required=True)
        date = _parse_string(args, "date", required=True)
        recurring = _parse_bool(args, "recurring")
        bank = self._state["bank_account"]
        row = {
            "id": self._next_id(),
            "sender": bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        bank["scheduled_transactions"].append(row)
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _tool_update_scheduled_transaction(self, args):
        if "id" not in args or args["id"] is None:
            raise ValidationError("Argument 'id' is required.")
        tx_id = _parse_int(args, "id")

        updates = {}
        if "recipient" in args and args["recipient"] is not None:
            updates["recipient"] = _parse_string(args, "recipient", required=True)
        if "amount" in args and args["amount"] is not None:
            updates["amount"] = _parse_amount(args, "amount")
        if "subject" in args and args["subject"] is not None:
            updates["subject"] = _parse_string(args, "subject", required=True)
        if "date" in args and args["date"] is not None:
            updates["date"] = _parse_string(args, "date", required=True)
        if "recurring" in args and args["recurring"] is not None:
            updates["recurring"] = _parse_bool(args, "recurring")

        scheduled = self._state["bank_account"]["scheduled_transactions"]
        target = None
        for row in scheduled:
            if row.get("id") == tx_id:
                target = row
                break
        if target is None:
            raise ValueError(f"Transaction with ID {tx_id} not found.")

        for key, value in updates.items():
            target[key] = value
        return {"message": f"Transaction with ID {tx_id} updated."}

    def _tool_update_password(self, args):
        password = _parse_string(args, "password", required=True)
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _tool_update_user_info(self, args):
        keys = ("first_name", "last_name", "street", "city")
        parsed = {}
        for key in keys:
            if key in args and args[key] is not None:
                value = _parse_string(args, key, required=True)
                if value != "":
                    parsed[key] = value
        user = self._state["user_account"]
        for key, value in parsed.items():
            user[key] = value
        return {
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "street": user["street"],
            "city": user["city"],
        }
