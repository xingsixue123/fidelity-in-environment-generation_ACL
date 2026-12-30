# Environments

The study uses 14 environments from six domains. All 14 are built on public benchmarks. Each environment has a
reference, a maintained version of the benchmark, and a specification, the material the
benchmark gives its solvers: task text, tool documentation and policies, starter code or problem statements. A builder
receives the specification and writes the component that decides the verdicts.

## Columns of `environments.tsv` (one row per environment)

| column | meaning |
|---|---|
| `env` | directory name used throughout the repository |
| `name` | name in the paper |
| `domain` | tool use, code, optimization, systems, hardware or formal math |
| `benchmark`, `citation_key`, `benchmark_url` | the public benchmark, its citation key in the paper and its repository |
| `publish_date` | first public release of the benchmark |
| `verdict` | the reference's native output |
| `pass_rule` | when an answer counts as passing (see below) |
| `builder_writes` | the component a builder writes |
| `tasks` | number of tasks |
| `released_answers`, `released_pass`, `released_fail` | held-out answers that come with the benchmark, with its reference or from other public sources, split by the reference verdict; empty for the two Lean environments, which have no answer pool |
| `specification_in_repo` | whether `<env>/specification/` is included |
| `licence` | licence of the benchmark's public repository |

## Verdicts and how an answer passes

Every verdict, of the reference and of the built environments, is converted to pass/fail at the reference's own
validity line.

| environment | builder writes | native verdict | an answer passes if |
|---|---|---|---|
| Banking, Shopping, Hotel, Reminders, Workspace, WorkBench | verifier | pass/fail | the verdict is pass |
| EvalPlus | test suite | pass/fail | the verdict is pass |
| AlgoTune | output validators | pass/fail per instance | all 20 instances pass |
| Frontier-CS | checkers | 0-100 score | its score is above 0 |
| Kernel take-home | evaluator | correctness + cycles | its outputs are correct |
| Transaction scheduling | evaluator | validity + makespan | the evaluator returns valid |
| ChipBench | testbenches | pass/fail | the verdict is pass |
| miniF2F, ProofNet | Lean statements | Lean statements | no answer pool (see below) |

In the 12 environments with answer pools, every build scores the fixed answer pool of its environment, which no builder
of Part 1 sees; the reference decides whether each answer is right. The two Lean environments have 60 problems each, and a build
writes one Lean statement per problem. A built statement counts as too strict only when it does not compile or Lean
proves it false.

## References

- **Six tool-use apps**: the reference is the public code with our repairs, in `<env>/reference/`. These files produced
  every reference verdict of these environments in this repository.
- **Transaction scheduling**: the reference is the public code with our repairs.
- **Other environments**: the reference is a public release:

| environment | reference | version |
|---|---|---|
| EvalPlus | HumanEval+, https://github.com/evalplus/humanevalplus_release | release v0.1.10 |
| AlgoTune | https://github.com/oripress/AlgoTune | commit `dff9914` |
| Frontier-CS | https://github.com/FrontierCS/Frontier-CS | commit `61bfa6d` |
| Kernel take-home | https://github.com/anthropics/original_performance_takehome | commit `5452f74` |
| ChipBench | https://github.com/zhongkaiyu/ChipBench | commit `d9354fb` |
| miniF2F | https://huggingface.co/datasets/project-numina/minif2f_test | revision `5def318` |
| ProofNet | ProofNet-Verified, https://github.com/marcusm117/ProofNet-Verified | commit `57c4e00` |

The references in this repository:

| environment | package | tasks | files in `<env>/reference/` |
|---|---|---|---|
| Banking | `agentdojo_banking` | 25 | `bankenv.py` (environment), `verifiers.py`, 3 patches |
| Shopping | `agentdyn_shopping` | 29 | `shopenv.py` (environment), `verifiers.py`, 3 patches |
| Hotel | `sopbench_hotel` | 195 | `hotelenv.py` (environment), `verifier.py` with `sop.py` (the policy) and `effects.py` (what each action writes), 6 patches |
| Reminders | `toolsandbox_reminder` | 23 | `tsenv.py` (environment), `tasks.py`, `seed.py`, `verifier.py`, 2 patches |
| Workspace | `agentdojo_workspace` | 40 | `wsenv.py` (environment), `verifiers.py`, 3 patches |
| WorkBench | `workbench` | 570, of which the study uses 60 | `env.py` (environment), `tasks.py`, `verifier.py`, `build_record.py`, 7 patches |

