# Drift in Environment Generation

Code and data for the paper on how faithful environment generation is. LLM agents are evaluated and trained in
environments that turn their attempts into verdicts, and building these environments is increasingly done by agents.
For each of 14 environments built on public benchmarks, we take a maintained version of the benchmark as the
**reference** (a public release for seven environments and, for the other seven, the public code with our repairs) and
call any difference from its verdicts **drift**. Eight builder models build each
environment from its specification alone; their builds judge 13,409 held-out answers that none of these builders sees.

This repository holds the specifications, references, prompts, builds and answers of the study, and the verdicts of the
builds and of the reference on the answers.

## Layout

| path | content |
|---|---|
| `environments/` | the 14 environments: `environments.tsv` (one row each), the specification each builder received, the references of the six tool-use apps, and the published scores plotted in Figure 1 |
| `answers/` | the 13,409 held-out answers and their reference verdicts |
| `part1_verifiers/` | verifiers built from the specification alone: 336 builds (8 models x 14 environments x 3), their prompts and verdicts, the Lean results, the verdicts of earlier versions and the recall probe |
| `part2_environments/` | generated environments: 72 builds (54 tool-use apps with simulator and verifier; the 18 EvalPlus and transaction-scheduling builds are Part 1 verifiers), the one-pass answers and verdicts, and 72 refinement runs |
| `part3_information/` | builds made with information from the reference added to the specification: verifiers (`verifier/`), whole environments (`environment/`) and the information itself (`information/`) |

Each folder has a README that describes its files and columns.

## Re-run

- **References**: `environments/README.md` says how to build and run the references of the six tool-use apps and where to
  find the seven public ones.
- **Generated apps** (Parts 2 and 3): `part2_environments/tools/replay_app.py` replays an answer's tool calls in a
  build's own simulator and judges the result with its verifier.
- **Generated verifiers** (Part 1): every usable build is released as delivered, with the files its scorer reads
  (`part1_verifiers/README.md`); its verdict on every held-out answer is in `part1_verifiers/verdicts/`.
- **New builds**: every builder prompt is released (`prompts/`), with each model's harness and reasoning effort in
  `part1_verifiers/README.md` (Parts 1 and 3) and per build in `part2_environments/builds.tsv`, and the specification
  in `environments/<env>/specification/`.

## Not included

- Kernel take-home: its repository has no licence file, so its code and solutions are not redistributed. Its answer ids,
  build status and verdicts are included.
- Transaction scheduling: the evaluator and the correct answer (Part 3). Its answers and verdicts are included.
- Absolute paths in prompts, builds and logs are replaced by `<data>/`.

## Licence

MIT for the code and the data produced in this study (`LICENSE`). Material from the benchmarks keeps its licence
(`THIRD_PARTY.md`, texts in `LICENSES/`).
