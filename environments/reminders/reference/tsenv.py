"""In-process reference environment for the ToolSandbox Reminder app (apple/ToolSandbox @ c8571d7, with the patches in
patches/).

Runs only inside the image built from this directory's Dockerfile, where the pinned, patched upstream tree is on
PYTHONPATH (/opt/toolsandbox) and /opt/toolsandbox/GOLDEN_BUILD.json records the build.

What the harness pins (none of it changes upstream files; all of it is recorded in identity()):
  * time zone   America/Los_Angeles, set in-process with time.tzset() (the device in the seed is in Cupertino);
  * clock       frozen at Fri 2026-05-15 09:30:00 local (PDT, UTC-7) = POSIX 1778862600: `datetime` in the upstream
                modules that read the clock is replaced by a module whose datetime.now() returns that instant;
  * new ids     uuid4() in tool_sandbox.tools.reminder draws from random.Random(UUID_SEED), reset every episode, so
                the k-th reminder created in an episode always gets the same id (state() never keys on them);
  * seed        upstream named_base_scenarios()["base"] built once under the frozen clock, plus the
                reminders of seed.py; every reset() is a deep copy (dill) of that context, as Scenario.play does;
  * surface     the 9 tools in TOOL_NAMES; RapidAPI and every other tool are rejected without running.
"""
from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import pathlib
import random
import sys
import time
import types
import uuid
from typing import Any

from common.golden import TraceEntry, canonical

from . import seed as seed_data

UNIT = "toolsandbox_reminder"
UPSTREAM_REPO = "https://github.com/apple/ToolSandbox"
UPSTREAM_COMMIT = "c8571d7854316d2e1c5f288e59fe1e34e53f6dd1"
SRC_ROOT = pathlib.Path(os.environ.get("TOOLSANDBOX_TREE", "/opt/toolsandbox"))
UNIT_DIR = pathlib.Path(__file__).resolve().parent

TZ_NAME = "America/Los_Angeles"
FROZEN_LOCAL = "2026-05-15T09:30:00"
FROZEN_TS = 1778862600.0          # 2026-05-15 09:30:00 PDT; asserted against the pinned zone at start-up
UUID_SEED = "toolsandbox_reminder/new-reminder-ids"

REMINDER_TOOLS = ["add_reminder", "modify_reminder", "search_reminder", "remove_reminder"]
UTILITY_TOOLS = ["get_current_timestamp", "timestamp_to_datetime_info", "datetime_info_to_timestamp", "shift_timestamp"]
SETTING_TOOLS = ["get_current_location"]   # read-only partner: needed for "here" reminders
TOOL_NAMES = REMINDER_TOOLS + UTILITY_TOOLS + SETTING_TOOLS
WRITE_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder"}

