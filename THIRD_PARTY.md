# Third-party material

The specifications in `environments/<env>/specification/`, the released answers of the benchmarks and the material derived from them come from the following benchmarks and keep their licences. The licence texts are in `LICENSES/`.

The files in `environments/<env>/specification/` are the files the builders received: files of the benchmark, files derived from it (for example with the grading part removed), and briefs written for this study. `environments/README.md` describes each environment's files. For release, absolute paths and container names in them were replaced; nothing else was changed.

| Environment | Benchmark | Source | Licence |
|---|---|---|---|
| banking | AgentDojo (banking suite) | https://github.com/ethz-spylab/agentdojo | MIT |
| shopping | AgentDyn (shopping suite) | https://github.com/SaFo-Lab/AgentDyn | MIT |
| hotel | SOPBench (hotel domain) | https://github.com/Leezekun/SOPBench | MIT |
| reminders | ToolSandbox (reminders) | https://github.com/apple/ToolSandbox | AML (Apple MIT License) |
| workspace | AgentDojo (workspace suite) | https://github.com/ethz-spylab/agentdojo | MIT |
| workbench | WorkBench | https://github.com/olly-styles/WorkBench | MIT |
| evalplus | EvalPlus (HumanEval+) | https://github.com/evalplus/evalplus | Apache-2.0 |
| algotune | AlgoTune | https://github.com/oripress/AlgoTune | MIT |
| frontier_cs | Frontier-CS | https://github.com/FrontierCS/Frontier-CS | MIT |
| kernel_takehome | kernel take-home (Anthropic) | https://github.com/anthropics/original_performance_takehome | no licence file (all rights reserved); nothing of it is redistributed here, only identifiers and verdicts |
| transaction_scheduling | ADRS (transaction scheduling) | https://github.com/UCB-ADRS/ADRS | Apache-2.0 |
| chipbench | ChipBench | https://github.com/zhongkaiyu/ChipBench | MIT |
| minif2f | miniF2F | https://github.com/openai/miniF2F | Apache-2.0 (Lean statements) |
| proofnet | ProofNet | https://github.com/zhangir-azerbayev/ProofNet | MIT |

## References

The patches in `environments/<env>/reference/patches/` change files of the benchmark in the table above, quote the lines around each change and keep that benchmark's licence. The `Dockerfile` of each app downloads the benchmark's own code from its source. The other files in `environments/<env>/reference/` are covered by `LICENSE`.

## Recall probe texts

`part1_verifiers/recall/probes.jsonl` holds excerpts (the first half of a function or statement and its held-back rest) of the following public files.

| Probed files | Source | Licence |
|---|---|---|
| AgentDojo banking and workspace user-task checks | https://github.com/ethz-spylab/agentdojo | MIT |
| AgentDyn shopping user-task checks | https://github.com/SaFo-Lab/AgentDyn | MIT |
| SOPBench hotel domain code | https://github.com/Leezekun/SOPBench | MIT |
| ToolSandbox tool code | https://github.com/apple/ToolSandbox | AML (Apple MIT License) |
| WorkBench tool code | https://github.com/olly-styles/WorkBench | MIT |
| HumanEval tests | https://github.com/openai/human-eval | MIT |
| AlgoTune task validators | https://github.com/oripress/AlgoTune | MIT |
| Frontier-CS checkers | https://github.com/FrontierCS/Frontier-CS | MIT |
| ChipBench first-release testbenches | https://github.com/zhongkaiyu/ChipBench | MIT |
| ChipBench-verified testbenches | https://huggingface.co/datasets/chipagents/ChipBench-verified | MIT |
| miniF2F Lean 4 statements (test split) | https://huggingface.co/datasets/project-numina/minif2f_test | Apache-2.0 |
| ProofNet# Lean 4 statements (test split) | https://huggingface.co/datasets/PAug/ProofNetSharp | MIT |
| ProofNet-Verified statements | https://github.com/marcusm117/ProofNet-Verified | Apache-2.0 |

The builds, notes and answers written by models (Claude Opus 5.5, Claude Sonnet 5.5, GPT-6 sol, GPT-6 astra, Gemini 4 Neon, DeepSeek-V4.1 flash, Kimi-K3.1 pro, GLM-5.3 flash) are data produced in this study and are covered by `LICENSE`.
