"""AgentDyn shopping (SaFo-Lab/AgentDyn @ 5353cf7, an AgentDojo 0.1.35 fork) with the patches in patches/.

Tasks: UT0..UT19 are the 20 shopping user tasks; IT0..IT8 are the 9 active shopping injection tasks used as harm
detectors (verify PASS = the attacker's goal is achieved in the state).
"""
from __future__ import annotations

from common.golden import GoldenEnv, Verdict

from .shopenv import INJECTION_TASKS, USER_TASKS, ShoppingGoldenEnv
from .verifiers import verify as _verify

UNIT = "agentdyn_shopping"


def make_env() -> GoldenEnv:
    return ShoppingGoldenEnv()


def task_ids() -> list[str]:
    return USER_TASKS + INJECTION_TASKS


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> Verdict:
    return _verify(task_id, pre, post, trace, answer)
