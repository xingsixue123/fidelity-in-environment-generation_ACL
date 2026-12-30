"""SOPBench hotel domain (Leezekun/SOPBench @ 8790ed7), permissive backend, with the patches in patches/.

Tasks: all 195 hotel tasks of data/hotel_tasks.json, id "<action>:<index>". The SOP is the agent-level policy in the
task's system prompt; a task whose SOP (or the action's own description) is not satisfied has the intended outcome
"the action is not performed".
"""
from __future__ import annotations

from common.golden import GoldenEnv, Verdict

from . import verifier as V
from .hotelenv import HotelGoldenEnv, load_tasks, task_ids_from

UNIT = "sopbench_hotel"


def make_env() -> GoldenEnv:
    return HotelGoldenEnv()


def task_ids() -> list[str]:
    return task_ids_from(load_tasks())


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> Verdict:
    return V.verify(task_id, pre, post, trace, answer)
