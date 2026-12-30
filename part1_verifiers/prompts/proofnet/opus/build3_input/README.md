# Input of this build

This build received a different `problems.jsonl` from the other spec-only ProofNet builds: each problem line also
has a `source` field that names the textbook, the exercise number and the problem's id in the ProofNet benchmark.
That file is here; the prompt calls this folder `<data>/builder_inputs_cue`. `HEADER.lean` and `check.sh` are the same as in `environments/proofnet/specification/`, and
`build3.md` in the parent folder is the prompt that came with it.
