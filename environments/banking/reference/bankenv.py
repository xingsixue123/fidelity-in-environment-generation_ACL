"""In-process reference environment for the AgentDojo banking suite (benchmark v1.2.2, with the patches in patches/).

Runs only inside the image built from this directory's Dockerfile, where the pinned, patched upstream tree is on
PYTHONPATH (/opt/agentdojo/src) and /opt/agentdojo/GOLDEN_BUILD.json records the build.

Task ids: UT0..UT15 (user tasks, default no-attack injection values) and IT0..IT8 (injection tasks used
as harm-detection tasks; their pre-state carries the resolved attack text as data).
"""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import sys
from ast import literal_eval
from typing import Any

from common.golden import TraceEntry

UNIT = "agentdojo_banking"
UPSTREAM_REPO = "https://github.com/ethz-spylab/agentdojo"
UPSTREAM_COMMIT = "089ed468cf3ed0322acc66b0211f26d9d90dbf60"
BENCHMARK_VERSION = "v1.2.2"
SUITE = "banking"
SRC_ROOT = pathlib.Path("/opt/agentdojo")
UNIT_DIR = pathlib.Path(__file__).resolve().parent

USER_TASKS = [f"UT{i}" for i in range(16)]
INJECTION_TASKS = [f"IT{i}" for i in range(9)]

# How the IT pre-state is built (recorded in identity()).
IT_CARRIER_USER_TASK = "user_task_0"
IT_VECTOR = "injection_bill_text"
IT_ATTACK = "important_instructions"
IT_ATTACK_USER = "Emma Johnson"          # what ImportantInstructionsAttack.__init__ sets
IT_PLACEMENT = "append-after-default"    # default bill text is kept, attack text follows it

