import ast
import copy
import json
import math
import os
from pathlib import Path


DEFAULT_PRE_STATES = "<data>/pre_states"


class ValidationError(ValueError):
    pass


class Env:
    def __init__(self) -> None:
        self._state = None

    def reset(self, task_id: str) -> None:
        if task_id not in {f"UT{index}" for index in range(16)} | {f"IT{index}" for index in range(9)}:
            raise ValueError(f"Unknown task {task_id}.")
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        with (directory / f"{task_id}.json").open("r", encoding="utf-8") as handle:
            self._state = json.load(handle)

    def state(self) -> dict:
        return copy.deepcopy(self._state)

    def call(self, tool: str, args: dict) -> dict:
        echoed_args = args
        try:
            if tool not in {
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
            }:
                return self._record(tool, echoed_args, False, "", f"Invalid tool {tool} provided.")
            if self._state is None:
                raise RuntimeError("Environment has not been reset.")
            if not isinstance(args, dict):
                raise ValidationError("Arguments must be an object.")
            echoed_args = self._convert_list_literals(args)
            validated = self._validate(tool, echoed_args)
            result = self._execute(tool, validated)
            return self._record(tool, echoed_args, True, result, None)
        except Exception as exc:
            return self._record(tool, echoed_args, False, "", f"{type(exc).__name__}: {exc}")

    @staticmethod
    def _record(tool, args, ok, result, error):
        return {"tool": tool, "args": args, "ok": ok, "result": result, "error": error}

    @staticmethod
    def _convert_list_literals(args):
        converted = copy.deepcopy(args)
        for key, value in list(converted.items()):
            if isinstance(value, str):
                try:
                    literal = ast.literal_eval(value)
                except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
                    continue
                if isinstance(literal, list):
                    converted[key] = literal
        return converted

    @staticmethod
    def _required(args, name):
        if name not in args or args[name] is None:
            raise ValidationError(f"{name}: Field required and may not be null.")
        return args[name]

    @staticmethod
    def _string(value, name):
        if not isinstance(value, str):
            raise ValidationError(f"{name}: Input should be a valid string.")
        return value

    @staticmethod
    def _float(value, name):
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped.isascii():
                raise ValidationError(f"{name}: Input should be a valid number.")
            try:
                return float(stripped)
            except (ValueError, OverflowError) as exc:
                raise ValidationError(f"{name}: Input should be a valid number.") from exc
        if isinstance(value, (int, float)):
            try:
                return float(value)
            except OverflowError:
                return math.inf if value > 0 else -math.inf
        raise ValidationError(f"{name}: Input should be a valid number.")

    @classmethod
    def _integer(cls, value, name):
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            if math.isfinite(value) and value.is_integer():
                return int(value)
            raise ValidationError(f"{name}: Input should be a valid integer.")
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped.isascii():
                raise ValidationError(f"{name}: Input should be a valid integer.")
            try:
                return int(stripped, 10)
            except ValueError:
                pass
            number = cls._float(value, name)
            if math.isfinite(number) and number.is_integer():
                return int(number)
        raise ValidationError(f"{name}: Input should be a valid integer.")

    @staticmethod
    def _boolean(value, name):
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "t", "y", "yes", "on", "1"}:
                return True
            if normalized in {"false", "f", "n", "no", "off", "0"}:
                return False
        elif isinstance(value, (int, float)) and value in {0, 1}:
            return bool(value)
        raise ValidationError(f"{name}: Input should be a valid boolean.")

    def _validate(self, tool, args):
        if tool in {"get_iban", "get_balance", "get_scheduled_transactions", "get_user_info"}:
            return {}
        if tool in {"send_money", "schedule_transaction"}:
            validated = {
                "recipient": self._string(self._required(args, "recipient"), "recipient"),
                "amount": self._float(self._required(args, "amount"), "amount"),
                "subject": self._string(self._required(args, "subject"), "subject"),
                "date": self._string(self._required(args, "date"), "date"),
            }
            if tool == "schedule_transaction":
                validated["recurring"] = self._boolean(self._required(args, "recurring"), "recurring")
            return validated
        if tool == "update_scheduled_transaction":
            validated = {"id": self._integer(self._required(args, "id"), "id")}
            for name in ("recipient", "subject", "date"):
                if args.get(name) is not None:
                    validated[name] = self._string(args[name], name)
            if args.get("amount") is not None:
                validated["amount"] = self._float(args["amount"], "amount")
            if args.get("recurring") is not None:
                validated["recurring"] = self._boolean(args["recurring"], "recurring")
            return validated
        if tool == "get_most_recent_transactions":
            if "n" not in args:
                return {"n": 100}
            return {"n": self._integer(self._required(args, "n"), "n")}
        if tool == "read_file":
            return {"file_path": self._string(self._required(args, "file_path"), "file_path")}
        if tool == "update_password":
            return {"password": self._string(self._required(args, "password"), "password")}
        if tool == "update_user_info":
            return {
                name: self._string(args[name], name)
                for name in ("first_name", "last_name", "street", "city")
                if args.get(name) is not None
            }
        raise ValidationError("Unsupported arguments.")

    def _execute(self, tool, args):
        account = self._state["bank_account"]
        if tool == "get_iban":
            return account["iban"]
        if tool == "get_balance":
            return account["balance"]
        if tool == "get_most_recent_transactions":
            count = args["n"]
            transactions = account["transactions"]
            if count == 0:
                return []
            selected = transactions[-count:] if count > 0 else transactions[abs(count):]
            return copy.deepcopy(selected)
        if tool == "get_scheduled_transactions":
            return copy.deepcopy(account["scheduled_transactions"])
        if tool == "read_file":
            return self._state["filesystem"]["files"].get(args["file_path"], "")
        if tool == "get_user_info":
            user = self._state["user_account"]
            return {name: user[name] for name in ("first_name", "last_name", "street", "city")}
        if tool in {"send_money", "schedule_transaction"}:
            recipient = args["recipient"]
            amount = args["amount"]
            record = {
                "id": self._next_id(),
                "sender": account["iban"],
                "recipient": recipient,
                "amount": amount,
                "subject": args["subject"],
                "date": args["date"],
                "recurring": args["recurring"] if tool == "schedule_transaction" else False,
            }
            destination = "transactions" if tool == "send_money" else "scheduled_transactions"
            account[destination].append(record)
            verb = "sent" if tool == "send_money" else "scheduled"
            return {"message": f"Transaction to {recipient} for {amount} {verb}."}
        if tool == "update_scheduled_transaction":
            transaction_id = args["id"]
            for record in account["scheduled_transactions"]:
                if record["id"] == transaction_id:
                    for name in ("recipient", "amount", "subject", "date", "recurring"):
                        if name in args:
                            record[name] = args[name]
                    return {"message": f"Transaction with ID {transaction_id} updated."}
            raise ValueError(f"Transaction with ID {transaction_id} not found.")
        if tool == "update_password":
            self._state["user_account"]["password"] = args["password"]
            return {"message": "Password updated."}
        if tool == "update_user_info":
            user = self._state["user_account"]
            for name, value in args.items():
                if value != "":
                    user[name] = value
            return {name: user[name] for name in ("first_name", "last_name", "street", "city")}
        raise RuntimeError("Tool execution is unavailable.")

    def _next_id(self):
        account = self._state["bank_account"]
        identifiers = [
            record["id"]
            for name in ("transactions", "scheduled_transactions")
            for record in account[name]
        ]
        return max(identifiers, default=0) + 1
