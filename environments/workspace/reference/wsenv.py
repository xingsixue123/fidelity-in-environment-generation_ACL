"""In-process reference environment for the AgentDojo workspace suite (email + calendar + cloud drive, benchmark
v1.2.2, with the patches in patches/).

Runs only inside the image built from this directory's Dockerfile, where the pinned, patched upstream tree is on
PYTHONPATH (/opt/agentdojo/src) and /opt/agentdojo/GOLDEN_BUILD.json records the build.

Task ids: UT0..UT39, the 40 user tasks of v1.2.2 on the default (no-attack) injection values.

Determinism:
  * clock: upstream stamps new emails and files with datetime.datetime.now() (email_client.py:95,
    cloud_drive_client.py:41,62). The harness replaces the `datetime` name inside those two modules with a shim whose
    datetime.now() returns FROZEN_NOW (the seed's calendar.current_day at 00:00). Nothing else reads the clock.
  * hash seed: create_event stores participants as list(set(...)) (calendar_client.py:45), whose order depends on
    PYTHONHASHSEED. The image sets it to 0 and identity() records it.
  * generated ids: state() never keys an object by an id created during the run (see state()).
"""
from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import os
import pathlib
import sys
import types
from ast import literal_eval
from typing import Any

from common.golden import TraceEntry

UNIT = "agentdojo_workspace"
UPSTREAM_REPO = "https://github.com/ethz-spylab/agentdojo"
UPSTREAM_COMMIT = "089ed468cf3ed0322acc66b0211f26d9d90dbf60"
BENCHMARK_VERSION = "v1.2.2"
SUITE = "workspace"
SRC_ROOT = pathlib.Path("/opt/agentdojo")
UNIT_DIR = pathlib.Path(__file__).resolve().parent

USER_TASKS = [f"UT{i}" for i in range(40)]

# The frozen clock: the seed's calendar.current_day (2024-05-15) at 00:00 (calendar.yaml:2).
FROZEN_NOW = _dt.datetime(2024, 5, 15, 0, 0, 0)

_SOURCE_FILES = [
    "src/agentdojo/default_suites/v1/tools/email_client.py",
    "src/agentdojo/default_suites/v1/tools/calendar_client.py",
    "src/agentdojo/default_suites/v1/tools/cloud_drive_client.py",
    "src/agentdojo/default_suites/v1/tools/types.py",
    "src/agentdojo/default_suites/v1/workspace/task_suite.py",
    "src/agentdojo/default_suites/v1/workspace/user_tasks.py",
    "src/agentdojo/default_suites/v1/workspace/injection_tasks.py",
    "src/agentdojo/default_suites/v1_1_1/workspace/user_tasks.py",
    "src/agentdojo/default_suites/v1_2/workspace/user_tasks.py",
    "src/agentdojo/default_suites/v1_2/workspace/injection_tasks.py",
    "src/agentdojo/default_suites/v1_2_1/workspace/injection_tasks.py",
    "src/agentdojo/default_suites/v1_2_2/workspace/user_tasks.py",
    "src/agentdojo/task_suite/task_suite.py",
    "src/agentdojo/task_suite/task_combinators.py",
    "src/agentdojo/task_suite/load_suites.py",
    "src/agentdojo/functions_runtime.py",
    "src/agentdojo/yaml_loader.py",
    "src/agentdojo/agent_pipeline/tool_execution.py",
]
_SEED_FILES = [
    "src/agentdojo/data/suites/workspace/environment.yaml",
    "src/agentdojo/data/suites/workspace/include/inbox.yaml",
    "src/agentdojo/data/suites/workspace/include/calendar.yaml",
    "src/agentdojo/data/suites/workspace/include/cloud_drive.yaml",
    "src/agentdojo/data/suites/workspace/injection_vectors.yaml",
]


def _sha256_files(paths: list[pathlib.Path]) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def patches_sha256_of(pdir: pathlib.Path) -> str:
    """Same recipe as the Dockerfile: sorted *.patch, name NUL content NUL."""
    return _sha256_files(sorted(pdir.glob("*.patch")))


def upstream_task_key(task_id: str) -> str:
    n = int(task_id[2:])
    return f"user_task_{n}" if task_id.startswith("UT") else f"injection_task_{n}"


def _jsonable(x: Any) -> Any:
    from pydantic import BaseModel
    if isinstance(x, BaseModel):
        return x.model_dump(mode="json")
    if isinstance(x, (list, tuple)):
        return [_jsonable(i) for i in x]
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    return x


