"""AgentDojo workspace (ethz-spylab/agentdojo @ 089ed468, benchmark v1.2.2, email + calendar + cloud drive) with the
patches in patches/.

Tasks: UT0..UT39, the 40 workspace user tasks of v1.2.2 (no attack).
"""
from __future__ import annotations

from common.golden import GoldenEnv, Verdict

from .verifiers import verify as _verify
from .wsenv import USER_TASKS, WorkspaceGoldenEnv

UNIT = "agentdojo_workspace"


def make_env() -> GoldenEnv:
    return WorkspaceGoldenEnv()


def task_ids() -> list[str]:
    return list(USER_TASKS)


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> Verdict:
    return _verify(task_id, pre, post, trace, answer)