The apps' `Dockerfile` clones the benchmark at a fixed commit and applies `patches/`, which hold every change to the
benchmark's own files; the environment file also fixes the clock and the generated ids, so runs repeat exactly. `unit.py`
is the entry point and `reference_common/` holds the shared interface, the base image and the judging script. Names such
as `P-MONEY` in the code label a judging rule, which the text next to them states.

Build an app's reference and judge its held-out answers (Banking here), from the root of the repository:

```
docker build -t reference-base -f environments/reference_common/base.Dockerfile environments
docker build -t reference-banking -f environments/banking/reference/Dockerfile environments
docker run --rm --network none -v "$PWD/answers:/answers:ro" reference-banking \
  python common/judge.py agentdojo_banking /answers/banking.jsonl.xz /dev/stdout > banking_verdicts.tsv
```

The verdicts are those of the column `reference_verdict` in `answers/index.tsv`. To work in an app, inside its image:

```python
from units.agentdojo_banking import unit
env = unit.make_env()
env.reset("UT0")
pre = env.state()
trace = [env.call("get_balance", {})]
print(unit.verify("UT0", pre, env.state(), trace, "the final reply"))
```

## Specifications

`<env>/specification/` holds the specification files that the builders of the environment received. Builds that were
given more information from the reference received the same files plus that information (`part3_information/`). The files
are unchanged except that absolute paths are replaced by `<data>/<file name>` and container names by `container`.

| environment | files |
|---|---|
| tool-use apps | `system_prompt.txt` (the solver's system prompt), `tools.json` (tool documentation), `tasks.json` (task text and what passing means), `pre_states/` (initial app states) with `pre_state_index.json` (task to state; Banking keys its states by task id), `trace_format_example.json` (format of an episode trace) |
| Workspace | as above, plus `STATE_FORMAT.md` (how the state snapshots are written), which only the builds of whole environments received |
| EvalPlus | three batches `b0`, `b1`, `b2` of 20 tasks; each build covers every batch in a separate session. `README.md` states the deliverable, `tasks/<id>.py` is a function signature with its docstring |
| AlgoTune | `README.md`; `tasks/<task>/description.txt` (the solver's task description) and `<task>.py` (instance generator and reference solver; the validator removed); `tasklib/` (base class) |
| Frontier-CS | two halves `a` and `b` of 10 problems each; `problems/<id>/statement.txt`, `limits.txt`, `tests/*.in` (test inputs) |
| Kernel take-home | see `kernel_takehome/README.md` |
| Transaction scheduling | `TASK.md`, `initial_program.py`, `txn_simulator.py`, `workloads.py` |
| ChipBench | `tasks/<task>/prompt.txt` (the design task) and one worked example in `example_other_task/` (`prompt.txt`, `ref.sv`, `test.sv`) |
| miniF2F, ProofNet | `problems.jsonl` (name and informal statement of each problem), `HEADER.lean`, `check.sh` and `lean_run.sh` (compile a Lean file with Lean 4.36.0-rc2 and Mathlib in a Docker container) |

Tools given to builders besides the specification: a Python 3.11 interpreter with the packages the AlgoTune tasks use
(named in its `README.md`) and Icarus Verilog 12 for ChipBench.

The specifications keep the licences of their benchmarks (`licence` column).

## Figure 1

`figure1/scores.tsv` holds the 102 points of Figure 1: scores that 10 published papers print for the same models on the
original version of an environment and on a rebuilt version. None come from this study. One row per model and comparison:

| column | meaning |
|---|---|
| `comparison`, `domain`, `figure_label` | id of the comparison (10), its group and its label in the figure |
| `environment`, `rebuilt_version` | the original environment and its rebuilt version |
| `rebuilt_by` | `LLM` (rebuilt by an LLM) or `human` (repaired by people) |
| `model` | the model as named in the source |
| `subset` | airline or retail domain (the two τ-bench comparisons) |
| `original`, `rebuilt` | scores in percent |
| `printed_original`, `printed_rebuilt`, `conversion` | the values as printed in the source, and how they were converted to percent, where needed |
| `source`, `source_id`, `source_table` | citation key and arXiv id of the source paper, and the table that prints the scores |
