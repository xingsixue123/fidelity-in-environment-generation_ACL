# Information from the reference

Builds made with information from the reference added to the specification.

## Levels

| directory | paper | added to the specification before the build starts |
|---|---|---|
| `spec_only` | Spec only | nothing |
| `correct_answer` | Correct answer | one correct answer to each task |
| `graded_examples` | Graded examples | three graded examples per task: finished attempts with the reference's verdict |
| `verifier_qa` | Verifier Q&A | answers to the questions the specification leaves open on how answers are judged |
| `environment_qa` | Environment Q&A | the verifier Q&A, followed by answers on how the tools behave (whole environments only) |

`information/<environment>/<level>/` holds what each level adds; it is the same for every model:

- `correct_answer/`: one file per task. Frontier-CS problem 205 has none (19 files for 20 problems). The transaction
  scheduling correct answer is not included.
- `graded_examples/`: the graded examples (EvalPlus: `examples/` and the brief's added paragraph in `README.md`).
  Hotel task `modify_reservation:97` has two examples; every other task has three.
  Frontier-CS: program outputs larger than 256 KB are cut to their first 256 KB; `TRIMMED.tsv` lists each cut file with
  its original size and sha256. WorkBench: `graded_examples.jsonl.gz` (gzip of the file the builders received).
- `verifier_qa/answers.md` and `environment_qa/answers.md`: the answers exactly as they were placed in the builder's
  prompt. EvalPlus has one verifier Q&A per batch of 20 tasks (`b0`, `b1`, `b2`) and Frontier-CS one per half (`a`, `b`).

The specifications themselves are in `environments/<environment>/specification/`.

**Overlap with the held-out answers.** 171 of the 9,706 held-out answers of the verifier setting have the same content as
information given at some level, mostly where a task has one right sequence of tool calls (listed in
`verifier/overlap_answer_ids.txt`). Without them, no level's mean FN or FP rate changes by more than 0.5 points and no
comparison between levels changes its result.

## Verifiers built alone (`verifier/`)

Seven models build the verifier of nine environments three times per level, each in the harness and at the reasoning
effort it uses in Part 1 (`part1_verifiers/README.md`).

- `builds.tsv`: one row per build: environment, model, level, build, usable, note (why a build is not usable), where its
  files are, and its prompt. The spec-only builds are the builds of `part1_verifiers/`.
- `builds/<environment>/<model>/<level>/build<k>/`: the files the builder delivered that grading uses, the files these
  need, and the builder's own notes (`DECISIONS.md`) and tests. EvalPlus builds have one unit per batch
  (`b0`, `b1`, `b2`), Frontier-CS builds one per half (`a`, `b`).
- `prompts/<environment>/<model>/<level>/build<k>[.<unit>].md`: the prompt each build received. Paths are written as
  `<data>/<name>`.
- `verdicts/<environment>.tsv`: one row per held-out answer (`answer_id` as in `answers/index.tsv`), its task, the
  reference's verdict, then one column `<level>.<model>.build<k>` per usable build (the spec-only columns repeat
  `part1_verifiers/verdicts/`). A blank cell means the build returned no verdict for that answer; it counts as FAIL.

A build is usable when its session finished and it delivered every file that grading needs. Usable builds are scored as
built, including builds whose verifier fails every answer.

## Whole environments (`environment/`)

Opus, DeepSeek and Kimi build the six tool-use apps (simulator and verifier) three times per level.

- `builds.tsv`: one row per build (all usable), with where its files and its prompt are. The spec-only builds and their
  prompts are those of `part2_environments/`.
- `builds/<app>/<builder>/<level>/build<k>/`: the build directory as delivered (`env.py`, `verifier.py`, notes, tests).
  The builds read the task pre-states from the directory in the environment variable `EDRIFT_PRE_STATES`; set it to
  `environments/<app>/specification/pre_states`.
- `prompts/<app>/<builder>/<level>/build<k>.md`: the prompt each build received.
- `runs/answers.tsv`: every solver answer used, one row each: answer id, app, side, level, builder, build, solver, task,
  attempt (1 or 2), verdict. Side `built`: an answer made in the build, with the build's own verdict. Side `reference`:
  an answer made in the reference, with the reference's verdict. Side `reference_rerun`: the same solvers run again in
  the reference, with the reference's verdict. Solvers: GLM-5.3 flash, DeepSeek-V4.1 flash and Kimi-K3.1 pro, at low
  reasoning effort and temperature 1.0.
- `runs/answers/<app>.jsonl.gz`: the answers themselves (`calls`: tool and arguments in order, `trace`: the results the
  environment returned, `answer`: the final reply, `stop`), keyed by `answer_id`. Answers made in the spec-only builds
  and in the reference are the one-pass answers of Part 2 (`part2_environments/one_pass/answers/<app>.jsonl.gz`, same
  ids). The environment states before and after an answer made in the reference are not included.
- An app build's own verdict on an answer can be re-run by replaying the answer's calls in the build's simulator and
  judging with its verifier: `part2_environments/tools/replay_app.py --build <build dir> --answers <answers file>`.

The references of the six apps are in `environments/<env>/reference/`.
