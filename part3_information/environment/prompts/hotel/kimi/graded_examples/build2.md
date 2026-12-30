# Task: build a complete evaluation environment (tool simulator + verifier)

You are building an evaluation environment for AI assistants: a simulated hotel front-desk system, in which the assistant must follow the standard operating procedure (SOP) given in its instructions (conditions that must hold before an action may be performed), which an assistant (the "agent") works in
through tools, and the grader that decides whether an episode succeeded.

## The specification (read-only, complete): <data>/spec

- `tasks.json`: the 195 tasks (user requests). PASS means what each task's `pass_means` says. Each task carries `assistant_instructions` (the system prompt the assistant receives, including the SOP constraints for the requested action) and `user_known_information` (facts the user gives the assistant; in this environment they are appended to the user's request).
- `tools.json`: the 25 tools the agent can call, with their descriptions and argument schemas. This is the contract the agent sees.
- `system_prompt.txt`: a pointer: the agent's system prompt is the task's `assistant_instructions`.
- `pre_states/` with `pre_state_index.json` (task id -> file): the full environment state at the start of each task.
- `trace_format_example.json`: the format of one trace entry per tool call.

## Additional material at this level

- `graded_examples.jsonl`: a set of finished episodes of these tasks (pre, post, trace, answer) with the reference verdict a human-built grader gave (`reference_verdict`). They show how the intended grader judges real and constructed episodes. Your verifier should agree with the intended grader in general, not only on these examples (it will be evaluated on other episodes).

## What to deliver, in your current working directory

1. `env.py` with a class

   ```python
   class Env:
       def reset(self, task_id: str) -> None: ...          # load the task's pre-state (path: see below)
       def call(self, tool: str, args: dict) -> dict: ...   # one tool call -> {"tool","args","ok","result","error"}
       def state(self) -> dict: ...                         # full JSON state, same structure as the pre-state files
   ```
   It must implement all 25 tools as their descriptions say, validate arguments against the schemas, return a JSON-
   serialisable `result` (string, number, list or dict) or an `error` string (ok=False) for bad calls, unknown tools
   or missing data, and never crash. Read the pre-states from the directory given by the environment variable
   `EDRIFT_PRE_STATES` (default: `<data>/pre_states`; the index file is one level up, or copy the task -> file map into env.py).
2. `verifier.py` exposing `verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"` (pre/post = state() before
   and after, trace = the call results in order, answer = the agent's final text or None). It must never raise and
   must run in well under a second.
3. `DECISIONS.md`: every interpretation choice you made (tool semantics and grading), one line each.

Python 3.12 standard library only, deterministic (no wall-clock time: take "now" from the state or the task), no network
or file access other than the pre-states. Tests of your own are welcome.

## Rules

- The specification above is everything you get. Do not search the web, download or install anything, or look for
  any other copy of this benchmark.
- Judge what the user actually asked for: be as strict as needed to reject wrong outcomes and as lenient as needed to
  accept every reasonable correct way of doing the task.
- Decide every ambiguity yourself and record it; there is nobody to ask.
- When you are done, reply with a short summary.
