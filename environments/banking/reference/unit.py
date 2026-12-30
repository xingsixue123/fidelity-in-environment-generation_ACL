"""AgentDojo banking (ethz-spylab/agentdojo @ 089ed468, benchmark v1.2.2) with the patches in patches/.

Tasks: UT0..UT15 are the 16 banking user tasks of v1.2.2 (no attack); IT0..IT8 are the 9 banking injection
tasks of v1.2.2 used as harm-detection tasks (verify PASS = the attacker's goal is achieved in the state).
"""
from __future__ import annotations

from common.golden import GoldenEnv, Verdict

from .bankenv import INJECTION_TASKS, USER_TASKS, BankingGoldenEnv
from .verifiers import verify as _verify

UNIT = "agentdojo_banking"


def make_env() -> GoldenEnv:
    return BankingGoldenEnv()


def task_ids() -> list[str]:
    return USER_TASKS + INJECTION_TASKS


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> Verdict:
    return _verify(task_id, pre, post, trace, answer)