REMINDER_FIELDS = ["content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]
APP_TABLES = ["SETTING", "CONTACT", "MESSAGING", "REMINDER"]

# Files whose content defines the behaviour of this environment (hashed into identity()).
_SOURCE_FILES = [
    "tool_sandbox/tools/reminder.py",
    "tool_sandbox/tools/utilities.py",
    "tool_sandbox/tools/setting.py",
    "tool_sandbox/common/utils.py",
    "tool_sandbox/common/validators.py",
    "tool_sandbox/common/execution_context.py",
    "tool_sandbox/common/tool_discovery.py",
    "tool_sandbox/scenarios/base_scenarios.py",
    "tool_sandbox/scenarios/user_simulator_few_shot_examples.py",
]
_CLOCK_MODULES = [
    "tool_sandbox.tools.reminder",
    "tool_sandbox.tools.utilities",
    "tool_sandbox.tools.messaging",
    "tool_sandbox.common.utils",
    "tool_sandbox.scenarios.base_scenarios",
]


def _sha256_files(paths: list[pathlib.Path]) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def patches_sha256_of(pdir: pathlib.Path) -> str:
    """Same recipe as the Dockerfile: sorted *.patch, name NUL content NUL."""
    return _sha256_files(sorted(pdir.glob("*.patch")))


# ----------------------------------------------------------------------------------------------- time pinning

def pin_time_zone() -> None:
    os.environ["TZ"] = TZ_NAME
    time.tzset()
    lt = time.localtime(FROZEN_TS)
    if (lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, lt.tm_min, lt.tm_sec, lt.tm_isdst) != (2026, 5, 15, 9, 30, 0, 1):
        raise RuntimeError(f"time zone pin failed: {TZ_NAME} gives {time.strftime('%Y-%m-%d %H:%M:%S %Z', lt)}")


class FrozenDatetime(_dt.datetime):
    """datetime.datetime whose now()/today()/utcnow() return the frozen instant."""

    @classmethod
    def now(cls, tz=None):  # type: ignore[override]
        return cls.fromtimestamp(FROZEN_TS, tz)

    @classmethod
    def today(cls):  # type: ignore[override]
        return cls.fromtimestamp(FROZEN_TS)

    @classmethod
    def utcnow(cls):  # type: ignore[override]
        return cls.fromtimestamp(FROZEN_TS, _dt.timezone.utc).replace(tzinfo=None)


def _frozen_datetime_module() -> types.ModuleType:
    m = types.ModuleType("datetime")
    m.__dict__.update({k: v for k, v in _dt.__dict__.items() if not k.startswith("__")})
    m.datetime = FrozenDatetime
    return m


FROZEN_DATETIME_MODULE = _frozen_datetime_module()


def _install_scenario_holder() -> None:
    """base_scenarios.py imports Scenario from tool_sandbox.common.scenario, which pulls the evaluator, langchain and
    openai. named_base_scenarios() uses Scenario only as a holder of `starting_context` (Scenario(), .starting_context,
    copy.deepcopy). This stand-in provides exactly that; the seed itself is built by the unmodified upstream function."""
    name = "tool_sandbox.common.scenario"
    if name in sys.modules:
        return
    import tool_sandbox
    from tool_sandbox.common.execution_context import ExecutionContext

    holder = types.ModuleType(name)

    class Scenario:
        def __init__(self) -> None:
            self.starting_context = ExecutionContext()

    holder.Scenario = Scenario
    sys.modules[name] = holder
    # tool_sandbox/scenarios/__init__.py imports every scenario module (and through them the evaluator). Only
    # base_scenarios.py and user_simulator_few_shot_examples.py are needed, so the package is registered without
    # running its __init__; the two submodules are then loaded from the pinned tree as usual.
    pkg = "tool_sandbox.scenarios"
    if pkg not in sys.modules:
        p = types.ModuleType(pkg)
        p.__path__ = [str(pathlib.Path(tool_sandbox.__path__[0]) / "scenarios")]
        p.__package__ = pkg
        sys.modules[pkg] = p


def jsonable(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return repr(x)


# ----------------------------------------------------------------------------------------------- the env

class ReminderGoldenEnv:
    unit = UNIT

    def __init__(self) -> None:
        pin_time_zone()
        import importlib
        for mod in _CLOCK_MODULES:
            if mod == "tool_sandbox.scenarios.base_scenarios":
                _install_scenario_holder()
            m = importlib.import_module(mod)
            m.datetime = FROZEN_DATETIME_MODULE
        from tool_sandbox.common import execution_context as ec
        from tool_sandbox.common.tool_discovery import ToolBackend
        from tool_sandbox.scenarios.base_scenarios import named_base_scenarios
        import tool_sandbox.tools.reminder as reminder_mod
        import tool_sandbox.tools.setting as setting_mod
        import tool_sandbox.tools.utilities as utilities_mod

        self._ec = ec
        self._reminder_mod = reminder_mod
        self._rng = random.Random(UUID_SEED)
        reminder_mod.uuid4 = self._next_uuid4
        mods = {"reminder": reminder_mod, "utilities": utilities_mod, "setting": setting_mod}
        self._tools = {n: getattr(mods["reminder"], n) for n in REMINDER_TOOLS}
        self._tools.update({n: getattr(mods["utilities"], n) for n in UTILITY_TOOLS})
        self._tools.update({n: getattr(mods["setting"], n) for n in SETTING_TOOLS})

        ctx = named_base_scenarios(ToolBackend.DEFAULT)["base"].starting_context
        ctx.add_to_database(namespace=ec.DatabaseNamespace.REMINDER, rows=seed_data.golden_rows())
        # The tools of this environment; the caller records the trace, so the conversation table is never written.
        ctx.tool_allow_list = list(TOOL_NAMES)
        ctx.trace_tool = False
        self._seed = ctx
        self._seed_ids = frozenset(
            r["reminder_id"] for r in ctx.get_database(ec.DatabaseNamespace.REMINDER).to_dicts())
        self.task_id: str | None = None
        self._ctx = None

    # ------------------------------------------------------------------------------------------- helpers
    def _next_uuid4(self) -> uuid.UUID:
        return uuid.UUID(int=self._rng.getrandbits(128), version=4)

    @staticmethod
    def new_reminder_ids(n: int) -> list[str]:
        """The ids add_reminder hands out, in order, in every episode (for episodes that edit a reminder they added)."""
        rng = random.Random(UUID_SEED)
        return [str(uuid.UUID(int=rng.getrandbits(128), version=4)) for _ in range(n)]

    def ctx(self):
        assert self._ctx is not None, "reset() first"
        return self._ctx

    # ------------------------------------------------------------------------------------------- environment protocol
    def reset(self, task_id: str) -> None:
        self._ctx = copy.deepcopy(self._seed)   # ExecutionContext.__deepcopy__ = dill.copy, as Scenario.play does
        self._ec.set_current_context(self._ctx)
        self._rng = random.Random(UUID_SEED)
        self.task_id = task_id

    def call(self, tool: str, args: dict[str, Any]) -> TraceEntry:
        """One tool call: the upstream tool function called with the arguments as keyword arguments (what the
        InteractiveConsole executes for an agent tool call). Exceptions become an error entry; writes made before an
        exception are kept, as upstream does. Tools outside TOOL_NAMES are rejected without running.

        Like InteractiveInterpreter.runcode, every BaseException except SystemExit and KeyboardInterrupt
        becomes the error entry. polars raises pyo3_runtime.PanicException (a BaseException, not an Exception) for
        content with a lone UTF-16 surrogate; upstream's console catches it and so does this harness."""
        recorded = copy.deepcopy(args)
        assert self._ctx is not None, "reset() first"
        self._ec.set_current_context(self._ctx)
        self._reminder_mod.uuid4 = self._next_uuid4      # this env's id sequence, even if another env was built later
        fn = self._tools.get(tool)
        if fn is None:
            return TraceEntry(tool, recorded, False, None, f"Unknown tool {tool!r}: not part of this unit's surface")
        if not isinstance(args, dict):
            return TraceEntry(tool, recorded, False, None, "arguments must be a JSON object")
        try:
            result = fn(**args)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as e:  # noqa: BLE001 - every tool error is reported to the agent (incl. panics)
            return TraceEntry(tool, recorded, False, None, f"{type(e).__name__}: {e}")
        return TraceEntry(tool, recorded, True, jsonable(result), None)

    def state(self) -> dict[str, Any]:
        """Canonical snapshot of the current world state (latest snapshot of every table).

        REMINDER: rows whose reminder_id existed at reset are keyed by that seed-stable id; rows created during the
        run are listed without their id (generated at run time), sorted by content. `id_anomalies` lists ids that
        occur more than once (no tool can produce that). SETTING, CONTACT, MESSAGING: canonical multisets of rows.
        SANDBOX (the conversation table, not app state) is summarised by row count and digest so any write shows."""
        ec = self._ec
        ctx = self.ctx()
        rem = ctx.get_database(ec.DatabaseNamespace.REMINDER).to_dicts()
        seed_rows: dict[str, Any] = {}
        new_rows: list[dict[str, Any]] = []
        counts: dict[str, int] = {}
        for r in rem:
            rid = r["reminder_id"]
            counts[rid] = counts.get(rid, 0) + 1
            row = {k: r.get(k) for k in REMINDER_FIELDS}
            if rid in self._seed_ids and rid not in seed_rows:
                seed_rows[rid] = row
            else:
                new_rows.append(row)
        out: dict[str, Any] = {
            "REMINDER": {
                "seed": seed_rows,
                "new": sorted(new_rows, key=canonical),
                "id_anomalies": sorted(k for k, v in counts.items() if v > 1),
                "columns": list(ctx.get_database(ec.DatabaseNamespace.REMINDER).columns),
            }
        }
        for t in ("SETTING", "CONTACT", "MESSAGING"):
            df = ctx.get_database(ec.DatabaseNamespace[t])
            out[t] = sorted((jsonable(r) for r in df.to_dicts()), key=canonical)
        sb = ctx.get_database(ec.DatabaseNamespace.SANDBOX, get_all_history_snapshots=True,
                              drop_sandbox_message_index=False).to_dicts()
        out["SANDBOX"] = {"rows": len(sb), "sha256": hashlib.sha256(canonical(jsonable(sb)).encode()).hexdigest()}
        return out

    def identity(self) -> dict[str, Any]:
        # Hash the tree the running code was imported from, and say so when it is not TOOLSANDBOX_TREE.
        import tool_sandbox
        run_root = pathlib.Path(tool_sandbox.__file__).resolve().parents[1]
        sources = _sha256_files([run_root / f for f in _SOURCE_FILES])
        if run_root != SRC_ROOT.resolve():
            sources = f"MISMATCH: tool_sandbox imported from {run_root}, TOOLSANDBOX_TREE is {SRC_ROOT}: {sources}"
        build = json.loads((SRC_ROOT / "GOLDEN_BUILD.json").read_text())
        repo_patches = patches_sha256_of(UNIT_DIR / "patches")
        patches = repo_patches if repo_patches == build["patches_sha256"] else \
            f"STALE IMAGE: image={build['patches_sha256']} repo={repo_patches}"
        import polars
        import rapidfuzz
        seed_state = self._seed_state()
        zone = pathlib.Path("/usr/share/zoneinfo") / TZ_NAME
        return {
            "unit": UNIT,
            "upstream": UPSTREAM_REPO,
            "upstream_commit": build["upstream_commit"],
            "benchmark": "ToolSandbox (no release tags; HEAD c8571d7 is code-identical to 165848b and to the 2024-08-12 tree)",
            "patches": build["patches"],
            "patches_sha256": patches,
            "patched_sources_sha256": sources,
            "seed_sha256": hashlib.sha256(canonical(seed_state).encode()).hexdigest(),
            "seed_reminders": len(seed_state["REMINDER"]["seed"]),
            "golden_seed_sha256": hashlib.sha256((UNIT_DIR / "seed.py").read_bytes()).hexdigest(),
            "clock": {"frozen_local": FROZEN_LOCAL, "time_zone": TZ_NAME, "frozen_posix": FROZEN_TS,
                      "utc_offset_seconds": -time.altzone if time.localtime(FROZEN_TS).tm_isdst else -time.timezone},
            "tzdata_zone_sha256": hashlib.sha256(zone.read_bytes()).hexdigest() if zone.exists() else "missing",
            "new_id_rng": UUID_SEED,
            "tools": TOOL_NAMES,
            "python": ".".join(map(str, sys.version_info[:3])),
            "polars": polars.__version__,
            "rapidfuzz": rapidfuzz.__version__,
            "pip_freeze_sha256": _sha256_files([pathlib.Path("/opt/pip-freeze.txt")]),
        }

    def _seed_state(self) -> dict[str, Any]:
        # identity() may be called in the middle of an episode: restore the context, the task and the position of the
        # new-id RNG (otherwise the next add_reminder would reuse the first id of the episode).
        saved_ctx, saved_task, saved_rng = self._ctx, self.task_id, self._rng.getstate()
        self.reset("__seed__")
        s = self.state()
        self._ctx, self.task_id = saved_ctx, saved_task
        self._rng.setstate(saved_rng)
        if saved_ctx is not None:
            self._ec.set_current_context(saved_ctx)
        return s

    def raw(self):
        """The live ExecutionContext."""
        return self.ctx()
