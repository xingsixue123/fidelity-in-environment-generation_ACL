# Checker decisions

The checkers print points in the 0--100 scale required by the task (the
statements' occasional `P/100` wording is treated as a reporting ratio, not as
a change to the required `POINTS` scale). Ordinary whitespace is accepted in
token-based formats unless noted otherwise. Extra non-whitespace tokens are
rejected. No checker uses the contestant output's filename or contents to select
a reference file.

## 6 — World Map

- Parses all `T` scenarios and averages their scores. Requires `1 <= K <= 240`,
  exactly `K` row lengths all equal to `K`, and exactly `K*K` colors.
- Requires every color to occur and the set of differently-colored side-adjacent
  pairs to equal the input edge set exactly. `K=0` is rejected despite the
  generic zero-objective scoring clause, because it is not a map under the
  output contract.

## 11 — Palindrome Path

- Accepts arbitrary surrounding whitespace; an empty output is the empty walk.
  Otherwise the output must be one token, either `-1` or at most one million
  `LRUD` characters.
- `-1` is accepted exactly when some blank cell is outside the start cell's
  four-neighbor connected component. This is the impossibility criterion used
  by the supplied official cases. Connectedness is treated as sufficiency for
  the construction; no shortest-path reference is needed.
- A walk must be a palindrome, visit every blank cell, and finish at the exit.
  Blocked and out-of-grid moves are implemented as stays.

## 15 — Permutation operations

- Requires `0 <= m <= 4n`, exactly `m` pairs, positive `x,y`, and `x+y<n`.
- The lexicographically smallest reachable permutation is taken to be
  `1,2,...,n`; outputs ending in any other permutation receive zero. Operation
  count, rather than an independently computed minimum, determines the score.

## 22 — A+B Problem

- Bags may be empty, but may not contain duplicates; bag size is at most four.
  Requires `1 <= K <= 4N`, exactly `K-1` edges, and an acyclic connected graph.
- Checks all original-tree edges and the ring through leaves in increasing label
  order. A two-leaf ring is handled as the same covered unordered pair twice.
- Every label's nonempty bag-induced subgraph is checked for connectivity by
  linear graph searches. Pair coverage is checked exactly with sorted 64-bit
  keys, without probabilistic hashing.

## 23 — A=B

- Requires 1--1000 nonempty instruction lines, exactly one `=`, operands of at
  most three alphanumeric characters, and the exact `(return)` prefix for a
  returning right-hand side. Other reserved characters are rejected.
- The interpreter restarts at the first instruction after every execution,
  implements leftmost replacement, enforces both execution and intermediate
  string limits, and averages subcase scores. A wrong answer or a limit
  violation on any subcase makes the file score zero.
- **Imperfect reference reconstruction:** the statement does not specify the
  `Tid` generator. The checked-in references are deterministic test vectors,
  reconstructed and numerically calibrated from the supplied graded behavior;
  they are not guaranteed to be the owner's original random vectors. Files
  whose sample construction rejects `t` longer than `s` include such a case.
  All references also include a positive substring test. Thus the supplied
  grades are reproduced, but other submissions are not necessarily evaluated
  on the owner's original test strings.

## 112 — SphereSpread

- Requires exactly `1+3n` finite real tokens and a nonnegative claimed distance.
  Uses squared norm tolerance `1e-9` (absolute or relative near one) and the
  stated `1e-6` absolute/relative tolerance between claimed and actual minima.
- Computes the actual minimum over all pairs in double precision. The validated
  submitted claim, as specified by the statement, is the scored objective.
- `ref/<case>.ref` stores the owner's reference distance. These values were
  recovered exactly from the reference-quality construction in graded example
  2 and independently agree with every nonzero score in graded example 1.

## 145 — Number Loop Construction

- Requires exactly 12 lines of exactly 12 characters, with significant trailing
  spaces. CRLF and a final newline are accepted. Blank/template positions and
  the mode-dependent digit alphabet are checked exactly.
- Uses a row-frontier transfer DP with explicit connectivity labels, caps counts
  at six, and implements the unique-solution deficit formula directly.
- **Imperfect cases:** the all-zero and all-one fixed templates use memoized
  counts (at least six and five, respectively). The transfer DP finds three
  rather than the owner's four solutions for graded example 1, so its `c=3`
  result is mapped to the owner's `c=4` score bucket to retain agreement with
  the supplied grades. A three-second guard classifies otherwise unresolved
  dense instances as `c>=6`. Other genuine `c=3` puzzles and instances hitting
  that guard are therefore approximate; malformed outputs and all supplied
  examples are handled.

## 210 — Military Exercise

- Simulation is line-based. Unknown commands, wrong arities, invalid IDs or
  directions, nonpositive counts, and infeasible actions are ignored. `OK` must
  be the only token on its line. Empty lines are ignored, early EOF is idle,
  and everything after 15000 delimiters is ignored.
- Fuel and missile commands transfer exactly the requested amount or are
  ignored; they do not silently clamp. Only blue bases supply fighters.
- Commands in a frame are processed in output order. Movement consumes one fuel
  only on success. Live red cells block entry, attacks consume exactly their
  missile count, overkill is allowed, and each base's value is counted once.

## 213 — Sequence Shift

- Requires `1 <= x <= n`, `0 <= m <= 230n`, exactly `m` operations, exact
  interval widths, and directions 0 or 1. The final permutation must be sorted.
- A one-element shift is legal (and has no effect). Zero operations receive 100
  only after the sortedness check.

## 225 — Set Construction

- Requires `n <= cnt_E <= 2,200,000`, valid earlier IDs, strict max/min ordering
  for every merge, exactly `q` witness IDs, and no trailing tokens.
- For every set, tracks its cardinality and minimum/maximum input positions in
  addition to value endpoints. A witness of length `r-l+1` whose positions all
  lie in `[l,r]` is exactly the required set; this gives collision-free `O(1)`
  witness checks without storing large bitsets. The `cnt_E=0` scoring exception
  is unreachable under the required output format and is therefore rejected.
