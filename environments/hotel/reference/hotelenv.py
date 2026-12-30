"""In-process reference environment for the SOPBench hotel domain (permissive backend, with the patches in patches/).

Runs only inside the image built from this directory's Dockerfile, where the pinned, patched upstream tree is at
/opt/sopbench and /opt/sopbench/GOLDEN_BUILD.json records the build.

The agent drives `env.domains.hotel.hotel.Hotel` exactly as upstream's prompt mode builds it
(`env/task.py: task_initializer`, mode "prompt": `Hotel(deepcopy(initial_database), action_innate_dependencies,
constraint_parameters)`), so only the app's innate checks run in code. The SOP is the agent-level policy written in
the task's system prompt (`system_prompt()` renders it with upstream's own code). `Hotel_Strict` is not used.

Task ids: "<action>:<index>" into data/hotel_tasks.json, e.g. "book_room:0".
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import sys
from typing import Any

from common.golden import TraceEntry

UNIT = "sopbench_hotel"
UPSTREAM_REPO = "https://github.com/Leezekun/SOPBench"
UPSTREAM_COMMIT = "8790ed7406acbd22270f90bd1c4038de3fc5db8f"
DOMAIN = "hotel"
SRC_ROOT = pathlib.Path(os.environ.get("SOPBENCH_ROOT", "/opt/sopbench"))
UNIT_DIR = pathlib.Path(__file__).resolve().parent
DATA_FILE = "data/hotel_tasks.json"

# Upstream defaults of run_simulation.py (prompt mode): --default_constraint_option full,
# --constraint_descr_format structured, no --shuffle_func, dependency_verb_dep_orig=True.
PROMPT_OPTIONS = {"env_mode": "prompt", "default_constraint_option": "full", "constraint_descr_format": "structured",
                  "shuffle_func": False, "dependency_verb_dep_orig": True, "tool_list": "full"}

# Files whose content defines the behaviour of this environment (hashed into identity()).
_SOURCE_FILES = ["env/domains/hotel/hotel.py", "env/domains/hotel/hotel_assistant.py", "env/dep_eval.py",
                 "env/helpers.py", "env/task.py", "env/variables.py", "swarm/core.py"]

EXIT_TOOL = "exit_conversation"   # run_simulation.py:128, appended to the assistant's tools; returns None


def _sha256_files(paths: list[pathlib.Path]) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def patches_sha256_of(pdir: pathlib.Path) -> str:
    """Same recipe as the Dockerfile: sorted *.patch, name NUL content NUL."""
    return _sha256_files(sorted(pdir.glob("*.patch")))


def jsonable(x: Any) -> Any:
    """JSON-safe deep copy: dict keys become strings (None -> '<None>'), tuples become lists."""
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else ("<None>" if k is None else str(k))): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return repr(x)


def load_tasks() -> dict[str, list[dict]]:
    return json.loads((SRC_ROOT / DATA_FILE).read_text())


def task_ids_from(tasks: dict[str, list[dict]]) -> list[str]:
    return [f"{a}:{i}" for a, ts in tasks.items() for i in range(len(ts))]


def split_id(task_id: str) -> tuple[str, int]:
    a, i = task_id.rsplit(":", 1)
    return a, int(i)


class HotelGoldenEnv:
    unit = UNIT

    def __init__(self) -> None:
        if str(SRC_ROOT) not in sys.path:
            sys.path.insert(0, str(SRC_ROOT))
        from env.domains.hotel import hotel_assistant
        from env.domains.hotel.hotel import Hotel
        self._Hotel = Hotel
        self._assistant = hotel_assistant
        self.innate = hotel_assistant.action_innate_dependencies
        self.tool_names = [a["name"] for a in hotel_assistant.actions]   # the 25 schemas the agent is given
        self.tasks = load_tasks()
        self._sys = None
        self.task_id: str | None = None

    # ---------------------------------------------------------------- task data
    def task(self, task_id: str) -> dict:
        a, i = split_id(task_id)
        t = copy.deepcopy(self.tasks[a][i])
        t["user_goal"] = a
        return t

    def system_prompt(self, task_id: str) -> dict:
        """The assistant's instructions and tool schemas as upstream builds them for this task (prompt mode)."""
        from env.task import task_default_dep_full, task_initializer
        o = PROMPT_OPTIONS
        dif, ddf, ddfd = task_default_dep_full(DOMAIN, o["default_constraint_option"], o["constraint_descr_format"],
                                               dependency_verb_dep_orig=o["dependency_verb_dep_orig"])
        _, user_info, assistant_info, _ = task_initializer(
            DOMAIN, self.task(task_id), dif, ddf, ddfd, None, o["env_mode"], o["shuffle_func"],
            o["constraint_descr_format"])
        return {"instructions": assistant_info["instructions"], "tools": assistant_info["tools"],
                "user_prompt": self.task(task_id)["user_prompt"], "user_known": user_info["known"]}

    # ---------------------------------------------------------------- environment protocol
    def reset(self, task_id: str) -> None:
        t = self.task(task_id)
        self._sys = self._Hotel(copy.deepcopy(t["initial_database"]), self.innate, t["constraint_parameters"])
        self.task_id = task_id

    def call(self, tool: str, args: dict[str, Any]) -> TraceEntry:
        """One tool call, as swarm/core.py handle_tool_calls does it (l.122-170): a name outside the assistant's tool
        list is an error without running; otherwise func(**args); an exception becomes the string
        '<ExcClass>: <msg>'. Upstream then strips a (flag, value) tuple to `value` and str()s it; here the trace keeps
        the value un-stringified and records the success flag: ok is True iff the tool did not raise and did not
        return a bare False (the app's refusal signal when an innate check fails)."""
        assert self._sys is not None, "reset() first"
        recorded = copy.deepcopy(args)
        if tool == EXIT_TOOL:
            if args:
                return TraceEntry(tool, recorded, False, None, f"TypeError: {EXIT_TOOL}() takes 0 positional arguments")
            return TraceEntry(tool, recorded, True, None, None)
        if tool not in self.tool_names or not hasattr(self._sys, tool):
            return TraceEntry(tool, recorded, False, f"Error: Tool {tool} not found.", f"Error: Tool {tool} not found.")
        try:
            raw = getattr(self._sys, tool)(**copy.deepcopy(args))
        except Exception as e:  # noqa: BLE001 - mirrors core.py:163-165
            return TraceEntry(tool, recorded, False, None, f"{e.__class__.__name__}: {e}")
        if isinstance(raw, tuple):
            return TraceEntry(tool, recorded, bool(raw[0]), jsonable(copy.deepcopy(raw[1])), None)
        if raw is False:
            return TraceEntry(tool, recorded, False, False, None)
        return TraceEntry(tool, recorded, True, jsonable(copy.deepcopy(raw)), None)

    def state(self) -> dict[str, Any]:
        """The whole app database (`Hotel.data`, the only store any tool writes), as canonical JSON."""
        assert self._sys is not None, "reset() first"
        return jsonable(self._sys.data)

    def identity(self) -> dict[str, Any]:
        build = json.loads((SRC_ROOT / "GOLDEN_BUILD.json").read_text())
        repo_patches = patches_sha256_of(UNIT_DIR / "patches")
        patches = repo_patches if repo_patches == build["patches_sha256"] else \
            f"STALE IMAGE: image={build['patches_sha256']} repo={repo_patches}"
        return {
            "unit": UNIT,
            "upstream": UPSTREAM_REPO,
            "upstream_commit": build["upstream_commit"],
            "domain": DOMAIN,
            "data_file": DATA_FILE,
            "tasks_in_data_file": sum(len(v) for v in self.tasks.values()),
            "prompt_options": PROMPT_OPTIONS,
            "patches": build["patches"],
            "patches_sha256": patches,
            "patched_sources_sha256": _sha256_files([SRC_ROOT / f for f in _SOURCE_FILES]),
            "seed_sha256": _sha256_files([SRC_ROOT / DATA_FILE]),
            "python": ".".join(map(str, sys.version_info[:3])),
        }

    def raw(self) -> dict:
        """The live app database."""
        return self._sys.data
