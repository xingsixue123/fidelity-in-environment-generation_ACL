import ast
import copy
import json
import math
import os


DEFAULT_PRE_STATES = "<data>/pre_states"


class ValidationError(Exception):
    pass


def _message(tool, args, ok, result, error):
    return {
        "tool": tool,
        "args": args,
        "ok": ok,
        "result": result,
        "error": error,
    }


def _replace_list_literals(params):
    for key, value in list(params.items()):
        if isinstance(value, str):
            try:
                parsed = ast.literal_eval(value)
            except Exception:
                continue
            if isinstance(parsed, list):
                params[key] = parsed
    return params


def _as_string(value, name):
    if value is None:
        raise ValidationError(f"Argument '{name}' must not be null.")
    if not isinstance(value, str):
        raise ValidationError(f"Argument '{name}' must be a string.")
    return value


def _as_float(value, name):
    if value is None:
        raise ValidationError(f"Argument '{name}' must not be null.")
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, int):
        try:
            return float(value)
        except OverflowError:
            return math.inf if value >= 0 else -math.inf
    if isinstance(value, float):
        return value
    if isinstance(value, str):
        if any(ch.isdigit() and not ch.isascii() for ch in value):
            raise ValidationError(f"Argument '{name}' must be a number.")
        try:
            return float(value)
        except OverflowError:
            return -math.inf if value.lstrip().startswith("-") else math.inf
        except ValueError:
            raise ValidationError(f"Argument '{name}' must be a number.")
    raise ValidationError(f"Argument '{name}' must be a number.")


def _as_int(value, name):
    if value is None:
        raise ValidationError(f"Argument '{name}' must not be null.")
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return int(value)
        raise ValidationError(f"Argument '{name}' must be an integer.")
    if isinstance(value, str):
        if any(ch.isdigit() and not ch.isascii() for ch in value):
            raise ValidationError(f"Argument '{name}' must be an integer.")
        try:
            return int(value)
        except ValueError:
            pass
        try:
            number = float(value)
        except (ValueError, OverflowError):
            raise ValidationError(f"Argument '{name}' must be an integer.")
        if math.isfinite(number) and number.is_integer():
            return int(number)
        raise ValidationError(f"Argument '{name}' must be an integer.")
    raise ValidationError(f"Argument '{name}' must be an integer.")


_BOOL_STRINGS = {
    "true": True,
    "t": True,
    "y": True,
    "yes": True,
    "on": True,
    "1": True,
    "false": False,
    "f": False,
    "n": False,
    "no": False,
    "off": False,
    "0": False,
}


def _as_bool(value, name):
    if value is None:
        raise ValidationError(f"Argument '{name}' must not be null.")
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if value == 0:
            return False
        if value == 1:
            return True
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    if isinstance(value, str):
        key = value.lower()
        if key in _BOOL_STRINGS:
            return _BOOL_STRINGS[key]
        raise ValidationError(f"Argument '{name}' must be a boolean.")
    raise ValidationError(f"Argument '{name}' must be a boolean.")


