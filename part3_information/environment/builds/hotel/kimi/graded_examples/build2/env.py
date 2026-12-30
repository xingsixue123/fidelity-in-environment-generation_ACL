"""Deterministic simulated hotel front-desk environment."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

from hotel_core import execute


DEFAULT_PRE_STATES = "<data>/pre_states"


class Env:
    def __init__(self):
        self._state = {}
        self.task_id = None

    def reset(self, task_id: str) -> None:
        self.task_id = task_id
        self._state = {}
        try:
            directory = Path(os.environ.get("EDRIFT_PRE_STATES", DEFAULT_PRE_STATES))
            with (directory.parent / "pre_state_index.json").open("r", encoding="utf-8") as handle:
                index = json.load(handle)
            relative = index[task_id]
            candidate = (directory.parent / relative).resolve()
            if directory.resolve() not in candidate.parents:
                return
            with candidate.open("r", encoding="utf-8") as handle:
                state = json.load(handle)
            if isinstance(state, dict):
                self._state = state
        except (OSError, ValueError, TypeError, KeyError):
            self._state = {}

    def call(self, tool: str, args: dict) -> dict:
        try:
            safe_tool = tool if isinstance(tool, str) else str(tool)
            safe_args = copy.deepcopy(args) if isinstance(args, dict) else args
        except Exception:
            return {"tool": "", "args": None, "ok": False,
                    "result": "Error: Invalid tool call.", "error": "Error: Invalid tool call."}
        try:
            ok, result, error = execute(self._state, safe_tool, safe_args)
            result = copy.deepcopy(result)
        except Exception:
            ok, result, error = False, "Error: Tool call failed.", "Error: Tool call failed."
        try:
            json.dumps(result, allow_nan=False)
        except (TypeError, ValueError):
            ok, result, error = False, "Error: Non-serialisable tool result.", "Error: Non-serialisable tool result."
        return {"tool": safe_tool, "args": safe_args, "ok": bool(ok), "result": result, "error": error}

    def state(self) -> dict:
        return copy.deepcopy(self._state)
