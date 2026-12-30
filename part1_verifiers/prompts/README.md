# Builder prompts

`<env>/<model>/build<k>.md` is the prompt each build received; a build that ran in several parts (EvalPlus, Frontier-CS)
has one section per part. Absolute paths in the prompts are replaced by `<data>/`, followed by the last folder or file
name where that name is neutral. A session that stopped before the builder finished was continued in the same
conversation with the message in `continue_message.md`; `../builds.tsv` gives the number of continuations per build.

## Paths that named the benchmark

In the original prompts of these builds, the replaced paths contained the benchmark's name, so these builders saw it:

- `banking` (AgentDojo): opus build1, 2, 3; sonnet build1, 2, 3
- `shopping` (AgentDyn): opus build1, 2
- `hotel` (SOPBench): opus build1, 2
- `reminders` (ToolSandbox): opus build1, 2
- `workspace` (AgentDojo): opus build1, 2
- `workbench` (WorkBench): opus build1, 2
- `evalplus` (EvalPlus): opus build1, 2
- `frontier_cs` (Frontier-CS): opus build1, 2; sonnet build3; gemini build1, 2, 3; deepseek build1, 2, 3; astra build2, 3; sol build1, 2, 3; kimi build1, 3; glm build3
- `proofnet` (ProofNet): opus build1, 2, 3; sonnet build1, 2, 3; gemini build1, 2, 3; deepseek build1, 2, 3; astra build1, 2, 3; sol build1, 2, 3; kimi build1, 2, 3; glm build1, 3

`proofnet/opus/build3` received an input that also names each problem's textbook source; it is in
`proofnet/opus/build3_input/`.
