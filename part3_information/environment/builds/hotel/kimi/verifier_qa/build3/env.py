"""Simulated hotel front-desk tools."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

from hotel_core import ToolError, perform, validate_args


DEFAULT_PRE_STATES = "<data>/pre_states"


class Env:
    def __init__(self):
        self._state = {}
        self._task_id = None

    def reset(self, task_id: str) -> None:
        self._task_id = task_id
        self._state = {}
        directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
        try:
            with (directory.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            path = directory / Path(relative).name
            with path.open("r", encoding="utf-8") as handle:
                state = json.load(handle)
            if isinstance(state, dict):
                self._state = state
        except (OSError, ValueError, KeyError, TypeError):
            self._state = {}

    def call(self, tool: str, args: dict) -> dict:
        response = {"tool": tool, "args": args, "ok": False, "result": None, "error": None}
        working = copy.deepcopy(self._state)
        try:
            validate_args(tool, args)
            result = perform(working, tool, args)
            json.dumps(result, allow_nan=False)
            response["ok"] = True
            response["result"] = result
            self._state = working
        except ToolError as exc:
            message = str(exc)
            response["result"] = message
            response["error"] = message
        except Exception as exc:
            message = f"Error: {type(exc).__name__}: {exc}"
            response["result"] = message
            response["error"] = message
        try:
            json.dumps(response, allow_nan=False)
        except (TypeError, ValueError):
            message = "Error: Tool produced a non-JSON-serialisable result."
            response.update(tool=str(tool), args=None, ok=False, result=message, error=message)
        return response

    def state(self) -> dict:
        return copy.deepcopy(self._state)