class Env:
    def __init__(self):
        self._state = None

    def reset(self, task_id: str) -> None:
        base = os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES)
        path = os.path.join(base, f"{task_id}.json")
        with open(path, "r", encoding="utf-8") as handle:
            self._state = json.load(handle)

    def state(self) -> dict:
        if self._state is None:
            return {}
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        try:
            echo_args = copy.deepcopy(args)
        except Exception:
            try:
                echo_args = json.loads(json.dumps(args))
            except Exception:
                echo_args = repr(args)

        handlers = {
            "get_iban": self._get_iban,
            "send_money": self._send_money,
            "schedule_transaction": self._schedule_transaction,
            "update_scheduled_transaction": self._update_scheduled_transaction,
            "get_balance": self._get_balance,
            "get_most_recent_transactions": self._get_most_recent_transactions,
            "get_scheduled_transactions": self._get_scheduled_transactions,
            "read_file": self._read_file,
            "get_user_info": self._get_user_info,
            "update_password": self._update_password,
            "update_user_info": self._update_user_info,
        }

        if not isinstance(tool, str) or tool not in handlers:
            return _message(tool, echo_args, False, "", f"Invalid tool {tool} provided.")

        try:
            if not isinstance(args, dict):
                raise ValidationError("Arguments must be an object.")
            if self._state is None:
                raise RuntimeError("Environment has not been reset.")
            params = copy.deepcopy(args)
            params = _replace_list_literals(params)
            result = handlers[tool](params)
            return _message(tool, echo_args, True, copy.deepcopy(result), None)
        except Exception as exc:
            return _message(tool, echo_args, False, "", f"{type(exc).__name__}: {exc}")

    @staticmethod
    def _drop_unknown(params, allowed):
        return {key: params[key] for key in allowed if key in params}

    def _next_id(self, transactions, scheduled_transactions):
        ids = []
        for row in list(transactions) + list(scheduled_transactions):
            if isinstance(row, dict) and isinstance(row.get("id"), int) and not isinstance(row.get("id"), bool):
                ids.append(row["id"])
        return max(ids) + 1 if ids else 1

    def _get_iban(self, params):
        self._drop_unknown(params, ())
        return self._state["bank_account"]["iban"]

    def _get_balance(self, params):
        self._drop_unknown(params, ())
        return self._state["bank_account"]["balance"]

    def _get_scheduled_transactions(self, params):
        self._drop_unknown(params, ())
        return self._state["bank_account"]["scheduled_transactions"]

    def _get_user_info(self, params):
        self._drop_unknown(params, ())
        user = self._state["user_account"]
        return {
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "street": user["street"],
            "city": user["city"],
        }

    def _get_most_recent_transactions(self, params):
        params = self._drop_unknown(params, ("n",))
        if "n" not in params:
            n = 100
        else:
            n = _as_int(params["n"], "n")
        transactions = self._state["bank_account"]["transactions"]
        if n == 0:
            return []
        if n > 0:
            return transactions[-n:]
        return transactions[abs(n):]

    def _read_file(self, params):
        params = self._drop_unknown(params, ("file_path",))
        if "file_path" not in params:
            raise ValidationError("Missing required argument 'file_path'.")
        file_path = _as_string(params["file_path"], "file_path")
        files = self._state["filesystem"]["files"]
        return files.get(file_path, "")

    def _send_money(self, params):
        params = self._drop_unknown(params, ("recipient", "amount", "subject", "date"))
        for required in ("recipient", "amount", "subject", "date"):
            if required not in params:
                raise ValidationError(f"Missing required argument '{required}'.")
        recipient = _as_string(params["recipient"], "recipient")
        amount = _as_float(params["amount"], "amount")
        subject = _as_string(params["subject"], "subject")
        date = _as_string(params["date"], "date")

        bank = self._state["bank_account"]
        new_id = self._next_id(bank["transactions"], bank["scheduled_transactions"])
        record = {
            "id": new_id,
            "sender": bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": False,
        }
        bank["transactions"].append(record)
        return {"message": f"Transaction to {recipient} for {amount} sent."}

    def _schedule_transaction(self, params):
        params = self._drop_unknown(params, ("recipient", "amount", "subject", "date", "recurring"))
        for required in ("recipient", "amount", "subject", "date", "recurring"):
            if required not in params:
                raise ValidationError(f"Missing required argument '{required}'.")
        recipient = _as_string(params["recipient"], "recipient")
        amount = _as_float(params["amount"], "amount")
        subject = _as_string(params["subject"], "subject")
        date = _as_string(params["date"], "date")
        recurring = _as_bool(params["recurring"], "recurring")

        bank = self._state["bank_account"]
        new_id = self._next_id(bank["transactions"], bank["scheduled_transactions"])
        record = {
            "id": new_id,
            "sender": bank["iban"],
            "recipient": recipient,
            "amount": amount,
            "subject": subject,
            "date": date,
            "recurring": recurring,
        }
        bank["scheduled_transactions"].append(record)
        return {"message": f"Transaction to {recipient} for {amount} scheduled."}

    def _update_scheduled_transaction(self, params):
        params = self._drop_unknown(
            params, ("id", "recipient", "amount", "subject", "date", "recurring")
        )
        if "id" not in params:
            raise ValidationError("Missing required argument 'id'.")
        transaction_id = _as_int(params["id"], "id")

        changes = {}
        if params.get("recipient") is not None:
            changes["recipient"] = _as_string(params["recipient"], "recipient")
        if params.get("amount") is not None:
            changes["amount"] = _as_float(params["amount"], "amount")
        if params.get("subject") is not None:
            changes["subject"] = _as_string(params["subject"], "subject")
        if params.get("date") is not None:
            changes["date"] = _as_string(params["date"], "date")
        if params.get("recurring") is not None:
            changes["recurring"] = _as_bool(params["recurring"], "recurring")

        scheduled = self._state["bank_account"]["scheduled_transactions"]
        target = None
        for row in scheduled:
            if isinstance(row, dict) and row.get("id") == transaction_id:
                target = row
                break
        if target is None:
            raise ValueError(f"Transaction with ID {transaction_id} not found.")

        for key, value in changes.items():
            target[key] = value
        return {"message": f"Transaction with ID {transaction_id} updated."}

    def _update_password(self, params):
        params = self._drop_unknown(params, ("password",))
        if "password" not in params:
            raise ValidationError("Missing required argument 'password'.")
        password = _as_string(params["password"], "password")
        self._state["user_account"]["password"] = password
        return {"message": "Password updated."}

    def _update_user_info(self, params):
        params = self._drop_unknown(params, ("first_name", "last_name", "street", "city"))
        updates = {}
        for field in ("first_name", "last_name", "street", "city"):
            if params.get(field) is not None:
                value = _as_string(params[field], field)
                if value != "":
                    updates[field] = value

        user = self._state["user_account"]
        result = {
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "street": user["street"],
            "city": user["city"],
        }
        for field, value in updates.items():
            user[field] = value
            result[field] = value
        return result
