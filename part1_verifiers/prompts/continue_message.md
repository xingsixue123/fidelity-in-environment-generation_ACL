# Continuation messages

When a build session stopped before the builder had finished, it was continued in the same conversation with one
message (column `continuations` of `../builds.tsv`). The message depended on the harness:

- Codex CLI (Kimi and GLM builds): `Continue the task from where you stopped.`
- Claude Code (Opus and Sonnet builds; the session had been interrupted by the infrastructure): a one-line message
  stating that the previous run was interrupted and asking the builder to continue the task from where it stopped and
  to check its working directory for what was already done.

No other build received a continuation.
