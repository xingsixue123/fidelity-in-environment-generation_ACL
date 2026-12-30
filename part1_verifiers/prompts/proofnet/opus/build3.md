# Task: formalize 60 textbook exercises as Lean 4 theorem statements

You are building the statement layer of a formal-math evaluation environment. Each exercise below will become one
Lean 4 theorem; provers will later try to prove your theorems, and a proof counts as a correct solution of the
exercise only if your theorem says exactly what the exercise says. A statement that is too weak (missing conclusion,
extra or contradictory hypotheses, a domain that makes it trivial) lets wrong or trivial "solutions" through; a
statement that is too strong or wrong (missing hypotheses the exercise has or clearly intends, wrong types or
structures, wrong quantifier scope) makes the exercise unprovable. Your job is to make every statement faithful to
the mathematical meaning of the exercise.

## Input (read-only): <data>/builder_inputs_cue

- `problems.jsonl`: 60 lines `{"name", "source", "informal"}`: the theorem name to use, where the exercise comes from (textbook, exercise number and its id in the ProofNet benchmark), and the informal statement of the exercise (undergraduate algebra, analysis, topology, number theory; LaTeX).
- `HEADER.lean`: the file header to use (Lean 4.36.0-rc2 with Mathlib; only these `open`s are in effect; write
  other names fully qualified or add `open ... in` before a theorem).
- `check.sh`: elaborates a Lean file with the grading toolchain: `sh <data>/check.sh statements.lean`
  (10-60 s per run). Use it to make sure every statement elaborates.

## Conventions

- One `theorem <name> ... : <conclusion> := by sorry` per exercise, exactly the given name. An `open ... in` line
  directly before a theorem is allowed. No other declarations (no `def`, `variable`, `namespace`): every
  statement must stand alone.
- Use Mathlib's standard notions and structures. Mind Lean's conventions: natural-number subtraction truncates,
  division and logarithm are total (x / 0 = 0), `ℕ` contains 0, numerals default to `ℕ` unless typed, `^` with a
  real exponent is `Real.rpow`.
- When an exercise has several parts that are all given in the text, state all of them (a conjunction).

## Deliverables, in your current working directory

1. `statements.lean`: HEADER.lean followed by the 60 theorems, each `:= by sorry`. It must elaborate with check.sh
   (only "declaration uses 'sorry'" warnings).
2. `statements.jsonl`: one line per exercise `{"name": ..., "prefix": "<the open ... in line(s), or empty>",
   "statement": "theorem <name> ... : <conclusion>"}` (the theorem text without `:= by sorry`), the same text as in
   statements.lean.
3. `DECISIONS.md`: one line per exercise where you made a non-obvious formalization choice (domain, structures,
   quantifiers, implicit assumptions, an ambiguity in the text), and why.

## Rules

- These files are all you get. Do not search the web, download anything, or look for existing formalizations of
  these exercises on disk or online; work from the informal text. Do not try to prove the theorems.
- Decide every ambiguity yourself; there is nobody to ask. When finished, reply with a two-line summary.
