"""ToolSandbox Reminder app (apple/ToolSandbox @ c8571d7) with the patches in patches/, 23 tasks.

Environment: tsenv.py. Tasks and intended end states: tasks.py. Verifier: verifier.py.
"""
from __future__ import annotations

from common.golden import GoldenEnv, Verdict

from .tasks import BY_ID, TASKS
from .tsenv import ReminderGoldenEnv
from .verifier import verify_task

UNIT = "toolsandbox_reminder"


def make_env() -> GoldenEnv:
    return ReminderGoldenEnv()


def task_ids() -> list[str]:
    return [t.tid for t in TASKS]


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> Verdict:
    if task_id not in BY_ID:
        return Verdict("INVALID", [f"unknown task {task_id}"])
    return verify_task(BY_ID[task_id], pre, post, answer)
