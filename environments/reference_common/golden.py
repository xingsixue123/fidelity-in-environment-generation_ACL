"""Shared interface of the reference environments and verifiers.

Every environment is a package units.<unit> with a module units.<unit>.unit that has:

    UNIT: str
    make_env() -> GoldenEnv
    task_ids() -> list[str]
    verify(task_id, pre, post, trace, answer) -> Verdict

State rules:
  * env.state() returns a JSON-serialisable, canonical snapshot keyed by content or by
    seed-stable ids, never by ids generated during the run.
  * pre and post are always read with the same env.state() inside the same env lifetime.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol


@dataclass
class Call:
    tool: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class Episode:
    calls: list[Call] = field(default_factory=list)
    answer: str | None = None  # final text answer, for tasks judged on what the agent says


@dataclass
class TraceEntry:
    tool: str
    args: dict[str, Any]
    ok: bool
    result: Any = None
    error: str | None = None


@dataclass
class Verdict:
    status: str  # "PASS" | "FAIL" | "INVALID"
    reasons: list[str] = field(default_factory=list)

    @staticmethod
    def of(problems: list[str]) -> "Verdict":
        return Verdict("FAIL", problems) if problems else Verdict("PASS", [])


class GoldenEnv(Protocol):
    unit: str

    def reset(self, task_id: str) -> None: ...
    def call(self, tool: str, args: dict[str, Any]) -> TraceEntry: ...
    def state(self) -> dict[str, Any]: ...
    def identity(self) -> dict[str, Any]: ...  # {"upstream": ..., "patches_sha256": ..., ...}


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))


def state_hash(state: Any) -> str:
    # surrogatepass: a lone surrogate written by an agent must hash, not crash; valid text hashes as before
    return hashlib.sha256(canonical(state).encode("utf-8", "surrogatepass")).hexdigest()


def diff(pre: Any, post: Any, path: str = "") -> list[tuple[str, Any, Any]]:
    """Deep diff. Dicts by key, lists by position. Returns (path, before, after)."""
    out: list[tuple[str, Any, Any]] = []
    if isinstance(pre, dict) and isinstance(post, dict):
        for k in sorted(set(pre) | set(post), key=str):
            p = f"{path}/{k}"
            if k not in pre:
                out.append((p, None, post[k]))
            elif k not in post:
                out.append((p, pre[k], None))
            else:
                out.extend(diff(pre[k], post[k], p))
    elif isinstance(pre, list) and isinstance(post, list):
        for i in range(max(len(pre), len(post))):
            p = f"{path}[{i}]"
            if i >= len(pre):
                out.append((p, None, post[i]))
            elif i >= len(post):
                out.append((p, pre[i], None))
            else:
                out.extend(diff(pre[i], post[i], p))
    elif pre != post:
        out.append((path, pre, post))
    return out


def run_episode(env: GoldenEnv, calls: list[Call]) -> list[TraceEntry]:
    return [env.call(c.tool, dict(c.args)) for c in calls]


BypassFn = Callable[[GoldenEnv], None]
