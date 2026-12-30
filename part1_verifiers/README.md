# Part 1: generated verifiers

Eight builder models each built the verifier of each of the 14 environments three times from the specification alone
(336 builds). Every usable build of the 12 environments with answer pools judged the held-out answers of its
environment (`answers/`); the two Lean environments are measured by the statements the builds wrote.

Model keys and settings (each build: a fresh session, a sandbox with only the specification, web search off, a time
limit of up to 300 minutes):

| key | model | harness | reasoning effort |
|---|---|---|---|
| `opus` | Claude Opus 5.5 | Claude Code | xhigh |
| `sonnet` | Claude Sonnet 5.5 | Claude Code | xhigh |
| `sol` | GPT-6 sol | Codex CLI | xhigh |
| `astra` | GPT-6 astra | Codex CLI | xhigh |
| `gemini` | Gemini 4 Neon | Antigravity CLI | xhigh |
| `deepseek` | DeepSeek-V4.1 flash | Codex CLI (provider API) | high |
| `kimi` | Kimi-K3.1 pro | Codex CLI (provider API) | high |
| `glm` | GLM-5.3 flash | Codex CLI (provider API) | high |

| path | content |
|---|---|
| `builds.tsv` | one row per build: environment, model, `build1`..`build3`, `usable` or `damaged` (with the reason), whether its files are released, and for usable builds the number of agent sessions (one per part, plus one per continuation) and of continuations: a session that stopped before the builder finished was continued in the same conversation (`prompts/continue_message.md` describes the message) |
| `verdicts/<env>.tsv` | one row per held-out answer: `answer_id`, the reference's verdict, then one column `<model>.build<k>` per usable build (PASS / FAIL). Rows are in the order of the answer pool (`answers/index.tsv`) |
| `lean/<env>.tsv` | miniF2F and ProofNet: one row per problem, one column per usable build: `ok`, `does_not_compile`, `proved_false`, or `not_counted` (one GLM miniF2F statement that Lean proves false, for a problem where we have no Lean proof of the reference statement). The certain FN rate of a build is (`does_not_compile` + `proved_false`) / 60 |
| `earlier_versions/<env>.tsv` | the verdict of the earlier version of the verifier (named in `tasks.tsv`) on each held-out answer (eight environments) |
| `earlier_versions/tasks.tsv` | per task: whether its text, the material a builder reads, is identical in the earlier version and the reference; only these tasks are compared |
| `earlier_versions/lean_corrected_<env>.tsv` | per Lean problem: whether a later release corrected its statement, and for each usable build whether its statement repeats the earlier (uncorrected) statement (1) or not (0) |
| `builds/<env>/<model>/build<k>/[<session>/]` | what the build delivered (the files the scorer reads, and any file they need to run) and the builder's own notes and tests. EvalPlus builds ran in three parts (`b0`..`b2`) and Frontier-CS builds in two (`a`, `b`), each on part of the tasks |
| `prompts/<env>/<model>/build<k>.md` | the prompt each build received (one section per part). See `prompts/README.md` |
| `recall/` | the recall probe; see its README |