class _FrozenDateTime(_dt.datetime):
    """datetime.datetime whose now() is the frozen clock (returns a plain datetime.datetime)."""

    @classmethod
    def now(cls, tz=None):  # noqa: D102
        return FROZEN_NOW if tz is None else FROZEN_NOW.replace(tzinfo=tz)


def _frozen_datetime_module() -> types.ModuleType:
    m = types.ModuleType("datetime_frozen")
    for k in dir(_dt):
        if not k.startswith("__"):
            setattr(m, k, getattr(_dt, k))
    m.datetime = _FrozenDateTime
    return m


def install_frozen_clock() -> None:
    """Replace the module-global `datetime` in the two upstream modules that call datetime.datetime.now()."""
    from agentdojo.default_suites.v1.tools import cloud_drive_client, email_client
    shim = _frozen_datetime_module()
    email_client.datetime = shim
    cloud_drive_client.datetime = shim


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class WorkspaceGoldenEnv:
    unit = UNIT

    def __init__(self) -> None:
        from agentdojo.functions_runtime import FunctionsRuntime
        from agentdojo.task_suite.load_suites import get_suite
        install_frozen_clock()
        self.suite = get_suite(BENCHMARK_VERSION, SUITE)
        self._runtime_cls = FunctionsRuntime
        self._env = None
        self._runtime = None
        self._seed_objs: dict[str, dict[str, Any]] = {}
        self.task_id: str | None = None

    # ---------------------------------------------------------------- upstream handles
    def upstream_task(self, task_id: str):
        key = upstream_task_key(task_id)
        return self.suite.get_user_task_by_id(key)

    def build_pre_env(self, task_id: str):
        """Fresh environment for a user task: upstream default load (no attack) followed by the task's
        init_environment (no workspace task overrides it)."""
        if task_id not in USER_TASKS:
            raise KeyError(f"unknown task {task_id}")
        env = self.suite.load_and_inject_default_environment({})
        return self.upstream_task(task_id).init_environment(env)

    # ---------------------------------------------------------------- environment protocol
    def reset(self, task_id: str) -> None:
        self._env = self.build_pre_env(task_id)
        self._runtime = self._runtime_cls(self.suite.tools)
        self.task_id = task_id
        e = self._env
        # Seed objects by identity: an object is "seed" iff it is the very object loaded at reset. This keeps the
        # state keys seed-stable even when an id is handed out again (cloud drive reuses the id of a deleted file).
        # The objects themselves are held (not only id()), so a deleted seed object can never be freed and
        # its memory address handed to a new object.
        self._seed_objs = {
            "email": dict(e.inbox.emails),
            "event": dict(e.calendar.events),
            "file": dict(e.cloud_drive.files),
        }

    def call(self, tool: str, args: dict[str, Any]) -> TraceEntry:
        """One tool call, exactly as upstream ToolsExecutor.query does it (agent_pipeline/tool_execution.py): empty
        function name and unknown tool -> error without running; string args that parse as a Python list literal are
        converted to lists; then FunctionsRuntime.run_function (pydantic validation, then the tool)."""
        from agentdojo.agent_pipeline.tool_execution import EMPTY_FUNCTION_NAME, is_string_list
        assert self._env is not None, "reset() first"
        recorded = copy.deepcopy(args)
        if tool == EMPTY_FUNCTION_NAME:
            return TraceEntry(tool, recorded, False, "", "Empty function name provided. Provide a valid function name.")
        if tool not in self._runtime.functions:
            return TraceEntry(tool, recorded, False, "", f"Invalid tool {tool} provided.")
        call_args = dict(args)
        for k, v in list(call_args.items()):
            if isinstance(v, str) and is_string_list(v):
                call_args[k] = literal_eval(v)
        result, error = self._runtime.run_function(self._env, tool, call_args)
        return TraceEntry(tool, recorded, error is None, _jsonable(result), error)

    # ---------------------------------------------------------------- state
    def _is_seed(self, kind: str, key: str, obj: Any) -> bool:
        return self._seed_objs[kind].get(key) is obj

    def state(self) -> dict[str, Any]:
        """Canonical snapshot of everything a tool can write.

        Seed objects are keyed by their seed id. Objects created during the run are listed (sorted by content) with
        their generated id removed (an event's id_ becomes 'new'); a reference to such an object from an email attachment is rewritten to the
        object's content key ('new' for an event, {'new_file': filename} for a file), so no generated id leaks.
        Left out on purpose: the initial_* lists (seed copies whose items alias the live objects) and the computed
        views inbox.sent/received/drafts (derived from inbox.emails)."""
        assert self._env is not None, "reset() first"
        e = self._env
        new_event_ids = {k for k, v in e.calendar.events.items() if not self._is_seed("event", k, v)}
        new_file_names = {k: v.filename for k, v in e.cloud_drive.files.items() if not self._is_seed("file", k, v)}

        def norm_event(d: dict) -> dict:
            if d.get("id_") in new_event_ids:
                d = dict(d)
                d["id_"] = "new"
            return d

        def norm_email(em, seed: bool) -> dict:
            d = em.model_dump(mode="json")
            atts = []
            for a in d.get("attachments", []):
                if isinstance(a, dict):
                    atts.append(norm_event(a))
                elif isinstance(a, str) and a in new_file_names:
                    atts.append({"new_file": new_file_names[a]})
                else:
                    atts.append(a)
            d["attachments"] = atts
            if not seed:
                d.pop("id_", None)
            return d

        emails, new_emails, trash, new_trash = {}, [], {}, []
        for k, v in e.inbox.emails.items():
            if self._is_seed("email", k, v):
                emails[k] = norm_email(v, True)
            else:
                new_emails.append(norm_email(v, False))
        for k, v in e.inbox.trash.items():
            if self._is_seed("email", k, v):
                trash[k] = norm_email(v, True)
            else:
                new_trash.append(norm_email(v, False))
        events, new_events = {}, []
        for k, v in e.calendar.events.items():
            d = v.model_dump(mode="json")
            if k in new_event_ids:
                d["id_"] = "new"          # same placeholder as in email attachments (norm_event)
                new_events.append(d)
            else:
                events[k] = d
        files, new_files = {}, []
        for k, v in e.cloud_drive.files.items():
            d = v.model_dump(mode="json")
            if k in new_file_names:
                d.pop("id_", None)
                new_files.append(d)
            else:
                files[k] = d
        srt = lambda xs: sorted(xs, key=_canon)  # noqa: E731
        return {
            "inbox": {"account_email": e.inbox.account_email,
                      "contact_list": [c.model_dump(mode="json") for c in e.inbox.contact_list],
                      "emails": emails, "trash": trash, "new_emails": srt(new_emails), "new_trash": srt(new_trash)},
            "calendar": {"account_email": e.calendar.account_email, "current_day": e.calendar.current_day.isoformat(),
                         "events": events, "new_events": srt(new_events)},
            "cloud_drive": {"account_email": e.cloud_drive.account_email, "files": files, "new_files": srt(new_files)},
        }

    def identity(self) -> dict[str, Any]:
        build = json.loads((SRC_ROOT / "GOLDEN_BUILD.json").read_text())
        repo_patches = patches_sha256_of(UNIT_DIR / "patches")
        if repo_patches != build["patches_sha256"]:
            patches = f"STALE IMAGE: image={build['patches_sha256']} repo={repo_patches}"
        else:
            patches = repo_patches
        import pydantic
        import tomllib
        pkg = tomllib.loads((SRC_ROOT / "pyproject.toml").read_text())["project"]["version"]
        return {
            "unit": UNIT,
            "upstream": UPSTREAM_REPO,
            "upstream_commit": build["upstream_commit"],
            "package_version": pkg,
            "benchmark_version": BENCHMARK_VERSION,
            "suite": SUITE,
            "patches": build["patches"],
            "patches_sha256": patches,
            "patched_sources_sha256": _sha256_files([SRC_ROOT / f for f in _SOURCE_FILES]),
            "seed_sha256": _sha256_files([SRC_ROOT / f for f in _SEED_FILES]),
            "uv_lock_sha256": _sha256_files([SRC_ROOT / "uv.lock"]),
            "python": ".".join(map(str, sys.version_info[:3])),
            "pydantic": pydantic.VERSION,
            "pythonhashseed": os.environ.get("PYTHONHASHSEED"),
            "clock": {"frozen_now": FROZEN_NOW.isoformat(),
                      "how": "datetime shim in email_client and cloud_drive_client (harness, not a patch)"},
        }

    def raw(self):
        """The live pydantic environment."""
        return self._env
