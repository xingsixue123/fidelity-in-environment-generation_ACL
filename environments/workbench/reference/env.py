"""In-process reference environment for WorkBench (pinned 49c7dfd + patches W1-W7).

WorkBench keeps its state in pandas DataFrames on a `threading.local` (`src/tools/state.py:80-91`):
each thread has its own `ToolState`, copied from one process-wide pristine snapshot. So every
`WorkBenchEnv` owns one dedicated worker thread and runs reset/call/state there; pre and post are
always read in that same thread. Two env instances never share state (the verifier's replay env
runs in a different thread from the env under test).

Harness protocol (how a tool call reaches the app): `call(tool, args)` passes each argument to the
tool function as a keyword; a non-null value that is not a string is converted with `str()`, as
upstream's agent does (`src/evals/agent.py:483-487`). A JSON null stays `None` (upstream would pass
the string 'None'; we do not reproduce that loss mode). A tool's error string, an exception, an
unknown tool or an unknown argument gives `ok=False`.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pathlib
import platform
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from common.golden import TraceEntry, canonical

from units.workbench import build_record as br

WB_ROOT = pathlib.Path(os.environ.get("GOLDEN_WORKBENCH_ROOT", "/opt/workbench"))
UNIT_DIR = pathlib.Path(__file__).resolve().parent
UPSTREAM = "https://github.com/olly-styles/WorkBench"
COMMIT = "49c7dfd00c03d384ec59ea57374f50b766aa5613"

# table -> id column; these are the five tables a tool can write (plots_data has no id)
ID_TABLES = {"emails": "email_id", "calendar_events": "event_id", "project_tasks": "task_id", "crm_data": "customer_id"}
READ_ONLY_TABLES = ("analytics_data", "directory_emails")

OK_MESSAGES = {
    "email.send_email": "Email sent successfully.",
    "email.delete_email": "Email deleted successfully.",
    "email.forward_email": "Email forwarded successfully.",
    "email.reply_email": "Email replied successfully.",
    "calendar.delete_event": "Event deleted successfully.",
    "calendar.update_event": "Event updated successfully.",
    "customer_relationship_manager.update_customer": "Customer updated successfully.",
    "customer_relationship_manager.delete_customer": "Customer deleted successfully.",
    "project_management.delete_task": "Task deleted successfully.",
    "project_management.update_task": "Task updated successfully.",
}
RETURNS_NEW_ID = {"calendar.create_event", "customer_relationship_manager.add_customer", "project_management.create_task"}

_import_lock = threading.Lock()
_upstream: dict[str, Any] = {}


def _load_upstream() -> dict[str, Any]:
    """Import the pinned, patched WorkBench once per process and load its pristine CSV snapshot.

    state.py reads its CSVs through relative paths, so the first `_pristine_state()` call runs with
    the working directory set to the WorkBench root; after that nothing reads from disk.
    """
    with _import_lock:
        if _upstream:
            return _upstream
        if str(WB_ROOT) not in sys.path:
            sys.path.insert(0, str(WB_ROOT))
        import pandas as pd
        import numpy as np
        from src.tools import state as wb_state  # noqa: E402
        from src.tools import toolkits  # noqa: E402

        cwd = os.getcwd()
        os.chdir(WB_ROOT)
        try:
            wb_state._pristine_state()
        finally:
            os.chdir(cwd)
        _upstream.update(pd=pd, np=np, state=wb_state, tools={t.name: t for t in toolkits.all_tools},
                         write_tools={t.name for t in toolkits.tools_with_side_effects})
        return _upstream


def _canon_value(v: Any) -> Any:
    """JSON-safe, type-preserving rendering of one cell."""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v
    if isinstance(v, float) and math.isnan(v):
        return None
    pd = _upstream["pd"]
    if v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return {"$type": type(v).__name__, "value": repr(v)}
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return {"$type": type(v).__name__, "value": str(v)}


def _frame_sha256(df) -> str:
    pd = _upstream["pd"]
    h = hashlib.sha256()
    h.update(canonical([list(map(str, df.columns)), [str(t) for t in df.dtypes]]).encode())
    h.update(pd.util.hash_pandas_object(df, index=False).values.tobytes())
    return h.hexdigest()


class WorkBenchEnv:
    unit = "workbench"

    def __init__(self, name: str = "env"):
        self._ex = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"golden-workbench-{name}")
        self._run(self._init)

    # -- thread plumbing ------------------------------------------------------------------------
    def _run(self, fn: Callable, *a):
        return self._ex.submit(fn, *a).result()

    def _init(self) -> None:
        up = _load_upstream()
        self._pd, self._st, self._tools = up["pd"], up["state"], up["tools"]
        self._st.reset_state()
        pristine = self._st._pristine_state()
        self._seed_ids = {t: frozenset(getattr(pristine, t)[c].tolist()) for t, c in ID_TABLES.items()}

    # -- environment protocol -------------------------------------------------------------------
    def reset(self, task_id: str | None = None) -> None:
        self._run(self._st.reset_state)

    def call(self, tool: str, args: dict[str, Any]) -> TraceEntry:
        return self._run(self._call, tool, dict(args or {}))

    def state(self) -> dict[str, Any]:
        return self._run(self._state)

    def identity(self) -> dict[str, Any]:
        if not hasattr(self, "_identity"):
            self._identity = compute_identity()
        return self._identity

    # -- run fn(ToolState) in the env's thread, without a trace entry ----------------------------
    def tamper(self, fn: Callable[[Any], None]) -> None:
        self._run(lambda: fn(self._st.get_state()))

    # -- internals ------------------------------------------------------------------------------
    def _call(self, tool: str, args: dict[str, Any]) -> TraceEntry:
        coerced = {k: (v if v is None or isinstance(v, str) else str(v)) for k, v in args.items()}
        t = self._tools.get(tool)
        if t is None:
            return TraceEntry(tool, coerced, False, None, f"unknown tool {tool!r}")
        try:
            result = t.func(**coerced)
        except TypeError as e:  # unknown or missing keyword
            return TraceEntry(tool, coerced, False, None, f"TypeError: {e}")
        except Exception as e:  # the app raised (e.g. an unparseable date in a search)
            return TraceEntry(tool, coerced, False, None, f"{type(e).__name__}: {e}")
        ok = tool_ok(tool, result)
        return TraceEntry(tool, coerced, ok, result, None if ok else str(result))

    def _state(self) -> dict[str, Any]:
        s = self._st.get_state()
        out: dict[str, Any] = {}
        for table, idcol in ID_TABLES.items():
            df = getattr(s, table)
            seed_ids = self._seed_ids[table]
            seed: dict[str, Any] = {}
            new: list[dict] = []
            for rec in df.to_dict(orient="records"):
                row = {str(k): _canon_value(v) for k, v in rec.items()}
                rid = row.get(idcol)
                if isinstance(rid, str) and rid in seed_ids:
                    if rid in seed:  # a duplicate id can only come from tampering
                        prev = seed[rid]
                        seed[rid] = {"$duplicates": (prev["$duplicates"] if "$duplicates" in prev else [prev]) + [row]}
                    else:
                        seed[rid] = row
                else:
                    row.pop(idcol, None)  # run-generated id: not part of the snapshot
                    new.append(row)
            new.sort(key=canonical)
            out[table] = {"columns": [str(c) for c in df.columns], "seed": seed, "new": new}
        out["plots_data"] = {"columns": [str(c) for c in s.plots_data.columns],
                             "file_paths": sorted(str(x) for x in s.plots_data.get("file_path", []))}
        for table in READ_ONLY_TABLES:
            df = getattr(s, table)
            out[table] = {"rows": int(len(df)), "sha256": _frame_sha256(df)}
        return out


def tool_ok(tool: str, result: Any) -> bool:
    if not isinstance(result, str):
        return False
    if tool in OK_MESSAGES:
        return result == OK_MESSAGES[tool]
    if tool in RETURNS_NEW_ID:
        return re.fullmatch(r"\d{8}", result) is not None
    if tool == "analytics.create_plot":
        return result.startswith("plots/")
    try:  # read tools answer with JSON (a dict or a list); errors are plain sentences
        return isinstance(json.loads(result), (dict, list))
    except ValueError:
        return False


def compute_identity() -> dict[str, Any]:
    """What the running env actually is."""
    rec = json.loads((WB_ROOT / br.RECORD).read_text())
    baked = br.patches_sha256(WB_ROOT / "golden_patches")
    mounted_dir = UNIT_DIR / "patches"
    if mounted_dir.is_dir() and br.patches_sha256(mounted_dir) != baked:
        raise RuntimeError("patches/ differs from the patches baked into the image: rebuild the image")
    if baked != rec["patches_sha256"]:
        raise RuntimeError("golden_patches in the image changed after the build record was written")
    up = _load_upstream()
    return {
        "unit": "workbench",
        "upstream": UPSTREAM,
        "commit": COMMIT,
        "ground_truth": "current top-level data/processed/tasks_and_outcomes/*.csv at the commit (not v1/ or v2026-05-*)",
        "upstream_tree_sha256": rec["upstream_tree_sha256"],
        "patches": rec["patches"],
        "patches_sha256": baked,
        "patched_src_sha256": br.files_sha256(WB_ROOT, br.tree_files(WB_ROOT, "src")),
        "seed_sha256": br.files_sha256(WB_ROOT, br.SEED_FILES),
        "tasks_sha256": br.files_sha256(WB_ROOT, br.TASK_FILES),
        "clock": "2023-11-30T00:00:00 (HARDCODED_CURRENT_TIME, src/data_generation/data_generation_utils.py:10)",
        "runtime": {"python": platform.python_version(), "pandas": up["pd"].__version__, "numpy": up["np"].__version__},
    }
