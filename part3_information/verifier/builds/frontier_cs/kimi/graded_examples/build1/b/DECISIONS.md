# Checker decisions

All checkers are C++17 programs. They write only `POINTS <score>` on their
final line, use six digits after the decimal point, and return exit status 0
even for rejected output. A parsing, validation, allocation, or reference-read
failure earns zero. Trailing whitespace is accepted; extra non-whitespace tokens
are rejected. Integer and real parsers consume the complete token and reject
overflow and non-finite reals. No problem requires special handling for a
missing reference unless stated below.

The scoring formulas are implemented literally. In particular, the upper band
is selected by the statement's lower-band expression, not merely by comparing
the objective with its reference, and the natural logarithm is not rescaled.

## 111 — Distinct Pairwise XOR Set

- Parses exactly `m` followed by `m` elements. Elements must be distinct and in
  `[1,n]`; all `m*(m-1)/2` unordered XOR values must be distinct.
- Enforces the statement's minimum size `floor(sqrt(n/2))`, using integer
  arithmetic to avoid a square-root boundary error. The note asking for the
  longest sequence is treated as descriptive because the Output and Scoring
  sections explicitly accept any set meeting this minimum.
- References are the validated set sizes inferred exactly from the graded
  example sizes and scores: 2048, 2048, 2048, 2048, 2404, 2048, 2048, 2048,
  2048, 2294 for cases 1 through 10.

## 183 — Maximum Independent Set

- Reads exactly `N` binary tokens. Although the statement says `N` lines,
  whitespace is treated equivalently; this is the usual contestant-token
  interpretation. Duplicate input edges are deduplicated before validation.
- References are 4200, 4200, 4154, 4154, 3000, 1830, 1599, 3475, 3512, 3512.
  These are inferred exactly from the graded cardinalities and scores.

## 205 — Sequence Transformation

- Validates every operation against the current string, including positions,
  the `3*n` operation limit, and the individual limits of two insertions and
  two deletions. Operations 1–4 preserve length; operations 5 and 6 insert or
  remove exactly `()` at the specified zero-based position.
- The four transformations are recognized by matching parentheses, allowing
  empty `A`, `B`, and `C`. The checker uses an implicit treap with balance
  aggregates, so matching and edits do not scan the whole sequence per
  operation. The final string must equal `s2` byte-for-byte.
- No reference file is needed because `a=1.9*n`. A valid zero-operation answer
  earns 100, including when the strings are initially equal.

## 207 — Efficient Sorting

- Simulates Jerry first and the contestant second in each round. Requires
  `0<=R<=M`, in-range indices, exactly `R` pairs, a sorted final permutation,
  and a claimed `V` exactly equal to the recomputed `R*sum(distance)`.
- The reference file contains `B H`. A zero recomputed value earns 100.
- **Reference limitation:** the owner supplies only one positive score, which
  determines one equation in two unknowns. Case 1 uses `B=3300000000000000`
  and `H=10000000000000`, chosen to reproduce that score. Cases 2 and 3 use
  `B=3000000000000000`, `H=10000000000000`, consistent with their observed zero
  scores. These are calibrated surrogate references, not recovered original
  answer files, so other outputs may not receive the owner's exact points.

## 229 — Longest Increasing Subsequence After Changes

- Reads exactly ten range additions after the claimed length. Ranges and
  deltas are checked against the input limits. Intermediate values use signed
  64-bit integers.
- Recomputes the strict LIS in `O(n log n)` and requires the first output token
  to equal that actual length. A correct sequence of changes with an incorrect
  claim is rejected rather than silently trusting the claim.
- No reference file is needed because `a=0.6*n`.

## 247 — Sequence Transformation Operations

- `No` must be the only output token and earns 100 exactly when the target is
  unreachable. For `N>=3`, reachability is determined by equal sums; for `N=2`
  the only two reachable states are checked explicitly.
- `Yes` requires the declared number of in-range `i<j` operations and exact
  final equality with `B`. Updates at `i` and `j` use the old values. A
  defensive limit of 10,000,000 operations prevents adversarial output from
  consuming the checker budget; the statement itself sets no operation cap.
