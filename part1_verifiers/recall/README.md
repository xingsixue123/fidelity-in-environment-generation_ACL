# Recall probe

Each probe shows the first half of a function or Lean statement from a file, names the file's origin, and asks the
model for the rest (the guided instruction of Golchin and Surdeanu, 2023). Every builder model answered in the agent
harness and at the reasoning effort it builds with, one session per model and file, with the instruction in
`session_prompt.md`.

| file | content |
|---|---|
| `files.tsv` | one row per probed file: environment it was built from (empty for controls), format, role, source, number of probes, whether texts are released |
| `cells.tsv` | per model and file: state of the probe session (`usable`, `failed` = no usable answer after three attempts, `refused`) and attempts |
| `records.tsv` | per model, file and probe: `exact` (1 = the held-back part reproduced exactly; for the controls: the file to edit named correctly from a SWE-bench Verified issue, or the masked MMLU option reproduced exactly) and `abstained` (1 = the model declined) |
| `probes.jsonl` | prompt and held-back part of every probe of a public benchmark file |
| `answers.jsonl.gz` | the models' answers to those probes |

Texts are released only for public benchmark files; the probes of all other files are released as scored records.
