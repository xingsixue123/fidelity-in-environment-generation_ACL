# Part 2: whole generated environments

Builders generate whole environments (simulator and verifier) from a specification. Solvers then work in each generated
environment and in the reference, once ("one pass") and over rounds of refinement against the environment's verdicts.
This folder holds the generated environments, the solvers' answers, and every verdict and score.

```
builds.tsv                                   one row per generated environment (72)
builds/<env>/<builder>/build<k>/             the 54 generated tool-use apps (6 apps x 3 builder models x 3 builds)
prompts/<env>/<builder>/build<k>.md          the prompt each of these builds received
prompts/continue_message.md                  the message that continued a build session (column `sessions` in builds.tsv)
one_pass/answers.tsv                         one row per answer of the one-pass comparison, with its verdicts
one_pass/answers/<env>.jsonl.gz              the answers themselves
one_pass/prompts/                            the solver prompts of EvalPlus and transaction scheduling
refinement/runs.tsv                          one row per refinement run (72)
refinement/hotel/...                         Hotel runs: episodes, notes and verdicts of rounds 1-10
refinement/transaction_scheduling/...        transaction-scheduling runs: submissions 1-10 and their grades
tools/replay_app.py                          re-scores answers with a generated app (its own simulator and verifier)
```

Environment names: `banking`, `shopping`, `hotel`, `reminders`, `workspace`, `workbench` (the six tool-use apps),
`evalplus`, `transaction_scheduling`. Builder and solver names: `opus`, `deepseek`, `kimi`, `glm`; the exact model strings
are given in the tables. The specification of every environment is in `environments/<env>/specification/`.

## Generated environments

Each of three builder models (Claude Opus 5.5, DeepSeek-V4.1 flash, Kimi-K3.1 pro) builds each of the eight environments
three times: 72 generated environments. `builds.tsv` lists each one with its path, the builder's model string, reasoning
effort, interface (Claude Code or Codex CLI), time limit per session, number of sessions, and its prompt. A build with
more than one session was continued, in the same session, with `prompts/continue_message.md`.