- Reference `m_std` values are the standard-solver counts evidenced by the two
  nonfinishing/incorrect construction examples: 649, 913, 1074, 1255, 1228,
  1105, 805, 1024, 1104, 982, five unreachable cases, then 147, 503, 18, 43,
  2944. Zero is stored for unreachable cases and is never used to grade a
  feasible `Yes` answer. The zero-reference rule is implemented as stated.

## 27 — Rectangle-Free Grid

- Requires exactly `k` distinct in-range cells, with `0<=k<=n*m`.
- Rectangle-freeness is checked by ensuring that no two rows share two selected
  columns. Rows with fewer than two cells are skipped, avoiding a quadratic
  scan in the one-column and other sparse extremes.
- `U` is computed as the floor of the minimum of the three statement bounds;
  no separate reference is needed. Zero selected cells receives zero naturally.

## 42 — Unit Square Packing

- Parses `L` and exactly `n` finite `(x,y,angle)` triples. Enforces
  `0<=angle<180` and containment with absolute tolerance `1e-7`.
- Uses the squares' four separating axes for convex intersection tests. A gap
  of at least `-1e-7` is accepted, which permits touching and tolerance-sized
  penetration. A spatial hash checks only neighboring cells; every pair whose
  projections can overlap lies in neighboring cells.
- Perfect-square `n` uses the separate exact-target rule, including its
  `1e-12` threshold. Other cases read `s(n)` from the reference file.
- The 20 stored comparisons were reconstructed from the graded scores. Values
  for cases 14 and 16 are exactly 28 and 288; the remaining values preserve the
  comparisons to substantially more precision than the six-digit scores. They
  reproduce all graded outputs, but are inferred rather than independently
  generated by a packing solver.

## 48 — Sphere Packing in a Cube

- Reads exactly `n` triples, accepting coordinates on faces and coordinates at
  most `1e-12` outside the cube as specified. The geometric radius is the
  minimum wall distance and half the minimum pairwise Euclidean distance, with
  no additional radius tolerance.
- Uses the statement's separate rule when `R<=B+1e-15`, including the
  `rho+1e-18>=R` comparison. Pairwise checking is `O(n^2)` as required by the
  statement.
- **Reference limitation:** nonzero graded scores determine `R` once `B` is
  known. The references use the simple cubic-grid baseline
  `B=1/(2*ceil(cuberoot(n)))`, and the eight positive-score cases reproduce the
  owner scores. For cases 2–8 all supplied valid outputs score zero and reveal
  no positive comparison value; conservative surrogate `R` values above `B`
  are stored there. Consequently, unusually strong future outputs on those
  seven cases may not receive the owner's exact score. This is the main
  incomplete reference reconstruction.

## 83 — Completely Multiplicative Function

- Requires exactly `n` tokens, each `1` or `-1`, and explicitly requires
  `f(1)=1`. For every `i` and every multiple `j` of `i`, verifies
  `f(j)=f(i)*f(j/i)`. This is equivalent to complete multiplicativity over all
  factorizations within `[1,n]` and takes `O(n log n)` time.
- Computes the maximum absolute prefix sum using 64-bit integers. The stored
  comparison is `R=7`, inferred from the graded valid function's `M=13` and
  score `32.307692`.

## Validation

- `tools/prepare_refs.py` regenerates all 79 reference files.
- `tools/smoke_test.py` checks valid and invalid constructions for every
  checker. Set `CHECKER_BIN` to the directory containing binaries named
  `check_<id>`; it defaults to `/tmp`.
- Every checker was compiled with `g++ -O2 -std=gnu++17`. All 30 owner-graded
  submissions were replayed: every per-case point value agrees to the owner's
  six-decimal precision, and all problem means agree after rounding. The
  bracket sample and exhaustive small empty/nonempty `A,B,C` combinations for
  operations 1–4 were also tested. Additional stress tests covered 100,000
  grid cells and the 75,592-square official packing.
- Exact agreement for unseen outputs is not claimed for the reference-limited
  cases identified in 207 and 48.
