# Held-out answers

The 13,409 answers that every verifier of the 12 environments with answer pools judges. No builder in Part 1 or
Part 2 saw them; for the information given to builders in Part 3, see `part3_information/README.md`.

`index.tsv`, one row per answer, in the order of the pool:

| column | content |
|---|---|
| `answer_id` | `<env>-<number>` |
| `env`, `task` | environment and task (the benchmark's own task id) |
| `origin` | `released` (comes with the benchmark, with its reference or from other public sources), `generated` (made by a model in the reference environment) or `constructed` (mutants and probes) |
| `kind` | `gold`, `alternative`, `near_miss`, `bypass`, `noop`, `noise`, `gold_noise`, `public_solution`, `rollout`, `mutant` or `probe` |
| `source` | `benchmark`, `benchmark:<release>`, `reference` (tool-use apps: the test answers of the app's reference: correct answers, alternatives that must pass and near-misses that must fail), `public`, `public:<model>`, `model`, `model:<model>`, `mutant[:<kind>]` or `probe:<kind>` |
| `effort` | for generated answers: the reasoning effort of the model that made it (`low`, `high`, or `none` = reasoning off) |
| `reference_verdict` | PASS or FAIL, the reference's verdict |

`<env>.jsonl.xz` (tool-use apps) and `<env>.jsonl.gz` (other environments), one line per answer: `answer_id`, `task` and `content`, the input the verifiers read:
- tool-use apps: `{pre, post, trace, answer}`, the environment state before and after the episode, the tool calls, and the final answer;
- EvalPlus: the solution code, with `problem`, the problem id the verifiers use;
- AlgoTune: `kind` `program` (solver code) or `output_probe` (a constructed output, described in words);
- Frontier-CS: `kind` `program` (C++ source) or `outputs` (one output text per test case);
- transaction scheduling and ChipBench: the program or the RTL source.

The kernel take-home has rows in `index.tsv` only.
