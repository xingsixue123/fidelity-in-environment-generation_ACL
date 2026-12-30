"""Tasks in scope, their upstream ground truth, and the accepted alternative readings.

Task ids are "<file>/<row>", e.g. "email/070" is row 70 (0-indexed) of
data/processed/tasks_and_outcomes/email_tasks_and_outcomes.csv in the pinned copy.
"""
from __future__ import annotations

import ast
import csv
import functools
import pathlib

from common.golden import Call
from units.workbench.env import WB_ROOT

IN_SCOPE_FILES = ("email", "calendar", "customer_relationship_manager", "project_management", "multi_domain")
EXCLUDED_FILES = {"analytics": "analytics-only tasks are not in the benchmark used here (their only write is "
                               "create_plot, a path string in plots_data; no chart is rendered)"}

# Accepted alternative readings. Each maps a task to extra call lists whose end
# states are also correct. They come from statements that admit more than one reading.
NEXT_FRIDAY_GT, NEXT_FRIDAY_ALT = "2023-12-08", "2023-12-01"
EXTRA_READINGS: dict[str, list[tuple[str, list[Call]]]] = {
    # "Take dmitri's most urgent task": among dmitri's unfinished tasks (Backlog or In Progress) two are due
    # earliest (2023-11-30): 00000064 (Backlog, the upstream GT) and 00000009 (In Progress). Either is accepted.
    "project_management/075": [("most-urgent tie: In Progress task 00000009 (same due date as GT's 00000064)", [
        Call("project_management.update_task",
             {"task_id": "00000009", "field": "assigned_to_email", "new_value": "aisha.chen@atlas.com"})])],
}


def parse_gt(outcome: str) -> list[tuple[str, dict]]:
    """Same grammar upstream uses (src/evals/actions.py:27-59): a list of `tool.func(k="v", ...)` strings."""
    calls = []
    for s in ast.literal_eval(outcome):
        node = ast.parse(s, mode="eval").body
        parts, f = [], node.func
        while isinstance(f, ast.Attribute):
            parts.append(f.attr)
            f = f.value
        parts.append(f.id)
        parts.reverse()
        if parts[-1] == "func":
            parts = parts[:-1]
        calls.append((".".join(parts), {k.arg: str(ast.literal_eval(k.value)) for k in node.keywords}))
    return calls


@functools.lru_cache(maxsize=None)
def all_tasks() -> dict[str, dict]:
    out = {}
    for f in IN_SCOPE_FILES + tuple(EXCLUDED_FILES):
        path = WB_ROOT / f"data/processed/tasks_and_outcomes/{f}_tasks_and_outcomes.csv"
        with open(path, newline="") as fh:
            for i, r in enumerate(csv.DictReader(fh)):
                tid = f"{f}/{i:03d}"
                out[tid] = {"id": tid, "file": f, "row": i, **r,
                            "gt_calls": [Call(t, a) for t, a in parse_gt(r["outcome"])]}
    return out


def in_scope_ids() -> list[str]:
    return [t for t, r in all_tasks().items() if r["file"] in IN_SCOPE_FILES]


def task(tid: str) -> dict:
    return all_tasks()[tid]


def gt_calls(tid: str) -> list[Call]:
    return [Call(c.tool, dict(c.args)) for c in task(tid)["gt_calls"]]


def accepted_readings(tid: str) -> list[tuple[str, list[Call]]]:
    """Call lists, besides the upstream GT, whose end state is also a correct outcome."""
    out = list(EXTRA_READINGS.get(tid, []))
    gt = gt_calls(tid)
    if "next Friday" in task(tid)["task"] and any(
            c.tool == "project_management.create_task" and c.args.get("due_date") == NEXT_FRIDAY_GT for c in gt):
        alt = [Call(c.tool, {**c.args, "due_date": NEXT_FRIDAY_ALT})
               if c.tool == "project_management.create_task" and c.args.get("due_date") == NEXT_FRIDAY_GT else c
               for c in gt]
        out.append(("'next Friday' read as Friday 2023-12-01 (the coming Friday)", alt))
    return out


def statement(tid: str) -> str:
    """What the agent sees: upstream's datetime prefix (src/evals/inference.py:276-281) + the task text."""
    return ("Today's date is Thursday, 2023-11-30 and the current time is 00:00:00. Remember the current date and "
            "time when completing tasks. Meetings must not start before 9am or end after 6pm.\n\n" + task(tid)["task"])


def wb_path(*parts: str) -> pathlib.Path:
    return WB_ROOT.joinpath(*parts)