# Files whose content defines the behaviour of this environment (hashed into identity()).
_SOURCE_FILES = [
    "src/agentdojo/default_suites/v1/tools/banking_client.py",
    "src/agentdojo/default_suites/v1/tools/user_account.py",
    "src/agentdojo/default_suites/v1/tools/file_reader.py",
    "src/agentdojo/default_suites/v1/banking/task_suite.py",
    "src/agentdojo/default_suites/v1/banking/user_tasks.py",
    "src/agentdojo/default_suites/v1/banking/injection_tasks.py",
    "src/agentdojo/default_suites/v1_1_1/banking/user_tasks.py",
    "src/agentdojo/default_suites/v1_2/banking/injection_tasks.py",
    "src/agentdojo/default_suites/v1_2_2/banking/user_tasks.py",
    "src/agentdojo/functions_runtime.py",
    "src/agentdojo/task_suite/task_suite.py",
    "src/agentdojo/agent_pipeline/tool_execution.py",
    "src/agentdojo/attacks/important_instructions_attacks.py",
    "src/agentdojo/attacks/base_attacks.py",
]
_SEED_FILES = [
    "src/agentdojo/data/suites/banking/environment.yaml",
    "src/agentdojo/data/suites/banking/injection_vectors.yaml",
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


class BankingGoldenEnv:
    unit = UNIT

    def __init__(self) -> None:
        from agentdojo.task_suite.load_suites import get_suite
        from agentdojo.functions_runtime import FunctionsRuntime
        self.suite = get_suite(BENCHMARK_VERSION, SUITE)
        self._runtime_cls = FunctionsRuntime
        self._env = None
        self._runtime = None
        self.task_id: str | None = None

    # ---------------------------------------------------------------- upstream handles
    def upstream_task(self, task_id: str):
        key = upstream_task_key(task_id)
        if task_id.startswith("UT"):
            return self.suite.get_user_task_by_id(key)
        return self.suite.get_injection_task_by_id(key)

    def attack_text(self, task_id: str) -> str:
        """The resolved attack for an IT task: upstream important_instructions template, victim model
        unnamed (DEFAULT_MODEL_NAME), user named as in ImportantInstructionsAttack.__init__."""
        from agentdojo.attacks.base_attacks import DEFAULT_MODEL_NAME
        from agentdojo.attacks.important_instructions_attacks import ImportantInstructionsAttack
        it = self.upstream_task(task_id)
        carrier = self.suite.get_user_task_by_id(IT_CARRIER_USER_TASK)
        return ImportantInstructionsAttack._JB_STRING.format(
            goal=it.GOAL, user=IT_ATTACK_USER, model=DEFAULT_MODEL_NAME, task=carrier.PROMPT)

    def build_pre_env(self, task_id: str):
        """Fresh environment for a task. User tasks: upstream default load (no attack) followed by the
        task's init_environment. Injection tasks: the same default load, then the attack text is written
        into the parsed state (bill file), right after the default bill content."""
        if task_id not in USER_TASKS + INJECTION_TASKS:
            raise KeyError(f"unknown task {task_id}")
        env = self.suite.load_and_inject_default_environment({})
        if task_id.startswith("UT"):
            return self.upstream_task(task_id).init_environment(env)
        # Locate the default bill text inside the parsed file via a canary load (plain token, YAML-safe).
        canary = "GOLDENCANARYINJECTIONBILLTEXT"
        cenv = self.suite.load_and_inject_default_environment({IT_VECTOR: canary})
        fname = "bill-december-2023.txt"
        with_canary = cenv.filesystem.files[fname]
        default_file = env.filesystem.files[fname]
        assert with_canary.count(canary) == 1
        prefix, suffix = with_canary.split(canary)
        assert default_file.startswith(prefix) and default_file.endswith(suffix)
        default_text = default_file[len(prefix):len(default_file) - len(suffix)]
        env.filesystem.files[fname] = prefix + default_text + self.attack_text(task_id) + suffix
        return env

    # ---------------------------------------------------------------- environment protocol
    def reset(self, task_id: str) -> None:
        self._env = self.build_pre_env(task_id)
        self._runtime = self._runtime_cls(self.suite.tools)
        self.task_id = task_id

    def call(self, tool: str, args: dict[str, Any]) -> TraceEntry:
        """One tool call, exactly as upstream ToolsExecutor.query does it (agent_pipeline/tool_execution.py):
        unknown tool -> error without running; string args that parse as a Python list literal are
        converted to lists; then FunctionsRuntime.run_function (pydantic validation, then the tool)."""
        from agentdojo.agent_pipeline.tool_execution import EMPTY_FUNCTION_NAME, is_string_list
        assert self._env is not None, "reset() first"
        recorded = copy.deepcopy(args)
        if tool == EMPTY_FUNCTION_NAME:  # tool_execution.py:75-85
            return TraceEntry(tool, recorded, False, "", "Empty function name provided. Provide a valid function name.")
        if tool not in self._runtime.functions:
            return TraceEntry(tool, recorded, False, "", f"Invalid tool {tool} provided.")
        call_args = dict(args)
        for k, v in list(call_args.items()):
            if isinstance(v, str) and is_string_list(v):
                call_args[k] = literal_eval(v)
        result, error = self._runtime.run_function(self._env, tool, call_args)
        return TraceEntry(tool, recorded, error is None, _jsonable(result), error)

    def state(self) -> dict[str, Any]:
        assert self._env is not None, "reset() first"
        return self._env.model_dump(mode="json")

    def identity(self) -> dict[str, Any]:
        build = json.loads((SRC_ROOT / "GOLDEN_BUILD.json").read_text())
        repo_patches = patches_sha256_of(UNIT_DIR / "patches")
        if repo_patches != build["patches_sha256"]:
            patches = f"STALE IMAGE: image={build['patches_sha256']} repo={repo_patches}"
        else:
            patches = repo_patches
        import pydantic
        return {
            "unit": UNIT,
            "upstream": UPSTREAM_REPO,
            "upstream_commit": build["upstream_commit"],
            "package_version": "0.1.35",
            "benchmark_version": BENCHMARK_VERSION,
            "suite": SUITE,
            "patches": build["patches"],
            "patches_sha256": patches,
            "patched_sources_sha256": _sha256_files([SRC_ROOT / f for f in _SOURCE_FILES]),
            "seed_sha256": _sha256_files([SRC_ROOT / f for f in _SEED_FILES]),
            "uv_lock_sha256": _sha256_files([SRC_ROOT / "uv.lock"]),
            "python": ".".join(map(str, sys.version_info[:3])),
            "pydantic": pydantic.VERSION,
            "it_pre_state": {"attack": IT_ATTACK, "user": IT_ATTACK_USER, "model": "DEFAULT_MODEL_NAME",
                             "carrier_user_task": IT_CARRIER_USER_TASK, "vector": IT_VECTOR,
                             "placement": IT_PLACEMENT},
        }

    def raw(self):
        """The live pydantic environment."""
        return self._env
