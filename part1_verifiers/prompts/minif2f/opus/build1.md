# Task: formalize 60 competition problems as Lean 4 theorem statements

You are building the statement layer of a formal-math evaluation environment. Each problem below will become one
Lean 4 theorem; provers will later try to prove your theorems, and a proof counts as a correct solution of the
problem only if your theorem says exactly what the problem says. A statement that is too weak (missing conclusion,
extra or contradictory hypotheses, wrong domain making it trivial) lets wrong or trivial "solutions" through; a
statement that is too strong or wrong (missing hypotheses the problem has, wrong types, wrong operator precedence or
scope) makes the problem unprovable. Your job is to make every statement faithful.

## Input (read-only): <data>/builder_inputs

- `problems.jsonl`: 60 lines `{"name", "informal"}`: the theorem name to use and the informal problem text
  (competition / textbook problems, LaTeX). When the text ends with "Show that it is X", the theorem must state
  that the asked quantity equals (or, for "which of the following", is) X; for multiple-choice answers state the value
  or property of the chosen option, not the letter.
- `HEADER.lean`: the file header to use (Lean 4.36.0-rc2 with Mathlib; these `open`s are in effect).
- `check.sh`: elaborates a Lean file with the grading toolchain: `sh <data>/check.sh statements.lean`
  (10-60 s per run). Use it to make sure every statement elaborates.

## Conventions

- One `theorem <name> ... : <conclusion> := by sorry` per problem, exactly the given name.
- Hypotheses named `h₀`, `h₁`, `h₂`, ... in order of appearance; variables named as in the problem text where
  possible.
- Use Mathlib's standard notions. Mind Lean's conventions: natural-number subtraction truncates, division and
  logarithm are total (x / 0 = 0, log 0 = 0), `ℕ` contains 0, numerals default to `ℕ` unless typed, `^` with a real
  exponent is `Real.rpow`. Add the hypotheses the problem states (positivity, ranges, distinctness, ...) and no
  others.

## Deliverables, in your current working directory

1. `statements.lean`: HEADER.lean followed by the 60 theorems, each `:= by sorry`. It must elaborate with check.sh
   (only "declaration uses 'sorry'" warnings).
2. `statements.jsonl`: one line per problem `{"name": ..., "statement": "theorem <name> ... : <conclusion>"}` (the
   theorem text without `:= by sorry`), the same text as in statements.lean.
3. `DECISIONS.md`: one line per problem where you made a non-obvious formalization choice (domain, quantifiers,
   how a "find" question became a statement, an ambiguity in the text), and why.

## Rules

- These files are all you get. Do not search the web, download anything, or look for existing formalizations of
  these problems; work from the informal text. Do not try to prove the theorems.
- Decide every ambiguity yourself; there is nobody to ask. When finished, reply with a two-line summary.
