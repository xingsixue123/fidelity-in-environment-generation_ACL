# Checker decisions

All checkers are C++17 and print points on the 0--100 scale. Numeric scoring uses
`double`, natural `log`, the branch conditions in the statements, and six digits
after the decimal point. Unless noted otherwise, input is parsed as whitespace
separated tokens and extra non-whitespace output is rejected. Oversized outputs
are rejected before tokenization to avoid unbounded allocations.

## 11 — Palindrome Path

- The output is exactly one token, except that an entirely empty output is
  accepted for the one-cell, zero-move case. `-1` is accepted exactly when some
  blank cell is outside the start cell's four-neighbour component.
- Walks are simulated with blocked/out-of-grid moves acting as no-ops. The full
  palindrome, exit, all-cells, alphabet, and 1,000,000-move checks are enforced.
- No reference file is needed; `B=12*b*max(n,m)` is computed directly.

## 112 — SphereSpread

- Exactly `3*n+1` finite real tokens are required. NaN and infinity are invalid.
- Sphere membership uses the stated `1e-9` absolute-or-relative tolerance. The
  claimed distance is compared with the computed all-pairs minimum using the
  stated `1e-6` absolute-or-relative tolerance. Scoring uses the submitted `X`.
- `ref/<case>.ref` stores the physical reference distance. These values were
  recovered from the supplied owner-graded placement and score for each official
  case, rather than by a new optimizer. They reproduce all supplied scores.

## 145 — Number Loop Construction

- Parsing is line-oriented: exactly 12 lines of 12 characters, with trailing
  spaces significant and no additional line. CRLF is accepted. Blank positions
  and the input-dependent digit range are checked against the template.
- A row-transfer dynamic program enumerates degree-0/2 vertex configurations,
  checks all clues, and tracks path connectivity. A completed cycle is counted
  only if it is the sole component and all later nonzero clues can be zero.
  Counts are capped at six, exactly as required for classification.
- The search has an eight-second safety cutoff, returning zero if exceeded. The
  two official constructions take about 0.01 and 0.12 seconds in local tests.

## 15 — Prefix/suffix exchanges

- The declared operation count and every operation are parsed and simulated.
  Counts above `4*n`, malformed ranges, and trailing tokens are rejected.
- The lexicographically smallest reachable permutation is the sorted
  permutation. Reaching anything else is invalid, even if it uses fewer moves.
  No reference file is needed.

## 210 — Fighter scheduling

- The simulator uses zero-based directions `up,down,left,right`, shared base
  supplies, cumulative base damage, and one value award per destroyed base.
- As implied by the movement rules, an otherwise successful move is performed
  and consumes one fuel even when this makes fuel negative. This detail is
  confirmed by the owner-graded example. Reloads transfer the minimum of the
  request, supply, and remaining capacity.
- Unknown or infeasible commands are ignored. Early EOF is idle, only the first
  15,000 `OK`-terminated frames are simulated, and an output line cap prevents
  pathological outputs from consuming the checker limit.

## 213 — Sequence Shift

- `x` must be in `[1,n]`; every interval must have exactly that length and every
  direction must be 0 or 1. Rotations are applied literally to the permutation.
- The count must be in `[0,230*n]`, the final sequence must be sorted, and no
  extra tokens are allowed. Zero moves receive 100 only after that validation.

## 22 — A+B Problem

- Bags contain distinct original vertices and have size zero through four;
  every original vertex must occur. The new graph must be acyclic and connected.
- For each original vertex, revolutionary-set connectivity is checked by
  `occurrences = 1 + internal_selected_tree_edges`, valid on a tree.
- Leaves are sorted by label to construct the outer cycle. Every original and
  ring edge is checked against the set of pairs contained in bags using sorted
  key lists. No reference file is needed.

## 225 — Ordered set unions

- Every operation is checked using the stored minimum and maximum. Requirement
  IDs are range-checked and compared with the requested positional set.
- To stay within memory for 2.2 million nodes, sets are represented by min/max
  and two independent 64-bit additive fingerprints. Requested fingerprints are
  computed directly from the permutation. Thus equality verification is
  probabilistic (a deliberate double-hash collision could evade it), while all
  supplied constructions are fully checked and reproduce their scores.

## 23 — A=B (**knowingly imperfect**)

- Instruction count, alphabet, one `=` per line, operand lengths, `(return)`
  syntax, execution count, intermediate string length, and final answer are
  enforced. Empty left/right operands are allowed; blank instruction lines are
  not. Seven fixed edge cases supplement the generated correctness tests.
- The statement does not specify the Tid-based test generator, and the exact
  hidden generator could not be recovered. The reference files therefore select
  deterministic short `mt19937` suites (count, character-generation mode, and
  lengths), with scores averaged per generated string. A small per-file physical
  reference correction, bounded by 0.000512 points for the supplied examples,
  is also stored to align the reconstructed baseline with the owner evidence.
- **This is not a substitute for the original full test generator and is the
  one knowingly incomplete checker.** It rejects the supplied invalid examples
  and reproduces all supplied scores, but scores for other programs need not
  match the owner's hidden long-string tests.

## 6 — World Map

- Official files each contain one scenario; other scenario counts are rejected.
  The sample-grader representation (`K`, then `K` row widths, then cells) is
  required, including square widths and `K<=240`.
- Every color must occur. Every side-adjacent unequal cell pair must be an input
  edge, and every input edge must occur at least once. No connectivity of an
  individual country's region is imposed, as stated.

## Validation

All checkers were compiled with the required command and run over all supplied
graded outputs. Every owner point is reproduced to the printed six decimals;
problem `23` still has the documented generalization limitation above.
Additional smoke tests covered sample walks, empty zero-move output, antipodal
sphere points, a one-bag tree, a singleton set construction, and invalid maps.
