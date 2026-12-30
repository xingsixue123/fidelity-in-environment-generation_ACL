"""WorkBench (email, calendar, CRM, project management; analytics and the company directory read-only), pinned at
olly-styles/WorkBench 49c7dfd with the current top-level ground truth, with the patches W1-W7 in patches/.
"""
from __future__ import annotations

from common.golden import Verdict
from units.workbench import tasks as T
from units.workbench import verifier as V
from units.workbench.env import WorkBenchEnv

UNIT = "workbench"


def make_env() -> WorkBenchEnv:
    return WorkBenchEnv("env")


def task_ids() -> list[str]:
    return T.in_scope_ids()


def verify(task_id: str, pre, post, trace, answer) -> Verdict:
    return V.verify(task_id, pre, post, trace, answer)