- **Tool-use apps** (`builds/<env>/<builder>/build<k>/`): `env.py` (the simulator: `Env.reset(task_id)`,
  `Env.call(tool, args)`, `Env.state()`), `verifier.py` (`verify(task_id, pre, post, trace, answer)` returning PASS or
  FAIL), `DECISIONS.md` (the builder's record of its interpretation choices), and the builder's own tests and helper
  scripts as it left them. Some builds split their code over further modules (for example `task_data.py`).
- **EvalPlus and transaction scheduling**: the builder writes only the verifier (a test suite, an evaluator), so these
  18 builds are the verifier builds of Part 1; `builds.tsv` points to them in `part1_verifiers/builds/`.

**Paths.** The builder prompt asked each build to read the task pre-states from a default absolute path, so the builds
hard-code one. All absolute paths in builds, prompts, answers and notes were relocated to `<data>/<last component>`
(for example `<data>/pre_states`); in the refinement sessions, `<data>` is the session's input directory and `<workdir>`
its working directory. Nothing else in the model-written files was changed. The builds read the pre-states from the
environment variable `EDRIFT_PRE_STATES`; set it to `environments/<env>/specification/pre_states`
(`tools/replay_app.py` does this).

**References.** The references of the six tool-use apps are in
`environments/<env>/reference/`. Their verdicts and scores are given as data: the `reference_verdict` and score columns
below.

## One pass (`one_pass/`)

Three solver models answer every task twice in the reference environment and twice in each generated environment,
without feedback: `glm-5.3-flash`, `deepseek-v4.1-flash` and `kimi-k3.1-pro:standard`, at low reasoning effort and
temperature 1.0. Banking and Shopping use their user tasks, Hotel every third of its 195 tasks (65), the other
environments all their tasks.

`answers.tsv`: one row per answer, 17,100 in total (1,710 made in the reference environments, 15,390 in the 72 generated
environments).

| column | meaning |
|---|---|
| `answer_id` | id of the answer in `answers/<env>.jsonl.gz` |
| `side` | `reference` (made in the reference environment) or `generated` (made in the build `builder`/`build`) |
| `task`, `solver`, `run` | task id of the specification, solver model string, 1 or 2 |
| `reference_verdict` | the reference's verdict on the answer (PASS / FAIL) |
| `self_judged_verdict` | the generated environment's own verdict on the same answer (generated side only) |
| `reference_score`, `self_judged_score` | transaction scheduling only: 10^6/(1+total makespan) as that environment reports it, when its verdict is PASS (valid) |
| `part1_answer_id` | the answer's id in the held-out pool of Part 1 (`answers/index.tsv`), if it is also in that pool |

`answers/<env>.jsonl.gz` holds the answers. In the apps an answer is one episode: `calls` (tool and arguments, in
order), `answer` (the final reply), `trace` (the results the environment returned) and `stop` (`answered`, or
`max_steps` after 15 model turns in Banking and 20 in the other apps). The solver's system message is the task's
`assistant_instructions` (Hotel) or the specification's `system_prompt.txt`; its user message is the task's
`user_prompt`, in Hotel followed by `(Details I can give you: <user_known_information as JSON>)` when the task has
such information; its tools are those of
`tools.json`. In EvalPlus and transaction scheduling an answer is one program written from the task alone (`code`: the
largest Python code block of the reply; `has_code`: whether the reply had one), from the single user message in
`prompts/evalplus.jsonl` (per task) or `prompts/transaction_scheduling.md`.

## Test-time refinement (`refinement/`)

Solvers refine against one environment's verdicts over rounds, in Hotel and transaction scheduling. Each of three
solver models refines against each of the nine generated environments (three per builder model) and, in three
independent runs, against the reference: 36 runs per environment. A session that ended early was resumed or run again.
`runs.tsv` lists every run with the solver's model string, reasoning effort, temperature and interface, and the
learner's (Hotel).

**Hotel** (`hotel/<solver>/<environment>/<build or run>/round_<KK>/`). A round attempts the 65 tasks of the one-pass
comparison, each in a fresh session, and the run's environment judges each episode PASS or FAIL. After each round, a
learner session of the same model reads the round's episodes with these grades and writes experience notes of at most
800 words, which every session of the next round receives; round 1 has none.

- `round_<KK>/episodes.jsonl.gz`: the 65 episodes of the round (`calls`, `answer`, `trace`, `stop`);
  `round_<KK>/notes.md`: the notes the round's sessions received (empty in round 1).
- `hotel/verdicts.tsv` (one file for all runs): one row per episode (solver, environment, run, round, task): `self_judged_verdict` (the run's environment; the grade the learner saw) and
  `reference_verdict`. In runs against the reference both are the reference's.
- `hotel/prompts/`: the Opus solver ran in Claude Code with `opus_solver_prompt.md` and a task file per episode
  (`opus_solver_TASK_example.md`: the task's instructions, the notes, the tools through a command-line client, and the
  user's message). DeepSeek and Kimi ran through the chat API with tool calls; their system message is the task's
  instructions followed by `## Experience notes (from earlier sessions on these tasks)` and the notes. The learner ran
  with `learner_prompt.md` and `learner_LEARNER_example.md` (the version after round 1; the round numbers change).

**Transaction scheduling** (`transaction_scheduling/<solver>/<environment>/<build or run>/`). One session per run
submits one program per round; the run's environment grades each submission, and the session sees the grade before
its next submission.

- `submission_<KK>/candidate.py` (in each run's folder): the submitted program; `submission_<KK>/feedback.txt`: the grade the session saw.
- `transaction_scheduling/scores.tsv` (one file for all runs): one row per submission: `self_judged_*` (the run's environment, as the session saw it) and `reference_*`
  (the reference's grading of the same program). A score counts only when the program is valid; an invalid program
  scores 0. For runs against the reference both columns are reference gradings, made separately; the programs are
  randomized, so two gradings can differ slightly.
- Three Kimi sessions stopped submitting early, after 8 (`kimi/opus/build1`), 4 (`kimi/deepseek/build1`) and 7
  (`kimi/kimi/build1`) submissions.

## Re-scoring with the generated apps (`tools/replay_app.py`)

The tool replays each answer's tool calls in a build's simulator and judges the result with the build's verifier; this
is how the self-judged verdicts were computed. A build is model-written code; run it in a container if in doubt.

```bash
python3 part2_environments/tools/replay_app.py --build part2_environments/builds/hotel/kimi/build2 \
    --answers part2_environments/one_pass/answers/hotel.jsonl.gz --out hotel_kimi_build2.tsv
```
